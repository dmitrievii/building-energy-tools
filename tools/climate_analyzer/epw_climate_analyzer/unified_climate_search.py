"""R2.31: one search surface with explicit navigation and catalogue filtering."""
from hashlib import sha256
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

import numpy as np
import pandas as pd

from .geographic_search import GazetteerUnavailable, search_places, normalize_name, connect_index
from .geographic_presentation import configured_index, localize_places
from .geographic_targets import rank_stations
from .i18n.locale import get_locale
from .i18n.translator import tr


def _text(value):
    return "" if pd.isna(value) else str(value)


def physical_id(row, provider):
    if provider == "geosphere":
        return str(row["station_id"]).strip()
    return (f"{_text(row['country']).strip().lower()}|{_text(row['name']).strip().lower()}|"
            f"{np.round(float(row['latitude']),4):.4f}|{np.round(float(row['longitude']),4):.4f}")


def _choice_id(kind, value):
    return kind + ":" + sha256(str(value).encode()).hexdigest()[:24]


def catalog_suggestions(catalog, query, provider, labels, limit=8):
    """Bound returned choices; exact file IDs precede physical-station hits."""
    term = normalize_name(query)
    if not term or catalog.empty:
        return []
    ids = catalog["station_id"].astype("string").fillna("").str.strip()
    names = catalog["name"].astype("string").fillna("")
    exact = ids.str.casefold().eq(term)
    prefix = ids.str.casefold().str.startswith(term, na=False) if len(term)>=2 else exact
    name_match = names.str.casefold().str.contains(term, regex=False, na=False) if len(term)>=2 else pd.Series(False,index=catalog.index)
    output = []
    id_candidates = pd.concat([catalog.loc[exact], catalog.loc[prefix & ~exact & ~name_match].head(3)])
    for _, row in id_candidates.drop_duplicates("station_id").head(3).iterrows():
        fid = str(row["station_id"]).strip()
        output.append(dict(id=_choice_id("file" if provider=="onebuilding" else "station",fid),kind="station",group_id=physical_id(row,provider),
                           provider_id=fid,
                           file_id=fid if provider=="onebuilding" else None,
                           latitude=float(row["latitude"]),longitude=float(row["longitude"]),
                           title=_text(row["name"]),detail=labels["station"]+" · "+fid,coordinates="",matched="",
                           exact=bool(normalize_name(fid)==term)))
    candidates = catalog.loc[name_match, [c for c in ("station_id","name","country","region","state","latitude","longitude") if c in catalog]]
    seen=set()
    for _, row in candidates.head(200).iterrows():
        gid=physical_id(row,provider)
        if gid in seen:
            continue
        seen.add(gid)
        detail=" · ".join(dict.fromkeys(_text(row.get(c,"")) for c in ("country","region","state") if _text(row.get(c,""))))
        if any(item["group_id"]==gid and item["file_id"] is None for item in output):
            continue
        output.append(dict(id=_choice_id("station",gid),kind="station",group_id=gid,file_id=None,
                           provider_id=gid,
                           latitude=float(row["latitude"]),longitude=float(row["longitude"]),
                           title=_text(row["name"]),detail=labels["station"]+(" · "+detail if detail else ""),
                           coordinates="",matched="",exact=False))
        if len(output)>=limit:
            break
    return output[:limit]


@lru_cache(maxsize=1)
def _country_aliases(path):
    """Reuse the reviewed GeoNames country aliases and ISO code bridge."""
    iso=json.loads((Path(__file__).parent/"data"/"iso3166_alpha2_alpha3.json").read_text(encoding="utf-8"))
    db=connect_index(path)
    try:
        records=db.execute("""SELECT r.code,a.name FROM region_ref r JOIN region_alias a
             ON r.geonameid=a.geonameid WHERE r.kind='country'
             AND a.language IN ('','en','de','es','ru')""").fetchall()
        lookup={}
        for code,name in records:
            if code in iso:
                lookup.setdefault(normalize_name(name),set()).add(iso[code])
        return {key:tuple(sorted(value)) for key,value in lookup.items()}
    finally:
        db.close()


def country_codes(query):
    try:
        return _country_aliases(configured_index()).get(normalize_name(query),())
    except (GazetteerUnavailable,sqlite3.Error,OSError):
        return ()


def catalog_filter(catalog, choice):
    """Only an explicitly committed catalogue filter affects admission."""
    if not choice or choice["kind"]!="filter":
        return catalog
    query=normalize_name(choice["filter"])
    if not query:
        return catalog
    codes=choice.get("country_codes",())
    if codes:
        if "country" in catalog:
            return catalog.loc[catalog["country"].astype(str).isin(codes)]
        if "AUT" in codes:
            return catalog
    mask=pd.Series(False,index=catalog.index)
    for column in ("name","station_id","country","region","state","dataset"):
        if column in catalog:
            mask |= catalog[column].astype("string").str.casefold().str.contains(query,regex=False,na=False)
    return catalog.loc[mask]


def build_choices(catalog, query, provider, labels, locale, *, country_code=None):
    if not query.strip():
        return []
    geo=[]
    try:
        path=configured_index()
        hits=search_places(query,path=path,country_code=country_code,limit=12)
        for hit in localize_places(hits,locale=locale,path=path):
            p=hit.place
            geo.append(dict(id=p.geonameid,kind="place",title=hit.title,detail=hit.detail,
                            latitude=p.latitude,longitude=p.longitude,coordinates=hit.coordinates,matched=p.matched_name))
    except (GazetteerUnavailable,sqlite3.Error,OSError):
        pass
    stations=catalog_suggestions(catalog,query,provider,labels)
    codes=country_codes(query)
    explicit=dict(id=_choice_id("filter",query),kind="filter",filter=query,country_codes=codes,
                  title=labels["filter"]+": "+query,detail=labels["filter_note"],coordinates="",matched="")
    return [x for x in stations if x["exact"]]+([explicit] if codes else [])+geo+[x for x in stations if not x["exact"]]+([] if codes else [explicit])


def apply_unified_event(current,event,allowed):
    if not isinstance(event,dict):
        return current
    q=event.get("query")
    if not isinstance(q,str) or len(q)>256 or "\x00" in q:
        return current
    selected=event.get("selected")
    if q!=current["query"]:
        # Typing preserves committed navigation/filter until explicit selection.
        return dict(query=q,selected=None,choice=current["choice"] if q.strip() else None)
    if selected is None or type(selected) not in (int,str) or selected not in allowed:
        return current
    return dict(query=q,selected=selected,choice=dict(allowed[selected],revision=event.get("event_id")))


def commit_unified(state, namespace, widget_key, generation, allowed):
    key="_ige_unified_"+namespace
    if state.get(key+"_generation")!=generation:
        return
    event=state.get(widget_key)
    if not isinstance(event,dict) or event.get("namespace")!=namespace or event.get("generation")!=generation:
        return
    token=event.get("event_id")
    if not isinstance(token,str) or not 1<=len(token)<=128 or token==state.get(key+"_ack"):
        return
    state[key]=apply_unified_event(state[key],event,allowed)
    state[key+"_ack"]=token


def render_unified_search(area, state, catalog, *, namespace, heading, country_code=None):
    from streamlit.components.v1 import declare_component
    locale=get_locale(state)
    labels={k:tr("geographic."+k,locale=locale) for k in
            ("placeholder","empty","loading","attribution","choose","clear","selected","note")}
    labels.update({k:tr("unified."+k,locale=locale) for k in ("station","filter","filter_note")})
    labels["heading"]=heading
    key="_ige_unified_"+namespace
    current=state.setdefault(key,dict(query="",selected=None,choice=None))
    # Keep one small result set per provider/session; station clicks and file
    # selections need not repeat the expensive catalogue/gazetteer lookup.
    catalog_id=(len(catalog),str(catalog["catalog_sha256"].iloc[0])) if len(catalog) and "catalog_sha256" in catalog else (len(catalog),tuple(catalog["station_id"].astype(str)))
    cache_key=(current["query"],locale,catalog_id)
    cached=state.get(key+"_choices")
    if cached is None or cached[0]!=cache_key:
        cached=(cache_key,build_choices(catalog,current["query"],namespace,labels,locale,country_code=country_code))
        state[key+"_choices"]=cached
    choices=cached[1]
    if state.get(key+"_locale")!=locale or key+"_generation" not in state:
        state[key+"_locale"]=locale
        state[key+"_generation"]=uuid4().hex
    generation=state[key+"_generation"]
    widget_key=key+"_"+generation
    allowed={x["id"]:x for x in choices}
    component=declare_component("geographic_autocomplete",path=str(Path(__file__).parent/"geographic_component"))
    def commit():
        commit_unified(state,namespace,widget_key,generation,allowed)
    with area:
        component(query=current["query"],selected=current["selected"],items=choices,
                  namespace=namespace,generation=generation,ack=state.get(key+"_ack"),
                  labels=labels,locale=locale,compact=True,key=widget_key,default=None,
                  on_change=commit)
    return current["choice"]


def reset_navigation(state, *, namespace, epoch_key):
    """Reset viewport only; preserve committed catalogue filters and station/file."""
    key="_ige_r231_map_"+namespace
    state[key+"_reset_target"] = state.get(key,(None,None))[0]
    state[epoch_key] = int(state.get(epoch_key,0))+1


def navigation_state(state, groups, choice, *, namespace, filter_identity, id_column,
                     epoch_key, selection_key):
    """Return center, zoom, selected ID, explicit file ID without restricting map."""
    target=choice if choice and choice["kind"] in ("place","station") else None
    target_identity=None if target is None else (target["kind"],target["id"],target["latitude"],target["longitude"],target.get("revision"))
    token=(target_identity,filter_identity)
    key="_ige_r231_map_"+namespace
    changed=state.get(key)!=token
    target_changed=state.get(key,(None,None))[0]!=target_identity
    state[key]=token
    if target_changed:
        state.pop(key+"_reset_target",None)
    if changed:
        state[epoch_key]=int(state.get(epoch_key,0))+1
    selected=state.get(selection_key)
    if groups.empty:
        state.pop(selection_key,None)
        return None,None,None,None
    ids=groups[id_column].astype(str)
    valid=selected is not None and bool(ids.eq(str(selected)).any())
    exact_file=None
    if target_changed and target and target["kind"]=="station" and bool(ids.eq(target["group_id"]).any()):
        selected=target["group_id"]
        exact_file=target.get("file_id")
    elif (target_changed or not valid) and target:
        nearest=rank_stations(groups,target["latitude"],target["longitude"],id_column=id_column,limit=1)
        selected=str(nearest.iloc[0][id_column]) if not nearest.empty else str(ids.iloc[0])
    elif not valid:
        selected=str(ids.iloc[0])
    state[selection_key]=str(selected)
    if target and state.get(key+"_reset_target")!=target_identity:
        center=[float(target["latitude"]),float(target["longitude"])]
        zoom=10
    else:
        center=[float(groups["latitude"].mean()),float(groups["longitude"].mean())]
        zoom=(7 if namespace=="geosphere" else 2) if len(groups)>25 else (9 if namespace=="geosphere" else 6)
    return center,zoom,str(selected),exact_file

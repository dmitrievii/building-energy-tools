"""R2.35A: bounded, session-owned selection and request state.

Public catalogues are separate from draft selection. Never retain a second
active climate frame here. Restore only identities admitted by the new filter.
"""
from collections import OrderedDict
from datetime import date
import json
import os
import pandas as pd
from .i18n.widgets import localized_scalar
from .byte_cache import bounded_cache, MIB

MAX_SCOPES=16
MAX_STATIONS=24
HISTORY="_r235a_selection_history"
SCOPE="_r235a_filter_scope"
COUNTRY_HISTORY="_r235a_country_dataset_history"
REQUEST_HISTORY="_r235a_request_history"
SEARCH="_ige_unified_geosphere"

def _put(state,key,item,value,limit):
    entries=OrderedDict(state.get(key,()))
    entries.pop(item,None)
    entries[item]=value
    while len(entries)>limit:entries.popitem(last=False)
    state[key]=tuple(entries.items())

def dataset_choices(state,catalog,countries,dataset_key):
    scope=tuple(sorted(countries))
    prior=state.get("_r235a_country_scope")
    choices=sorted(catalog.loc[catalog.country.isin(scope),"dataset"].unique().tolist()) if scope else sorted(catalog.dataset.unique().tolist())
    current=list(state.get(dataset_key,[]))
    if prior!=scope:
        if prior is not None:_put(state,COUNTRY_HISTORY,prior,tuple(current),MAX_SCOPES)
        previous=dict(state.get(COUNTRY_HISTORY,()))
        # On an actual country switch restore that country's independent draft.
        # New country scopes keep only still-compatible dataset selections.
        current=list(previous.get(scope,current))
        state[dataset_key]=[x for x in current if x in choices]
        state["_r235a_country_scope"]=scope
    return choices

def filter_scope(state,countries,datasets):
    scope=(tuple(sorted(countries)),tuple(sorted(datasets)))
    if state.get(SCOPE)!=scope:
        # A committed search target belongs to its previous admitted catalogue.
        # A filter change is explicit, so don't reapply a stale city or station.
        state[SEARCH]=dict(query="",selected=None,choice=None)
        state.pop(SEARCH+"_r232_commit_pending",None)
        state[SCOPE]=scope
    return scope

def restore_station(state,filtered,scope,selection_key):
    if state.get("_r235a_navigation_scope")==scope:
        return
    state["_r235a_navigation_scope"]=scope
    if filtered.empty:return
    valid=set(filtered.station_group_id.astype(str))
    history=dict(state.get(HISTORY,()))
    preferred=history.get(("scope",scope))
    if preferred not in valid:
        # Most recent admitted provider selection. Never choose on bare ID.
        preferred=next((sid for k,sid in reversed(tuple(history.items()))
                        if k[0]=="provider" and sid in valid),None)
    if preferred in valid:state[selection_key]=preferred
    elif state.get(selection_key) not in valid:state.pop(selection_key,None)

def remember_station(state,scope,provider,station_key):
    if not station_key.startswith(provider+":"):raise ValueError("Invalid selected station identity")
    _put(state,HISTORY,("scope",scope),station_key,MAX_SCOPES+8)
    _put(state,HISTORY,("provider",provider),station_key,MAX_SCOPES+8)

def request_prefix(provider,station):
    if provider=="geosphere":return "r235_at_"+station
    if provider=="dwd":return "r234d_"+station
    if provider.startswith("meteoswiss:"):return "r233c3_"+provider.split(":",1)[1]+"_"+station
    raise ValueError("Unknown request owner")

def visit_request(state,provider,station):
    current=request_prefix(provider,station)
    entries=OrderedDict(state.get(REQUEST_HISTORY,()))
    entries.pop(current,None);entries[current]=True
    # Inactive station drafts only. Never remove the active dataset or other
    # provider controls; keys are qualified by the complete prefix delimiter.
    while len(entries)>MAX_STATIONS:
        expired,_=entries.popitem(last=False)
        for key in list(state.keys()):
            if isinstance(key,str) and key.startswith(expired+"_"):
                state.pop(key,None)
    state[REQUEST_HISTORY]=tuple(entries.items())

def date_control(area,state,label,default,*,min_value,max_value,key):
    if os.environ.get("IGE_R235_MEASURED")!="1":
        return area.date_input(label,default,min_value=min_value,max_value=max_value,key=key)
    current=state.get(key,default)
    if not isinstance(current,date) or not min_value<=current<=max_value:
        state[key]=default
    return localized_scalar(area,state,"date_input",label,key=key,default=default,
                            min_value=min_value,max_value=max_value)

def request_receipt(st,prefix,first,last,selected):
    if os.environ.get("IGE_R235A_BROWSER")!="1":return
    with st.container(key="_r235a_request_receipt"):
        st.caption(json.dumps({"prefix":prefix,"from":first.isoformat(),"through":last.isoformat(),
                              "variables":list(selected)},sort_keys=True))

@bounded_cache(name="r235a_map_projection",max_bytes=8*MIB,max_entries=4,resource=True,
               scope="session")
def map_projection(identity,_filtered):
    cols=["station_id","station_group_id","name","state","latitude","longitude","elevation_m",
          "valid_from","valid_to","station_type","is_active","has_global_radiation","has_sunshine",
          "country","region","dataset","provider"]
    groups=_filtered.reindex(columns=cols).copy()
    def hover(row):
        if row["provider"]!="geosphere":
            return f"{row['name']} · ID {row['station_id']} · {row['dataset']}"
        elevation=f"{float(row['elevation_m']):.0f} m" if pd.notna(row["elevation_m"]) else "elevation unknown"
        start=str(row.get("valid_from","")).split("T",1)[0] or "unknown"
        end=str(row.get("valid_to","")).split("T",1)[0] or "unknown"
        return f"{row['name']} · ID {row['station_id']} · {elevation} · validity {start} → {end}"
    groups["name"]=groups.apply(hover,axis=1)
    groups["climate_count"]=1
    groups=groups.reset_index(drop=True)
    payload=[[float(row.latitude),float(row.longitude),int(i),
              str(row.name)+" — "+str(row.country)] for i,row in enumerate(groups.itertuples(index=False))]
    return groups,payload

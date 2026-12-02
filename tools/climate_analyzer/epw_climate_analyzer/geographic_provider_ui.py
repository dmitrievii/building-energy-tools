"""Provider-specific nearest-station table and canonical selection adapters."""
from hashlib import sha256
import json
import pandas as pd

from .geographic_targets import DISTANCE, NEAREST_LIMIT, NEAREST_RADIUS_KM, rank_stations, distance_label
from .i18n.locale import get_locale
from .i18n.translator import tr


def msg(st,key):
    return tr("geographic."+key,locale=get_locale(st.session_state))


def nearest_candidates(st, table, place, *, id_column):
    if place is None:
        return table
    ranked=rank_stations(table,place.latitude,place.longitude,id_column=id_column,
                         limit=NEAREST_LIMIT,radius_km=NEAREST_RADIUS_KM)
    st.caption(msg(st,"nearest_note"))
    if ranked.empty:
        st.warning(msg(st,"nearest_empty"))
    return ranked


def _view_key(namespace):
    return "_ige_nearest_station_view_"+namespace


def prepare_selection(state, ranked, *, id_column, namespace, selection_key, epoch_key=None):
    """Own only a canonical provider identity, not a row number or label.

    The ordered identities define the map index generation. Rebuild that
    generation when filters or target change; keep an admitted selected ID.
    """
    ids=tuple(ranked[id_column].astype(str)) if id_column in ranked else ()
    # The geographic target transition owns its own epoch. Include its
    # identity here so a callback from a former target cannot select a row.
    token=(state.get("_ige_geographic_target_view_"+namespace),ids)
    key=_view_key(namespace)
    if state.get(key)!=token:
        state[key]=token
        if epoch_key:
            state[epoch_key]=int(state.get(epoch_key,0))+1
    selected=state.get(selection_key)
    if selected is not None:selected=str(selected)
    if selected not in ids:
        selected=ids[0] if ids else None
    if selected is None:state.pop(selection_key,None)
    else:state[selection_key]=selected
    return selected,token


def select_nearest(state, *, namespace, selection_key, station_id, token, epoch_key=None):
    """Explicit row click; reject a stale view and invalidate old map clicks."""
    if state.get(_view_key(namespace))!=token or station_id not in token[1]:
        return False
    if state.get(selection_key)==station_id:return False
    state[selection_key]=station_id
    if epoch_key:
        # A Folium component retains its last clicked tooltip. Remount only
        # on explicit table selection so a stale click cannot undo that choice.
        state[epoch_key]=int(state.get(epoch_key,0))+1
    return True


def selected_marker_payload(payload, groups, selected_id):
    """Add one ephemeral selection bit to the cached compact marker rows."""
    ids=groups["station_group_id"].astype(str).tolist()
    return [list(row)+[0<=int(row[2])<len(ids) and ids[int(row[2])]==str(selected_id)]
            for row in payload]


def show_nearest(st, ranked, *, id_column, namespace, selection_key, epoch_key=None):
    """Compact selectable table; the station-name cell is its row action.

    Buttons (rather than a read-only dataframe) allow the selected state to be
    highlighted after a map click as well as a table click. No provider request
    is performed here. All downstream routes consume the same canonical ID.
    """
    selected,token=prepare_selection(st.session_state,ranked,id_column=id_column,
                                     namespace=namespace,selection_key=selection_key,epoch_key=epoch_key)
    if ranked.empty or DISTANCE not in ranked:
        return selected
    locale=get_locale(st.session_state)
    has_files="climate_count" in ranked
    widths=[5,2,1.5] if has_files else [5,2]
    header=st.columns(widths)
    header[0].caption(msg(st,"column_name"))
    header[1].caption(msg(st,"distance"))
    if has_files:header[2].caption(msg(st,"column_climate_count"))
    generation=sha256(json.dumps(token,ensure_ascii=False,default=str).encode()).hexdigest()[:16]
    def field(value):
        return "" if pd.isna(value) else str(value)
    for _,row in ranked.iterrows():
        station_id=str(row[id_column])
        label=str(row["name"])
        region=field(row.get("region",row.get("state","")))
        country=field(row.get("country",""))
        detail=" · ".join(dict.fromkeys(x for x in (country,region) if x and x!="nan"))
        if detail:label+=" — "+detail
        # Identity belongs to the callback/key, never to translated name text.
        cells=st.columns(widths)
        suffix=sha256(station_id.encode()).hexdigest()[:16]
        cells[0].button(label,key=f"_r229_nearest_{namespace}_{generation}_{suffix}",
            type="primary" if station_id==selected else "secondary",
            use_container_width=True,help=station_id,on_click=select_nearest,
            kwargs=dict(state=st.session_state,namespace=namespace,selection_key=selection_key,
                        station_id=station_id,token=token,epoch_key=epoch_key))
        cells[1].write(distance_label(row[DISTANCE],locale))
        if has_files:cells[2].write(str(row["climate_count"]))
    return selected

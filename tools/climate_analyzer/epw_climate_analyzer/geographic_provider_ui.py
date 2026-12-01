"""Provider-specific display adapters for selected geographic targets."""
from .geographic_targets import DISTANCE, NEAREST_LIMIT, rank_stations, distance_label
from .i18n.locale import get_locale
from .i18n.translator import tr


def msg(st,key):
    return tr("geographic."+key,locale=get_locale(st.session_state))


def nearest_candidates(st, table, place, *, id_column):
    if place is None:
        return table
    ranked=rank_stations(table,place.latitude,place.longitude,id_column=id_column)
    st.caption(msg(st,"nearest_note"))
    if ranked.empty:
        st.warning(msg(st,"nearest_empty"))
    return ranked


def show_nearest(st, ranked, *, id_column):
    """Display actual candidates without introducing a second selection owner."""
    if ranked.empty or DISTANCE not in ranked:
        return
    locale=get_locale(st.session_state)
    cols=[c for c in ("name","country","region","state","latitude","longitude","climate_count") if c in ranked]
    display=ranked[cols].copy()
    # Preserve source names; only column labels and distance formatting localize.
    display[msg(st,"station_identity")]=ranked[id_column].astype(str).to_numpy()
    display[msg(st,"distance")]=[distance_label(x,locale) for x in ranked[DISTANCE]]
    display=display.rename(columns={c:msg(st,"column_"+c) for c in cols})
    st.dataframe(display,hide_index=True,use_container_width=True)

"""Shared geographic picker; explicit selection is not a provider request."""
from __future__ import annotations

from pathlib import Path
import sqlite3

from .geographic_search import GazetteerUnavailable, connect_index, search_places
from .geographic_presentation import configured_index, localize_places
from .i18n.locale import get_locale
from .i18n.translator import tr


def apply_event(current, event, allowed):
    """Pure state reducer: never accept a result not in the displayed query."""
    if not isinstance(event,dict):
        return current
    q=event.get("query")
    if not isinstance(q,str) or len(q)>256 or "\x00" in q:
        return current
    gid=event.get("selected")
    if q!=current["query"]:
        return {"query":q,"selected":None}
    if gid is None:
        return {"query":q,"selected":None}
    if type(gid) is int and gid in allowed:
        return {"query":q,"selected":gid}
    return current


def consume_event(current, event, allowed, namespace, last_event):
    """Reject stale namespace events and replayed component values."""
    if not isinstance(event,dict) or event.get("namespace")!=namespace:
        return current,last_event
    token=event.get("event_id")
    if not isinstance(token,str) or not 1<=len(token)<=128 or token==last_event:
        return current,last_event
    return apply_event(current,event,allowed),token


def render_geographic_search(st, *, namespace: str, country_code: str | None = None):
    """Return canonical selected GeographicPlace or None; C owns provider wiring."""
    from streamlit.components.v1 import declare_component
    locale=get_locale(st.session_state)
    keys=("heading","placeholder","empty","unavailable","selected","note","clear","loading","attribution","choose")
    labels={k:tr("geographic."+k,locale=locale) for k in keys}
    state_key=f"_ige_geographic_state_{namespace}"
    state=st.session_state.setdefault(state_key,{"query":"","selected":None})
    ack_key=f"_ige_geographic_ack_{namespace}"
    ack=st.session_state.get(ack_key)
    try:
        path=configured_index()
        db=connect_index(path)
        db.close()
        hits=search_places(state["query"],path=path,country_code=country_code,limit=12)
        items=localize_places(hits,locale=locale,path=path)
    except (GazetteerUnavailable,sqlite3.Error,OSError):
        st.caption(labels["unavailable"])
        return None
    # Stable component key across locale and search changes.
    component=declare_component("geographic_autocomplete",
        path=str(Path(__file__).parent/"geographic_component"))
    choices=[{"id":x.place.geonameid,"title":x.title,"detail":x.detail,
              "coordinates":x.coordinates,"matched":x.place.matched_name} for x in items]
    event=component(query=state["query"],selected=state["selected"],items=choices,
                    namespace=namespace,ack=ack,labels=labels,locale=locale,
                    key=f"_ige_geographic_widget_{namespace}",default=None)
    new_state,new_ack=consume_event(state,event,{p.geonameid for p in hits},namespace,ack)
    if new_ack!=ack:
        st.session_state[state_key]=new_state
        st.session_state[ack_key]=new_ack
        st.rerun()
    return next((p for p in hits if p.geonameid==state["selected"]),None)

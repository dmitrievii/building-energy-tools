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


def commit_component_event(state, *, namespace, widget_key, allowed, generation):
    """Commit before the next render; old locale instances cannot mutate state.

    Only the non-widget canonical record owns the user's geographic selection.
    The view generation is a stable per-locale namespace, not a city identity.
    """
    state_key=f"_ige_geographic_state_{namespace}"
    ack_key=f"_ige_geographic_ack_{namespace}"
    if state.get(f"_ige_geographic_generation_{namespace}")!=generation:
        return
    event=state.get(widget_key)
    if not isinstance(event,dict) or event.get("generation")!=generation:
        return
    current=state.get(state_key,{"query":"","selected":None})
    new,ack=consume_event(current,event,allowed,namespace,state.get(ack_key))
    if ack!=state.get(ack_key):
        state[state_key]=new
        state[ack_key]=ack


def render_geographic_search(st, *, namespace: str, country_code: str | None = None):
    """Return canonical selected GeographicPlace or None; C owns provider wiring."""
    from streamlit.components.v1 import declare_component
    from uuid import uuid4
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
    # Streamlit can retain serialized values from a previous locale. Remount
    # only the presentation instance on locale change; never reset canonical state.
    generation_key=f"_ige_geographic_generation_{namespace}"
    locale_key=f"_ige_geographic_view_locale_{namespace}"
    if st.session_state.get(locale_key)!=locale or generation_key not in st.session_state:
        st.session_state[locale_key]=locale
        st.session_state[generation_key]=uuid4().hex
    generation=st.session_state[generation_key]
    widget_key=f"_ige_geographic_widget_{namespace}_{generation}"
    component=declare_component("geographic_autocomplete",
        path=str(Path(__file__).parent/"geographic_component"))
    choices=[{"id":x.place.geonameid,"title":x.title,"detail":x.detail,
              "coordinates":x.coordinates,"matched":x.place.matched_name} for x in items]
    allowed=frozenset(p.geonameid for p in hits)
    def commit():
        commit_component_event(st.session_state,namespace=namespace,widget_key=widget_key,
                               allowed=allowed,generation=generation)
    component(query=state["query"],selected=state["selected"],items=choices,
              namespace=namespace,generation=generation,ack=ack,labels=labels,locale=locale,compact=True,city_search=True,
              key=widget_key,default=None,on_change=commit)
    return next((p for p in hits if p.geonameid==state["selected"]),None)

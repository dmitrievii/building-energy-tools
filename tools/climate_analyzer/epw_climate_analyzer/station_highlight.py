"""R2.32 HF2: independent selected marker and pre-render map click commit."""
from math import isfinite


def selected_station_highlight(groups, selected_id):
    """Return one admitted physical station, without changing any base rows."""
    if selected_id is None or groups.empty or "station_group_id" not in groups:
        return None
    matches=groups["station_group_id"].astype(str).eq(str(selected_id)).to_numpy()
    positions=matches.nonzero()[0]
    if len(positions)!=1:
        return None
    index=int(positions[0])
    row=groups.iloc[index]
    try:
        lat,lon=float(row["latitude"]),float(row["longitude"])
    except (TypeError,ValueError,KeyError):
        return None
    if not (isfinite(lat) and isfinite(lon) and -90<=lat<=90 and -180<=lon<=180):
        return None
    return {"coordinates":[lat,lon],"index":index}


def commit_station_map_click(state, groups, resolver, *, widget_key, epoch_key,
                             expected_epoch, selection_key):
    """Commit a valid click in the widget callback before the next map render.

    streamlit-folium 0.27.4 publishes its result under the public widget key
    before invoking on_change. The callback captures the admitted table and
    epoch; an outgoing map cannot overwrite a new navigation selection.
    """
    if state.get(epoch_key,0)!=expected_epoch or groups.empty:
        return False
    event=state.get(widget_key)
    if not isinstance(event,dict):
        return False
    tooltip=event.get("last_object_clicked_tooltip")
    if not isinstance(tooltip,str) or not tooltip:
        return False
    row=resolver(groups,tooltip)
    if row is None:
        return False
    selected=str(row["station_group_id"])
    if selected==state.get(selection_key):
        return False
    state[selection_key]=selected
    return True


def attach_highlight_registry_cleanup(group):
    """Prune detached dynamic groups before upstream registers the new one.

    streamlit-folium 0.27.4 removes previous groups from Leaflet, but does
    not clear window.feature_group before appending the new group. This
    macro executes only as part of our small dynamic overlay script,
    before the library's generated push. Never remove an active layer
    or touch the persistent base cluster. The empty overlay follows the
    same lifecycle.
    """
    from branca.element import MacroElement, Template

    cleanup=MacroElement()
    cleanup._name="SelectedHighlightRegistryCleanup"
    cleanup._template=Template("""
    {% macro script(this, kwargs) %}
    window.feature_group = (window.feature_group || []).filter(function(layer) {
        return {{ this._parent._parent.get_name() }}.hasLayer(layer);
    });
    {% endmacro %}
    """)
    cleanup.add_to(group)
    return group

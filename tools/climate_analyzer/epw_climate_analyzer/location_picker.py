"""Linked point/map editor; changing location never acquires weather data.

The layout and Leaflet/OSM stack follow the GeoSphere source panel. A supplied
height describes user intent only; it is not a qualified weather correction.
"""
from __future__ import annotations
from .i18n.provider import provider_text, provider_message, source_map_text

import math
import html
from collections.abc import MutableMapping


LATITUDE = "ige_point_latitude"
LONGITUDE = "ige_point_longitude"
HEIGHT = "ige_point_height_m"
HEIGHT_REFERENCE = "ige_point_height_reference"
SELECTED = "ige_point_selected_coordinates"
EPOCH = "ige_point_map_epoch"


def initialize_point(state: MutableMapping) -> None:
    # Austria-wide map centre, not a saved city or weather product.
    state.setdefault(LATITUDE, 47.5)
    state.setdefault(LONGITUDE, 14.2)
    state.setdefault(HEIGHT, None)
    state.setdefault(HEIGHT_REFERENCE, "")
    state.setdefault(SELECTED, (state[LATITUDE], state[LONGITUDE]))
    state.setdefault(EPOCH, 0)


def _coordinates(latitude: object, longitude: object, *, map_click: bool = False) -> tuple[float, float]:
    if any(isinstance(value, bool) or not isinstance(value, (int, float))
           or not math.isfinite(value) for value in (latitude, longitude)):
        raise ValueError("Location requires finite numeric latitude and longitude.")
    lat, lon = float(latitude), float(longitude)
    if map_click and not -180 <= lon <= 180:
        # Leaflet may report a longitude outside the canonical range after a
        # world-wrap pan. It represents the same geographic point.
        lon = (lon + 180.0) % 360.0 - 180.0
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Latitude or longitude is outside its geographic range.")
    return lat, lon


def coordinates_edited(state: MutableMapping) -> bool:
    """Commit a manual edit; a height from the former point cannot follow it."""
    point = _coordinates(state[LATITUDE], state[LONGITUDE])
    if point == tuple(state[SELECTED]):
        return False
    state[SELECTED] = point
    state[HEIGHT] = None
    state[HEIGHT_REFERENCE] = ""
    state[EPOCH] += 1
    state.pop("ige_point_elevation_lookup", None)
    return True


def apply_geographic_point(state: MutableMapping, place) -> bool:
    """Explicit target transfer; existing coordinate/height lifecycle owns changes."""
    lat,lon=_coordinates(place.latitude,place.longitude)
    state[LATITUDE],state[LONGITUDE]=lat,lon
    return coordinates_edited(state)


def accept_map_click(state: MutableMapping, component_key: str) -> bool:
    if component_key != f"ige_selected_point_map_{state[EPOCH]}":
        return False
    event = state.get(component_key)
    click = event.get("last_clicked") if isinstance(event, dict) else None
    if not isinstance(click, dict):
        return False
    try:
        point = _coordinates(click.get("lat"), click.get("lng"), map_click=True)
    except ValueError:
        return False
    if point == tuple(state[SELECTED]):
        return False
    state[LATITUDE], state[LONGITUDE] = point
    return coordinates_edited(state)


def render_location_map(state: MutableMapping, *, height: int = 620, purpose: str = "background",
                        sources: tuple | list = (), editable: bool = True, key_suffix: str = "") -> None:
    """Render the live component; callback runs before the next widget pass."""
    import folium
    from folium.plugins import MarkerCluster
    from streamlit_folium import st_folium

    lat, lon = _coordinates(state[LATITUDE], state[LONGITUDE])
    centre = [max(-85.0, min(85.0, lat)), lon]
    fmap = folium.Map(location=centre, zoom_start=7, tiles="OpenStreetMap", control_scale=True)
    supplied_height = state[HEIGHT]
    height_label = (provider_message(state, "map_height_unspecified") if supplied_height is None else
                    provider_message(state, "map_height_applied" if purpose == "interpolation" else "map_height_not_applied",
                                     height=f"{supplied_height:g}"))
    # Inline vector pin: independent of Leaflet image URLs and initial asset loading.
    pin = folium.DivIcon(icon_size=(30, 42), icon_anchor=(15, 41),
        class_name="ige-selected-point-pin", html='<svg xmlns="http://www.w3.org/2000/svg" width="30" height="42" viewBox="0 0 30 42"><path d="M15 1C7 1 1 7 1 15c0 10 14 26 14 26s14-16 14-26C29 7 23 1 15 1Z" fill="#2563eb" stroke="white" stroke-width="2"/><circle cx="15" cy="15" r="5" fill="white"/></svg>')
    folium.Marker([lat, lon], icon=pin, tooltip=provider_message(state, "map_selected_point",
                  lat=f"{lat:.5f}", lon=f"{lon:.5f}", height=height_label)).add_to(fmap)
    if sources:
        cluster = MarkerCluster(name=provider_message(state, "map_sources"), disableClusteringAtZoom=8, showCoverageOnHover=False).add_to(fmap)
        for item in sources:
            color = "#7c3aed" if item.get("selected", False) else "#94a3b8"
            resolution = item.get("nominal_resolution_deg")
            if resolution is not None:
                half = resolution/2
                folium.Rectangle([[max(-90., item["latitude"]-half), max(-180., item["longitude"]-half)],
                                  [min(90., item["latitude"]+half), min(180., item["longitude"]+half)]],
                    color=color, weight=1, fill=True, fill_opacity=.08,
                    tooltip=provider_message(state, "map_era5_footprint")).add_to(fmap)
            label, detail = source_map_text(state, item)
            folium.CircleMarker([item["latitude"], item["longitude"]], radius=7,
                color=color, fill=True, fill_color=color, fill_opacity=.86, weight=2,
                tooltip=html.escape(label),
                popup=folium.Popup(html.escape(detail), max_width=360)).add_to(cluster)
            if item.get("selected"):
                folium.PolyLine([[lat, lon], [item["latitude"], item["longitude"]]],
                                color=color, weight=1, dash_array="4 5").add_to(fmap)
    key = f"ige_selected_point_map_{state[EPOCH]}" + key_suffix
    options = {"on_change": lambda: accept_map_click(state, key)} if editable else {}
    st_folium(fmap, height=height, use_container_width=True, returned_objects=["last_clicked"] if editable else [],
              center=tuple(centre), key=key, **options)


def elevation_edited(state: MutableMapping) -> None:
    from .site_elevation import MANUAL
    state[HEIGHT_REFERENCE] = MANUAL if state[HEIGHT] is not None else ""


def reset_elevation(state: MutableMapping) -> None:
    state[HEIGHT] = None
    state[HEIGHT_REFERENCE] = ""
    state.pop("ige_point_elevation_lookup", None)


def resolve_point_elevation(state: MutableMapping) -> None:
    """One automatic attempt per selected point; manual edits survive reruns."""
    from .site_elevation import lookup_elevation
    if state[HEIGHT] is not None and not state.get(HEIGHT_REFERENCE):
        elevation_edited(state)
    point = (float(state[LATITUDE]), float(state[LONGITUDE]))
    previous = state.get("ige_point_elevation_lookup", {})
    if previous.get("point") == point or state[HEIGHT] is not None:
        return
    try:
        receipt = lookup_elevation(*point)
        state[HEIGHT] = receipt["elevation_m"]
        state[HEIGHT_REFERENCE] = receipt["source"]
        state["ige_point_elevation_lookup"] = {"point": point, "receipt": receipt}
    except Exception as exc:
        state["ige_point_elevation_lookup"] = {"point": point, "error": str(exc)}


def render_point_picker(st, *, purpose: str = "background", sources: tuple | list = (), interpolation: bool = False) -> tuple[float, float, float | None, str]:
    initialize_point(st.session_state)
    from .unified_climate_search import render_unified_search
    from .i18n.locale import get_locale
    from .i18n.translator import tr
    state = st.session_state
    target = render_unified_search(st.container(), state, None,
        namespace=f"point_{purpose}", heading=tr("geographic.heading", locale=get_locale(state)),
        point_only=True)
    revision_key = f"_ige_point_applied_search_{purpose}"
    if target and target["kind"] == "place":
        token = (target["id"], target.get("revision"))
        if state.get(revision_key) != token:
            state[LATITUDE], state[LONGITUDE] = _coordinates(target["latitude"], target["longitude"])
            coordinates_edited(state)
            state[revision_key] = token
    else:
        state.pop(revision_key, None)
    resolve_point_elevation(st.session_state)
    left, right = st.columns([2, 1])
    # Render the widgets before the component, so map callbacks can update their
    # state before the subsequent script run. Layout still places the map left.
    with right:
        st.markdown(provider_text(st.session_state, "#### Selected point"))
        st.number_input(provider_text(st.session_state, "Latitude [°]"), -90.0, 90.0, format="%.5f", key=LATITUDE,
                        on_change=lambda: coordinates_edited(st.session_state))
        st.number_input(provider_text(st.session_state, "Longitude [°]"), -180.0, 180.0, format="%.5f", key=LONGITUDE,
                        on_change=lambda: coordinates_edited(st.session_state))
        st.number_input(provider_text(st.session_state, "Site elevation [m]"), -500.0, 9000.0, value=None,
                        placeholder=provider_text(st.session_state,"Automatic, or enter a known elevation"), key=HEIGHT,
                        on_change=lambda: elevation_edited(st.session_state))
        st.caption(provider_text(st.session_state, "Elevation is filled automatically from Copernicus GLO-90 via Open-Meteo. You can overwrite it."))
        if st.session_state.get("ige_point_elevation_lookup", {}).get("error"):
            st.caption(provider_text(st.session_state, "Automatic elevation is unavailable. Enter the height manually; no height has been assumed."))
        st.button(provider_text(st.session_state, "Restore automatic elevation"), key="ige_point_auto_elevation",
                  on_click=lambda: reset_elevation(st.session_state))
        if interpolation or purpose == "interpolation":
            st.info(provider_text(st.session_state,"This elevation is used in temperature, moisture and pressure corrections. Terrain-model and sensor-height differences remain uncertain; local inversions are not resolved."))
        else:
            st.info(provider_text(st.session_state,"Site elevation is recorded with the request. This background route does not apply a local height correction; the EPW keeps the source grid location and height."))
    with left:
        map_slot = st.container()
        if st.button(provider_text(st.session_state, "Reset map"), key="ige_point_reset_map"):
            st.session_state[EPOCH] += 1
    with map_slot:
        if not sources and purpose == "background":
            render_location_map(st.session_state)
        else:
            render_location_map(st.session_state, purpose=purpose, sources=sources)
    return (float(st.session_state[LATITUDE]), float(st.session_state[LONGITUDE]),
            st.session_state[HEIGHT], str(st.session_state[HEIGHT_REFERENCE]).strip())

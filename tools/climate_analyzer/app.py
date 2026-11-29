"""Streamlit browser app for interactive EPW climate analysis."""

from __future__ import annotations

from io import BytesIO
from typing import Callable
import html
from uuid import uuid4


import streamlit as st

# A Cloud hot deploy may replace app.py and package source without restarting
# the Python worker. Check the loaded build identity before any new API import.
# Reloading shared modules piecemeal is unsafe: other sessions and persistent
# cache owners can retain old callable references. Require a clean process
# instead, without mutating shared runtime or initializing scientific stacks.
from epw_climate_analyzer.runtime_identity import RUNTIME_BUILD_ID, runtime_build_id
if RUNTIME_BUILD_ID != runtime_build_id():
    st.error("A new Climate Analyzer release is on disk, but this server is still running the previous build. Open Manage app → Reboot app once to activate the new release.")
    st.stop()

# Independent safety check for a stale palette module when runtime_identity
# was first imported after the deployment. This check precedes named imports.
from epw_climate_analyzer import chart_theme as _startup_chart_theme
from hashlib import sha256 as _startup_sha256
from pathlib import Path as _StartupPath
if (getattr(_startup_chart_theme,"_RUNTIME_SOURCE_SHA256",None)
        != _startup_sha256(_StartupPath(_startup_chart_theme.__file__).read_bytes()).hexdigest()
        or not all(hasattr(_startup_chart_theme,name) for name in (
            "metric_color","semantic_color_from_text","PASSIVE_STRATEGY_COLORS","climate_color_map",
        ))):
    st.error("The server retains an older Climate Analyzer colour module. Open Manage app → Reboot app once to load the current release.")
    st.stop()

from epw_climate_analyzer import byte_cache as _runtime_cache
from epw_climate_analyzer import memory_lifecycle as _runtime_memory
from epw_climate_analyzer import startup_runtime as _runtime_startup

# Do not reload the cache owner in place: existing functions can still hold
# its old MISS sentinel and pool objects. The R6 ownership migration requires
# one new process when an older build is already resident.
if any(getattr(module,attribute,None)!="MEM-PERF-R6" for module,attribute in (
    (_runtime_cache,"RUNTIME_CACHE_SCHEMA"),
    (_runtime_memory,"RUNTIME_MEMORY_SCHEMA"),
    (_runtime_startup,"RUNTIME_STARTUP_SCHEMA"),
)):
    st.error("Runtime ownership upgrade (MEM-PERF R6): reboot the app once via Manage app to start a consistent process. Refreshing the browser does not restart the server.")
    st.stop()
if (getattr(_runtime_memory,"RUNTIME_INVENTORY_SCHEMA",None)!="MEM-PERF-R13-HF2" or
    getattr(_runtime_cache,"RUNTIME_OWNERSHIP_SCHEMA",None)!="MEM-PERF-R12" or
    getattr(_runtime_startup,"RUNTIME_OPTIONAL_SCHEMA",None)!="MEM-PERF-R9" or
    getattr(_runtime_startup,"RUNTIME_DIAGNOSTICS_SCHEMA",None)!="MEM-PERF-R10"):
    st.error("MEM-PERF R12: reboot the app once via Manage app to activate session ownership.")
    st.stop()
from epw_climate_analyzer.byte_cache import bounded_cache,MIB

# Streamlit can retain imported package modules across an app-script hot deploy.
# Refresh the navigation contract only when it predates the P3 page.
from epw_climate_analyzer import ui_contract as _navigation_contract
if getattr(_navigation_contract,"RUNTIME_UI_SCHEMA",None)!="MEM-PERF-R6" or any(page not in _navigation_contract.NAVIGATION_PAGES for page in ("Outdoor Thermal Comfort","Report")):
    import importlib
    importlib.reload(_navigation_contract)

# A surviving pre-R6 parity module also owns process-global mutation targets.
# Never silently mix its old reload protocol with the new binding snapshots.
import sys as _runtime_sys
_loaded_parity=_runtime_sys.modules.get("epw_climate_analyzer.source_parity_runtime")
if _loaded_parity is not None:
    # sys.modules publishes a module before its body has finished executing.
    # Join Python's import lock for simultaneous cold browser sessions before
    # adjudicating schema compatibility. Do not eagerly import on a cold path.
    from importlib import import_module as _runtime_import_module
    _loaded_parity=_runtime_import_module("epw_climate_analyzer.source_parity_runtime")
if _loaded_parity is not None and (
    getattr(_loaded_parity,"RUNTIME_PARITY_SCHEMA",None)!="MEM-PERF-R6" or
    getattr(_loaded_parity,"RUNTIME_INVALIDATION_SCHEMA",None)!="MEM-PERF-R8"):

    st.error("Runtime ownership upgrade (MEM-PERF R8): reboot the app once via Manage app.")
    st.stop()

from epw_climate_analyzer.ui_contract import (
    APP_BROWSER_TITLE,
    APP_ENGINEERING_DISCLAIMER,
    APP_INDEPENDENCE_NOTICE,
    APP_INTRO,
    APP_NAME,
    APP_TAGLINE,
    NAVIGATION_KEY,
    NAVIGATION_PAGES,
    apply_queued_navigation,
    navigation_label,
    queue_navigation,
    queue_navigation_reset,
)
from epw_climate_analyzer.chart_theme import metric_color, semantic_color_from_text, PASSIVE_STRATEGY_COLORS, climate_color_map
from epw_climate_analyzer import sidebar_layout as _sidebar_layout


_MAP_DEPENDENCIES_LOADED = False
_GEOSPHERE_DEPENDENCIES_LOADED = False
_ANALYSIS_DEPENDENCIES_LOADED = False
_SOLAR_DEPENDENCIES_LOADED = False
_COMPARISON_DEPENDENCIES_LOADED = False


def _ensure_map_dependencies() -> None:
    """Load map/catalog dependencies only after the user selects Find climate."""
    global _MAP_DEPENDENCIES_LOADED
    global pd, folium, FastMarkerCluster, MarkerCluster, st_folium
    global download_station_epw, filter_station_catalog
    global catalog_runtime_summary, load_production_station_catalog, load_station_catalog_manifest, station_provenance_text
    global load_station_group_snapshot

    if _MAP_DEPENDENCIES_LOADED:
        return

    import pandas as pd
    from epw_climate_analyzer.startup_runtime import optional_import
    from importlib import import_module
    optional_import("Folium",lambda:import_module("streamlit_folium"))
    import folium
    from folium.plugins import FastMarkerCluster, MarkerCluster
    from streamlit_folium import st_folium
    from epw_climate_analyzer.climate_sources import download_station_epw, filter_station_catalog
    from epw_climate_analyzer.catalog_runtime import (
        catalog_runtime_summary,
        load_production_station_catalog,
        load_station_catalog_manifest,
        station_provenance_text,
    )
    from epw_climate_analyzer.station_group_snapshot import load_station_group_snapshot
    _MAP_DEPENDENCIES_LOADED = True


def _ensure_geosphere_dependencies() -> None:
    """Load GeoSphere adapter dependencies only when that source is selected."""
    global _GEOSPHERE_DEPENDENCIES_LOADED
    global pd
    global fetch_geosphere_metadata, geosphere_station_catalog, parse_geosphere_stations
    global supported_geosphere_parameter_mapping, fetch_geosphere_station_dataset
    global plan_geosphere_queries, estimate_geosphere_datapoints, provider_parameters_with_quality_flags

    if _GEOSPHERE_DEPENDENCIES_LOADED:
        return

    import pandas as pd
    from epw_climate_analyzer.geosphere import (
        estimate_request_datapoints as estimate_geosphere_datapoints,
        fetch_metadata as fetch_geosphere_metadata,
        fetch_station_dataset as fetch_geosphere_station_dataset,
        parse_stations as parse_geosphere_stations,
        plan_data_queries as plan_geosphere_queries,
        provider_parameters_with_quality_flags,
        station_catalog as geosphere_station_catalog,
        supported_parameter_mapping as supported_geosphere_parameter_mapping,
    )
    _GEOSPHERE_DEPENDENCIES_LOADED = True


def _bind_current_solar_functions() -> None:
    """Refresh the solar module and rebind globals after a Streamlit hot deploy.

    Scientific libraries are preloaded at startup. This helper binds the
    admitted application functions without reinitializing those libraries.
    """
    global add_solar_position, monthly_orientation_radiation, orientation_annual_radiation
    global orientation_tilt_matrix, surface_irradiance_series

    from epw_climate_analyzer.startup_runtime import current_runtime_guard
    runtime_module_guard=current_runtime_guard()
    current_solar = runtime_module_guard.ensure_current_solar_runtime()
    add_solar_position = current_solar.add_solar_position
    monthly_orientation_radiation = current_solar.monthly_orientation_radiation
    orientation_annual_radiation = current_solar.orientation_annual_radiation
    orientation_tilt_matrix = current_solar.orientation_tilt_matrix
    surface_irradiance_series = current_solar.surface_irradiance_series


def _ensure_analysis_dependencies(*, include_solar: bool, include_comparison: bool) -> None:
    """Load scientific/plotting dependencies only after an EPW analysis is requested."""
    global _ANALYSIS_DEPENDENCIES_LOADED, _SOLAR_DEPENDENCIES_LOADED, _COMPARISON_DEPENDENCIES_LOADED
    global pd, px
    global aggregate_sum, duration_curve, filter_by_months_and_hours, heatmap_default_statistic, heatmap_statistic_options, native_interval_hours, threshold_count_by_period
    global duration_chart, heatmap_chart, histogram_chart, temporal_heatmap_chart, GIVONI_MILNE_ZONES
    global matrix_heatmap, month_hour_heatmap, givoni_milne_zone_table, monthly_box_chart
    global multi_line_monthly, orientation_bar_chart, percentile_band_chart, profile_ribbon_chart
    global psychrometric_chart, scatter_chart, stacked_monthly_bar, sun_path_chart
    global sun_position_diagram, threshold_bar_chart, wind_rose_chart
    global add_degree_metrics, comfort_condition, dehumidification_condition, economizer_condition
    global humidification_condition, natural_ventilation_condition, night_flushing_condition
    global degree_metric_table, degree_metric_interpretation
    global passive_strategy_monthly, passive_strategy_table, rejection_reasons_for_nv, shading_condition
    global location_summary, parse_epw, quality_issues
    global data_quality_interpretation, degree_day_interpretation, hvac_interpretation
    global natural_ventilation_interpretation, psychrometric_interpretation, sky_interpretation
    global solar_interpretation, temperature_interpretation, variable_interpretation, wind_interpretation
    global DEFAULT_PRESSURE_PA, add_psychrometric_properties, pressure_from_altitude_m
    global aggregate_liquid_precipitation, aggregate_precipitation_duration, occurrence_hours, occurrence_records
    global annual_native_precipitation_peaks, annual_precipitation_indices, snow_season_indices
    global calculated_statistics_tables, climate_statistics_interpretation, extreme_day_summary
    global monthly_climate_summary, seasonal_climate_summary
    global add_solar_position, monthly_orientation_radiation, orientation_annual_radiation
    global orientation_tilt_matrix, surface_irradiance_series
    global ClimateDataset, choose_display_mode, climate_summary_metrics, comparison_interpretation
    global data_quality_matrix, difference_heatmap_chart, duration_comparison_chart
    global facade_radiation_comparison_chart, hdd_cdd_grouped_chart, heatmap_small_multiples
    global heating_cooling_season_timeline, monthly_box_compare_chart, monthly_difference_chart
    global monthly_profile_table, natural_ventilation_difference_heatmap, natural_ventilation_monthly_table
    global orientation_tilt_small_multiples, overlay_monthly_chart
    global passive_strategy_calendar_small_multiples, passive_strategy_stacked_comparison
    global psychrometric_comparison_chart, ranked_metric_chart, small_multiple_monthly_chart
    global solar_monthly_comparison, sun_path_comparison_chart, tilt_radiation_comparison_chart
    global wind_rose_small_multiples
    global OverlaySeries, available_resolution_labels, build_overlay_figure
    global native_resolution_minutes, validate_unit_families
    global available_years, filter_datetime_range, filter_year, with_time_basis
    global CHRONOLOGICAL, CALENDAR_PROFILE, INTERANNUAL_OVERLAY, display_period_labels, is_multiyear, time_basis

    if not _ANALYSIS_DEPENDENCIES_LOADED:
        import pandas as pd
        import plotly.express as px
        from epw_climate_analyzer.aggregations import (
            aggregate_sum,
            duration_curve,
            filter_by_months_and_hours,
            heatmap_default_statistic,
            heatmap_statistic_options,
            native_interval_hours,
            threshold_count_by_period,
        )
        # Streamlit reruns app.py without necessarily reimporting package code.
        # Refresh the small guard only on actual source change, not on each
        # script rerun. Keep its calculation-boundary contract validation.
        from epw_climate_analyzer.startup_runtime import current_runtime_guard
        runtime_module_guard=current_runtime_guard()
        runtime_module_guard.ensure_current_heatmap_runtime()
        runtime_module_guard.ensure_current_psychrometric_runtime()
        from epw_climate_analyzer.charts import (
            duration_chart,
            heatmap_chart,
            histogram_chart,
            temporal_heatmap_chart,
            GIVONI_MILNE_ZONES,
            matrix_heatmap,
            month_hour_heatmap,
            givoni_milne_zone_table,
            monthly_box_chart,
            multi_line_monthly,
            orientation_bar_chart,
            percentile_band_chart,
            profile_ribbon_chart,
            psychrometric_chart,
            scatter_chart,
            stacked_monthly_bar,
            sun_path_chart,
            sun_position_diagram,
            threshold_bar_chart,
            wind_rose_chart,
        )
        from epw_climate_analyzer.decisions import (
            add_degree_metrics,
            comfort_condition,
            dehumidification_condition,
            economizer_condition,
            humidification_condition,
            natural_ventilation_condition,
            night_flushing_condition,
            passive_strategy_monthly,
            passive_strategy_table,
            rejection_reasons_for_nv,
            shading_condition,
        )
        from epw_climate_analyzer.degree_metrics import degree_metric_interpretation, degree_metric_table
        from epw_climate_analyzer.epw_parser import location_summary, parse_epw, quality_issues
        from epw_climate_analyzer.interpretations import (
            data_quality_interpretation,
            degree_day_interpretation,
            hvac_interpretation,
            natural_ventilation_interpretation,
            psychrometric_interpretation,
            sky_interpretation,
            solar_interpretation,
            temperature_interpretation,
            variable_interpretation,
            wind_interpretation,
        )
        from epw_climate_analyzer.psychrometrics import (
            DEFAULT_PRESSURE_PA,
            add_psychrometric_properties,
            pressure_from_altitude_m,
        )
        from epw_climate_analyzer.statistics import (
            calculated_statistics_tables,
            climate_statistics_interpretation,
            extreme_day_summary,
            monthly_climate_summary,
            seasonal_climate_summary,
        )
        from epw_climate_analyzer.precipitation import (
            aggregate_liquid_precipitation,
            aggregate_precipitation_duration,
            annual_native_precipitation_peaks,
            annual_precipitation_indices,
            occurrence_hours,
            occurrence_records,
            snow_season_indices,
        )
        from epw_climate_analyzer.timeseries import (
            OverlaySeries,
            available_resolution_labels,
            build_overlay_figure,
            native_resolution_minutes,
            validate_unit_families,
        )
        from epw_climate_analyzer.temporal_filtering import (
            CALENDAR_PROFILE,
            CHRONOLOGICAL,
            INTERANNUAL_OVERLAY,
            available_years,
            display_period_labels,
            is_multiyear,
            filter_datetime_range,
            filter_year,
            time_basis,
            with_time_basis,
        )
        _ANALYSIS_DEPENDENCIES_LOADED = True

    if include_solar and not _SOLAR_DEPENDENCIES_LOADED:
        _bind_current_solar_functions()
        _SOLAR_DEPENDENCIES_LOADED = True
    elif include_solar:
        # Streamlit reruns may retain stale solar module objects on deploy.
        _bind_current_solar_functions()

    if include_comparison and not _COMPARISON_DEPENDENCIES_LOADED:
        from epw_climate_analyzer.comparison import (
            ClimateDataset,
            choose_display_mode,
            climate_summary_metrics,
            comparison_interpretation,
            data_quality_matrix,
            difference_heatmap_chart,
            duration_comparison_chart,
            facade_radiation_comparison_chart,
            hdd_cdd_grouped_chart,
            heatmap_small_multiples,
            heating_cooling_season_timeline,
            monthly_box_compare_chart,
            monthly_difference_chart,
            monthly_profile_table,
            natural_ventilation_difference_heatmap,
            natural_ventilation_monthly_table,
            orientation_tilt_small_multiples,
            overlay_monthly_chart,
            passive_strategy_calendar_small_multiples,
            passive_strategy_stacked_comparison,
            psychrometric_comparison_chart,
            ranked_metric_chart,
            small_multiple_monthly_chart,
            solar_monthly_comparison,
            sun_path_comparison_chart,
            tilt_radiation_comparison_chart,
            wind_rose_small_multiples,
        )
        _COMPARISON_DEPENDENCIES_LOADED = True


VARIABLES = {
    "Dry-bulb temperature": ("dry_bulb_temperature_c", "°C"),
    "Dry-bulb temperature minimum": ("dry_bulb_temperature_min_c", "°C"),
    "Dry-bulb temperature maximum": ("dry_bulb_temperature_max_c", "°C"),
    "Ground temperature 0.10 m": ("ground_temperature_0_10m_c", "°C"),
    "Ground temperature 0.20 m": ("ground_temperature_0_20m_c", "°C"),
    "Ground temperature 0.50 m": ("ground_temperature_0_50m_c", "°C"),
    "Dew-point temperature": ("dew_point_temperature_c", "°C"),
    "Relative humidity": ("relative_humidity_pct", "%"),
    "Humidity ratio": ("humidity_ratio_g_kg", "g/kg dry air"),
    "Moist-air enthalpy": ("moist_air_enthalpy_kj_kg", "kJ/kg dry air"),
    "Wet-bulb temperature": ("wet_bulb_temperature_c", "°C"),
    "Specific volume": ("specific_volume_m3_kg", "m³/kg dry air"),
    "Moist-air density": ("moist_air_density_kg_m3", "kg/m³"),
    "Station pressure": ("atmospheric_station_pressure_pa", "Pa"),
    "Global horizontal radiation": ("global_horizontal_radiation_wh_m2", "Wh/m²"),
    "Direct normal radiation": ("direct_normal_radiation_wh_m2", "Wh/m²"),
    "Diffuse horizontal radiation": ("diffuse_horizontal_radiation_wh_m2", "Wh/m²"),
    "Diffuse radiation fraction": ("diffuse_radiation_fraction_pct", "%"),
    "Total POA": ("poa_global_wh_m2","Wh/m²"),
    "Direct POA": ("poa_direct_wh_m2","Wh/m²"),
    "Sky diffuse POA": ("poa_sky_diffuse_wh_m2","Wh/m²"),
    "Ground-reflected POA": ("poa_ground_diffuse_wh_m2","Wh/m²"),
    "Global horizontal illuminance": ("global_horizontal_illuminance_lux", "lux"),
    "Direct normal illuminance": ("direct_normal_illuminance_lux", "lux"),
    "Diffuse horizontal illuminance": ("diffuse_horizontal_illuminance_lux", "lux"),
    "Wind speed": ("wind_speed_m_s", "m/s"),
    "Wind direction": ("wind_direction_deg", "deg"),
    "Wind gust speed": ("wind_gust_speed_m_s", "m/s"),
    "Wind gust direction": ("wind_gust_direction_deg", "deg"),
    "Total sky cover": ("total_sky_cover_tenths", "tenths"),
    "Opaque sky cover": ("opaque_sky_cover_tenths", "tenths"),
    "Liquid precipitation depth": ("liquid_precipitation_depth_mm", "mm"),
    "Precipitation duration": ("precipitation_duration_min", "min"),
    "Snow depth": ("snow_depth_cm", "cm"),
    "Sunshine duration": ("sunshine_duration_s", "s"),
}


PSYCHROMETRIC_COLOR_METRICS = {
    "Month": (None, "Month"),
    "Frequency": (None, "Frequency [h]"),
    "Dry-bulb temperature": ("dry_bulb_temperature_c", "Dry-bulb temperature [°C]"),
    "Relative humidity": ("relative_humidity_pct", "Relative humidity [%]"),
    "Humidity ratio": ("humidity_ratio_g_kg", "Moisture content [g/kg]"),
    "Moist-air enthalpy": ("moist_air_enthalpy_kj_kg", "Enthalpy [kJ/kg]"),
    "Wet-bulb temperature": ("wet_bulb_temperature_c", "Wet-bulb temperature [°C]"),
    "Global horizontal radiation": ("global_horizontal_radiation_wh_m2", "GHI [Wh/m²]"),
    "Direct normal radiation": ("direct_normal_radiation_wh_m2", "DNI [Wh/m²]"),
    "Diffuse horizontal radiation": ("diffuse_horizontal_radiation_wh_m2", "DHI [Wh/m²]"),
    "Wind speed": ("wind_speed_m_s", "Wind speed [m/s]"),
    "Wind direction": ("wind_direction_deg", "Wind direction [deg]"),
    "Total sky cover": ("total_sky_cover_tenths", "Total sky cover [tenths]"),
    "Opaque sky cover": ("opaque_sky_cover_tenths", "Opaque sky cover [tenths]"),
}

PSYCHROMETRIC_METRIC_LINES = [
    "Dry-bulb temperature",
    "Humidity ratio",
    "Relative humidity",
    "Wet-bulb temperature",
    "Vapour pressure",
    "Specific volume",
    "Enthalpy",
]

MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}

WIND_DIRECTION_FROM_NOTE = (
    "Wind direction uses the meteorological FROM convention: N / 0° means wind coming from the north, "
    "E / 90° means wind coming from the east. Wind roses and direction histograms use this same convention."
)


def _render_page_shell():
    st.set_page_config(page_title=APP_BROWSER_TITLE, layout="wide", page_icon="🌦️")

    # Hidden machine-readable deployment identity.  The live browser audit compares
    # this source-derived fingerprint with the exact checked-out source set before a
    # deployment is considered current.  The semantic GHI colour is included as a
    # direct visual-contract sentinel for VIS-0.1.
    runtime_ghi_color = metric_color("global_horizontal_radiation_wh_m2")
    st.markdown(
        (
            '<span id="climate-analyzer-runtime-build" '
            f'data-runtime-build="{html.escape(RUNTIME_BUILD_ID, quote=True)}" '
            f'data-ghi-color="{html.escape(runtime_ghi_color, quote=True)}" '
            'aria-hidden="true" style="display:none"></span>'
        ),
        unsafe_allow_html=True,
    )

    # Streamlit 1.63 renders the file-uploader size/type hint with a 0.6-alpha
    # foreground color that fails WCAG AA contrast on the default light background.
    # Inherit the surrounding instruction color through a stable Streamlit test id;
    # do not bind this override to generated Emotion class names.
    st.markdown(
        """
        <style>
        [data-testid="stFileUploaderDropzoneInstructions"] span {
            color: inherit !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@bounded_cache(name="epw_analysis",max_bytes=32*MIB,max_entries=4,ttl=3600,scope="session")
def load_epw_from_bytes(
    file_name: str,
    payload: bytes,
    pressure_mode: str,
    custom_pressure_pa: float | None,
    include_psychrometrics: bool = True,
    include_solar: bool = True,
) -> tuple[object, pd.DataFrame, list[object]]:
    """Load an EPW file, calculate only needed derived variables and return cached objects.

    Expensive calculations are controlled by page-level flags. This keeps wind,
    sky and data-quality pages responsive by skipping optional derivations they
    do not need. The Temperature page opts into psychrometrics because its
    variable explorer exposes wet-bulb temperature.
    """
    epw = parse_epw(BytesIO(payload))
    data = add_degree_metrics(epw.data)

    if pressure_mode == "Normal pressure: 101325 Pa":
        fallback_pressure = DEFAULT_PRESSURE_PA
    elif pressure_mode == "Altitude-derived standard atmosphere pressure":
        fallback_pressure = pressure_from_altitude_m(epw.location.elevation_m)
    elif pressure_mode == "Custom constant pressure":
        fallback_pressure = float(custom_pressure_pa or DEFAULT_PRESSURE_PA)
    else:
        valid = pd.to_numeric(data["atmospheric_station_pressure_pa"], errors="coerce").dropna()
        fallback_pressure = (
            float(valid.median())
            if not valid.empty
            else pressure_from_altitude_m(float(epw.location.elevation_m or 0.0))
        )

    if include_psychrometrics:
        data = add_psychrometric_properties(data, fallback_pressure_pa=fallback_pressure)
    if include_solar:
        # The site metadata accompanies cached solar positions so all annual
        # reference curves survive weather filtering and a Streamlit redeploy.
        data = add_solar_position(data, epw.location)

    issues = quality_issues(data)
    return epw, data, issues


def page_derivation_flags(page: str) -> tuple[bool, bool]:
    """Return whether the selected page needs psychrometric and solar columns."""
    pages_requiring_psychrometrics = {
        "Overview",
        "Report",
        "Temperature",
        "Humidity and Psychrometrics",
        "Wind and Ventilation",
        "Time Series and Overlay",
        "Natural Ventilation",
        "HVAC and Passive Design",
        "Outdoor Thermal Comfort",
        "Compare Climates",
    }
    pages_requiring_solar = {
        "Overview",
        "Report",
        "Solar and Radiation",
        "Shading analysis",
        "Outdoor Thermal Comfort",
        "Compare Climates",
    }
    return page in pages_requiring_psychrometrics, page in pages_requiring_solar




def set_active_climate_file(name: str, payload: bytes, source: str) -> None:
    """Store the selected EPW payload and open the summary view."""
    from epw_climate_analyzer.climate_sources import ClimateFilePayload

    from epw_climate_analyzer.epw_lifecycle import track,phase_start,phase_end
    phase=phase_start()
    st.session_state["active_climate_file"] = ClimateFilePayload(name=name, payload=payload, source=source)
    track("active EPW payload",st.session_state["active_climate_file"])
    st.session_state.pop("active_canonical_climate", None)
    from epw_climate_analyzer.memory_lifecycle import dataset_changed
    dataset_changed(st.session_state)
    queue_navigation(st.session_state, "Overview")
    phase_end(phase,"EPW activation and previous source cleanup")


def set_active_canonical_climate(dataset: object) -> None:
    """Store a provider-neutral canonical historical dataset for analysis."""
    from epw_climate_analyzer.climate_model import CanonicalClimateDataset

    if not isinstance(dataset, CanonicalClimateDataset):
        raise TypeError("Expected CanonicalClimateDataset for historical climate activation.")
    st.session_state["active_canonical_climate"] = dataset
    # Bounded weak references only: measure provider dataset release without
    # introducing a second owner or changing any scientific arrays.
    from epw_climate_analyzer.epw_lifecycle import track
    track("active canonical dataset",dataset)
    track("active canonical source frame",dataset.data)
    st.session_state.pop("active_climate_file", None)
    from epw_climate_analyzer.memory_lifecycle import dataset_changed
    dataset_changed(st.session_state)
    from epw_climate_analyzer.engine_analysis import is_engine_dataset
    queue_navigation(st.session_state, "Overview" if is_engine_dataset(dataset) else "Temperature")


def get_active_climate_file() -> ClimateFilePayload | None:
    """Return the currently selected EPW payload from Streamlit session state."""
    value = st.session_state.get("active_climate_file")
    if value is None:
        return None
    from epw_climate_analyzer.climate_sources import ClimateFilePayload

    return value if isinstance(value, ClimateFilePayload) else None


def get_active_canonical_climate():
    """Return the active provider-neutral historical dataset, if any."""
    value = st.session_state.get("active_canonical_climate")
    if value is None:
        return None
    from epw_climate_analyzer.climate_model import CanonicalClimateDataset

    return value if isinstance(value, CanonicalClimateDataset) else None


def clear_active_climate_file() -> None:
    """Remove every active climate source and reset navigation."""
    st.session_state.pop("active_climate_file", None)
    st.session_state.pop("active_canonical_climate", None)
    from epw_climate_analyzer.memory_lifecycle import dataset_changed
    dataset_changed(st.session_state)
    queue_navigation_reset(st.session_state)



GEOSPHERE_METADATA_CACHE_TTL_SECONDS = 18 * 60 * 60


@bounded_cache(name="geosphere_metadata",max_bytes=8*MIB,max_entries=2,ttl=GEOSPHERE_METADATA_CACHE_TTL_SECONDS)
def _cached_geosphere_metadata_bundle(resource_id: str) -> tuple:
    """Cache GeoSphere metadata and its normalized station capability index.

    The resource id is part of the Streamlit cache key so a future resource
    migration cannot silently reuse a metadata snapshot from another dataset.
    The cache contains metadata only; no measurement endpoint is called here.
    """
    from epw_climate_analyzer.geosphere import (
        GEOSPHERE_RESOURCE_ID,
        fetch_metadata,
        parse_parameters,
        parse_stations,
        station_catalog,
        station_parameter_capability_index,
        supported_parameter_mapping,
    )

    if str(resource_id) != GEOSPHERE_RESOURCE_ID:
        raise ValueError(f"Unsupported GeoSphere metadata resource: {resource_id}")
    metadata = fetch_metadata()
    return (
        metadata,
        supported_parameter_mapping(metadata),
        parse_stations(metadata),
        station_catalog(metadata),
        station_parameter_capability_index(metadata),
        parse_parameters(metadata),
    )


def cached_geosphere_metadata_bundle() -> tuple:
    """Return the current resource-keyed GeoSphere metadata bundle."""
    from epw_climate_analyzer.geosphere import GEOSPHERE_RESOURCE_ID

    return _cached_geosphere_metadata_bundle(GEOSPHERE_RESOURCE_ID)


def cached_geosphere_metadata() -> dict:
    """Compatibility accessor for callers that only need raw metadata."""
    return cached_geosphere_metadata_bundle()[0]


@bounded_cache(name="station_catalog",max_bytes=48*MIB,max_entries=1,resource=True,singleflight=True)
def _cached_station_catalog_by_identity(catalog_version: str, catalog_sha256: str) -> pd.DataFrame:
    """Load one reviewed catalog snapshot under an immutable cache identity."""
    from epw_climate_analyzer.catalog_runtime import load_production_station_catalog

    catalog = load_production_station_catalog()
    if catalog.empty:
        return catalog

    actual_version = str(catalog["catalog_version"].iloc[0])
    actual_sha256 = str(catalog["catalog_sha256"].iloc[0])
    if actual_version != catalog_version or actual_sha256 != catalog_sha256:
        raise RuntimeError(
            "Station catalog cache identity mismatch: "
            f"expected {catalog_version}/{catalog_sha256}, "
            f"loaded {actual_version}/{actual_sha256}."
        )
    return catalog


def cached_station_catalog() -> pd.DataFrame:
    """Return the current reviewed catalog through a call-site-safe public API.

    The public helper is intentionally uncached and has no cache-key arguments.
    It reads the current manifest on every rerun and delegates to the internal
    cached function keyed by catalog version and byte-level SHA. This preserves
    stale-cache protection across redeploys without leaking cache mechanics into
    Find climate, Compare climates, or future UI call-sites.
    """
    from epw_climate_analyzer.catalog_runtime import load_station_catalog_manifest

    manifest = load_station_catalog_manifest()
    return _cached_station_catalog_by_identity(manifest.catalog_version, manifest.csv_sha256)


def _onebuilding_map_cache_key(
    catalog_identity: str,
    search_text: str,
    countries: list[str],
    datasets: list[str],
) -> str:
    """Return a deterministic identity for one immutable OneBuilding map/filter state."""
    country_key = ",".join(sorted(str(value).strip() for value in countries if str(value).strip()))
    dataset_key = ",".join(sorted(str(value).strip() for value in datasets if str(value).strip()))
    return f"{catalog_identity}|q={search_text.strip().casefold()}|c={country_key}|d={dataset_key}"


@bounded_cache(name="station_group_snapshot",max_bytes=16*MIB,max_entries=1,resource=True)
def _cached_station_group_snapshot(catalog_version: str, catalog_sha256: str) -> pd.DataFrame:
    """Load the release-time physical-station snapshot once per immutable catalog identity."""
    return load_station_group_snapshot(catalog_version, catalog_sha256)


@bounded_cache(name="station_filter_options",max_bytes=1*MIB,max_entries=4,resource=True)
def _cached_catalog_filter_options(catalog_identity: str, _catalog: pd.DataFrame) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Cache stable country/dataset selector values for one reviewed catalog snapshot."""
    countries = tuple(sorted(value for value in _catalog["country"].dropna().unique().tolist() if str(value).strip()))
    datasets = tuple(sorted(value for value in _catalog["dataset"].dropna().unique().tolist() if str(value).strip()))
    return countries, datasets


@bounded_cache(name="filtered_station_groups",max_bytes=16*MIB,max_entries=4,resource=True,scope="session")
def _cached_grouped_station_catalog(map_cache_key: str, _catalog: pd.DataFrame) -> pd.DataFrame:
    """Cache filtered physical-station grouping; the unfiltered route uses the release snapshot."""
    return grouped_station_catalog(_catalog)



@bounded_cache(name="station_group_options",max_bytes=4*MIB,max_entries=4,scope="session")
def _cached_station_group_options(
    map_cache_key: str,
    limit: int,
    _station_groups: pd.DataFrame,
) -> dict[str, str]:
    """Cache the manual station-group selector derived from the same immutable groups."""
    return station_group_options_from_groups(_station_groups, limit=limit)


@bounded_cache(name="station_markers",max_bytes=8*MIB,max_entries=4,scope="session")
def _cached_station_marker_payload(
    map_cache_key: str,
    _station_groups: pd.DataFrame,
) -> list[list[object]]:
    """Cache the compact browser marker payload for one immutable map/filter state."""
    return station_marker_payload(_station_groups)


@bounded_cache(name="station_group_rows",max_bytes=4*MIB,max_entries=64,scope="session")
def _cached_catalog_rows_for_station_group(
    map_cache_key: str,
    station_group_id: str,
    _catalog: pd.DataFrame,
    _station_group: object,
) -> pd.DataFrame:
    """Cache one station group's climate rows for the exact catalog/filter identity."""
    return catalog_rows_for_station_group(_catalog, _station_group)


def station_options_from_catalog(catalog: pd.DataFrame, limit: int = 10000) -> dict[str, str]:
    """Return cached station-list labels for the right-panel selectors."""
    options: dict[str, str] = {}
    for _, row in catalog.head(limit).iterrows():
        options[station_label(row)] = str(row["station_id"])
    return options


def station_label(row: pd.Series) -> str:
    """Return a compact human-readable label for a weather station."""
    region = f", {row.get('region', '')}" if str(row.get("region", "")).strip() else ""
    dataset = f" [{row.get('dataset', '')}]" if str(row.get("dataset", "")).strip() else ""
    return f"{row['name']} — {row['country']}{region}{dataset}"


def station_tooltip(row: pd.Series) -> str:
    """Return a stable tooltip that can be parsed after a map marker click."""
    return f"station_id={row['station_id']} | {station_label(row)}"



def station_group_id(row: pd.Series) -> str:
    """Return a stable group identifier for all climates belonging to one physical station.

    Climate.OneBuilding may contain several EPW climates for the same physical
    station, for example from different source datasets or periods. The map must
    show one station bubble and let the user choose the climate after selecting
    that bubble. The grouping key therefore combines the normalized station name,
    country, and rounded coordinates.
    """
    name = str(row.get("name", "")).strip().lower()
    country = str(row.get("country", "")).strip().lower()
    try:
        lat = round(float(row.get("latitude")), 4)
        lon = round(float(row.get("longitude")), 4)
    except Exception:
        lat, lon = 0.0, 0.0
    return f"{country}|{name}|{lat:.4f}|{lon:.4f}"


def _limited_distinct_text(values: pd.Series, limit: int) -> str:
    items = sorted({str(value).strip() for value in values.dropna().tolist() if str(value).strip()})
    return ", ".join(items[:limit])


def grouped_station_catalog(catalog: pd.DataFrame) -> pd.DataFrame:
    """Return one compact row per physical station without copying the full catalog."""
    if catalog.empty:
        return pd.DataFrame()

    lat_key = pd.to_numeric(catalog["latitude"], errors="coerce").round(4).rename("_lat_key")
    lon_key = pd.to_numeric(catalog["longitude"], errors="coerce").round(4).rename("_lon_key")
    country_key = catalog["country"].astype("string").fillna("").str.strip().str.lower().rename("_country_key")
    name_key = catalog["name"].astype("string").fillna("").str.strip().str.lower().rename("_name_key")
    valid = lat_key.notna() & lon_key.notna()
    if not bool(valid.any()):
        return pd.DataFrame()

    # Project only the seven columns needed for grouping. This bounds the
    # temporary table even when the reviewed catalog contains 98k climate rows.
    base = catalog.loc[
        valid,
        ["name", "country", "region", "dataset", "latitude", "longitude", "elevation_m"],
    ]
    grouped = base.groupby(
        [
            country_key.loc[valid],
            name_key.loc[valid],
            lat_key.loc[valid],
            lon_key.loc[valid],
        ],
        sort=False,
        observed=True,
        dropna=False,
    )
    summary = grouped.agg(
        name=("name", "first"),
        country=("country", "first"),
        region=("region", lambda values: _limited_distinct_text(values, 3)),
        dataset=("dataset", lambda values: _limited_distinct_text(values, 4)),
        latitude=("latitude", "first"),
        longitude=("longitude", "first"),
        elevation_m=("elevation_m", "first"),
        climate_count=("name", "size"),
    ).reset_index()

    summary["station_group_id"] = (
        summary["_country_key"].astype(str)
        + "|"
        + summary["_name_key"].astype(str)
        + "|"
        + summary["_lat_key"].map(lambda value: f"{float(value):.4f}")
        + "|"
        + summary["_lon_key"].map(lambda value: f"{float(value):.4f}")
    )
    return summary[
        [
            "station_group_id",
            "name",
            "country",
            "region",
            "dataset",
            "latitude",
            "longitude",
            "elevation_m",
            "climate_count",
            "_country_key",
            "_name_key",
            "_lat_key",
            "_lon_key",
        ]
    ]


def station_group_options_from_groups(groups: pd.DataFrame, limit: int = 10000) -> dict[str, str]:
    """Return manual-selector labels from an already grouped station table."""
    options: dict[str, str] = {}
    for _, row in groups.head(limit).iterrows():
        count = int(row.get("climate_count", 1))
        suffix = f" ({count} climates)" if count != 1 else " (1 climate)"
        region = f", {row.get('region', '')}" if str(row.get("region", "")).strip() else ""
        options[f"{row['name']} — {row['country']}{region}{suffix}"] = str(row["station_group_id"])
    return options


def station_group_options_from_catalog(catalog: pd.DataFrame, limit: int = 10000) -> dict[str, str]:
    """Compatibility wrapper for callers that have not already grouped the catalog."""
    return station_group_options_from_groups(grouped_station_catalog(catalog), limit=limit)


def climate_option_label(row: pd.Series) -> str:
    """Return a label for one available climate within a selected station group."""
    dataset = str(row.get("dataset", "")).strip() or "Unknown dataset"
    source = str(row.get("source", "")).strip() or "Climate.OneBuilding"
    region = str(row.get("region", "")).strip()
    elevation = row.get("elevation_m", "")
    try:
        elevation_text = f", {float(elevation):.0f} m"
    except Exception:
        elevation_text = ""
    region_text = f", {region}" if region else ""
    return f"{dataset}{region_text}{elevation_text} — {source}"


def station_group_tooltip(row: pd.Series) -> str:
    """Return a tooltip that can be parsed after a grouped station marker click."""
    return f"station_group_id={row['station_group_id']} | {row['name']} — {row['country']}"


def station_catalog_grouped_map(
    station_groups: pd.DataFrame,
    selected_group_id: str | None = None,
    center: list[float] | None = None,
    zoom: int = 8,
) -> folium.Map:
    """Build the close-zoom map with one clickable violet bubble per station.

    Each bubble represents one physical station. If that station has several
    climate files, the bubble remains single and the climate list is shown in the
    right-hand panel after clicking it.
    """
    center_lat = float(station_groups["latitude"].mean()) if center is None and not station_groups.empty else (center[0] if center else 20.0)
    center_lon = float(station_groups["longitude"].mean()) if center is None and not station_groups.empty else (center[1] if center else 0.0)
    fmap = folium.Map(location=[center_lat, center_lon], zoom_start=int(zoom), tiles="OpenStreetMap", control_scale=True)

    for _, row in station_groups.iterrows():
        group_id = str(row["station_group_id"])
        is_selected = group_id == str(selected_group_id)
        color = "#ef4444" if is_selected else "#7c3aed"
        radius = 9 if is_selected else 6
        count = int(row.get("climate_count", 1))
        popup_html = (
            f"<b>{row['name']}</b><br>"
            f"Country: {row.get('country', '')}<br>"
            f"Region: {row.get('region', '')}<br>"
            f"Available climates: {count}<br>"
            f"<small>Click this station bubble, then choose the required climate in the right panel.</small>"
        )
        folium.CircleMarker(
            location=[float(row["latitude"]), float(row["longitude"])],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            weight=2 if is_selected else 1,
            popup=folium.Popup(popup_html, max_width=360),
            tooltip=station_group_tooltip(row),
        ).add_to(fmap)

    return fmap


def _map_text(value: object) -> str:
    """Return HTML-safe text for station-map popups and JavaScript payloads."""
    if value is None or pd.isna(value):
        return ""
    return html.escape(str(value), quote=True)


def station_catalog_fast_map(catalog: pd.DataFrame, center: list[float] | None = None, zoom: int = 2) -> folium.Map:
    """Build the original fast aggregated overview for station catalogs.

    This function is retained for compatibility, but the UI now uses
    ``station_catalog_fast_selectable_map`` so that the same clustered visual
    style also supports clickable station bubbles at close zoom levels.
    """
    center_lat = float(catalog["latitude"].mean()) if center is None and not catalog.empty else (center[0] if center else 20.0)
    center_lon = float(catalog["longitude"].mean()) if center is None and not catalog.empty else (center[1] if center else 0.0)
    fmap = folium.Map(location=[center_lat, center_lon], zoom_start=int(zoom), tiles="OpenStreetMap", control_scale=True)
    points = (
        catalog[["latitude", "longitude"]]
        .dropna()
        .astype(float)
        .values
        .tolist()
    )
    if points:
        FastMarkerCluster(points, name=f"Station clusters ({len(points):,})").add_to(fmap)
    folium.LayerControl().add_to(fmap)
    return fmap


def station_marker_payload(station_groups: pd.DataFrame) -> list[list[object]]:
    """Return the minimal stable marker payload needed by the browser map.

    The right-hand station panel owns rich metadata.  The map therefore sends
    only coordinates, a positional station index and a short label.  This keeps
    the world-map transfer bounded while preserving exact click resolution.
    """
    payload: list[list[object]] = []
    if station_groups.empty:
        return payload
    columns = list(station_groups.columns)
    lat_idx = columns.index("latitude")
    lon_idx = columns.index("longitude")
    name_idx = columns.index("name")
    country_idx = columns.index("country")
    for station_idx, row in enumerate(station_groups.itertuples(index=False, name=None)):
        try:
            lat = float(row[lat_idx])
            lon = float(row[lon_idx])
        except (TypeError, ValueError):
            continue
        if pd.isna(lat) or pd.isna(lon):
            continue
        name = _map_text(row[name_idx])
        country = _map_text(row[country_idx])
        label = f"{name} — {country}" if country else name
        payload.append([lat, lon, int(station_idx), label])
    return payload


def station_catalog_persistent_map_layers(
    station_groups: pd.DataFrame,
    marker_payload: list[list[object]] | None = None,
    center: list[float] | None = None,
    zoom: int = 2,
    detail_zoom_threshold: int = 8,
) -> tuple[folium.Map, folium.FeatureGroup]:
    """Build a lightweight base map plus a dynamically managed marker layer.

    ``streamlit-folium`` keeps the mounted Leaflet map alive when marker data are
    supplied via ``feature_group_to_add``.  The feature-group string is compared
    in the browser, so an unchanged station layer is not recreated after a
    station click.  A fresh Python Folium base object is still used on every
    rerun to avoid mutable-JS identifier reuse.
    """
    center_lat = float(station_groups["latitude"].mean()) if center is None and not station_groups.empty else (center[0] if center else 20.0)
    center_lon = float(station_groups["longitude"].mean()) if center is None and not station_groups.empty else (center[1] if center else 0.0)
    fmap = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=int(zoom),
        tiles="OpenStreetMap",
        control_scale=True,
        prefer_canvas=True,
    )
    feature_group = folium.FeatureGroup(name="Climate stations", overlay=True, control=False)
    data = marker_payload if marker_payload is not None else station_marker_payload(station_groups)
    callback = """
    function (row) {
        var marker = L.circleMarker(new L.LatLng(row[0], row[1]), {
            radius: 6,
            color: '#7c3aed',
            fillColor: '#7c3aed',
            fillOpacity: 0.86,
            weight: 1
        });
        marker.bindTooltip('station_idx=' + row[2] + ' | ' + row[3], {sticky: true});
        return marker;
    }
    """
    if data:
        FastMarkerCluster(
            data,
            callback=callback,
            name=f"Station clusters ({len(data):,})",
            disableClusteringAtZoom=int(detail_zoom_threshold),
            spiderfyOnMaxZoom=True,
            showCoverageOnHover=False,
            chunkedLoading=True,
        ).add_to(feature_group)
    return fmap, feature_group


def station_catalog_fast_selectable_map(
    station_groups: pd.DataFrame,
    selected_group_id: str | None = None,
    center: list[float] | None = None,
    zoom: int = 2,
    detail_zoom_threshold: int = 8,
) -> folium.Map:
    """Compatibility wrapper returning a standalone selectable Folium map."""
    fmap, marker_group = station_catalog_persistent_map_layers(
        station_groups,
        center=center,
        zoom=zoom,
        detail_zoom_threshold=detail_zoom_threshold,
    )
    marker_group.add_to(fmap)
    return fmap


def station_group_from_tooltip(station_groups: pd.DataFrame, tooltip: str | None) -> pd.Series | None:
    """Resolve a clicked grouped station tooltip to a station-group row."""
    if not tooltip:
        return None
    if "station_idx=" in tooltip:
        raw = tooltip.split("station_idx=", 1)[1].split(" | ", 1)[0].strip()
        try:
            station_idx = int(raw)
        except ValueError:
            return None
        if 0 <= station_idx < len(station_groups):
            return station_groups.iloc[station_idx]
        return None
    if "station_group_id=" not in tooltip:
        return None
    group_id = tooltip.split("station_group_id=", 1)[1].split(" | ", 1)[0].strip()
    matches = station_groups[station_groups["station_group_id"].astype(str) == group_id]
    if matches.empty:
        return None
    return matches.iloc[0]


def catalog_rows_for_station_group(catalog: pd.DataFrame, station_group: object) -> pd.DataFrame:
    """Return climates for one station using coordinate-first bounded filtering."""
    if catalog.empty or station_group is None:
        return pd.DataFrame()

    if isinstance(station_group, pd.Series):
        group = station_group
    elif isinstance(station_group, dict):
        group = pd.Series(station_group)
    else:
        # Compatibility path for an old textual group id. It is not used by the
        # production UI; resolve it once through the compact grouped table.
        groups = grouped_station_catalog(catalog)
        matches = groups[groups["station_group_id"].astype(str) == str(station_group)]
        if matches.empty:
            return pd.DataFrame()
        group = matches.iloc[0]

    target_lat = float(group.get("_lat_key", round(float(group.get("latitude")), 4)))
    target_lon = float(group.get("_lon_key", round(float(group.get("longitude")), 4)))
    lat = pd.to_numeric(catalog["latitude"], errors="coerce").round(4)
    lon = pd.to_numeric(catalog["longitude"], errors="coerce").round(4)
    candidates = catalog.loc[lat.eq(target_lat) & lon.eq(target_lon)]
    if candidates.empty:
        return pd.DataFrame()

    target_name = str(group.get("_name_key", group.get("name", ""))).strip().lower()
    target_country = str(group.get("_country_key", group.get("country", ""))).strip().lower()
    names = candidates["name"].astype("string").fillna("").str.strip().str.lower()
    countries = candidates["country"].astype("string").fillna("").str.strip().str.lower()
    return candidates.loc[names.eq(target_name) & countries.eq(target_country)].copy()


def _map_state_center(map_state: dict | None) -> list[float] | None:
    """Extract a [lat, lon] center from a streamlit-folium state dictionary."""
    if not isinstance(map_state, dict):
        return None
    center = map_state.get("center")
    if isinstance(center, dict) and "lat" in center and "lng" in center:
        return [float(center["lat"]), float(center["lng"])]
    if isinstance(center, (list, tuple)) and len(center) >= 2:
        return [float(center[0]), float(center[1])]
    return None


def _map_state_zoom(map_state: dict | None) -> int | None:
    """Extract the current zoom level from a streamlit-folium state dictionary."""
    if not isinstance(map_state, dict):
        return None
    zoom = map_state.get("zoom")
    if zoom is None:
        return None
    try:
        return int(zoom)
    except Exception:
        return None


def _map_state_bounds(map_state: dict | None) -> tuple[float, float, float, float] | None:
    """Extract south, west, north and east bounds from streamlit-folium state."""
    if not isinstance(map_state, dict):
        return None
    bounds = map_state.get("bounds")
    if not bounds:
        return None
    try:
        if isinstance(bounds, dict):
            sw = bounds.get("_southWest") or bounds.get("southWest") or bounds.get("southwest")
            ne = bounds.get("_northEast") or bounds.get("northEast") or bounds.get("northeast")
            if isinstance(sw, dict) and isinstance(ne, dict):
                return float(sw["lat"]), float(sw["lng"]), float(ne["lat"]), float(ne["lng"])
        if isinstance(bounds, (list, tuple)) and len(bounds) >= 2:
            sw, ne = bounds[0], bounds[1]
            return float(sw[0]), float(sw[1]), float(ne[0]), float(ne[1])
    except Exception:
        return None
    return None


def update_station_map_view_state(map_state: dict | None) -> None:
    """Persist the current map center, zoom and bounds across reruns.

    This prevents the map from jumping back to the world view after a station is
    clicked or after switching between fast overview and detailed markers.
    """
    center = _map_state_center(map_state)
    zoom = _map_state_zoom(map_state)
    bounds = _map_state_bounds(map_state)
    if center is not None:
        st.session_state["station_map_center"] = center
    if zoom is not None:
        st.session_state["station_map_zoom"] = zoom
    if bounds is not None:
        st.session_state["station_map_bounds"] = bounds


def filter_groups_to_bounds(
    station_groups: pd.DataFrame,
    bounds: tuple[float, float, float, float] | None,
    margin_fraction: float = 0.15,
) -> pd.DataFrame:
    """Return station groups within the current map bounds plus a margin."""
    if station_groups.empty or bounds is None:
        return station_groups
    south, west, north, east = bounds
    lat_margin = max((north - south) * margin_fraction, 0.05)
    lon_margin = max((east - west) * margin_fraction, 0.05)
    south -= lat_margin
    north += lat_margin
    west -= lon_margin
    east += lon_margin
    mask = (
        station_groups["latitude"].astype(float).between(south, north)
        & station_groups["longitude"].astype(float).between(west, east)
    )
    return station_groups[mask].copy()

def render_geosphere_source() -> None:
    """Render GeoSphere Austria historical station selection and bounded loading."""
    _ensure_geosphere_dependencies()
    st.subheader("GeoSphere Austria — measured historical station data")
    st.caption(
        "Quality-checked `klima-v2-10min` observations are loaded directly from the official GeoSphere Austria Dataset API. "
        "Timestamps remain real UTC historical timestamps; the data are not converted to an EPW typical year."
    )
    try:
        metadata, supported, stations, catalog, capability_index, parameter_metadata = cached_geosphere_metadata_bundle()
    except Exception as exc:
        st.error(f"GeoSphere metadata could not be loaded or validated: {exc}")
        return

    col_filter1, col_filter2 = st.columns([2, 1])
    search = col_filter1.text_input("Search GeoSphere station", value="", key="geosphere_station_search")
    states = sorted(value for value in catalog["state"].dropna().astype(str).unique().tolist() if value.strip())
    selected_states = col_filter2.multiselect("Federal states / regions", states, default=[], key="geosphere_station_states")
    filtered = catalog.copy()
    if search.strip():
        needle = search.strip().lower()
        mask = (
            filtered["name"].astype(str).str.lower().str.contains(needle, regex=False)
            | filtered["station_id"].astype(str).str.lower().str.contains(needle, regex=False)
            | filtered["state"].astype(str).str.lower().str.contains(needle, regex=False)
        )
        filtered = filtered[mask]
    if selected_states:
        filtered = filtered[filtered["state"].isin(selected_states)]
    st.caption(f"Visible GeoSphere stations after filters: {len(filtered):,} of {len(catalog):,}")
    if filtered.empty:
        st.warning("No GeoSphere stations match the current filter.")
        return

    station_by_id = {station.station_id: station for station in stations}
    option_ids = [str(value) for value in filtered["station_id"].tolist() if str(value) in station_by_id]
    if not option_ids:
        st.error("GeoSphere metadata contain no selectable stations after normalization.")
        return

    def station_label(station_id: str) -> str:
        station = station_by_id[station_id]
        state = f" — {station.state}" if station.state else ""
        return f"{station.name}{state} — ID {station.station_id}"

    selected_id = str(st.session_state.get("geosphere_selected_station_id", option_ids[0]))
    if selected_id not in option_ids:
        selected_id = option_ids[0]
        st.session_state["geosphere_selected_station_id"] = selected_id

    # GeoSphere uses the same persistent clustered Leaflet engine as Find climate.
    # Only the 530-provider-station table differs; pan/zoom remain browser-owned
    # and the map returns only an explicit station click to Streamlit.
    _ensure_map_dependencies()
    map_groups = filtered[[
        "station_id", "name", "state", "latitude", "longitude", "elevation_m",
        "valid_from", "valid_to", "station_type", "is_active", "has_global_radiation", "has_sunshine",
    ]].copy()
    map_groups["station_group_id"] = map_groups["station_id"].astype(str)

    # Keep the shared Leaflet engine, but enrich only the GeoSphere marker label.
    # Hover stays entirely client-side and therefore never triggers a metadata or
    # measurement request. The station validity interval is shown as metadata,
    # not as a claim of gap-free parameter coverage.
    def geosphere_hover_name(row: pd.Series) -> str:
        elevation = f"{float(row['elevation_m']):.0f} m" if pd.notna(row.get("elevation_m")) else "elevation unknown"
        valid_from = str(row.get("valid_from", "")).split("T", 1)[0] or "unknown"
        valid_to = str(row.get("valid_to", "")).split("T", 1)[0] or "unknown"
        return f"{row['name']} · ID {row['station_id']} · {elevation} · validity {valid_from} → {valid_to}"

    map_groups["name"] = map_groups.apply(geosphere_hover_name, axis=1)
    map_groups["country"] = ""
    map_groups["region"] = map_groups["state"].fillna("").astype(str)
    map_groups["dataset"] = "GeoSphere klima-v2-10min"
    map_groups["climate_count"] = 1
    map_groups = map_groups.reset_index(drop=True)

    if "geosphere_map_view_epoch" not in st.session_state:
        st.session_state["geosphere_map_view_epoch"] = 0
    default_center = [float(map_groups["latitude"].mean()), float(map_groups["longitude"].mean())]
    initial_zoom = 7 if len(map_groups) > 25 else 9

    left, right = st.columns([2, 1])
    with left:
        map_reset_col, map_note_col = st.columns([1, 3])
        with map_reset_col:
            if st.button("Reset map", key="geosphere_reset_map"):
                st.session_state["geosphere_map_view_epoch"] = int(st.session_state.get("geosphere_map_view_epoch", 0)) + 1
                st.rerun()
        with map_note_col:
            st.caption("Clustered GeoSphere station map · click a station bubble to select it.")
        with st.expander("Advanced map settings", expanded=False):
            detail_zoom_threshold = st.slider(
                "Show individual stations from zoom level",
                min_value=6,
                max_value=12,
                value=int(st.session_state.get("geosphere_detail_zoom_threshold", 9)),
                key="geosphere_detail_zoom_threshold_slider",
                help=(
                    "The clustered overview remains visible at lower zoom levels. At this zoom level or closer, "
                    "the same Leaflet map reveals clickable individual station bubbles."
                ),
            )
            st.session_state["geosphere_detail_zoom_threshold"] = detail_zoom_threshold

        marker_payload = station_marker_payload(map_groups)
        base_map, marker_group = station_catalog_persistent_map_layers(
            map_groups,
            marker_payload=marker_payload,
            center=[47.5, 14.2],
            zoom=7,
            detail_zoom_threshold=int(st.session_state.get("geosphere_detail_zoom_threshold", 9)),
        )
        map_state = st_folium(
            base_map,
            feature_group_to_add=marker_group,
            height=560,
            use_container_width=True,
            returned_objects=["last_object_clicked_tooltip"],
            center=tuple(default_center),
            zoom=initial_zoom,
            key=f"geosphere_selectable_cluster_map_{int(st.session_state.get('geosphere_map_view_epoch', 0))}",
        )

    clicked_station = None
    if isinstance(map_state, dict):
        clicked_station = station_group_from_tooltip(map_groups, map_state.get("last_object_clicked_tooltip"))
    if clicked_station is not None:
        clicked_id = str(clicked_station["station_group_id"])
        if clicked_id in option_ids:
            selected_id = clicked_id
            st.session_state["geosphere_selected_station_id"] = selected_id

    station = station_by_id[selected_id]
    with right:
        st.markdown("#### Selected station")
        def yes_no_unknown(value: bool | None) -> str:
            return "Yes" if value is True else ("No" if value is False else "Unknown")

        st.dataframe(
            pd.DataFrame(
                {
                    "Field": [
                        "Station", "ID", "Region", "Latitude", "Longitude", "Elevation",
                        "Station type", "Active", "Global radiation flag", "Sunshine flag", "Provider validity",
                    ],
                    "Value": [
                        station.name, station.station_id, station.state,
                        f"{station.latitude:.5f}", f"{station.longitude:.5f}",
                        f"{station.elevation_m:.0f} m" if station.elevation_m is not None else "",
                        station.station_type or "unknown", yes_no_unknown(station.is_active),
                        yes_no_unknown(station.has_global_radiation), yes_no_unknown(station.has_sunshine),
                        f"{station.valid_from or 'unknown'} … {station.valid_to or 'unknown'}",
                    ],
                }
            ),
            hide_index=True,
            use_container_width=True,
        )

        station_capabilities = capability_index.get(selected_id, {})
        preview_rows = []
        for name, spec in supported.items():
            parameter = parameter_metadata.get(name)
            status = station_capabilities.get(name, "resource-supported")
            availability = (
                "Confirmed by station metadata" if status == "station-confirmed"
                else ("Unavailable at station" if status == "station-unavailable" else "Resource-supported")
            )
            preview_rows.append(
                {
                    "Variable": parameter.long_name if parameter and parameter.long_name else spec.description or spec.canonical_name,
                    "Provider": name,
                    "Unit": parameter.unit if parameter else "",
                    "Availability": availability,
                }
            )
        with st.expander("Measured-variable metadata", expanded=False):
            st.dataframe(pd.DataFrame(preview_rows), hide_index=True, use_container_width=True)
            st.caption(
                "GeoSphere publishes an explicit station-level global-radiation flag. Other listed variables are supported "
                "by the resource metadata; their actual numeric coverage for the selected period is verified only after load. "
                "No per-parameter validity dates are inferred."
            )

        st.markdown("#### Manual station selection")
        manual_id = st.selectbox(
            "Search-result stations",
            option_ids,
            index=option_ids.index(selected_id),
            format_func=station_label,
            key="geosphere_manual_station_choice",
        )
        if st.button("Use station from list", key="geosphere_use_station_from_list"):
            st.session_state["geosphere_selected_station_id"] = manual_id
            st.rerun()

    if st.session_state.get("geosphere_resource_id") == "klima-v2-1h":
        from epw_climate_analyzer.station_year_ui import render_station_year
        render_station_year(st, station, metadata)

    today = pd.Timestamp.now(tz="UTC").date()
    parsed_from = pd.to_datetime(station.valid_from, errors="coerce")
    parsed_to = pd.to_datetime(station.valid_to, errors="coerce")
    hourly_resource = st.session_state.get("geosphere_resource_id") == "klima-v2-1h"
    if hourly_resource:
        from epw_climate_analyzer.source_parity_resource_bounds import (
            hourly_request_date_bounds, hourly_station_validity_warning,
        )
        try:
            min_date, max_date = hourly_request_date_bounds(metadata, today=today)
        except ValueError as exc:
            st.error(str(exc))
            return
        # Preserve station-based defaults when they are within the resource
        # extent, but never make the station record a request-date hard limit.
        default_end = min(max_date, max(min_date, parsed_to.date())) if pd.notna(parsed_to) else max_date
        preferred_start = max(min_date, parsed_from.date()) if pd.notna(parsed_from) else min_date
        default_start = max(min(preferred_start, default_end),
                            (pd.Timestamp(default_end) - pd.Timedelta(days=30)).date())
        st.caption("Hourly request dates use the GeoSphere resource extent. Station metadata validity is advisory; actual measurement coverage is assessed after loading.")
    else:
        min_date = parsed_from.date() if pd.notna(parsed_from) else pd.Timestamp("1900-01-01").date()
        provider_max = parsed_to.date() if pd.notna(parsed_to) else today
        max_date = min(provider_max, today)
        if max_date < min_date:
            st.error("The station validity interval does not overlap the available historical date range.")
            return
        default_end = max_date
        default_start = max(min_date, (pd.Timestamp(default_end) - pd.Timedelta(days=30)).date())
    c1, c2 = st.columns(2)
    start_date = c1.date_input(
        "From date (UTC)", value=default_start, min_value=min_date, max_value=max_date, key="geosphere_start_date"
    )
    end_date = c2.date_input(
        "Through date (UTC)", value=default_end, min_value=min_date, max_value=max_date, key="geosphere_end_date"
    )
    if end_date < start_date:
        st.error("GeoSphere end date must not be earlier than start date.")
        return
    if hourly_resource:
        warning = hourly_station_validity_warning(station, start_date, end_date)
        if warning:
            st.warning(warning)
    selected_days = (pd.Timestamp(end_date) - pd.Timestamp(start_date)).days + 1

    st.markdown("#### Measured variables to load")
    st.caption(
        "Select the measured GeoSphere fields required for this load. The checkbox is the single source of selection state; "
        "analysis pages are still enabled only when the returned interval contains actual numeric observations."
    )
    station_capabilities = capability_index.get(selected_id, {})
    selectable_supported = {
        name: spec
        for name, spec in supported.items()
        if station_capabilities.get(name, "resource-supported") != "station-unavailable"
    }
    unavailable_names = [
        name for name in supported
        if station_capabilities.get(name, "resource-supported") == "station-unavailable"
    ]
    if unavailable_names:
        st.info(
            "Not selectable because station metadata reports the sensor unavailable: "
            + ", ".join(unavailable_names)
            + "."
        )
    if not selectable_supported:
        st.warning("No supported GeoSphere variables are selectable for this station according to metadata.")
        return

    variable_rows = pd.DataFrame(
        [
            {
                "Selected": True,
                "Measured variable": (
                    parameter_metadata[name].long_name
                    if name in parameter_metadata and parameter_metadata[name].long_name
                    else spec.description or spec.canonical_name
                ),
                "Provider": name,
                "Unit": parameter_metadata[name].unit if name in parameter_metadata else "",
                "Availability": (
                    "Station-confirmed"
                    if station_capabilities.get(name) == "station-confirmed"
                    else "Resource-supported"
                ),
                "Canonical field": spec.canonical_name,
            }
            for name, spec in selectable_supported.items()
        ]
    )
    edited_variables = st.data_editor(
        variable_rows,
        hide_index=True,
        use_container_width=True,
        num_rows="fixed",
        disabled=["Measured variable", "Provider", "Unit", "Availability", "Canonical field"],
        column_config={
            "Selected": st.column_config.CheckboxColumn("Load", width="small"),
            "Measured variable": st.column_config.TextColumn("Measured variable", width="medium"),
            "Provider": st.column_config.TextColumn("Provider parameter", width="small"),
            "Unit": st.column_config.TextColumn("Unit", width="small"),
            "Availability": st.column_config.TextColumn("Metadata availability", width="medium"),
            "Canonical field": st.column_config.TextColumn("Canonical field", width="large"),
        },
        key="geosphere_variable_editor",
    )
    provider_parameters = tuple(
        edited_variables.loc[edited_variables["Selected"].fillna(False).astype(bool), "Provider"].astype(str).tolist()
    )
    st.caption("Source: GeoSphere Austria `klima-v2-10min` · CC BY 4.0 · DOI 10.60669/8fya-7x87")
    if not provider_parameters:
        st.warning("Select at least one measured GeoSphere variable to load.")
        return

    start_ts = pd.Timestamp(start_date, tz="UTC")
    end_ts = pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(hours=23, minutes=50)
    canonical_variables = tuple(supported[name].canonical_name for name in provider_parameters)
    query_parameters = provider_parameters_with_quality_flags(metadata, provider_parameters)
    estimated = estimate_geosphere_datapoints(start_ts, end_ts, len(query_parameters), 1)
    batches = plan_geosphere_queries(station.station_id, start_ts, end_ts, query_parameters)
    loaded_flag_count = len(query_parameters) - len(provider_parameters)
    st.caption(
        f"Requested interval: {selected_days} day(s), 10-minute source data, {len(provider_parameters)} selected measured variables "
        f"plus {loaded_flag_count} matching provider quality flag(s). "
        f"Estimated provider datapoints: {estimated:,}; bounded API batches: {len(batches)}. "
        "There is no fixed one-year UI limit; long intervals are split into bounded provider requests."
    )
    if (
        selected_days > 90
        and len(batches) > 1
        and st.session_state.get("geosphere_resource_id") == "klima-v2-10min"
    ):
        st.info(
            "Long-term hourly analysis: select the GeoSphere 1-hour dataset "
            "instead of 10-minute observations before loading. It provides "
            "native hourly values, avoids unnecessary 10-minute downloads and "
            "can substantially reduce the number of provider API batches."
        )
    if estimated > 2_000_000:
        st.warning(
            "This is a large historical request. It is valid and will be split into bounded API batches, but loading and "
            "browser analysis can take substantially longer. Selecting only the variables you need reduces transfer and memory use."
        )
    if "tl" not in provider_parameters:
        st.info(
            "Air temperature is not selected. Temperature and temperature-dependent psychrometric analyses will remain "
            "unavailable unless a later load contains measured temperature observations."
        )

    if st.button("Load measured GeoSphere interval", type="primary", key="load_geosphere_interval"):
        progress_state = {"completed": 0, "total": max(1, len(batches))}
        progress_bar = st.progress(
            0.0,
            text=f"GeoSphere load — 0/{len(batches)} planned batch(es) complete",
        )

        def update_geosphere_progress(event) -> None:
            total = max(1, int(event.get("total_batches", len(batches))))
            completed = min(total, max(0, int(event.get("completed_batches", 0))))
            batch_number = min(total, max(1, int(event.get("batch_number", completed + 1))))
            progress_state["completed"] = completed
            progress_state["total"] = total
            event_name = str(event.get("event", ""))
            if event_name == "batch_start":
                label = f"Loading GeoSphere batch {batch_number}/{total}..."
            elif event_name == "retry":
                attempt = int(event.get("attempt", 2))
                label = f"GeoSphere batch {batch_number}/{total}: transient provider error — retry {attempt}..."
            elif event_name == "split":
                split_depth = int(event.get("split_depth", 1))
                label = (
                    f"GeoSphere batch {batch_number}/{total}: provider response still slow — "
                    f"splitting this batch (level {split_depth})..."
                )
            elif event_name == "batch_complete":
                label = f"GeoSphere load — {completed}/{total} planned batch(es) complete"
            elif event_name == "load_complete":
                label = f"GeoSphere load complete — {completed}/{total} planned batch(es)"
            else:
                label = f"GeoSphere load — {completed}/{total} planned batch(es) complete"
            progress_bar.progress(completed / total, text=label)

        try:
            dataset = fetch_geosphere_station_dataset(
                station=station,
                start=start_ts,
                end=end_ts,
                metadata=metadata,
                canonical_variables=canonical_variables,
                progress_callback=update_geosphere_progress,
            )
            progress_bar.progress(
                1.0,
                text=f"GeoSphere load complete — {len(batches)}/{len(batches)} planned batch(es)",
            )
            set_active_canonical_climate(dataset)
            st.rerun()
        except Exception as exc:
            total = max(1, int(progress_state["total"]))
            completed = min(total, max(0, int(progress_state["completed"])))
            progress_bar.progress(
                completed / total,
                text=f"GeoSphere load stopped — {completed}/{total} planned batch(es) complete",
            )
            st.error(f"GeoSphere station-data load failed: {exc}")

def render_climate_file_source() -> None:
    """Render the product entry page for local or catalog climate selection."""
    st.title(APP_NAME)
    from epw_climate_analyzer.i18n import get_locale, tr
    from epw_climate_analyzer.i18n.ui import source_label
    locale = get_locale(st.session_state)
    st.markdown(f"#### {tr('app.tagline', locale=locale)}")
    st.write(tr("app.intro", locale=locale))
    with st.expander(tr("about.label", locale=locale), expanded=False):
        st.markdown(tr("about.content", locale=locale))
    with st.expander(tr("about.legal", locale=locale), expanded=False):
        st.write(tr("about.engineering", locale=locale))
        st.write(tr("about.independence", locale=locale))
    st.write(tr("source.intro", locale=locale))

    active = get_active_climate_file()
    active_historical = get_active_canonical_climate()
    if active is not None or active_historical is not None:
        active_name = active.name if active is not None else active_historical.display_name
        st.success(tr("source.current", locale=locale, name=active_name))
        with st.expander(tr("source.details", locale=locale), expanded=False):
            if active is not None:
                st.caption(active.source)
            else:
                st.caption(f"{active_historical.provenance.provider} | {active_historical.provenance.dataset}")
                st.caption(active_historical.provenance.source_reference)
        if st.button(tr("source.choose_different", locale=locale), key="_r223_choose_different_climate"):
            clear_active_climate_file()
            st.rerun()

    st.divider()
    source_mode = st.radio(
        "Climate source",
        ["Upload EPW", "Find climate", "GeoSphere Austria", "Generate climate"],
        format_func=lambda value: source_label(value, locale),
        horizontal=True,
        label_visibility="collapsed",
        key="climate_source_mode",
    )

    if source_mode == "Generate climate":
        from epw_climate_analyzer.engine_ui import render_engine_source
        render_engine_source(set_active_canonical_climate)
        return

    if source_mode == "Upload EPW":
        st.subheader(tr("source.upload_heading", locale=locale))
        st.write(tr("source.upload_help", locale=locale))
        local_file = st.file_uploader(tr("source.choose_epw", locale=locale), type=["epw"], key="local_epw_upload"+st.session_state.get("_mem_r12_reset_epoch",""))
        if local_file is not None:
            if st.button(tr("source.analyze_epw", locale=locale), type="primary", key="_r223_analyze_epw"):
                set_active_climate_file(local_file.name, local_file.getvalue(), "Local upload | user-provided EPW | transient session")
                st.rerun()
        return

    if source_mode == "GeoSphere Austria":
        render_geosphere_source()
        return

    _ensure_map_dependencies()
    st.subheader("Find a climate from Climate.OneBuilding")
    st.caption(
        "Search or zoom to a station, choose one of its available climate datasets, then load the EPW for analysis."
    )
    try:
        catalog = cached_station_catalog()
    except Exception as exc:
        st.error(f"The versioned station catalog failed integrity/provenance validation: {exc}")
        return
    st.caption(catalog_runtime_summary(catalog))
    if catalog.empty:
        st.error("The versioned station catalog is empty. A reviewed catalog update is required before online station selection can be used.")
        return

    col_filter1, col_filter2, col_filter3 = st.columns([2, 1, 1])
    search_text = col_filter1.text_input("Search station, country, region, dataset or ID", value="")
    catalog_version = str(catalog["catalog_version"].iloc[0])
    catalog_sha256 = str(catalog["catalog_sha256"].iloc[0])
    catalog_identity = f"{catalog_version}:{catalog_sha256}"
    countries, datasets = _cached_catalog_filter_options(catalog_identity, catalog)
    selected_countries = col_filter2.multiselect("Countries", countries, default=[])
    selected_datasets = col_filter3.multiselect("Datasets", datasets, default=[])
    map_cache_key = _onebuilding_map_cache_key(catalog_identity, search_text, selected_countries, selected_datasets)
    uses_full_catalog_snapshot = not search_text.strip() and not selected_countries and not selected_datasets
    if uses_full_catalog_snapshot:
        # Common world-map route: reuse the immutable reviewed catalog and a release-time
        # physical-station snapshot. No 98k-row copy or live grouping is required.
        filtered_catalog = catalog
    else:
        filtered_catalog = filter_station_catalog(
            catalog,
            search_text=search_text,
            countries=selected_countries if selected_countries else None,
            datasets=selected_datasets if selected_datasets else None,
        )

    st.caption(f"Visible catalog records after filters: {len(filtered_catalog):,} of {len(catalog):,}")
    if filtered_catalog.empty:
        st.warning("No stations match the current filters.")
        return

    if uses_full_catalog_snapshot:
        try:
            station_groups_all = _cached_station_group_snapshot(catalog_version, catalog_sha256)
        except Exception as exc:
            st.warning(f"Pre-grouped station snapshot is unavailable; rebuilding the map index once: {exc}")
            station_groups_all = _cached_grouped_station_catalog(map_cache_key, filtered_catalog)
    else:
        station_groups_all = _cached_grouped_station_catalog(map_cache_key, filtered_catalog)
    if station_groups_all.empty:
        st.warning("No grouped station records are available for the current filters.")
        return

    # Leaflet/browser owns ordinary pan and zoom state. Do not return center,
    # zoom or bounds to Streamlit: those values change continuously and used to
    # trigger Python reruns that could race with a freshly rendered Leaflet view.
    # A reset is explicit and remounts only the map component via a view epoch.
    default_center = [float(station_groups_all["latitude"].mean()), float(station_groups_all["longitude"].mean())]
    initial_zoom = 2 if len(station_groups_all) > 25 else 6
    if "station_map_view_epoch" not in st.session_state:
        st.session_state["station_map_view_epoch"] = 0

    if st.button("Reset map view to filtered stations"):
        st.session_state["station_map_view_epoch"] = int(st.session_state.get("station_map_view_epoch", 0)) + 1
        st.rerun()

    with st.expander("Advanced map settings", expanded=False):
        detail_zoom_threshold = st.slider(
            "Show individual stations from zoom level",
            min_value=5,
            max_value=12,
            value=int(st.session_state.get("station_detail_zoom_threshold", 8)),
            help=(
                "The clustered overview remains visible at lower zoom levels. "
                "At this zoom level or closer, Leaflet disables clustering and shows "
                "clickable violet station bubbles. This is handled inside one stable map, "
                "not by switching between two Streamlit map components."
            ),
        )
        st.session_state["station_detail_zoom_threshold"] = detail_zoom_threshold
        selectable_limit = st.slider(
            "Maximum station groups rendered on map",
            min_value=1000,
            max_value=100000,
            value=int(st.session_state.get("station_selectable_cluster_limit", 50000)),
            step=5000,
            help=(
                "The map renders one browser-side clustered marker per physical station group. "
                "If the filtered catalog is larger than this limit, refine the country, dataset, or search filters."
            ),
        )
        st.session_state["station_selectable_cluster_limit"] = selectable_limit

    selected_group_id = st.session_state.get("selected_station_group_id")
    group_ids = set(station_groups_all["station_group_id"].astype(str))
    if selected_group_id not in group_ids:
        selected_group_id = str(station_groups_all.iloc[0]["station_group_id"])
        st.session_state["selected_station_group_id"] = selected_group_id

    station_groups_for_map = station_groups_all
    if len(station_groups_for_map) > int(st.session_state.get("station_selectable_cluster_limit", 50000)):
        st.warning(
            f"The current filter returns {len(station_groups_for_map):,} physical station groups. "
            "This is too many for a responsive selectable browser map. Refine the country, dataset, or search filters. "
            "The table selector on the right remains available for filtered results."
        )
        station_groups_for_map = station_groups_for_map.head(0)

    left, right = st.columns([2, 1])
    with left:
        st.caption(
            f"Clustered overview is active. At zoom {int(st.session_state.get('station_detail_zoom_threshold', 8))} "
            "or closer, the same map reveals clickable violet station bubbles. "
            "Pan and zoom stay in the browser and do not trigger a Streamlit rerun; only station selection or an explicit reset returns control to the app."
        )
        marker_payload = _cached_station_marker_payload(map_cache_key, station_groups_for_map)
        base_map, marker_group = station_catalog_persistent_map_layers(
            station_groups_for_map,
            marker_payload=marker_payload,
            center=[20.0, 0.0],
            zoom=2,
            detail_zoom_threshold=int(st.session_state.get("station_detail_zoom_threshold", 8)),
        )
        map_state = st_folium(
            base_map,
            feature_group_to_add=marker_group,
            height=620,
            use_container_width=True,
            returned_objects=["last_object_clicked_tooltip"],
            center=tuple(default_center),
            zoom=initial_zoom,
            key=f"climate_onebuilding_selectable_cluster_map_{int(st.session_state.get('station_map_view_epoch', 0))}",
        )

    clicked_group = None
    if isinstance(map_state, dict):
        clicked_group = station_group_from_tooltip(station_groups_all, map_state.get("last_object_clicked_tooltip"))
    if clicked_group is not None:
        selected_group_id = str(clicked_group["station_group_id"])
        st.session_state["selected_station_group_id"] = selected_group_id

    selected_group_matches = station_groups_all[station_groups_all["station_group_id"].astype(str) == str(selected_group_id)]
    selected_group = selected_group_matches.iloc[0] if not selected_group_matches.empty else station_groups_all.iloc[0]
    selected_climates = _cached_catalog_rows_for_station_group(
        map_cache_key,
        str(selected_group.get("station_group_id", "")),
        filtered_catalog,
        selected_group,
    )
    if selected_climates.empty:
        selected_climates = filtered_catalog.head(1).copy()

    with right:
        st.markdown("#### Selected station")
        st.dataframe(
            pd.DataFrame(
                {
                    "Field": ["Name", "Country", "Region", "Datasets", "Latitude", "Longitude", "Elevation", "Available climates"],
                    "Value": [
                        selected_group.get("name", ""),
                        selected_group.get("country", ""),
                        selected_group.get("region", ""),
                        selected_group.get("dataset", ""),
                        f"{float(selected_group['latitude']):.5f}",
                        f"{float(selected_group['longitude']):.5f}",
                        f"{float(selected_group.get('elevation_m', 0)):.0f} m" if pd.notna(selected_group.get("elevation_m", None)) else "",
                        int(selected_group.get("climate_count", len(selected_climates))),
                    ],
                }
            ),
            hide_index=True,
            use_container_width=True,
        )

        st.markdown("#### Available climates at this station")
        climate_labels = [climate_option_label(row) for _, row in selected_climates.iterrows()]
        if not climate_labels:
            st.warning("No downloadable climates were found for this station.")
            selected = filtered_catalog.iloc[0]
        else:
            climate_index = st.selectbox(
                "Choose climate file",
                list(range(len(climate_labels))),
                format_func=lambda i: climate_labels[i],
                key=f"station_climate_choice_{selected_group['station_group_id']}",
            )
            selected = selected_climates.iloc[int(climate_index)]

        st.dataframe(
            pd.DataFrame(
                {
                    "Field": ["Station ID", "Dataset", "Source", "Region", "Catalog version", "Catalog snapshot", "Download URL"],
                    "Value": [
                        selected.get("station_id", ""),
                        selected.get("dataset", ""),
                        selected.get("source", ""),
                        selected.get("region", ""),
                        selected.get("catalog_version", ""),
                        selected.get("catalog_source_snapshot_date", ""),
                        selected.get("download_url", ""),
                    ],
                }
            ),
            hide_index=True,
            use_container_width=True,
        )

        if st.button("Select and download this climate EPW", type="primary"):
            try:
                with st.spinner("Downloading and extracting EPW file..."):
                    result = download_station_epw(selected)
                source_text = station_provenance_text(
                    selected,
                    final_download_url=result.source_url,
                    archive_name=result.extracted_from,
                )
                set_active_climate_file(result.file_name, result.payload, source_text)
                st.rerun()
            except Exception as exc:
                st.error(f"Station download failed: {exc}")

        st.markdown("#### Manual station selection")
        station_group_options = _cached_station_group_options(map_cache_key, 10000, station_groups_all)
        if station_group_options:
            selected_label = st.selectbox("Search-result station groups", list(station_group_options.keys()))
            if st.button("Use station group from list"):
                st.session_state["selected_station_group_id"] = station_group_options[selected_label]
                st.rerun()
    st.info(
        "Source note: the public app reads a reviewed, versioned station catalog bundled with this release. "
        "Catalog crawling and refresh are maintenance operations outside user sessions. Selected EPW files are "
        "downloaded on demand from Climate.OneBuilding and are not bundled with this repository."
    )

def render_interpretation(text: str) -> None:
    """Render an automatic interpretation block below a chart."""
    st.markdown("#### Automatic interpretation")
    st.info(text)


def next_plot_key(prefix: str = "plot") -> str:
    """Return a unique key for Plotly elements within one Streamlit rerun."""
    st.session_state["_plotly_element_counter"] = int(st.session_state.get("_plotly_element_counter", 0)) + 1
    # Page + within-run ordinal avoids unbounded plot widget identities.
    return f"{prefix}_{st.session_state.get(NAVIGATION_KEY,'source')}_{st.session_state['_plotly_element_counter']}"


def render_chart_export_controls(fig) -> None:
    """Prepare only the explicitly requested download, never during chart rendering."""
    from epw_climate_analyzer.exporting import (
        dataframe_to_csv_bytes,figure_export_stem,figure_to_csv_bytes,safe_export_stem,
    )
    from epw_climate_analyzer.p66_memory import require_html_headroom
    # Stable within a rerun, unlike the legacy monotonically increasing plot key.
    ordinal=int(st.session_state.get("_mem_r2_chart_ordinal",0))+1
    st.session_state["_mem_r2_chart_ordinal"]=ordinal
    export_key=f"mem_r2_export_{st.session_state.get(NAVIGATION_KEY)}_{ordinal}"
    _, export_col = st.columns([24, 1], gap="small")
    with export_col:
        with st.popover("⇩"):
            st.caption("Export this chart")
            stem=figure_export_stem(fig)
            options=["Chart data · CSV"]
            filtered=None;active=None
            if st.session_state.get(NAVIGATION_KEY)!="Compare Climates":
                filtered=st.session_state.get("_active_filtered_export_df")
                if hasattr(filtered,"to_csv"):options.append("Filtered data · CSV")
                active=get_active_climate_file()
                if active is not None:options.append("Source weather · EPW")
            choice=st.selectbox("Export type",options,key=export_key+"_type",label_visibility="collapsed")
            if st.button("Prepare download",key=export_key+"_prepare"):
                try:
                    require_html_headroom("Chart download preparation")
                    if choice=="Chart data · CSV":
                        payload=figure_to_csv_bytes(fig);filename=f"{stem}.csv";mime="text/csv"
                    elif choice=="Filtered data · CSV":
                        payload=dataframe_to_csv_bytes(filtered);filename=f"{stem}_filtered.csv";mime="text/csv"
                    else:
                        payload=active.payload
                        filename=safe_export_stem(active.name,default="source_weather")+".epw"
                        mime="application/octet-stream"
                    if not payload:st.info("No tabular trace data are available for this figure.")
                    else:
                        require_html_headroom("Chart download buffer")
                        st.download_button("Download",data=payload,file_name=filename,mime=mime,
                                           key=export_key+"_download",on_click="ignore")
                except Exception as exc:st.error(str(exc))


def render_plot(fig, text: str) -> None:
    """Render a Plotly figure, local export control and interpretation."""
    from epw_climate_analyzer.p6_report import INTERPRETATION_KEY
    from epw_climate_analyzer.startup_runtime import begin_phase,end_phase
    from epw_climate_analyzer.figure_interpretation_contract import bind_figure_interpretation
    bind_figure_interpretation(fig,text)
    render_chart_export_controls(fig)
    st.session_state[INTERPRETATION_KEY]=text
    phase=begin_phase()
    try:
        st.plotly_chart(
            fig,
            use_container_width=True,
            config={"displaylogo": False, "scrollZoom": True},
            key=next_plot_key(),
        )
    finally:
        st.session_state.pop(INTERPRETATION_KEY,None)
        end_phase(phase,"chart presentation and enqueue")
    if isinstance(fig.layout.meta,dict) and fig.layout.meta.get("ige_i18n_interpretation_locale","en")!="en":
        from epw_climate_analyzer.i18n import tr
        st.markdown("#### "+tr("common.automatic_interpretation",locale=fig.layout.meta["ige_i18n_interpretation_locale"]))
        st.info(text)
    else:render_interpretation(text)




def render_bioclimatic_report(df: pd.DataFrame) -> None:
    """Render a concise report for the Givoni-Milne bioclimatic overlay."""
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.humidity import zone_report_table,zone_name
    from epw_climate_analyzer.i18n.scientific import hours,number
    locale=get_locale(st.session_state)
    table = givoni_milne_zone_table(df)
    st.markdown("#### "+tr("psych.report.heading",locale=locale))
    if table.empty:
        st.info(tr("psych.report.empty",locale=locale))
        return
    top = table.head(3)
    total_tagged = float(table["hours"].sum())
    valid_records = len(df.dropna(subset=["dry_bulb_temperature_c", "humidity_ratio_g_kg"]))
    total_hours = float(valid_records) * native_interval_hours(df)
    leader = top.iloc[0]
    if locale!="en":
        zone_id=int(str(leader["zone"]).split(".",1)[0])
        st.info(tr("psych.report.summary",locale=locale,zone=zone_name(zone_id,locale),hours=hours(leader["hours"],locale),share=number(leader["share_pct"],locale),tagged=hours(total_tagged,locale),total=hours(total_hours,locale)))
        st.dataframe(zone_report_table(table,locale),hide_index=True,use_container_width=True,column_config={"zone":tr("psych.report.zone",locale=locale),"hours":tr("explorer.hours",locale=locale),"share_pct":tr("psych.report.share",locale=locale),"design_response":tr("psych.report.response",locale=locale)})
        return

    def format_hours(value: float) -> str:
        numeric = float(value)
        if abs(numeric - round(numeric)) < 1e-9:
            return f"{int(round(numeric)):,}"
        return f"{numeric:,.2f}".rstrip("0").rstrip(".")

    st.info(
        f"The largest Givoni-Milne-style strategy region is **{leader['zone']}** "
        f"with {format_hours(float(leader['hours']))} hours ({float(leader['share_pct']):.1f}% of valid psychrometric duration). "
        f"The zones overlap where multiple bioclimatic strategies are available simultaneously; their durations reveal the seasonal importance of each strategy. "
        f"Across all displayed strategy regions, {format_hours(total_tagged)} zone-hours were detected over {format_hours(total_hours)} valid climate-data hours. "
        "The Givoni-Milne-style regions are approximate climate-space design guides, "
        "not verified occupied-space comfort or energy savings. Opening geometry, "
        "airflow, latent control and building use require independent checks."
    )
    st.dataframe(table, hide_index=True, use_container_width=True)

def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Apply the source-neutral global time, month and hour filters.

    The absolute range is the primary filter for EPW, GeoSphere and future
    sources. Chronological is the default temporal basis, so multi-year data keep
    every real month/day/hour distinct. Calendar profile is an explicit opt-in
    that aligns equivalent calendar positions across the selected years.
    """
    area=globals().get("_r219_filter_area",st.sidebar)
    panel=globals().get("_r219_filter_panel")
    if panel is None:panel=_sidebar_layout.filter_panel(st,area)
    if df.empty or not isinstance(df.index, pd.DatetimeIndex):
        st.session_state["_active_filtered_export_df"] = df
        return df

    source_start = pd.Timestamp(df.index.min())
    source_end = pd.Timestamp(df.index.max())
    years = available_years(df)
    _sidebar_layout.restore_filters(st.session_state,source_start,source_end,years)
    panel.caption(
        f"Available: {source_start.strftime('%d %b %Y %H:%M')} → {source_end.strftime('%d %b %Y %H:%M')}"
    )

    range_mode = panel.selectbox(
        "Range",
        ["All available", "Year", "Custom"],
        index=0,
        key="global_data_range_mode",
    )
    ranged = df
    selected_year_value: int | None = None
    start_value = None
    end_value = None
    if range_mode == "Year":
        selected_year = panel.selectbox(
            "Year",
            years,
            index=max(len(years) - 1, 0),
            key="global_data_range_year",
        )
        selected_year_value = int(selected_year)
        ranged = filter_year(df, selected_year_value)
    elif range_mode == "Custom":
        date_cols = panel.columns(2)
        start_date = date_cols[0].date_input(
            "From date",
            value=source_start.date(),
            min_value=source_start.date(),
            max_value=source_end.date(),
            key="global_data_range_start_date",
        )
        end_date = date_cols[1].date_input(
            "To date",
            value=source_end.date(),
            min_value=source_start.date(),
            max_value=source_end.date(),
            key="global_data_range_end_date",
        )
        time_cols = panel.columns(2)
        start_time = time_cols[0].time_input(
            "From time",
            value=source_start.time().replace(tzinfo=None),
            key="global_data_range_start_time",
        )
        end_time = time_cols[1].time_input(
            "To time",
            value=source_end.time().replace(tzinfo=None),
            key="global_data_range_end_time",
        )
        start_value = pd.Timestamp.combine(start_date, start_time)
        end_value = pd.Timestamp.combine(end_date, end_time)
        if start_value > end_value:
            panel.error("From must not be later than To.")
            ranged = df.iloc[0:0].copy()
        else:
            ranged = filter_datetime_range(df, start=start_value, end=end_value)

    ranged_years = available_years(ranged) if not ranged.empty else []
    if len(ranged_years) > 1:
        basis = panel.selectbox(
            "Time basis",
            [CHRONOLOGICAL, CALENDAR_PROFILE, INTERANNUAL_OVERLAY],
            index=0,
            key="global_time_basis",
            help=(
                "Chronological keeps every real period in order. Calendar profile combines equivalent "
                "calendar positions according to the existing profile/averaging rules. Interannual overlay "
                "keeps every real year independent and aligns the yearly series on a common calendar axis."
            ),
        )
    else:
        basis = CHRONOLOGICAL
    # Apply time-basis metadata only to the final filtered frame below.

    # Existing recurring month/hour controls are retained: they now refine the
    # absolute range instead of acting as the only global time filter.
    selected_month_names = panel.multiselect("Months", list(MONTHS.keys()), default=list(MONTHS.keys()),key="global_months_hourly_source")
    selected_hours = panel.slider("Hour range", min_value=0, max_value=23, value=(0, 23),key="global_hours_hourly_source")
    months = [MONTHS[m] for m in selected_month_names]
    hours = list(range(selected_hours[0], selected_hours[1] + 1))
    filtered = filter_by_months_and_hours(ranged, months=months, hours=hours)
    filtered = with_time_basis(filtered, basis, copy=False)
    st.session_state["_active_global_filter_spec"] = {
        "range_mode": range_mode,
        "year": selected_year_value,
        "start": start_value,
        "end": end_value,
        "basis": basis,
        "months": tuple(months),
        "hours": tuple(hours),
    }

    # Export uses exactly the dataframe after the active global filters. Keeping
    # it in transient Streamlit session state avoids duplicating filter logic in
    # every chart renderer.
    st.session_state["_active_filtered_export_df"] = filtered
    _sidebar_layout.remember_filters(st.session_state)
    _sidebar_layout.filter_summary(area,st.session_state["_active_global_filter_spec"])
    return filtered


def apply_active_global_filter(df: pd.DataFrame) -> pd.DataFrame:
    """Replay the already-rendered global Data filter on another time resolution."""
    spec = st.session_state.get("_active_global_filter_spec")
    if not isinstance(spec, dict):
        return df
    ranged = df
    mode = str(spec.get("range_mode", "All available"))
    if mode == "Year" and spec.get("year") is not None:
        ranged = filter_year(df, int(spec["year"]))
    elif mode == "Custom":
        ranged = filter_datetime_range(df, start=spec.get("start"), end=spec.get("end"))
    basis = str(spec.get("basis", CHRONOLOGICAL))
    months = [int(value) for value in spec.get("months", tuple(range(1, 13)))]
    hours = [int(value) for value in spec.get("hours", tuple(range(24)))]
    filtered = filter_by_months_and_hours(ranged, months=months, hours=hours)
    return with_time_basis(filtered, basis, copy=False)


def metric_cards(df: pd.DataFrame) -> None:
    """Render top-level climate summary metrics."""
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Mean dry-bulb temperature", f"{df['dry_bulb_temperature_c'].mean():.1f} °C")
    col2.metric("Annual GHI", f"{df['global_horizontal_radiation_wh_m2'].sum() / 1000:.0f} kWh/m²")
    col3.metric("Mean humidity ratio", f"{df['humidity_ratio_g_kg'].mean():.1f} g/kg")
    col4.metric("Mean wind speed", f"{df['wind_speed_m_s'].mean():.1f} m/s")


def render_climate_summary_charts(df: pd.DataFrame) -> None:
    from epw_climate_analyzer.extended_visualization import climate_summary_table, climate_summary_figure, climate_summary_interpretation
    table=climate_summary_table(df)
    if table.empty:
        st.info("No complete paired temperature and precipitation calendar months remain in the active Data filter.")
        return
    style=st.selectbox("Chart type",["Walter–Lieth diagram","Climograph","Temperature–precipitation loop"],
                       key="climate_summary_style")
    st.caption("Only complete paired temperature–precipitation calendar months are used. Equivalent months across years are averaged, not summed.")
    render_plot(climate_summary_figure(table,style),
                climate_summary_interpretation(table,style))
    with st.expander("Monthly summary data"):
        st.dataframe(table,use_container_width=True)


def render_extended_variable_chart(df, column, unit, chart_type, *, key_prefix="extended_variable"):
    """Shared P1 explorer controls and physical capability guard."""
    from epw_climate_analyzer.i18n.explorer import explorer_locale, option_label, mark_explorer
    from epw_climate_analyzer.p66_catalogue import LABELS
    from epw_climate_analyzer.i18n.scientific import admitted_locale,mark_narrative
    from epw_climate_analyzer.i18n import tr
    locale=explorer_locale(st.session_state)
    from epw_climate_analyzer.i18n.solar_explorer import SOLAR_COLUMNS,msg as solar_explorer_msg,occurrence_note as solar_occurrence_note,ui_text,validation_message
    solar=column in SOLAR_COLUMNS
    narrative_locale=admitted_locale(df,column,chart_type,locale)
    def display(value):return option_label(value,locale)
    from epw_climate_analyzer.extended_visualization import (
        compatible_types, diurnal_statistics, diurnal_figure, occurrence_table, occurrence_figure,
    )
    if chart_type not in compatible_types(df,column):
        st.info(ui_text("unsupported",locale,"The selected representation requires supported subdaily observations.") if solar else "The selected representation requires supported subdaily observations.")
        return
    if chart_type=="Ridgeline plot":
        from epw_climate_analyzer.ridgeline import ridgeline_figure
        from epw_climate_analyzer.p66_catalogue import LABELS
        grouping=st.selectbox(display("Distribution grouping"),["Monthly","Seasonal"],format_func=display,key=key_prefix+"_ridge_grouping")
        bins=st.slider(display("Common distribution bins"),10,100,40,5,key=key_prefix+"_ridge_bins")
        quantiles=st.checkbox(display("Show median and P05–P95"),value=True,key=key_prefix+"_ridge_quantiles")
        wet_only=(st.radio("Distribution basis",["Wet intervals only","All intervals including dry periods"],horizontal=True,key=key_prefix+"_ridge_wet")=="Wet intervals only" if column=="liquid_precipitation_depth_mm" else False)
        try:
            fig,note=ridgeline_figure(df,column,unit,LABELS.get(column,column.replace("_"," ")),grouping=grouping,bins=bins,quantiles=quantiles,wet_only=wet_only,locale=narrative_locale)
        except ValueError as exc:
            st.info(validation_message(exc,locale) if solar else str(exc));return
        mark_explorer(fig,locale=locale,quantity=LABELS.get(column,column),chart_type=chart_type)
        mark_narrative(fig,narrative_locale)
        render_plot(fig,note)
        return
    if chart_type=="Typical daily profile":
        represented=sorted(set(pd.DatetimeIndex(df.index).month))
        months=st.multiselect(display("Profile months"), [m for m,n in MONTHS.items() if n in represented],
                              default=[m for m,n in MONTHS.items() if n in represented],
                              format_func=display,key=key_prefix+"_months")
        if not months:
            return
        style=st.selectbox(display("Profile display"),["Overlay","Small multiples"],format_func=display,key=key_prefix+"_display")
        centre=st.selectbox(display("Centre statistic"),["Mean","Median"],format_func=display,key=key_prefix+"_centre")
        band=st.selectbox(display("Variability band"),["P05–P95","Min–max","None"],format_func=display,key=key_prefix+"_band")
        table=diurnal_statistics(df,column,[MONTHS[m] for m in months])
        fig=diurnal_figure(table,column,unit,representation=style,centre=centre.lower(),band=band)
        from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
        subset=df.loc[df.index.month.isin([MONTHS[m] for m in months])]
        note=generic_figure_interpretation(subset,fig,"diurnal",domain="",
            column=column,args=(style,centre.lower(),band),locale=narrative_locale)
        mark_explorer(fig,locale=locale,quantity=LABELS.get(column,column),chart_type=chart_type)
        mark_narrative(fig,narrative_locale)
        render_plot(fig,note)
    else:
        v=pd.to_numeric(df[column],errors="coerce").dropna()
        if v.empty:
            return
        from epw_climate_analyzer.extended_visualization import occurrence_default_edges,occurrence_boundary_label,DEPTH_OCCURRENCE_COLUMNS,ILLUMINANCE_OCCURRENCE_COLUMNS,ILLUMINANCE_OCCURRENCE_NOTE,radiation_occurrence_kind,radiation_occurrence_note,WIND_SPEED_COLUMNS,WIND_OCCURRENCE_NOTE
        basis=st.selectbox(display("Occurrence basis"),["Hours","Days","Percentage"],format_func=display,key=key_prefix+"_occ_basis")
        statistic="Mean"
        if basis=="Days":
            from epw_climate_analyzer.climate_model import aggregation_semantics_for
            extensive=aggregation_semantics_for(column)=="sum"
            statistic=st.selectbox(display("Daily statistic"),["Total","Mean","Minimum","Maximum"] if extensive else ["Mean","Minimum","Maximum"],
                                   format_func=display,key=key_prefix+"_day_stat")
        cadence=native_interval_hours(df)
        default=", ".join(occurrence_boundary_label(x) for x in occurrence_default_edges(v,column,basis=basis,daily_stat=statistic,interval_hours=cadence))
        depth=column in DEPTH_OCCURRENCE_COLUMNS
        illuminance=column in ILLUMINANCE_OCCURRENCE_COLUMNS
        radiation=radiation_occurrence_kind(column)
        wind=column in WIND_SPEED_COLUMNS
        edge_key=key_prefix+"_edges_"+column+("_positive_v2_"+basis+"_"+statistic if depth or illuminance else "_wind_v1_"+basis+"_"+statistic if wind else "_radiation_v1_"+basis+"_"+statistic+"_"+str(cadence) if radiation else "")
        if column in ("dew_point_temperature_c","relative_humidity_pct","humidity_ratio_g_kg"):edge_key+="_fixed_moisture_v1"
        from epw_climate_analyzer.occurrence_reference import REFERENCES, DURATION_UNITS_PER_HOUR
        if column in REFERENCES and column!="dry_bulb_temperature_c":
            edge_key+="_physical_v1"
            if column in DURATION_UNITS_PER_HOUR:edge_key+="_"+basis+"_"+statistic+"_"+str(cadence)
        boundaries=st.text_input((solar_explorer_msg("occurrence_fraction_boundaries",locale) if column=="diffuse_radiation_fraction_pct" else solar_explorer_msg("boundaries",locale,unit=unit)) if solar else f"Positive radiation boundaries [{unit}] (comma-separated)" if radiation else tr("wind.explorer.boundaries",locale=locale) if wind else "Positive illuminance boundaries [lx] (comma-separated)" if illuminance else "Positive depth boundaries (comma-separated)" if depth else "Class boundaries (comma-separated)",value=default,key=edge_key,help=solar_explorer_msg("boundaries_input",locale) if solar else None)
        if wind:st.caption(tr("wind.explorer.classes",locale=locale) if locale!="en" else WIND_OCCURRENCE_NOTE)
        if radiation:st.caption(solar_occurrence_note(column,cadence,basis,statistic,locale) if solar and locale!="en" else radiation_occurrence_note(column,cadence,basis=basis,daily_stat=statistic))
        if depth:st.caption("Zero has its own class. Negative or missing depths are excluded; positive classes describe the selected depth statistic, not precipitation rate.")
        if illuminance:st.caption(ILLUMINANCE_OCCURRENCE_NOTE)
        try:
            class_edges=[float(i.strip()) for i in boundaries.split(",") if i.strip()]
        except ValueError as exc:
            st.info(validation_message(exc,locale,entry=True) if solar else str(exc));return
        try:
            if column=="diffuse_radiation_fraction_pct" and basis=="Days":
                from epw_climate_analyzer.solar_findings import diffuse_fraction_daily_occurrence
                table=diffuse_fraction_daily_occurrence(df,class_edges,daily_stat=statistic)
            else:
                table=occurrence_table(df,column,class_edges,basis=basis,daily_stat=statistic)
        except ValueError as exc:
            st.info(validation_message(exc,locale,fraction=column=="diffuse_radiation_fraction_pct") if solar else str(exc))
            return
        if table.empty:
            st.info(ui_text("no_occurrence",locale,"No complete observations support the selected occurrence basis.") if solar else "No complete observations support the selected occurrence basis.")
            return
        fig=occurrence_figure(table,unit,basis)
        from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
        note=generic_figure_interpretation(df,fig,"occurrence",domain="",
            column=column,args=(basis,statistic),locale=narrative_locale)
        mark_explorer(fig,locale=locale,quantity=LABELS.get(column,column),chart_type=chart_type)
        mark_narrative(fig,narrative_locale)
        render_plot(fig,note)


def render_profile_controls(df,column,unit,title,scope,default="Monthly"):
    from epw_climate_analyzer.i18n.explorer import explorer_locale, option_label, mark_explorer
    from epw_climate_analyzer.i18n.solar_explorer import SOLAR_COLUMNS,ui_text
    locale=explorer_locale(st.session_state)
    solar_locale=locale if column in SOLAR_COLUMNS else "en"
    def display(value):return option_label(value,locale)
    from epw_climate_analyzer.aggregations import profile_aggregations,profile_representation_options
    from epw_climate_analyzer.charts import time_series_profile_chart
    from epw_climate_analyzer.temporal_filtering import INTERANNUAL_OVERLAY
    periods=list(profile_aggregations(df,column))
    if not periods:raise ValueError("No supported temporal aggregation.")
    key=scope+"_aggregation"
    if st.session_state.get(key) not in periods:st.session_state[key]=default if default in periods else periods[0]
    aggregation=st.selectbox(display("Aggregation"),periods,key=key,format_func=display)
    representations=profile_representation_options(df,column,aggregation)
    if len(representations)==1:
        representation=representations[0]
        st.caption(ui_text("displayed_stat",solar_locale,"Displayed statistic: "+representation,stat=display(representation)))
    else:
        key=scope+"_profile_representation"
        if st.session_state.get(key) not in representations:st.session_state[key]=representations[0]
        representation=st.selectbox(display("Representation"),representations,format_func=display,key=key)
    if aggregation=="Native":st.caption(ui_text("native_scope",solar_locale,"Native observations retain their actual timestamps and are not pooled across years."))
    elif time_basis(df)==INTERANNUAL_OVERLAY:
        st.caption(ui_text("yearly_scope",solar_locale,"Each real year is aggregated separately using canonical quantity semantics. Optional envelopes describe the distribution of those yearly values."))
    elif representation=="Total":
        st.caption(ui_text("total_scope",solar_locale,"Sum of valid source interval quantities; calendar profiles average equivalent per-year totals. No missing values are synthesized."))

    fig=time_series_profile_chart(df,column,aggregation,f"{title} · {aggregation} · {representation}",unit,representation)
    if locale!="en":
        mark_explorer(fig,locale=locale,quantity=title.split(": ",1)[-1],chart_type="Time series / Profile",period=aggregation,representation=representation)
    return fig


def render_generic_variable_page(
    df: pd.DataFrame,
    variable_labels: list[str],
    default_variable: str,
    title_prefix: str,
    interpretation_factory: Callable[[pd.DataFrame, str, str, str], str] | None = None,
    temperature_thresholds: tuple[float, float] | None = None,
    fixed_variable_label: str | None = None,
    variable_key: str | None = None,
) -> None:
    """Render a generic variable explorer with chart-type and aggregation controls."""
    from epw_climate_analyzer.i18n.explorer import explorer_locale, option_label, mark_explorer
    from epw_climate_analyzer.i18n import tr
    locale=explorer_locale(st.session_state)
    def display(value):return option_label(value,locale)
    from epw_climate_analyzer.i18n.solar_explorer import ui_text
    solar=title_prefix in ("Solar radiation","Solar surface irradiation")
    solar_locale=locale if solar else "en"
    if locale!="en" and not solar:st.caption(tr("explorer.extended_partial",locale=locale))
    available_labels = [
        label
        for label in variable_labels
        if VARIABLES[label][0] in df.columns
        and pd.to_numeric(df[VARIABLES[label][0]], errors="coerce").notna().any()
    ]
    if not available_labels:
        st.info(ui_text("no_quantities",solar_locale,"No measured numeric variables required by this explorer are available in the loaded dataset."))
        return
    selected_default = default_variable if default_variable in available_labels else available_labels[0]
    if fixed_variable_label is not None:
        if fixed_variable_label not in available_labels:
            st.info(ui_text("unavailable",solar_locale,"The selected quantity is not available in the active climate data."))
            return
        variable_label = fixed_variable_label
    else:
        variable_label = st.selectbox(display("Variable"), available_labels, index=available_labels.index(selected_default), key=variable_key or ("r223_wind_variable" if title_prefix=="Wind" else "r223_temperature_variable" if locale!="en" or title_prefix=="Temperature" else None),format_func=display)
    column, unit = VARIABLES[variable_label]
    chart_types = [
        "Time series / Profile",
        "Heat map",
        "Duration curve",
        "Histogram",
        "Monthly boxplot",
        "Monthly violin plot",
    ]
    from epw_climate_analyzer.extended_visualization import compatible_types, probability_figure, amplitude_figure, hourly_capable
    chart_types.extend(compatible_types(df,column))
    scope = "explorer_" + title_prefix.lower().replace(" ", "_")
    if title_prefix.startswith("Temperature") and unit in ("°C","K") and hourly_capable(df):
        chart_types.append("Amplitude")
    chart_key=scope+"_chart_type"
    old_type=st.session_state.get(chart_key)
    if old_type in ("Profile with min-mean-max ribbon","Middle 90% range with median"):
        st.session_state[scope+"_profile_representation"]="Min–mean–max" if old_type.startswith("Profile") else "P05–median–P95"
        st.session_state[chart_key]="Time series / Profile"
    if st.session_state.get(chart_key) not in chart_types:st.session_state[chart_key]=chart_types[0]
    chart_type = st.selectbox(display("Chart type"), chart_types, format_func=display,key=chart_key)
    if chart_type=="Amplitude":
        aggregation=st.selectbox(display("Aggregation"),["Daily","Weekly","Monthly","Seasonal","Annual"],
                                 format_func=display,key=scope+"_amplitude_aggregation")
        fig=amplitude_figure(df,column,aggregation,variable_label)
        from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
        from epw_climate_analyzer.i18n.scientific import admitted_locale,mark_narrative
        narrative_locale=admitted_locale(df,column,chart_type,locale,fig)
        note=generic_figure_interpretation(df,fig,"amplitude",domain=title_prefix,
            column=column,args=(aggregation,),locale=narrative_locale)
        mark_explorer(fig,locale=locale,quantity=variable_label,chart_type=chart_type)
        mark_narrative(fig,narrative_locale)
        render_plot(fig,note)
        return
    if chart_type in ("Typical daily profile","Monthly occurrence classes","Ridgeline plot"):
        render_extended_variable_chart(df,column,unit,chart_type,key_prefix=scope)
        return
    chart_df = df
    if column == "liquid_precipitation_depth_mm" and chart_type in {
        "Duration curve", "Histogram", "Monthly boxplot", "Monthly violin plot"
    }:
        distribution_basis = st.radio(
            "Distribution basis",
            ["Wet intervals only", "All intervals including dry periods"],
            index=0,
            horizontal=True,
            help=(
                "Wet intervals only describes the precipitation-event distribution. "
                "All intervals includes the physical zero-precipitation mass and therefore also describes dry-period frequency."
            ),
        )
        if distribution_basis == "Wet intervals only":
            wet = pd.to_numeric(df[column], errors="coerce").gt(0.0)
            chart_df = df.loc[wet].copy()
            chart_df.attrs.update(df.attrs)
            if chart_df.empty:
                st.info("No wet precipitation intervals remain in the active Data filter.")
                return
            st.caption("Distribution calculated from observed intervals with precipitation depth > 0 mm; dry intervals are excluded.")
        else:
            st.caption("Distribution includes observed dry intervals at 0 mm as well as wet intervals.")
    if chart_type == "Heat map":
        heatmap_period = st.selectbox(display("Heat-map aggregation"), ["Day", "Week", "Month"], format_func=display,index=0,key=scope+"_heatmap_period")
        compare_options = ["Hour of day"] if time_basis(df) == CHRONOLOGICAL else ["Hour of day", "Year"]
        compare_across = st.selectbox(display("Compare across"), compare_options,format_func=display,index=0,key=scope+"_compare_across")
        if time_basis(df) == CHRONOLOGICAL and is_multiyear(df):
            st.caption(ui_text("chronological_heatmap",solar_locale,"Chronological heat maps keep every real day, week or month in sequence across years. Switch Time basis to Calendar profile to align equivalent calendar periods and compare years directly."))
        from epw_climate_analyzer.aggregations import heatmap_scope_statistics,heatmap_has_single_observation_cells
        from epw_climate_analyzer.charts import TEMPERATURE_HEATMAP_COLUMNS
        single=heatmap_has_single_observation_cells(df,heatmap_period,compare_across)
        statistic_options = list(heatmap_scope_statistics(df,column,heatmap_period,compare_across))
        default_statistic = heatmap_default_statistic(column)
        statistic_labels = {
            "P05": "Lower 5% boundary (P05)",
            "P95": "Upper 5% boundary (P95)",
        }
        if single:
            statistic=default_statistic
            st.caption(ui_text("single_cell",solar_locale,"One source observation per occupied day–hour cell; no statistical reduction is needed."))
        elif len(statistic_options)==1:
            statistic=statistic_options[0]
        else:
            statistic_key=scope+"_statistic"
            if st.session_state.get(statistic_key) not in statistic_options:st.session_state[statistic_key]=default_statistic
            statistic = st.selectbox(
                display("Statistic"),statistic_options,key=statistic_key,
                format_func=lambda value: display(statistic_labels.get(value,value)),
                help=ui_text("cell_help",solar_locale,"The statistic reduces all source observations contributing to a cell. P05–P95 describes the middle 90% of observations. Extensive variables default to Total; state variables default to Mean."),
            )
        cell_label="Observed value" if single else statistic
        if compare_across == "Year":
            st.caption(
                ui_text("year_comparison",solar_locale,"Year comparison preserves real calendar years from the current Data filter even when the global Time basis is Calendar profile.")
            )
        if column in TEMPERATURE_HEATMAP_COLUMNS:
            temperature_thresholds=temperature_thresholds or tuple(st.session_state.get("_p6_temperature_thresholds",(18.,26.)))
            if title_prefix == "Temperature":
                with st.expander("Temperature colour scale",expanded=False):
                    left,right=st.columns(2)
                    lower=left.slider("Lower colour reference [°C]",-5.,25.,float(temperature_thresholds[0]),.5,key=scope+"_colour_reference_lower")
                    upper=right.slider("Upper colour reference [°C]",15.,40.,float(temperature_thresholds[1]),.5,key=scope+"_colour_reference_upper")
                    if lower>upper:
                        st.error("Lower colour reference must not exceed upper colour reference.")
                        return
                    temperature_thresholds=(lower,upper)
                    st.session_state["_p6_temperature_thresholds"]=temperature_thresholds
                    st.caption("These reference values adjust the common colour mapping only; they do not change the observed temperatures or imply heating/cooling demand.")
            st.caption("Common continuous absolute temperature colour scale; colours indicate temperature, not comfort or heating/cooling demand.")
        fig = temporal_heatmap_chart(
            df,
            column,
            heatmap_period.lower(),
            compare_across,
            statistic,
            f"{title_prefix}: {variable_label} {heatmap_period.lower()} × {compare_across.lower()} heat map · {cell_label}",
            unit,
            temperature_thresholds=temperature_thresholds if column in TEMPERATURE_HEATMAP_COLUMNS else None,
        )
    else:
        if chart_type=="Time series / Profile":
            fig=render_profile_controls(df,column,unit,f"{title_prefix}: {variable_label}",scope)
        elif chart_type == "Duration curve":
            ascending = st.checkbox(display("Ascending order"), value=False,key=scope+"_ascending")
            direction = "ascending" if ascending else "descending"
            axis_representation=st.selectbox(display("Axis representation"),["Physical hours","Probability [%]"],format_func=display,key=scope+"_duration_axis_representation")
            fig = (probability_figure(chart_df,column,unit,ascending) if axis_representation=="Probability [%]"
                   else duration_chart(chart_df, column, f"{title_prefix}: {variable_label} {direction} duration curve", unit, ascending=ascending))
            from epw_climate_analyzer.p4_design_charts import add_design_quantiles,supports_design_quantiles,duration_quantile_controls,DESIGN_NOTE
            if supports_design_quantiles(chart_df,column):
                percentages=duration_quantile_controls(st,locale=solar_locale)
                if percentages:
                    add_design_quantiles(fig,chart_df,column,unit,ascending=ascending,
                                         percentage=axis_representation=="Probability [%]",percentages=percentages)
                    st.caption(tr("finding.profile.quantile_full",locale=locale) if locale!="en" else DESIGN_NOTE)
        elif chart_type == "Histogram":
            bins = st.slider(display("Histogram bins"), 10, 120, 40,key=scope+"_bins")
            fig = histogram_chart(chart_df, column, f"{title_prefix}: {variable_label} histogram", unit, bins=bins)
        elif chart_type == "Monthly violin plot":
            fig = monthly_box_chart(chart_df, column, f"{title_prefix}: {variable_label} monthly violin plot", unit, violin=True)
        else:
            fig = monthly_box_chart(chart_df, column, f"{title_prefix}: {variable_label} monthly boxplot", unit, violin=False)

    from epw_climate_analyzer.i18n.scientific import admitted_locale,mark_narrative
    narrative_locale=admitted_locale(chart_df,column,chart_type,locale,fig)
    if chart_type=="Time series / Profile":
        from epw_climate_analyzer.profile_interpretation import profile_interpretation
        text=profile_interpretation(
            chart_df,fig,chart_type,domain=title_prefix,column=column,
            thresholds=temperature_thresholds or (18.,26.),locale=narrative_locale,
            plane=chart_df.attrs.get("r24_solar_plane",
                                     "reference vertical south-facing plane"))
        mark_narrative(fig,narrative_locale)
        render_plot(fig,text)
        return
    from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation,quantity_domain
    family=quantity_domain(column,title_prefix)
    if family.startswith(("Temperature","Humidity","Wind","Solar","Sky","Illuminance","Precipitation","Snow")):
        args=()
        if chart_type=="Heat map":
            args=(heatmap_period.lower(),compare_across,statistic)
        elif chart_type in ("Duration curve","Histogram","Monthly boxplot","Monthly violin plot"):
            basis="wet" if column=="liquid_precipitation_depth_mm" and distribution_basis=="Wet intervals only" else "all"
            args=(basis,ascending,"probability" if axis_representation=="Probability [%]" else "hours") if chart_type=="Duration curve" else (basis,)
        text=generic_figure_interpretation(chart_df,fig,chart_type,
            domain=title_prefix,column=column,args=args,
            thresholds=temperature_thresholds or (18.,26.),locale=narrative_locale)
    elif interpretation_factory:
        text=interpretation_factory(chart_df,column,variable_label.lower(),unit)
    else:
        text=variable_interpretation(chart_df,column,variable_label.lower(),unit)
    if chart_type in ("Heat map","Duration curve","Histogram","Monthly boxplot","Monthly violin plot"):
        mark_explorer(fig,locale=locale,quantity=variable_label,chart_type=chart_type,
            period=heatmap_period if chart_type=="Heat map" else None,
            comparison=compare_across if chart_type=="Heat map" else None,
            statistic=cell_label if chart_type=="Heat map" else None)
    mark_narrative(fig,narrative_locale)
    render_plot(fig, text)


def get_comparison_payloads() -> list[dict[str, object]]:
    """Return EPW payloads currently stored in the comparison basket."""
    payloads = st.session_state.get("comparison_climate_payloads", [])
    return payloads if isinstance(payloads, list) else []


def save_comparison_payloads(payloads: list[dict[str, object]]) -> None:
    """Store comparison-basket payloads in Streamlit session state."""
    st.session_state["comparison_climate_payloads"] = payloads


def add_to_comparison_basket(name: str, payload: bytes, source: str, display_name: str | None = None) -> None:
    """Add an EPW file payload to the multi-climate comparison basket."""
    payloads = get_comparison_payloads()
    display = (display_name or name).strip() or name
    duplicate = any(item.get("name") == name and item.get("source") == source for item in payloads)
    if duplicate:
        st.info(f"`{display}` is already in the comparison basket.")
        return
    payloads.append(
        {
            "climate_id": str(uuid4()),
            "name": name,
            "display_name": display,
            "payload": payload,
            "source": source,
        }
    )
    save_comparison_payloads(payloads)


def clear_comparison_basket() -> None:
    """Remove all climates from the comparison basket."""
    st.session_state.pop("comparison_climate_payloads", None)


def remove_from_comparison_basket(climate_id: str) -> None:
    """Remove one climate from the comparison basket by its internal ID."""
    payloads = [item for item in get_comparison_payloads() if item.get("climate_id") != climate_id]
    save_comparison_payloads(payloads)


def load_comparison_datasets(
    payloads: list[dict[str, object]],
    pressure_mode: str,
    custom_pressure_pa: float | None,
) -> list[ClimateDataset]:
    """Parse comparison EPW payloads and return normalized climate datasets."""
    datasets: list[ClimateDataset] = []
    for item in payloads:
        try:
            epw, data, issues = load_epw_from_bytes(
                str(item["name"]),
                bytes(item["payload"]),
                pressure_mode,
                custom_pressure_pa,
                include_psychrometrics=True,
                include_solar=True,
            )
            datasets.append(
                ClimateDataset(
                    climate_id=str(item["climate_id"]),
                    display_name=str(item.get("display_name") or item["name"]),
                    source=str(item.get("source", "")),
                    epw=epw,
                    data=data,
                    issues=issues,
                )
            )
        except Exception as exc:
            st.error(f"Failed to load comparison climate `{item.get('display_name', item.get('name', 'unknown'))}`: {exc}")
    return datasets


def render_comparison_basket_manager(active_file: ClimateFilePayload | None) -> None:
    """Render controls for adding, renaming and removing comparison climates."""
    # Compare Climates must not depend on the Find climate map dependency gate.
    # Keep all catalog/download helpers page-local so direct navigation to this
    # page is safe in a fresh Streamlit process.
    from epw_climate_analyzer.catalog_runtime import catalog_runtime_summary, station_provenance_text
    from epw_climate_analyzer.climate_sources import download_station_epw, filter_station_catalog

    st.subheader("Climate selection")
    st.write("Compare several EPW climates using ranked metrics, overlays, small multiples and differences to a reference climate.")
    st.caption("Add two or more EPW climates. All comparison metrics are calculated from EPW hourly data only.")

    col_a, col_b, col_c = st.columns([1, 1, 1])
    with col_a:
        if active_file is not None and st.button("Add active climate to comparison", type="secondary"):
            add_to_comparison_basket(active_file.name, active_file.payload, active_file.source, active_file.name)
            st.rerun()
    with col_b:
        if st.button("Remove all climates", type="secondary"):
            clear_comparison_basket()
            st.rerun()
    with col_c:
        st.write(f"Selected climates: **{len(get_comparison_payloads())}**")

    uploaded = st.file_uploader(
        "Add local EPW files to comparison",
        type=["epw"],
        accept_multiple_files=True,
        key="comparison_local_epw_upload",
    )
    if uploaded:
        if st.button("Add uploaded EPW files", type="primary"):
            for file in uploaded:
                add_to_comparison_basket(file.name, file.getvalue(), "Local comparison upload | user-provided EPW | transient session", file.name)
            st.rerun()

    with st.expander("Add Climate.OneBuilding station to comparison", expanded=False):
        try:
            catalog = cached_station_catalog()
        except Exception as exc:
            st.error(f"The versioned station catalog failed integrity/provenance validation: {exc}")
            catalog = pd.DataFrame()
        if catalog.empty:
            st.warning("No reviewed Climate.OneBuilding station catalog is available in this release.")
        else:
            st.caption(catalog_runtime_summary(catalog))
            c1, c2, c3 = st.columns([2, 1, 1])
            search_text = c1.text_input("Station search", value="", key="comparison_station_search")
            countries = sorted([value for value in catalog["country"].dropna().unique().tolist() if str(value).strip()])
            datasets = sorted([value for value in catalog["dataset"].dropna().unique().tolist() if str(value).strip()])
            selected_countries = c2.multiselect("Station countries", countries, default=[], key="comparison_station_countries")
            selected_datasets = c3.multiselect("Station datasets", datasets, default=[], key="comparison_station_datasets")
            filtered_catalog = filter_station_catalog(
                catalog,
                search_text=search_text,
                countries=selected_countries if selected_countries else None,
                datasets=selected_datasets if selected_datasets else None,
            )
            st.caption(f"Matching stations: {len(filtered_catalog):,}")
            if not filtered_catalog.empty:
                station_options = station_options_from_catalog(filtered_catalog, limit=10000)
                label = st.selectbox("Station", list(station_options.keys()), key="comparison_station_select")
                selected = filtered_catalog[filtered_catalog["station_id"] == station_options[label]].iloc[0]
                if st.button("Download and add selected station", type="primary"):
                    try:
                        with st.spinner("Downloading and extracting station EPW..."):
                            result = download_station_epw(selected)
                        display = f"{selected.get('name', result.file_name)} — {selected.get('country', '')}"
                        source_text = station_provenance_text(
                            selected,
                            final_download_url=result.source_url,
                            archive_name=result.extracted_from,
                        )
                        add_to_comparison_basket(result.file_name, result.payload, source_text, display)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Station download failed: {exc}")

    payloads = get_comparison_payloads()
    if payloads:
        st.markdown("#### Selected climates")
        for item in payloads:
            cols = st.columns([3, 4, 1])
            current_name = str(item.get("display_name", item.get("name", "Climate")))
            new_name = cols[0].text_input("Display name", value=current_name, key=f"rename_{item['climate_id']}")
            item["display_name"] = new_name
            cols[1].caption(f"File: `{item.get('name')}`  \\nSource: {item.get('source', '')}")
            if cols[2].button("Remove", key=f"remove_{item['climate_id']}"):
                remove_from_comparison_basket(str(item["climate_id"]))
                st.rerun()
        save_comparison_payloads(payloads)


def filter_comparison_climates(climates: list[ClimateDataset], months: list[int], hours: list[int]) -> list[ClimateDataset]:
    """Apply comparison-specific month and hour filters to each climate dataset."""
    filtered: list[ClimateDataset] = []
    for climate in climates:
        data = filter_by_months_and_hours(climate.data, months=months, hours=hours)
        filtered.append(ClimateDataset(climate.climate_id, climate.display_name, climate.source, climate.epw, data, climate.issues))
    return filtered


def comparison_controls(climates: list[ClimateDataset]) -> tuple[str, str, list[int], list[int]]:
    """Render common comparison controls and return reference, mode, months and hours."""
    climate_names = [climate.display_name for climate in climates]
    modes = ["Auto", "Overlay", "Small multiples", "Difference to reference", "Ranked summary"]
    state = st.session_state
    # Widget state can be cleaned when the management tab is active.
    # Preserve only the small shared comparison preferences, never climate frames.
    saved = state.get("_comparison_control_preferences", {})
    reference = saved.get("reference", climate_names[0])
    if reference not in climate_names:
        reference = climate_names[0]
    mode = saved.get("display_mode", "Auto")
    if mode not in modes:
        mode = "Auto"
    if state.get("comparison_reference") not in climate_names:
        state["comparison_reference"] = reference
    if state.get("comparison_display_mode") not in modes:
        state["comparison_display_mode"] = mode
    if "comparison_month_names" not in state:
        state["comparison_month_names"] = [m for m in saved.get("months", list(MONTHS)) if m in MONTHS]
    c1, c2, c3 = st.columns([1, 1, 2])
    reference = c1.selectbox("Reference climate", climate_names, key="comparison_reference")
    display_mode = c2.selectbox("Display mode", modes, key="comparison_display_mode")
    selected_month_names = c3.multiselect("Comparison months", list(MONTHS), key="comparison_month_names")
    hour_range = st.slider("Comparison hour range", min_value=0, max_value=23,
                           value=tuple(saved.get("hour_range", (0, 23))), key="comparison_hour_range")
    state["_comparison_control_preferences"] = {
        "reference": reference, "display_mode": display_mode,
        "months": list(selected_month_names), "hour_range": tuple(hour_range),
    }
    months = [MONTHS[m] for m in selected_month_names]
    hours = list(range(hour_range[0], hour_range[1] + 1))
    return reference, display_mode, months, hours


def get_reference_and_target(climates: list[ClimateDataset], reference_name: str, target_name: str | None = None) -> tuple[ClimateDataset, ClimateDataset]:
    """Return reference and target climate datasets for difference charts."""
    reference = next((climate for climate in climates if climate.display_name == reference_name), climates[0])
    candidates = [climate for climate in climates if climate.display_name != reference_name]
    if target_name:
        target = next((climate for climate in climates if climate.display_name == target_name), candidates[0] if candidates else reference)
    else:
        target = candidates[0] if candidates else reference
    return reference, target


def render_compare_summary(climates: list[ClimateDataset], reference_name: str) -> None:
    """Render summary tables and ranked metrics for climate comparison."""
    metrics = climate_summary_metrics(climates)
    st.subheader("Summary metrics")
    st.dataframe(metrics, hide_index=True, use_container_width=True)
    st.download_button(
        "Download comparison summary as CSV",
        data=metrics.to_csv(index=False).encode("utf-8"),
        file_name="climate_comparison_summary.csv",
        mime="text/csv",
    )
    numeric_columns = [col for col in metrics.columns if pd.api.types.is_numeric_dtype(metrics[col])]
    if not numeric_columns:
        st.info("No numeric comparison metrics are available.")
        return
    default_metric = "Annual mean T [°C]" if "Annual mean T [°C]" in numeric_columns else numeric_columns[0]
    metric = st.selectbox("Ranked metric", numeric_columns, index=numeric_columns.index(default_metric))
    from epw_climate_analyzer.comparison import ranked_metric_interpretation
    fig = ranked_metric_chart(metrics, metric)
    render_plot(fig, ranked_metric_interpretation(metrics, metric, reference_name))


def render_compare_temperature(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render temperature comparison charts."""
    st.subheader("Temperature comparison")
    chart = st.selectbox(
        "Temperature chart",
        [
            "Monthly temperature profile",
            "Temperature duration curve",
            "Monthly temperature boxplots",
            "Temperature heatmap",
            "Temperature difference heatmap",
            "HDD/CDD comparison",
            "Heating and cooling season timeline",
            "Extreme temperature ranking",
        ],
    )
    mode = choose_display_mode(chart, display_mode, len(climates))
    if chart == "Monthly temperature profile":
        statistic = st.selectbox("Monthly statistic", ["mean", "p05", "p95", "min", "max"], index=0)
        table = monthly_profile_table(climates, "dry_bulb_temperature_c", statistic=statistic)
        if mode == "Difference to reference":
            fig = monthly_difference_chart(table, reference_name, "Monthly dry-bulb temperature profile", "Temperature [°C]")
        elif mode == "Small multiples":
            fig = small_multiple_monthly_chart(table, "Monthly dry-bulb temperature profile", "Temperature [°C]")
        elif mode == "Ranked summary":
            metrics = climate_summary_metrics(climates)
            fig = ranked_metric_chart(metrics, "Annual mean T [°C]")
        else:
            fig = overlay_monthly_chart(table, "Monthly dry-bulb temperature profile", "Temperature [°C]")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Temperature duration curve":
        ascending = st.checkbox("Ascending sort", value=False)
        fig = duration_comparison_chart(climates, "dry_bulb_temperature_c", "Dry-bulb temperature duration curves", "Temperature [°C]", ascending=ascending)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Monthly temperature boxplots":
        mode_box = st.radio("Boxplot mode", ["Compare climates for selected month", "Compare months for selected climate"], horizontal=True)
        selected_month = st.slider("Selected month", 1, 12, 7)
        selected_climate = st.selectbox("Selected climate", [c.display_name for c in climates])
        fig = monthly_box_compare_chart(climates, "dry_bulb_temperature_c", mode_box, selected_month, selected_climate, "Monthly temperature boxplot", "Temperature [°C]")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Temperature heatmap":
        row_group = st.radio("Heatmap period axis", ["day", "week", "month"], horizontal=True)
        heat_threshold = st.slider("Heatmap heating threshold [°C]", -5.0, 25.0, 18.0, 0.5, key="compare_temp_heat_threshold")
        cool_threshold = st.slider("Heatmap cooling threshold [°C]", 15.0, 40.0, 26.0, 0.5, key="compare_temp_cool_threshold")
        fig = heatmap_small_multiples(climates, "dry_bulb_temperature_c", row_group, "Dry-bulb temperature heatmap comparison", "°C", temperature_thresholds=(heat_threshold, cool_threshold))
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Temperature difference heatmap":
        targets = [c.display_name for c in climates if c.display_name != reference_name]
        if not targets:
            st.warning("Difference mode requires at least one non-reference climate.")
            return
        target_name = st.selectbox("Target climate", targets)
        row_group = st.radio("Difference heatmap rows", ["day", "week", "month"], horizontal=True, key="temp_diff_rows")
        reference, target = get_reference_and_target(climates, reference_name, target_name)
        fig = difference_heatmap_chart(reference, target, "dry_bulb_temperature_c", row_group, f"Dry-bulb temperature difference: {target.display_name} minus {reference.display_name}", "Δ °C")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "HDD/CDD comparison":
        fig = hdd_cdd_grouped_chart(climate_summary_metrics(climates))
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Heating and cooling season timeline":
        heat_base = st.slider("Heating base temperature [°C]", 5.0, 25.0, 18.0, 0.5)
        cool_base = st.slider("Cooling base temperature [°C]", 18.0, 35.0, 26.0, 0.5)
        fig = heating_cooling_season_timeline(climates, heat_base, cool_base)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    else:
        metric = st.selectbox("Extreme metric", ["Annual min T [°C]", "Annual max T [°C]", "T P01 [°C]", "T P99 [°C]", "Frost hours [h]", "Hot hours >30 °C [h]", "Tropical nights [d]"])
        fig = ranked_metric_chart(climate_summary_metrics(climates), metric)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_humidity(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render humidity and psychrometric comparison charts."""
    st.subheader("Humidity and psychrometric comparison")
    chart = st.selectbox(
        "Humidity chart",
        [
            "Humidity ratio monthly profile",
            "Humidity ratio duration curve",
            "Outdoor-air enthalpy duration curve",
            "Psychrometric climate zones",
            "Moisture and latent-load ranking",
        ],
    )
    mode = choose_display_mode(chart, display_mode, len(climates))
    if chart == "Humidity ratio monthly profile":
        table = monthly_profile_table(climates, "humidity_ratio_g_kg", statistic="mean")
        if mode == "Difference to reference":
            fig = monthly_difference_chart(table, reference_name, "Monthly humidity ratio", "Humidity ratio [g/kg]")
        elif mode == "Small multiples":
            fig = small_multiple_monthly_chart(table, "Monthly humidity ratio", "Humidity ratio [g/kg]")
        else:
            fig = overlay_monthly_chart(table, "Monthly humidity ratio", "Humidity ratio [g/kg]")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Humidity ratio duration curve":
        fig = duration_comparison_chart(climates, "humidity_ratio_g_kg", "Humidity ratio duration curves", "Humidity ratio [g/kg]", ascending=False)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Outdoor-air enthalpy duration curve":
        fig = duration_comparison_chart(climates, "moist_air_enthalpy_kj_kg", "Outdoor-air enthalpy duration curves", "Enthalpy [kJ/kg dry air]", ascending=False)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Psychrometric climate zones":
        chart_type = st.radio("Psychrometric axes", ["T-d", "i-d"], horizontal=True, key="compare_psych_axes")
        representation = st.radio(
            "Representation",
            ["Climate contour", "Distribution grid", "Points"],
            index=0,
            horizontal=True,
            key="compare_psych_representation",
            help=(
                "Climate contour is the primary comparison view. Distribution grid and Points remain available as secondary diagnostic representations; they provide complementary views of the same climate distribution."
            ),
        )
        zone_coverage = 0.90
        zone_interior_style = "Density gradient"
        additional_contour_coverages: list[float] = []
        if representation == "Climate contour":
            c1, c2 = st.columns([1, 1.4])
            coverage_pct = int(c1.slider("Outer contour coverage [%]", 50, 99, 90, 1, key="compare_psych_coverage"))
            zone_coverage = float(coverage_pct) / 100.0
            zone_interior_style = c2.selectbox(
                "Zone interior",
                ["Density gradient", "Sparse points", "Solid fill", "Contour only"],
                index=0,
                key="compare_psych_interior",
            )
            contour_options = list(range(1, coverage_pct))
            contour_defaults: list[int] = []
            selected_levels = st.multiselect(
                "Additional contour levels [%]",
                contour_options,
                default=contour_defaults,
                key="compare_psych_additional_contours",
                help="Multiple nested contours can be displayed simultaneously, for example 50% and 70% inside a 90% outer zone.",
            )
            additional_contour_coverages = [float(value) / 100.0 for value in selected_levels]
            st.caption(
                "Each contour is clipped to the physical 0...100% RH domain at the selected common psychrometric pressure. "
                "Additional contour levels are optional and can be combined freely."
            )
        elif representation == "Distribution grid":
            st.caption(
                "Distribution-grid comparison uses the original 1 °C × 5 %RH psychrometric cells. Climate hue identifies the dataset; cell opacity follows represented hours on one shared scale."
            )

        with st.expander("Chart overlays", expanded=True):
            overlay_c1, overlay_c2 = st.columns(2)
            show_givoni = overlay_c1.checkbox(
                "Show Givoni-Milne bioclimatic overlay",
                value=True,
                key="compare_psych_show_givoni",
            )
            show_heat_index = overlay_c2.checkbox(
                "Show heat-index overlay",
                value=False,
                key="compare_psych_show_heat_index",
            )
            st.caption(
                "Givoni-Milne zones and heat-index isolines use the same common psychrometric reference pressure as the compared climate representations."
            )

        reference = next((climate for climate in climates if climate.display_name == reference_name), climates[0])
        pressure_values = pd.to_numeric(reference.data.get("atmospheric_station_pressure_pa"), errors="coerce").dropna()
        if not pressure_values.empty:
            reference_climate_pressure = float(pressure_values.median())
        else:
            reference_climate_pressure = pressure_from_altitude_m(float(reference.epw.location.elevation_m or 0.0))
        grid_mode = st.selectbox(
            "Reference psychrometric pressure",
            [f"Reference climate — {reference_name}", "Standard atmosphere — 101325 Pa", "Custom pressure"],
            index=0,
            key="compare_psych_grid_pressure_mode",
            help=(
                "This pressure defines one common psychrometric display coordinate system for RH curves, points, grid cells and contours. Source station-pressure data remain unchanged."
            ),
        )
        if grid_mode == "Standard atmosphere — 101325 Pa":
            reference_grid_pressure = DEFAULT_PRESSURE_PA
        elif grid_mode.startswith("Reference climate"):
            reference_grid_pressure = reference_climate_pressure
        else:
            reference_grid_pressure = st.number_input(
                "Reference pressure [Pa]",
                min_value=30000.0,
                max_value=120000.0,
                value=float(round(reference_climate_pressure / 100.0) * 100.0),
                step=100.0,
                key="compare_psych_grid_pressure_custom",
            )
        st.caption(
            f"Shared axes are fixed across representations. Common psychrometric pressure: {float(reference_grid_pressure):,.0f} Pa. "
            "Points, distribution-grid cells, contours and the RH background are all projected to this same display pressure; source data are not modified."
        )

        fig = psychrometric_comparison_chart(
            climates,
            chart_type=chart_type,
            mode=display_mode,
            pressure_pa=reference_climate_pressure,
            data_display=representation,
            zone_coverage=zone_coverage,
            zone_interior_style=zone_interior_style,
            show_core_zone=False,
            additional_contour_coverages=additional_contour_coverages,
            reference_pressure_pa=float(reference_grid_pressure),
            show_givoni_overlay=show_givoni,
            show_heat_index_overlay=show_heat_index,
        )
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    else:
        metric = st.selectbox("Moisture metric", ["Mean humidity ratio [g/kg]", "Humidity ratio P95 [g/kg]", "Hours d >10 g/kg [h]", "Hours d <3 g/kg [h]", "Enthalpy P95 [kJ/kg]", "Maximum wet-bulb [°C]", "Dehumidification hours [h]", "Humidification hours [h]"])
        fig = ranked_metric_chart(climate_summary_metrics(climates), metric)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_solar(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render solar and radiation comparison charts."""
    st.subheader("Solar and radiation comparison")
    chart = st.selectbox(
        "Solar chart",
        [
            "Monthly GHI/DNI/DHI comparison",
            "Radiation duration curve",
            "Sun path",
            "Façade radiation by orientation",
            "Tilt sensitivity",
            "Orientation-tilt heatmap",
            "Solar and shading ranking",
        ],
    )
    mode = choose_display_mode(chart, display_mode, len(climates))
    if chart == "Monthly GHI/DNI/DHI comparison":
        radiation_label = st.selectbox("Radiation variable", ["GHI", "DNI", "DHI"], index=0)
        column = {"GHI": "global_horizontal_radiation_wh_m2", "DNI": "direct_normal_radiation_wh_m2", "DHI": "diffuse_horizontal_radiation_wh_m2"}[radiation_label]
        table = solar_monthly_comparison(climates, column)
        if mode == "Difference to reference":
            fig = monthly_difference_chart(table, reference_name, f"Monthly {radiation_label} irradiation", "Irradiation [kWh/m²]")
        elif mode == "Small multiples":
            fig = small_multiple_monthly_chart(table, f"Monthly {radiation_label} irradiation", "Irradiation [kWh/m²]")
        else:
            fig = overlay_monthly_chart(table, f"Monthly {radiation_label} irradiation", "Irradiation [kWh/m²]")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Radiation duration curve":
        variable = st.selectbox("Radiation variable", ["Global horizontal radiation", "Direct normal radiation", "Diffuse horizontal radiation"])
        column = VARIABLES[variable][0]
        fig = duration_comparison_chart(climates, column, f"{variable} duration curves", "Radiation [Wh/m²]", ascending=False)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Sun path":
        date_options = {"Winter solstice": "12-21", "Equinox": "03-21", "Summer solstice": "06-21"}
        selected = st.multiselect("Selected sun-path dates", list(date_options.keys()), default=list(date_options.keys()))
        dates = [date_options[item] for item in selected]
        fig = sun_path_comparison_chart(climates, mode=mode, selected_dates=dates)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Façade radiation by orientation":
        tilt = st.slider("Surface tilt [deg]", 0.0, 90.0, 90.0, 5.0)
        fig = facade_radiation_comparison_chart(climates, tilt)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Tilt sensitivity":
        azimuth = st.slider("Surface azimuth [deg]", 0.0, 359.0, 180.0, 5.0)
        fig = tilt_radiation_comparison_chart(climates, azimuth)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Orientation-tilt heatmap":
        fig = orientation_tilt_small_multiples(climates)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    else:
        metric = st.selectbox("Solar metric", ["Annual GHI [kWh/m²]", "Annual DNI [kWh/m²]", "Annual DHI [kWh/m²]", "Diffuse share [%]", "Shading indicator hours [h]"])
        fig = ranked_metric_chart(climate_summary_metrics(climates), metric)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_wind(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render wind comparison charts."""
    st.subheader("Wind comparison")
    chart = st.selectbox("Wind chart", ["Wind speed monthly profile", "Wind speed duration curve", "Wind rose", "Wind ranking"])
    mode = choose_display_mode(chart, display_mode, len(climates))
    if chart == "Wind speed monthly profile":
        table = monthly_profile_table(climates, "wind_speed_m_s", statistic="mean")
        if mode == "Difference to reference":
            fig = monthly_difference_chart(table, reference_name, "Monthly mean wind speed", "Wind speed [m/s]")
        elif mode == "Small multiples":
            fig = small_multiple_monthly_chart(table, "Monthly mean wind speed", "Wind speed [m/s]")
        else:
            fig = overlay_monthly_chart(table, "Monthly mean wind speed", "Wind speed [m/s]")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Wind speed duration curve":
        fig = duration_comparison_chart(climates, "wind_speed_m_s", "Wind speed duration curves", "Wind speed [m/s]", ascending=False)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Wind rose":
        fig = wind_rose_small_multiples(climates)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    else:
        metric = st.selectbox("Wind metric", ["Mean wind speed [m/s]", "Wind speed P95 [m/s]", "Calm hours <1 m/s [h]", "Strong wind hours >8 m/s [h]"])
        fig = ranked_metric_chart(climate_summary_metrics(climates), metric)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_natural_ventilation(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render natural-ventilation and night-flushing comparison charts."""
    st.subheader("Natural ventilation comparison")
    c1, c2, c3 = st.columns(3)
    t_min = c1.slider("NV minimum outdoor temperature [°C]", 0.0, 30.0, 16.0, 0.5)
    t_max = c2.slider("NV maximum outdoor temperature [°C]", 10.0, 40.0, 26.0, 0.5)
    d_max = c3.slider("NV maximum humidity ratio [g/kg]", 3.0, 20.0, 9.0, 0.5)
    chart = st.selectbox("Natural ventilation chart", ["Monthly NV hours", "NV heatmap", "NV difference heatmap", "Night flushing monthly hours", "NV and comfort ranking"])
    if chart == "Monthly NV hours":
        table = natural_ventilation_monthly_table(climates, t_min, t_max, d_max)
        if display_mode == "Difference to reference":
            fig = monthly_difference_chart(table, reference_name, "Monthly natural-ventilation suitable hours", "Hours")
        else:
            fig = overlay_monthly_chart(table, "Monthly natural-ventilation suitable hours", "Hours")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "NV heatmap":
        nv_climates = []
        for climate in climates:
            data = climate.data.copy()
            data["nv_eligible"] = natural_ventilation_condition(data, t_min_c=t_min, t_max_c=t_max, d_max_g_kg=d_max).astype(int)
            nv_climates.append(ClimateDataset(climate.climate_id, climate.display_name, climate.source, climate.epw, data, climate.issues))
        fig = heatmap_small_multiples(nv_climates, "nv_eligible", "day", "Natural-ventilation eligibility heatmap comparison", "0/1")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "NV difference heatmap":
        targets = [c.display_name for c in climates if c.display_name != reference_name]
        if not targets:
            st.warning("Difference mode requires at least one non-reference climate.")
            return
        target_name = st.selectbox("Target climate", targets, key="nv_diff_target")
        reference, target = get_reference_and_target(climates, reference_name, target_name)
        fig = natural_ventilation_difference_heatmap(reference, target, t_min, t_max, d_max)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Night flushing monthly hours":
        table = pd.DataFrame(index=range(1, 13))
        for climate in climates:
            mask = night_flushing_condition(climate.data)
            table[climate.display_name] = pd.Series(mask.astype(int).values, index=climate.data.index).groupby(climate.data["month_index"]).sum()
        table.index.name = "Month"
        fig = overlay_monthly_chart(table.fillna(0), "Monthly night-flushing potential", "Hours")
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    else:
        metric = st.selectbox("Ventilation/comfort metric", ["Natural ventilation hours [h]", "Night flushing hours [h]", "Comfort hours [h]", "Economizer hours [h]"])
        fig = ranked_metric_chart(climate_summary_metrics(climates), metric)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_passive_hvac(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render passive-design and HVAC indicator comparison charts."""
    st.subheader("Passive and HVAC comparison")
    chart = st.selectbox("Passive/HVAC chart", ["Passive strategy stacked bars", "Passive strategy calendar", "HVAC indicator ranking"])
    if chart == "Passive strategy stacked bars":
        fig = passive_strategy_stacked_comparison(climates)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    elif chart == "Passive strategy calendar":
        fig = passive_strategy_calendar_small_multiples(climates)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))
    else:
        metric = st.selectbox("HVAC indicator", ["HDD18 [K·h]", "CDD26 [K·h]", "Economizer hours [h]", "Dehumidification hours [h]", "Humidification hours [h]", "Shading indicator hours [h]"])
        fig = ranked_metric_chart(climate_summary_metrics(climates), metric)
        render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_difference(climates: list[ClimateDataset], reference_name: str) -> None:
    """Render explicit difference-to-reference comparison charts."""
    st.subheader("Difference to reference")
    targets = [c.display_name for c in climates if c.display_name != reference_name]
    if not targets:
        st.warning("Difference charts require at least one non-reference climate.")
        return
    target_name = st.selectbox("Target climate", targets, key="difference_target")
    variable_label = st.selectbox(
        "Difference variable",
        [
            "Dry-bulb temperature",
            "Humidity ratio",
            "Moist-air enthalpy",
            "Global horizontal radiation",
            "Wind speed",
            "Relative humidity",
        ],
    )
    column, unit = VARIABLES[variable_label]
    chart_type = st.radio("Difference chart type", ["Monthly difference", "Day/week/month × hour heatmap"], horizontal=True)
    reference, target = get_reference_and_target(climates, reference_name, target_name)
    if chart_type == "Monthly difference":
        table = monthly_profile_table([reference, target], column, extensive=column.endswith("_wh_m2"))
        fig = monthly_difference_chart(table, reference.display_name, f"Monthly difference: {variable_label}", unit)
    else:
        row_group = st.radio("Heatmap rows", ["day", "week", "month"], horizontal=True, key="generic_diff_rows")
        fig = difference_heatmap_chart(reference, target, column, row_group, f"{variable_label} difference: {target.display_name} minus {reference.display_name}", f"Δ {unit}")
    render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_data_quality(climates: list[ClimateDataset], reference_name: str) -> None:
    """Render data-quality comparison matrices."""
    st.subheader("Data-quality comparison")
    matrix = data_quality_matrix(climates)
    st.dataframe(matrix, hide_index=True, use_container_width=True)
    st.download_button(
        "Download data-quality comparison as CSV",
        data=matrix.to_csv(index=False).encode("utf-8"),
        file_name="climate_comparison_data_quality.csv",
        mime="text/csv",
    )
    metric = st.selectbox("Data-quality metric", [col for col in matrix.columns if col != "Climate"])
    fig = px.bar(matrix.sort_values(metric, ascending=True), x=metric, y="Climate", orientation="h", title=f"Data-quality comparison: {metric}")
    fig.update_layout(template="plotly_white", xaxis_title=metric, yaxis_title="Climate")
    render_plot(fig, comparison_interpretation(climate_summary_metrics(climates), reference_name))


def render_compare_climates(active_file: ClimateFilePayload | None, pressure_mode: str, custom_pressure_pa: float | None, active_pressure: float) -> None:
    """Render the selected comparison sub-tab, loading only its required data."""
    st.header("Compare climates")
    payloads = get_comparison_payloads()
    labels = [
        "Manage climates",
        "Summary",
        "Temperature",
        "Humidity / Psychrometrics",
        "Solar",
        "Wind",
        "Natural ventilation",
        "Passive / HVAC",
        "Difference to reference",
        "Data quality",
    ]
    tabs = st.tabs(labels, key="comparison_active_tab", on_change="rerun",
                   default="Manage climates" if len(payloads) < 2 else "Summary")
    if tabs[0].open:
        with tabs[0]:
            render_comparison_basket_manager(active_file)
        return

    active_index = next((i for i, tab in enumerate(tabs) if tab.open), None)
    if active_index is None:
        return
    with tabs[active_index]:
        if len(payloads) < 2:
            st.info("Add at least two EPW climates under Manage climates.")
            return
        climates = load_comparison_datasets(payloads, pressure_mode, custom_pressure_pa)
        if len(climates) < 2:
            st.warning("At least two valid climates are required after loading. Review Manage climates.")
            return

        st.caption(f"Comparing {len(climates)} climates")
        reference_name, display_mode, months, hours = comparison_controls(climates)
        climates = filter_comparison_climates(climates, months=months, hours=hours)
        if any(climate.data.empty for climate in climates):
            st.warning("The current comparison filters remove all data for at least one climate. Adjust the month or hour filter.")
            return

        if active_index == 1:
            render_compare_summary(climates, reference_name)
        elif active_index == 2:
            render_compare_temperature(climates, reference_name, display_mode)
        elif active_index == 3:
            render_compare_humidity(climates, reference_name, display_mode)
        elif active_index == 4:
            render_compare_solar(climates, reference_name, display_mode)
        elif active_index == 5:
            render_compare_wind(climates, reference_name, display_mode)
        elif active_index == 6:
            render_compare_natural_ventilation(climates, reference_name, display_mode)
        elif active_index == 7:
            render_compare_passive_hvac(climates, reference_name, display_mode)
        elif active_index == 8:
            render_compare_difference(climates, reference_name)
        elif active_index == 9:
            render_compare_data_quality(climates, reference_name)


def render_calculated_epw_statistics(df: pd.DataFrame) -> None:
    """Render calculated EPW-derived statistics inside the Overview page.

    The section uses only the active EPW hourly table and columns derived from
    that EPW file. It does not parse or depend on companion weather-package
    files such as DDY, STAT, RAIN, CLM, WEA or PVSyst.
    """
    st.subheader("Calculated EPW statistics")
    st.caption(
        "All metrics below are calculated from the active EPW hourly data and the "
        "derived psychrometric, solar-position and decision-indicator columns."
    )

    tables = calculated_statistics_tables(df)
    tab_names = [
        "Dataset",
        "Temperature",
        "Humidity and psychrometrics",
        "Solar and daylight",
        "Wind",
        "Sky, precipitation and snow",
        "Decision indicators",
        "Monthly summary",
        "Seasonal summary",
        "Extreme days",
    ]
    tabs = st.tabs(tab_names)

    for tab, name in zip(tabs[:7], tab_names[:7], strict=False):
        with tab:
            table = tables[name]
            st.dataframe(table, hide_index=True, use_container_width=True)
            st.download_button(
                f"Download {name.lower()} statistics as CSV",
                data=table.to_csv(index=False).encode("utf-8"),
                file_name=f"epw_{name.lower().replace(' ', '_').replace(',', '')}_statistics.csv",
                mime="text/csv",
            )

    with tabs[7]:
        monthly = monthly_climate_summary(df)
        st.dataframe(monthly, hide_index=True, use_container_width=True)
        numeric_columns = [col for col in monthly.columns if col != "Month" and pd.api.types.is_numeric_dtype(monthly[col])]
        if numeric_columns:
            metric = st.selectbox("Monthly chart metric", numeric_columns, index=numeric_columns.index("Mean dry-bulb [°C]") if "Mean dry-bulb [°C]" in numeric_columns else 0)
            fig = px.bar(monthly, x="Month", y=metric, title=f"Monthly summary: {metric}",color_discrete_sequence=[semantic_color_from_text(metric)])
            fig.update_layout(template="plotly_white", xaxis_title="Month", yaxis_title=metric)
            st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False, "scrollZoom": True}, key=next_plot_key())
        st.download_button(
            "Download monthly summary as CSV",
            data=monthly.to_csv(index=False).encode("utf-8"),
            file_name="epw_monthly_summary.csv",
            mime="text/csv",
        )

    with tabs[8]:
        seasonal = seasonal_climate_summary(df)
        st.dataframe(seasonal, hide_index=True, use_container_width=True)
        numeric_columns = [col for col in seasonal.columns if col != "Season" and pd.api.types.is_numeric_dtype(seasonal[col])]
        if numeric_columns:
            metric = st.selectbox("Seasonal chart metric", numeric_columns, index=numeric_columns.index("Mean dry-bulb [°C]") if "Mean dry-bulb [°C]" in numeric_columns else 0)
            fig = px.bar(seasonal, x="Season", y=metric, title=f"Seasonal summary: {metric}",color_discrete_sequence=[semantic_color_from_text(metric)])
            fig.update_layout(template="plotly_white", xaxis_title="Season", yaxis_title=metric)
            st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False, "scrollZoom": True}, key=next_plot_key())
        st.download_button(
            "Download seasonal summary as CSV",
            data=seasonal.to_csv(index=False).encode("utf-8"),
            file_name="epw_seasonal_summary.csv",
            mime="text/csv",
        )

    with tabs[9]:
        extremes = extreme_day_summary(df)
        mode = st.selectbox("Extreme-day ranking", list(extremes.keys()))
        table = extremes[mode].reset_index().rename(columns={"index": "Date"})
        st.dataframe(table, hide_index=True, use_container_width=True)
        st.download_button(
            "Download selected extreme-day table as CSV",
            data=table.to_csv(index=False).encode("utf-8"),
            file_name=f"epw_{mode.lower().replace('-', '_').replace(' ', '_')}.csv",
            mime="text/csv",
        )

    render_interpretation(climate_statistics_interpretation(df))


def render_overview(epw, df: pd.DataFrame, full_df: pd.DataFrame, issues: list[object]) -> None:
    """Render the landing dashboard."""
    from epw_climate_analyzer.p6_dashboard import select_overview
    if select_overview(df,render_plot,location=f"{epw.location.city}, {epw.location.country}",source=epw.name,reference_df=full_df):
        return
    st.header("EPW Climate Analyzer")
    st.write("Interactive climate-analysis dashboard for architecture and HVAC decision support.")
    # Overview follows the same global data selection as every analysis page.
    metric_cards(df)

    col1, col2 = st.columns([1, 2])
    with col1:
        st.subheader("Location")
        st.dataframe(pd.DataFrame(location_summary(epw.location).items(), columns=["Field", "Value"]), hide_index=True)
    with col2:
        st.subheader("Supported chart families")
        st.markdown(
            """
            - Time-series profiles with hourly, daily, weekly, monthly and seasonal aggregation
            - Min/mean/max ribbons and percentile bands
            - Day-hour, week-hour and month-hour heatmaps
            - Duration curves, histograms, boxplots and violin plots
            - Psychrometric T-d and i-d charts
            - Wind roses, sun-path plots and façade-radiation charts
            - Precipitation totals, precipitation-record occurrence, snow depth and snow-cover occurrence
            - Natural-ventilation, night-flushing, shading, economizer and latent-load indicators
            - EPW data-quality diagnostics
            """
        )

    render_calculated_epw_statistics(df)

    issue_count = len(issues)
    error_count = sum(1 for issue in issues if getattr(issue, "severity", "") == "error")
    st.info(data_quality_interpretation(issue_count, error_count))


def render_temperature(
    df: pd.DataFrame,
    *,
    interval_count_metrics: bool = True,
    ground_source_label: str | None = None,
    ground_native_df: pd.DataFrame | None = None,
) -> None:
    """Render temperature-analysis charts."""
    from epw_climate_analyzer.i18n import get_locale, tr
    from epw_climate_analyzer.i18n.temperature import analysis_label
    locale=get_locale(st.session_state)
    st.header(tr("temperature.heading", locale=locale))
    measured_ground_source = ground_native_df if ground_native_df is not None else df
    has_air_temperature = (
        "dry_bulb_temperature_c" in df.columns
        and pd.to_numeric(df["dry_bulb_temperature_c"], errors="coerce").notna().any()
    )
    has_ground_measurement = any(
        column in measured_ground_source.columns
        and pd.to_numeric(measured_ground_source[column], errors="coerce").notna().any()
        for column in ("ground_temperature_0_10m_c", "ground_temperature_0_20m_c", "ground_temperature_0_50m_c")
    )

    chart_options: list[str] = []
    if has_air_temperature:
        chart_options.append("Temperature variable explorer")
    if has_air_temperature or has_ground_measurement:
        chart_options.append("Ground temperature")
    if has_air_temperature and interval_count_metrics:
        chart_options.append("Threshold conditions")
    if has_air_temperature:
        chart_options.extend(["Degree days", "Extreme days"])
    if not chart_options:
        st.info(tr("temperature.no_observations",locale=locale))
        return
    chart_group = st.selectbox(tr("common.analysis_type", locale=locale), chart_options, key="temperature_analysis_type", format_func=lambda value: analysis_label(value,locale))

    if chart_group == "Ground temperature":
        render_ground_temperature_page(
            df,
            source_label=ground_source_label or "Calculated from outdoor dry-bulb temperature",
            native_df=ground_native_df,
        )
        return

    if chart_group == "Degree days":
        import os
        # Opt-in only for the full EPW analysis, not canonical/provider or
        # generated paths. Global navigation/filters still perform full reruns.
        if (os.environ.get("IGE_R14_DEGREE_FRAGMENT")=="1"
                and st.session_state.get("active_climate_file") is not None
                and st.session_state.get("active_canonical_climate") is None):
            st.fragment(_render_degree_days_fragment)(df)
        else:
            _render_temperature_degree_days(df)
        return

    heat_threshold, cool_threshold = 18.0, 26.0

    if chart_group == "Temperature variable explorer":
        render_generic_variable_page(
            df,
            [
                "Dry-bulb temperature",
                "Dry-bulb temperature minimum",
                "Dry-bulb temperature maximum",
                "Dew-point temperature",
                "Wet-bulb temperature",
            ],
            "Dry-bulb temperature",
            "Temperature",
        )
    elif chart_group == "Threshold conditions":
        from epw_climate_analyzer.p3_ui import temperature_threshold_panel
        temperature_threshold_panel(df,render_plot)
    else:
        from epw_climate_analyzer.i18n.temperature_specific import EXTREME_MODES,option,mark_specific
        st.subheader(tr("temperature.extreme.heading",locale=locale))
        if interval_count_metrics:
            view=st.selectbox(tr("temperature.extreme.view",locale=locale),list(EXTREME_MODES),key="p4_temperature_extremes",format_func=lambda v:option(v,EXTREME_MODES,locale))
            if view=="Extreme events and day indicators":
                from epw_climate_analyzer.p4_ui import temperature_panel
                temperature_panel(df,render_plot)
                return
        daily = df["dry_bulb_temperature_c"].resample("D").agg(mean="mean", min="min", max="max")
        hottest = daily.sort_values("max", ascending=False).head(10)
        coldest = daily.sort_values("min", ascending=True).head(10)
        col1, col2 = st.columns(2)
        col1.dataframe(hottest, use_container_width=True)
        col2.dataframe(coldest, use_container_width=True)
        fig = profile_ribbon_chart(df, "dry_bulb_temperature_c", "Daily", "Daily temperature extremes", "°C")
        from epw_climate_analyzer.temperature_findings import temperature_figure_interpretation
        note=temperature_figure_interpretation(df,fig,"profile",thresholds=(heat_threshold,cool_threshold),locale=locale)
        mark_specific(fig,locale=locale,title_key="temperature.extreme.title")
        render_plot(fig,note)


def _render_temperature_degree_days(df):
    from epw_climate_analyzer.i18n import get_locale, tr
    from epw_climate_analyzer.i18n.temperature import (degree_values, metric_label, period_label,
        representation_label, localize_degree_figure)
    locale=get_locale(st.session_state)
    def msg(key, **values):return tr(key,locale=locale,**values)
    if locale!="en":st.caption(msg("temperature.degree.pilot_notice"))
    st.caption(msg("temperature.degree.intro"))
    st.markdown("**"+msg("temperature.degree.heating")+"**")
    heat_col1, heat_col2 = st.columns(2)
    heating_indoor = heat_col1.slider(
        msg("temperature.degree.heating_indoor"),
        10.0,
        30.0,
        20.0,
        0.5,
        key="degree_heating_indoor_c",
        help=msg("temperature.degree.heating_indoor_help"),
    )
    heating_limit = heat_col2.slider(
        msg("temperature.degree.heating_limit"),
        -5.0,
        25.0,
        12.0,
        0.5,
        key="degree_heating_limit_c",
        help=msg("temperature.degree.heating_limit_help"),
    )
    if heating_limit > heating_indoor:
        st.error(msg("temperature.degree.invalid_heating"))
        return

    st.markdown("**"+msg("temperature.degree.cooling")+"**")
    cool_col1, cool_col2 = st.columns(2)
    cooling_indoor = cool_col1.slider(
        msg("temperature.degree.cooling_indoor"),
        10.0,
        30.0,
        20.0,
        0.5,
        key="degree_cooling_indoor_c",
        help=msg("temperature.degree.cooling_indoor_help"),
    )
    cooling_limit = cool_col2.slider(
        msg("temperature.degree.cooling_limit"),
        10.0,
        35.0,
        20.0,
        0.1,
        key="degree_cooling_limit_c",
        help=msg("temperature.degree.cooling_limit_help"),
    )
    st.caption(msg("temperature.degree.definitions",**degree_values(heating_indoor,heating_limit,cooling_indoor,cooling_limit,locale)))

    method_col, aggregation_col = st.columns(2)
    metric = method_col.radio(
        msg("temperature.degree.metric"),
        ["Degree-hours", "Degree-days"],
        horizontal=True,
        key="r223_degree_metric",
        format_func=lambda value:metric_label(value,locale),
        help=msg("temperature.degree.method_help"),
    )
    aggregation = aggregation_col.selectbox(
        msg("common.aggregation"),
        ["Daily", "Weekly", "Monthly", "Seasonal", "Annual"],
        format_func=lambda value:period_label(value,locale),
        index=2,
        key="degree_metric_aggregation",
    )
    if metric=="Degree-hours":
        representation=st.radio(msg("common.representation"),["Period totals","Cumulative annual profile"],horizontal=True,key="r221_degree_representation",format_func=lambda value:representation_label(value,locale))
        if representation=="Cumulative annual profile":
            from epw_climate_analyzer.cumulative_resources import degree_profile
            try:render_plot(*degree_profile(df,heating_indoor_c=heating_indoor,heating_limit_c=heating_limit,cooling_indoor_c=cooling_indoor,cooling_limit_c=cooling_limit,locale=locale))
            except ValueError as exc:st.info(str(exc))
            return
    table = degree_metric_table(
        df,
        heating_indoor_c=heating_indoor,
        heating_limit_c=heating_limit,
        cooling_indoor_c=cooling_indoor,
        cooling_limit_c=cooling_limit,
        metric=metric,
        aggregation=aggregation,
        require_complete_days=True,
    )
    if table.empty:
        st.info(msg("temperature.degree.empty"))
        return
    unit = str(table.attrs.get("unit", "K·h" if metric == "Degree-hours" else "K·d"))

    plot_data = table.reset_index()
    plot_data = plot_data.rename(columns={plot_data.columns[0]: "Period"})
    plot_data["Period"] = display_period_labels(table.index, aggregation, time_basis(df))

    series_names = [str(column) for column in table.columns]
    long = plot_data.melt(id_vars="Period", var_name="Series", value_name="Value")
    fig = px.bar(
        long,
        x="Period",
        y="Value",
        color="Series",
        barmode="group",
        title=(
            f"{aggregation} heating and cooling {metric.lower()} "
            f"(HGT {heating_indoor:g}/{heating_limit:g}; KGT {cooling_indoor:g}/{cooling_limit:g})"
        ),
        color_discrete_map={name: metric_color(name) for name in series_names},
    )
    fig.update_layout(
        template="plotly_white",
        xaxis_title="Period",
        yaxis_title=unit,
        legend_title_text="Indicator",
        margin=dict(l=40, r=20, t=70, b=45),
    )
    from epw_climate_analyzer.degree_metrics import degree_legend_below
    degree_legend_below(fig)
    from epw_climate_analyzer.calendar_heatmap_axes import set_period_axis_scope,apply_monthly_axes
    set_period_axis_scope(fig,df,aggregation=aggregation)
    apply_monthly_axes(fig)
    fig.update_yaxes(rangemode="tozero")
    localize_degree_figure(fig,locale=locale,aggregation=aggregation,metric=metric,
        h=heating_indoor,hl=heating_limit,c=cooling_indoor,cl=cooling_limit)
    st.caption(msg("temperature.degree.caption"))
    render_plot(
        fig,
        degree_metric_interpretation(
            table,
            heating_indoor_c=heating_indoor,
            heating_limit_c=heating_limit,
            cooling_indoor_c=cooling_indoor,
            cooling_limit_c=cooling_limit,
            metric=metric,
            locale=locale,
        ),
    )
    return


def _render_degree_days_fragment(df):
    """R14 EPW pilot: a single chart group, identical calculation renderer."""
    from epw_climate_analyzer.chart_lifecycle import release_page
    from epw_climate_analyzer.p6_report import INTERPRETATION_KEY
    state=st.session_state
    release_page(state)
    state.pop(INTERPRETATION_KEY,None)
    state["_mem_r2_chart_ordinal"]=0
    state["_plotly_element_counter"]=0
    state["_r14_degree_fragment_runs"]=state.get("_r14_degree_fragment_runs",0)+1
    state["_active_filtered_export_df"]=df
    try:
        _render_temperature_degree_days(df)
        st.caption(f"R14 degree pilot: full {state.get('_r14_full_runs',0)}; fragment {state['_r14_degree_fragment_runs']}")
    finally:
        state.pop("_active_filtered_export_df",None)


def render_humidity(df: pd.DataFrame, pressure_pa: float, *, interval_count_metrics: bool = True) -> None:
    """Render humidity and psychrometric charts."""
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.humidity import analysis_label,psych_option,psych_display
    locale=get_locale(st.session_state)
    def msg(key):return tr(key,locale=locale)
    def display(value):return psych_option(value,locale)
    st.header(tr("humidity.heading",locale=locale))
    chart_options = ["Humidity variable explorer", "Psychrometric chart", "Moisture thresholds", "Psychrometric scatter relationships"]
    if not interval_count_metrics:
        chart_options.remove("Moisture thresholds")
    else:
        from epw_climate_analyzer.p3_comfort import complete,DEW
        if complete(df,DEW):
            chart_options.append("Condensation potential")
        chart_options.append("Humidity persistence")
        from epw_climate_analyzer.sensitivity_ui import available
        if available(df,["surface"]):chart_options.append("Surface moisture sensitivity")
    chart_group = st.selectbox(tr("common.analysis_type",locale=locale), chart_options, key="humidity_analysis_type",format_func=lambda v:analysis_label(v,locale))
    if locale!="en":st.caption(tr("humidity.partial",locale=locale))
    if chart_group == "Humidity variable explorer":
        render_generic_variable_page(
            df,
            ["Relative humidity", "Humidity ratio", "Dew-point temperature", "Moist-air enthalpy", "Specific volume", "Moist-air density"],
            "Humidity ratio",
            "Humidity",
            None,
            variable_key="humidity_explorer_variable",
        )
    elif chart_group == "Psychrometric chart":
        chart_type = st.radio(msg("psych.axes"), ["T-d", "i-d"], horizontal=True,key="r223_psych_axes")
        representation = st.radio(
            msg("common.representation"),
            ["Points", "Distribution grid", "Climate contour"],
            index=2,
            horizontal=True,
            help=msg("psych.representation_help"),key="r223_psych_representation",format_func=display,
        )

        zone_coverage = 0.90
        zone_interior_style = "Density gradient"
        show_core_zone = False
        additional_contour_coverages: list[float] = []
        if representation == "Climate contour":
            z1, z2 = st.columns([1, 1.4])
            coverage_pct = z1.slider(msg("psych.coverage"), 50, 99, 90, 1, key="psych_zone_coverage")
            zone_coverage = float(coverage_pct) / 100.0
            zone_interior_style = z2.selectbox(
                msg("psych.interior"),
                ["Density gradient", "Sparse points", "Solid fill", "Contour only"],
                index=0,
                key="psych_zone_interior",format_func=display,
            )
            contour_options = list(range(1, coverage_pct))
            contour_defaults: list[int] = []
            selected_levels = st.multiselect(
                msg("psych.additional"),
                contour_options,
                default=contour_defaults,
                key="psych_zone_additional_contours",
                help=msg("psych.additional_help"),
            )
            additional_contour_coverages = [float(value) / 100.0 for value in selected_levels]
            st.caption(msg("psych.contour_note"))
        elif representation == "Distribution grid":
            st.caption(msg("psych.grid_note"))

        with st.expander(msg("psych.metrics"), expanded=False):
            col_a, col_b, col_c = st.columns(3)
            t_min = float(df["dry_bulb_temperature_c"].min())
            t_max = float(df["dry_bulb_temperature_c"].max())
            d_max_default = max(20.0, float(df["humidity_ratio_g_kg"].quantile(0.995)) * 1.1)
            h_min = float(df["moist_air_enthalpy_kj_kg"].quantile(0.005))
            h_max = float(df["moist_air_enthalpy_kj_kg"].quantile(0.995))
            t_limits = col_a.slider(
                msg("psych.t_range"),
                -40.0,
                60.0,
                (float(max(-40, int(t_min // 5 * 5))), float(min(60, int(t_max // 5 * 5 + 10)))),
                1.0,key="r223_psych_t_range",
            )
            d_limits = col_b.slider(msg("psych.d_range"), 0.0, 40.0, (0.0, float(min(40.0, d_max_default))), 0.5,key="r223_psych_d_range")
            h_limits = col_c.slider(
                msg("psych.i_range"),
                -30.0,
                140.0,
                (float(max(-30, int(h_min // 10 * 10))), float(min(140, int(h_max // 10 * 10 + 20)))),
                1.0,key="r223_psych_i_range",
            )
            metric_layers = st.multiselect(
                msg("psych.lines"),
                PSYCHROMETRIC_METRIC_LINES,
                default=["Dry-bulb temperature", "Humidity ratio", "Relative humidity"],
                help=msg("psych.lines_help"),key="r223_psych_lines",format_func=display,
            )
            show_givoni = st.checkbox(msg("psych.givoni"), value=True,key="r223_psych_givoni")
            selected_zones: list[str] | None = None
            show_heat_index = st.checkbox(msg("psych.heat_index"), value=False,key="r223_psych_heat_index")

        with st.expander(msg("psych.mapping"), expanded=False):
            months = st.multiselect(msg("psych.months"), list(MONTHS.keys()), default=list(MONTHS.keys()), key="psych_month_filter",format_func=display)
            selected_months = [MONTHS[m] for m in months]
            chronological_multiyear = time_basis(df) == CHRONOLOGICAL and is_multiyear(df)
            year_mode = "All years combined"
            selected_years: list[int] | None = None
            if chronological_multiyear:
                years = available_years(df)
                year_choices = ["All years combined", "Single year"]
                if representation != "Distribution grid":
                    year_choices.append("Compare selected years")
                year_mode = st.selectbox(
                    msg("psych.year_display"),
                    year_choices,
                    index=0,
                    key="psych_year_mode",format_func=display,
                )
                if year_mode == "Single year":
                    selected_years = [int(st.selectbox(msg("explorer.year"), years, index=len(years) - 1, key="psych_single_year"))]
                elif year_mode == "Compare selected years":
                    default_years = years if len(years) <= 5 else years[-5:]
                    selected_years = [int(value) for value in st.multiselect(msg("psych.years"), years, default=default_years, key="psych_compare_years")]
                    if not selected_years:
                        st.info(msg("psych.select_year"))
                        return
                    st.caption(msg("psych.year_note"))

            color_mode = "Month"
            color_metric_column, color_metric_label = PSYCHROMETRIC_COLOR_METRICS[color_mode]
            if representation == "Points" and year_mode != "Compare selected years":
                metric_options = [name for name in PSYCHROMETRIC_COLOR_METRICS if name != "Frequency"]
                color_mode = st.selectbox(msg("psych.colour_metric"), metric_options, index=metric_options.index("Month"),key="r223_psych_point_metric",format_func=display)
                color_metric_column, color_metric_label = PSYCHROMETRIC_COLOR_METRICS[color_mode]
            elif representation == "Points" and year_mode == "Compare selected years":
                st.caption(msg("psych.year_colour"))
            elif representation == "Distribution grid":
                metric_options = [name for name in PSYCHROMETRIC_COLOR_METRICS if name != "Month"]
                color_mode = st.selectbox(msg("psych.colour_metric"), metric_options, index=metric_options.index("Frequency"),key="r223_psych_grid_metric",format_func=display)
                color_metric_column, color_metric_label = PSYCHROMETRIC_COLOR_METRICS[color_mode]

        fig = psychrometric_chart(
            df,
            chart_type=chart_type,
            pressure_pa=pressure_pa,
            show_rh_curves="Relative humidity" in metric_layers,
            show_comfort_zone=show_givoni,
            data_mode=representation,
            t_range=t_limits,
            d_range=d_limits,
            h_range=h_limits,
            metric_layers=metric_layers,
            shown_bioclimatic_zones=selected_zones,
            show_heat_index_overlay=show_heat_index,
            selected_months=selected_months,
            color_metric_column=color_metric_column,
            color_metric_label=color_metric_label,
            color_mode=color_mode,
            zone_coverage=zone_coverage,
            zone_interior_style=zone_interior_style,
            show_core_zone=show_core_zone,
            additional_contour_coverages=additional_contour_coverages,
            year_mode=year_mode,
            selected_years=selected_years,
        )
        report_df = df[df["month_index"].isin(selected_months)].copy()
        report_df.attrs.update(df.attrs)
        if selected_years and isinstance(report_df.index, pd.DatetimeIndex):
            report_df = report_df[pd.DatetimeIndex(report_df.index).year.isin(selected_years)].copy()
            report_df.attrs.update(df.attrs)
        from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
        note=humidity_figure_interpretation(report_df,fig,"psychrometric",title=f"Psychrometric · {chart_type} · {representation}",locale=locale)
        render_plot(psych_display(fig,locale,chart_type,representation),note)
        if show_givoni:
            render_bioclimatic_report(report_df)
    elif chart_group == "Humidity persistence":
        from epw_climate_analyzer.p4_ui import persistence_panel
        persistence_panel(df,render_plot)
    elif chart_group == "Surface moisture sensitivity":
        from epw_climate_analyzer.sensitivity_ui import panel
        panel(df,render_plot,["surface"],key="r221_surface")
    elif chart_group == "Condensation potential":
        from epw_climate_analyzer.p3_ui import condensation_panel
        condensation_panel(df,render_plot)
    elif chart_group == "Moisture thresholds":
        from epw_climate_analyzer.p3_comfort import complete,W,SV
        from epw_climate_analyzer.i18n.humidity import humidity_option,moisture_display
        from epw_climate_analyzer.i18n.temperature import period_label
        views=["Threshold hours"]+(["Outdoor moisture load"] if complete(df,W,SV) else [])
        view=st.selectbox(tr("explorer.chart_type",locale=locale),views,key="p3_moist_view",format_func=lambda v:humidity_option(v,locale))
        if view=="Outdoor moisture load":
            from epw_climate_analyzer.p3_ui import moisture_panel
            moisture_panel(df,render_plot)
            return
        d_low = st.slider(tr("humidity.threshold.dry_input",locale=locale), 0.0, 8.0, 3.0, 0.25,key="r223_moist_low")
        d_high = st.slider(tr("humidity.threshold.humid_input",locale=locale), 5.0, 25.0, 10.0, 0.25,key="r223_moist_high")
        aggregation = st.selectbox(tr("common.aggregation",locale=locale), ["Monthly", "Weekly", "Daily", "Seasonal"], index=0,key="r223_moist_aggregation",format_func=lambda v:period_label(v,locale))
        mode = st.radio(tr("temperature.threshold.condition",locale=locale), ["Below dry-air threshold", "Above humid-air threshold", "Relative humidity above 80%"],key="r223_moist_condition",format_func=lambda v:humidity_option(v,locale))
        if mode == "Below dry-air threshold":
            condition = df["humidity_ratio_g_kg"] < d_low
        elif mode == "Above humid-air threshold":
            condition = df["humidity_ratio_g_kg"] > d_high
        else:
            condition = df["relative_humidity_pct"] > 80.0
        counts = threshold_count_by_period(df, condition, aggregation, label="hours")
        fig = threshold_bar_chart(counts, f"Moisture threshold hours: {mode}")
        from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
        quantity= "relative_humidity_pct" if mode=="Relative humidity above 80%" else "humidity_ratio_g_kg"
        threshold=(80. if mode=="Relative humidity above 80%" else
                   d_low if mode=="Below dry-air threshold" else d_high)
        comparator="<" if mode=="Below dry-air threshold" else ">"
        note=humidity_figure_interpretation(df,fig,"threshold",column=quantity,args=(threshold,comparator),locale=locale)
        render_plot(moisture_display(fig,locale,"humidity.threshold.title",mode=humidity_option(mode,locale)),note)
    else:
        from epw_climate_analyzer.i18n.humidity import humidity_option
        from epw_climate_analyzer.i18n.temperature_specific import mark_specific
        from epw_climate_analyzer.i18n.explorer import label
        view=st.selectbox(tr("common.representation",locale=locale),["Scatter","Joint probability density"],key="p4_humidity_relation",format_func=lambda v:humidity_option(v,locale))
        if view=="Joint probability density":
            from epw_climate_analyzer.p4_ui import multivariate_panel
            multivariate_panel(df,render_plot,density_only=True,locale=locale)
            return
        x_label = st.selectbox(tr("humidity.relation.x",locale=locale), ["Dry-bulb temperature", "Dew-point temperature", "Humidity ratio", "Moist-air enthalpy"],key="r223_humidity_x",format_func=lambda v:label(v,locale))
        y_label = st.selectbox(tr("humidity.relation.y",locale=locale), ["Humidity ratio", "Relative humidity", "Moist-air enthalpy", "Wet-bulb temperature"],key="r223_humidity_y",format_func=lambda v:label(v,locale))
        x, x_unit = VARIABLES[x_label]
        y, y_unit = VARIABLES[y_label]
        fig = scatter_chart(df, x, y, "month_index", f"{x_label} vs {y_label}", f"{x_label} [{x_unit}]", f"{y_label} [{y_unit}]")
        from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
        note=humidity_figure_interpretation(df,fig,"scatter",args=(x,y),locale=locale)
        from epw_climate_analyzer.i18n.explorer import calendar_label
        mark_specific(fig,locale=locale,title_key="humidity.relation.title",title_values={"x":label(x_label,locale),"y":label(y_label,locale)},names={str(t.name):calendar_label(str(t.name),locale) for t in fig.data if t.name},labels={f"{x_label} [{x_unit}]":f"{label(x_label,locale)} [{x_unit}]",f"{y_label} [{y_unit}]":f"{label(y_label,locale)} [{y_unit}]"})
        render_plot(fig,note)


def _active_solar_ground_albedo(df: pd.DataFrame) -> float | pd.Series | None:
    """Read the albedo scenario selected on the previous Streamlit rerun.

    The controls appear after Automatic interpretation, but Streamlit updates
    keyed session state before re-executing the chart on a widget change.
    Reading that state here lets all POA charts use the same assumption
    without placing extra controls above the canonical Analysis type menu.
    """
    from epw_climate_analyzer.runtime_module_guard import ensure_current_solar_runtime

    solar_module = ensure_current_solar_runtime()
    mode = st.session_state.get("solar_ground_albedo_mode", "standard")
    if mode == "source":
        report = solar_module.albedo_source_diagnostics(df)
        if report is not None and report["valid_count"] > 0:
            return solar_module.source_ground_albedo(df)
        # An EPW/source switch can invalidate an earlier source selection.
        return None
    if mode == "custom":
        return float(st.session_state.get("solar_custom_ground_albedo", solar_module.DEFAULT_ALBEDO))
    return None


def _solar_ground_albedo_selection(df: pd.DataFrame) -> None:
    """Render albedo controls and source diagnostics *below* the chart.

    The current chart has already used the keyed scenario read by
    _active_solar_ground_albedo(). Streamlit reruns on input changes, so the
    next chart picks up the updated selection without changing chart order.
    The EPW/provider albedo stays unmodified.
    """
    from epw_climate_analyzer.runtime_module_guard import ensure_current_solar_runtime

    solar_module = ensure_current_solar_runtime()
    DEFAULT_ALBEDO = solar_module.DEFAULT_ALBEDO
    albedo_source_diagnostics = solar_module.albedo_source_diagnostics

    report = albedo_source_diagnostics(df)
    has_source = report is not None and report["valid_count"] > 0
    st.subheader("Ground reflectance for tilted-surface irradiation")
    options = ["standard", "custom"]
    if has_source:
        options.insert(1, "source")
    labels = {
        "standard": "Standard ground — albedo 0.20 (default)",
        "source": "Source EPW/provider albedo — hourly values",
        "custom": "Custom constant albedo",
    }
    current = st.session_state.get("solar_ground_albedo_mode")
    if current not in options:
        st.session_state.pop("solar_ground_albedo_mode", None)
    mode = st.selectbox(
        "Ground reflectance model", options, index=0,
        format_func=lambda key: labels[key], key="solar_ground_albedo_mode",
        help=(
            "Applied consistently to façade-orientation charts, tilt matrices, "
            "monthly POA totals and component breakdown. No change to source EPW data. "
            "The ground-reflected component assumes isotropic, unobstructed horizontal ground."
        ),
    )

    if report is not None:
        if report["valid_count"]:
            st.caption(
                f"Source albedo preserved: mean {report['mean']:.3f}; "
                f"range {report['minimum']:.3f}–{report['maximum']:.3f}; "
                f"most frequent value {report['dominant_value']:.3f} "
                f"({report['dominant_count']:,}/{report['valid_count']:,} valid records)."
            )
            if report["high_fraction"] >= 0.80:
                st.warning(
                    f"Source albedo plausibility warning: {report['high_count']:,} of "
                    f"{report['valid_count']:,} valid records ({100 * report['high_fraction']:.1f}%) "
                    "have reflectance ≥ 0.50. This may greatly increase ground-reflected "
                    "irradiation on steep/vertical surfaces. Check surface cover and "
                    "snow conditions before selecting source albedo."
                )
        if report["invalid_count"]:
            st.warning(
                f"{report['invalid_count']:,} source-albedo observations fall outside "
                "the physical 0..1 interval. Source mode will reject these records; "
                "the original dataset is not modified."
            )
        if report["missing_count"]:
            st.caption(
                f"Source albedo missing in {report['missing_count']:,} records. "
                "If source mode is selected, these hours use a documented 0.20 fallback."
            )

    if mode == "source":
        st.caption("Calculation uses recorded source albedo per interval (0.20 only for missing values).")
        return
    if mode == "custom":
        value = float(st.number_input(
            "Custom ground albedo [–]", min_value=0.0, max_value=1.0,
            value=float(DEFAULT_ALBEDO), step=0.01,
            key="solar_custom_ground_albedo",
        ))
        st.caption(f"Calculation uses a fixed albedo of {value:.2f} at all timestamps.")
        return
    st.caption("Calculation uses standard ground albedo 0.20 at every timestamp; source values are not automatically adopted.")
    return


def render_sun_path(df: pd.DataFrame, *, shading_geometry=None) -> None:
    """One chart selector for the polar, technical and 3D solar views."""
    from epw_climate_analyzer.sun_path_views import (
        available_radiation_fields, classic_sun_path,
        solar_reference, sun_path_3d, technical_sun_path,
    )

    chart_types = ["2D sun-path diagram", "Technical sun-path diagram", "3D sun-path diagram"]
    if shading_geometry is not None:
        chart_types = chart_types[:2]
    if st.session_state.get("solar_sun_path_chart_type") == "Sun path with radiation":
        st.session_state["solar_sun_path_chart_type"] = "2D sun-path diagram"
    chart_type = st.selectbox("Chart type", chart_types,
                              key="shading_sun_path_chart_type" if shading_geometry is not None else "solar_sun_path_chart_type")
    reference = solar_reference(df)
    if reference is not None:
        st.caption(reference.description + ". Reference paths show the full astronomical year; radiation observations follow the active Data filter.")
    if chart_type == "2D sun-path diagram":
        fields = {label: column for column, label in available_radiation_fields(df)}
        thermal_options=["Outdoor temperature","Solar benefit / risk"] if all(c in df and df[c].notna().any() for c in ("dry_bulb_temperature_c","solar_azimuth_deg","solar_elevation_deg")) else []
        quantity = st.selectbox("Radiation quantity", ["None", *fields], index=0,
                                key="solar_sun_path_radiation_quantity")
        field = fields.get(quantity)
        colour="None"
        if field is None and thermal_options:
            colour=st.selectbox("Colour mapped quantity",["None",*thermal_options],key="solar_sun_path_thermal_colour")
        cold,warm=18.,26.
        if colour=="Solar benefit / risk":
            cold=st.number_input("Cold threshold [°C]",value=18.,key="sun_cold_threshold")
            warm=st.number_input("Hot threshold [°C]",value=26.,key="sun_warm_threshold")
            if cold>warm:
                st.warning("Cold threshold must not exceed hot threshold.")
                return
        invert_zenith_axis = st.checkbox("Invert radial axis", value=False,
                                        key="solar_path_invert",
                                        help="Reverse the radial scale: horizon at the centre.")
        hide_zero_radiation = False
        if field is not None:
            hide_zero_radiation = st.checkbox("Hide zero radiation values", value=False,
                                               key="solar_path_hide_zero")
        fig = classic_sun_path(df, radiation_field=field,
                               invert_zenith_axis=invert_zenith_axis,
                               hide_zero_radiation=hide_zero_radiation)
        from epw_climate_analyzer.solar_shading import thermal_overlay,overlay_shading_mask
        if colour!="None":
            thermal_overlay(fig,df,colour,cold=cold,warm=warm)

        if shading_geometry is not None:
            from epw_climate_analyzer.solar_shading import MASK_EXPLANATION

            st.caption(MASK_EXPLANATION)
            overlay_shading_mask(fig,inverted=invert_zenith_axis,**shading_geometry)

        from epw_climate_analyzer.solar_findings import solar_figure_interpretation
        render_plot(fig,solar_figure_interpretation(df,fig,"sunpath_view",
                    args=("2D",field or colour,invert_zenith_axis,cold,warm,shading_geometry)))
    elif chart_type == "Technical sun-path diagram":
        colour="None"
        cold,warm=18.,26.
        from epw_climate_analyzer.solar_shading import thermal_overlay,overlay_shading_mask
        fig=technical_sun_path(df)

        if all(c in df and df[c].notna().any() for c in ("dry_bulb_temperature_c","solar_azimuth_deg","solar_elevation_deg")):
            colour=st.selectbox("Colour mapped quantity",["None","Outdoor temperature","Solar benefit / risk"],key="technical_sun_thermal")
            cold,warm=18.,26.
            if colour=="Solar benefit / risk":
                cold=st.number_input("Cold threshold [°C]",value=18.,key="technical_sun_cold")
                warm=st.number_input("Hot threshold [°C]",value=26.,key="technical_sun_warm")
                if cold>warm:
                    st.warning("Cold threshold must not exceed hot threshold.")
                    return
            if colour!="None":
                thermal_overlay(fig,df,colour,cold=cold,warm=warm,technical=True)

        if shading_geometry is not None:
            from epw_climate_analyzer.solar_shading import MASK_EXPLANATION

            st.caption(MASK_EXPLANATION)
            overlay_shading_mask(fig,technical=True,**shading_geometry)

        from epw_climate_analyzer.solar_findings import solar_figure_interpretation
        render_plot(fig,solar_figure_interpretation(df,fig,"sunpath_view",
                    args=("Technical",colour,False,cold,warm,shading_geometry)))
    else:
        show_cube = st.checkbox("Show cube", value=True, key="solar_sun_path_show_cube")
        fig = sun_path_3d(df, show_cube=show_cube)
        st.caption("Drag for turntable rotation (vertical axis stays upright); scroll to zoom. The cube provides a geometric reference for solar direction and façade orientation.")
        from epw_climate_analyzer.solar_findings import solar_figure_interpretation
        render_plot(fig,solar_figure_interpretation(df,fig,"sunpath_view",args=("3D","None")))


def render_facade_orientation(df: pd.DataFrame, *, ground_albedo=None) -> None:
    """One façade analysis with a shared component ledger and two chart styles."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.solar import label as solar_label,msg as solar_msg
    solar_locale=get_locale(st.session_state)
    def solar_display(value):return solar_label(value,solar_locale)
    def solar_text(key,**values):return solar_msg(key,solar_locale,**values)

    from epw_climate_analyzer.facade_orientation import (
        COMPONENTS, TOTAL, orientation_period_components,
        orientation_components_chart, surface_period_summary,
    )

    chart_type = st.selectbox(solar_display("Chart type"), ["Bar chart", "Solar rose"],
                              key="solar_facade_chart_type",format_func=solar_display)
    tilt = st.slider(solar_display("Surface tilt [deg]"), 0.0, 90.0, 90.0, 5.0,
                     key="solar_facade_tilt")
    st.caption(solar_text("components_help"))
    cols = st.columns(3)
    selected = tuple(key for col, (key, label, _, _) in zip(cols, COMPONENTS)
                     if col.checkbox(solar_display(label), value=False, key=f"solar_facade_{key}"))
    data, flat = orientation_period_components(df, tilt_deg=tilt, albedo=ground_albedo)
    fig = orientation_components_chart(data, flat, tilt_deg=tilt,
                                       style=chart_type, selected=selected)
    from epw_climate_analyzer.solar_findings import facade_figure_interpretation
    from epw_climate_analyzer.i18n.solar import facade_display
    note=facade_figure_interpretation(fig,tilt_deg=tilt,locale=solar_locale)
    render_plot(facade_display(fig,solar_locale),note)
    from epw_climate_analyzer.i18n.scientific import number,hours
    st.caption(solar_text("flat_value",value=number(flat[TOTAL],solar_locale))
               if pd.notna(flat[TOTAL]) else solar_text("flat_empty"))
    st.caption(solar_text("valid_intervals",valid=hours(flat["valid_intervals"],solar_locale),total=hours(flat["selected_intervals"],solar_locale)))
    with st.expander(solar_display("Numerical irradiation components and custom orientation"), expanded=False):
        labels = {key: solar_display(label) + " [kWh/m²]" for key, label, _, _ in COMPONENTS}
        labels[TOTAL] = solar_display("Total POA")+" [kWh/m²]"
        keys = [key for key, _, _, _ in COMPONENTS] + [TOTAL]
        table = data[["orientation", "azimuth_deg", *keys]].copy()
        table["orientation"]=table["orientation"].map(solar_display)
        table = table.rename(columns={"orientation":solar_text("orientation"), "azimuth_deg":solar_text("azimuth_axis"), **labels})
        st.dataframe(table, hide_index=True, use_container_width=True)
        if st.checkbox(solar_display("Inspect custom azimuth"), value=False, key="solar_facade_custom"):
            azimuth = st.slider(solar_display("Surface azimuth [deg]"), 0.0, 360.0, 60.0, 5.0,
                                key="solar_facade_custom_azimuth",
                                help=solar_text("azimuth_full_help"))
            custom = surface_period_summary(df, tilt, azimuth, albedo=ground_albedo)
            st.dataframe(pd.DataFrame({solar_text("component"): [labels[key] for key in keys],
                                      solar_text("irradiation_axis"): [custom[key] for key in keys]}),
                         hide_index=True, use_container_width=True)


def render_monthly_radiation(df: pd.DataFrame, *, ground_albedo=None, allow_surface: bool = True) -> None:
    """Unified monthly source and surface irradiation, without conflating their planes."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.solar import label as solar_label,msg as solar_msg
    solar_locale=get_locale(st.session_state)
    def solar_display(value):return solar_label(value,solar_locale)
    def solar_text(key,**values):return solar_msg(key,solar_locale,**values)

    from epw_climate_analyzer.monthly_radiation import (
        SURFACE_FIELDS, SURFACE_NAMES, available_source_quantities, surface_available,
        monthly_source_irradiation, monthly_surface_irradiation, monthly_radiation_chart,
        monthly_rose_years, monthly_rose_table,
    )
    source = available_source_quantities(df)
    if not source:
        st.info(solar_display("No solar irradiation observations are available in the selected interval."))
        return

    modes = ["Source radiation"]
    if allow_surface and surface_available(df):
        modes.append("Surface irradiation (POA)")
    basis = st.selectbox(solar_display("Radiation basis"), modes, key="monthly_radiation_basis",format_func=solar_display)
    style = st.selectbox(solar_display("Chart type"), ["Bar chart", "Line chart", "Monthly rose"], key="monthly_radiation_style",format_func=solar_display)
    rose_style = "Sectors"
    if style == "Monthly rose":
        rose_style = st.selectbox(solar_display("Rose style"), ["Sectors", "Lines"], index=0,
                                  key="monthly_radiation_rose_style",format_func=solar_display)
    tilt = None
    if basis == "Source radiation":
        quantities = st.multiselect(solar_display("Radiation quantity"), source, default=source,
                                     key="monthly_source_quantities",format_func=solar_display)
        st.caption(solar_text("source_planes"))
        if not quantities:
            st.info(solar_display("Select at least one radiation quantity."))
            return
        monthly = monthly_source_irradiation(df, quantities)
    else:
        tilt = st.slider(solar_display("Surface tilt [deg]"), 0.0, 90.0, 90.0, 5.0,
                         key="monthly_poa_tilt", help=solar_text("tilt_help"))
        if tilt == 0:
            surfaces = [("Horizontal", 0.)]
            st.caption(solar_display("At zero tilt, orientation has no effect."))
        else:
            orientations = st.multiselect(solar_display("Surface orientation"), [*SURFACE_NAMES, "Custom"],
                default=["North", "East", "South", "West"], key="monthly_poa_orientations",format_func=solar_display)
            surfaces = [(name, SURFACE_NAMES[name]) for name in orientations if name != "Custom"]
            if "Custom" in orientations:
                azimuth = st.slider(solar_display("Custom azimuth [deg]"), 0.0, 359.0, 180.0, 1.0,
                                    key="monthly_poa_azimuth", help=solar_text("azimuth_help"))
                surfaces.append((f"Custom {azimuth:g}°", azimuth))
        quantities = st.multiselect(solar_display("Radiation quantity"), list(SURFACE_FIELDS),
                                     default=["Total POA"], key="monthly_poa_quantities",format_func=solar_display)
        if not quantities or not surfaces:
            st.info(solar_display("Select at least one surface and one radiation quantity."))
            return
        monthly = monthly_surface_irradiation(df, surfaces, tilt, quantities, albedo=ground_albedo)
    rose_year = None
    if style == "Monthly rose":
        years = monthly_rose_years(monthly)
        if len(years) > 1:
            rose_year = st.selectbox(solar_display("Rose year"), years, index=len(years) - 1,
                                     key="monthly_radiation_rose_year")
        monthly = monthly_rose_table(monthly, year=rose_year)
        if len(monthly.columns) > 8:
            st.warning(solar_display("Many series make the monthly rose difficult to read. Consider fewer radiation quantities or orientations, or use the bar or line chart."))
        elif rose_style == "Sectors" and len(monthly.columns) > 3:
            st.caption(solar_text("rose_lines_help"))
    fig = monthly_radiation_chart(monthly, style=style, tilt_deg=tilt, rose_style=rose_style)
    from epw_climate_analyzer.solar_findings import solar_figure_interpretation
    from epw_climate_analyzer.i18n.solar import monthly_display
    note=solar_figure_interpretation(df,fig,"monthly_radiation",locale=solar_locale)
    render_plot(monthly_display(fig,solar_locale),note)
    with st.expander(solar_display("Monthly irradiation values"), expanded=False):
        display = monthly.copy()
        if isinstance(display.columns, pd.MultiIndex):
            display.columns = [f"{solar_display(surface)} · {solar_display(quantity)}" for surface, quantity in display.columns]
        else:display.columns = [solar_display(str(v)) for v in display.columns]
        if isinstance(display.index, pd.DatetimeIndex):
            display.index = display.index.strftime("%b %Y")
        from epw_climate_analyzer.i18n.explorer import calendar_label
        display.index=[calendar_label(str(v),solar_locale) for v in display.index]
        st.dataframe(display, use_container_width=True)


def _shading_geometry(prefix):
    cols=st.columns(3)
    facade=cols[0].number_input("Façade azimuth [°]",0.,359.,180.,5.,key=prefix+"_az")
    width=cols[1].number_input("Window width [m]",.1,20.,2.,.1,key=prefix+"_w")
    height=cols[2].number_input("Window height [m]",.1,20.,1.5,.1,key=prefix+"_h")
    c=st.columns(3)
    overhang=c[0].number_input("Overhang depth [m]",0.,10.,.6,.1,key=prefix+"_oh")
    left=c[1].number_input("Left fin depth [m]",0.,10.,0.,.1,key=prefix+"_lf")
    right=c[2].number_input("Right fin depth [m]",0.,10.,0.,.1,key=prefix+"_rf")
    geometry=dict(facade=facade,width=width,height=height,overhang=overhang,left_fin=left,right_fin=right)
    from epw_climate_analyzer.shading_sketch import window_shading_sketch
    st.caption("Left/right are defined looking out from indoors. All depths project outward from the façade plane; zero depth means no device.")
    from epw_climate_analyzer.shading_findings import shading_mask_interpretation
    from epw_climate_analyzer.architectural_shading import window_geometry_3d
    view=st.radio("Geometry view",["Interactive 3D","Plan and elevation"],horizontal=True,key=prefix+"_geometry_view")
    preview=window_geometry_3d(**geometry) if view=="Interactive 3D" else window_shading_sketch(**geometry)
    st.plotly_chart(preview,use_container_width=True,
                    key=prefix+"_geometry_sketch_"+view,config={"displaylogo":False,"scrollZoom":True})
    st.caption(shading_mask_interpretation(geometry))
    return geometry


def _solar_temperature_selection(df,prefix):
    if "dry_bulb_temperature_c" not in df or not pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce").notna().any():
        return df
    selection=st.selectbox("Thermal classification",["All conditions","Cold conditions","Intermediate conditions","Hot conditions"],key=prefix+"_thermal")
    if selection=="All conditions":return df
    c1,c2=st.columns(2)
    cold=c1.number_input("Cold threshold [°C]",value=18.,key=prefix+"_cold")
    warm=c2.number_input("Hot threshold [°C]",value=26.,key=prefix+"_warm")
    if cold>warm:
        st.warning("Cold threshold must not exceed hot threshold.")
        return df.iloc[:0]
    t=pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce")
    mask={"Cold conditions":t<cold,"Intermediate conditions":t.between(cold,warm),"Hot conditions":t>warm}[selection]
    out=df.loc[mask].copy()
    out.attrs.update(df.attrs)
    out.attrs["canonical_native_interval_minutes"]=native_interval_hours(df)*60
    return out


def render_sky_radiation_distribution(df):
    from epw_climate_analyzer.sky_distribution import available_quantities,cumulative_sky,sky_figure
    options=available_quantities(df)
    if not options:
        st.info("Paired solar coordinates and qualified radiation inputs are unavailable.")
        return
    quantity=st.selectbox("Radiation component",options,index=options.index("Total") if "Total" in options else 0,key="sky_patch_quantity")
    style=st.selectbox("Chart type",["2D hemisphere","3D dome"],key="sky_patch_style")
    show_compass=st.checkbox("Show compass",value=True,key="sky_dome_compass") if style=="3D dome" else True
    if style=="3D dome":
        st.caption("Compass bearings are fixed to the hemisphere: +X east, +Y north, +Z up. Rotate the view without changing geographic orientation.")
    resolution=st.selectbox("Sky resolution",["Tregenza 145","Reinhart 577"],key="sky_patch_resolution")
    models=["Isotropic"]
    if quantity!="Direct" and "direct_normal_radiation_wh_m2" in df and df["direct_normal_radiation_wh_m2"].notna().any():
        models.append("Perez 1993 (research)")
    model=st.selectbox("Diffuse sky model",models,key="sky_patch_model")
    data=_solar_temperature_selection(df,"sky_patch")
    if model!="Isotropic":
        st.warning("Research candidate: nonnegative, horizontally normalized Perez 1993 distribution; independent Radiance parity remains pending.")
    try:
        table=cumulative_sky(data,mf=1 if resolution.startswith("Tregenza") else 2,quantity=quantity,model=model)
    except ValueError as exc:
        st.info(str(exc))
        return
    st.caption(f"Complete qualifying daylight intervals: {table.attrs['valid_intervals']:,} / {table.attrs['selected_intervals']:,}. Active Data filter; no annualization.")
    from epw_climate_analyzer.solar_findings import solar_figure_interpretation
    fig=sky_figure(table,quantity,style,show_compass=show_compass)
    render_plot(fig,solar_figure_interpretation(data,fig,"sky_patches",title=f"Sky {quantity} · {model}"))
    st.download_button("Sky patch numerical data · CSV",table.to_csv().encode("utf-8"),"sky_patch_irradiation.csv","text/csv",key="sky_patch_csv")


def render_shading_analysis(df,ground_albedo,*,geometry):
    from epw_climate_analyzer.solar_shading import shading_ledger, monthly_shading_figure
    from epw_climate_analyzer.aggregations import period_total_series
    st.caption("Analytical direct-beam shadow area · no spatial sampling or resolution setting.")
    data=_solar_temperature_selection(df,"shading_condition")
    if data.empty:
        st.info("No climate intervals match the selected thermal classification.")
        return
    ledger=shading_ledger(data,albedo=ground_albedo,**geometry)
    if not ledger["Unshaded total"].notna().any():
        st.info("No complete paired irradiation and solar coordinates remain.")
        return
    cols=["Unshaded total","Shaded total (direct-only)","Intercepted direct"]
    table=pd.DataFrame({c:period_total_series(ledger[c],data,"Monthly")/1000 for c in cols})
    fig=monthly_shading_figure(table,display_period_labels(table.index,"Monthly",time_basis(data)))
    totals=ledger[cols].sum(min_count=1)/1000
    from epw_climate_analyzer.shading_findings import shading_ledger_interpretation
    render_plot(fig,shading_ledger_interpretation(ledger,data,geometry=geometry))


def render_temporal_shading(df,*,geometry,has_energy):
    from epw_climate_analyzer.shading_temporal import AREA,ENERGY,REDUCTION,DEVICES,TOTAL_DEVICE,temporal_shading_tables,shading_monthly_rose
    from epw_climate_analyzer.shading_calendar import (OCCURRENCE,DEFAULT_THRESHOLD,shading_frame,
        shading_statistics,shading_calendar,monthly_shading_profiles,shading_note,shading_matrix,FIELD)
    from epw_climate_analyzer.aggregations import heatmap_has_single_observation_cells
    data=_solar_temperature_selection(df,"shading_temporal_condition")
    if data.empty:st.info("No climate intervals match the selected thermal classification.");return
    metrics=[AREA,OCCURRENCE]+([ENERGY,REDUCTION] if has_energy else [])
    if st.session_state.get("shading_temporal_metric") not in metrics:st.session_state["shading_temporal_metric"]=AREA
    metric=st.selectbox("Quantity",metrics,key="shading_temporal_metric")
    charts=["Heat map"]+(["Monthly hourly profiles"] if metric in (AREA,OCCURRENCE) else [])+(["Monthly rose"] if metric!=OCCURRENCE else [])
    if st.session_state.get("shading_temporal_chart") not in charts:st.session_state["shading_temporal_chart"]=charts[0]
    chart=st.selectbox("Chart type",charts,key="shading_temporal_chart")
    threshold=st.number_input("Minimum shaded window area [%]",1.,100.,DEFAULT_THRESHOLD,1.,key="shading_occurrence_threshold") if metric==OCCURRENCE else DEFAULT_THRESHOLD
    device=st.selectbox("Shading device",[TOTAL_DEVICE,*DEVICES],key="shading_temporal_device") if chart!="Monthly rose" else TOTAL_DEVICE
    note=shading_note(metric,threshold)
    try:
        if chart=="Monthly rose":
            years=available_years(data)
            if len(years)>1:data=filter_year(data,st.selectbox("Analysis year",years,index=len(years)-1,key="shading_temporal_year"))
            monthly,cells=temporal_shading_tables(data,geometry=geometry,metric=metric)
            if not monthly[TOTAL_DEVICE].notna().any():st.info("No qualifying intervals.");return
            fig=shading_monthly_rose(monthly,metric);table=monthly
        else:
            frame=shading_frame(data,geometry=geometry,metric=metric,device=device,threshold=threshold)
            if chart=="Monthly hourly profiles":
                months=sorted(set(data.index.month))
                selected=st.multiselect("Months",months,default=[m for m in (1,4,7) if m in months] or months[:3],format_func=lambda m:("Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec")[m-1],key="shading_profile_months")
                if not selected:st.info("Select months.");return
                fig,table=monthly_shading_profiles(frame,metric,selected)
                note+=" Equivalent month and clock-hour intervals pooled across selected years."
            else:
                # Keep the period preference independently of the widget's
                # lifecycle (e.g. switching metric, chart or source).
                period_key="shading_calendar_period"
                period_saved="_shading_calendar_period_preference"
                periods=["Day","Week","Month"]
                if st.session_state.get(period_key) not in periods:
                    previous=st.session_state.get(period_saved,"Day")
                    st.session_state[period_key]=previous if previous in periods else "Day"
                period_label=st.radio("Heat-map aggregation",periods,horizontal=True,key=period_key)
                st.session_state[period_saved]=period_label
                period=period_label.lower()
                dim_key="shading_calendar_dimension"
                dimensions=["Hour of day"] if time_basis(data)==CHRONOLOGICAL else ["Hour of day","Year"]
                if st.session_state.get(dim_key) not in dimensions:st.session_state[dim_key]=dimensions[0]
                dim=st.radio("Compare across",dimensions,horizontal=True,key=dim_key)
                stats=shading_statistics(frame,metric,period,dim)
                stat_key="shading_calendar_stat"
                if len(stats)==1:stat=stats[0]
                else:
                    if st.session_state.get(stat_key) not in stats:st.session_state[stat_key]=stats[0]
                    stat=st.selectbox("Statistic",stats,key=stat_key)
                if heatmap_has_single_observation_cells(frame,period,dim):st.caption("One source observation per occupied cell.")
                period_title={"day":"Daily","week":"Weekly","month":"Monthly"}[period]
                fig=shading_calendar(frame,metric,period,dim,stat,
                                     title=metric+" · "+device+" · "+period_title,threshold=threshold)
                table,_=shading_matrix(frame,metric,period,dim,stat)
        from epw_climate_analyzer.shading_findings import (
            shading_temporal_interpretation,shading_monthly_interpretation)
        if chart=="Monthly rose":
            interpretation=shading_monthly_interpretation(monthly,metric,
                                                           year=data.index.year[0])
        else:
            selected_frame=frame.loc[frame.index.month.isin(selected)] if chart=="Monthly hourly profiles" else frame
            interpretation=shading_temporal_interpretation(
                selected_frame,metric,device=device,threshold=threshold)
        render_plot(fig,interpretation)
        st.download_button("Shading data · CSV",table.to_csv().encode("utf-8"),"shading_data.csv","text/csv",key="shading_temporal_csv")
    except ValueError as exc:st.info(str(exc))


def render_shading_design(df: pd.DataFrame) -> None:
    """One window geometry for the analytical irradiation and sun-path mask views."""
    from epw_climate_analyzer.monthly_radiation import surface_available
    from epw_climate_analyzer.sun_path_views import solar_reference
    st.header("Shading analysis")
    options=[]
    has_energy=surface_available(df)
    if has_energy:
        options.append("Irradiation reduction")
        options.append("Façade orientation comparison")
        options.append("Geometry sensitivity")
    if all(c in df and df[c].notna().any() for c in ("solar_azimuth_deg","solar_apparent_zenith_deg")):
        options.append("Seasonal and hourly shading")
        options.append("Geometric shading mask")
    from epw_climate_analyzer.sensitivity_ui import available
    if available(df,["solar"]):options.append("Climatic threshold sensitivity")
    if not options:
        st.info("Shading analysis requires site solar geometry or complete paired plane-of-array radiation inputs.")
        return
    if st.session_state.get("shading_design_analysis") not in options:
        st.session_state["shading_design_analysis"]=options[0]
    view=st.selectbox("Analysis type",options,key="shading_design_analysis")
    if view=="Climatic threshold sensitivity":
        from epw_climate_analyzer.sensitivity_ui import panel
        panel(df,render_plot,["solar"],key="r221_solar")
        return
    geometry=_shading_geometry("shading_analysis")
    if view=="Geometry sensitivity":
        from epw_climate_analyzer.sensitivity_ui import geometry_panel
        geometry_panel(df,render_plot,geometry=geometry,albedo=_active_solar_ground_albedo(df),key="r221_geometry")
        _solar_ground_albedo_selection(df)
    elif view=="Irradiation reduction":
        if "direct_normal_radiation_is_calculated" in df and df["direct_normal_radiation_is_calculated"].fillna(False).any():
            st.caption("DNI includes source-derived values calculated from GHI, DHI and solar zenith; measured GHI/DHI remain unchanged.")
        render_shading_analysis(df,_active_solar_ground_albedo(df),geometry=geometry)
        _solar_ground_albedo_selection(df)
    elif view=="Seasonal and hourly shading":
        render_temporal_shading(df,geometry=geometry,has_energy=has_energy)
    elif view=="Geometric shading mask":
        render_sun_path(df,shading_geometry=geometry)
    elif view=="Façade orientation comparison":
        from epw_climate_analyzer.shading_findings import (
            orientation_shading_table,orientation_shading_figure,
            orientation_shading_interpretation)
        st.caption("The selected dimensions are applied to all eight vertical façade azimuths. "
                   "Outdoor-temperature categories show when direct-beam interception occurs.")
        cols=st.columns(2)
        cold=cols[0].number_input("Cold outdoor temperature [°C]",value=18.,
                                 step=.5,key="r27_shading_cold")
        hot=cols[1].number_input("Hot outdoor temperature [°C]",value=26.,
                                step=.5,key="r27_shading_hot")
        if cold>hot:
            st.warning("Cold threshold must not exceed hot threshold.");return
        try:
            table=orientation_shading_table(
                df,geometry=geometry,albedo=_active_solar_ground_albedo(df),
                cold_c=cold,hot_c=hot)
        except ValueError as exc:
            st.info(str(exc));return
        if table.empty:
            st.info("The selected period has no complete façade irradiation observations.");return
        fig=orientation_shading_figure(table,cold_c=cold,hot_c=hot)
        render_plot(fig,orientation_shading_interpretation(
            table,cold_c=cold,hot_c=hot))
        with st.expander("Numerical shading results for eight orientations",expanded=False):
            st.dataframe(table,hide_index=True,use_container_width=True)
        st.download_button("Façade shading comparison · CSV",
            table.to_csv(index=False).encode("utf-8"),
            "facade_shading_orientation.csv","text/csv",key="r27_shading_orientation_csv")


def render_solar(df: pd.DataFrame) -> None:
    """Render solar, radiation and façade-decision charts."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.solar import label as solar_label,msg as solar_msg
    solar_locale=get_locale(st.session_state)
    def solar_display(value):return solar_label(value,solar_locale)
    def solar_text(key,**values):return solar_msg(key,solar_locale,**values)

    st.header(solar_display("Solar, radiation and façade analysis"))
    if solar_locale!="en":st.caption(solar_text("analysis_partial"))
    ground_albedo = _active_solar_ground_albedo(df)
    from epw_climate_analyzer.monthly_radiation import surface_available
    from epw_climate_analyzer.sky_distribution import available_quantities
    from epw_climate_analyzer.extended_visualization import hourly_capable
    has_temperature=("dry_bulb_temperature_c" in df and
        pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce").notna().any())
    facet_enabled=surface_available(df) and has_temperature and hourly_capable(df)
    chart_group = st.selectbox(
        solar_display("Analysis type"),
        [
            "Radiation variable explorer",
            "Monthly radiation",
            "Radiation totals",
            "Sun path",
            "Radiation by façade orientation",
            *(["Façade solar × outdoor temperature"] if facet_enabled else []),
            "Orientation-tilt heatmap",
            "Cooling-risk solar hours",
            "Reference solar protection screening",
            "Solar scatter relationships",
        ] + (["Sky radiation distribution"] if available_quantities(df) else []),
        key="r223_solar_analysis",format_func=solar_display,
    )

    if chart_group == "Sky radiation distribution":
        render_sky_radiation_distribution(df)
    elif chart_group == "Radiation variable explorer":
        from epw_climate_analyzer.surface_radiation_views import with_diffuse_fraction,poa_frame
        basis=st.selectbox(solar_display("Radiation basis"),["Source radiation"]+(["Surface irradiation (POA)"] if surface_available(df) else []),key="solar_explorer_basis",format_func=solar_display)
        if basis=="Surface irradiation (POA)":
            tilt=st.slider(solar_display("Surface tilt [deg]"),0.,90.,90.,5.,key="solar_explorer_tilt")
            azimuth=st.slider(solar_display("Surface azimuth [deg]"),0.,359.,180.,1.,key="solar_explorer_azimuth") if tilt else 0.
            data=poa_frame(df,tilt,azimuth,ground_albedo)
            data.attrs["r24_solar_plane"]=f"selected plane (tilt {tilt:g}°, surface azimuth {azimuth:g}°)"
            render_generic_variable_page(data,["Total POA","Direct POA","Sky diffuse POA","Ground-reflected POA"],"Total POA","Solar surface irradiation",None,variable_key="r223_solar_poa_variable")
            st.caption(solar_text("poa_note"))
        else:
            data=with_diffuse_fraction(df)
            render_generic_variable_page(data,["Global horizontal radiation","Direct normal radiation","Diffuse horizontal radiation","Diffuse radiation fraction"],"Global horizontal radiation","Solar radiation",None,variable_key="r223_solar_source_variable")
            st.caption(solar_text("fraction_note"))
    elif chart_group == "Monthly radiation":
        render_monthly_radiation(df, ground_albedo=ground_albedo)
    elif chart_group == "Radiation totals":
        from epw_climate_analyzer.p3_ui import extensive_total_panel
        extensive_total_panel(df,render_plot,columns=("global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2"))
    elif chart_group == "Sun path":
        render_sun_path(df)
    elif chart_group == "Radiation by façade orientation":
        render_facade_orientation(df, ground_albedo=ground_albedo)
    elif chart_group == "Façade solar × outdoor temperature":
        from epw_climate_analyzer.solar_findings import (
            facade_temperature_table,facade_temperature_figure,
            facade_temperature_interpretation,
        )
        from epw_climate_analyzer.i18n.solar import facade_temperature_display,facade_temperature_display_table
        st.caption(solar_text("facade_temp_scope"))
        c1,c2=st.columns(2)
        cold=c1.number_input(solar_display("Cold outdoor temperature [°C]"),value=18.0,step=0.5,key="r24_solar_cold")
        hot=c2.number_input(solar_display("Hot outdoor temperature [°C]"),value=26.0,step=0.5,key="r24_solar_hot")
        if cold>hot:
            st.warning(solar_display("Cold threshold must not exceed hot threshold."));return
        try:
            table=facade_temperature_table(df,cold_c=cold,hot_c=hot,albedo=ground_albedo)
        except ValueError as exc:
            st.info(str(exc));return
        if table.empty:
            st.info(solar_text("facade_temp_empty"));return
        fig=facade_temperature_figure(table,cold_c=cold,hot_c=hot)
        note=facade_temperature_interpretation(table,cold_c=cold,hot_c=hot,locale=solar_locale)
        render_plot(facade_temperature_display(fig,solar_locale,cold,hot),note)
        with st.expander(solar_text("facade_temp_table")):
            st.dataframe(facade_temperature_display_table(table,solar_locale,cold,hot),hide_index=True,use_container_width=True)
        st.caption(solar_text("facade_temp_method"))
    elif chart_group == "Orientation-tilt heatmap":
        st.caption(solar_text("tilt_wait"))
        matrix = orientation_tilt_matrix(df, albedo=ground_albedo)
        view=st.selectbox(solar_display("Chart type"),["Heat map","Orientation sensitivity curves"],key="solar_tilt_view",format_func=solar_display)
        if view=="Orientation sensitivity curves":
            from epw_climate_analyzer.surface_radiation_views import orientation_curves
            fig=orientation_curves(matrix)
        else:
            fig = matrix_heatmap(matrix, "Selected-period irradiation by orientation and tilt", "Surface azimuth [deg]", "Surface tilt [deg]", "kWh/m²")
        from epw_climate_analyzer.solar_findings import solar_figure_interpretation
        from epw_climate_analyzer.i18n.solar import tilt_display
        note=solar_figure_interpretation(df,fig,"tilt",title="Orientation–tilt sensitivity",locale=solar_locale)
        render_plot(tilt_display(fig,solar_locale),note)
    elif chart_group == "Reference solar protection screening":
        from epw_climate_analyzer.p3_ui import reference_eligibility_panel
        reference_eligibility_panel(df,render_plot,names=("shade",))
    elif chart_group == "Cooling-risk solar hours":
        from epw_climate_analyzer.solar_findings import solar_temperature_interpretation
        t_threshold = st.slider(solar_display("Outdoor temperature threshold [°C]"), 15.0, 35.0, 24.0, 0.5)
        ghi_threshold = st.slider(solar_display("Horizontal irradiance threshold [W/m²]"), 50.0, 800.0, 300.0, 25.0)
        aggregation = st.selectbox(solar_display("Aggregation"), ["Monthly", "Weekly", "Daily", "Seasonal"], index=0,key="r223_solar_screen_aggregation",format_func=solar_display)
        cadence=native_interval_hours(df)
        condition = (df["dry_bulb_temperature_c"] > t_threshold) & (
            pd.to_numeric(df["global_horizontal_radiation_wh_m2"],errors="coerce")/cadence > ghi_threshold)
        counts = threshold_count_by_period(df, condition, aggregation, label="hours")
        fig = threshold_bar_chart(counts, "Outdoor warm-weather × horizontal irradiance screening hours")
        from epw_climate_analyzer.i18n.solar import screen_display
        render_plot(screen_display(fig,solar_locale),solar_temperature_interpretation(
            df,threshold_w_m2=ghi_threshold,hot_temperature_c=t_threshold,locale=solar_locale))
    else:
        fig = scatter_chart(
            df,
            "dry_bulb_temperature_c",
            "global_horizontal_radiation_wh_m2",
            "month_index",
            "Outdoor temperature vs global horizontal radiation",
            "Dry-bulb temperature [°C]",
            "GHI [Wh/m²]",
        )
        from epw_climate_analyzer.solar_findings import solar_temperature_interpretation
        from epw_climate_analyzer.i18n.solar import screen_display
        render_plot(screen_display(fig,solar_locale,scatter=True),solar_temperature_interpretation(df,locale=solar_locale))

    # Keep the canonical chart/Automatic interpretation layout untouched:
    # ground reflectance controls and their EPW plausibility notes come last.
    _solar_ground_albedo_selection(df)


def render_wind(df: pd.DataFrame) -> None:
    """Render one capability-gated wind UI for every canonical climate source."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.wind import label, rose_period, rose_display, directional_class_display_table
    locale = get_locale(st.session_state)
    def display(value): return label(value, locale)
    st.header(display("Wind and ventilation climate"))
    st.caption(display("Wind directions are meteorological FROM directions: E / 90° indicates wind coming from the east."))

    def numeric(column: str) -> bool:
        return column in df.columns and pd.to_numeric(df[column], errors="coerce").notna().any()

    variable_labels = [
        label
        for label, column in (
            ("Wind speed", "wind_speed_m_s"),
            ("Wind direction", "wind_direction_deg"),
            ("Wind gust speed", "wind_gust_speed_m_s"),
            ("Wind gust direction", "wind_gust_direction_deg"),
        )
        if numeric(column)
    ]
    paired_datasets: list[tuple[str, str, str]] = []
    if numeric("wind_speed_m_s") and numeric("wind_direction_deg"):
        paired_datasets.append(("Mean wind", "wind_speed_m_s", "wind_direction_deg"))
    if numeric("wind_gust_speed_m_s") and numeric("wind_gust_direction_deg"):
        paired_datasets.append(("Maximum gust", "wind_gust_speed_m_s", "wind_gust_direction_deg"))
    options: list[str] = []
    if variable_labels:
        options.append("Wind variable explorer")
    if paired_datasets:
        options.append("Wind rose")
    if numeric("wind_speed_m_s"):
        options.append("Wind persistence and calm periods")
    if numeric("wind_speed_m_s") and numeric("wind_direction_deg"):
        from epw_climate_analyzer.extended_visualization import hourly_capable
        if hourly_capable(df):
            options.append("Climate-responsive ventilation orientation")
    if not options:
        st.info(display("No usable wind observations are available in the selected interval."))
        return

    old_wind_choice = st.session_state.get("wind_analysis_type")
    if old_wind_choice in ("Monthly wind rose", "Day-night wind rose", "Direction histogram"):
        if old_wind_choice == "Direction histogram" or "Wind rose" not in options:
            st.session_state["wind_analysis_type"] = "Wind variable explorer" if "Wind variable explorer" in options else options[0]
        else:
            st.session_state["wind_analysis_type"] = "Wind rose"
    elif old_wind_choice not in options:
        st.session_state["wind_analysis_type"] = "Wind rose" if "Wind rose" in options and old_wind_choice is not None else options[0]
    chart_group = st.selectbox(display("Analysis type"), options, key="wind_analysis_type", format_func=display)
    if chart_group == "Wind variable explorer":
        default = "Wind speed" if "Wind speed" in variable_labels else variable_labels[0]
        render_generic_variable_page(df, variable_labels, default, "Wind", None)
        return
    if chart_group=="Wind persistence and calm periods":
        from epw_climate_analyzer.p4_ui import persistence_panel
        persistence_panel(df,render_plot,wind=True)
        return
    if chart_group=="Climate-responsive ventilation orientation":
        from epw_climate_analyzer.wind_findings import (
            wind_opportunity, wind_opportunity_figure,
        )
        from epw_climate_analyzer.i18n.wind import orientation_text, orientation_display, orientation_table
        def msg(key):return orientation_text(key,locale)
        st.caption(msg("intro"))
        limit=st.slider(
            msg("threshold"),
            0.0,5.0,0.5,0.1,key="r23_wind_threshold",
            help=msg("threshold_help"))
        rain_limit=None
        if numeric("liquid_precipitation_depth_mm") and st.checkbox(
            msg("rain_on"),value=False,key="r23_rain_on"):
            rain_limit=st.number_input(
                msg("rain_max"),min_value=0.,value=0.,
                step=0.1,key="r23_rain_limit")
        temp_range=None
        if numeric("dry_bulb_temperature_c") and st.checkbox(
            msg("temp_on"),value=False,key="r23_temp_on"):
            left,right=st.columns(2)
            min_temp=left.number_input(msg("temp_min"),value=16.,step=0.5,key="r23_tmin")
            max_temp=right.number_input(msg("temp_max"),value=32.,step=0.5,key="r23_tmax")
            temp_range=(min_temp,max_temp)
        humidity_limit=None
        if numeric("humidity_ratio_g_kg") and st.checkbox(
            msg("humidity_on"),
            value=False,key="r23_humidity_on",
            help=msg("humidity_help")):
            humidity_limit=st.number_input(
                msg("humidity_max"),min_value=0.,value=9.,
                step=0.5,key="r23_wmax")
        try:
            summary,sectors=wind_opportunity(
                df,min_speed_m_s=limit,rain_max_mm_h=rain_limit,
                temperature_range_c=temp_range,max_humidity_ratio_g_kg=humidity_limit)
        except ValueError as exc:
            st.warning(str(exc));return
        if summary.empty:
            st.info(msg("empty"));return
        fig=wind_opportunity_figure(summary,sectors)
        fig,note=orientation_display(fig,summary,sectors,locale,limit=limit,rain_limit=rain_limit,temp_range=temp_range,humidity_limit=humidity_limit)
        render_plot(fig,note)
        st.caption(msg("method"))
        with st.expander(msg("table")):
            st.dataframe(orientation_table(summary,locale),hide_index=True,use_container_width=True)
            st.dataframe(orientation_table(sectors,locale),hide_index=True,use_container_width=True)
        return

    dataset_labels = [item[0] for item in paired_datasets]
    selected_dataset = (
        st.selectbox(display("Wind dataset"), dataset_labels, key="wind_paired_dataset", format_func=display)
        if len(dataset_labels) > 1 else dataset_labels[0]
    )
    _, speed_column, direction_column = next(item for item in paired_datasets if item[0] == selected_dataset)

    from epw_climate_analyzer.wind_rose_selection import available_wind_months, select_wind_rose_period

    aggregation = st.selectbox(display("Time aggregation"), ["Annual", "Monthly", "Monthly panel (12 months)"], index=0,
                               key="wind_rose_aggregation", format_func=display)
    month = None
    if aggregation == "Monthly":
        observed = available_wind_months(df)
        month_names = [name for name, number in MONTHS.items() if number in observed]
        if not month_names:
            st.info(display("No valid month labels are available for the selected wind observations."))
            return
        month_name = st.selectbox(display("Month"), month_names, key="wind_month", format_func=display)
        month = MONTHS[month_name]
    else:
        month_name = "All 12 months" if aggregation=="Monthly panel (12 months)" else "Annual"

    enable_daynight = st.checkbox(display("Day-night filter"), value=False, key="wind_rose_daynight",
                                  help=display("Use the existing analysis-clock periods: day 07:00–19:59; night 20:00–06:59."))
    period = None
    if enable_daynight:
        period = st.radio(display("Period"), ["Day", "Night"], horizontal=True, key="wind_daynight_period", format_func=display)
        st.caption(display("Fixed analysis-clock hours: Day 07:00–19:59; Night 20:00–06:59."))

    data = select_wind_rose_period(df, month=month, period=period)
    if data.empty:
        st.info(display("No records match the selected wind-rose month and day/night period."))
        return

    selected_pair = data[[speed_column, direction_column]].apply(pd.to_numeric, errors="coerce")
    if not selected_pair.notna().all(axis=1).any():
        st.info(display("No paired speed and direction observations match the selected wind-rose period."))
        return

    if selected_dataset == "Maximum gust":
        interpretation = (
            "Maximum-gust visualizations use the canonical maximum gust speed together with its paired governing gust direction. "
            "The direction is never independently circular-averaged away from the gust that produced it."
        )
    else:
        interpretation = wind_interpretation(data)

    period_label = f"{month_name} · {period or 'All hours'}"
    shown_period = rose_period(month_name, period, locale)
    from epw_climate_analyzer.directional_climate import (
        colour_options, radial_options, directional_table, directional_figure,
        directional_interpretation,
        CLASS_EDGES, directional_class_table, directional_class_figure,
        class_boundaries, class_interpretation,
    )
    exposure=[v for v in radial_options(data,selected_dataset=="Mean wind") if v in ("Wind-driven rain exposure","Dynamic pressure potential")]
    styles=["Class distribution","Directional mean"]+(["Directional exposure"] if exposure else [])
    style=st.selectbox(display("Chart type"),styles,key="wind_rose_representation",format_func=display)
    if style=="Class distribution":
        radial=st.selectbox(display("Radial quantity"),["Hours","Percentage"],key="wind_rose_class_radial",format_func=display)
    elif style=="Directional exposure":
        radial=st.selectbox(display("Radial quantity"),exposure,key="wind_rose_exposure_radial",format_func=display)
    else:
        radial=st.selectbox(display("Radial quantity"),["Hours","Percentage","Mean wind speed"],key="wind_rose_mean_radial",format_func=display)
    colours=colour_options(data,speed=speed_column)
    if st.session_state.get("wind_rose_colour_quantity") not in colours:
        st.session_state["wind_rose_colour_quantity"]=colours[0]
    colour=st.selectbox(display("Colour mapped quantity"),colours,key="wind_rose_colour_quantity",format_func=display)
    if style=="Class distribution":
        edges=None
        if colour in CLASS_EDGES:
            default=", ".join(f"{v:g}" for v in CLASS_EDGES[colour])
            with st.expander(display("Class boundaries"),expanded=False):
                text=st.text_input(display("Class limits (comma-separated)"),value=default,key="wind_class_limits_"+colour)
                st.caption(display("Fixed physical limits allow comparison across months and climates. Edit to customize."))
            try:
                edges=class_boundaries(text)
            except ValueError as exc:
                st.info(str(exc))
                return
        if aggregation=="Monthly panel (12 months)":
            from epw_climate_analyzer.directional_climate import monthly_wind_rose_panel,MONTHLY_WIND_ROSE_NOTE
            try:
                fig,tables=monthly_wind_rose_panel(data,speed=speed_column,direction=direction_column,colour=colour,
                    radial=radial,edges=edges,style=style,title=f"{selected_dataset} · {colour} classes · {period_label}")
            except ValueError as exc:st.info(str(exc));return
            from epw_climate_analyzer.wind_findings import wind_figure_interpretation
            render_plot(*rose_display(fig,locale=locale,dataset=selected_dataset,radial=radial,colour=colour,period=shown_period,classes=True,tables=tables))
            with st.expander(display("Monthly directional class data")):
                st.dataframe(directional_class_display_table(pd.concat(tables,names=["Month","azimuth_deg"]),locale),use_container_width=True)
            return
        table=directional_class_table(data,speed=speed_column,direction=direction_column,quantity=colour,
                                      radial=radial,edges=edges)
        if table.attrs["valid_hours"]<=0:
            st.info(display("No coincident non-calm wind observations support the selected quantities."))
            return
        fig=directional_class_figure(table,f"{selected_dataset} · {colour} classes · {period_label}")
        render_plot(*rose_display(fig,locale=locale,dataset=selected_dataset,radial=radial,colour=colour,period=shown_period,classes=True,table=table))
        with st.expander(display("Directional class data")):
            st.dataframe(directional_class_display_table(table,locale),use_container_width=True)
    else:
        if aggregation=="Monthly panel (12 months)":
            from epw_climate_analyzer.directional_climate import monthly_wind_rose_panel,MONTHLY_WIND_ROSE_NOTE
            try:
                fig,tables=monthly_wind_rose_panel(data,speed=speed_column,direction=direction_column,colour=colour,
                    radial=radial,style=style,title=f"{selected_dataset} · {radial} · {colour} · {period_label}")
            except ValueError as exc:st.info(str(exc));return
            from epw_climate_analyzer.wind_findings import wind_figure_interpretation
            render_plot(*rose_display(fig,locale=locale,dataset=selected_dataset,radial=radial,colour=colour,period=shown_period,tables=tables))
            return
        table=directional_table(data,speed=speed_column,direction=direction_column,radial=radial,colour=colour)
        fig=directional_figure(table,radial,colour,f"{selected_dataset} · {radial} · {period_label}")
        render_plot(*rose_display(fig,locale=locale,dataset=selected_dataset,radial=radial,colour=colour,period=shown_period,table=table))



def render_precipitation(df: pd.DataFrame, native_df: pd.DataFrame | None = None) -> None:
    """Render dual-resolution precipitation and snow analysis.

    Conserved extensive totals use the canonical analysis frame. Source-record
    occurrence, true native-interval extremes and thresholded snow-state
    duration use the provider-native frame when one is supplied.
    """
    st.header("Precipitation and snow")
    source_df = native_df if native_df is not None else df
    liquid_available = (
        "liquid_precipitation_depth_mm" in df.columns
        and pd.to_numeric(df["liquid_precipitation_depth_mm"], errors="coerce").notna().any()
    )
    native_liquid_available = (
        "liquid_precipitation_depth_mm" in source_df.columns
        and pd.to_numeric(source_df["liquid_precipitation_depth_mm"], errors="coerce").notna().any()
    )
    duration_available = (
        "precipitation_duration_min" in df.columns
        and pd.to_numeric(df["precipitation_duration_min"], errors="coerce").notna().any()
    )
    hourly_snow_available = (
        "snow_depth_cm" in df.columns
        and pd.to_numeric(df["snow_depth_cm"], errors="coerce").notna().any()
    )
    native_snow_available = (
        "snow_depth_cm" in source_df.columns
        and pd.to_numeric(source_df["snow_depth_cm"], errors="coerce").notna().any()
    )

    options: list[str] = []
    if liquid_available:
        options.extend(["Precipitation totals", "Annual precipitation indices", "Precipitation-day severity", "Liquid precipitation explorer", "Wet and dry spells", "Precipitation accumulation"])
        if native_df is not None and native_liquid_available:
            options.append("Empirical IDF")
        if "dry_bulb_temperature_c" in df and pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce").notna().any():
            options.append("Temperature–precipitation diagrams")
    if (liquid_available and
        all(c in df and pd.to_numeric(df[c],errors="coerce").notna().any()
            for c in ("wind_speed_m_s","wind_direction_deg"))):
        options.append("Wind-driven rain by façade sector")
    if native_liquid_available:
        options.append("Precipitation-record occurrence")
    if duration_available:
        options.append("Measured precipitation duration")
    if hourly_snow_available:
        options.append("Snow depth explorer")
    if native_snow_available:
        options.extend(["Snow-cover duration", "Snow-season indices", "Snow-cover calendar"])
    if "dry_bulb_temperature_c" in df and pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce").notna().any():
        options.append("Freeze–thaw days")
    if not options:
        st.info("The loaded climate interval does not contain usable liquid-precipitation or snow-depth observations.")
        return

    chart_group = st.selectbox("Analysis type", options)

    if chart_group in ("Wet and dry spells","Precipitation accumulation","Empirical IDF","Snow-cover calendar","Freeze–thaw days"):
        from epw_climate_analyzer.p4_ui import precipitation_panel
        precipitation_panel(df,native_df,chart_group,render_plot)
        return
    if chart_group == "Temperature–precipitation diagrams":
        render_climate_summary_charts(df)
        return
    if chart_group == "Precipitation totals":
        from epw_climate_analyzer.p3_ui import extensive_total_panel
        extensive_total_panel(df,render_plot,columns=("liquid_precipitation_depth_mm",))
    elif chart_group == "Precipitation-day severity":
        from epw_climate_analyzer.precipitation_findings import (
            rain_day_classes,rain_day_classes_figure,rainfall_summary,
        )
        table=rain_day_classes(df)
        if table.empty:
            st.info("Daily severity requires complete calendar days of precipitation observations.")
            return
        fig=rain_day_classes_figure(table)
        render_plot(fig,rainfall_summary(df))
        with st.expander("Daily severity counts by month",expanded=False):
            st.dataframe(table,use_container_width=True)
        return
    elif chart_group == "Annual precipitation indices":
        table = annual_precipitation_indices(df)
        if native_liquid_available:
            peaks = annual_native_precipitation_peaks(source_df)
            if not peaks.empty:
                table = table.merge(peaks, on="year", how="left")
        if table.empty:
            st.info("No annual precipitation indices can be calculated for the current Data filter.")
            return
        source_minutes = float(source_df.attrs.get("canonical_native_interval_minutes", native_interval_hours(source_df) * 60.0))
        st.caption(
            "Wet day ≥ 1 mm/day; heavy day ≥ 10 mm/day; very heavy day ≥ 20 mm/day; dry spell = consecutive observed daily totals < 1 mm/day. "
            "Daily event indices use complete source-cadence calendar days, and missing or partly selected days interrupt dry spells. "
            "Annual observed precipitation totals sum available valid intervals; the table reports complete and incomplete-day coverage."
        )
        display = table.copy()
        if "max_native_interval_mm" in display.columns:
            display = display.rename(columns={
                "max_native_interval_mm": f"max_native_{source_minutes:g}min_mm",
                "max_native_interval_timestamp": "max_native_timestamp",
            })
        st.dataframe(display, hide_index=True, use_container_width=True)
        metric_labels = {
            "precipitation_total_mm": "Annual precipitation [mm]",
            "wet_days_ge_1mm": "Wet days ≥ 1 mm [d]",
            "heavy_days_ge_10mm": "Heavy days ≥ 10 mm [d]",
            "very_heavy_days_ge_20mm": "Very heavy days ≥ 20 mm [d]",
            "max_daily_precipitation_mm": "Maximum daily precipitation [mm]",
            "longest_dry_spell_days": "Longest dry spell [d]",
            "valid_daily_totals": "Complete observed days [d]",
            "incomplete_or_missing_days": "Incomplete or missing days [d]",
        }
        if "max_native_interval_mm" in table.columns:
            metric_labels["max_native_interval_mm"] = f"Maximum native {source_minutes:g}-min precipitation [mm]"
        if "measured_precipitation_duration_h" in table.columns:
            metric_labels["measured_precipitation_duration_h"] = "Measured precipitation duration [h]"
        metric = st.selectbox("Trend metric", list(metric_labels), format_func=lambda key: metric_labels[key])
        fig = px.line(table, x="year", y=metric, markers=True, title=metric_labels[metric], color_discrete_sequence=[metric_color("liquid_precipitation_depth_mm")])
        fig.update_layout(template="plotly_white", xaxis_title="Year", yaxis_title=metric_labels[metric])
        from epw_climate_analyzer.precipitation_findings import rainfall_summary
        render_plot(fig,rainfall_summary(df)+" Annual day-based indices use complete observed calendar days.")
    elif chart_group == "Wind-driven rain by façade sector":
        from epw_climate_analyzer.directional_climate import (
            directional_table,directional_figure,directional_interpretation)
        radial="Wind-driven rain exposure"
        sectors=directional_table(df,radial=radial,colour=radial)
        if not sectors.radius.notna().any():
            st.info("No coincident directional rainfall and wind observations.")
            return
        fig=directional_figure(sectors,radial,radial,
            "Rain × wind exposure by meteorological incoming sector")
        render_plot(fig,directional_interpretation(sectors,radial,radial))
        with st.expander("Directional rain exposure index",expanded=False):
            st.dataframe(sectors,use_container_width=True)
        return
    elif chart_group == "Precipitation-record occurrence":
        threshold = st.number_input("Source-record precipitation threshold [mm]", min_value=0.0, value=0.1, step=0.1)
        aggregation = st.selectbox("Aggregation", ["Monthly", "Weekly", "Daily", "Seasonal", "Annual"], index=0)
        counts = occurrence_records(
            source_df,
            "liquid_precipitation_depth_mm",
            float(threshold),
            aggregation,
            inclusive=True,
        )
        plot_data = counts.reset_index()
        x_column = plot_data.columns[0]
        source_minutes = float(source_df.attrs.get("canonical_native_interval_minutes", native_interval_hours(source_df) * 60.0))
        fig = px.bar(
            plot_data,
            x=x_column,
            y="records",
            title=f"Precipitation-record occurrence ≥ {threshold:g} mm",
            labels={x_column: "Period", "records": "Source records meeting threshold"},
        )
        fig.update_traces(marker_color=metric_color("liquid_precipitation_depth_mm"))
        fig.update_layout(template="plotly_white", xaxis_title="Period", yaxis_title="Source records meeting threshold")
        from epw_climate_analyzer.precipitation_findings import rainfall_summary
        qualifying=pd.to_numeric(source_df["liquid_precipitation_depth_mm"],errors="coerce").ge(threshold).sum()
        render_plot(fig,f"{int(qualifying):,} recorded source intervals reach {threshold:g} mm "
                    f"at the {source_minutes:g}-min native cadence. "
                    "The monthly distribution identifies the timing of repeated wet intervals. "
                    +rainfall_summary(source_df))
    elif chart_group == "Measured precipitation duration":
        from epw_climate_analyzer.p3_ui import extensive_total_panel
        extensive_total_panel(df,render_plot,columns=("precipitation_duration_min",))
    elif chart_group == "Liquid precipitation explorer":
        render_generic_variable_page(
            df,
            ["Liquid precipitation depth"],
            "Liquid precipitation depth",
            "Precipitation",
            None,
        )
    elif chart_group == "Snow depth explorer":
        render_generic_variable_page(df, ["Snow depth"], "Snow depth", "Snow cover", None)
    elif chart_group == "Snow-cover duration":
        from epw_climate_analyzer.p3_ui import snow_hours_panel
        snow_hours_panel(source_df,render_plot)
    else:
        table = snow_season_indices(source_df)
        if table.empty:
            st.info("No snow-season indices can be calculated for the current Data filter.")
            return
        st.caption(
            "Snow seasons use a July–June analysis year so autumn and spring snow from one cold season are not split at 31 December. "
            "Snow-cover day: daily observed maximum > 0 cm; meaningful-cover day: > 5 cm. Missing days do not count as snow cover."
        )
        display = table.copy()
        for column in ["first_snow_date", "last_snow_date"]:
            display[column] = pd.to_datetime(display[column], errors="coerce").dt.strftime("%Y-%m-%d")
        st.dataframe(display, hide_index=True, use_container_width=True)
        metric_labels = {
            "snow_cover_days": "Snow-cover days [d]",
            "days_gt_5cm": "Days with snow depth > 5 cm [d]",
            "max_snow_depth_cm": "Maximum snow depth [cm]",
            "snow_season_span_days": "First-to-last snow span [d]",
        }
        metric = st.selectbox("Trend metric", list(metric_labels), format_func=lambda key: metric_labels[key], key="snow_season_trend_metric")
        fig = px.line(table, x="season_start_year", y=metric, markers=True, title=metric_labels[metric], color_discrete_sequence=[metric_color("snow_depth_cm")])
        fig.update_layout(template="plotly_white", xaxis_title="Snow season start year", yaxis_title=metric_labels[metric])
        from epw_climate_analyzer.precipitation_findings import snow_summary
        render_plot(fig,snow_summary(source_df)+" Seasonal classes group snow observations into July–June climate seasons.")

def render_sky_daylight(df: pd.DataFrame, *, latitude: float | None = None) -> None:
    """Render source-neutral sky, daylight and measured-sunshine diagnostics."""
    from epw_climate_analyzer.daylight import daily_daylight_table, monthly_daylight_sunshine_summary
    from epw_climate_analyzer.historical_capabilities import has_numeric_observations

    st.header("Sky cover and daylight")
    has_sky = any(
        has_numeric_observations(df, column)
        for column in ("total_sky_cover_tenths", "opaque_sky_cover_tenths")
    )
    has_illuminance = any(
        has_numeric_observations(df, column)
        for column in (
            "global_horizontal_illuminance_lux",
            "direct_normal_illuminance_lux",
            "diffuse_horizontal_illuminance_lux",
        )
    )
    has_sunshine = has_numeric_observations(df, "sunshine_duration_s")

    quantities: list[str] = []
    if latitude is not None:
        quantities.append("Astronomical daylight duration")
    if has_sunshine:
        quantities.append("Measured sunshine duration")
    if has_sunshine and latitude is not None:
        quantities.append("Relative sunshine duration")
    if has_numeric_observations(df, "total_sky_cover_tenths"):
        quantities.append("Total sky cover")
    if has_numeric_observations(df, "opaque_sky_cover_tenths"):
        quantities.append("Opaque sky cover")
    if has_numeric_observations(df, "global_horizontal_illuminance_lux"):
        quantities.append("Global horizontal illuminance")
    if has_numeric_observations(df, "direct_normal_illuminance_lux"):
        quantities.append("Direct normal illuminance")
    if has_numeric_observations(df, "diffuse_horizontal_illuminance_lux"):
        quantities.append("Diffuse horizontal illuminance")

    options: list[str] = []
    if quantities:
        options.append("Sky and daylight explorer")
    if has_sky:
        options.append("Clear and overcast hours")
    if has_sky and has_numeric_observations(df, "global_horizontal_radiation_wh_m2"):
        options.append("Daylight scatter")
    if has_numeric_observations(df,"total_sky_cover_tenths") and has_numeric_observations(df,"global_horizontal_illuminance_lux"):
        options.append("Sky cover × exterior illuminance")
    if has_illuminance:
        options.append("Outdoor illuminance availability")
    if not options:
        st.info("No sky/daylight analysis is supported by the active climate data.")
        return

    st.caption(
        "Astronomical daylight follows date and latitude. Measured sunshine duration, sky cover and exterior illuminance "
        "describe complementary observed conditions. Sunshine duration is summed; sky cover and illuminance use "
        "the selected statistical aggregation."
    )
    chart_group = st.selectbox("Analysis type", options, key="sky_daylight_analysis")

    if chart_group == "Outdoor illuminance availability":
        from epw_climate_analyzer.p3_ui import illuminance_panel
        illuminance_panel(df,render_plot)
    elif chart_group == "Sky and daylight explorer":
        quantity = st.selectbox("Quantity", quantities, key="sky_daylight_quantity")
        if quantity == "Astronomical daylight duration":
            view = st.radio(
                "View",
                ["Daily series", "Monthly daylight and sunshine", "Sunrise–sunset envelope"],
                horizontal=True,
                key="daylight_duration_view",
            )
            if view == "Sunrise–sunset envelope":
                from epw_climate_analyzer.extended_visualization import daylight_envelope
                from epw_climate_analyzer.sky_findings import sky_figure_interpretation
                fig=daylight_envelope(df.index,float(latitude))
                render_plot(fig,sky_figure_interpretation(df,fig,"daylight",latitude=latitude))
            elif view == "Daily series":
                table = daily_daylight_table(pd.DatetimeIndex(df.index), float(latitude))
                fig = px.line(
                    table.reset_index(),
                    x="date",
                    y="daylight_duration_h",
                    title="Astronomical daylight duration",
                    color_discrete_sequence=[metric_color("daylight_duration_h")],
                )
                fig.update_layout(
                    template="plotly_white",
                    xaxis_title="Date",
                    yaxis_title="Daylight duration [h]",
                )
                from epw_climate_analyzer.sky_findings import sky_figure_interpretation
                render_plot(fig,sky_figure_interpretation(df,fig,"daylight",latitude=latitude))
            else:
                summary = monthly_daylight_sunshine_summary(df, float(latitude))
                columns = ["mean_daylight_h"] + (
                    ["mean_sunshine_h"] if "mean_sunshine_h" in summary.columns else []
                )
                long = summary.melt(
                    id_vars=["month"],
                    value_vars=columns,
                    var_name="series",
                    value_name="hours",
                )
                labels = {
                    "mean_daylight_h": "Astronomical daylight",
                    "mean_sunshine_h": "Measured sunshine",
                }
                long["series"] = long["series"].map(labels)
                fig = px.line(
                    long,
                    x="month",
                    y="hours",
                    color="series",
                    markers=True,
                    title="Monthly daylight and sunshine",
                    color_discrete_map={"Astronomical daylight":metric_color("daylight_duration_h"),"Measured sunshine":metric_color("sunshine_duration_s")},
                )
                fig.update_layout(
                    template="plotly_white",
                    xaxis_title="Month",
                    yaxis_title="Mean duration per represented day [h]",
                    legend_title="",
                )
                from epw_climate_analyzer.sky_findings import sky_figure_interpretation
                render_plot(fig,sky_figure_interpretation(df,fig,"daylight",latitude=latitude)
                    +(" "+sky_figure_interpretation(df,fig,"relative_sunshine",latitude=latitude)
                      if "mean_sunshine_h" in summary.columns else ""))
        elif quantity == "Measured sunshine duration":
            from epw_climate_analyzer.extended_visualization import hourly_capable, sunshine_hour_heatmap
            if hourly_capable(df):
                sunshine_view=st.selectbox("Sunshine chart",["Period totals","Month-hour availability"],key="sunshine_view")
                if sunshine_view=="Month-hour availability":
                    from epw_climate_analyzer.sky_findings import sky_figure_interpretation
                    fig=sunshine_hour_heatmap(df)
                    render_plot(fig,sky_figure_interpretation(df,fig,"sunshine_heatmap",latitude=latitude))
                    return
            from epw_climate_analyzer.p3_ui import extensive_total_panel
            extensive_total_panel(df,render_plot,columns=("sunshine_duration_s",))
        elif quantity == "Relative sunshine duration":
            summary = monthly_daylight_sunshine_summary(df, float(latitude))
            if "relative_sunshine_pct" not in summary.columns:
                st.info(
                    "Relative sunshine duration requires complete measured sunshine coverage for at least one full calendar day in the active Data filter."
                )
                return
            data = summary.dropna(subset=["relative_sunshine_pct"])
            if data.empty:
                st.info(
                    "Relative sunshine duration requires complete measured sunshine coverage for at least one full calendar day in the active Data filter."
                )
                return
            fig = px.bar(
                data,
                x="month",
                y="relative_sunshine_pct",
                title="Measured sunshine as share of astronomical daylight",
                color_discrete_sequence=[metric_color("relative_sunshine_pct")],
            )
            fig.update_layout(
                template="plotly_white",
                xaxis_title="Month",
                yaxis_title="Relative sunshine duration [%]",
            )
            from epw_climate_analyzer.sky_findings import sky_figure_interpretation
            render_plot(fig,sky_figure_interpretation(df,fig,"relative_sunshine",latitude=latitude))
        elif quantity in {"Total sky cover", "Opaque sky cover"}:
            render_generic_variable_page(
                df,
                [quantity],
                quantity,
                "Sky cover",
                None,
                fixed_variable_label=quantity,
            )
        else:
            render_generic_variable_page(
                df,
                [quantity],
                quantity,
                "Illuminance",
                None,
                fixed_variable_label=quantity,
            )
    elif chart_group == "Clear and overcast hours":
        from epw_climate_analyzer.extended_visualization import hourly_capable, sky_distribution, occurrence_figure
        if has_sky and hourly_capable(df):
            sky_view=st.selectbox("Sky condition chart",["Monthly sky-condition distribution","Threshold hours"],index=0,key="sky_condition_chart")
            if sky_view=="Monthly sky-condition distribution":
                covers={name:c for name,c in (("Total sky cover","total_sky_cover_tenths"),("Opaque sky cover","opaque_sky_cover_tenths")) if has_numeric_observations(df,c)}
                selected=st.selectbox("Sky-cover quantity",list(covers),key="sky_condition_quantity")
                table=sky_distribution(df,covers[selected])
                table.columns=["Clear","Intermediate","Overcast"]
                from epw_climate_analyzer.sky_findings import sky_figure_interpretation
                fig=occurrence_figure(table,"","Hours")
                render_plot(fig,sky_figure_interpretation(df,fig,"sky_conditions",column=covers[selected]))
                return
        aggregation = st.selectbox(
            "Aggregation",
            ["Monthly", "Weekly", "Daily", "Seasonal"],
            index=0,
            key="sky_condition_aggregation",
        )
        choices: list[str] = []
        if has_numeric_observations(df, "total_sky_cover_tenths"):
            choices.extend(["Clear sky cover <= 2", "Overcast sky cover >= 8"])
        if has_numeric_observations(df, "global_horizontal_illuminance_lux"):
            choices.append("Illuminance > 10000 lux")
        mode = st.radio("Condition", choices, key="sky_condition")
        if mode == "Clear sky cover <= 2":
            condition = df["total_sky_cover_tenths"] <= 2
        elif mode == "Overcast sky cover >= 8":
            condition = df["total_sky_cover_tenths"] >= 8
        else:
            condition = df["global_horizontal_illuminance_lux"] > 10000
        counts = threshold_count_by_period(df, condition, aggregation, label="hours")
        fig = threshold_bar_chart(counts, mode)
        from epw_climate_analyzer.sky_findings import sky_figure_interpretation
        selected_col="global_horizontal_illuminance_lux" if mode=="Illuminance > 10000 lux" else "total_sky_cover_tenths"
        note=(sky_figure_interpretation(df,fig,"illumination",column=selected_col,args=(10000.,))
              if selected_col=="global_horizontal_illuminance_lux" else
              sky_figure_interpretation(df,fig,"sky_conditions",column=selected_col))
        render_plot(fig,note)
    elif chart_group=="Sky cover × exterior illuminance":
        from epw_climate_analyzer.sky_findings import sky_light_table,sky_joint_interpretation
        threshold=st.number_input("Exterior horizontal illuminance [lux]",
                    min_value=0.,max_value=200000.,value=3000.,step=500.,key="sky_joint_lux_threshold")
        table=sky_light_table(df,threshold_lux=threshold)
        fig=go.Figure()
        for name in ("Clear 0–2 tenths","Intermediate >2–<8","Overcast 8–10 tenths"):
            fig.add_bar(x=table.index,y=table[name],name=name,marker_color=semantic_color_from_text(name))
        fig.update_layout(template="plotly_white",barmode="stack",
            title="Exterior light availability by observed sky condition",
            xaxis_title="Month",yaxis_title=f"Hours with horizontal illuminance ≥{threshold:,.0f} lux",
            legend=dict(orientation="h",y=-.22))
        render_plot(fig,sky_joint_interpretation(df,threshold_lux=threshold))
    else:
        fig = scatter_chart(
            df,
            "total_sky_cover_tenths",
            "global_horizontal_radiation_wh_m2",
            "month_index",
            "Sky cover vs global horizontal radiation",
            "Total sky cover [tenths]",
            "GHI [Wh/m²]",
        )
        from epw_climate_analyzer.sky_findings import sky_figure_interpretation
        render_plot(fig,sky_figure_interpretation(df,fig,"sky_scatter"))


def render_outdoor_comfort(df):
    from epw_climate_analyzer.p3_ui import outdoor_comfort
    outdoor_comfort(df,render_plot)


def render_natural_ventilation(df: pd.DataFrame, pressure_pa: float, *, reference_df=None) -> None:
    """Render natural-ventilation and night-flushing charts."""
    from epw_climate_analyzer.i18n import get_locale, tr
    from epw_climate_analyzer.i18n import nv as local_nv
    locale = get_locale(st.session_state)
    def display(value): return local_nv.display(value, locale)
    def msg(key): return local_nv.msg(key, locale)
    st.header(display("Natural ventilation and night flushing"))
    st.markdown(display("Adjust the outdoor-air suitability limits and inspect when window ventilation is climatically possible."))
    col1, col2, col3, col4 = st.columns(4)
    t_min = col1.number_input(display("Minimum outdoor temperature [°C]"), value=16.0, step=0.5, key="r223_nv_tmin")
    t_max = col2.number_input(display("Maximum outdoor temperature [°C]"), value=26.0, step=0.5, key="r223_nv_tmax")
    d_max = col3.number_input(display("Maximum humidity ratio [g/kg]"), value=9.0, step=0.5, key="r223_nv_dmax")
    occupied_only = col4.checkbox(display("Occupied hours only"), value=False, key="r223_nv_occupied")
    occupied_start = 8
    occupied_end = 18
    weekdays_only = False
    if occupied_only:
        occ1, occ2, occ3 = st.columns(3)
        occupied_start = int(occ1.number_input(display("Occupied start hour"), min_value=0, max_value=23, value=8, step=1, key="r223_nv_start"))
        occupied_end = int(occ2.number_input(display("Occupied end hour"), min_value=0, max_value=23, value=18, step=1, key="r223_nv_end"))
        weekdays_only = occ3.checkbox(display("Weekdays only"), value=False, key="r223_nv_weekdays")
        st.caption(msg("occupancy_note"))
    wind_available = (
        "wind_speed_m_s" in df.columns
        and pd.to_numeric(df["wind_speed_m_s"], errors="coerce").notna().any()
    )
    wind_filter = st.checkbox(
        display("Use wind-speed limits"),
        key="r223_nv_wind_filter", value=False,
        disabled=not wind_available,
        help=display("Requires measured/available wind speed in the active climate dataset."),
    )
    if not wind_available:
        st.caption(msg("wind_missing"))
    wind_min = wind_max = None
    if wind_filter:
        wind_min = st.number_input(display("Minimum wind speed [m/s]"), value=0.5, step=0.1, key="r223_nv_wmin")
        wind_max = st.number_input(display("Maximum wind speed [m/s]"), value=6.0, step=0.1, key="r223_nv_wmax")

    if t_min>t_max or d_max<0 or (wind_filter and (wind_min<0 or wind_min>wind_max)):
        st.warning(display("Check the temperature, humidity and wind limits."))
        return
    from epw_climate_analyzer.p3_comfort import eligibility_mask
    mask = natural_ventilation_condition(
        df,
        t_min,
        t_max,
        d_max,
        wind_min_m_s=wind_min,
        wind_max_m_s=wind_max,
        occupied_only=occupied_only,
        occupied_start_hour=occupied_start,
        occupied_end_hour=occupied_end,
        weekdays_only=weekdays_only,
    )
    df_nv = df.copy()
    df_nv["natural_ventilation_suitable"] = mask.astype(int)

    chart_group = st.selectbox(
        display("Analysis type"),
        [
            "Climate screening stages",
            "Reference eligibility",
            "Heat map",
            "Suitable hours by aggregation",
            "Cumulative suitable hours",
            "Daily suitable-hours duration curve",
            "Rejected reasons",
            "Psychrometric NV overlay",
            "Night-flushing potential",
            "Continuous ventilation periods",
            "Threshold sensitivity",
        ] + (["Temperature–wind suitability"] if wind_available else [])
          + (["Directional analysis"] if wind_available and "wind_direction_deg" in df and df["wind_direction_deg"].notna().any() else []),
        key="r223_nv_analysis", format_func=display,
    )
    if chart_group == "Reference eligibility":
        from epw_climate_analyzer.p3_ui import reference_eligibility_panel
        reference_eligibility_panel(df,render_plot,names=("nv","night"),reference_df=reference_df)
    elif chart_group == "Climate screening stages":
        from epw_climate_analyzer.passive_design_findings import (
            ventilation_screen_stages, ventilation_screen_interpretation,
        )
        stages = ventilation_screen_stages(
            df, t_min_c=t_min, t_max_c=t_max, d_max_g_kg=d_max,
            wind_min_m_s=wind_min, wind_max_m_s=wind_max,
            occupied_only=occupied_only, occupied_start_hour=occupied_start,
            occupied_end_hour=occupied_end, weekdays_only=weekdays_only,
        )
        fig = px.bar(
            stages, x="screen", y="hours", text="hours",
            title="Outdoor-air screening stages",
            labels={"screen": "Active screening criterion", "hours": "Observed hours"},
        )
        fig.update_traces(texttemplate="%{text:,.1f}", textposition="outside", marker_color=metric_color("natural_ventilation_suitable"))
        fig.update_layout(template="plotly_white", yaxis_rangemode="tozero")
        if locale=="en":
            render_plot(fig,ventilation_screen_interpretation(df,stages,t_min_c=t_min,t_max_c=t_max,d_max_g_kg=d_max))
        else:
            render_plot(*local_nv.stages_display(fig,stages,locale,lo=t_min,hi=t_max,w=d_max))
        st.dataframe(local_nv.stages_table(stages,locale), hide_index=True, use_container_width=True)
    elif chart_group == "Threshold sensitivity":
        from epw_climate_analyzer.sensitivity_ui import panel
        fixed=dict(t_min_c=t_min,t_max_c=t_max,d_max_g_kg=d_max,wind_min_m_s=wind_min,wind_max_m_s=wind_max,
                   occupied_only=occupied_only,occupied_start_hour=occupied_start,occupied_end_hour=occupied_end,weekdays_only=weekdays_only)
        panel(df,render_plot,["nv_temperature_moisture","nv_temperature_range","nv_wind_range"],key="r221_nv",fixed=fixed,
              references={"nv_temperature_moisture":(t_max,d_max),"nv_temperature_range":(t_min,t_max),
                          "nv_wind_range":(wind_min if wind_min is not None else .5,wind_max if wind_max is not None else 6.)})
    elif chart_group == "Temperature–wind suitability":
        from epw_climate_analyzer.p3_ui import nv_sensitivity
        nv_sensitivity(df,eligibility_mask(df,mask,wind=wind_filter),wind_available,render_plot,
                       temperature_limits=(t_min,t_max),wind_limits=(wind_min,wind_max) if wind_filter else None)
    elif chart_group == "Continuous ventilation periods":
        from epw_climate_analyzer.p3_ui import persistence_panel
        persistence_panel(df,eligibility_mask(df,mask,wind=wind_filter),render_plot)
    elif chart_group == "Directional analysis":
        from epw_climate_analyzer.directional_climate import (
            directional_class_table, directional_class_figure, class_interpretation,
            directional_table, directional_figure, directional_interpretation, nv_valid_mask,
        )
        from epw_climate_analyzer.wind_rose_selection import available_wind_months, select_wind_rose_period
        view=st.selectbox(local_nv.extended_label("Chart type",locale),["Suitability distribution","Wind during suitable hours","Directional suitability mean","Strict-screen eligible hours"],key="nv_directional_view",format_func=lambda v:local_nv.extended_label(v,locale))
        month=None
        period=None
        aggregation=st.selectbox(local_nv.extended_label("Time aggregation",locale),["Annual","Monthly"],key="nv_directional_aggregation",format_func=lambda v:local_nv.extended_label(v,locale))
        if aggregation=="Monthly":
            months=[name for name,number in MONTHS.items() if number in available_wind_months(df)]
            if not months:
                st.info(tr("nv.audit.empty_month",locale=locale))
                return
            month=MONTHS[st.selectbox(local_nv.extended_label("Month",locale),months,key="nv_directional_month",format_func=lambda v:local_nv.extended_label(v,locale))]
        if st.checkbox(display("Day-night filter"),key="nv_directional_daynight"):
            period=st.radio(local_nv.extended_label("Period",locale),["Day","Night"],horizontal=True,key="nv_directional_period",format_func=lambda v:local_nv.extended_label(v,locale))
            st.caption(display("Fixed analysis-clock hours: Day 07:00–19:59; Night 20:00–06:59."))
        data=select_wind_rose_period(df,month=month,period=period)
        if data.empty:
            st.info(tr("nv.audit.empty_period",locale=locale))
            return
        from epw_climate_analyzer.i18n.wind import rose_period
        shown_period=rose_period("Annual" if month is None else next(name for name,number in MONTHS.items() if number==month),period,locale)
        admitted=nv_valid_mask(df,mask,wind_filter).reindex(data.index)
        radial=("Eligible hours" if view=="Strict-screen eligible hours" else
                st.selectbox(local_nv.extended_label("Radial quantity",locale),["Hours","Percentage"],key="nv_directional_radial",format_func=lambda v:local_nv.extended_label(v,locale)))
        if view in ("Directional suitability mean","Strict-screen eligible hours"):
            table=directional_table(data,radial=radial,colour="Natural ventilation suitability",nv_mask=admitted)
            title=("Directionally classified strict-screen eligible hours" if view=="Strict-screen eligible hours"
                   else "Directional natural ventilation suitability mean")
            render_plot(*local_nv.directional_display(directional_figure(table,radial,"Natural ventilation suitability",title),table,locale,radial=radial,quantity="Natural ventilation suitability",view=view,period=shown_period,classes=False))
        else:
            quantity="Natural ventilation suitability"
            title="Directional natural ventilation suitability"
            if view=="Wind during suitable hours":
                suitable=data.loc[admitted.eq(True)].copy()
                suitable.attrs.update(data.attrs)
                data=suitable
                quantity="Wind speed"
                title="Mean wind during natural-ventilation-suitable hours"
            table=directional_class_table(data,radial=radial,quantity=quantity,nv_mask=admitted)
            if table.attrs["valid_hours"]<=0:
                st.info(display("No coincident non-calm wind observations support the selected quantities."))
                return
            render_plot(*local_nv.directional_display(directional_class_figure(table,title),table,locale,radial=radial,quantity=quantity,view=view,period=shown_period,classes=True))
        st.caption(local_nv.ext("direction_method",locale))
    elif chart_group == "Heat map":
        row_group = st.radio(display("Heat-map aggregation"), ["Day", "Week", "Month"], horizontal=True,key="r223_nv_heat_period",format_func=display)
        compare_options = ["Hour of day"] if time_basis(df_nv) == CHRONOLOGICAL else ["Hour of day", "Year"]
        compare_across = st.radio(display("Compare across"), compare_options, horizontal=True,key="r223_nv_heat_compare",format_func=display)
        if time_basis(df_nv) == CHRONOLOGICAL and is_multiyear(df_nv):
            st.caption(tr("nv.audit.chronological",locale=locale))
        from epw_climate_analyzer.aggregations import heatmap_scope_statistics,heatmap_has_single_observation_cells
        single=heatmap_has_single_observation_cells(df_nv,row_group,compare_across)
        statistic_options=list(heatmap_scope_statistics(df_nv,"natural_ventilation_suitable",row_group,compare_across))
        if single:
            statistic=statistic_options[0]
            st.caption(tr("nv.audit.single_cell",locale=locale))
        else:
            statistic=st.selectbox(display("Statistic"),statistic_options,index=0,key="nv_heatmap_statistic",format_func=display)
        cell_label="Observed value" if single else statistic
        if compare_across == "Year":
            st.caption(tr("nv.audit.year_compare",locale=locale))
        fig = temporal_heatmap_chart(
            df_nv,
            "natural_ventilation_suitable",
            row_group.lower(),
            compare_across,
            statistic,
            f"Natural ventilation eligibility · {row_group.lower()} × {compare_across.lower()} · {cell_label}",
            "0/1",
        )
        if locale=="en":
            render_plot(fig,natural_ventilation_interpretation(df,mask,t_min_c=t_min,t_max_c=t_max,d_max_g_kg=d_max))
        else:
            render_plot(*local_nv.eligibility_display(fig,df,mask,locale,lo=t_min,hi=t_max,w=d_max,view="heatmap",period=row_group,comparison=compare_across,statistic=cell_label))
    elif chart_group == "Cumulative suitable hours":
        from epw_climate_analyzer.cumulative_resources import ventilation_profile
        fixed=dict(t_min_c=t_min,t_max_c=t_max,d_max_g_kg=d_max,wind_min_m_s=wind_min,wind_max_m_s=wind_max,
                   occupied_only=occupied_only,occupied_start_hour=occupied_start,occupied_end_hour=occupied_end,weekdays_only=weekdays_only)
        try:
            fig,note=ventilation_profile(df,fixed=fixed)
            render_plot(fig,note) if locale=="en" else render_plot(*local_nv.cumulative_display(fig,df,mask,locale,lo=t_min,hi=t_max,w=d_max))
        except ValueError as exc:st.info(str(exc))
    elif chart_group == "Suitable hours by aggregation":
        aggregation = st.selectbox(display("Aggregation"), ["Monthly", "Weekly", "Daily", "Seasonal"], index=0,key="r223_nv_hours_aggregation",format_func=display)
        counts = threshold_count_by_period(df, mask, aggregation, label="suitable_hours")
        fig = threshold_bar_chart(counts, "Natural-ventilation suitable hours", "hours")
        if locale=="en":
            render_plot(fig,natural_ventilation_interpretation(df,mask,t_min_c=t_min,t_max_c=t_max,d_max_g_kg=d_max))
        else:
            render_plot(*local_nv.eligibility_display(fig,df,mask,locale,lo=t_min,hi=t_max,w=d_max,view="hours"))

    elif chart_group in ("Daily suitable-hours duration curve","Rejected reasons"):
        from epw_climate_analyzer.residual_findings import nv_special_figure
        style="Daily duration" if chart_group=="Daily suitable-hours duration curve" else "Rejected reasons"
        try:
            fig,note=nv_special_figure(df,style,mask=mask,t_min=t_min,t_max=t_max,w_max=d_max,wind_min=wind_min,wind_max=wind_max)
            render_plot(fig,note) if locale=="en" else render_plot(*local_nv.special_display(fig,locale,style))
        except ValueError as exc:st.info(str(exc))
    elif chart_group == "Psychrometric NV overlay":
        import os
        if os.environ.get("IGE_E2_PSYCH_TRACE_EVIDENCE")=="1":
            from epw_climate_analyzer.r143_scientific_parity import record_psych_inputs
            record_psych_inputs(st.session_state,df,pressure_pa)
        fig = psychrometric_chart(df, chart_type="T-d", pressure_pa=pressure_pa, show_rh_curves=True, show_comfort_zone=False)
        fig.add_shape(type="rect", x0=t_min, x1=t_max, y0=0, y1=d_max, line=dict(dash="dash",color=metric_color("natural_ventilation_suitable")), fillcolor="rgba(5,150,105,0.08)")
        if locale=="en":
            render_plot(fig,natural_ventilation_interpretation(df,mask,t_min_c=t_min,t_max_c=t_max,d_max_g_kg=d_max))
        else:
            render_plot(*local_nv.eligibility_display(fig,df,mask,locale,lo=t_min,hi=t_max,w=d_max,view="psych"))
    else:
        from epw_climate_analyzer.p3_ui import persistence_panel
        from epw_climate_analyzer.p3_comfort import numeric,T,full_daily_temperature
        view=st.selectbox(display("Chart type"),["Heat map","Nightly persistence","Threshold sensitivity"],key="p3_night_chart",format_func=display)
        hot=st.number_input(msg("night_hot"),value=26.,step=.5,key="p3_night_hot")
        cool=st.number_input(msg("night_cool"),value=20.,step=.5,key="p3_night_cool")
        night_mask = night_flushing_condition(df,day_hot_threshold_c=hot,night_max_c=cool)
        if view=="Threshold sensitivity":
            from epw_climate_analyzer.sensitivity_ui import panel
            panel(df,render_plot,["night","night_delta"],key="r221_night",references={"night":(hot,cool),"night_delta":(max(0.,hot-cool),cool)})
        elif view=="Nightly persistence":
            days=pd.DatetimeIndex(df.index).normalize()
            anchor=days.where(df.index.hour>6,days-pd.DateOffset(days=1))
            complete=full_daily_temperature(df).reindex(anchor).notna().to_numpy()
            known=numeric(df,T).notna()&complete&((df.index.hour>=22)|(df.index.hour<=6))
            persistence_panel(df,night_mask.astype(float).where(known),render_plot,night=True)
            st.caption(msg("night_clock"))
        else:
            df_nf = df.copy()
            df_nf["night_flushing_suitable"] = night_mask.astype(int)
            fig = heatmap_chart(df_nf, "night_flushing_suitable", "day", "Night-flushing potential", "0/1")
            from epw_climate_analyzer.passive_design_findings import night_flushing_interpretation
            if locale=="en":
                render_plot(fig,night_flushing_interpretation(df,night_mask,hot_day_c=hot,night_max_c=cool))
            else:
                render_plot(*local_nv.night_display(fig,df,night_mask,locale,hot=hot,cool=cool))


def render_hvac_passive(df: pd.DataFrame) -> None:
    """Render non-duplicated HVAC and passive-design decision-support charts."""
    st.header("HVAC operation and passive strategies")
    has_ghi = (
        "global_horizontal_radiation_wh_m2" in df.columns
        and pd.to_numeric(df["global_horizontal_radiation_wh_m2"], errors="coerce").notna().any()
    )
    if not has_ghi:
        st.caption(
            "No usable GHI is available in this climate interval; solar-shading strategies are available when the required horizontal irradiation series is present."
        )
    st.caption(
        "Humidity-control thresholds and enthalpy distributions are analysed on Humidity; heating/cooling degree metrics are analysed on Temperature. "
        "This page keeps only HVAC/passive-design views that add a distinct decision layer."
    )
    chart_group = st.selectbox(
        "Analysis type",
        [
            "Passive strategy summary",
            "Economizer availability",
            "Design-day candidates",
            "Ventilation load proxy",
            "Adaptive comfort",
            "Threshold sensitivity",
        ],
    )

    if chart_group == "Threshold sensitivity":
        from epw_climate_analyzer.sensitivity_ui import panel
        panel(df,render_plot,["neutral","economizer"],key="r221_passive")
    elif chart_group == "Passive strategy summary":
        view = st.radio(
            "View",
            ["Annual totals", "Monthly strategy matrix"],
            horizontal=True,
            key="passive_strategy_view",
        )
        if view == "Annual totals":
            chronological_multiyear = time_basis(df) == CHRONOLOGICAL and len(available_years(df)) > 1
            annual_summary = "Selected-period summary"
            if chronological_multiyear:
                annual_summary = st.radio(
                    "Annual summary",
                    ["By year", "Selected-period summary"],
                    index=0,
                    horizontal=True,
                    key="passive_strategy_annual_summary",
                    help=(
                        "By year keeps every real source year separate in Chronological mode. "
                        "Selected-period summary deliberately pools the currently filtered interval."
                    ),
                )

            if annual_summary == "By year":
                annual_frames = []
                for year in available_years(df):
                    year_frame = filter_year(df, int(year))
                    year_table = passive_strategy_table(year_frame).copy()
                    year_table.insert(0, "year", str(int(year)))
                    annual_frames.append(year_table)
                table = pd.concat(annual_frames, ignore_index=True)
                fig = px.bar(
                    table,
                    x="hours",
                    y="strategy",
                    color="year",
                    barmode="group",
                    orientation="h",
                    title="Passive and HVAC strategy hours by year",
                    labels={"year": "Year"},
                    color_discrete_map=climate_color_map(sorted(table["year"].astype(str).unique())),
                )
                st.caption(
                    "Chronological multi-year mode: annual strategy hours are separated by real source year. "
                    "No climatological folding or cross-year pooling is applied in this default view."
                )
            else:
                table = passive_strategy_table(df)
                fig = px.bar(
                    table,
                    x="hours",
                    y="strategy",
                    orientation="h",
                    title="Passive and HVAC strategy hours — selected period",
                )
                fig.update_traces(marker_color=[PASSIVE_STRATEGY_COLORS[name] for name in table["strategy"]])
                if chronological_multiyear:
                    st.caption(
                        "Selected-period summary intentionally pools all currently filtered chronological years. "
                        "Use By year for interannual comparison."
                    )

            fig.update_layout(template="plotly_white", xaxis_title="Hours", yaxis_title="Strategy")
            render_plot(fig,hvac_interpretation(df))
            st.dataframe(table, hide_index=True, use_container_width=True)
        else:
            from epw_climate_analyzer.residual_findings import passive_matrix_figure
            render_plot(*passive_matrix_figure(df))
    elif chart_group == "Economizer availability":
        from epw_climate_analyzer.hvac_findings import (
            economizer_stages,economizer_stages_figure,economizer_interpretation,
        )
        h_return = st.slider("Return-air enthalpy reference [kJ/kg]", 30.0, 80.0, 50.0, 1.0)
        mask = economizer_condition(df, return_air_enthalpy_kj_kg=h_return)
        chart = st.selectbox(
            "Chart type", ["Eligible hours by period","Climatic screening stages","Threshold sensitivity"],
            key="hvac_economizer_chart",
        )
        finding=economizer_interpretation(df,h_return=h_return)
        if chart=="Threshold sensitivity":
            from epw_climate_analyzer.sensitivity_ui import panel
            panel(df,render_plot,["economizer"],key="r221_economizer",references={"economizer":(24.,h_return)})
        elif chart=="Climatic screening stages":
            steps=economizer_stages(df,h_return=h_return)
            render_plot(economizer_stages_figure(steps),finding)
            st.dataframe(steps,hide_index=True,use_container_width=True)
        else:
            aggregation = st.selectbox(
                "Aggregation",
                ["Monthly", "Weekly", "Daily", "Seasonal"],
                index=0,key="economizer_aggregation",
            )
            counts = threshold_count_by_period(df, mask, aggregation, label="hours")
            fig = threshold_bar_chart(counts, "Air-side economizer availability", "hours")
            render_plot(fig,finding)
    elif chart_group == "Design-day candidates":
        view=st.selectbox(
            "View",["Daily ranking","Statistical design conditions and sequences"],
            key="p4_hvac_design",
        )
        if view=="Statistical design conditions and sequences":
            from epw_climate_analyzer.p4_ui import hvac_panel
            hvac_panel(df,render_plot)
            return
        from epw_climate_analyzer.hvac_findings import (
            candidate_day_table,candidate_day_figure,candidate_day_interpretation,
        )
        mode=st.radio(
            "Design-day ranking",
            ["Coldest days","Hottest days","Highest enthalpy days","Most humid days"],
            horizontal=True,
        )
        variable={
            "Coldest days":("dry_bulb_temperature_c","Air temperature","°C"),
            "Hottest days":("dry_bulb_temperature_c","Air temperature","°C"),
            "Highest enthalpy days":("moist_air_enthalpy_kj_kg","Moist-air enthalpy","kJ/kg"),
            "Most humid days":("humidity_ratio_g_kg","Humidity ratio","g/kg"),
        }
        column,quantity,unit=variable[mode]
        try:
            table=candidate_day_table(df,quantity=column,ranking=mode)
        except ValueError as exc:
            st.warning(str(exc))
            return
        if table.empty:
            st.info("No complete daily observations available for ranking.")
            return
        render_plot(
            candidate_day_figure(table,quantity=quantity,unit=unit,ranking=mode),
            candidate_day_interpretation(table,quantity=quantity,unit=unit,ranking=mode),
        )
        st.dataframe(table,use_container_width=True)
    elif chart_group == "Adaptive comfort":
        from epw_climate_analyzer.p3_ui import adaptive_panel
        adaptive_panel(df,render_plot)
    else:
        from epw_climate_analyzer.p3_ui import ventilation_load_panel
        ventilation_load_panel(df,render_plot)



def render_time_series_overlay(df: pd.DataFrame) -> None:
    """Render aligned variable-resolution series on one absolute time axis."""
    st.header("Time series and overlay")
    native_minutes = native_resolution_minutes(pd.DatetimeIndex(df.index))
    native_calendar = str(df.attrs.get("canonical_native_resolution", "")).strip().lower()
    options=["Time series overlay","Multivariate analysis"]+(["Critical event viewer"] if native_calendar!="monthly" else [])
    view=st.selectbox("Analysis type",options,key="p4_overlay_analysis")
    if view=="Multivariate analysis":
        from epw_climate_analyzer.p4_ui import multivariate_panel
        multivariate_panel(df,render_plot)
        return
    if view=="Critical event viewer":
        from epw_climate_analyzer.p4_ui import event_viewer
        event_viewer(df,render_plot)
        return
    if native_calendar == "monthly":
        st.caption(
            "Source resolution: calendar month. Choose whole published months and overlay up to six series. "
            "No sub-monthly timestamps are reconstructed or interpolated."
        )
    else:
        st.caption(
            f"Source resolution: {native_minutes} min. Choose an exact time window and overlay up to six series. "
            "Resolutions finer than the source are intentionally unavailable; no temporal interpolation is performed."
        )

    index = pd.DatetimeIndex(df.index).sort_values()
    if index.empty:
        st.info("No time-series records are available.")
        return

    default_start = pd.Timestamp(index.min())
    default_end = pd.Timestamp(index.max())

    if native_calendar == "monthly":
        month_options = list(dict.fromkeys(pd.Timestamp(value) for value in index))
        c1, c2 = st.columns(2)
        start = pd.Timestamp(c1.selectbox(
            "From month",
            month_options,
            index=0,
            format_func=lambda value: pd.Timestamp(value).strftime("%Y-%m"),
            key="overlay_start_month",
        ))
        selected_end = pd.Timestamp(c2.selectbox(
            "Through month",
            month_options,
            index=len(month_options) - 1,
            format_func=lambda value: pd.Timestamp(value).strftime("%Y-%m"),
            key="overlay_end_month",
        ))
        end = selected_end + pd.offsets.MonthBegin(1)
    else:
        date_min = default_start.date()
        date_max = default_end.date()
        step_seconds = max(60, int(native_minutes * 60))

        c1, c2, c3, c4 = st.columns(4)
        start_date = c1.date_input(
            "From date",
            value=default_start.date(),
            min_value=date_min,
            max_value=date_max,
            key="overlay_start_date",
        )
        start_time = c2.time_input(
            "From time",
            value=default_start.time(),
            step=step_seconds,
            key="overlay_start_time",
        )
        end_date = c3.date_input(
            "Through date",
            value=default_end.date(),
            min_value=date_min,
            max_value=date_max,
            key="overlay_end_date",
        )
        end_time = c4.time_input(
            "Through time",
            value=default_end.time(),
            step=step_seconds,
            key="overlay_end_time",
        )

        start = pd.Timestamp.combine(start_date, start_time)
        selected_end = pd.Timestamp.combine(end_date, end_time)
        if index.tz is not None:
            start = start.tz_localize(index.tz)
            selected_end = selected_end.tz_localize(index.tz)
        # "Through" denotes the selected source interval, so the internal viewport
        # ends at the following native interval boundary. This includes the selected
        # 23:00 EPW record without fabricating sub-hourly values.
        end = selected_end + pd.Timedelta(minutes=native_minutes)

    if selected_end < start:
        st.error("The end timestamp must not be earlier than the start timestamp.")
        return

    if start < pd.Timestamp(index.min()) or selected_end > pd.Timestamp(index.max()):
        st.error("The selected time range must stay inside the loaded source calendar.")
        return


    available_variables = [
        label
        for label, (column, _unit) in VARIABLES.items()
        if column in df.columns and pd.to_numeric(df[column], errors="coerce").notna().any()
    ]
    if not available_variables:
        st.info("No numeric climate variables are available for overlay.")
        return

    display=st.selectbox("Display mode",["Overlaid axes","Multi-panel meteogram"],key="overlay_display_mode")
    resolutions = available_resolution_labels(df)
    n_series = st.slider("Number of series", min_value=1, max_value=6, value=2, step=1)
    preferred = [
        "Dry-bulb temperature",
        "Global horizontal radiation",
        "Relative humidity",
        "Wind speed",
        "Dew-point temperature",
        "Station pressure",
    ]
    defaults = [item for item in preferred if item in available_variables]
    specs: list[OverlaySeries] = []

    st.markdown("#### Series")
    for i in range(n_series):
        col_variable, col_resolution = st.columns([3, 2])
        default_label = defaults[i] if i < len(defaults) else available_variables[min(i, len(available_variables) - 1)]
        variable_label = col_variable.selectbox(
            f"Series {i + 1} variable",
            available_variables,
            index=available_variables.index(default_label),
            key=f"overlay_variable_{i}",
        )
        default_resolution = "Native" if i == 0 else ("Daily" if "Daily" in resolutions else "Native")
        resolution = col_resolution.selectbox(
            f"Series {i + 1} resolution",
            resolutions,
            index=resolutions.index(default_resolution),
            key=f"overlay_resolution_{i}",
        )
        column, unit = VARIABLES[variable_label]
        style_labels = ["Solid", "Dashed", "Dotted", "Dash-dot"]
        style_to_dash = {"Solid": "solid", "Dashed": "dash", "Dotted": "dot", "Dash-dot": "dashdot"}
        with st.expander(f"Series {i + 1} style", expanded=False):
            style_col1, style_col2, style_col3, style_col4 = st.columns([1.25, 1.0, 1.0, 1.0])
            line_style = style_col1.selectbox(
                "Line style",
                style_labels,
                index=i % len(style_labels),
                key=f"overlay_line_style_{i}",
            )
            line_width = style_col2.slider(
                "Line width",
                min_value=0.5,
                max_value=6.0,
                value=2.0,
                step=0.5,
                key=f"overlay_line_width_{i}",
            )
            line_color = style_col3.color_picker(
                "Line color",
                value=metric_color(column),
                key=f"overlay_line_color_{i}",
            )
            line_opacity = style_col4.slider(
                "Opacity",
                min_value=0.2,
                max_value=1.0,
                value=1.0,
                step=0.05,
                key=f"overlay_line_opacity_{i}",
            )
        specs.append(
            OverlaySeries(
                variable_label,
                column,
                unit,
                resolution,
                color=line_color,
                dash=style_to_dash[line_style],
                width=float(line_width),
                opacity=float(line_opacity),
            )
        )

    try:
        families = validate_unit_families(specs) if display=="Overlaid axes" else []
    except ValueError as exc:
        st.error(str(exc) + " Remove a physical quantity or choose variables from the same unit family.")
        return

    raw_view = df.loc[(df.index >= start) & (df.index < end)].copy()
    st.session_state["_active_filtered_export_df"] = raw_view
    if raw_view.empty:
        st.warning("The selected interval contains no source records.")
        return


    try:
        if display=="Multi-panel meteogram":
            from epw_climate_analyzer.timeseries import build_meteogram_figure
            fig,tables=build_meteogram_figure(df,specs,start,end)
        else:
            fig, tables = build_overlay_figure(df, specs, start, end, title="Climate time-series overlay")
    except (ValueError, KeyError) as exc:
        st.error(f"The requested overlay could not be constructed: {exc}")
        return

    st.caption(
        "All series share the same absolute X-axis. Aggregated series use calendar-aligned complete bins before the "
        "selected viewport is applied. Extensive interval quantities are summed, state/intensive quantities are averaged, "
        "and wind direction uses a circular mean."
    )
    if len(families) == 2:
        st.caption("Two physical unit families are shown on separate left and right Y-axes.")
    render_plot(
        fig,
        "The overlay preserves one common time axis for every series. Different temporal resolutions are displayed without "
        "upsampling or interpolation; complete aggregation bins retain their physical meaning even when only part of a bin "
        "falls inside the visible range.",
    )


def render_data_quality(epw, df: pd.DataFrame, issues: list[object]) -> None:
    """Render data-quality diagnostics and EPW metadata."""
    st.header("Data quality and EPW diagnostics")
    st.subheader("EPW location header")
    st.dataframe(pd.DataFrame(location_summary(epw.location).items(), columns=["Field", "Value"]), hide_index=True, use_container_width=True)

    st.subheader("Diagnostics")
    rows = [{"field": i.field, "issue": i.issue, "count": i.count, "severity": i.severity} for i in issues]
    if rows:
        issue_df = pd.DataFrame(rows)
        st.dataframe(issue_df, hide_index=True, use_container_width=True)
        fig = px.bar(issue_df, x="field", y="count", color="severity", title="Data-quality issue counts")
        fig.update_layout(template="plotly_white", xaxis_title="Field", yaxis_title="Count")
        render_plot(fig,data_quality_interpretation(len(rows), int((issue_df["severity"] == "error").sum())))
    else:
        render_interpretation(data_quality_interpretation(0, 0))

    st.subheader("Missing values by field")
    missing = df.isna().sum().reset_index()
    missing.columns = ["field", "missing_count"]
    missing = missing[missing["missing_count"] > 0].sort_values("missing_count", ascending=False)
    st.dataframe(missing, hide_index=True, use_container_width=True)

    st.subheader("Header lines")
    for line in epw.header_lines:
        st.code(line)


def render_canonical_data_quality(dataset, df: pd.DataFrame) -> None:
    """Render diagnostics/provenance for a provider-neutral historical dataset."""
    from epw_climate_analyzer.historical_capabilities import historical_coverage_summary, historical_variable_coverage

    st.header("Data quality and source metadata")
    location = dataset.location
    st.subheader("Station")
    st.dataframe(
        pd.DataFrame(
            {
                "Field": ["Station", "Station ID", "Region", "Country", "Latitude", "Longitude", "Elevation"],
                "Value": [
                    location.city, location.station_id, location.state, location.country,
                    location.latitude, location.longitude, location.elevation_m,
                ],
            }
        ),
        hide_index=True,
        use_container_width=True,
    )
    st.subheader("Temporal/source contract")
    source_interval = float(dataset.temporal.native_interval_minutes)
    analysis_interval = float(df.attrs.get("canonical_analysis_interval_minutes", 60.0))
    st.dataframe(
        pd.DataFrame(
            {
                "Field": [
                    "Provider", "Dataset", "Calendar mode", "Source cadence", "Canonical analysis cadence",
                    "Timezone", "First source timestamp", "Last source timestamp", "Source records in loaded interval",
                ],
                "Value": [
                    dataset.provenance.provider, dataset.provenance.dataset, dataset.temporal.calendar_mode,
                    f"{source_interval:g} min", f"{analysis_interval:g} min", dataset.temporal.timezone_name,
                    str(dataset.start), str(dataset.end), len(df),
                ],
            }
        ),
        hide_index=True,
        use_container_width=True,
    )
    st.caption(
        "This page is calculated from the complete loaded provider-native source interval. Ordinary Climate Analyzer "
        "pages use the canonical hourly analysis series. The global analysis Data filter is intentionally not applied "
        "here, so user-selected months and hours define the period of the displayed data."
    )
    st.subheader("Native timeline coverage and gaps")
    coverage = historical_coverage_summary(df)
    coverage_table = pd.DataFrame(
        {
            "Metric": [
                "Timeline coverage", "Expected source records", "Observed timestamps", "Missing source intervals",
                "Gap segments", "Longest missing gap", "Observed duration", "Expected duration",
            ],
            "Value": [
                f"{float(coverage['timeline_coverage_pct']):.2f}%",
                f"{int(coverage['expected_records']):,}",
                f"{int(coverage['observed_records']):,}",
                f"{int(coverage['missing_timestamp_intervals']):,}",
                f"{int(coverage['gap_count']):,}",
                f"{float(coverage['longest_missing_gap_minutes']):g} min",
                f"{float(coverage['observed_duration_hours']):,.2f} h",
                f"{float(coverage['expected_duration_hours']):,.2f} h",
            ],
        }
    )
    st.dataframe(coverage_table, hide_index=True, use_container_width=True)
    st.caption(
        "Coverage is measured against the requested source interval at the provider-native cadence. Missing source "
        "timestamps are not interpolated. Ordinary hourly analyses omit physically incomplete source hours."
    )

    per_variable = historical_variable_coverage(df, list(dataset.available_canonical_variables))
    if not per_variable.empty:
        per_variable["coverage_pct"] = per_variable["coverage_pct"].round(2)
        per_variable["observed_hours"] = per_variable["observed_hours"].round(2)
        st.subheader("Native per-variable measured coverage")
        st.dataframe(per_variable, hide_index=True, use_container_width=True)

    flag_columns = [column for column in df.columns if str(column).startswith("quality_flag__")]
    if flag_columns:
        flag_rows: list[dict[str, object]] = []
        for column in flag_columns:
            values = pd.to_numeric(df[column], errors="coerce")
            counts = values.value_counts(dropna=True).sort_index()
            code_summary = ", ".join(f"{float(code):g}: {int(count):,}" for code, count in counts.items())
            flag_rows.append(
                {
                    "Provider parameter": str(column).split("__", 1)[1],
                    "Flag records": int(values.notna().sum()),
                    "Missing flags": int(values.isna().sum()),
                    "Observed provider codes": code_summary or "none",
                }
            )
        st.subheader("Provider quality-flag diagnostics")
        st.dataframe(pd.DataFrame(flag_rows), hide_index=True, use_container_width=True)
        st.caption(
            "GeoSphere quality codes are retained verbatim at native source cadence. Climate Analyzer reports their observed distributions and shows the observed frequency of each native quality code."
        )

    st.subheader("Native missing values by measured field")
    missing = df[list(dataset.available_canonical_variables)].isna().sum().reset_index()
    missing.columns = ["field", "missing_count"]
    missing = missing[missing["missing_count"] > 0].sort_values("missing_count", ascending=False)
    if missing.empty:
        st.success("No missing values occur in the native measured variables in the loaded source interval.")
    else:
        st.dataframe(missing, hide_index=True, use_container_width=True)
    with st.expander("Provider provenance", expanded=False):
        st.write(dataset.provenance.source_name)
        st.code(dataset.provenance.source_reference)
        for note in dataset.provenance.notes:
            st.caption(note)


def render_historical_overview(
    dataset,
    df: pd.DataFrame,
    coverage_df: pd.DataFrame | None = None,
) -> None:
    """Render hourly climate metrics with unfiltered hourly coverage context."""
    from epw_climate_analyzer.historical_capabilities import (
        has_numeric_observations,
        historical_coverage_summary,
        historical_variable_coverage,
    )

    st.header("Hourly climate overview")
    st.caption(
        "This overview uses the canonical hourly analysis series derived from provider-native observations. "
        "Physically incomplete source hours are omitted and variable-local missing values remain missing; native-resolution "
        "coverage and gaps are reported on Data Quality."
    )
    quality_frame = coverage_df if coverage_df is not None else df
    coverage = historical_coverage_summary(quality_frame)
    st.caption(
        "Coverage indicators describe the complete loaded canonical hourly frame; climate metrics and charts below "
        "respect the active global Data filter."
    )
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Hourly timeline coverage", f"{float(coverage['timeline_coverage_pct']):.2f}%")
    m2.metric("Hourly analysis records", f"{int(coverage['observed_records']):,}")
    m3.metric("Missing analysis hours", f"{int(coverage['missing_timestamp_intervals']):,}")
    m4.metric("Longest analysis gap", f"{float(coverage['longest_missing_gap_minutes']):g} min")
    st.caption(
        f"Requested/covered timeline: {coverage['requested_start']} → {coverage['requested_end']} · "
        f"analysis cadence {float(coverage['native_interval_minutes']):g} min · "
        f"{int(coverage['gap_count'])} detected gap segment(s)."
    )

    reverse_labels = {column: label for label, (column, _unit) in VARIABLES.items()}
    requested_columns = [str(column) for column in dataset.available_canonical_variables]
    variable_coverage = historical_variable_coverage(quality_frame, requested_columns)
    if not variable_coverage.empty:
        variable_coverage.insert(0, "Measured variable", variable_coverage["variable"].map(lambda x: reverse_labels.get(str(x), str(x))))
        variable_coverage = variable_coverage.drop(columns=["variable"])
        variable_coverage["coverage_pct"] = variable_coverage["coverage_pct"].round(2)
        variable_coverage["observed_hours"] = variable_coverage["observed_hours"].round(2)
        st.subheader("Hourly-variable availability")
        st.dataframe(variable_coverage, hide_index=True, use_container_width=True)

    metric_values: list[tuple[str, str]] = []
    if has_numeric_observations(df, "dry_bulb_temperature_c"):
        temp = pd.to_numeric(df["dry_bulb_temperature_c"], errors="coerce")
        metric_values.extend([
            ("Hourly mean temperature", f"{temp.mean():.1f} °C"),
            ("Hourly minimum temperature", f"{temp.min():.1f} °C"),
            ("Hourly maximum temperature", f"{temp.max():.1f} °C"),
        ])
    if has_numeric_observations(df, "relative_humidity_pct"):
        rh = pd.to_numeric(df["relative_humidity_pct"], errors="coerce")
        metric_values.append(("Mean relative humidity", f"{rh.mean():.1f} %"))
    if has_numeric_observations(df, "wind_speed_m_s"):
        wind = pd.to_numeric(df["wind_speed_m_s"], errors="coerce")
        metric_values.append(("Mean wind speed", f"{wind.mean():.2f} m/s"))
    if has_numeric_observations(df, "global_horizontal_radiation_wh_m2"):
        ghi = pd.to_numeric(df["global_horizontal_radiation_wh_m2"], errors="coerce").clip(lower=0)
        metric_values.append(("Measured GHI total", f"{ghi.sum(min_count=1) / 1000.0:.1f} kWh/m²"))
    if metric_values:
        st.subheader("Quick measured-climate metrics")
        for start in range(0, len(metric_values), 4):
            cols = st.columns(min(4, len(metric_values) - start))
            for col, (label, value) in zip(cols, metric_values[start:start + 4]):
                col.metric(label, value)
    


def render_historical_wind(df: pd.DataFrame) -> None:
    """Backward-compatible entry point; canonical wind UI is source-neutral."""
    render_wind(df)


def render_ground_temperature_page(df: pd.DataFrame, *, source_label: str, native_df: pd.DataFrame | None = None) -> None:
    """Render calculated deep profiles and, when present, measured shallow soil temperatures."""
    from epw_climate_analyzer.ground_temperature import (
        animated_profile_figure,
        animated_profile_gif_bytes,
        damping_depth_m,
        fit_annual_harmonic,
        measured_monthly_ground,
        measured_vs_calculated_table,
        monthly_ground_profile,
        profile_figure,
        shared_temperature_range,
    )
    from epw_climate_analyzer.historical_capabilities import has_numeric_observations

    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.temperature_specific import GROUND_MODES,option,ground_figure,animated_ground_display
    from epw_climate_analyzer.i18n.formatting import format_number
    locale=get_locale(st.session_state)
    def msg(key,**values):return tr(key,locale=locale,**values)
    def number(value,decimals=2):return format_number(float(value),locale=locale,decimals=decimals)
    def draw(fig,title_key,note_key,**values):
        render_plot(ground_figure(fig,locale,title_key,title_values=values),msg(note_key))
    st.header(msg("temperature.analysis.ground"))
    measured_source = native_df if native_df is not None else df
    measured_all = measured_monthly_ground(measured_source)
    can_calculate = has_numeric_observations(df, "dry_bulb_temperature_c")
    if not can_calculate and measured_all.empty:
        st.info(msg("ground.no_observations"))
        return

    calculation_df = df
    calculation_measured_source = measured_source
    represented_years = available_years(df) if can_calculate else []
    if can_calculate and len(represented_years) > 1 and time_basis(df) == CHRONOLOGICAL:
        selected_year = st.selectbox(
            msg("ground.year"),
            represented_years,
            index=len(represented_years) - 1,
            key="ground_profile_year",
            help=msg("ground.year_help"),
        )
        calculation_df = filter_year(df, int(selected_year))
        measured_index = pd.DatetimeIndex(measured_source.index)
        calculation_measured_source = measured_source.loc[measured_index.year == int(selected_year)].copy()
        calculation_measured_source.attrs.update(measured_source.attrs)
        st.caption(msg("ground.chronological",year=str(int(selected_year))))
    elif can_calculate and len(represented_years) > 1 and time_basis(df) == CALENDAR_PROFILE:
        st.caption(msg("ground.calendar_profile"))
    elif can_calculate and represented_years:
        st.caption(msg("ground.single_year",year=str(int(represented_years[0]))))

    measured = measured_monthly_ground(calculation_measured_source) if can_calculate else measured_all

    profile = None
    harmonic = None
    conductivity = 2.0
    density = 2000.0
    heat_capacity = 1000.0
    max_depth = 15.0
    step = 0.25
    if can_calculate:
        with st.expander(msg("ground.soil"), expanded=False):
            st.caption(msg("ground.soil_help"))
            c1, c2, c3 = st.columns(3)
            conductivity = c1.number_input(msg("ground.conductivity"), min_value=0.1, max_value=10.0, value=2.0, step=0.1,key="r223_ground_conductivity")
            density = c2.number_input(msg("ground.density"), min_value=500.0, max_value=3500.0, value=2000.0, step=50.0,key="r223_ground_density")
            heat_capacity = c3.number_input(msg("ground.capacity"), min_value=300.0, max_value=3000.0, value=1000.0, step=50.0,key="r223_ground_capacity")
            d1, d2 = st.columns(2)
            max_depth = d1.number_input(msg("ground.max_depth"), min_value=1.0, max_value=50.0, value=15.0, step=1.0,key="r223_ground_max_depth")
            step = d2.selectbox(msg("ground.resolution"), [0.1, 0.25, 0.5, 1.0], index=1,key="r223_ground_resolution")
        try:
            harmonic = fit_annual_harmonic(pd.to_numeric(calculation_df["dry_bulb_temperature_c"], errors="coerce"))
            depths = pd.Series(range(int(round(float(max_depth) / float(step))) + 1), dtype=float).to_numpy() * float(step)
            profile = monthly_ground_profile(harmonic, depths, float(conductivity), float(density), float(heat_capacity))
        except Exception as exc:
            st.warning(msg("ground.unavailable",reason=str(exc)))

    modes: list[str] = []
    if profile is not None:
        modes.extend(["Monthly profiles vs depth", "Animated monthly profile", "Looping GIF", "Temperature through year at selected depth", "Depth–time heatmap"])
    if not measured.empty:
        modes.append("Measured shallow ground temperature")
    if profile is not None and not measured.empty:
        modes.append("Measured vs calculated")
    if not modes:
        st.info(msg("ground.none"))
        return
    mode = st.selectbox(msg("common.analysis_type"), modes, key="ground_temperature_analysis",format_func=lambda v:option(v,GROUND_MODES,locale))

    if profile is not None and harmonic is not None:
        st.caption(msg("ground.harmonic",mean=number(harmonic.mean_c),amplitude=number(harmonic.amplitude_c),depth=number(damping_depth_m(float(conductivity),float(density),float(heat_capacity)))))
    if not measured.empty:
        st.caption(msg("ground.measured_source",source=source_label))

    if mode == "Monthly profiles vs depth":
        draw(profile_figure(profile, measured if not measured.empty else None),"ground.title_profiles","ground.note_profiles")
    elif mode == "Depth–time heatmap":
        from epw_climate_analyzer.extended_visualization import ground_depth_heatmap
        draw(ground_depth_heatmap(profile, source_frames=(df, measured_source), temperature_thresholds=tuple(st.session_state.get("_p6_temperature_thresholds",(18.,26.)))),"ground.title_heatmap","ground.note_heatmap")
    elif mode == "Animated monthly profile":
        render_plot(animated_ground_display(animated_profile_figure(profile, measured if not measured.empty else None),locale),msg("ground.animation_note"))
    elif mode == "Looping GIF":
        gif_speed = st.slider(msg("ground.frame_duration"), 300, 1500, 700, 100, key="ground_gif_duration")
        from epw_climate_analyzer.chart_presentation import settings_from_state
        gif_bytes = animated_profile_gif_bytes(
            profile, measured if not measured.empty else None, duration_ms=int(gif_speed),
            transparent=settings_from_state(st.session_state).transparent,locale=locale,
        )
        st.image(gif_bytes, caption=msg("ground.gif_caption"))
        st.download_button(
            msg("ground.gif_download"),
            data=gif_bytes,
            file_name="ground_temperature_monthly_loop.gif",
            mime="image/gif",
            key="ground_temperature_gif_download",
        )
        st.caption(msg("ground.gif_note"))
    elif mode == "Temperature through year at selected depth":
        depth = st.slider(msg("ground.depth"), 0.0, float(max_depth), min(2.0, float(max_depth)), float(step),key="r223_ground_depth")
        values = {month: float(pd.Series(profile[month].to_numpy(), index=profile.index).reindex(profile.index.union([depth])).interpolate(method="index").loc[depth]) for month in profile.columns}
        series = pd.DataFrame({"month": list(values), "temperature_c": list(values.values())})
        fig = px.line(series, x="month", y="temperature_c", markers=True, title=f"Calculated ground temperature at {depth:g} m",color_discrete_sequence=[metric_color("ground_temperature_0_10m_c")])
        temperature_range = shared_temperature_range(profile, measured if not measured.empty else None)
        fig.update_layout(
            template="plotly_white",
            xaxis_title="Month",
            yaxis_title="Ground temperature [°C]",
            height=520,
        )
        fig.update_yaxes(range=list(temperature_range))
        draw(fig,"ground.title_depth","ground.note_depth",depth=number(depth,2))
    elif mode == "Measured shallow ground temperature":
        plot = measured.copy()
        plot["month"] = plot["month_index"].map({v: k for k, v in MONTHS.items()})
        plot["depth"] = plot["depth_m"].map(lambda v: f"{v:.2f} m")
        fig = px.line(plot, x="month", y="temperature_c", color="depth", markers=True, title="Measured shallow ground temperature")
        fig.update_layout(template="plotly_white", xaxis_title="Month", yaxis_title="Ground temperature [°C]", legend_title="Sensor depth")
        draw(fig,"ground.mode.measured","ground.note_measured")
    else:
        comparison = measured_vs_calculated_table(profile, measured)
        comparison["error_c"] = comparison["error_c"].round(2)
        display_columns=(None if locale=="en" else {"month":msg("explorer.month"),"depth_m":msg("ground.depth"),"observed_c":msg("ground.axis_observed"),"calculated_c":msg("ground.axis_calculated"),"error_c":msg("ground.error")})
        st.dataframe(comparison[["month", "depth_m", "observed_c", "calculated_c", "error_c"]], hide_index=True, use_container_width=True,column_config=display_columns)
        mae = float(comparison["error_c"].abs().mean()) if not comparison.empty else float("nan")
        st.metric(msg("ground.mae"), (f"{mae:.2f} K" if locale=="en" or not pd.notna(mae) else number(mae)+" K"))
        fig = px.scatter(comparison, x="observed_c", y="calculated_c", color="depth_m", hover_data=["month"], title="Calculated vs measured ground temperature")
        if not comparison.empty:
            lo = float(min(comparison["observed_c"].min(), comparison["calculated_c"].min()))
            hi = float(max(comparison["observed_c"].max(), comparison["calculated_c"].max()))
            fig.add_shape(type="line", x0=lo, y0=lo, x1=hi, y1=hi, line={"dash": "dash"})
        fig.update_layout(template="plotly_white", xaxis_title="Observed [°C]", yaxis_title="Calculated [°C]")
        draw(fig,"ground.title_compare","ground.note_compare")

def render_historical_solar(df: pd.DataFrame) -> None:
    """Render measured horizontal solar analyses without fabricating DNI."""
    from epw_climate_analyzer.historical_capabilities import has_numeric_observations, horizontal_irradiance_frame

    st.header("Measured horizontal solar radiation")
    solar = horizontal_irradiance_frame(df)
    specs: list[tuple[str, str, str]] = []
    if has_numeric_observations(df, "global_horizontal_radiation_wh_m2"):
        specs.append(("Global horizontal irradiance", "global_horizontal_irradiance_w_m2", "global_horizontal_radiation_wh_m2"))
    if has_numeric_observations(df, "diffuse_horizontal_radiation_wh_m2"):
        specs.append(("Diffuse horizontal irradiance", "diffuse_horizontal_irradiance_w_m2", "diffuse_horizontal_radiation_wh_m2"))
    if not specs:
        st.info("No measured horizontal radiation observations are available in the selected interval.")
        return

    st.caption(
        "GeoSphere cglo/chim originate as measured 10-minute mean horizontal irradiances. The adapter first stores "
        "interval irradiation [Wh/m²], and the canonical hourly layer sums those interval energies without changing the "
        "energy total. This page converts the hourly Wh/m² value to hourly mean irradiance [W/m²]. DNI and plane-of-array "
        "routes remain intentionally unavailable in measured historical mode."
    )
    options: list[str] = ["Horizontal irradiance explorer", "Monthly radiation", "Radiation totals"]
    if "solar_geometry_site" in df.attrs:
        options.append("Sun path")
    from epw_climate_analyzer.sky_distribution import available_quantities
    if available_quantities(df):
        options.append("Sky radiation distribution")
    has_ghi = any(source == "global_horizontal_radiation_wh_m2" for _, _, source in specs)
    has_temperature = has_numeric_observations(df, "dry_bulb_temperature_c")
    if has_ghi and has_temperature:
        options.extend(["Cooling-risk solar hours", "Reference solar protection screening", "Temperature vs GHI"])
    chart_group = st.selectbox("Analysis type", options, key="historical_solar_analysis")

    if chart_group == "Horizontal irradiance explorer":
        from epw_climate_analyzer.surface_radiation_views import with_diffuse_fraction,FRACTION
        fraction=with_diffuse_fraction(df)
        labels = [label for label, _, _ in specs]
        if FRACTION in fraction and fraction[FRACTION].notna().any():
            labels.append("Diffuse radiation fraction")
        selected = st.selectbox("Variable", labels, key="historical_solar_variable")
        if selected=="Diffuse radiation fraction":
            render_generic_variable_page(fraction,[selected],selected,"Solar diffuse fraction",None,fixed_variable_label=selected)
            return
        column = next(column for label, column, _ in specs if label == selected)
        from epw_climate_analyzer.extended_visualization import compatible_types, probability_figure
        chart_type = st.selectbox("Chart type", ["Profile", "Duration curve", "Month-hour heat map", "Histogram"]+compatible_types(solar,column), key="historical_solar_chart")
        if chart_type in ("Typical daily profile","Monthly occurrence classes","Ridgeline plot"):
            render_extended_variable_chart(solar,column,"W/m²",chart_type,key_prefix="historical_irradiance")
            return
        if chart_type == "Profile":
            fig=render_profile_controls(solar,column,"W/m²",selected,"historical_solar",default="Hourly")
        elif chart_type == "Duration curve":
            axis_representation=st.selectbox("Axis representation",["Physical hours","Probability [%]"],key="historical_solar_duration_axis")
            fig=probability_figure(solar,column,"W/m²") if axis_representation=="Probability [%]" else duration_chart(solar, column, f"{selected} duration curve", "W/m²", ascending=False)
        elif chart_type == "Month-hour heat map":
            fig = month_hour_heatmap(solar, column, f"{selected} month-hour heat map", "W/m²")
        else:
            bins = st.slider("Histogram bins", 10, 120, 40, key="historical_solar_bins")
            fig = histogram_chart(solar, column, f"{selected} histogram", "W/m²", bins=bins)
        render_plot(
            fig,
            "Values are canonical hourly mean horizontal irradiance derived from measured source intervals. Duration/frequency views use physical hours, not record counts."
        )
    elif chart_group == "Sun path":
        render_sun_path(df)
    elif chart_group == "Sky radiation distribution":
        render_sky_radiation_distribution(df)
    elif chart_group == "Monthly radiation":
        render_monthly_radiation(df, allow_surface=False)
    elif chart_group == "Radiation totals":
        from epw_climate_analyzer.p3_ui import extensive_total_panel
        extensive_total_panel(df,render_plot,columns=tuple(source for _,_,source in specs))
    elif chart_group == "Reference solar protection screening":
        from epw_climate_analyzer.p3_ui import reference_eligibility_panel
        reference_eligibility_panel(df,render_plot,names=("shade",))
    elif chart_group == "Cooling-risk solar hours":
        t_threshold = st.slider("Temperature threshold [°C]", 15.0, 35.0, 24.0, 0.5, key="historical_solar_t_threshold")
        ghi_threshold = st.slider("Mean GHI threshold [W/m²]", 50.0, 1000.0, 300.0, 25.0, key="historical_solar_ghi_threshold")
        aggregation = st.selectbox("Aggregation", ["Monthly", "Weekly", "Daily", "Seasonal"], index=0, key="historical_solar_threshold_aggregation")
        condition = (solar["dry_bulb_temperature_c"] > t_threshold) & (solar["global_horizontal_irradiance_w_m2"] > ghi_threshold)
        counts = threshold_count_by_period(solar, condition, aggregation, label="hours")
        fig = threshold_bar_chart(counts, "Measured cooling-risk solar hours")
        render_plot(
            fig,
            "Hours combine canonical hourly outdoor temperature with canonical hourly mean global horizontal irradiance. Incomplete source hours do not contribute duration."
        )
    else:
        fig = scatter_chart(
            solar,
            "dry_bulb_temperature_c",
            "global_horizontal_irradiance_w_m2",
            "month_index",
            "Outdoor temperature vs measured global horizontal irradiance",
            "Dry-bulb temperature [°C]",
            "GHI [W/m²]",
        )
        render_plot(fig, "Each point combines coincident canonical hourly temperature and global horizontal irradiance at the analysis timestamp.")


def render_canonical_climate_analysis(dataset) -> None:
    """Run existing source-agnostic analyses on a real historical canonical dataset."""
    from epw_climate_analyzer.historical_capabilities import available_historical_pages, has_numeric_observations

    historical_pages = available_historical_pages(dataset.data)
    if NAVIGATION_KEY not in st.session_state or st.session_state[NAVIGATION_KEY] not in historical_pages:
        preferred = "Overview" if "Overview" in historical_pages else "Time Series and Overlay"
        st.session_state[NAVIGATION_KEY] = preferred

    page = _sidebar_layout.render_navigation(st,historical_pages,globals().get("_r219_nav_area"))
    if page == "Climate File Source":
        render_climate_file_source()
        return

    pressure_mode,custom_pressure=_sidebar_layout.pressure_selection(st,page,[
                "Measured station pressure with fallback median",
                "Normal pressure: 101325 Pa",
                "Altitude-derived standard atmosphere pressure",
                "Custom constant pressure",
            ],source="historical",default=0,help=(
                "Default: normalize measured GeoSphere station pressure to the canonical hourly analysis cadence. "
                "The measured-pressure median is used only as a fallback where an hourly pressure value is unavailable."
            ))

    can_derive_psychrometrics = (
        has_numeric_observations(dataset.data, "dry_bulb_temperature_c")
        and has_numeric_observations(dataset.data, "relative_humidity_pct")
    )
    include_psychrometrics = can_derive_psychrometrics and page in {
        "Overview",
        "Report",
        "Outdoor Thermal Comfort",
        "Temperature",
        "Humidity and Psychrometrics",
        "Wind and Ventilation",
        "Time Series and Overlay",
        "Climate Anomalies",
        "Natural Ventilation",
        "HVAC and Passive Design",
    }
    _ensure_analysis_dependencies(include_solar=(page in ("Overview","Shading analysis","Outdoor Thermal Comfort","Report")), include_comparison=False)
    source_pressure = dataset.data.get("atmospheric_station_pressure_pa")
    valid_pressure = pd.to_numeric(source_pressure, errors="coerce").dropna() if source_pressure is not None else pd.Series(dtype=float)
    measured_median = (
        float(valid_pressure.median())
        if not valid_pressure.empty
        else pressure_from_altitude_m(float(dataset.location.elevation_m or 0.0))
    )
    if pressure_mode == "Measured station pressure with fallback median":
        fallback_pressure = measured_median
        pressure_override = None
    elif pressure_mode == "Normal pressure: 101325 Pa":
        fallback_pressure = DEFAULT_PRESSURE_PA
        pressure_override = DEFAULT_PRESSURE_PA
    elif pressure_mode == "Altitude-derived standard atmosphere pressure":
        fallback_pressure = pressure_from_altitude_m(float(dataset.location.elevation_m or 0.0))
        pressure_override = fallback_pressure
    else:
        fallback_pressure = float(custom_pressure or DEFAULT_PRESSURE_PA)
        pressure_override = fallback_pressure

    from epw_climate_analyzer.historical import (
        prepare_historical_analysis_frame,
        prepare_historical_native_diagnostic_frame,
    )
    try:
        if page == "Data Quality":
            full_df = prepare_historical_native_diagnostic_frame(dataset)
        else:
            full_df = prepare_historical_analysis_frame(
                dataset,
                include_psychrometrics=include_psychrometrics,
                include_solar=(page in ("Overview","Shading analysis","Outdoor Thermal Comfort","Report")),
                fallback_pressure_pa=fallback_pressure,
                pressure_override_pa=pressure_override,
            )
    except Exception as exc:
        st.error(f"Historical climate data could not be prepared for this analysis: {exc}")
        return

    active_pressure = fallback_pressure if pressure_mode != "Measured station pressure with fallback median" else measured_median
    if page == "Data Quality":
        # Source-quality diagnostics must not interpret intentionally excluded
        # months/hours as missing provider observations. Audit the complete
        # loaded native interval; the global Data filter belongs to analysis.
        filtered_df = full_df
        st.session_state["_active_filtered_export_df"] = full_df
    else:
        if page=="HVAC and Passive Design":
            from epw_climate_analyzer.p3_comfort import attach_adaptive
            full_df=attach_adaptive(full_df)
        filtered_df = sidebar_filters(full_df)
    if filtered_df.empty and page!="Report":
        st.warning("The current filters remove all data. Adjust the date, month or hour filter.")
        return

    source_interval = float(dataset.temporal.native_interval_minutes)
    analysis_interval = float(full_df.attrs.get("canonical_analysis_interval_minutes", 60.0))
    frame_role = str(full_df.attrs.get("canonical_frame_role", "hourly-analysis"))
    climate_area=globals().get("_r219_climate_area",st.sidebar)
    climate_area.write(f"**{dataset.location.city}, {dataset.location.country}**")
    if frame_role == "native-diagnostics":
        climate_area.caption(f"GeoSphere Austria · native source diagnostics · {source_interval:g} min")
        if page=="Data Quality":st.caption(f"Source rows loaded: {len(filtered_df):,}")
    else:
        climate_area.caption(
            f"GeoSphere Austria · source {source_interval:g} min → canonical analysis {analysis_interval:g} min"
        )
        if page=="Data Quality":st.caption(f"Hourly analysis rows: {len(filtered_df):,}")
    if page=="Data Quality":
        with st.expander("Data provenance", expanded=False):
            st.caption(dataset.provenance.dataset)
            st.caption(f"Source cadence: {source_interval:g} min")
            st.caption(f"Canonical analysis cadence: {analysis_interval:g} min")
            st.caption(f"Active frame: {'native source diagnostics' if frame_role == 'native-diagnostics' else 'canonical hourly analysis'}")
            st.caption(f"Calendar: real historical UTC · {dataset.temporal.calendar_mode}")
            if pressure_mode == "Measured station pressure with fallback median":
                st.caption(f"Pressure: measured station values; fallback median {active_pressure:,.0f} Pa")
            else:
                st.caption(f"Calculation pressure: {active_pressure:,.0f} Pa")

    from epw_climate_analyzer.p6_report import set_context
    set_context(st.session_state,page=page,source=dataset.display_name,location=f"{dataset.location.city}, {dataset.location.country}",df=filtered_df,extra={"pressure mode":pressure_mode,"custom pressure":custom_pressure},site=dataset.location,source_id=dataset.climate_id)
    if page == "Report":
        from epw_climate_analyzer.p6_report import render_report
        render_report(filtered_df,full_df)
        return
    if page == "Overview":
        from epw_climate_analyzer.p6_dashboard import select_overview
        if not select_overview(filtered_df,render_plot,location=f"{dataset.location.city}, {dataset.location.country}",source=dataset.display_name,reference_df=full_df):
            render_historical_overview(dataset, filtered_df, full_df)
    elif page == "Temperature":
        st.caption("Threshold conditions are evaluated on the canonical hourly analysis series. Physically incomplete source hours are absent and contribute no duration.")
        native_ground_df = apply_active_global_filter(prepare_historical_native_diagnostic_frame(dataset))
        render_temperature(
            filtered_df,
            ground_source_label="GeoSphere measured",
            ground_native_df=native_ground_df,
        )
    elif page == "Humidity and Psychrometrics":
        st.caption("Moisture-threshold hours are evaluated on the canonical hourly analysis series. Physically incomplete source hours are absent and contribute no duration.")
        render_humidity(filtered_df, pressure_pa=active_pressure)
    elif page == "Solar and Radiation":
        render_historical_solar(filtered_df)
    elif page == "Shading analysis":
        render_shading_design(filtered_df)
    elif page == "Outdoor Thermal Comfort":
        render_outdoor_comfort(filtered_df)
    elif page == "Sky and Daylight":
        render_sky_daylight(filtered_df, latitude=float(dataset.location.latitude))
    elif page == "Wind and Ventilation":
        render_wind(filtered_df)
    elif page == "Natural Ventilation":
        st.caption(
            "GeoSphere natural-ventilation suitability uses canonical hourly T/RH-derived psychrometrics and, when available, measured hourly wind speed. "
            "No EPW-only field is required for this route."
        )
        render_natural_ventilation(filtered_df, pressure_pa=active_pressure,reference_df=full_df)
    elif page == "HVAC and Passive Design":
        st.caption(
            "Historical HVAC/passive-design indicators use canonical hourly temperature and psychrometrics. "
            "Solar-shading indicators are included only when measured GHI exists in the selected GeoSphere interval."
        )
        render_hvac_passive(filtered_df)
    elif page == "Precipitation and Snow":
        native_precipitation_df = apply_active_global_filter(prepare_historical_native_diagnostic_frame(dataset))
        st.caption(
            "Dual-resolution semantics: conserved liquid-precipitation totals and measured duration use the canonical hourly analysis frame; "
            "source-record occurrence, true native-interval precipitation extremes and snow-state duration/season indices use provider-native observations under the same global Data filter."
        )
        render_precipitation(filtered_df, native_df=native_precipitation_df)
    elif page == "Time Series and Overlay":
        render_time_series_overlay(filtered_df)
    elif page == "Climate Anomalies":
        from epw_climate_analyzer.anomaly_ui import panel
        panel(st,filtered_df,full_df,render_plot)
    else:
        render_canonical_data_quality(dataset, filtered_df)


def render_generated_climate_analysis(dataset) -> None:
    """Use the application's established chart panels and source-aware states."""
    from epw_climate_analyzer.engine_application import EngineProduct
    from epw_climate_analyzer.engine_ui import PRODUCT_KEY, _scope, _downloads
    from epw_climate_analyzer.engine_display import prepare_engine_display_frame
    from epw_climate_analyzer.epw_parser import EpwFile, EpwLocation

    pages = [p for p in NAVIGATION_PAGES if p not in ("Compare Climates","Climate Anomalies")]
    if st.session_state.get(NAVIGATION_KEY) not in pages:
        st.session_state[NAVIGATION_KEY] = "Overview"
    page = _sidebar_layout.render_navigation(st,pages,globals().get("_r219_nav_area"))
    if page == "Climate File Source":
        st.session_state.setdefault("climate_source_mode", "Generate climate")
        render_climate_file_source()
        return
    product = st.session_state.get(PRODUCT_KEY)
    if not isinstance(product, EngineProduct) or product.dataset is not dataset:
        st.error("The selected year has no matching complete output package. Return to the climate source.")
        return
    _ensure_analysis_dependencies(include_solar=page in ("Overview", "Solar and Radiation", "Shading analysis", "Outdoor Thermal Comfort", "Report"), include_comparison=False)
    try:
        full = prepare_engine_display_frame(dataset, include_solar=page in ("Overview", "Solar and Radiation", "Shading analysis", "Outdoor Thermal Comfort", "Report"))
    except ValueError as exc:
        st.error(f"The generated source states cannot be analysed safely: {exc}")
        return
    if page=="HVAC and Passive Design":
        from epw_climate_analyzer.p3_comfort import attach_adaptive
        full=attach_adaptive(full)
    data = full if page == "Data Quality" else sidebar_filters(full)
    if data.empty and page!="Report":
        st.warning("The current filters remove all data.")
        return
    climate_area=globals().get("_r219_climate_area",st.sidebar)
    climate_area.write(dataset.display_name)
    climate_area.caption(f"{dataset.temporal.calendar_mode} · {dataset.temporal.timezone_name}")
    if page=="Data Quality":st.caption(f"Hourly records: {len(data):,}")
    with st.expander("Sources, definitions and qualification", expanded=False):
        _scope(st, product)
        st.caption("Hourly states are sampled at interval end; irradiation and precipitation cover the preceding interval. Unavailable fields remain missing.")
    st.caption("Research climate · independent local accuracy and production readiness are not qualified.")
    active_pressure = float(full["atmospheric_station_pressure_pa"].median())
    from epw_climate_analyzer.p6_report import set_context
    set_context(st.session_state,page=page,source=dataset.display_name,location=f"{dataset.location.city}, {dataset.location.country}",df=data,extra={"source type":"Generated research climate"},site=dataset.location,source_id=dataset.climate_id)
    if page == "Report":
        from epw_climate_analyzer.p6_report import render_report
        render_report(data,full)
        return
    if page == "Overview":
        loc = dataset.location
        offset = full.index[0].utcoffset().total_seconds()/3600
        epw = EpwFile(EpwLocation(loc.city, loc.state, loc.country, dataset.provenance.provider,
            loc.station_id, loc.latitude, loc.longitude, offset, loc.elevation_m), [], full, dataset.display_name)
        render_overview(epw, data, full, quality_issues(full))
        _downloads(st, product)
    elif page == "Temperature":
        render_temperature(data, ground_source_label="Calculated from the generated air-temperature pattern")
    elif page == "Humidity and Psychrometrics":
        st.caption(f"RH, guide curves, distribution bins and contour masks use {full.attrs['ige_display_water_curve']}. "
                   "Point humidity ratios keep their hourly pressure. Guides and RH-bin coordinates use the year's median pressure; the contour's physical envelope uses the lowest source pressure so valid hourly states are retained. Wet-bulb estimates and wet-bulb guides are unavailable for this source contract.")
        render_humidity(data, pressure_pa=active_pressure)
    elif page == "Solar and Radiation":
        render_solar(data)
    elif page == "Shading analysis":
        render_shading_design(data)
    elif page == "Outdoor Thermal Comfort":
        render_outdoor_comfort(data)
    elif page == "Wind and Ventilation":
        render_wind(data)
    elif page == "Sky and Daylight":
        render_sky_daylight(data, latitude=float(dataset.location.latitude))
    elif page == "Precipitation and Snow":
        render_precipitation(data)
    elif page == "Time Series and Overlay":
        render_time_series_overlay(data)
    elif page == "Natural Ventilation":
        render_natural_ventilation(data, pressure_pa=active_pressure)
    elif page == "HVAC and Passive Design":
        render_hvac_passive(data)
    else:
        st.header("Data quality and source metadata")
        st.dataframe({"Axis": list(product.report["quality"]), "Status": list(product.report["quality"].values())},
                     hide_index=True, width="stretch")
        with st.expander("Source definitions, geometry and calculation report", expanded=True):
            st.json(product.report)
        _downloads(st, product)


def main() -> None:
    """Run the Streamlit Climate Analyzer application."""
    import os
    if os.environ.get("IGE_R14_DEGREE_FRAGMENT")=="1":
        st.session_state["_r14_full_runs"]=st.session_state.get("_r14_full_runs",0)+1
    st.sidebar.caption("Building Energy Tools")
    st.sidebar.title(APP_NAME)
    from epw_climate_analyzer.i18n.ui import render_language_selector, ui_text
    render_language_selector(st)
    _sidebar_layout.render_nav_style(st)
    global _r219_nav_area, _r219_climate_area, _r219_filter_area, _r219_filter_panel
    _r219_climate_area=st.sidebar.container()
    _r219_nav_area=st.sidebar.container()
    from epw_climate_analyzer import session_reaper as reaper_runtime
    if getattr(reaper_runtime,"RUNTIME_RECOVERY_SCHEMA",None)!="MEM-PERF-R13-HF2":
        st.error("MEM-PERF R13 HF2: session shutdown module version mismatch; reload or restart once to activate the new policy.")
        st.stop()
    # Install disconnect handling before expensive scientific initialization.
    reaper_runtime.ensure_session_reaper()
    from epw_climate_analyzer.startup_runtime import ensure_initialized
    stages=ensure_initialized()
    deferred=[r["stage"] for r in stages if r["status"] not in ("ready","already loaded") and r["stage"] not in ("UTCI (conditional)","Folium")]
    failed=[row for row in stages if row.get("status")=="failed" and row.get("stage") not in ("UTCI (conditional)","Folium")]
    if failed:
        # Preserve full diagnostics in the server log; the public message
        # deliberately excludes import paths, configuration and secrets.
        import logging
        logging.getLogger(__name__).error("Core startup failed: %s",failed)
        st.error("The server could not initialize required calculation libraries. Please contact the application maintainer; technical details are recorded in the server log.")
        st.stop()
    if deferred:st.sidebar.warning("Core initialization incomplete · see Service & Diagnostics.")
    try:
        from epw_climate_analyzer import p6_report as report_runtime,session_memory as session_runtime
    except ImportError:
        import logging
        logging.getLogger(__name__).exception("Report runtime dependency import failed")
        st.error("A required report library could not be loaded. Please contact the application maintainer; technical details are recorded in the server log.")
        st.stop()
    from epw_climate_analyzer import session_reaper as reaper_runtime
    from epw_climate_analyzer import chart_presentation as presentation_runtime
    if getattr(presentation_runtime,"RUNTIME_PRESENTATION_SCHEMA",None)!="MEM-PERF-R11-TURNTABLE":
        st.error("Reboot the app once via Manage app to activate the updated 3D chart presentation.")
        st.stop()
    if (getattr(report_runtime,"RUNTIME_REPORT_SCHEMA",None)!="MEM-PERF-R7" or
        getattr(reaper_runtime,"RUNTIME_RECOVERY_SCHEMA",None)!="MEM-PERF-R13-HF2" or
        getattr(session_runtime,"RUNTIME_SESSION_SCHEMA",None)!="MEM-PERF-R7" or
        getattr(_runtime_memory,"RUNTIME_CHART_SCHEMA",None)!="MEM-PERF-R7"):
        st.error("MEM-PERF R12 changes session recovery ownership. Reboot the app once via Manage app.")
        st.stop()
    # Click callbacks have already consumed the previous displayed page.
    from epw_climate_analyzer.p6_report import CONTEXT_KEY,INTERPRETATION_KEY,render_report_status
    from epw_climate_analyzer.chart_lifecycle import release_page
    release_page(st.session_state)
    st.session_state.pop(CONTEXT_KEY,None)
    st.session_state.pop(INTERPRETATION_KEY,None)
    session_runtime.ensure_session_reaper()
    from epw_climate_analyzer.startup_runtime import profile_diagnostic,begin_phase,end_phase
    phase=begin_phase()
    try:
        # The navigation compatibility installer deliberately inspects its
        # direct caller's app globals. Never interpose a profiling frame.
        apply_queued_navigation(st.session_state)
    finally:
        end_phase(phase,"navigation and presentation controls",diagnostic=True)
    st.session_state["_mem_r2_chart_ordinal"]=0
    st.session_state["_plotly_element_counter"]=0
    from epw_climate_analyzer.memory_lifecycle import begin_rerun,render_service_memory,render_qualification_snapshot
    high_pressure=begin_rerun(st.session_state,st.session_state.get(NAVIGATION_KEY))
    _r219_filter_area=st.sidebar.container()
    _r219_filter_panel=None
    report_area=st.sidebar.container()
    service_area=st.sidebar.container()
    if high_pressure and not st.session_state.get(_sidebar_layout.SERVICE_KEY):
        service_area.warning("High memory pressure · see Service & Diagnostics.")
    if _sidebar_layout.render_service(st,service_area,render_service_memory):
        pages=st.session_state.get("_r219_available_pages")
        if pages:_sidebar_layout.render_navigation(st,pages,_r219_nav_area)
        _r219_climate_area.caption(ui_text(st.session_state, "service.active_climate"))
        return
    if os.environ.get("IGE_R14_BROWSER_QUALIFICATION")=="1":
        render_qualification_snapshot(st,service_area)
    profile_diagnostic("report sidebar status",render_report_status,st,report_area)
    if st.session_state.pop("_mem_r12_reset_notice",False):
        st.success(ui_text(st.session_state, "common.reset_notice"))
    active_file = get_active_climate_file()
    active_canonical = get_active_canonical_climate()

    if active_file is None and active_canonical is None:
        _r219_climate_area.caption(ui_text(st.session_state, "source.no_active"))
        profile_diagnostic("inactive climate source rendering",render_climate_file_source)
        return
    if st.session_state.get(NAVIGATION_KEY) not in ("Climate File Source","Data Quality"):
        _r219_filter_panel=_sidebar_layout.filter_panel(st,_r219_filter_area)
    if active_canonical is not None:
        from epw_climate_analyzer.engine_analysis import is_engine_dataset
        if is_engine_dataset(active_canonical):
            render_generated_climate_analysis(active_canonical)
            return
        render_canonical_climate_analysis(active_canonical)
        return

    if NAVIGATION_KEY not in st.session_state or st.session_state[NAVIGATION_KEY] not in NAVIGATION_PAGES:
        st.session_state[NAVIGATION_KEY] = "Overview"

    page = _sidebar_layout.render_navigation(st,NAVIGATION_PAGES,globals().get("_r219_nav_area"))

    if page == "Climate File Source":
        render_climate_file_source()
        return

    pressure_mode,custom_pressure=_sidebar_layout.pressure_selection(st,page,[
                "Normal pressure: 101325 Pa",
                "EPW station pressure with fallback median",
                "Altitude-derived standard atmosphere pressure",
                "Custom constant pressure",
            ],source="epw",default=1,help=(
                "Default: use the atmospheric station pressure stored in the EPW for each hourly record. "
                "The median valid EPW pressure is used only as a fallback when an EPW pressure value is missing or invalid."
            ))

    include_psychrometrics, include_solar = page_derivation_flags(page)
    _ensure_analysis_dependencies(
        include_solar=include_solar,
        include_comparison=(page == "Compare Climates"),
    )
    payload = active_file.payload
    from epw_climate_analyzer.epw_lifecycle import track, phase_start, phase_end
    epw_phase=phase_start()
    epw, full_df, issues = load_epw_from_bytes(
        active_file.name,
        payload,
        pressure_mode,
        custom_pressure,
        include_psychrometrics=include_psychrometrics,
        include_solar=include_solar,
    )

    phase_end(epw_phase,"EPW parse and derivation")
    track("EPW parsed object",epw)
    track("EPW analysis frame",full_df)

    if include_solar and "solar_geometry_site" not in full_df.attrs:
        # Older cached EPW frames can already contain valid solar positions but
        # predate the reference-geometry provenance. Bind their known EPW site
        # and fixed standard-time clock without recomputing the weather series.
        from epw_climate_analyzer.solar import localized_times, solar_geometry_context
        full_df.attrs["solar_geometry_site"] = solar_geometry_context(
            localized_times(full_df, epw.location), latitude=epw.location.latitude,
            longitude=epw.location.longitude, elevation_m=epw.location.elevation_m,
        )

    if pressure_mode == "Normal pressure: 101325 Pa":
        active_pressure = DEFAULT_PRESSURE_PA
    elif pressure_mode == "Altitude-derived standard atmosphere pressure":
        active_pressure = pressure_from_altitude_m(epw.location.elevation_m)
    elif pressure_mode == "Custom constant pressure":
        active_pressure = float(custom_pressure or DEFAULT_PRESSURE_PA)
    else:
        valid_pressure = full_df["atmospheric_station_pressure_pa"].dropna()
        active_pressure = (
            float(valid_pressure.median())
            if not valid_pressure.empty
            else pressure_from_altitude_m(float(epw.location.elevation_m or 0.0))
        )

    if page=="HVAC and Passive Design":
        from epw_climate_analyzer.p3_comfort import attach_adaptive
        full_df=attach_adaptive(full_df)
    filtered_df = sidebar_filters(full_df)
    if filtered_df.empty and page!="Report":
        st.warning("The current filters remove all data. Adjust the date, month or hour filter.")
        return

    climate_area=globals().get("_r219_climate_area",st.sidebar)
    climate_area.write(f"**{epw.location.city}, {epw.location.country}**")
    if page=="Data Quality":
        st.caption(f"Rows in current view: {len(filtered_df):,} of {len(full_df):,}")
        with st.expander("Data provenance", expanded=False):
            st.caption(f"Source file: {epw.name}")
            st.caption(active_file.source)
            if pressure_mode == "EPW station pressure with fallback median":
                st.caption(f"Pressure: hourly EPW station values; fallback median {active_pressure:,.0f} Pa")
            else:
                st.caption(f"Calculation pressure: {active_pressure:,.0f} Pa")

    from epw_climate_analyzer.p6_report import set_context
    import hashlib
    set_context(st.session_state,page=page,source=epw.name,location=f"{epw.location.city}, {epw.location.country}",
                df=filtered_df,extra={"pressure mode":pressure_mode,"custom pressure":custom_pressure,"guide pressure Pa":active_pressure},site=epw.location,
                source_id=hashlib.sha256(payload).hexdigest())
    if page == "Report":
        from epw_climate_analyzer.p6_report import render_report
        render_report(filtered_df,full_df)
        return
    if page == "Overview":
        render_overview(epw, filtered_df, full_df, issues)
    elif page == "Temperature":
        render_temperature(filtered_df, ground_source_label="EPW calculated")
    elif page == "Humidity and Psychrometrics":
        render_humidity(filtered_df, pressure_pa=active_pressure)
    elif page == "Solar and Radiation":
        render_solar(filtered_df)
    elif page == "Shading analysis":
        render_shading_design(filtered_df)
    elif page == "Outdoor Thermal Comfort":
        render_outdoor_comfort(filtered_df)
    elif page == "Wind and Ventilation":
        render_wind(filtered_df)
    elif page == "Sky and Daylight":
        render_sky_daylight(filtered_df, latitude=float(epw.location.latitude))
    elif page == "Precipitation and Snow":
        render_precipitation(filtered_df)
    elif page == "Time Series and Overlay":
        render_time_series_overlay(filtered_df)
    elif page == "Climate Anomalies":
        st.header("Climate anomalies")
        st.info("A typical-year EPW represents a reference weather year. Load a multi-year historical observation archive to calculate historical climate anomalies.")
    elif page == "Natural Ventilation":
        render_natural_ventilation(filtered_df, pressure_pa=active_pressure,reference_df=full_df)
    elif page == "HVAC and Passive Design":
        render_hvac_passive(filtered_df)
    elif page == "Compare Climates":
        render_compare_climates(active_file, pressure_mode, custom_pressure, active_pressure)
    else:
        render_data_quality(epw, filtered_df, issues)


def _execute_page():
    """Per-run UI shell and transient export cleanup; no request stored globally."""
    from epw_climate_analyzer.startup_runtime import begin_script,end_script
    _render_page_shell()
    token=begin_script(main)
    try:main()
    finally:
        st.session_state.pop("_active_filtered_export_df",None)
        end_script(token,st.session_state.get(NAVIGATION_KEY,"Climate File Source"))

if __name__ == "__main__":
    import os
    if os.environ.get("IGE_R143_PERSISTENT_APP")=="1":
        from epw_climate_analyzer.persistent_app_runtime import execute
        execute(__file__)
    else:
        _execute_page()

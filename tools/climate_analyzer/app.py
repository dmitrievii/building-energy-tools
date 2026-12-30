"""Streamlit browser app for interactive EPW climate analysis."""

from __future__ import annotations
from epw_climate_analyzer.i18n.provider import provider_text, provider_message
from epw_climate_analyzer.i18n.settings import setting_text, setting_message

from io import BytesIO
from typing import Callable
import html
from uuid import uuid4


import streamlit as st


def _safe_session_message(key, english):
    """Use the session language even on recovery paths, without weakening guards.

    If the localization module itself is stale or unavailable, the original
    recovery instruction must remain usable and the caller must still stop.
    """
    try:
        from epw_climate_analyzer.i18n import get_locale,tr
        return tr(key,locale=get_locale(st.session_state))
    except Exception:
        return english


from epw_climate_analyzer.measured_release_profile import configure as _configure_measured_release
try:
    _configure_measured_release(default=__name__=="__main__")
except ValueError as _release_error:
    st.error(str(_release_error))
    st.stop()

# A Cloud hot deploy may replace app.py and package source without restarting
# the Python worker. Check the loaded build identity before any new API import.
# Reloading shared modules piecemeal is unsafe: other sessions and persistent
# cache owners can retain old callable references. Require a clean process
# instead, without mutating shared runtime or initializing scientific stacks.
from epw_climate_analyzer.runtime_identity import RUNTIME_BUILD_ID, runtime_build_id
if RUNTIME_BUILD_ID != runtime_build_id():
    st.error(_safe_session_message("diagnostics.release_reboot","A new Climate Analyzer release is on disk, but this server is still running the previous build. Open Manage app → Reboot app once to activate the new release."))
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
    st.error(_safe_session_message("diagnostics.palette_reboot","The server retains an older Climate Analyzer colour module. Open Manage app → Reboot app once to load the current release."))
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
    st.error(_safe_session_message("diagnostics.ownership_r6","Runtime ownership upgrade (MEM-PERF R6): reboot the app once via Manage app to start a consistent process. Refreshing the browser does not restart the server."))
    st.stop()
if (getattr(_runtime_memory,"RUNTIME_INVENTORY_SCHEMA",None)!="MEM-PERF-R13-HF2" or
    getattr(_runtime_cache,"RUNTIME_OWNERSHIP_SCHEMA",None)!="MEM-PERF-R12" or
    getattr(_runtime_startup,"RUNTIME_OPTIONAL_SCHEMA",None)!="MEM-PERF-R9" or
    getattr(_runtime_startup,"RUNTIME_DIAGNOSTICS_SCHEMA",None)!="MEM-PERF-R10"):
    st.error(_safe_session_message("diagnostics.ownership_r12","MEM-PERF R12: reboot the app once via Manage app to activate session ownership."))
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

    st.error(_safe_session_message("diagnostics.ownership_r8","Runtime ownership upgrade (MEM-PERF R8): reboot the app once via Manage app."))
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


def _ensure_measured_map_dependencies() -> None:
    """Minimal measured map import; do not load the EPW catalogue runtime."""
    global pd,folium,FastMarkerCluster,st_folium
    import pandas as pd
    from epw_climate_analyzer.startup_runtime import optional_import
    from importlib import import_module
    optional_import("Folium",lambda:import_module("streamlit_folium"))
    import folium
    from folium.plugins import FastMarkerCluster
    from streamlit_folium import st_folium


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

    # UI typography only. Never target SVG, canvas, Plotly or chart text:
    # chart_presentation owns the independent Chart font size [pt] setting.
    st.html("""<style>
    :root {
        --ige-body-size:16px;
        --ige-control-size:15px;
        --ige-nav-size:15px;
        --ige-caption-size:13px;
    }
    [data-testid="stMainBlockContainer"] {padding-top:2.5rem;}
    :is([data-testid="stMain"],[data-testid="stSidebar"]) [data-testid="stMarkdownContainer"] > p {
        font-size:var(--ige-body-size);line-height:1.5;
    }
    :is([data-testid="stMain"],[data-testid="stSidebar"]) :is([data-testid="stWidgetLabel"],[data-testid="stButton"],[data-testid="stDownloadButton"],[data-testid="stRadio"],[data-testid="stCheckbox"],[data-testid="stToggle"],[data-testid="stExpander"],[data-testid="stTabs"]) :is(label p,button p,summary p,[data-testid="stWidgetLabel"] p) {
        font-size:var(--ige-control-size);
    }
    :is([data-testid="stMain"],[data-testid="stSidebar"]) :is(input,textarea,[role="combobox"]) {
        font-size:var(--ige-control-size);
    }
    [data-testid="stSidebar"] :is(button p,summary p) {
        font-size:var(--ige-nav-size)!important;
    }
    [data-testid="stSidebar"] .st-key-_ige_language_header button p {font-size:inherit!important;}
    [data-testid="stCaptionContainer"] p {
        font-size:var(--ige-caption-size)!important;
        color:color-mix(in srgb,var(--text-color,currentColor) 82%,transparent)!important;
        line-height:1.45;
    }
    [data-testid="stRadio"]:has([role="radiogroup"]) [role="radiogroup"] label p {
        font-size:var(--ige-control-size);
    }
    :is(.st-key-climate_source_mode,[data-testid="stRadio"]:has(input[name="climate_source_mode"])) [role="radiogroup"] label p {
        font-size:clamp(16px,2.5vw,18px)!important;
    }
    /* HF7: keep date fields compact without changing widget state. */
    [data-testid="stMain"] [data-testid="stDateInput"] {
        max-width:32rem;
    }
    [data-testid="stMain"] [data-testid="stDateInput"] > :not([data-testid="stWidgetLabel"]) {
        max-width:16rem;
    }
    /* R2.55 HF2: native widget labels can be wrappers rather than label tags.
       Keep additional widget children in the control column. */
    [data-testid="stMain"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"],[data-testid="stNumberInput"],[data-testid="stSlider"],[data-testid="stTextInput"],[data-testid="stDateInput"],[data-testid="stTimeInput"]):has(> [data-testid="stWidgetLabel"]:not([style*="hidden"]):not([style*="none"])) {
        display:grid!important;
        grid-template-columns:minmax(0,30fr) minmax(0,70fr);
        align-items:center;
        column-gap:.65rem;
        row-gap:.25rem;
    }
    [data-testid="stMain"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"],[data-testid="stNumberInput"],[data-testid="stSlider"],[data-testid="stTextInput"],[data-testid="stDateInput"],[data-testid="stTimeInput"]):has(> [data-testid="stWidgetLabel"]:not([style*="hidden"]):not([style*="none"])) > [data-testid="stWidgetLabel"] {
        grid-column:1;
        grid-row:1;
        min-width:0;
        margin:0;
        overflow-wrap:anywhere;
    }
    [data-testid="stMain"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"],[data-testid="stNumberInput"],[data-testid="stSlider"],[data-testid="stTextInput"],[data-testid="stDateInput"],[data-testid="stTimeInput"]):has(> [data-testid="stWidgetLabel"]:not([style*="hidden"]):not([style*="none"])) > :not([data-testid="stWidgetLabel"]) {
        grid-column:2;
        min-width:0;
        max-width:100%;
    }
    [data-testid="stMain"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"],[data-testid="stNumberInput"],[data-testid="stSlider"],[data-testid="stTextInput"],[data-testid="stDateInput"],[data-testid="stTimeInput"]):has(> [data-testid="stWidgetLabel"]:not([style*="hidden"]):not([style*="none"])) > [data-testid="stWidgetLabel"] p {
        white-space:normal;
    }
    @media(max-width:360px) {
        [data-testid="stMain"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"],[data-testid="stNumberInput"],[data-testid="stSlider"],[data-testid="stTextInput"],[data-testid="stDateInput"],[data-testid="stTimeInput"]):has(> [data-testid="stWidgetLabel"]:not([style*="hidden"]):not([style*="none"])) {
            display:flex!important;
            flex-direction:column;
            align-items:stretch;
        }
    }
    @media(max-width:640px), (pointer:coarse) {
        /* Reserve a real toolbar strip above Plotly's SVG, not a title offset. */
        [data-testid="stPlotlyChart"] .js-plotly-plot {
            padding-top:32px;
            box-sizing:content-box;
        }
        [data-testid="stPlotlyChart"] .modebar-container {
            top:0!important;
        }
    }
    @media(max-width:640px) {
        [data-testid="stMainBlockContainer"] {padding-top:1.5rem;}
    }
    </style>""")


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
        "Psychrometrics",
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
    _sidebar_layout.request_climate_expansion(st.session_state)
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
    _sidebar_layout.request_climate_expansion(st.session_state)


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
    st.session_state.pop(_sidebar_layout.CLIMATE_EXPAND_PENDING, None)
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
    selected_group_id: str | None = None,
    batch_init: bool = False,
    persistent_host: bool = False,
) -> tuple[folium.Map, folium.FeatureGroup]:
    """Build the base catalogue and a constant-size selected-station overlay.

    R2.32 HF2: the ordinary purple cluster is part of the stable base script.
    Only the yellow marker is supplied through feature_group_to_add. The
    pinned streamlit-folium frontend replaces dynamic groups as a unit, so
    the large catalogue must never be in the changing selection group.
    The legacy five-field, limited geographic payload remains supported.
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
    # Geographic results have at most seven rows. Keep them individually
    # selectable even at a broad zoom and use SVG hit targets for visible
    # selection. The unbounded world catalogue keeps its canvas/cluster path.
    local_candidates = bool(data) and all(len(row) == 5 for row in data)
    if local_candidates:
        fmap.options["preferCanvas"] = False
    callback = """
    function (row) {
        var selected = row[4] === true;
        var marker = L.circleMarker(new L.LatLng(row[0], row[1]), {
            radius: selected ? 10 : 6,
            color: selected ? '#111827' : '#7c3aed',
            fillColor: selected ? '#f59e0b' : '#7c3aed',
            fillOpacity: 0.86,
            weight: selected ? 3 : 1,
            className: row.length === 5
                ? 'ige-nearest-station-' + row[2] + (selected ? ' ige-nearest-selected' : '')
                : ''
        });
        marker.bindTooltip('station_idx=' + row[2] + ' | ' + row[3], {sticky: true});
        return marker;
    }
    """
    if data:
        cluster=FastMarkerCluster(
            data,
            callback=callback,
            name=f"Station clusters ({len(data):,})",
            disableClusteringAtZoom=0 if local_candidates else int(detail_zoom_threshold),
            spiderfyOnMaxZoom=True,
            showCoverageOnHover=False,
            chunkedLoading=True,
        )
        if batch_init and not local_candidates:
            from epw_climate_analyzer.measured_map_startup import enable_batch_initialization
            enable_batch_initialization(cluster)
        cluster.add_to(feature_group)
    if local_candidates:
        return fmap, feature_group

    # A stable base layer is never removed when the dynamic overlay changes.
    feature_group.add_to(fmap)
    folium.map.CustomPane("igeSelectedStation", z_index=625, pointer_events=False).add_to(fmap)
    highlight_group = folium.FeatureGroup(name="Selected climate station", overlay=True, control=False)
    from epw_climate_analyzer.station_highlight import selected_station_highlight, attach_highlight_registry_cleanup
    highlight = selected_station_highlight(station_groups, selected_group_id) if data else None
    if highlight is not None:
        marker = folium.CircleMarker(
            location=highlight["coordinates"], radius=10, color="#111827",
            weight=3, fill=True, fill_color="#f59e0b", fill_opacity=0.95,
        )
        # The overlay is decorative; normal cluster markers still own all
        # hover/click events. Explicit options survive Folium path filtering.
        marker.options.update(pane="igeSelectedStation", interactive=False,
                              bubblingMouseEvents=False, className="ige-selected-station",
                              igeStationIndex=highlight["index"])
        marker.add_to(highlight_group)
    attach_highlight_registry_cleanup(highlight_group)
    if persistent_host:
        from epw_climate_analyzer.measured_map_startup import prepare_persistent_host
        prepare_persistent_host(fmap)
    return fmap, highlight_group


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

def _r232_map_qualification(namespace):
    """Candidate-only witness at the real Folium execution boundary."""
    import os
    if os.environ.get("IGE_R232_SEARCH_QUALIFICATION")=="1":
        key="_r232_map_builds_"+namespace
        st.session_state[key]=int(st.session_state.get(key,0))+1
        with st.container(key="_r232_map_receipt_"+namespace):
            st.caption(str(st.session_state[key]))


def render_station_catalogue_filters(catalog, *, namespace, provider, countries, datasets,
                                     country_key, dataset_key, search_admitted_only=False, continuity=False):
    """One search + Countries + Datasets row for EPW and measured catalogues."""
    from epw_climate_analyzer.unified_climate_search import render_unified_search
    from epw_climate_analyzer.i18n.widgets import localized_multiselect
    state=st.session_state
    col_filter1, col_filter2, col_filter3 = st.columns([2, 1, 1])
    if not search_admitted_only:
        choice=render_unified_search(col_filter1,state,catalog,namespace=namespace,provider=provider,
            heading=provider_text(state,"Search station, country, region, dataset or ID"))
    selected_countries=localized_multiselect(col_filter2,state,provider_text(state,"Countries"),countries,key=country_key)
    if continuity:
        from epw_climate_analyzer import measured_session as continuity_ui
        datasets=continuity_ui.dataset_choices(state,catalog,selected_countries,dataset_key)
    selected_datasets=localized_multiselect(col_filter3,state,provider_text(state,"Datasets"),datasets,key=dataset_key)
    if continuity:
        continuity_ui.filter_scope(state,selected_countries,selected_datasets)
    if search_admitted_only:
        from epw_climate_analyzer.measured_catalogue import filter_measured_catalogue
        searchable=filter_measured_catalogue(catalog,None,selected_countries,selected_datasets)
        choice=render_unified_search(col_filter1,state,searchable,namespace=namespace,provider=provider,
            heading=provider_text(state,"Search station, country, region, dataset or ID"))
    return choice,selected_countries,selected_datasets



def _r235c_map(snapshot_id,identity,filtered,namespace,selection_key,epoch_key,selected,center,zoom):
    _ensure_map_dependencies()
    from epw_climate_analyzer.measured_session import map_projection
    from epw_climate_analyzer.station_highlight import commit_station_map_click
    from epw_climate_analyzer.unified_climate_search import reset_navigation
    groups,payload=map_projection((snapshot_id,identity),filtered)
    if st.button(provider_text(st.session_state,"Reset map"),key=namespace+"_reset"):
        reset_navigation(st.session_state,namespace=namespace,epoch_key=epoch_key)
        st.rerun()
    epoch=int(st.session_state.get(epoch_key,0))
    widget_key=namespace+"_map_"+str(epoch)
    from epw_climate_analyzer.measured_startup import enabled as startup_enabled
    base,marker=station_catalog_persistent_map_layers(groups,marker_payload=payload,
        center=center,zoom=zoom,detail_zoom_threshold=9,selected_group_id=selected,batch_init=startup_enabled())
    st_folium(base,feature_group_to_add=marker,height=430,use_container_width=True,
        returned_objects=["last_object_clicked_tooltip"],key=widget_key,
        on_change=lambda:commit_station_map_click(st.session_state,groups,station_group_from_tooltip,
            widget_key=widget_key,epoch_key=epoch_key,expected_epoch=epoch,selection_key=selection_key))

def _r235c_render(active):
    from epw_climate_analyzer import measured_comparison_ui as compare_ui
    compare_ui.render(st,active,lambda slot,accept:compare_ui.editor(st,slot,accept,
        render_station_catalogue_filters,_r235c_map))

def render_geosphere_source() -> None:
    """Measured catalogue browser; retain the qualified GeoSphere loader contract."""
    from contextlib import nullcontext
    from epw_climate_analyzer.measured_map_startup import current_map_slots
    _slots=current_map_slots()
    with (_slots["top"] if _slots is not None else nullcontext()):
        from time import perf_counter as _clock
        import os
        _trace=os.environ.get("IGE_R236_BROWSER")=="1"
        _started=_clock()
        _phases={}
        def _mark(name):
            if _trace:_phases[name]=round((_clock()-_started)*1000,3)
        from epw_climate_analyzer.i18n.extended_surface import message as public_message
        _ensure_geosphere_dependencies()
        _mark("geosphere_dependencies")
        from epw_climate_analyzer.measured_catalogue import (
            build_measured_catalogue, filter_measured_catalogue, resolve_measured_station,
            publish_geosphere_admission, MEASURED_SELECTION_KEY,
        )
        from epw_climate_analyzer.i18n.ui import ui_text
        publish_geosphere_admission(st.session_state, ())
        st.subheader(ui_text(st.session_state,"source.measured_heading"))
        import os
        integrated=os.environ.get("IGE_R235_MEASURED")=="1"
        swiss_enabled=integrated or os.environ.get("IGE_R233C3_METEOSWISS")=="1"
        from epw_climate_analyzer import native_calendar_ui as calendar_ui
        calendar_resource=st.session_state.get("geosphere_resource_id")
        native_calendar=not integrated and calendar_ui.enabled() and calendar_resource in calendar_ui.SPECS
        if integrated:
            from epw_climate_analyzer import measured_integration as integration
            st.caption(integration.scope_text(st))
        elif swiss_enabled:
            from epw_climate_analyzer import meteoswiss_ui as swiss
            st.caption(swiss.shared_scope(st))
        else:
            st.caption(ui_text(st.session_state,"source.measured_scope"))
            st.caption(
                "Quality-checked `klima-v2-10min` observations are loaded directly from the official GeoSphere Austria Dataset API. "
                "Timestamps remain real UTC historical timestamps; the data are not converted to an EPW typical year."
            )
        providers=None
        catalogues={}
        swiss_bundles={}
        station_by_id={}
        if integrated:
            from epw_climate_analyzer import measured_public_cache as public_cache, measured_session as continuity_ui
            from epw_climate_analyzer import measured_startup as startup
            snapshot,cache_receipt=startup.browser_snapshot(st)
            if snapshot is None:return
            if "disk_path" in snapshot:
                catalogues,providers,swiss_bundles,errors=(snapshot[k] for k in ("catalogues","providers","ch_bundles","errors"))
                at_adapter=de_adapter=None
            else:
                catalogues,providers,at_adapter,de_adapter,swiss_bundles,errors=public_cache.restore(snapshot)
            _mark("catalogue_ready")
            if os.environ.get("IGE_R235A_BROWSER")=="1":
                import json
                with st.container(key="_r235a_cache_receipt"):
                    st.caption(json.dumps(cache_receipt,sort_keys=True))
            from epw_climate_analyzer import meteoswiss_ui as swiss
            from epw_climate_analyzer import dwd_universal_ui as dwd
            from epw_climate_analyzer import measured_service as service
            service.remember(st.session_state,catalogues,cache_receipt,errors)
            if errors:st.warning(service.labels(st.session_state)[12])
            if service.qualification_receipts():
                with st.container(key="_r235_provider_admission"):
                    st.caption(" · ".join(f"{key}: {len(frame)}" for key,frame in catalogues.items()))
                with st.container(key="_r233c3_network_admission"):
                    st.caption(" · ".join(f"{key}: {len(catalogues[key])}" for key in swiss_bundles))
        else:
            try:
                metadata, supported, stations, catalog, capability_index, parameter_metadata = cached_geosphere_metadata_bundle()
                station_by_id = {str(station.station_id): station for station in stations}
                catalogues["geosphere"]=catalog.loc[catalog["station_id"].astype(str).isin(station_by_id)]
            except Exception as exc:
                st.error(provider_message(st.session_state,"metadata_failed",error=exc))
                if not swiss_enabled:
                    return

        if swiss_enabled and not integrated:
            from epw_climate_analyzer import meteoswiss_ui as swiss
            from epw_climate_analyzer.measured_catalogue import MEASURED_PROVIDERS
            swiss_catalogues,swiss_bundles,errors=swiss.browser_catalogues()
            catalogues.update(swiss_catalogues)
            providers={**MEASURED_PROVIDERS,**swiss.provider_specs()}
            from epw_climate_analyzer import measured_service as service
            service.remember(st.session_state,catalogues,{},errors)
            if errors:st.warning(service.labels(st.session_state)[12])
            if service.qualification_receipts():
                with st.container(key="_r233c3_network_admission"):
                    st.caption(" · ".join(f"{key}: {len(catalogues[key])}" for key in swiss_catalogues))
        elif not integrated:
            from epw_climate_analyzer.source_parity_longterm_followup import render_hourly_dataset_context
            render_hourly_dataset_context(st)

        from epw_climate_analyzer.unified_climate_search import navigation_state, reset_navigation
        from epw_climate_analyzer.i18n import get_locale
        from epw_climate_analyzer.i18n.extended_surface import number
        try:
            measured = snapshot['measured'] if integrated else build_measured_catalogue(catalogues,providers=providers)
        except ValueError as exc:
            st.error(provider_message(st.session_state,"metadata_failed",error=exc))
            return
        if measured.empty:
            st.warning(ui_text(st.session_state,"source.measured_empty"))
            return
        countries = sorted(measured["country"].unique().tolist())
        datasets = sorted(measured["dataset"].unique().tolist())
        choice, selected_countries, selected_datasets = render_station_catalogue_filters(
            measured, namespace="geosphere", provider="measured", countries=countries, datasets=datasets,
            country_key="_r233_measured_countries",dataset_key="_r233_measured_datasets",
            search_admitted_only=swiss_enabled,continuity=integrated)
        filtered = filter_measured_catalogue(measured,choice,selected_countries,selected_datasets)
        _mark("filters_ready")
        locale=get_locale(st.session_state)
        publish_geosphere_admission(st.session_state,tuple(filtered.loc[filtered["provider"]=="geosphere","station_id"].astype(str)))
        if filtered.empty:
            with st.container(key="_r233_measured_admission"):
                st.caption(public_message(st.session_state,"catalog_visible",visible=number(len(filtered),locale),total=number(len(measured),locale)))
            st.session_state.pop(MEASURED_SELECTION_KEY,None)
            st.session_state.pop("geosphere_selected_station_id",None)
            st.session_state.pop("_ige_r231_map_geosphere",None)
            st.warning(ui_text(st.session_state,"source.measured_empty"))
            return

        from epw_climate_analyzer.unified_catalogue_index import catalogue_identity
        filter_identity = (catalogue_identity(filtered,"measured"),tuple(sorted(selected_countries)),
                           tuple(sorted(selected_datasets)), choice["filter"] if choice and choice["kind"]=="filter" else "")
        # Preserve the selected native ID in a migrated session, but keep the
        # multi-provider identity authoritative for navigation and map clicks.
        if MEASURED_SELECTION_KEY not in st.session_state:
            old=st.session_state.get("geosphere_selected_station_id")
            if old is not None:
                st.session_state[MEASURED_SELECTION_KEY]="geosphere:"+str(old)
        if integrated:
            scope=continuity_ui.filter_scope(st.session_state,selected_countries,selected_datasets)
            continuity_ui.restore_station(st.session_state,filtered,scope,MEASURED_SELECTION_KEY)
        default_center, initial_zoom, selected_group_id, _ = navigation_state(
            st.session_state, filtered, choice, namespace="geosphere", filter_identity=filter_identity,
            id_column="station_group_id", epoch_key="geosphere_map_view_epoch", selection_key=MEASURED_SELECTION_KEY)
        if providers is None:
            selected_provider, selected_id = resolve_measured_station(filtered,selected_group_id)
        else:
            selected_provider, selected_id = resolve_measured_station(filtered,selected_group_id,providers=providers)
        from epw_climate_analyzer.measured_service import select_station
        select_station(st.session_state,selected_provider,selected_id)
        if integrated:
            continuity_ui.remember_station(st.session_state,scope,selected_provider,selected_group_id)
            continuity_ui.visit_request(st.session_state,selected_provider,selected_id)
            if selected_provider=="geosphere":
                st.session_state["geosphere_selected_station_id"]=selected_id
            elif selected_provider!="dwd" and selected_provider not in swiss_bundles:
                st.error(ui_text(st.session_state,"source.measured_provider_unavailable"))
                return
        elif selected_provider=="geosphere":
            st.session_state["geosphere_selected_station_id"]=selected_id
            if swiss_enabled:
                from epw_climate_analyzer.source_parity_longterm_followup import render_hourly_dataset_context
                render_hourly_dataset_context(st)
        elif not swiss_enabled or selected_provider not in swiss_bundles:
            st.error(ui_text(st.session_state,"source.measured_provider_unavailable"))
            return

        # GeoSphere uses the same persistent clustered Leaflet engine as Find climate.
        # The normalized measured catalogue differs; pan/zoom remain browser-owned
        # and the map returns only an explicit station click to Streamlit.
        if integrated and startup.enabled():
            _ensure_measured_map_dependencies()
        else:
            _ensure_map_dependencies()
        _mark("map_dependencies_ready")
        if integrated:
            map_groups,integrated_marker_payload=continuity_ui.map_projection((snapshot["id"],filter_identity),filtered)
            _mark("map_projection_ready")
        else:
            map_columns=[
                "station_id", "station_group_id", "name", "state", "latitude", "longitude", "elevation_m",
                "valid_from", "valid_to", "station_type", "is_active", "has_global_radiation", "has_sunshine",
            ]
            if swiss_enabled:
                map_columns += ["country","region","dataset","provider"]
            map_groups=filtered.reindex(columns=map_columns).copy()

            # Keep the shared Leaflet engine, but enrich only the GeoSphere marker label.
            # Hover stays entirely client-side and therefore never triggers a metadata or
            # measurement request. The station validity interval is shown as metadata,
            # not as a claim of gap-free parameter coverage.
            def geosphere_hover_name(row: pd.Series) -> str:
                elevation = f"{float(row['elevation_m']):.0f} m" if pd.notna(row.get("elevation_m")) else "elevation unknown"
                valid_from = str(row.get("valid_from", "")).split("T", 1)[0] or "unknown"
                valid_to = str(row.get("valid_to", "")).split("T", 1)[0] or "unknown"
                return f"{row['name']} · ID {row['station_id']} · {elevation} · validity {valid_from} → {valid_to}"

            if swiss_enabled:
                map_groups["name"]=map_groups.apply(lambda row:(
                    geosphere_hover_name(row) if row["provider"]=="geosphere" else
                    f"{row['name']} · ID {row['station_id']} · {row['dataset']}"),axis=1)
            else:
                map_groups["name"] = map_groups.apply(geosphere_hover_name, axis=1)
                map_groups["country"] = ""
                map_groups["region"] = map_groups["state"].fillna("").astype(str)
                map_groups["dataset"] = "GeoSphere klima-v2-10min"
            map_groups["climate_count"] = 1
            map_groups = map_groups.reset_index(drop=True)


    if _slots is None:
        left, right = st.columns([2, 1])
        body=left.container()
        header=left.container()
    else:
        right=_slots["right"]
        header,body=_slots["header"],_slots["body"]
    with header:
        settings_col,reset_col=st.columns([3,1],vertical_alignment="top")
        with settings_col.expander(provider_text(st.session_state, "Advanced map settings"), expanded=False):
            detail_zoom_threshold = st.slider(
                provider_text(st.session_state, "Show individual stations from zoom level"),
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

        if reset_col.button(provider_text(st.session_state, "Reset map"), key="geosphere_reset_map"):
            reset_navigation(st.session_state, namespace="geosphere", epoch_key="geosphere_map_view_epoch")
            st.rerun()
        with st.container(key="_r233_measured_admission"):
            st.caption(public_message(st.session_state,"catalog_visible",visible=number(len(filtered),locale),total=number(len(measured),locale)))

        marker_payload = integrated_marker_payload if integrated else station_marker_payload(map_groups)
        from epw_climate_analyzer.station_highlight import commit_station_map_click
        map_view_epoch = int(st.session_state.get("geosphere_map_view_epoch", 0))
        map_view_epoch_widget_key = f"geosphere_selectable_cluster_map_{map_view_epoch}"
        _r232_map_qualification("geosphere")
    with body:
        base_map, marker_group = station_catalog_persistent_map_layers(
            map_groups,
            marker_payload=marker_payload,
            # Initial viewport belongs to the Folium map for this view epoch.
            # Never send imperative center/zoom props on ordinary reruns.
            center=default_center,
            zoom=initial_zoom,
            detail_zoom_threshold=int(st.session_state.get("geosphere_detail_zoom_threshold",9)),
            selected_group_id=selected_group_id,
            batch_init=integrated and startup.enabled(),
            persistent_host=_slots is not None,
        )
        if _slots is not None:
            from epw_climate_analyzer.measured_map_startup import retain_map
            _slots["rendered"]=retain_map(st.session_state,map_groups,marker_payload,
                center=default_center,zoom=initial_zoom,
                threshold=st.session_state.get("geosphere_detail_zoom_threshold",9),
                selected=selected_group_id,epoch=map_view_epoch)
        _mark("folium_layers_ready")
        st_folium(
            base_map,
            feature_group_to_add=marker_group,
            height=560,
            use_container_width=True,
            returned_objects=["last_object_clicked_tooltip"],
            key=map_view_epoch_widget_key,
            on_change=lambda: commit_station_map_click(
                st.session_state, map_groups, station_group_from_tooltip,
                widget_key=map_view_epoch_widget_key, epoch_key="geosphere_map_view_epoch",
                expected_epoch=map_view_epoch, selection_key=MEASURED_SELECTION_KEY)
                if _slots is None or st.session_state.get("climate_source_mode")=="GeoSphere Austria" else False,
        )

    _mark("folium_component_sent")
    if integrated and _trace:
        import json as _trace_json
        with (_slots["bottom"] if _slots is not None else nullcontext()):
            with st.container(key="_r236_startup_phases"):
                st.text(_trace_json.dumps(_phases,sort_keys=True))
    if integrated:
        row=filtered.loc[filtered.station_group_id.eq(selected_group_id)].iloc[0]
        if "disk_path" in snapshot:
            try:
                _,_,at_adapter,de_adapter,swiss_bundles,_=startup.restore_selected(snapshot,selected_provider)
            except Exception as exc:
                with (_slots["bottom"] if _slots is not None else nullcontext()):
                    st.warning(str(exc))
                return
        with right:
            from epw_climate_analyzer.measured_service import qualification_receipts
            # Public provider identity is also the station selection receipt.
            with st.container(key="_r235_station_identity"):
                st.caption(selected_group_id)
            if selected_provider=="geosphere":
                integration.render_at_details(st,row)
            elif selected_provider=="dwd":
                dwd.render_details(st,selected_id,row)
            else:
                swiss.render_details(st,swiss_bundles[selected_provider],row)
        with (_slots["bottom"] if _slots is not None else nullcontext()):
            if selected_provider=="geosphere":
                integration.render_at_controls(st,at_adapter,row,set_active_canonical_climate)
            elif selected_provider=="dwd":
                dwd.render_controls(st,de_adapter,selected_id,set_active_canonical_climate)
            else:
                swiss.render_controls(st,swiss_bundles[selected_provider],row,set_active_canonical_climate)
        return
    if selected_provider!="geosphere":
        bundle=swiss_bundles[selected_provider]
        row=filtered.loc[filtered.station_group_id.eq(selected_group_id)].iloc[0]
        with right:
            swiss.render_details(st,bundle,row)
        swiss.render_controls(st,bundle,row,set_active_canonical_climate)
        return

    station = station_by_id[selected_id]
    with right:
        st.markdown(provider_text(st.session_state, "#### Selected station"))
        # Both visible receipts and the detail table share the same resolved
        # provider station object; do not infer identity from table row order.
        with st.container(key="_r231_geosphere_station_receipt"):
            st.caption("ID: " + str(station.station_id))
        with st.container(key="_r231_geosphere_station_name"):
            st.caption(station.name)
        def yes_no_unknown(value: bool | None) -> str:
            return "Yes" if value is True else ("No" if value is False else "Unknown")

        with st.container(key="_r231_geosphere_station_metadata"):
            st.dataframe(
                pd.DataFrame(
                    {
                        "Field": [
                            "Station", "ID", "Country", "Provider", "Region", "Latitude", "Longitude", "Elevation",
                            "Station type", "Active", "Global radiation flag", "Sunshine flag", "Provider validity",
                        ],
                        "Value": [
                            station.name, station.station_id, "AUT", "GeoSphere Austria", station.state,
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
        with st.expander(provider_text(st.session_state, "Measured-variable metadata"), expanded=False):
            st.dataframe(pd.DataFrame(preview_rows), hide_index=True, use_container_width=True)
            st.caption(
                "GeoSphere publishes an explicit station-level global-radiation flag. Other listed variables are supported "
                "by the resource metadata; their actual numeric coverage for the selected period is verified only after load. "
                "No per-parameter validity dates are inferred."
            )


    if native_calendar:
        calendar_ui.render_request(st,calendar_resource,station,metadata,set_active_canonical_climate)
        return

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
        from epw_climate_analyzer.i18n.ui import ui_text
        st.caption(ui_text(st.session_state,"fq14.hourly_request_extent"))
    else:
        min_date = parsed_from.date() if pd.notna(parsed_from) else pd.Timestamp("1900-01-01").date()
        provider_max = parsed_to.date() if pd.notna(parsed_to) else today
        max_date = min(provider_max, today)
        if max_date < min_date:
            st.error(public_message(st.session_state,"station_validity_empty"))
            return
        default_end = max_date
        default_start = max(min_date, (pd.Timestamp(default_end) - pd.Timedelta(days=30)).date())
    c1, c2 = st.columns(2)
    start_date = c1.date_input(
        provider_text(st.session_state,"From date (UTC)"), value=default_start, min_value=min_date, max_value=max_date, key="geosphere_start_date"
    )
    end_date = c2.date_input(
        provider_text(st.session_state,"Through date (UTC)"), value=default_end, min_value=min_date, max_value=max_date, key="geosphere_end_date"
    )
    if end_date < start_date:
        st.error(provider_text(st.session_state,"GeoSphere end date must not be earlier than start date."))
        return
    if hourly_resource:
        warning = hourly_station_validity_warning(station, start_date, end_date)
        if warning:
            st.warning(warning)
    selected_days = (pd.Timestamp(end_date) - pd.Timestamp(start_date)).days + 1

    st.markdown(provider_text(st.session_state, "#### Measured variables to load"))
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
        st.warning(provider_text(st.session_state, "No supported GeoSphere variables are selectable for this station according to metadata."))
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
            "Selected": st.column_config.CheckboxColumn(provider_text(st.session_state, "Load"), width="small"),
            "Measured variable": st.column_config.TextColumn(provider_text(st.session_state, "Measured variable"), width="medium"),
            "Provider": st.column_config.TextColumn(provider_text(st.session_state, "Provider parameter"), width="small"),
            "Unit": st.column_config.TextColumn(provider_text(st.session_state, "Unit"), width="small"),
            "Availability": st.column_config.TextColumn(provider_text(st.session_state, "Metadata availability"), width="medium"),
            "Canonical field": st.column_config.TextColumn(provider_text(st.session_state, "Canonical field"), width="large"),
        },
        key="geosphere_variable_editor",
    )
    provider_parameters = tuple(
        edited_variables.loc[edited_variables["Selected"].fillna(False).astype(bool), "Provider"].astype(str).tolist()
    )
    st.caption("Source: GeoSphere Austria `klima-v2-10min` · CC BY 4.0 · DOI 10.60669/8fya-7x87")
    if not provider_parameters:
        st.warning(provider_text(st.session_state,"Select at least one measured GeoSphere variable to load."))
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

    if st.button(provider_text(st.session_state,"Load measured GeoSphere interval"), type="primary", key="load_geosphere_interval"):
        progress_state = {"completed": 0, "total": max(1, len(batches))}
        progress_bar = st.progress(
            0.0,
            text=provider_message(st.session_state,"progress",completed=0,total=len(batches)),
        )

        def update_geosphere_progress(event) -> None:
            total = max(1, int(event.get("total_batches", len(batches))))
            completed = min(total, max(0, int(event.get("completed_batches", 0))))
            batch_number = min(total, max(1, int(event.get("batch_number", completed + 1))))
            progress_state["completed"] = completed
            progress_state["total"] = total
            event_name = str(event.get("event", ""))
            if event_name == "batch_start":
                label = provider_message(st.session_state,"batch_start",batch=batch_number,total=total)
            elif event_name == "retry":
                attempt = int(event.get("attempt", 2))
                label = provider_message(st.session_state,"batch_retry",batch=batch_number,total=total,attempt=attempt)
            elif event_name == "split":
                split_depth = int(event.get("split_depth", 1))
                label = (
                    provider_message(st.session_state,"batch_split",batch=batch_number,total=total,depth=split_depth)
                )
            elif event_name == "batch_complete":
                label = provider_message(st.session_state,"progress",completed=completed,total=total)
            elif event_name == "load_complete":
                label = provider_message(st.session_state,"progress_done",completed=completed,total=total)
            else:
                label = provider_message(st.session_state,"progress",completed=completed,total=total)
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
                text=provider_message(st.session_state,"progress_done",completed=len(batches),total=len(batches)),
            )
            set_active_canonical_climate(dataset)
            st.rerun()
        except Exception as exc:
            total = max(1, int(progress_state["total"]))
            completed = min(total, max(0, int(progress_state["completed"])))
            progress_bar.progress(
                completed / total,
                text=provider_message(st.session_state,"progress_stopped",completed=completed,total=total),
            )
            st.error(provider_message(st.session_state,"load_failed",error=exc))

# Keep a direct entry point for the unified provider-neutral browser.
# The historical GeoSphere selector wrappers must not intercept DWD/Swiss controls.
_r235_unwrapped_measured_source=render_geosphere_source


def _r236_source_slots(active):
    """Stable Streamlit block positions across all four source modes."""
    hidden="" if active else "display:none!important;"
    # Keep persistent map ownership, but remove the outer Streamlit
    # element wrappers from layout when their provider is inactive.
    st.html(
        "<style>.st-key-_r236_measured_top,.st-key-_r236_measured_map,"
        ".st-key-_r236_measured_bottom,"
        "[data-testid='stVerticalBlock'] > [data-testid='stLayoutWrapper']:has(> :is("
        ".st-key-_r236_measured_top,.st-key-_r236_measured_map,.st-key-_r236_measured_bottom))"
        "{"+hidden+"}</style>"
    )
    top=st.container(key="_r236_measured_top")
    host=st.container(key="_r236_measured_map")
    with host:
        left,right=st.columns([2,1])
        body=left.container(key="_r236_map_body")
        header=left.container(key="_r236_map_header")
    bottom=st.container(key="_r236_measured_bottom")
    return dict(top=top,right=right,header=header,body=body,bottom=bottom,rendered=False)

def _r236_render_hidden_map(slots):
    """Keep the last admitted map component mounted, without provider work.

    Same block path, key, initial view, base script and highlight as its last
    visible render. Hidden/late component messages cannot commit selection.
    """
    from epw_climate_analyzer.measured_map_startup import MAP_STATE
    saved=st.session_state.get(MAP_STATE)
    if saved is None:return
    _ensure_measured_map_dependencies()
    with slots["body"]:
        base_map,marker_group=station_catalog_persistent_map_layers(
            saved["groups"],marker_payload=saved["payload"],
            center=list(saved["center"]),zoom=saved["zoom"],
            detail_zoom_threshold=saved["threshold"],selected_group_id=saved["selected"],
            batch_init=True,persistent_host=True)
        st_folium(base_map,feature_group_to_add=marker_group,height=560,use_container_width=True,
            returned_objects=["last_object_clicked_tooltip"],
            key=f'geosphere_selectable_cluster_map_{saved["epoch"]}',
            on_change=lambda:None)

def render_climate_file_source() -> None:
    """Render the product entry page for local or catalog climate selection."""
    st.title(APP_NAME)
    from epw_climate_analyzer.i18n import get_locale, tr
    from epw_climate_analyzer.i18n.ui import source_label
    from epw_climate_analyzer.i18n.extended_surface import message,table_display,number
    state=st.session_state
    locale = get_locale(state)
    def m(key,**values):return message(state,key,**values)
    st.markdown(f"#### {tr('app.tagline', locale=locale)}")
    st.write(tr("app.intro", locale=locale))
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
    from epw_climate_analyzer.i18n.widgets import localized_radio
    st.html("""<style>
    .st-key-climate_source_mode [role="radiogroup"] label p {
        font-size: clamp(16px, 2.5vw, 18px) !important;
        font-weight: 500 !important;
        white-space: normal !important;
        overflow-wrap: anywhere;
    }
    .st-key-climate_source_mode [role="radiogroup"] {
        flex-wrap: wrap !important;
    }
    </style>""")
    source_mode = localized_radio(st,state,
        "Climate source",
        ["Upload EPW", "Find climate", "GeoSphere Austria", "Generate climate"],
        format_func=lambda value: source_label(value, locale),
        horizontal=True,
        label_visibility="collapsed",
        key="climate_source_mode",
    )

    import os
    slots=None
    if os.environ.get("IGE_R235_MEASURED")=="1" and os.environ.get("IGE_R236_STARTUP")=="1":
        from epw_climate_analyzer.measured_map_startup import clear_retained_map
        active_measured=source_mode=="GeoSphere Austria"
        from epw_climate_analyzer.measured_map_startup import preload_resources
        preload_resources()
        slots=_r236_source_slots(active_measured)
        if active_measured:
            from epw_climate_analyzer.measured_map_startup import map_slots
            with map_slots(slots):
                _r235_unwrapped_measured_source()
            if not slots["rendered"]:clear_retained_map(state)
            return
        _r236_render_hidden_map(slots)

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
        import os
        if os.environ.get("IGE_R235_MEASURED")=="1":
            _r235_unwrapped_measured_source()
        else:
            render_geosphere_source()
        return

    st.subheader(provider_text(state, "Find a climate from Climate.OneBuilding"))
    st.caption(m("catalog_intro"))
    try:
        catalog = cached_station_catalog()
    except Exception as exc:
        st.error(m("catalog_integrity",reason=str(exc)))
        return

    def activate(result, source_text, selected):
        set_active_climate_file(result.file_name, result.payload, source_text)

    render_climate_catalogue_browser(
        catalog, namespace="onebuilding", on_download=activate,
        action_label=m("select_download"), downloading_label=m("downloading"),
        download_error=lambda exc:m("station_download_error",reason=str(exc)),
    )


def climate_catalogue_browser_keys(namespace):
    """Independent UI ownership; immutable catalogue caches are shared."""
    if namespace=="onebuilding":
        return dict(file="station_climate_choice_file",group="selected_station_group_id",
            map_view_epoch="station_map_view_epoch",zoom="station_detail_zoom_threshold",
            limit="station_selectable_cluster_limit",countries="_r231_onebuilding_countries",
            datasets="_r231_onebuilding_datasets",admission="_r231_catalog_admission",
            map_prefix="climate_onebuilding_selectable_cluster_map_",download="onebuilding_download_epw",
            reset="_r232_onebuilding_reset",zoom_widget="_r232_onebuilding_zoom",limit_widget="_r232_onebuilding_limit")
    if namespace=="comparison":
        return dict(file="_r229_comparison_file",group="_r229_comparison_group",
            map_view_epoch="_r229_comparison_epoch",zoom="_r232_comparison_detail_zoom_threshold",
            limit="_r232_comparison_selectable_cluster_limit",countries="comparison_station_countries",
            datasets="comparison_station_datasets",admission="_r232_comparison_catalog_admission",
            map_prefix="climate_comparison_selectable_cluster_map_",download="_r229_comparison_download",
            reset="_r232_comparison_reset",zoom_widget="_r232_comparison_zoom",limit_widget="_r232_comparison_limit")
    raise ValueError("Unknown climate catalogue browser namespace")


def render_climate_catalogue_browser(catalog, *, namespace, on_download, action_label,
                                    downloading_label, download_error):
    """One Climate.OneBuilding browser for activation and comparison acquisition."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.extended_surface import message,table_display,number
    from epw_climate_analyzer.climate_file_selection import select_climate_file, clear_file_selection, show_file_receipt
    from epw_climate_analyzer.catalog_runtime import catalog_runtime_summary, station_provenance_text
    from epw_climate_analyzer.climate_sources import download_station_epw, filter_station_catalog
    _ensure_map_dependencies()
    state=st.session_state
    locale=get_locale(state)
    def m(key,**values):return message(state,key,**values)
    keys=climate_catalogue_browser_keys(namespace)
    file_key,group_key=keys["file"],keys["group"]
    map_view_epoch_key,zoom_key,limit_key=keys["map_view_epoch"],keys["zoom"],keys["limit"]
    if locale=="en":st.caption(catalog_runtime_summary(catalog))
    else:
        manifest=load_station_catalog_manifest()
        st.caption(m("catalog_summary",version=str(manifest.catalog_version),count=number(len(catalog),locale),date=str(manifest.source_snapshot_date),coverage=str(manifest.coverage)))
    if catalog.empty:
        clear_file_selection(state, file_key)
        st.error(m("catalog_empty"))
        return

    from epw_climate_analyzer.unified_climate_search import catalog_filter, navigation_state, reset_navigation
    catalog_version = str(catalog["catalog_version"].iloc[0])
    catalog_sha256 = str(catalog["catalog_sha256"].iloc[0])
    catalog_identity = f"{catalog_version}:{catalog_sha256}"
    countries, datasets = _cached_catalog_filter_options(catalog_identity, catalog)
    choice, selected_countries, selected_datasets = render_station_catalogue_filters(
        catalog, namespace=namespace, provider="onebuilding",countries=countries,datasets=datasets,
        country_key=keys["countries"],dataset_key=keys["datasets"])
    search_text = choice["filter"] if choice and choice["kind"] == "filter" else ""
    map_cache_key = _onebuilding_map_cache_key(catalog_identity, search_text, selected_countries, selected_datasets)
    uses_full_catalog_snapshot = not search_text.strip() and not selected_countries and not selected_datasets
    if uses_full_catalog_snapshot:
        # Common world-map route: reuse the immutable reviewed catalog and a release-time
        # physical-station snapshot. No 98k-row copy or live grouping is required.
        filtered_catalog = catalog
    else:
        filtered_catalog = filter_station_catalog(
            catalog,
            search_text="",
            countries=selected_countries if selected_countries else None,
            datasets=selected_datasets if selected_datasets else None,
        )
        filtered_catalog = catalog_filter(filtered_catalog, choice)

    if filtered_catalog.empty:
        # Dedicated render receipt: actual admitted records, not manifest metadata.
        with st.container(key=keys["admission"]):
            st.caption(m("catalog_visible",visible=number(len(filtered_catalog),locale),total=number(len(catalog),locale)))
        clear_file_selection(state, file_key)
        state.pop(group_key,None)
        state.pop("_ige_r231_map_"+namespace,None)
        st.warning(provider_text(state, "No stations match the current filters."))
        return

    if uses_full_catalog_snapshot:
        try:
            station_groups_all = _cached_station_group_snapshot(catalog_version, catalog_sha256)
        except Exception as exc:
            st.warning(m("catalog_rebuild",reason=str(exc)))
            station_groups_all = _cached_grouped_station_catalog(map_cache_key, filtered_catalog)
    else:
        station_groups_all = _cached_grouped_station_catalog(map_cache_key, filtered_catalog)
    if station_groups_all.empty:
        # Dedicated render receipt: actual admitted records, not manifest metadata.
        with st.container(key=keys["admission"]):
            st.caption(m("catalog_visible",visible=number(len(filtered_catalog),locale),total=number(len(catalog),locale)))
        clear_file_selection(state, file_key)
        state.pop(group_key,None)
        state.pop("_ige_r231_map_"+namespace,None)
        st.warning(m("catalog_no_groups"))
        return

    # Leaflet/browser owns ordinary pan and zoom state. Do not return center,
    # zoom or bounds to Streamlit: those values change continuously and used to
    # trigger Python reruns that could race with a freshly rendered Leaflet view.
    # A reset is explicit and remounts only the map component via a view epoch.
    default_center, initial_zoom, selected_group_id, exact_file = navigation_state(
        state, station_groups_all, choice, namespace=namespace, filter_identity=map_cache_key,
        id_column="station_group_id", epoch_key=map_view_epoch_key, selection_key=group_key)
    if exact_file is not None:
        state[file_key] = exact_file

    left, right = st.columns([2, 1])
    with left:
        map_slot = st.container()
        settings_col,reset_col=st.columns([3,1],vertical_alignment="top")
        with settings_col.expander(provider_text(st.session_state, "Advanced map settings"), expanded=False):
            detail_zoom_threshold = st.slider(
                provider_text(st.session_state, "Show individual stations from zoom level"),
                min_value=5,
                max_value=12,
                value=int(state.get(zoom_key, 8)),
                key=keys["zoom_widget"],
                help=(
                    m("catalog_zoom_help")
                ),
            )
            state[zoom_key] = detail_zoom_threshold
            selectable_limit = st.slider(
                m("catalog_max_groups"),
                min_value=1000,
                max_value=100000,
                value=int(state.get(limit_key, 50000)),
                key=keys["limit_widget"],
                step=5000,
                help=(
                    m("catalog_max_help")
                ),
            )
            state[limit_key] = selectable_limit

        if reset_col.button(provider_text(st.session_state, "Reset map view to filtered stations"),key=keys["reset"]):
            reset_navigation(state, namespace=namespace, epoch_key=map_view_epoch_key)
            st.rerun()

        # Dedicated render receipt: actual admitted records, not manifest metadata.
        with st.container(key=keys["admission"]):
            st.caption(m("catalog_visible",visible=number(len(filtered_catalog),locale),total=number(len(catalog),locale)))

    station_groups_for_map = station_groups_all
    if len(station_groups_for_map) > int(state.get(limit_key, 50000)):
        st.warning(
            m("catalog_too_many",count=number(len(station_groups_for_map),locale))
        )
        station_groups_for_map = station_groups_for_map.head(0)

    with map_slot:
        marker_payload = _cached_station_marker_payload(map_cache_key, station_groups_for_map) if not station_groups_for_map.empty else []
        from epw_climate_analyzer.station_highlight import commit_station_map_click
        map_view_epoch = int(state.get(map_view_epoch_key,0))
        map_view_epoch_widget_key = f"{keys['map_prefix']}{map_view_epoch}"
        _r232_map_qualification(namespace)
        base_map, marker_group = station_catalog_persistent_map_layers(
            station_groups_for_map,
            marker_payload=marker_payload,
            # Search/reset changes the component epoch; the mounted Leaflet
            # instance owns subsequent user pan/zoom without a Python override.
            center=default_center,
            zoom=initial_zoom,
            detail_zoom_threshold=int(state.get(zoom_key,8)),
            selected_group_id=selected_group_id,
        )
        st_folium(
            base_map,
            feature_group_to_add=marker_group,
            height=620,
            use_container_width=True,
            returned_objects=["last_object_clicked_tooltip"],
            key=map_view_epoch_widget_key,
            on_change=lambda: commit_station_map_click(
                state, station_groups_for_map, station_group_from_tooltip,
                widget_key=map_view_epoch_widget_key, epoch_key=map_view_epoch_key,
                expected_epoch=map_view_epoch, selection_key=group_key),
        )

    selected_group_matches = station_groups_all[station_groups_all["station_group_id"].astype(str) == str(selected_group_id)]
    selected_group = selected_group_matches.iloc[0] if not selected_group_matches.empty else station_groups_all.iloc[0]
    selected_climates = _cached_catalog_rows_for_station_group(
        map_cache_key,
        str(selected_group.get("station_group_id", "")),
        filtered_catalog,
        selected_group,
    )
    if selected_climates.empty:
        clear_file_selection(state, file_key)
        st.warning(m("no_downloads"))
        return

    with right:
        st.markdown(provider_text(st.session_state, "#### Selected station"))
        st.dataframe(
            table_display(state,pd.DataFrame(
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
            ),label_columns=("Field",)),
            hide_index=True,
            use_container_width=True,
        )

        st.markdown(provider_text(st.session_state, "#### Available climates at this station"))
        selected = select_climate_file(
            st, state, provider_text(state, "Choose climate file"), selected_climates,
            key=file_key,
        )
        if selected is None:
            st.warning(m("no_downloads"))
            return
        show_file_receipt(st, selected, key=file_key)

        st.dataframe(
            table_display(state,pd.DataFrame(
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
            ),label_columns=("Field",)),
            hide_index=True,
            use_container_width=True,
        )

        # Clear the previous acquisition receipt before the full rerun.
        # This prevents a stale success from being rendered alongside a
        # new request's error and keeps the qualification key unique.
        def clear_acquisition_receipt():
            if namespace=="onebuilding":
                state.pop("_r244f_hf3_epw_acquisition",None)
                state["_r246b_epw_request_sequence"]=int(state.get("_r246b_epw_request_sequence",0))+1

        if st.button(action_label, type="primary",key=keys["download"],on_click=clear_acquisition_receipt):
            try:
                with st.spinner(downloading_label):
                    result = download_station_epw(selected)
                source_text = station_provenance_text(
                    selected,
                    final_download_url=result.source_url,
                    archive_name=result.extracted_from,
                )
                on_download(result, source_text, selected)
                if namespace=="onebuilding":
                    state["_r244f_hf3_epw_acquisition"]={"status":"success","station":str(selected.get("station_id","")),
                        "request_sequence":state.get("_r246b_epw_request_sequence",0)}
                st.rerun()
            except Exception as exc:
                if namespace=="onebuilding":
                    state["_r244f_hf3_epw_acquisition"]={"status":"error","station":str(selected.get("station_id","")),
                        "type":type(exc).__name__,"detail":str(exc)[:1000],
                        "request_sequence":state.get("_r246b_epw_request_sequence",0)}
                    import logging
                    logging.getLogger(__name__).exception("EPW catalogue acquisition failed")
                    import os
                    if os.environ.get("IGE_R235Q_EPW_BROWSER")=="1":
                        import json
                        with st.container(key="_r244f_hf3_epw_acquisition"):
                            st.text(json.dumps(state["_r244f_hf3_epw_acquisition"],sort_keys=True))
                st.error(download_error(exc))

    st.info(
        m("catalog_source_note")
    )

def render_interpretation(text: str) -> None:
    """Render an automatic interpretation block below a chart."""
    from epw_climate_analyzer.i18n.ui import ui_text
    st.markdown("#### "+ui_text(st.session_state,"common.automatic_interpretation"))
    st.info(text)


def next_plot_key(prefix: str = "plot") -> str:
    """Return a unique key for Plotly elements within one Streamlit rerun."""
    st.session_state["_plotly_element_counter"] = int(st.session_state.get("_plotly_element_counter", 0)) + 1
    # Page + within-run ordinal avoids unbounded plot widget identities.
    return f"{prefix}_{st.session_state.get(NAVIGATION_KEY,'source')}_{st.session_state['_plotly_element_counter']}"


def render_chart_export_controls(fig, *, exact_export=None, exact_payload=None, exact_only=False) -> None:
    """Prepare only the explicitly requested download, never during chart rendering."""
    from epw_climate_analyzer.exporting import (
        dataframe_to_csv_bytes,figure_export_stem,figure_to_csv_bytes,safe_export_stem,
    )
    from epw_climate_analyzer.p66_memory import require_html_headroom
    # Stable within a rerun, unlike the legacy monotonically increasing plot key.
    ordinal=int(st.session_state.get("_mem_r2_chart_ordinal",0))+1
    st.session_state["_mem_r2_chart_ordinal"]=ordinal
    # The LOD export control has an explicit machine identity independent
    # of page-title whitespace, localization, and legacy widget selections.
    export_key=(f"mem_r2_export_r247d_{ordinal}" if exact_payload is not None
                else f"mem_r2_export_r247c_{ordinal}" if exact_export is not None
                else f"mem_r2_export_{st.session_state.get(NAVIGATION_KEY)}_{ordinal}")
    _, export_col = st.columns([24, 1], gap="small")
    with export_col:
        with st.popover("⇩"):
            st.caption(setting_text(st.session_state,"Export this chart"))
            stem=figure_export_stem(fig)
            options=[] if exact_only else ["Chart data · CSV"]
            filtered=None;active=None
            if exact_payload is not None:
                from epw_climate_analyzer.native_export_stream import export_label,export_note
                from epw_climate_analyzer.i18n import get_locale
                locale=get_locale(st.session_state)
                options[0:0]=["Filtered data · ZIP (CSV)","Filtered data · CSV"]
                st.caption(export_note(locale))
            if exact_payload is None and st.session_state.get(NAVIGATION_KEY)!="Compare Climates":
                filtered=st.session_state.get("_active_filtered_export_df")
                if exact_export is not None:
                    # In the reduced view the default is the authoritative
                    # full filtered export, not the representative vertices.
                    options.insert(0,"Filtered data · CSV")
                    from epw_climate_analyzer.chronological_lod import export_note
                    from epw_climate_analyzer.i18n import get_locale
                    st.caption(export_note(get_locale(st.session_state)))
                elif hasattr(filtered,"to_csv"):options.append("Filtered data · CSV")
                active=get_active_climate_file()
                if active is not None:options.append("Source weather · EPW")
            choice=st.selectbox(setting_text(st.session_state,"Export type"),options,key=export_key+"_type",label_visibility="collapsed",format_func=lambda value:export_label(locale) if exact_payload is not None and value=="Filtered data · ZIP (CSV)" else setting_text(st.session_state,value))
            if st.button(setting_text(st.session_state,"Prepare download"),key=export_key+"_prepare"):
                try:
                    require_html_headroom("Chart download preparation")
                    if exact_payload is not None and choice in ("Filtered data · ZIP (CSV)","Filtered data · CSV"):
                        compressed=choice=="Filtered data · ZIP (CSV)"
                        payload=exact_payload(compressed)
                        filename=f"{stem}_filtered."+("zip" if compressed else "csv")
                        mime="application/zip" if compressed else "text/csv"
                    elif choice=="Chart data · CSV":
                        # LOD chart data are the plotted representative vertices.
                        # Exact full filtered source rows have their own CSV option.
                        payload=figure_to_csv_bytes(fig);filename=f"{stem}.csv";mime="text/csv"
                    elif choice=="Filtered data · CSV":
                        table=exact_export() if exact_export is not None else filtered
                        from epw_climate_analyzer.measured_memory import checkpoint
                        if exact_export is not None:checkpoint("Chronological exact CSV buffer",16*1024**2+len(table)*(48+32*len(table.columns)))
                        payload=dataframe_to_csv_bytes(table);filename=f"{stem}_filtered.csv";mime="text/csv"
                    else:
                        payload=active.payload
                        filename=safe_export_stem(active.name,default="source_weather")+".epw"
                        mime="application/octet-stream"
                    if not payload:st.info(setting_text(st.session_state,"No tabular trace data are available for this figure."))
                    else:
                        require_html_headroom("Chart download buffer")
                        st.download_button(setting_text(st.session_state,"Download"),data=payload,file_name=filename,mime=mime,
                                           key=export_key+"_download",on_click="ignore")
                except Exception as exc:st.error(str(exc))


def render_plot(fig, text: str, *, exact_export=None, exact_payload=None) -> None:
    """Render a Plotly figure, local export control and interpretation."""
    from epw_climate_analyzer.p6_report import INTERPRETATION_KEY
    from epw_climate_analyzer.startup_runtime import begin_phase,end_phase
    from epw_climate_analyzer.figure_interpretation_contract import bind_figure_interpretation
    from epw_climate_analyzer.measured_memory import chart_checkpoint
    chart_checkpoint(fig)
    from epw_climate_analyzer.chart_performance_probe import mark_chart
    mark_chart(fig)
    bind_figure_interpretation(fig,text)
    if exact_payload is not None:render_chart_export_controls(fig,exact_payload=exact_payload)
    elif exact_export is None:render_chart_export_controls(fig)
    else:render_chart_export_controls(fig,exact_export=exact_export)
    st.session_state[INTERPRETATION_KEY]=text
    phase=begin_phase()
    from epw_climate_analyzer.chart_performance_probe import clock,record
    started=clock()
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
        record("chart_presentation_enqueue",started)
    if isinstance(fig.layout.meta,dict) and fig.layout.meta.get("ige_i18n_interpretation_locale","en")!="en":
        from epw_climate_analyzer.i18n import tr
        st.markdown("#### "+tr("common.automatic_interpretation",locale=fig.layout.meta["ige_i18n_interpretation_locale"]))
        st.info(text)
    else:render_interpretation(text)




def render_bioclimatic_report(df: pd.DataFrame, pressure_pa: float = 101325.0) -> None:
    """Render a concise report for the Givoni-Milne bioclimatic overlay."""
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.humidity import zone_report_table,zone_name
    from epw_climate_analyzer.i18n.scientific import hours,number
    locale=get_locale(st.session_state)
    table = givoni_milne_zone_table(df, pressure_pa=pressure_pa)
    st.markdown("#### "+tr("psych.report.heading",locale=locale))
    if table.empty:
        st.info(tr("psych.report.empty",locale=locale))
        return
    top = table.head(3)
    total_tagged = float(table["hours"].sum())
    total_hours = float(table.attrs["valid_hours"])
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
        f"The Givoni-Milne-style strategy with the greatest qualifying duration is **{leader['zone']}** "
        f"with {format_hours(float(leader['hours']))} hours ({float(leader['share_pct']):.1f}% of valid psychrometric duration). "
        f"The zones overlap where multiple bioclimatic strategies are available simultaneously; their durations reveal the seasonal importance of each strategy. "
        f"Across all displayed strategy regions, {format_hours(total_tagged)} zone-hours were detected over {format_hours(total_hours)} valid climate-data hours. "
        "The Givoni-Milne-style regions are approximate climate-space design guides, "
        "not verified occupied-space comfort or energy savings. Opening geometry, "
        "airflow, latent control and building use require independent checks."
    )
    st.dataframe(table.round({"share_pct":1}), hide_index=True, use_container_width=True,column_config={
        "zone":tr("psych.report.zone",locale=locale),"hours":tr("psych.report.duration",locale=locale),
        "share_pct":tr("psych.report.share",locale=locale),
        "design_response":tr("psych.report.response",locale=locale)})

def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Apply the source-neutral global time, month and hour filters.

    The absolute range is the primary filter for EPW, GeoSphere and future
    sources. Chronological is the default temporal basis, so multi-year data keep
    every real month/day/hour distinct. Calendar profile is an explicit opt-in
    that aligns equivalent calendar positions across the selected years.
    """
    from epw_climate_analyzer.i18n.filters import filter_text, filter_option, filter_month, filter_timestamp
    from epw_climate_analyzer.i18n.widgets import localized_selectbox, localized_multiselect
    state=st.session_state
    area=globals().get("_r219_filter_area",st.sidebar)
    panel=globals().get("_r219_filter_panel")
    if panel is None:panel=_sidebar_layout.filter_panel(st,area)
    if df.empty or not isinstance(df.index, pd.DatetimeIndex):
        st.session_state["_active_filtered_export_df"] = df
        return df

    reference_resolution=df.attrs.get("r237_reference_resolution")
    calendar_reference=reference_resolution in ("daily","monthly","annual")
    source_start = pd.Timestamp(df.index.min())
    source_end = pd.Timestamp(df.index.max())
    years = available_years(df)
    _sidebar_layout.restore_filters(st.session_state,source_start,source_end,years)
    panel.caption(
        filter_text(state, "available", start=filter_timestamp(state,source_start), end=filter_timestamp(state,source_end))
    )

    range_mode = localized_selectbox(panel,state,
        filter_text(state,"range"),
        ["All available", "Year", "Custom"],
        format_func=lambda value:filter_option(state,value),
        index=0,
        key="global_data_range_mode",
    )
    ranged = df
    selected_year_value: int | None = None
    start_value = None
    end_value = None
    if range_mode == "Year":
        selected_year = localized_selectbox(panel,state,
            filter_text(state,"year"),
            years,
            index=max(len(years) - 1, 0),
            key="global_data_range_year",
        )
        selected_year_value = int(selected_year)
        ranged = filter_year(df, selected_year_value)
    elif range_mode == "Custom":
        date_cols = panel.columns(2)
        start_date = date_cols[0].date_input(
            filter_text(state,"from_date"),
            value=source_start.date(),
            min_value=source_start.date(),
            max_value=source_end.date(),
            key="global_data_range_start_date",
        )
        end_date = date_cols[1].date_input(
            filter_text(state,"to_date"),
            value=source_end.date(),
            min_value=source_start.date(),
            max_value=source_end.date(),
            key="global_data_range_end_date",
        )
        if calendar_reference:
            from datetime import time
            start_time,end_time=time.min,time.max
        else:
            time_cols = panel.columns(2)
            start_time = time_cols[0].time_input(
                filter_text(state,"from_time"),
                value=source_start.time().replace(tzinfo=None),
                key="global_data_range_start_time",
            )
            end_time = time_cols[1].time_input(
                filter_text(state,"to_time"),
                value=source_end.time().replace(tzinfo=None),
                key="global_data_range_end_time",
            )
        start_value = pd.Timestamp.combine(start_date, start_time)
        end_value = pd.Timestamp.combine(end_date, end_time)
        if start_value > end_value:
            panel.error(filter_text(state,"invalid_range"))
            ranged = df.iloc[0:0].copy()
        else:
            ranged = filter_datetime_range(df, start=start_value, end=end_value)

    ranged_years = available_years(ranged) if not ranged.empty else []
    basis_options = [CHRONOLOGICAL]
    if len(ranged_years) > 1 and reference_resolution in (None, "daily", "monthly"):
        basis_options += [CALENDAR_PROFILE, INTERANNUAL_OVERLAY]
    if state.get("global_time_basis") not in basis_options:
        state["global_time_basis"] = CHRONOLOGICAL
    basis = localized_selectbox(panel,state,
        filter_text(state,"basis"), basis_options,
        format_func=lambda value:filter_option(state,value),
        index=0, key="global_time_basis",
        disabled=len(basis_options)==1,
        help=filter_text(state,"basis_help"),
    )
    # Apply time-basis metadata only to the final filtered frame below.

    # Existing recurring month/hour controls are retained: they now refine the
    # absolute range instead of acting as the only global time filter.
    selected_month_names = list(MONTHS.keys()) if reference_resolution=="annual" else localized_multiselect(panel,state,filter_text(state,"months"), list(MONTHS.keys()), default=list(MONTHS.keys()),key="global_months_hourly_source",format_func=lambda value:filter_month(state,MONTHS[value]))
    selected_hours = (0,23) if calendar_reference else panel.slider(filter_text(state,"hours"), min_value=0, max_value=23, value=(0, 23),key="global_hours_hourly_source")
    months = [MONTHS[m] for m in selected_month_names]
    hours = list(range(selected_hours[0], selected_hours[1] + 1))
    if reference_resolution=="annual":months=list(range(1,13))
    if calendar_reference:hours=list(range(24))
    # For coarse labels these full ranges impose no subperiod restriction.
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
    _sidebar_layout.filter_summary(area,st.session_state["_active_global_filter_spec"],state=state)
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
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.overview import label,number
    locale=get_locale(st.session_state)
    cols=st.columns(4)
    for col,name,value,unit,digits in zip(cols,
        ("Mean dry-bulb temperature","Annual GHI","Mean humidity ratio","Mean wind speed"),
        (df['dry_bulb_temperature_c'].mean(),df['global_horizontal_radiation_wh_m2'].sum()/1000,
         df['humidity_ratio_g_kg'].mean(),df['wind_speed_m_s'].mean()),
        ("°C","kWh/m²","g/kg","m/s"),(1,0,1,1)):
        col.metric(label(name,locale),f"{number(value,locale,digits,grouping=True)} {unit}")


def render_climate_summary_charts(df: pd.DataFrame) -> None:
    from epw_climate_analyzer.extended_visualization import climate_summary_table, climate_summary_figure, climate_summary_interpretation
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.precipitation_final import climate_display,shown,msg
    locale=get_locale(st.session_state)
    table=climate_summary_table(df)
    if table.empty:
        st.info(msg("paired_empty",locale))
        return
    style=st.selectbox(tr("explorer.chart_type",locale=locale),["Walter–Lieth diagram","Climograph","Temperature–precipitation loop"],
                       key="climate_summary_style",format_func=lambda v:shown(v,locale))
    st.caption(msg("paired_rule",locale))
    fig=climate_summary_figure(table,style)
    if locale!="en":render_plot(*climate_display(fig,table,style,locale))
    else:render_plot(fig,climate_summary_interpretation(table,style))
    with st.expander(msg("monthly_table",locale)):
        st.dataframe(table,use_container_width=True,column_config={"dry_bulb_temperature_c":msg("mean_temp",locale),"liquid_precipitation_depth_mm":msg("precip_axis",locale),"samples":msg("samples",locale)} if locale!="en" else None)


def render_extended_variable_chart(df, column, unit, chart_type, *, key_prefix="extended_variable"):
    """Shared P1 explorer controls and physical capability guard."""
    from epw_climate_analyzer.i18n.explorer import explorer_locale, option_label, mark_explorer, ATMOSPHERIC_COLUMNS
    from epw_climate_analyzer.p66_catalogue import LABELS
    from epw_climate_analyzer.i18n.scientific import admitted_locale,mark_narrative
    from epw_climate_analyzer.i18n import tr
    locale=explorer_locale(st.session_state)
    from epw_climate_analyzer.i18n.solar_explorer import SOLAR_COLUMNS,msg as solar_explorer_msg,occurrence_note as solar_occurrence_note,ui_text,validation_message
    solar=column in SOLAR_COLUMNS
    from epw_climate_analyzer.i18n.sky import SKY_COLUMNS,msg as sky_msg
    sky=column in SKY_COLUMNS
    atmospheric=column in ATMOSPHERIC_COLUMNS
    quantity=ATMOSPHERIC_COLUMNS[column][0] if atmospheric else LABELS.get(column,column)
    from epw_climate_analyzer.i18n.precipitation_explorer import PRECIP_COLUMNS
    rain=column in PRECIP_COLUMNS
    from epw_climate_analyzer.i18n.precipitation import msg as rain_msg
    narrative_locale=admitted_locale(df,column,chart_type,locale)
    def display(value):return option_label(value,locale)
    from epw_climate_analyzer.extended_visualization import (
        compatible_types, diurnal_statistics, diurnal_figure, occurrence_table, occurrence_figure,
    )
    if chart_type not in compatible_types(df,column):
        st.info(ui_text("unsupported",locale,"The selected representation requires supported subdaily observations.") if solar or sky or rain else "The selected representation requires supported subdaily observations.")
        return
    if chart_type=="Ridgeline plot":
        from epw_climate_analyzer.ridgeline import ridgeline_figure
        from epw_climate_analyzer.p66_catalogue import LABELS
        grouping=st.selectbox(display("Distribution grouping"),["Monthly","Seasonal"],format_func=display,key=key_prefix+"_ridge_grouping")
        bins=st.slider(display("Common distribution bins"),10,100,40,5,key=key_prefix+"_ridge_bins")
        quantiles=st.checkbox(display("Show median and P05–P95"),value=True,key=key_prefix+"_ridge_quantiles")
        wet_only=(st.radio(display("Distribution basis"),["Wet intervals only","All intervals including dry periods"],horizontal=True,key=key_prefix+"_ridge_wet",format_func=display)=="Wet intervals only" if column=="liquid_precipitation_depth_mm" else False)
        try:
            fig,note=ridgeline_figure(df,column,unit,quantity if atmospheric else LABELS.get(column,column.replace("_"," ")),grouping=grouping,bins=bins,quantiles=quantiles,wet_only=wet_only,locale=narrative_locale)
        except ValueError as exc:
            st.info(validation_message(exc,locale) if solar or sky or rain else str(exc));return
        mark_explorer(fig,locale=locale,quantity=quantity,chart_type=chart_type)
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
        band=st.selectbox(display("Variability band"),["P05–P95","Min–max","None"],index=2,format_func=display,key=key_prefix+"_band")
        table=diurnal_statistics(df,column,[MONTHS[m] for m in months])
        fig=diurnal_figure(table,column,unit,representation=style,centre=centre.lower(),band=band)
        from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
        subset=df.loc[df.index.month.isin([MONTHS[m] for m in months])]
        note=generic_figure_interpretation(subset,fig,"diurnal",domain="",
            column=column,args=(style,centre.lower(),band),locale=narrative_locale)
        mark_explorer(fig,locale=locale,quantity=quantity,chart_type=chart_type)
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
        boundaries=st.text_input((solar_explorer_msg("occurrence_fraction_boundaries",locale) if column=="diffuse_radiation_fraction_pct" else solar_explorer_msg("boundaries",locale,unit=unit)) if solar else f"Positive radiation boundaries [{unit}] (comma-separated)" if radiation else tr("wind.explorer.boundaries",locale=locale) if wind else sky_msg("illuminance_boundaries",locale) if illuminance else rain_msg("depth_boundaries",locale) if depth else display("Class boundaries (comma-separated)") if sky or rain else "Class boundaries (comma-separated)",value=default,key=edge_key,help=solar_explorer_msg("boundaries_input",locale) if solar or sky or rain else None)
        if wind:st.caption(tr("wind.explorer.classes",locale=locale) if locale!="en" else WIND_OCCURRENCE_NOTE)
        if radiation:st.caption(solar_occurrence_note(column,cadence,basis,statistic,locale) if solar and locale!="en" else radiation_occurrence_note(column,cadence,basis=basis,daily_stat=statistic))
        if depth:st.caption(rain_msg("depth_classes",locale))
        if illuminance:st.caption(sky_msg("illuminance_classes",locale) if locale!="en" else ILLUMINANCE_OCCURRENCE_NOTE)
        elif sky and locale!="en":st.caption(sky_msg("cover_classes",locale))
        try:
            class_edges=[float(i.strip()) for i in boundaries.split(",") if i.strip()]
        except ValueError as exc:
            st.info(validation_message(exc,locale,entry=True) if solar or sky or rain else str(exc));return
        try:
            if column=="diffuse_radiation_fraction_pct" and basis=="Days":
                from epw_climate_analyzer.solar_findings import diffuse_fraction_daily_occurrence
                table=diffuse_fraction_daily_occurrence(df,class_edges,daily_stat=statistic)
            else:
                table=occurrence_table(df,column,class_edges,basis=basis,daily_stat=statistic)
        except ValueError as exc:
            st.info(validation_message(exc,locale,fraction=column=="diffuse_radiation_fraction_pct") if solar or sky or rain else str(exc))
            return
        if table.empty:
            st.info(ui_text("no_occurrence",locale,"No complete observations support the selected occurrence basis.") if solar or sky or rain else "No complete observations support the selected occurrence basis.")
            return
        fig=occurrence_figure(table,unit,basis)
        from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
        note=generic_figure_interpretation(df,fig,"occurrence",domain="",
            column=column,args=(basis,statistic),locale=narrative_locale)
        mark_explorer(fig,locale=locale,quantity=quantity,chart_type=chart_type)
        mark_narrative(fig,narrative_locale)
        render_plot(fig,note)


def render_profile_controls(df,column,unit,title,scope,default="Monthly",*,reference_policy=None):
    from epw_climate_analyzer.i18n.explorer import explorer_locale, option_label, mark_explorer
    from epw_climate_analyzer.i18n.solar_explorer import SOLAR_COLUMNS,ui_text
    locale=explorer_locale(st.session_state)
    from epw_climate_analyzer.i18n.precipitation_explorer import PRECIP_COLUMNS
    solar_locale=locale
    def display(value):return option_label(value,locale)
    from epw_climate_analyzer.aggregations import profile_aggregations,profile_representation_options
    from epw_climate_analyzer.charts import time_series_profile_chart
    from epw_climate_analyzer.temporal_filtering import INTERANNUAL_OVERLAY
    from epw_climate_analyzer.canonical_explorer_controls import native_period_label
    if reference_policy:
        periods=list(reference_policy.periods)
        default="Native"
    else:
        periods=list(profile_aggregations(df,column))
    if not periods:raise ValueError("No supported temporal aggregation.")
    key=scope+"_aggregation"
    if st.session_state.get(key) not in periods:st.session_state[key]=default if default in periods else periods[0]
    aggregation=st.selectbox(display("Aggregation"),periods,key=key,
        format_func=lambda value:display(native_period_label(value,reference_policy)),
        disabled=len(periods)==1)
    if reference_policy and df.attrs.get("r237_reference_resolution") in ("daily","monthly") and aggregation!="Native":
        import plotly.graph_objects as go
        from epw_climate_analyzer.measured_canonical import calendar_reference_aggregate
        from epw_climate_analyzer.chart_theme import metric_band_colors
        values=calendar_reference_aggregate(df,column,aggregation)
        statistic=df.attrs["r237_reference_statistic"]
        label={"mean":"Mean","provider_mean":"Mean","min":"Minimum","max":"Maximum","sum":"Total"}[statistic]
        fig=go.Figure(go.Scatter(x=values.index,y=values.values,mode="lines+markers",connectgaps=False,name=display(label),line=dict(color=metric_band_colors(column)[1])))
        fig.update_layout(title=f"{title} · {display(aggregation)} · {display(label)}",yaxis_title=unit,xaxis=dict(type="date",tickformat="%Y" if aggregation=="Annual" else "%Y-%m"))
        st.caption("Complete calendar periods only; missing periods are not reconstructed. Means are weighted by calendar days. Actual period chronology is retained.")
        return fig
    representations=profile_representation_options(df,column,aggregation)
    if reference_policy:
        representations=tuple(x for x in representations if x not in ("Total","Circular mean"))
        if not representations:representations=("Observed values",)
    key=scope+"_profile_representation"
    if st.session_state.get(key) not in representations:st.session_state[key]=representations[0]
    calculated=column=="wet_bulb_temperature_c" and df.attrs.get("calculated_wet_bulb",False)
    def representation_display(value):
        if calculated and value=="Observed values":
            from epw_climate_analyzer.i18n import tr
            return tr("explorer.calculated_values",locale=locale)
        return display(value)
    representation=st.selectbox(display("Representation"),representations,format_func=representation_display,key=key,
        disabled=len(representations)==1)
    if reference_policy:
        pass  # The canonical interpretation carries the scientific limitation.
    elif aggregation=="Native":st.caption(ui_text("native_scope",solar_locale,"Native observations retain their actual timestamps and are not pooled across years."))
    elif time_basis(df)==INTERANNUAL_OVERLAY:
        st.caption(ui_text("yearly_scope",solar_locale,"Each real year is aggregated separately using canonical quantity semantics. Optional envelopes describe the distribution of those yearly values."))
    elif representation=="Total":
        st.caption(ui_text("total_scope",solar_locale,"Sum of valid source interval quantities; calendar profiles average equivalent per-year totals. No missing values are synthesized."))

    native_reference = df.attrs.get("r237_reference_resolution")
    basis = time_basis(df)
    native_profile = (reference_policy and aggregation=="Native" and native_reference in ("daily","monthly") and basis!=CHRONOLOGICAL)
    if native_profile:
        import plotly.graph_objects as go
        from epw_climate_analyzer.temporal_filtering import calendar_position
        from epw_climate_analyzer.chart_theme import metric_band_colors, semantic_color_from_text
        values = pd.to_numeric(df[column],errors="coerce").replace([float("inf"),-float("inf")],float("nan"))
        positions = calendar_position(pd.DatetimeIndex(values.index))
        positions = positions.to_period("M").to_timestamp() if native_reference=="monthly" else positions.normalize()
        fig = go.Figure()
        if basis == CALENDAR_PROFILE and df.attrs.get("r237_reference_statistic") != "direction" and "direction" not in column:
            profile = values.groupby(positions).mean()
            fig.add_scatter(x=profile.index,y=profile.values,name=display("Mean"),mode="lines+markers",connectgaps=False,line=dict(color=metric_band_colors(column)[1],width=1.8))
            note = {"en":"Arithmetic mean of valid native observations at equivalent calendar positions; not a duration-weighted mean.","de":"Arithmetisches Mittel gültiger Beobachtungen gleicher Kalenderpositionen; nicht zeitgewichtet.","ru":"Среднее действительных исходных наблюдений по одинаковым календарным периодам; без взвешивания по длительности.","es":"Media aritmética de observaciones válidas en posiciones equivalentes del calendario; sin ponderación temporal."}
            st.caption(note.get(locale,note["en"]))
        else:
            if basis == CALENDAR_PROFILE:
                st.caption("Directional observations: individual years are shown instead of an arithmetic mean.")
            for year in sorted(set(values.index.year)):
                mask = values.index.year==year
                fig.add_scatter(x=positions[mask],y=values.loc[mask].values,name=str(year),legendgroup=str(int(year)),mode="lines+markers",connectgaps=False,line=dict(color=semantic_color_from_text(str(int(year))),width=1.15),marker=dict(size=3),opacity=.68)
        fig.update_layout(title=f"{title} · {display('Mean') if basis==CALENDAR_PROFILE and df.attrs.get('r237_reference_statistic')!='direction' and 'direction' not in column else 'Interannual overlay'}",yaxis_title=unit,xaxis=dict(type="date",tickformat="%b" if native_reference=="monthly" else "%d %b",range=["2000-01-01","2000-12-31"]))
    else:
        fig=time_series_profile_chart(df,column,aggregation,f"{title} · {aggregation} · {representation}",unit,representation)
    shown_representation="Calculated values" if calculated and representation=="Observed values" else representation
    if shown_representation!=representation:
        fig.update_layout(title=f"{title} · {aggregation} · {shown_representation}")
        fig.update_traces(name=shown_representation)
    if locale!="en" and not native_profile:
        mark_explorer(fig,locale=locale,quantity=title.split(": ",1)[-1],chart_type="Time series / Profile",period=aggregation,representation=shown_representation)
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
    *,
    reference_policy=None,
    variable_specs=None,
    reference_field=None,
) -> None:
    """Render a generic variable explorer with chart-type and aggregation controls."""
    from epw_climate_analyzer.i18n.widgets import localized_selectbox
    from epw_climate_analyzer.i18n.explorer import explorer_locale, option_label, mark_explorer
    from epw_climate_analyzer.i18n import tr
    locale=explorer_locale(st.session_state)
    def display(value):return option_label(value,locale)
    from epw_climate_analyzer.i18n.solar_explorer import ui_text
    solar=title_prefix in ("Solar radiation","Solar surface irradiation")
    sky=title_prefix in ("Sky cover","Illuminance")
    rain=title_prefix in ("Precipitation","Snow cover")
    from epw_climate_analyzer.i18n.precipitation import msg as rain_msg
    solar_locale=locale
    specs=VARIABLES if variable_specs is None else variable_specs
    from epw_climate_analyzer.canonical_explorer_controls import choice,heatmap_options,heatmap_dimensions_for
    categorical=reference_field is not None and reference_field.statistic=="category"
    available_labels = [
        label
        for label in variable_labels
        if specs[label][0] in df.columns
        and (df[specs[label][0]].notna().any() if categorical else
             pd.to_numeric(df[specs[label][0]], errors="coerce").notna().any())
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
    column, unit = specs[variable_label]
    from epw_climate_analyzer.observed_plot_range import measured_plot_frame
    df=measured_plot_frame(df,column)
    if df.empty:return
    chart_types = [
        "Time series / Profile",
        "Heat map",
        "Duration curve",
        "Histogram",
        "Monthly boxplot",
        "Monthly violin plot",
    ]
    from epw_climate_analyzer.extended_visualization import compatible_types, probability_figure, amplitude_figure, hourly_capable
    scope = "explorer_" + title_prefix.lower().replace(" ", "_")
    if reference_policy is None:
        chart_types.extend(compatible_types(df,column))
        if title_prefix.startswith("Temperature") and unit in ("°C","K") and hourly_capable(df):
            chart_types.append("Amplitude")
    else:
        chart_types=list(reference_policy.charts)
    chart_key=scope+"_chart_type"
    old_type=st.session_state.get(chart_key)
    if old_type in ("Profile with min-mean-max ribbon","Middle 90% range with median"):
        st.session_state[scope+"_profile_representation"]="Min–mean–max" if old_type.startswith("Profile") else "P05–median–P95"
        st.session_state[chart_key]="Time series / Profile"
    if st.session_state.get(chart_key) not in chart_types:st.session_state[chart_key]=chart_types[0]
    # The canonical key is deliberately not a Streamlit widget key. The
    # locale-specific view may be cleaned up on navigation; the selection
    # must survive independently and remain valid for the active source.
    chart_type = choice(st,st.session_state,display("Chart type"),chart_types,format_func=display,key=chart_key)
    from epw_climate_analyzer.chart_performance_probe import clock,record
    figure_started=clock()
    if categorical:
        from epw_climate_analyzer.measured_canonical import categorical_figure
        labels={"en":("Category","Number of observations"),"de":("Kategorie","Anzahl der Beobachtungen"),
            "es":("Categoría","Número de observaciones"),"ru":("Категория","Количество наблюдений")}
        fig=categorical_figure(df,reference_field,chart_type,labels.get(locale,labels["en"]))
        fig.update_layout(title=display(variable_label))
        render_plot(fig,reference_policy.interpretation(df[column],locale))
        return chart_type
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
    } and reference_policy is None:
        distribution_basis = st.radio(
            display("Distribution basis"),
            ["Wet intervals only", "All intervals including dry periods"],
            index=0,
            horizontal=True,format_func=display,
            help=rain_msg("distribution_help",locale),
        )
        if distribution_basis == "Wet intervals only":
            wet = pd.to_numeric(df[column], errors="coerce").gt(0.0)
            chart_df = df.loc[wet].copy()
            chart_df.attrs.update(df.attrs)
            if chart_df.empty:
                st.info(rain_msg("wet_empty",locale))
                return
            st.caption(rain_msg("wet_note",locale))
        else:
            st.caption(rain_msg("all_note",locale))
    if chart_type == "Heat map":
        heatmap_periods,_=heatmap_options(reference_policy)
        heatmap_period=choice(st,st.session_state,display("Heat-map aggregation"),heatmap_periods,
                             format_func=display,key=scope+"_heatmap_period")
        compare_options=heatmap_dimensions_for(heatmap_period,reference_policy)
        compare_across=choice(st,st.session_state,display("Compare across"),compare_options,
                              format_func=display,key=scope+"_compare_across")
        if reference_policy is None and compare_across=="Hour of day" and time_basis(df) == CHRONOLOGICAL and is_multiyear(df):
            st.caption(ui_text("chronological_heatmap",solar_locale,"Chronological heat maps keep every real day, week or month in sequence across years. Calendar profile aligns equivalent periods within hour-of-day maps."))
        from epw_climate_analyzer.aggregations import heatmap_scope_statistics,heatmap_has_single_observation_cells
        from epw_climate_analyzer.charts import TEMPERATURE_HEATMAP_COLUMNS
        single=reference_policy.heatmap_single(heatmap_period,compare_across) if reference_policy else heatmap_has_single_observation_cells(df,heatmap_period,compare_across)
        if reference_policy:
            statistic_options=list(reference_policy.heatmap_statistics(column,heatmap_period,compare_across))
        else:
            from epw_climate_analyzer.aggregations import heatmap_statistic_options
            statistic_options=[heatmap_default_statistic(column)] if single else list(heatmap_statistic_options(column))
        preferred=heatmap_default_statistic(column)
        default_statistic = preferred if preferred in statistic_options else statistic_options[0]
        statistic_labels = {
            "P05": "Lower 5% boundary (P05)",
            "P95": "Upper 5% boundary (P95)",
        }
        if single:
            statistic=default_statistic
            if not reference_policy or compare_across=="Hour of day":
                st.caption(ui_text("single_cell",solar_locale,"One source observation per occupied day–hour cell; no statistical reduction is needed."))
        elif len(statistic_options)==1:
            statistic=statistic_options[0]
        else:
            statistic_key=scope+"_statistic"
            if st.session_state.get(statistic_key) not in statistic_options:st.session_state[statistic_key]=default_statistic
            statistic = localized_selectbox(
                st,st.session_state,display("Statistic"),statistic_options,key=statistic_key,
                index=statistic_options.index(default_statistic) if default_statistic in statistic_options else 0,
                format_func=lambda value: display(statistic_labels.get(value,value)),
                help=(tr("sky.cell_help",locale=locale) if sky and locale!="en" else ui_text("cell_help",solar_locale,"The statistic reduces all source observations contributing to a cell. P05–P95 describes the middle 90% of observations. Extensive variables default to Total; state variables default to Mean.")),
            )
        cell_label="Observed value" if single else statistic
        if reference_policy:
            pass  # The scientific explanation belongs to the figure interpretation.
        elif compare_across == "Year":
            st.caption(
                ui_text("year_comparison",solar_locale,"Year comparison preserves real calendar years from the current Data filter even when the global Time basis is Calendar profile.")
            )
        if column in TEMPERATURE_HEATMAP_COLUMNS:
            temperature_thresholds=temperature_thresholds or tuple(st.session_state.get("_p6_temperature_thresholds",(18.,26.)))
            if title_prefix == "Temperature":
                with st.expander(tr("temperature.palette.heading",locale=locale),expanded=False):
                    left,right=st.columns(2)
                    lower=left.slider(tr("temperature.palette.lower",locale=locale),-5.,25.,float(temperature_thresholds[0]),.5,key=scope+"_colour_reference_lower")
                    upper=right.slider(tr("temperature.palette.upper",locale=locale),15.,40.,float(temperature_thresholds[1]),.5,key=scope+"_colour_reference_upper")
                    if lower>upper:
                        st.error(tr("temperature.palette.order",locale=locale))
                        return
                    temperature_thresholds=(lower,upper)
                    st.session_state["_p6_temperature_thresholds"]=temperature_thresholds
                    st.caption(tr("temperature.palette.help",locale=locale))
            st.caption(tr("temperature.palette.note",locale=locale))
        fig = temporal_heatmap_chart(
            df,
            column,
            heatmap_period.lower(),
            compare_across,
            statistic,
            f"{title_prefix}: {variable_label} {heatmap_period.lower()} × {compare_across.lower()} heat map · {cell_label}",
            unit,
            temperature_thresholds=temperature_thresholds if column in TEMPERATURE_HEATMAP_COLUMNS else None,
            **({"matrix_override": reference_policy.heatmap_matrix_for(df,column,heatmap_period,compare_across,statistic)} if reference_policy else {}),
        )
    else:
        if chart_type=="Time series / Profile":
            fig=render_profile_controls(df,column,unit,f"{title_prefix}: {variable_label}",scope,**({"reference_policy":reference_policy} if reference_policy else {}))
        elif chart_type == "Duration curve":
            ascending = st.checkbox(display("Ascending order"), value=False,key=scope+"_ascending")
            direction = "ascending" if ascending else "descending"
            axes=("Probability [%]",) if reference_policy else ("Physical hours","Probability [%]")
            axis_key=scope+"_duration_axis_representation"
            if st.session_state.get(axis_key) not in axes:st.session_state[axis_key]=axes[0]
            axis_representation=st.selectbox(display("Axis representation"),axes,format_func=display,key=axis_key,
                                             disabled=len(axes)==1)
            fig = (probability_figure(chart_df,column,unit,ascending,**({"record_counts":True} if reference_policy else {})) if axis_representation=="Probability [%]"
                   else duration_chart(chart_df, column, f"{title_prefix}: {variable_label} {direction} duration curve", unit, ascending=ascending))
            if len(fig.data):fig.data[0].name=variable_label
            from epw_climate_analyzer.p4_design_charts import add_design_quantiles,supports_design_quantiles,duration_quantile_controls,DESIGN_NOTE
            if reference_policy is None and supports_design_quantiles(chart_df,column):
                percentages=duration_quantile_controls(st,locale=solar_locale)
                if percentages:
                    add_design_quantiles(fig,chart_df,column,unit,ascending=ascending,
                                         percentage=axis_representation=="Probability [%]",percentages=percentages)
                    st.caption(tr("finding.profile.quantile_full",locale=locale) if locale!="en" else DESIGN_NOTE)
        elif chart_type == "Histogram":
            bins = st.slider(display("Histogram bins"), 10, 120, 40,key=scope+"_bins")
            fig = histogram_chart(chart_df, column, f"{title_prefix}: {variable_label} histogram", unit, bins=bins, **({"record_counts":True} if reference_policy else {}))
        elif chart_type == "Monthly violin plot":
            fig = monthly_box_chart(chart_df, column, f"{title_prefix}: {variable_label} monthly violin plot", unit, violin=True)
        else:
            fig = monthly_box_chart(chart_df, column, f"{title_prefix}: {variable_label} monthly boxplot", unit, violin=False)

    record("figure_controls_and_build",figure_started)
    if reference_policy is not None:
        from epw_climate_analyzer.i18n.scientific import mark_narrative
        if chart_type!="Time series / Profile":
            mark_explorer(fig,locale=locale,quantity=variable_label,chart_type=chart_type,
                period=heatmap_period if chart_type=="Heat map" else None,
                comparison=compare_across if chart_type=="Heat map" else None,
                statistic=cell_label if chart_type=="Heat map" else None)
        if chart_type=="Histogram":
            fig.update_yaxes(title_text=reference_policy.record_label(locale))
        mark_narrative(fig,locale)
        note=reference_policy.interpretation(chart_df[column],locale)
        if chart_type=="Heat map":note+=" "+reference_policy.heatmap_note(locale,compare_across,statistic)
        render_plot(fig,note)
        return chart_type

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
    if family.startswith(("Temperature","Humidity","Wind","Solar","Sky","Illuminance","Precipitation","Snow","Atmospheric")):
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
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import msg
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    payloads = list(get_comparison_payloads())
    display = (display_name or name).strip() or name
    duplicate = any(item.get("name") == name and item.get("source") == source for item in payloads)
    if duplicate:
        st.info(m("duplicate",name=display))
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
    from epw_climate_analyzer.universal_comparison import admit_payloads
    admit_payloads(st.session_state,payloads)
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
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import msg
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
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
            st.error(m("load_error",name=str(item.get("display_name",item.get("name",""))),error=str(exc)))
    return datasets


def render_r223_epw_comparison_basket(active_file: ClimateFilePayload | None, *, show_editor=True, unified=False) -> None:
    """Render controls for adding, renaming and removing comparison climates."""
    # The shared catalogue browser owns lazy map dependencies; direct
    # navigation remains safe without first visiting Find climate.

    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import msg
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    if not unified:
        st.subheader(m("selection"))
        st.write(m("intro"))
        st.caption(m("add_intro"))

    col_a, col_b, col_c = st.columns([1, 1, 1])
    with col_a:
        if active_file is not None and st.button(m("add_active"), type="secondary"):
            try:
                add_to_comparison_basket(active_file.name, active_file.payload, active_file.source, active_file.name)
            except ValueError as exc:st.error(str(exc))
            else:st.rerun()
    with col_b:
        if not unified and st.button(m("remove_all"), type="secondary"):
            clear_comparison_basket()
            st.rerun()
    with col_c:
        if not unified:st.write(m("selected",count=str(len(get_comparison_payloads()))))

    if show_editor:
        uploaded = st.file_uploader(
            m("upload"),
            type=["epw"],
            accept_multiple_files=True,
            key="comparison_local_epw_upload",
        )
        if uploaded:
            if st.button(m("add_upload"), type="primary"):
                try:
                    for file in uploaded:
                        add_to_comparison_basket(file.name, file.getvalue(), "Local comparison upload | user-provided EPW | transient session", file.name)
                except ValueError as exc:st.error(str(exc))
                else:st.rerun()

        # Catalogue loading and map dependencies stay opt-in.
        if st.checkbox(m("add_station"),key="comparison_enable_station_browser"):
            try:
                catalog = cached_station_catalog()
            except Exception as exc:
                st.error(m("catalog_error",error=str(exc)))
                catalog = pd.DataFrame()
            if catalog.empty:
                st.warning(m("no_catalog"))
            else:
                def add_selected(result, source_text, selected):
                    display=f"{selected.get('name', result.file_name)} — {selected.get('country', '')}"
                    add_to_comparison_basket(result.file_name, result.payload, source_text, display)

                render_climate_catalogue_browser(
                    catalog, namespace="comparison", on_download=add_selected,
                    action_label=m("download_station"), downloading_label=m("downloading"),
                    download_error=lambda exc:m("station_error",error=str(exc)),
                )

    payloads = get_comparison_payloads()
    if payloads:
        st.markdown("#### "+m("selected_heading"))
        for item in payloads:
            cols = st.columns([3, 4, 1])
            current_name = str(item.get("display_name", item.get("name", "Climate")))
            new_name = cols[0].text_input(m("display_name"), value=current_name, key=f"rename_{item['climate_id']}")
            item["display_name"] = new_name
            cols[1].caption(m("file_source",file=str(item.get("name","")),source=str(item.get("source",""))))
            if cols[2].button(m("remove"), key=f"remove_{item['climate_id']}"):
                remove_from_comparison_basket(str(item["climate_id"]))
                st.rerun()
        save_comparison_payloads(payloads)


# Legacy compatibility installers may replace this alias, never the E9 entry point.
render_comparison_basket_manager=render_r223_epw_comparison_basket


def filter_comparison_climates(climates: list[ClimateDataset], months: list[int], hours: list[int]) -> list[ClimateDataset]:
    """Apply comparison-specific month and hour filters to each climate dataset."""
    filtered: list[ClimateDataset] = []
    for climate in climates:
        data = filter_by_months_and_hours(climate.data, months=months, hours=hours).copy()
        data.attrs.update(climate.data.attrs)
        data.attrs["canonical_native_interval_minutes"]=native_interval_hours(climate.data)*60.
        filtered.append(ClimateDataset(climate.climate_id, climate.display_name, climate.source, climate.epw, data, climate.issues))
    return filtered


def comparison_controls(climates: list[ClimateDataset]) -> tuple[str, str, list[int], list[int]]:
    """Render common comparison controls and return reference, mode, months and hours."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import msg
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    from epw_climate_analyzer.i18n.comparison import shown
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
    reference = c1.selectbox(m("reference"), climate_names, key="comparison_reference")
    display_mode = c2.selectbox(m("mode"), modes, key="comparison_display_mode",format_func=lambda v:shown(v,locale))
    selected_month_names = c3.multiselect(m("months"), list(MONTHS), key="comparison_month_names",format_func=lambda v:shown(v,locale))
    hour_range = st.slider(m("hours"), min_value=0, max_value=23,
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
    """Selected-period summary with metric-specific coverage."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import msg
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    from epw_climate_analyzer.i18n.comparison import shown,table_display
    from epw_climate_analyzer.comparison_summary import summary_ledger,ranking_result
    metrics,coverage=summary_ledger(climates)
    st.subheader(m("summary_metrics"))
    st.caption(m("selected_scope"))
    st.dataframe(table_display(metrics,locale),hide_index=True,use_container_width=True)
    st.download_button(m("summary_csv"),metrics.to_csv(index=False).encode("utf-8"),"climate_comparison_summary.csv","text/csv")
    numeric_columns=[col for col in metrics.columns if pd.api.types.is_numeric_dtype(metrics[col])]
    if not numeric_columns:st.info(m("no_numeric"));return
    default_metric="Annual mean T [°C]" if "Annual mean T [°C]" in numeric_columns else numeric_columns[0]
    metric=st.selectbox(m("rank_metric"),numeric_columns,index=numeric_columns.index(default_metric),key="comparison_summary_metric",format_func=lambda v:shown(v,locale))
    fig,note,cov=ranking_result(metrics,metric,reference_name,coverage=coverage,locale=locale)
    render_plot(fig,note)
    if cov is not None:
        with st.expander(m("coverage_heading"),expanded=False):
            st.dataframe(table_display(cov,locale),hide_index=True,use_container_width=True)


def render_compare_temperature(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render temperature comparison charts."""
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.comparison import shown,msg,number
    from epw_climate_analyzer.i18n.humidity import psych_option
    from epw_climate_analyzer.comparison_profiles import profile_result,duration_result,box_result,heatmap_result,degree_result,season_result,psych_result,T,W,H
    from epw_climate_analyzer.comparison_summary import summary_ledger,ranking_result
    locale=get_locale(st.session_state)
    def label(value):return shown(value,locale)
    def m(key,**values):return msg(key,locale,**values)
    def draw(result):render_plot(result[0],result[1])
    st.subheader(label("Temperature comparison"))
    chart = st.selectbox(
        m("temp_chart"),
        [
            "Monthly temperature profile",
            "Temperature duration curve",
            "Monthly temperature boxplots",
            "Temperature heatmap",
            "Temperature difference heatmap",
            "HDD/CDD comparison",
            "Heating and cooling season timeline",
            "Extreme temperature ranking",
        ],key="compare_temp_chart",format_func=label,
    )
    mode = choose_display_mode(chart, display_mode, len(climates))
    if chart == "Monthly temperature profile":
        statistic=st.selectbox(m("stat"),["mean","p05","p95","min","max"],key="compare_temp_stat",format_func=label)
        draw(profile_result(climates,T,statistic,mode,reference_name,locale=locale))
    elif chart == "Temperature duration curve":
        ascending=st.checkbox(m("ascending"),value=False,key="compare_temp_ascending")
        draw(duration_result(climates,T,ascending,locale=locale))
    elif chart == "Monthly temperature boxplots":
        mode_box=st.radio(m("box_mode"),["Compare climates for selected month","Compare months for selected climate"],horizontal=True,key="compare_box_mode",format_func=label)
        selected_month=st.select_slider(m("selected_month"),options=list(range(1,13)),value=7,key="compare_box_month",format_func=lambda v:tr(f"calendar.month_{v}_long",locale=locale))
        selected_climate=st.selectbox(m("selected_climate"),[c.display_name for c in climates],key="compare_box_climate")
        draw(box_result(climates,T,mode_box,selected_month,selected_climate,locale=locale))
    elif chart == "Temperature heatmap":
        row_group=st.radio(m("period_axis"),["day","week","month"],horizontal=True,key="compare_temp_period",format_func=lambda v:tr("explorer."+v,locale=locale))
        heat_threshold=st.slider(m("heat_threshold"),-5.,25.,18.,.5,key="compare_temp_heat_threshold")
        cool_threshold=st.slider(m("cool_threshold"),15.,40.,26.,.5,key="compare_temp_cool_threshold")
        if heat_threshold>cool_threshold:st.warning(m("invalid_threshold"));return
        draw(heatmap_result(climates,T,row_group,thresholds=(heat_threshold,cool_threshold),locale=locale))
    elif chart == "Temperature difference heatmap":
        targets=[c.display_name for c in climates if c.display_name!=reference_name]
        if not targets:st.warning(m("target_required"));return
        target_name=st.selectbox(m("target"),targets,key="compare_temp_target")
        row_group=st.radio(m("diff_rows"),["day","week","month"],horizontal=True,key="temp_diff_rows",format_func=lambda v:tr("explorer."+v,locale=locale))
        draw(heatmap_result(climates,T,row_group,reference=reference_name,target=target_name,locale=locale))
    elif chart == "HDD/CDD comparison":
        draw(degree_result(climates,reference_name,locale=locale))
    elif chart == "Heating and cooling season timeline":
        heat_base=st.slider(m("heat_base"),5.,25.,18.,.5,key="compare_season_heat")
        cool_base=st.slider(m("cool_base"),18.,35.,26.,.5,key="compare_season_cool")
        if heat_base>cool_base:st.warning(m("invalid_threshold"));return
        draw(season_result(climates,heat_base,cool_base,locale=locale))
    else:
        metric=st.selectbox(m("extreme_metric"),["Annual min T [°C]","Annual max T [°C]","T P01 [°C]","T P99 [°C]","Frost hours [h]","Hot hours >30 °C [h]","Tropical nights [d]"],key="compare_extreme_metric",format_func=label)
        metrics,cov=summary_ledger(climates)
        draw(ranking_result(metrics,metric,reference_name,coverage=cov,locale=locale))


def render_compare_humidity(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Render humidity and psychrometric comparison charts."""
    import numpy as np
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.comparison import shown,msg,number
    from epw_climate_analyzer.i18n.humidity import psych_option
    from epw_climate_analyzer.comparison_profiles import profile_result,duration_result,box_result,heatmap_result,degree_result,season_result,psych_result,T,W,H
    from epw_climate_analyzer.comparison_summary import summary_ledger,ranking_result
    locale=get_locale(st.session_state)
    def label(value):return shown(value,locale)
    def m(key,**values):return msg(key,locale,**values)
    def draw(result):render_plot(result[0],result[1])
    st.subheader(label("Humidity and psychrometric comparison"))
    chart = st.selectbox(
        m("moist_chart"),
        [
            "Humidity ratio monthly profile",
            "Humidity ratio duration curve",
            "Outdoor-air enthalpy duration curve",
            "Psychrometric climate zones",
            "Moisture and latent-load ranking",
        ],key="compare_moist_chart",format_func=label,
    )
    mode = choose_display_mode(chart, display_mode, len(climates))
    if chart == "Humidity ratio monthly profile":
        draw(profile_result(climates,W,"mean",mode,reference_name,locale=locale))
    elif chart == "Humidity ratio duration curve":
        draw(duration_result(climates,W,locale=locale))
    elif chart == "Outdoor-air enthalpy duration curve":
        draw(duration_result(climates,H,locale=locale))
    elif chart == "Psychrometric climate zones":
        chart_type = st.radio(tr("psych.axes",locale=locale), ["T-d", "i-d"], horizontal=True, key="compare_psych_axes")
        representation = st.radio(
            m("representation"),
            ["Climate contour", "Distribution grid", "Points"],
            index=0,
            horizontal=True,
            key="compare_psych_representation",format_func=lambda v:psych_option(v,locale),
            help=tr("psych.representation_help",locale=locale),
        )
        zone_coverage = 0.90
        zone_interior_style = "Density gradient"
        additional_contour_coverages: list[float] = []
        if representation == "Climate contour":
            c1, c2 = st.columns([1, 1.4])
            coverage_pct = int(c1.slider(tr("psych.coverage",locale=locale), 50, 99, 90, 1, key="compare_psych_coverage"))
            zone_coverage = float(coverage_pct) / 100.0
            zone_interior_style = c2.selectbox(
                tr("psych.interior",locale=locale),
                ["Density gradient", "Sparse points", "Solid fill", "Contour only"],
                index=0,
                key="compare_psych_interior",format_func=lambda v:psych_option(v,locale),
            )
            contour_options = list(range(1, coverage_pct))
            contour_defaults: list[int] = []
            selected_levels = st.multiselect(
                tr("psych.additional",locale=locale),
                contour_options,
                default=contour_defaults,
                key="compare_psych_additional_contours",
                help=tr("psych.additional_help",locale=locale),
            )
            additional_contour_coverages = [float(value) / 100.0 for value in selected_levels]
            st.caption(tr("psych.contour_note",locale=locale))
        elif representation == "Distribution grid":
            st.caption(tr("psych.grid_note",locale=locale)+" "+m("grid_note"))

        with st.expander(m("overlays"), expanded=True):
            overlay_c1, overlay_c2 = st.columns(2)
            show_givoni = overlay_c1.checkbox(
                tr("psych.givoni",locale=locale),
                value=True,
                key="compare_psych_show_givoni",
            )
            show_heat_index = overlay_c2.checkbox(
                tr("psych.heat_index",locale=locale),
                value=False,
                key="compare_psych_show_heat_index",
            )

        reference = next((climate for climate in climates if climate.display_name == reference_name), climates[0])
        pressure_values = pd.to_numeric(reference.data.get("atmospheric_station_pressure_pa",pd.Series(np.nan,index=reference.data.index)),errors="coerce").dropna()
        if not pressure_values.empty:
            reference_climate_pressure = float(pressure_values.median())
        else:
            reference_climate_pressure = pressure_from_altitude_m(float(reference.epw.location.elevation_m or 0.0))
        grid_mode = st.selectbox(
            m("pressure_mode"),
            ["reference","standard","custom"],
            index=0,
            key="compare_psych_grid_pressure_mode",format_func=lambda v:m("pressure_reference",name=reference_name) if v=="reference" else m("pressure_standard" if v=="standard" else "pressure_custom"),

        )
        if grid_mode == "standard":
            reference_grid_pressure = DEFAULT_PRESSURE_PA
        elif grid_mode == "reference":
            reference_grid_pressure = reference_climate_pressure
        else:
            reference_grid_pressure = st.number_input(
                m("pressure_pa"),
                min_value=30000.0,
                max_value=120000.0,
                value=float(round(reference_climate_pressure / 100.0) * 100.0),
                step=100.0,
                key="compare_psych_grid_pressure_custom",
            )
        st.caption(m("pressure_note",pressure=number(reference_grid_pressure,locale,0)))

        result = psych_result(
            climates,locale=locale,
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
        draw(result)
    else:
        metric = st.selectbox(m("moist_metric"), ["Mean humidity ratio [g/kg]", "Humidity ratio P95 [g/kg]", "Hours d >10 g/kg [h]", "Hours d <3 g/kg [h]", "Enthalpy P95 [kJ/kg]", "Maximum wet-bulb [°C]", "Dehumidification hours [h]", "Humidification hours [h]"],key="compare_moist_metric",format_func=label)
        metrics,cov=summary_ledger(climates)
        draw(ranking_result(metrics,metric,reference_name,coverage=cov,locale=locale))


def render_compare_solar(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Shared selected-period solar comparison results."""
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.comparison import shown,msg
    from epw_climate_analyzer.comparison_solar_wind import energy_result,irradiance_duration_result,sun_result,poa_result,G,D,F
    from epw_climate_analyzer.comparison_summary import summary_ledger,ranking_result
    locale=get_locale(st.session_state)
    def label(v):return shown(v,locale)
    def m(k):return msg(k,locale)
    st.subheader(m("solar_heading"))
    chart=st.selectbox(m("solar_chart"),["Monthly GHI/DNI/DHI comparison","Radiation duration curve","Sun path","Façade radiation by orientation","Tilt sensitivity","Orientation-tilt heatmap","Solar and shading ranking"],key="compare_solar_chart",format_func=label)
    mode=choose_display_mode(chart,display_mode,len(climates))
    if chart in ("Monthly GHI/DNI/DHI comparison","Radiation duration curve"):
        variable=st.selectbox(m("radiation_variable"),["GHI","DNI","DHI"],key="compare_solar_variable")
        column={"GHI":G,"DNI":D,"DHI":F}[variable]
        result=energy_result(climates,column,mode,reference_name,locale=locale) if chart=="Monthly GHI/DNI/DHI comparison" else irradiance_duration_result(climates,column,locale=locale)
    elif chart=="Sun path":
        dates={"12-21":"dec21","03-21":"mar21","06-21":"jun21"}
        selected=st.multiselect(m("sun_dates"),list(dates),default=list(dates),key="compare_sun_dates",format_func=lambda v:m(dates[v]))
        if not selected:st.info(m("select_dates"));return
        result=sun_result(climates,mode,selected,locale=locale)
    elif chart=="Façade radiation by orientation":
        tilt=st.slider(tr("solar.tilt",locale=locale),0.,90.,90.,5.,key="compare_solar_tilt")
        result=poa_result(climates,"facade",tilt=tilt,locale=locale)
    elif chart=="Tilt sensitivity":
        azimuth=st.slider(tr("solar.azimuth",locale=locale),0.,359.,180.,5.,key="compare_solar_azimuth")
        result=poa_result(climates,"tilt",azimuth=azimuth,locale=locale)
    elif chart=="Orientation-tilt heatmap":
        result=poa_result(climates,"matrix",locale=locale)
    else:
        metric=st.selectbox(m("solar_metric"),["Annual GHI [kWh/m²]","Annual DNI [kWh/m²]","Annual DHI [kWh/m²]","Diffuse share [%]","Shading indicator hours [h]"],key="compare_solar_metric",format_func=label)
        tab,cov=summary_ledger(climates);result=ranking_result(tab,metric,reference_name,coverage=cov,locale=locale)
    render_plot(result[0],result[1])


def render_compare_wind(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Shared wind profile, duration, direction and ranking results."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import shown,msg
    from epw_climate_analyzer.comparison_profiles import profile_result,duration_result,V
    from epw_climate_analyzer.comparison_solar_wind import wind_rose_result
    from epw_climate_analyzer.comparison_summary import summary_ledger,ranking_result
    locale=get_locale(st.session_state)
    def label(v):return shown(v,locale)
    def m(k):return msg(k,locale)
    st.subheader(m("wind_heading"))
    chart=st.selectbox(m("wind_chart"),["Wind speed monthly profile","Wind speed duration curve","Wind rose","Wind ranking"],key="compare_wind_chart",format_func=label)
    mode=choose_display_mode(chart,display_mode,len(climates))
    if chart=="Wind speed monthly profile":result=profile_result(climates,V,"mean",mode,reference_name,locale=locale)
    elif chart=="Wind speed duration curve":result=duration_result(climates,V,locale=locale)
    elif chart=="Wind rose":
        radial=st.radio(m("rose_basis"),["Hours","Percentage"],horizontal=True,key="compare_wind_radial",format_func=label)
        result=wind_rose_result(climates,radial,locale=locale)
    else:
        metric=st.selectbox(m("wind_metric"),["Mean wind speed [m/s]","Wind speed P95 [m/s]","Calm hours <1 m/s [h]","Strong wind hours >8 m/s [h]"],key="compare_wind_metric",format_func=label)
        tab,cov=summary_ledger(climates);result=ranking_result(tab,metric,reference_name,coverage=cov,locale=locale)
    render_plot(result[0],result[1])


def render_compare_natural_ventilation(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.comparison import msg,shown
    from epw_climate_analyzer.comparison_design import nv_result,nv_rank_result
    locale=get_locale(st.session_state)
    def m(k):return msg(k,locale)
    st.subheader(m("d9_nv_heading"))
    c1,c2,c3=st.columns(3)
    low=c1.slider(m("d9_min"),0.,30.,16.,.5,key="e9d_nv_low")
    high=c2.slider(m("d9_max"),10.,40.,26.,.5,key="e9d_nv_high")
    moist=c3.slider(m("d9_moist"),3.,20.,9.,.5,key="e9d_nv_moist")
    if low>high:st.warning(m("d9_invalid"));return
    keys={"monthly":"d9_monthly","heatmap":"d9_heat","difference":"d9_diff_heat","night":"d9_night_monthly","ranking":"d9_rank"}
    view=st.selectbox(m("d9_chart"),list(keys),format_func=lambda v:m(keys[v]),key="e9d_nv_view")
    target=None
    if view=="difference":
        targets=[c.display_name for c in climates if c.display_name!=reference_name]
        if not targets:st.warning(m("d9_two"));return
        target=st.selectbox(m("target"),targets,key="e9d_nv_target")
    if view=="ranking":
        metrics=["Natural ventilation hours [h]","Night flushing hours [h]","Comfort hours [h]","Economizer hours [h]"]
        metric=st.selectbox(m("rank_metric"),metrics,format_func=lambda v:shown(v,locale),key="e9d_nv_metric")
        fig,note,table=nv_rank_result(climates,metric,reference_name,low=low,high=high,moist=moist,locale=locale)
    else:
        fig,note,table=nv_result(climates,view,reference_name,display_mode,low=low,high=high,moist=moist,target=target,locale=locale)
    render_plot(fig,note)
    cols={"Climate":m("climate"),"Month":tr("explorer.month",locale=locale),"hours":m("d9_eligible"),"unknown_hours":m("d9_unknown"),"valid_hours":m("valid_hours"),"selected_hours":m("selected_hours"),"coverage_pct":m("coverage")}
    if "Month" in table and table.Month.isna().all():table=table.drop(columns=["Month"])
    st.dataframe(table.rename(columns=cols),hide_index=True,use_container_width=True)
    st.download_button(m("d9_download"),table.to_csv(index=False).encode("utf-8"),"nv_comparison.csv","text/csv")


def render_compare_passive_hvac(climates: list[ClimateDataset], reference_name: str, display_mode: str) -> None:
    """Compare independent observed-period screens using the shared E7 authority."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.passive_comparison import (
        msg, grouped_result, ranking_result, METRICS,
    )
    from epw_climate_analyzer.residual_findings import passive_matrix_figure
    locale=get_locale(st.session_state)
    def m(k):return msg(k,locale)
    st.subheader(m("heading"))
    chart=st.selectbox(m("chart"),["grouped","monthly","ranking"],
                       key="r223_passive_compare_chart",format_func=m)
    if chart=="grouped":
        fig,note,table=grouped_result(climates,locale=locale)
        render_plot(fig,note)
        st.dataframe(table,hide_index=True,use_container_width=True)
    elif chart=="monthly":
        st.caption(m("selected"))
        for climate in climates:
            st.markdown("#### "+climate.display_name)
            try:fig,note=passive_matrix_figure(climate.data,locale=locale)
            except ValueError:st.info(m("unavailable"));continue
            render_plot(fig,m("selected")+" "+note)
    else:
        metric=st.selectbox(m("metric"),list(METRICS),key="r223_passive_compare_metric",format_func=m)
        fig,note,table=ranking_result(climates,metric,locale=locale)
        render_plot(fig,note)
        st.dataframe(table,hide_index=True,use_container_width=True)


def render_compare_difference(climates: list[ClimateDataset], reference_name: str) -> None:
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.comparison import msg,shown
    from epw_climate_analyzer.comparison_design import VARIABLES,difference_ledger,difference_result,difference_matrix_result
    locale=get_locale(st.session_state)
    def m(k):return msg(k,locale)
    st.subheader(m("difference"))
    targets=[c.display_name for c in climates if c.display_name!=reference_name]
    if not targets:st.warning(m("d9_two"));return
    view=st.radio(m("d9_diff_chart"),["d9_diff_matrix","d9_diff_month","d9_diff_cell"],format_func=m,horizontal=True,key="e9d_diff_view")
    if view=="d9_diff_matrix":
        table=difference_ledger(climates,reference_name)
        st.caption(m("d9_matrix_note"))
        display=table.copy();display["metric"]=display.metric.map(lambda v:shown(v,locale))
        cols={"Climate":m("climate"),"metric":m("d9_metric"),"value":m("d9_value"),"reference_value":m("d9_ref_value"),"delta":m("d9_delta"),"valid_hours":m("valid_hours"),"reference_valid_hours":m("d9_ref_valid"),"selected_hours":m("selected_hours"),"reference_selected_hours":m("d9_ref_selected")}
        st.dataframe(display.rename(columns=cols),hide_index=True,use_container_width=True)
        fig,note=difference_matrix_result(climates,reference_name,locale=locale)
        render_plot(fig,note)
        st.download_button(m("d9_download"),table.to_csv(index=False).encode("utf-8"),"climate_reference_differences.csv","text/csv")
        return
    target=st.selectbox(m("target"),targets,key="e9d_diff_target")
    variable=st.selectbox(m("d9_diff_var"),list(VARIABLES),format_func=lambda v:tr(v,locale=locale),key="e9d_diff_variable")
    period=st.radio(m("diff_rows"),["day","week","month"],format_func=lambda v:tr("explorer."+v,locale=locale),horizontal=True,key="e9d_diff_period") if view=="d9_diff_cell" else None
    fig,note=difference_result(climates,variable,reference_name,target,period,locale=locale)
    render_plot(fig,note)


def render_compare_data_quality(climates: list[ClimateDataset], reference_name: str) -> None:
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import msg
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    from epw_climate_analyzer.i18n.comparison import shown,table_display
    from epw_climate_analyzer.comparison_summary import quality_table,ranking_result
    st.subheader(m("quality_heading"))
    matrix=quality_table(climates)
    st.caption(m("quality_scope"))
    st.dataframe(table_display(matrix,locale),hide_index=True,use_container_width=True)
    st.download_button(m("quality_csv"),matrix.to_csv(index=False).encode("utf-8"),"climate_comparison_data_quality.csv","text/csv")
    metric=st.selectbox(m("quality_metric"),[col for col in matrix.columns if col!="Climate"],key="comparison_quality_metric",format_func=lambda v:shown(v,locale))
    fig,note,_=ranking_result(matrix,metric,reference_name,quality=True,locale=locale)
    render_plot(fig,note)


def render_r223_epw_comparison(active_file: ClimateFilePayload | None, pressure_mode: str, custom_pressure_pa: float | None, active_pressure: float, *, manager=None, measured_records=None) -> None:
    """Render the selected comparison sub-tab, loading only its required data."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.comparison import msg
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    from epw_climate_analyzer.i18n import tr
    from epw_climate_analyzer.i18n.comparison import shown
    from epw_climate_analyzer.comparison_summary import validate_names
    st.header(tr("nav.compare",locale=locale))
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
    if measured_records:labels=labels[:2]
    # Store canonical view identity independently of translated tab labels.
    state=st.session_state
    preferred=state.get("_comparison_active_view","Manage climates" if len(payloads)<2 else "Summary")
    if preferred not in labels:preferred="Manage climates"
    tabs=st.tabs([shown(v,locale) for v in labels],key="comparison_active_tab_"+locale,on_change="rerun",default=shown(preferred,locale))
    active_index=next((i for i,tab in enumerate(tabs) if tab.open),None)
    if active_index is not None:state["_comparison_active_view"]=labels[active_index]
    if tabs[0].open:
        with tabs[0]:
            if manager is None:render_r223_epw_comparison_basket(active_file)
            else:manager()
        return

    active_index = next((i for i, tab in enumerate(tabs) if tab.open), None)
    if active_index is None:
        return
    with tabs[active_index]:
        if measured_records:
            from epw_climate_analyzer import universal_comparison as unified
            unified.render_analysis(st,payloads,measured_records)
            return
        if len(payloads) < 2:
            st.info(m("two"))
            return
        if manager is not None:
            from epw_climate_analyzer.measured_memory import operation
            from epw_climate_analyzer.universal_comparison import working_bytes
            with operation("EPW comparison preparation",working_bytes(state),state=state):
                _ensure_analysis_dependencies(include_solar=True,include_comparison=True)
                climates = load_comparison_datasets(payloads, pressure_mode, custom_pressure_pa)
        else:
            climates = load_comparison_datasets(payloads, pressure_mode, custom_pressure_pa)
        if len(climates) < 2:
            st.warning(m("two_valid"))
            return

        if not validate_names(climates):
            st.warning(m("unique_names"));return
        st.caption(m("comparing",count=str(len(climates))))
        reference_name, display_mode, months, hours = comparison_controls(climates)
        # Preserve the existing memory hotfix's zero-copy full-period path.
        if set(months)!=set(range(1,13)) or set(hours)!=set(range(24)):
            climates = filter_comparison_climates(climates, months=months, hours=hours)
        if any(climate.data.empty for climate in climates):
            st.warning(m("empty_filter"))
            return

        # Comparison captures describe the selected sources, not the unrelated active EPW.
        from epw_climate_analyzer.p6_report import set_context
        import json
        provenance=[{"name":c.display_name,"id":c.climate_id,"source":c.source,"rows":len(c.data),
                     "native minutes":native_interval_hours(c.data)*60,
                     "first":str(c.data.index.min()),"last":str(c.data.index.max())} for c in climates]
        set_context(st.session_state,page="Compare Climates",source="; ".join(c.display_name for c in climates),
                    location="; ".join(str(c.epw.location.city) for c in climates),
                    extra={"compared sources":json.dumps(provenance,ensure_ascii=False,sort_keys=True),
                           "reference":reference_name,"display mode":display_mode,"months":months,"hours":hours,
                           "pressure mode":pressure_mode,"custom pressure":custom_pressure_pa})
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


# Compatibility layers may install a separate legacy/historical route here.
render_compare_climates=render_r223_epw_comparison


def render_calculated_epw_statistics(df: pd.DataFrame, *, source_name=None) -> None:
    """Render the canonical EPW statistics through the Overview locale adapter."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.overview import label,msg,table_display,csv_bytes,chart_display,interpretation,summary_metric_selector,season_grouping_text,formatted_summary_display,extreme_date_display
    from epw_climate_analyzer.i18n.widgets import localized_selectbox
    locale=get_locale(st.session_state)
    def show(value):return label(value,locale)
    st.subheader(show("Calculated EPW statistics"))
    st.caption(show("All metrics below are calculated from the active EPW hourly data and the derived psychrometric, solar-position and decision-indicator columns."))
    from epw_climate_analyzer import website_performance_probe as overview_probe
    started=overview_probe.clock()
    tables=calculated_statistics_tables(df)
    overview_probe.record("Overview statistics tables",started,category="science")
    tab_names=["Dataset","Temperature","Humidity and psychrometrics","Solar and daylight","Wind","Sky, precipitation and snow","Decision indicators","Monthly summary","Seasonal summary","Extreme days"]
    tabs=st.tabs([show(n) for n in tab_names])
    def display(table,name,filename,kind):
        presented=table_display(table,locale,kind=kind)
        visible=formatted_summary_display(presented,table,locale) if kind=="summary" else extreme_date_display(presented,locale,source_name) if kind=="extremes" else presented
        st.dataframe(visible,hide_index=True,use_container_width=True)
        st.download_button(msg("download",locale,section=show(name)),data=csv_bytes(presented,locale),
                           file_name=filename,mime="text/csv",key="r227_download_"+filename,on_click="ignore")
    for tab,name in zip(tabs[:7],tab_names[:7]):
        with tab:
            display(tables[name],name,f"epw_{name.lower().replace(' ','_').replace(',','')}_statistics.csv","metrics")
    for idx,axis,summary,filename in (
        (7,"Month",monthly_climate_summary,"epw_monthly_summary.csv"),
        (8,"Season",seasonal_climate_summary,"epw_seasonal_summary.csv")):
        with tabs[idx]:
            started=overview_probe.clock()
            table=summary(df)
            overview_probe.record("Overview "+axis+" summary",started,category="science")
            if axis=="Season":st.caption(season_grouping_text(df,locale))
            display(table,tab_names[idx],filename,"summary")
            metric=summary_metric_selector(st,st.session_state,table,axis,locale)
            if metric is not None:
                fig=px.bar(table,x=axis,y=metric,title=f"{tab_names[idx]}: {metric}",color_discrete_sequence=[semantic_color_from_text(metric)])
                fig.update_layout(template="plotly_white",xaxis_title=axis,yaxis_title=metric)
                fig=chart_display(fig,table,axis,metric,locale)
                st.plotly_chart(fig,use_container_width=True,config={"displaylogo":False,"scrollZoom":True},key=next_plot_key())
    with tabs[9]:
        started=overview_probe.clock()
        extremes=extreme_day_summary(df)
        overview_probe.record("Overview extreme days",started,category="science")
        mode=localized_selectbox(st,st.session_state,show("Extreme-day ranking"),list(extremes),key="r227_extreme_mode",format_func=show)
        table=extremes[mode].rename_axis("Date").reset_index()
        display(table,mode,f"epw_{mode.lower().replace('-','_').replace(' ','_')}.csv","extremes")
    render_interpretation(interpretation(df,locale))


def render_overview(epw, df: pd.DataFrame, full_df: pd.DataFrame, issues: list[object], *, source_name=None) -> None:
    """Render the localized climate-summary landing dashboard."""
    from epw_climate_analyzer.p6_dashboard import select_overview
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.overview import label,table_display,CHART_FAMILIES,quality
    if select_overview(df,render_plot,location=f"{epw.location.city}, {epw.location.country}",source=source_name or epw.name,reference_df=full_df):
        return
    locale=get_locale(st.session_state)
    def show(value):return label(value,locale)
    st.header(show("EPW Climate Analyzer"))
    st.write(show("Interactive climate-analysis dashboard for architecture and HVAC decision support."))
    metric_cards(df)
    col1,col2=st.columns([1,2])
    with col1:
        st.subheader(show("Location"))
        table=pd.DataFrame(location_summary(epw.location).items(),columns=["Field","Value"])
        st.dataframe(table_display(table,locale,kind="location"),hide_index=True)
    with col2:
        st.subheader(show("Supported chart families"))
        st.markdown("\n".join("- "+show(v) for v in CHART_FAMILIES))
    render_calculated_epw_statistics(df,source_name=source_name or epw.name)
    issue_count=len(issues)
    error_count=sum(1 for issue in issues if getattr(issue,"severity","")=="error")
    st.info(quality(issue_count,error_count,locale))


def _select_domain_analysis(page,options,reference=None):
    from epw_climate_analyzer.canonical_analysis_menu import select_analysis,merge_options
    from epw_climate_analyzer.i18n import get_locale
    modes=merge_options(options,reference.modes if reference is not None else ())
    return select_analysis(st,st.session_state,page,modes,get_locale(st.session_state))

def _reference_explorer(reference,mode,df,*,extras=None):
    if reference is None or mode not in reference.modes:return False
    reference(mode,df,extras=extras)
    return True


def render_temperature(
    df: pd.DataFrame,
    *,
    interval_count_metrics: bool = True,
    ground_source_label: str | None = None,
    ground_native_df: pd.DataFrame | None = None,
    reference=None,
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
    from epw_climate_analyzer.ground_temperature import measured_ground_depths
    has_ground_measurement = any(
        pd.to_numeric(measured_ground_source[column], errors="coerce").notna().any()
        for column,_ in measured_ground_depths(measured_ground_source.columns)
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
    if not chart_options and reference is None:
        st.info(tr("temperature.no_observations",locale=locale))
        return
    chart_group = _select_domain_analysis("Temperature",chart_options,reference)
    if chart_group=="Temperature variable explorer" and _reference_explorer(reference,chart_group,df):return

    if chart_group == "Ground temperature":
        if "Ground temperature" not in chart_options and _reference_explorer(reference,chart_group,df):return
        render_ground_temperature_page(
            df,
            source_label=ground_source_label or "Calculated from outdoor dry-bulb temperature",
            native_df=ground_native_df,
            reference=reference if reference is not None and "Ground temperature" in reference.modes else None,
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
        from epw_climate_analyzer.i18n.formatting import format_date
        typical = df.attrs.get("canonical_calendar_mode")=="typical_year" or "tmy" in str(getattr(st.session_state.get("active_climate_file"),"name","")).lower()
        def daily_display(table):
            result=table.copy().dropna(how="all")
            result.insert(0,tr("overview.label_046",locale=locale),[format_date(t,locale=locale,include_year=not typical) for t in result.index])
            return result.rename(columns={c:tr(f"overview.label_{k}",locale=locale) for c,k in (("mean",127),("min",128),("max",129))}).round(1)
        col1.markdown("**"+tr("overview.label_121",locale=locale)+"**")
        col2.markdown("**"+tr("overview.label_120",locale=locale)+"**")
        col1.dataframe(daily_display(hottest), use_container_width=True,hide_index=True)
        col2.dataframe(daily_display(coldest), use_container_width=True,hide_index=True)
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
    representation="Period totals"
    if metric=="Degree-hours":
        representation=st.radio(msg("common.representation"),["Period totals","Cumulative annual profile"],horizontal=True,key="r221_degree_representation",format_func=lambda value:representation_label(value,locale))
    if representation=="Cumulative annual profile":
        aggregation_col.caption(msg("temperature.degree.month_end"))
        from epw_climate_analyzer.cumulative_resources import degree_profile
        try:render_plot(*degree_profile(df,heating_indoor_c=heating_indoor,heating_limit_c=heating_limit,cooling_indoor_c=cooling_indoor,cooling_limit_c=cooling_limit,locale=locale))
        except ValueError as exc:st.info(str(exc))
        return
    aggregation = aggregation_col.selectbox(
        msg("common.aggregation"),
        ["Daily", "Weekly", "Monthly", "Seasonal", "Annual"],
        format_func=lambda value:period_label(value,locale),
        index=2,
        key="degree_metric_aggregation",
    )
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
    from epw_climate_analyzer.degree_metrics import degree_result
    fig,note=degree_result(df,table,locale=locale)
    if fig is None:st.info(note);return
    st.caption(msg("temperature.degree.caption"))
    render_plot(fig,note)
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


def render_humidity(df: pd.DataFrame, pressure_pa: float, *, interval_count_metrics: bool = True, reference=None, full_df=None, cyclic=False) -> None:
    """Render humidity and psychrometric charts."""
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.humidity import analysis_label,psych_option,psych_display
    locale=get_locale(st.session_state)
    def msg(key):return tr(key,locale=locale)
    def display(value):return psych_option(value,locale)
    psych_page = st.session_state.get("climate_analyzer_navigation") == "Psychrometrics"
    st.header(msg("nav.psychrometrics" if psych_page else "nav.humidity"))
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
    if psych_page:
        import numpy as np
        # Admit by physical operands, never by provider or generated/EPW identity.
        def has_joint_state(frame, columns):
            if frame is None or not all(c in frame for c in columns):
                return False
            values = frame[list(columns)].apply(pd.to_numeric, errors="coerce")
            return bool(np.isfinite(values.to_numpy(dtype=float)).all(axis=1).any())
        core = ("dry_bulb_temperature_c", "humidity_ratio_g_kg", "moist_air_enthalpy_kj_kg")
        chart_options = []
        if has_joint_state(df, core) and np.isfinite(pressure_pa) and pressure_pa > 0:
            chart_options.extend(["Psychrometric chart", "Psychrometric scatter relationships"])
            if interval_count_metrics and has_joint_state(full_df, core):
                chart_options.insert(1, "Climate-conditioned strategy fields")
        if not chart_options:
            st.info("Psychrometric analysis requires coincident dry-bulb temperature, humidity ratio, enthalpy and valid pressure.")
            return
        if st.session_state.get("r250_psych_analysis") not in chart_options:
            st.session_state.pop("r250_psych_analysis", None)
        chart_group = st.selectbox(tr("explorer.chart_type",locale=locale), chart_options, key="r250_psych_analysis", format_func=lambda v: analysis_label(v,locale))
    else:
        chart_options = [v for v in chart_options if v not in {"Psychrometric chart","Psychrometric scatter relationships"}]
        chart_group = _select_domain_analysis("Humidity and Psychrometrics",chart_options,reference)
    if chart_group == "Climate-conditioned strategy fields":
        from bioclimatic.ui import render_fields
        render_fields(full_df, df, pressure_pa, locale, cyclic=cyclic)
        return
    if chart_group == "Bioclimatic zones and strategies":
        render_bioclimatic_report(df, pressure_pa=pressure_pa)
        return
    if chart_group == "Humidity variable explorer":
        if _reference_explorer(reference,chart_group,df):return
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
            z1, z2, z3 = st.columns([1, 1, 1])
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
            selected_levels = z3.multiselect(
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
            d_max_default = max(20.0, float(df["humidity_ratio_g_kg"].max()) * 1.1)
            h_min = float(df["moist_air_enthalpy_kj_kg"].min())
            h_max = float(df["moist_air_enthalpy_kj_kg"].max())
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
                -50.0,
                140.0,
                (float(max(-50, int(h_min // 10 * 10))), float(min(140, int(h_max // 10 * 10 + 20)))),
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
        note=humidity_figure_interpretation(report_df,fig,"psychrometric",title=f"Psychrometric · {chart_type} · {representation}",locale=locale,show_overlay=show_givoni)
        from epw_climate_analyzer.aggregations import finite_observations
        xcol,ycol,xlim,ylim=("humidity_ratio_g_kg","moist_air_enthalpy_kj_kg",d_limits,h_limits) if chart_type=="i-d" else ("dry_bulb_temperature_c","humidity_ratio_g_kg",t_limits,d_limits)
        x,y=finite_observations(report_df[xcol]),finite_observations(report_df[ycol])
        paired=x.notna()&y.notna()
        excluded=int((paired&~(x.between(*xlim)&y.between(*ylim))).sum())
        if excluded:
            from epw_climate_analyzer.i18n.formatting import format_number
            note+=" "+tr("psych.axis_excluded",locale=locale,count=format_number(excluded,locale=locale,decimals=0,grouping=True),total=format_number(int(paired.sum()),locale=locale,decimals=0,grouping=True))
        render_plot(psych_display(fig,locale,chart_type,representation),note)
        if show_givoni:
            render_bioclimatic_report(report_df, pressure_pa=pressure_pa)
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
        from epw_climate_analyzer.i18n.humidity import humidity_option,moisture_display,append_title_details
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
        from epw_climate_analyzer.aggregations import threshold_observations
        if mode == "Below dry-air threshold":
            condition = threshold_observations(df["humidity_ratio_g_kg"], d_low, above=False, lower=0)
        elif mode == "Above humid-air threshold":
            condition = threshold_observations(df["humidity_ratio_g_kg"], d_high, lower=0)
        else:
            condition = threshold_observations(df["relative_humidity_pct"], 80., lower=0, upper=100)
        counts = threshold_count_by_period(df, condition, aggregation, label="hours")
        fig = threshold_bar_chart(counts, f"Moisture threshold hours: {mode}")
        from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
        quantity= "relative_humidity_pct" if mode=="Relative humidity above 80%" else "humidity_ratio_g_kg"
        threshold=(80. if mode=="Relative humidity above 80%" else
                   d_low if mode=="Below dry-air threshold" else d_high)
        comparator="<" if mode=="Below dry-air threshold" else ">"
        note=humidity_figure_interpretation(df,fig,"threshold",column=quantity,args=(threshold,comparator),locale=locale)
        fig=moisture_display(fig,locale,"humidity.threshold.title",mode=humidity_option(mode,locale))
        threshold_unit="%" if quantity=="relative_humidity_pct" else "g/kg dry air"
        append_title_details(fig,f" · {comparator} {threshold:g} {threshold_unit}")
        render_plot(fig,note)
    else:
        from epw_climate_analyzer.i18n.humidity import humidity_option
        from epw_climate_analyzer.i18n.temperature_specific import mark_specific
        from epw_climate_analyzer.i18n.explorer import label
        view=st.selectbox(tr("common.representation",locale=locale),["Scatter","Joint probability density"],key="p4_humidity_relation",format_func=lambda v:humidity_option(v,locale))
        from epw_climate_analyzer.relationship_findings import VARS as PAIRED_VARS
        admitted=set(PAIRED_VARS.values())
        available=[name for name,(col,_) in VARIABLES.items() if col in admitted and col in df and df[col].notna().any()]
        if len(available)<2:
            st.info(tr("extended.two_quantities",locale=locale))
            return
        x_options=[v for v in ("Dry-bulb temperature","Dew-point temperature","Humidity ratio","Moist-air enthalpy") if v in available]
        x_options+= [v for v in available if v not in x_options]
        y_options=[v for v in ("Humidity ratio","Relative humidity","Moist-air enthalpy","Wet-bulb temperature") if v in available]
        y_options+= [v for v in available if v not in y_options]
        x_label = st.selectbox(tr("humidity.relation.x",locale=locale),x_options,key="r223_humidity_x",format_func=lambda v:label(v,locale))
        y_label = st.selectbox(tr("humidity.relation.y",locale=locale),y_options,key="r223_humidity_y",format_func=lambda v:label(v,locale))
        x, x_unit = VARIABLES[x_label]
        y, y_unit = VARIABLES[y_label]
        if x==y:
            st.info(tr("humidity.relation.distinct",locale=locale))
            return
        if view=="Joint probability density":
            from epw_climate_analyzer.relationship_findings import joint_chart
            bins=st.slider(tr("humidity.relation.bins",locale=locale),10,60,25,5,key="p4_density_bins_True")
            try:render_plot(*joint_chart(df,x,y,style="density",bins=bins,locale=locale))
            except ValueError as exc:st.info(str(exc))
            return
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
    """Render the canonical albedo scenario and source diagnostics below the chart."""
    from epw_climate_analyzer.runtime_module_guard import ensure_current_solar_runtime
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.solar_final import msg,albedo_number
    from epw_climate_analyzer.i18n.scientific import hours
    locale=get_locale(st.session_state)
    def text(key,**values):return msg(key,locale,**values)
    def n(value,decimals=3):return albedo_number(value,locale,decimals)
    solar_module=ensure_current_solar_runtime()
    report=solar_module.albedo_source_diagnostics(df)
    options=["standard","custom"]
    if report is not None and report["valid_count"]>0:options.insert(1,"source")
    st.subheader(text("albedo_heading"))
    if st.session_state.get("solar_ground_albedo_mode") not in options:
        st.session_state.pop("solar_ground_albedo_mode",None)
    mode=st.selectbox(text("albedo_model"),options,index=0,format_func=lambda key:text("albedo_"+key),
                      key="solar_ground_albedo_mode",help=text("albedo_help"))
    if report is not None:
        if report["valid_count"]:
            st.caption(text("albedo_stats",mean=n(report["mean"]),min=n(report["minimum"]),max=n(report["maximum"]),
                            dominant=n(report["dominant_value"]),count=hours(report["dominant_count"],locale),valid=hours(report["valid_count"],locale)))
            if report["high_fraction"]>=.80:
                st.warning(text("albedo_high",count=hours(report["high_count"],locale),valid=hours(report["valid_count"],locale),share=n(100*report["high_fraction"],1)))
        if report["invalid_count"]:st.warning(text("albedo_invalid",count=hours(report["invalid_count"],locale)))
        if report["missing_count"]:st.caption(text("albedo_missing",count=hours(report["missing_count"],locale)))
    if mode=="source":st.caption(text("albedo_source_note"));return
    if mode=="custom":
        value=float(st.number_input(text("albedo_input"),min_value=0.,max_value=1.,value=float(solar_module.DEFAULT_ALBEDO),step=.01,key="solar_custom_ground_albedo"))
        st.caption(text("albedo_fixed",value=n(value,2)));return
    st.caption(text("albedo_default"))


def render_sun_path(df: pd.DataFrame, *, shading_geometry=None) -> None:
    """One chart selector for the polar, technical and 3D solar views."""
    from epw_climate_analyzer.sun_path_views import available_radiation_fields,solar_reference,sunpath_figure
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.sunpath import label,msg,reference_caption
    locale=get_locale(st.session_state)
    def shown(value):return label(value,locale)
    def text(key):return msg(key,locale)

    chart_types = ["2D sun-path diagram", "Technical sun-path diagram", "3D sun-path diagram"]
    if shading_geometry is not None:
        chart_types = chart_types[:2]
    if st.session_state.get("solar_sun_path_chart_type") == "Sun path with radiation":
        st.session_state["solar_sun_path_chart_type"] = "2D sun-path diagram"
    chart_type = st.selectbox(shown("Chart type"), chart_types,format_func=shown,
                              key="shading_sun_path_chart_type" if shading_geometry is not None else "solar_sun_path_chart_type")
    reference = solar_reference(df)
    if reference is not None:
        st.caption(reference_caption(reference,locale))
    style={"2D sun-path diagram":"2D","Technical sun-path diagram":"Technical","3D sun-path diagram":"3D"}[chart_type]
    thermal_available=all(c in df and df[c].notna().any() for c in ("dry_bulb_temperature_c","solar_azimuth_deg","solar_elevation_deg"))
    colour="None";cold,warm=18.,26.;inverted=False;hide_zero=False;show_cube=True
    if style=="2D":
        fields={name:column for column,name in available_radiation_fields(df)}
        quantity=st.selectbox(shown("Radiation quantity"),["None",*fields],index=0,
                              key="solar_sun_path_radiation_quantity",format_func=shown)
        if quantity in fields:
            colour=fields[quantity]
            hide_zero=st.checkbox(shown("Hide zero radiation values"),value=False,key="solar_path_hide_zero")
        elif thermal_available:
            colour=st.selectbox(shown("Colour mapped quantity"),["None","Outdoor temperature","Solar benefit / risk"],
                                key="solar_sun_path_thermal_colour",format_func=shown)
        inverted=st.checkbox(shown("Invert radial axis"),value=False,key="solar_path_invert",help=text("invert_help"))
    elif style=="Technical" and thermal_available:
        colour=st.selectbox(shown("Colour mapped quantity"),["None","Outdoor temperature","Solar benefit / risk"],
                            key="technical_sun_thermal",format_func=shown)
    elif style=="3D":
        show_cube=st.checkbox(shown("Show cube"),value=True,key="solar_sun_path_show_cube")
        st.caption(text("turntable"))
    if colour=="Solar benefit / risk":
        cold=st.number_input(shown("Cold threshold [°C]"),value=18.,key="sun_cold_threshold" if style=="2D" else "technical_sun_cold")
        warm=st.number_input(shown("Hot threshold [°C]"),value=26.,key="sun_warm_threshold" if style=="2D" else "technical_sun_warm")
        if cold>warm:
            st.warning(tr("solar.invalid_thresholds",locale=locale))
            return
    if shading_geometry is not None:st.caption(text("mask_help"))
    fig,note=sunpath_figure(df,style,colour,inverted=inverted,cold=cold,warm=warm,hide_zero=hide_zero,
                           show_cube=show_cube,shading_geometry=shading_geometry,locale=locale)
    render_plot(fig,note)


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
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.shading_geometry import msg,shown
    locale=get_locale(st.session_state)
    def m(k):return msg(k,locale)
    cols=st.columns(3)
    facade=cols[0].number_input(m("az"),0.,359.,180.,5.,key=prefix+"_az")
    width=cols[1].number_input(m("width"),.1,20.,2.,.1,key=prefix+"_w")
    height=cols[2].number_input(m("height"),.1,20.,1.5,.1,key=prefix+"_h")
    c=st.columns(3)
    overhang=c[0].number_input(m("overhang_depth"),0.,10.,.6,.1,key=prefix+"_oh")
    left=c[1].number_input(m("left_depth"),0.,10.,0.,.1,key=prefix+"_lf")
    right=c[2].number_input(m("right_depth"),0.,10.,0.,.1,key=prefix+"_rf")
    geometry=dict(facade=facade,width=width,height=height,overhang=overhang,left_fin=left,right_fin=right)
    from epw_climate_analyzer.shading_sketch import window_shading_sketch
    st.caption(m("convention"))
    from epw_climate_analyzer.shading_findings import shading_mask_interpretation
    from epw_climate_analyzer.architectural_shading import window_geometry_3d
    view=st.radio(m("view"),["Interactive 3D","Plan and elevation"],horizontal=True,key=prefix+"_geometry_view",format_func=lambda v:shown(v,locale))
    preview=window_geometry_3d(locale=locale,**geometry) if view=="Interactive 3D" else window_shading_sketch(locale=locale,**geometry)
    st.plotly_chart(preview,use_container_width=True,
                    key=prefix+"_geometry_sketch_"+view,config={"displaylogo":False,"scrollZoom":True})
    st.caption(shading_mask_interpretation(geometry,locale=locale))
    return geometry


def _solar_temperature_selection(df,prefix):
    if "dry_bulb_temperature_c" not in df or not pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce").notna().any():
        return df
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.solar_final import label
    locale=get_locale(st.session_state)
    def shown(value):return label(value,locale)
    selection=st.selectbox(shown("Thermal classification"),["All conditions","Cold conditions","Intermediate conditions","Hot conditions"],key=prefix+"_thermal",format_func=shown)
    if selection=="All conditions":return df
    c1,c2=st.columns(2)
    cold=c1.number_input(shown("Cold threshold [°C]"),value=18.,key=prefix+"_cold")
    warm=c2.number_input(shown("Hot threshold [°C]"),value=26.,key=prefix+"_warm")
    if cold>warm:
        st.warning(tr("solar.invalid_thresholds",locale=locale))
        return df.iloc[:0]
    t=pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce")
    mask={"Cold conditions":t<cold,"Intermediate conditions":t.between(cold,warm),"Hot conditions":t>warm}[selection]
    out=df.loc[mask].copy()
    out.attrs.update(df.attrs)
    out.attrs["canonical_native_interval_minutes"]=native_interval_hours(df)*60
    return out


def render_sky_radiation_distribution(df):
    from epw_climate_analyzer.sky_distribution import available_quantities,cumulative_sky
    from epw_climate_analyzer.solar_analysis_views import sky_analysis
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.solar_final import label,msg,error
    from epw_climate_analyzer.i18n.scientific import hours
    locale=get_locale(st.session_state)
    def shown(value):return label(value,locale)
    options=available_quantities(df)
    if not options:
        st.info(msg("sky_missing",locale))
        return
    quantity=st.selectbox(shown("Radiation component"),options,index=options.index("Total") if "Total" in options else 0,key="sky_patch_quantity",format_func=shown)
    style=st.selectbox(shown("Chart type"),["2D hemisphere","3D dome"],key="sky_patch_style",format_func=shown)
    show_compass=st.checkbox(shown("Show compass"),value=True,key="sky_dome_compass") if style=="3D dome" else True
    if style=="3D dome":st.caption(msg("compass_help",locale))
    resolution=st.selectbox(shown("Sky resolution"),["Tregenza 145","Reinhart 577"],key="sky_patch_resolution")
    models=["Isotropic"]
    if quantity!="Direct" and "direct_normal_radiation_wh_m2" in df and df["direct_normal_radiation_wh_m2"].notna().any():
        models.append("Perez 1993 (research)")
    model=st.selectbox(shown("Diffuse sky model"),models,key="sky_patch_model",format_func=shown)
    data=_solar_temperature_selection(df,"sky_patch")
    if model!="Isotropic":st.warning(msg("perez_warning",locale))
    try:
        table=cumulative_sky(data,mf=1 if resolution.startswith("Tregenza") else 2,quantity=quantity,model=model)
    except ValueError as exc:
        st.info(error(exc,locale));return
    st.caption(msg("sky_intervals",locale,valid=hours(table.attrs["valid_intervals"],locale),selected=hours(table.attrs["selected_intervals"],locale)))
    render_plot(*sky_analysis(table,quantity,style,model,show_compass=show_compass,locale=locale))
    st.download_button(msg("sky_csv",locale),table.to_csv().encode("utf-8"),"sky_patch_irradiation.csv","text/csv",key="sky_patch_csv")


def render_shading_analysis(df,ground_albedo,*,geometry):
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.shading_performance import msg
    from epw_climate_analyzer.shading_findings import monthly_shading_result
    locale=get_locale(st.session_state)
    st.caption(msg("analytical",locale))
    data=_solar_temperature_selection(df,"shading_condition")
    if data.empty:
        st.info(msg("no_thermal",locale));return
    albedo=ground_albedo.reindex(data.index) if isinstance(ground_albedo,pd.Series) else ground_albedo
    cold=st.session_state.get("shading_condition_cold",18.) if st.session_state.get("shading_condition_thermal")!="All conditions" else 18.
    hot=st.session_state.get("shading_condition_warm",26.) if st.session_state.get("shading_condition_thermal")!="All conditions" else 26.
    try:fig,note,_=monthly_shading_result(data,geometry=geometry,albedo=albedo,cold_c=cold,hot_c=hot,locale=locale)
    except ValueError:st.info(msg("no_paired",locale));return
    render_plot(fig,note)


def render_temporal_shading(df,*,geometry,has_energy):
    from epw_climate_analyzer.shading_temporal import AREA,ENERGY,REDUCTION,DEVICES,TOTAL_DEVICE,temporal_shading_tables,rose_result
    from epw_climate_analyzer.shading_calendar import (OCCURRENCE,DEFAULT_THRESHOLD,shading_frame,
        shading_statistics,calendar_result,profiles_result,FIELD)
    from epw_climate_analyzer.aggregations import heatmap_has_single_observation_cells
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.shading_temporal import msg,shown,month
    from epw_climate_analyzer.i18n.shading_performance import msg as performance_msg
    locale=get_locale(st.session_state)
    def label(v):return shown(v,locale)
    data=_solar_temperature_selection(df,"shading_temporal_condition")
    if data.empty:st.info(performance_msg("no_thermal",locale));return
    metrics=[AREA,OCCURRENCE]+([ENERGY,REDUCTION] if has_energy else [])
    if st.session_state.get("shading_temporal_metric") not in metrics:st.session_state["shading_temporal_metric"]=AREA
    metric=st.selectbox(label("Quantity"),metrics,key="shading_temporal_metric",format_func=label)
    charts=["Heat map"]+(["Monthly hourly profiles"] if metric in (AREA,OCCURRENCE) else [])+(["Monthly rose"] if metric!=OCCURRENCE else [])
    if st.session_state.get("shading_temporal_chart") not in charts:st.session_state["shading_temporal_chart"]=charts[0]
    chart=st.selectbox(label("Chart type"),charts,key="shading_temporal_chart",format_func=label)
    threshold=st.number_input(msg("threshold",locale),1.,100.,DEFAULT_THRESHOLD,1.,key="shading_occurrence_threshold") if metric==OCCURRENCE else DEFAULT_THRESHOLD
    device=st.selectbox(label("Shading device"),[TOTAL_DEVICE,*DEVICES],key="shading_temporal_device",format_func=label) if chart!="Monthly rose" else TOTAL_DEVICE
    try:
        if chart=="Monthly rose":
            years=available_years(data)
            if len(years)>1:data=filter_year(data,st.selectbox(label("Analysis year"),years,index=len(years)-1,key="shading_temporal_year"))
            monthly,cells=temporal_shading_tables(data,geometry=geometry,metric=metric)
            if not monthly[TOTAL_DEVICE].notna().any():st.info(msg("no_intervals",locale));return
            fig,interpretation,table=rose_result(monthly,metric,year=data.index.year[0],locale=locale)
        else:
            frame=shading_frame(data,geometry=geometry,metric=metric,device=device,threshold=threshold)
            if chart=="Monthly hourly profiles":
                months=sorted(set(data.index.month))
                selected=st.multiselect(msg("months",locale),months,default=[m for m in (1,4,7) if m in months] or months[:3],format_func=lambda m:month(m,locale,True),key="shading_profile_months")
                if not selected:st.info(msg("select_months",locale));return
                fig,interpretation,table=profiles_result(frame,metric,selected,device=device,threshold=threshold,locale=locale)
            else:
                # Keep the period preference independently of the widget's
                # lifecycle (e.g. switching metric, chart or source).
                period_key="shading_calendar_period"
                period_saved="_shading_calendar_period_preference"
                periods=["Day","Week","Month"]
                if st.session_state.get(period_key) not in periods:
                    previous=st.session_state.get(period_saved,"Day")
                    st.session_state[period_key]=previous if previous in periods else "Day"
                period_label=st.radio(label("Heat-map aggregation"),periods,horizontal=True,key=period_key,format_func=label)
                st.session_state[period_saved]=period_label
                period=period_label.lower()
                dim_key="shading_calendar_dimension"
                dimensions=["Hour of day","Year"]
                if st.session_state.get(dim_key) not in dimensions:st.session_state[dim_key]=dimensions[0]
                dim=st.radio(label("Compare across"),dimensions,horizontal=True,key=dim_key,format_func=label)
                stats=shading_statistics(frame,metric,period,dim)
                stat_key="shading_calendar_stat"
                if len(stats)==1:stat=stats[0]
                else:
                    if st.session_state.get(stat_key) not in stats:st.session_state[stat_key]=stats[0]
                    stat=st.selectbox(label("Statistic"),stats,key=stat_key,format_func=label)
                if heatmap_has_single_observation_cells(frame,period,dim):st.caption(msg("single",locale))
                fig,interpretation,table=calendar_result(frame,metric,period,dim,stat,device=device,threshold=threshold,locale=locale)
        render_plot(fig,interpretation)
        st.download_button(msg("csv",locale),table.to_csv().encode("utf-8"),"shading_data.csv","text/csv",key="shading_temporal_csv")
    except ValueError as exc:st.info(str(exc) if locale=="en" else msg("invalid",locale))


def render_shading_design(df: pd.DataFrame) -> None:
    """One window geometry for the analytical irradiation and sun-path mask views."""
    from epw_climate_analyzer.monthly_radiation import surface_available
    from epw_climate_analyzer.sun_path_views import solar_reference
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.shading_geometry import msg,shown
    from epw_climate_analyzer.i18n.shading_performance import msg as performance_msg,orientation_table_display
    from epw_climate_analyzer.i18n.solar import label as solar_label
    locale=get_locale(st.session_state)
    st.header(msg("heading",locale))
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
        st.info(msg("no_source",locale))
        return
    if st.session_state.get("shading_design_analysis") not in options:
        st.session_state["shading_design_analysis"]=options[0]
    view=st.selectbox(tr("common.analysis_type",locale=locale),options,key="shading_design_analysis",format_func=lambda v:shown(v,locale))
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
            st.caption(performance_msg("dni",locale))
        render_shading_analysis(df,_active_solar_ground_albedo(df),geometry=geometry)
        _solar_ground_albedo_selection(df)
    elif view=="Seasonal and hourly shading":
        render_temporal_shading(df,geometry=geometry,has_energy=has_energy)
    elif view=="Geometric shading mask":
        render_sun_path(df,shading_geometry=geometry)
    elif view=="Façade orientation comparison":
        from epw_climate_analyzer.shading_findings import orientation_shading_result
        st.caption(performance_msg("orientation_intro",locale))
        cols=st.columns(2)
        cold=cols[0].number_input(solar_label("Cold outdoor temperature [°C]",locale),value=18.,
                                 step=.5,key="r27_shading_cold")
        hot=cols[1].number_input(solar_label("Hot outdoor temperature [°C]",locale),value=26.,
                                step=.5,key="r27_shading_hot")
        if cold>hot:
            st.warning(tr("solar.invalid_thresholds",locale=locale));return
        try:
            fig,note,table=orientation_shading_result(
                df,geometry=geometry,albedo=_active_solar_ground_albedo(df),
                cold_c=cold,hot_c=hot,locale=locale)
        except ValueError:
            st.info(performance_msg("no_paired",locale));return
        render_plot(fig,note)
        with st.expander(performance_msg("numerical",locale),expanded=False):
            st.dataframe(orientation_table_display(table,locale),hide_index=True,use_container_width=True)
        st.download_button(performance_msg("csv",locale),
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
    ground_albedo = _active_solar_ground_albedo(df)
    from epw_climate_analyzer.monthly_radiation import surface_available
    from epw_climate_analyzer.sky_distribution import available_quantities
    from epw_climate_analyzer.extended_visualization import hourly_capable
    has_temperature=("dry_bulb_temperature_c" in df and
        pd.to_numeric(df["dry_bulb_temperature_c"],errors="coerce").notna().any())
    facet_enabled=surface_available(df) and has_temperature and hourly_capable(df)
    chart_group = _select_domain_analysis("Solar and Radiation",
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
            with st.expander({"ru":"Энергетическое замыкание POA","de":"POA-Strahlungsbilanz","es":"Balance energético POA"}.get(solar_locale,"POA energy closure")):
                st.caption({"ru":"GHI и DHI задают вертикальную проекцию эффективного вектора прямого излучения; DNI и солнечная геометрия задают горизонтальную проекцию. Это согласование интервальных данных, а не восстановление мгновенного DNI.",
                    "de":"GHI und DHI bestimmen die vertikale Projektion des effektiven Direktstrahlungsvektors; DNI und Sonnengeometrie bestimmen die horizontale Projektion. Dies ist ein Intervallmodell.",
                    "es":"GHI y DHI fijan la proyección vertical del vector directo efectivo; DNI y geometría solar fijan la horizontal. Es un modelo de reconciliación de intervalos."}.get(solar_locale,"GHI and DHI anchor the vertical projection of the effective beam vector; DNI and solar geometry define its lateral projection. This reconciles interval energies, not instantaneous DNI."))
                st.json({k:v for k,v in data.attrs.items() if k.startswith("poa_")})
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
        from epw_climate_analyzer.solar_analysis_views import facade_temperature_analysis
        from epw_climate_analyzer.i18n.solar import facade_temperature_display_table
        from epw_climate_analyzer.i18n.solar_final import error
        st.caption(solar_text("facade_temp_scope"))
        c1,c2=st.columns(2)
        cold=c1.number_input(solar_display("Cold outdoor temperature [°C]"),value=18.0,step=0.5,key="r24_solar_cold")
        hot=c2.number_input(solar_display("Hot outdoor temperature [°C]"),value=26.0,step=0.5,key="r24_solar_hot")
        if cold>hot:
            st.warning(solar_display("Cold threshold must not exceed hot threshold."));return
        try:
            fig,note,table=facade_temperature_analysis(df,cold=cold,hot=hot,albedo=ground_albedo,locale=solar_locale)
        except ValueError as exc:
            st.info(error(exc,solar_locale));return
        if table.empty:
            st.info(solar_text("facade_temp_empty"));return
        render_plot(fig,note)
        with st.expander(solar_text("facade_temp_table")):
            st.dataframe(facade_temperature_display_table(table,solar_locale,cold,hot),hide_index=True,use_container_width=True)
        st.caption(solar_text("facade_temp_method"))
    elif chart_group == "Orientation-tilt heatmap":
        st.caption(solar_text("tilt_wait"))
        matrix = orientation_tilt_matrix(df, albedo=ground_albedo)
        view=st.selectbox(solar_display("Chart type"),["Heat map","Orientation sensitivity curves"],key="solar_tilt_view",format_func=solar_display)
        from epw_climate_analyzer.solar_analysis_views import tilt_analysis
        render_plot(*tilt_analysis(df,matrix,view,solar_locale))
    elif chart_group == "Reference solar protection screening":
        from epw_climate_analyzer.p3_ui import reference_eligibility_panel
        reference_eligibility_panel(df,render_plot,names=("shade",))
    elif chart_group == "Cooling-risk solar hours":
        from epw_climate_analyzer.solar_analysis_views import cooling_analysis
        t_threshold = st.slider(solar_display("Outdoor temperature threshold [°C]"), 15.0, 35.0, 24.0, 0.5)
        ghi_threshold = st.slider(solar_display("Horizontal irradiance threshold [W/m²]"), 50.0, 800.0, 300.0, 25.0)
        aggregation = st.selectbox(solar_display("Aggregation"), ["Monthly", "Weekly", "Daily", "Seasonal"], index=0,key="r223_solar_screen_aggregation",format_func=solar_display)
        render_plot(*cooling_analysis(df,aggregation,temperature=t_threshold,irradiance=ghi_threshold,locale=solar_locale))
    else:
        from epw_climate_analyzer.solar_analysis_views import scatter_analysis
        render_plot(*scatter_analysis(df,solar_locale))

    # Keep the canonical chart/Automatic interpretation layout untouched:
    # ground reflectance controls and their EPW plausibility notes come last.
    _solar_ground_albedo_selection(df)


def render_wind(df: pd.DataFrame, *, reference=None) -> None:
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
    if not options and reference is None:
        st.info(display("No usable wind observations are available in the selected interval."))
        return
    if reference is not None:
        from epw_climate_analyzer.canonical_analysis_menu import merge_options
        options=list(merge_options(options,reference.modes))

    old_wind_choice = st.session_state.get("wind_analysis_type")
    if old_wind_choice in ("Monthly wind rose", "Day-night wind rose", "Direction histogram"):
        if old_wind_choice == "Direction histogram" or "Wind rose" not in options:
            st.session_state["wind_analysis_type"] = "Wind variable explorer" if "Wind variable explorer" in options else options[0]
        else:
            st.session_state["wind_analysis_type"] = "Wind rose"
    elif old_wind_choice not in options:
        st.session_state["wind_analysis_type"] = "Wind rose" if "Wind rose" in options and old_wind_choice is not None else options[0]
    chart_group = _select_domain_analysis("Wind and Ventilation",options)
    if chart_group == "Wind variable explorer":
        if _reference_explorer(reference,chart_group,df):return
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
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.precipitation import label as rain_label,msg as rain_msg,severity_display
    from epw_climate_analyzer.i18n.precipitation_indices import table_labels,trend_display,directional_display,record_display
    locale=get_locale(st.session_state)
    st.header(rain_msg("heading",locale))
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
        options.extend(["Precipitation totals", "Annual precipitation indices", "Precipitation-day severity", "Precipitation variable explorer", "Wet and dry spells", "Precipitation accumulation"])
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
        st.info(rain_msg("unavailable",locale))
        return

    chart_group = _select_domain_analysis("Precipitation and Snow",options)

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
            st.info(rain_msg("severity_empty",locale))
            return
        fig=rain_day_classes_figure(table)
        if locale!="en":render_plot(*severity_display(fig,df,locale))
        else:render_plot(fig,rainfall_summary(df))
        with st.expander(rain_msg("severity_table",locale),expanded=False):
            st.dataframe(table,use_container_width=True)
        return
    elif chart_group == "Annual precipitation indices":
        table = annual_precipitation_indices(df)
        if native_liquid_available:
            peaks = annual_native_precipitation_peaks(source_df)
            if not peaks.empty:
                table = table.merge(peaks, on="year", how="left")
        if table.empty:
            st.info(rain_msg("empty",locale) if locale!="en" else "No annual precipitation indices can be calculated for the current Data filter.")
            return
        source_minutes = float(source_df.attrs.get("canonical_native_interval_minutes", native_interval_hours(source_df) * 60.0))
        st.caption(rain_msg("annual_rule",locale) if locale!="en" else (
            "Wet day ≥ 1 mm/day; heavy day ≥ 10 mm/day; very heavy day ≥ 20 mm/day; dry spell = consecutive observed daily totals < 1 mm/day. "
            "Daily event indices use complete source-cadence calendar days, and missing or partly selected days interrupt dry spells. "
            "Annual observed precipitation totals sum available valid intervals; the table reports complete and incomplete-day coverage."
        ))
        display = table.copy()
        if "max_native_interval_mm" in display.columns:
            display = display.rename(columns={
                "max_native_interval_mm": f"max_native_{source_minutes:g}min_mm",
                "max_native_interval_timestamp": "max_native_timestamp",
            })
        st.dataframe(table if locale!="en" else display, hide_index=True, use_container_width=True,column_config=table_labels(table,locale,minutes=source_minutes) if locale!="en" else None)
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
        metric = st.selectbox(rain_msg("trend",locale), list(metric_labels), format_func=lambda key: table_labels(table,locale,minutes=source_minutes)[key] if locale!="en" else metric_labels[key])
        fig = px.line(table, x="year", y=metric, markers=True, title=metric_labels[metric], color_discrete_sequence=[metric_color("liquid_precipitation_depth_mm")])
        fig.update_layout(template="plotly_white", xaxis_title="Year", yaxis_title=metric_labels[metric])
        from epw_climate_analyzer.precipitation_findings import rainfall_summary
        if locale!="en":render_plot(*trend_display(fig,table,metric,locale,minutes=source_minutes))
        else:render_plot(fig,rainfall_summary(df)+" Annual day-based indices use complete observed calendar days.")
    elif chart_group == "Wind-driven rain by façade sector":
        from epw_climate_analyzer.directional_climate import (
            directional_table,directional_figure,directional_interpretation)
        radial="Wind-driven rain exposure"
        sectors=directional_table(df,radial=radial,colour=radial)
        if not sectors.radius.notna().any():
            st.info(rain_msg("empty",locale) if locale!="en" else "No coincident directional rainfall and wind observations.")
            return
        fig=directional_figure(sectors,radial,radial,
            "Rain × wind exposure by meteorological incoming sector")
        if locale!="en":render_plot(*directional_display(fig,sectors,locale))
        else:render_plot(fig,directional_interpretation(sectors,radial,radial))
        with st.expander(rain_msg("direction_table",locale),expanded=False):
            st.dataframe(sectors,use_container_width=True,column_config={c:rain_msg(k,locale) for c,k in (("direction","direction"),("radius","rain_index"),("colour","rain_index"),("valid_hours","valid_hours"))} if locale!="en" else None)
        return
    elif chart_group == "Precipitation-record occurrence":
        threshold = st.number_input(rain_msg("record_threshold",locale), min_value=0.0, value=0.1, step=0.1)
        aggregation = st.selectbox(rain_msg("aggregation",locale), ["Monthly", "Weekly", "Daily", "Seasonal", "Annual"], index=0,format_func=lambda v:rain_label(v,locale))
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
        if locale!="en":render_plot(*record_display(fig,source_df,threshold,source_minutes,locale))
        else:render_plot(fig,f"{int(qualifying):,} recorded source intervals reach {threshold:g} mm "
                    f"at the {source_minutes:g}-min native cadence. "
                    "The monthly distribution identifies the timing of repeated wet intervals. "
                    +rainfall_summary(source_df))
    elif chart_group == "Measured precipitation duration":
        from epw_climate_analyzer.p3_ui import extensive_total_panel
        extensive_total_panel(df,render_plot,columns=("precipitation_duration_min",))
    elif chart_group == "Precipitation variable explorer":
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
            st.info(rain_msg("empty",locale) if locale!="en" else "No snow-season indices can be calculated for the current Data filter.")
            return
        st.caption(rain_msg("snow_rule",locale) if locale!="en" else (
            "Snow seasons use a July–June analysis year so autumn and spring snow from one cold season are not split at 31 December. "
            "Snow-cover day: daily observed maximum > 0 cm; meaningful-cover day: > 5 cm. Missing days do not count as snow cover."
        ))
        display = table.copy()
        for column in ["first_snow_date", "last_snow_date"]:
            display[column] = pd.to_datetime(display[column], errors="coerce").dt.strftime("%Y-%m-%d")
        st.dataframe(display, hide_index=True, use_container_width=True,column_config=table_labels(table,locale,snow=True) if locale!="en" else None)
        metric_labels = {
            "snow_cover_days": "Snow-cover days [d]",
            "days_gt_5cm": "Days with snow depth > 5 cm [d]",
            "max_snow_depth_cm": "Maximum snow depth [cm]",
            "snow_season_span_days": "First-to-last snow span [d]",
        }
        metric = st.selectbox(rain_msg("trend",locale), list(metric_labels), format_func=lambda key: table_labels(table,locale,snow=True)[key] if locale!="en" else metric_labels[key], key="snow_season_trend_metric")
        fig = px.line(table, x="season_start_year", y=metric, markers=True, title=metric_labels[metric], color_discrete_sequence=[metric_color("snow_depth_cm")])
        fig.update_layout(template="plotly_white", xaxis_title="Snow season start year", yaxis_title=metric_labels[metric])
        from epw_climate_analyzer.precipitation_findings import snow_summary
        if locale!="en":render_plot(*trend_display(fig,table,metric,locale,snow=True))
        else:render_plot(fig,snow_summary(source_df)+" Seasonal classes group snow observations into July–June climate seasons.")

def render_sky_daylight(df: pd.DataFrame, *, latitude: float | None = None, reference=None, quantity_override=None) -> None:
    """Source-neutral sky and daylight with canonical widget values."""
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.sky import label,msg
    from epw_climate_analyzer.historical_capabilities import has_numeric_observations
    from epw_climate_analyzer.extended_visualization import hourly_capable
    from epw_climate_analyzer.sky_analysis_views import daylight_analysis,relative_analysis,sunshine_analysis,conditions_analysis,threshold_analysis,joint_analysis,scatter_analysis
    locale=get_locale(st.session_state)
    def shown(value):return label(value,locale)
    def has(c):return has_numeric_observations(df,c)
    covers={name:c for name,c in (("Total sky cover","total_sky_cover_tenths"),("Opaque sky cover","opaque_sky_cover_tenths")) if has(c)}
    lux={name:c for name,c in (("Global horizontal illuminance","global_horizontal_illuminance_lux"),("Direct normal illuminance","direct_normal_illuminance_lux"),("Diffuse horizontal illuminance","diffuse_horizontal_illuminance_lux")) if has(c)}
    has_sunshine=has("sunshine_duration_s")
    quantities=[]
    if latitude is not None:quantities.append("Astronomical daylight duration")
    if has_sunshine:quantities.append("Measured sunshine duration")
    if has_sunshine and latitude is not None:quantities.append("Relative sunshine duration")
    quantities+=list(covers)+list(lux)
    options=[]
    if quantities:options.append("Sky and daylight explorer")
    if covers:options.append("Clear and overcast hours")
    if has("total_sky_cover_tenths") and has("global_horizontal_radiation_wh_m2"):options.append("Daylight scatter")
    if has("total_sky_cover_tenths") and has("global_horizontal_illuminance_lux"):options.append("Sky cover × exterior illuminance")
    if lux:options.append("Outdoor illuminance availability")
    if quantity_override is None:
        st.header(msg("heading",locale))
        if not options and reference is None:st.info(msg("unavailable",locale));return
        st.caption(msg("intro",locale))
        group=_select_domain_analysis("Sky and Daylight",options,reference)
    else:group="Sky and daylight explorer"
    if group=="Outdoor illuminance availability":
        from epw_climate_analyzer.p3_ui import illuminance_panel
        illuminance_panel(df,render_plot)
    elif group=="Sky and daylight explorer":
        if quantity_override is None and reference is not None and not has_sunshine:
            # The fixed GeoSphere extra sky quantity is measured sunshine.
            # When already present in the physical frame, keep its existing
            # period-totals / month-hour operator and avoid a duplicate choice.
            # Otherwise admit the exact native field without fabricating hours.
            # Keep qualified astronomical and relative sunshine operators,
            # while allowing exact source-native fields in the same quantity menu.
            extras={q:(shown(q),lambda q=q:render_sky_daylight(df,latitude=latitude,quantity_override=q))
                    for q in quantities if q in ("Astronomical daylight duration","Relative sunshine duration")}
            if _reference_explorer(reference,group,df,extras=extras):return
        q=quantity_override if quantity_override is not None else st.selectbox(shown("Quantity"),quantities,key="sky_daylight_quantity",format_func=shown)
        if q=="Astronomical daylight duration":
            view=st.radio(shown("View"),["Daily series","Monthly daylight and sunshine","Sunrise–sunset envelope"],horizontal=True,key="daylight_duration_view",format_func=shown)
            render_plot(*daylight_analysis(df,latitude,view,locale))
        elif q=="Measured sunshine duration":
            if hourly_capable(df):
                view=st.selectbox(shown("Sunshine chart"),["Period totals","Month-hour availability"],key="sunshine_view",format_func=shown)
                if view=="Month-hour availability":render_plot(*sunshine_analysis(df,locale));return
            from epw_climate_analyzer.p3_ui import extensive_total_panel
            extensive_total_panel(df,render_plot,columns=("sunshine_duration_s",))
        elif q=="Relative sunshine duration":
            try:render_plot(*relative_analysis(df,latitude,locale))
            except ValueError:st.info(msg("ratio_missing",locale))
        else:
            render_generic_variable_page(df,[q],q,"Sky cover" if q in covers else "Illuminance",None,fixed_variable_label=q)
    elif group=="Clear and overcast hours":
        if hourly_capable(df):
            view=st.selectbox(shown("Sky condition chart"),["Monthly sky-condition distribution","Threshold hours"],index=0,key="sky_condition_chart",format_func=shown)
            if view=="Monthly sky-condition distribution":
                selected=st.selectbox(shown("Sky-cover quantity"),list(covers),key="sky_condition_quantity",format_func=shown)
                render_plot(*conditions_analysis(df,covers[selected],locale));return
        period=st.selectbox(shown("Aggregation"),["Monthly","Weekly","Daily","Seasonal"],index=0,key="sky_condition_aggregation",format_func=shown)
        choices=[]
        if has("total_sky_cover_tenths"):choices+=["Clear sky cover <= 2","Overcast sky cover >= 8"]
        if has("global_horizontal_illuminance_lux"):choices.append("Illuminance > 10000 lux")
        if not choices:st.info(msg("unavailable",locale));return
        mode=st.radio(shown("Condition"),choices,key="sky_condition",format_func=shown)
        render_plot(*threshold_analysis(df,mode,period,locale))
    elif group=="Sky cover × exterior illuminance":
        limit=st.number_input(shown("Exterior horizontal illuminance [lux]"),min_value=0.,max_value=200000.,value=3000.,step=500.,key="sky_joint_lux_threshold")
        render_plot(*joint_analysis(df,limit,locale))
    else:render_plot(*scatter_analysis(df,locale))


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
        compare_options = ["Hour of day", "Year"]
        compare_across = st.radio(display("Compare across"), compare_options, horizontal=True,key="r223_nv_heat_compare",format_func=display)
        if compare_across=="Hour of day" and time_basis(df_nv) == CHRONOLOGICAL and is_multiyear(df_nv):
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
    from epw_climate_analyzer.i18n import get_locale
    from epw_climate_analyzer.i18n.hvac import msg,shown,economizer_display,table_display
    locale=get_locale(st.session_state)
    def show(v):return shown(v,locale)
    st.header(msg("heading",locale))
    has_ghi = (
        "global_horizontal_radiation_wh_m2" in df.columns
        and pd.to_numeric(df["global_horizontal_radiation_wh_m2"], errors="coerce").notna().any()
    )
    if not has_ghi:
        st.caption(
            msg("no_ghi",locale)
        )
    st.caption(
        msg("scope",locale)
    )
    chart_group = st.selectbox(
        msg("analysis",locale),
        [
            "Passive strategy summary",
            "Economizer availability",
            "Design-day candidates",
            "Ventilation load proxy",
            "Adaptive comfort",
            "Threshold sensitivity",
        ],key="r223_hvac_analysis",format_func=show,
    )

    if chart_group == "Threshold sensitivity":
        from epw_climate_analyzer.sensitivity_ui import panel
        panel(df,render_plot,["neutral","economizer"],key="r221_passive")
    elif chart_group == "Passive strategy summary":
        from epw_climate_analyzer.i18n.passive import msg as passive_msg,shown as passive_shown,table_display as passive_table_display
        from epw_climate_analyzer.residual_findings import passive_matrix_figure,passive_annual_result
        from epw_climate_analyzer.decisions import passive_strategy_monthly_ledger
        def pm(k):return passive_msg(k,locale)
        def ps(v):return passive_shown(v,locale)
        view=st.radio(pm("view"),["Annual totals","Monthly strategy matrix"],
                      horizontal=True,key="passive_strategy_view",format_func=ps)
        st.caption(pm("scope_note"))
        with st.expander(pm("criterion"),expanded=False):st.caption(pm("rules"))
        if view=="Annual totals":
            chronological_multiyear=time_basis(df)==CHRONOLOGICAL and len(available_years(df))>1
            by_year=False
            if chronological_multiyear:
                by_year=st.radio(pm("annual_summary"),["By year","Selected-period summary"],
                                 index=0,horizontal=True,key="passive_strategy_annual_summary",
                                 format_func=ps,help=pm("year_note"))=="By year"
                st.caption(pm("year_note"))
            try:fig,finding,table=passive_annual_result(df,by_year=by_year,locale=locale)
            except ValueError:st.info(pm("no_data"));return
            render_plot(fig,finding)
            st.dataframe(passive_table_display(table,locale),hide_index=True,use_container_width=True)
        else:
            try:render_plot(*passive_matrix_figure(df,locale=locale))
            except ValueError:st.info(pm("no_data"));return
            ledger=passive_strategy_monthly_ledger(df)
            with st.expander(pm("coverage_details"),expanded=False):
                for key in ("hours","valid_hours","unknown_hours","share_pct","coverage_pct"):
                    st.caption(ps(key))
                    table=ledger[key].copy()
                    table.index=display_period_labels(table.index,"Monthly",time_basis(df))
                    st.dataframe(passive_table_display(table,locale),use_container_width=True)
    elif chart_group == "Economizer availability":
        from epw_climate_analyzer.hvac_findings import (
            economizer_stages,economizer_stages_figure,economizer_interpretation,
        )
        h_return = st.slider(msg("h_return",locale), 30.0, 80.0, 50.0, 1.0)
        mask = economizer_condition(df, return_air_enthalpy_kj_kg=h_return)
        chart = st.selectbox(
            show("Chart type"), ["Eligible hours by period","Climatic screening stages","Threshold sensitivity"],
            key="hvac_economizer_chart",format_func=show,
        )
        if chart=="Threshold sensitivity":
            from epw_climate_analyzer.sensitivity_ui import panel
            panel(df,render_plot,["economizer"],key="r221_economizer",references={"economizer":(24.,h_return)})
        elif chart=="Climatic screening stages":
            steps=economizer_stages(df,h_return=h_return)
            render_plot(*economizer_display(economizer_stages_figure(steps),df,locale,h_return=h_return))
            st.dataframe(table_display(steps,locale),hide_index=True,use_container_width=True)
        else:
            aggregation = st.selectbox(
                show("Aggregation"),
                ["Monthly", "Weekly", "Daily", "Seasonal"],
                index=0,key="economizer_aggregation",format_func=show,
            )
            counts = threshold_count_by_period(df, mask, aggregation, label="hours")
            fig = threshold_bar_chart(counts, "Air-side economizer availability", "hours")
            render_plot(*economizer_display(fig,df,locale,stages=False,h_return=h_return))
    elif chart_group == "Design-day candidates":
        from epw_climate_analyzer.i18n.design import msg as design_msg,shown as design_shown,table_display as design_table_display
        from epw_climate_analyzer.hvac_findings import design_day_result,DESIGN_RANKINGS
        def dm(k):return design_msg(k,locale)
        def ds(v):return design_shown(v,locale)
        view=st.selectbox(dm("view"),["Daily ranking","Statistical design conditions and sequences"],
                          key="p4_hvac_design",format_func=ds)
        if view=="Statistical design conditions and sequences":
            from epw_climate_analyzer.p4_ui import hvac_panel
            hvac_panel(df,render_plot)
            return
        mode=st.radio(dm("ranking"),list(DESIGN_RANKINGS),horizontal=True,key="p4_hvac_ranking",format_func=ds)
        try:fig,finding,table=design_day_result(df,mode,locale=locale)
        except ValueError:st.warning(dm("invalid"));return
        if fig is None:st.info(finding);return
        render_plot(fig,finding)
        st.dataframe(design_table_display(table.drop(columns=["Daily sum"],errors="ignore"),locale),use_container_width=True)
    elif chart_group == "Adaptive comfort":
        from epw_climate_analyzer.p3_ui import adaptive_panel
        adaptive_panel(df,render_plot)
    else:
        from epw_climate_analyzer.p3_ui import ventilation_load_panel
        ventilation_load_panel(df,render_plot)



def render_native_meteogram(specs,references,locale,source_id,note):
    from epw_climate_analyzer import meteogram_virtual as virtual,native_export_stream as stream
    from epw_climate_analyzer.i18n.public_surface import overlay_display
    page,view,detail_note=virtual.controls(st,specs,references,locale,source_id)
    # The shared export is independent of panel page and viewport. Individual
    # chart popovers continue to export their own plotted trace coordinates.
    for i,fig in virtual.iter_panels(specs,references,view,page,detail_note=detail_note):
        if i==page.indices.start:
            render_chart_export_controls(fig,exact_payload=lambda compressed:stream.prepare(specs,references,compressed=compressed),exact_only=True)
        st.markdown("#### "+specs[i].label)
        render_plot(overlay_display(fig,st.session_state),note)

def render_time_series_overlay(df: pd.DataFrame, *, reference_fields=None, dataset=None) -> None:
    """Render aligned variable-resolution series on one absolute time axis."""
    from epw_climate_analyzer.i18n.public_surface import message,shown,overlay_display
    from epw_climate_analyzer.i18n.widgets import localized_selectbox
    from epw_climate_analyzer.canonical_explorer_controls import choice
    from epw_climate_analyzer import universal_overlay as universal,loaded_variables as loaded
    from epw_climate_analyzer.i18n import get_locale,tr
    def m(key,**values):return message(st.session_state,key,**values)
    def label(value):return shown(st.session_state,value)
    st.header(m("overlay_header"))
    mixed=reference_fields is not None
    references=reference_fields or {}
    locale=get_locale(st.session_state)
    native_minutes = native_resolution_minutes(pd.DatetimeIndex(df.index))
    native_calendar = str(df.attrs.get("canonical_native_resolution", "")).strip().lower()
    options=["Time series overlay"]
    if not mixed or (not df.empty and universal.standard_variables(df,VARIABLES)):
        options+=["Multivariate analysis"]+(["Critical event viewer"] if native_calendar!="monthly" else [])
    view=choice(st,st.session_state,m("analysis"),options,key="p4_overlay_analysis",format_func=label)
    if view=="Multivariate analysis":
        from epw_climate_analyzer.p4_ui import multivariate_panel
        multivariate_panel(df,render_plot)
        return
    if view=="Critical event viewer":
        from epw_climate_analyzer.p4_ui import event_viewer
        event_viewer(df,render_plot)
        return
    st.session_state.pop("_active_filtered_export_df",None)
    if mixed:
        st.caption(tr("overlay.reference_note",locale=locale))
    elif native_calendar == "monthly":
        st.caption(
            m("monthly_resolution")
        )
    else:
        st.caption(
            m("native_resolution",minutes=str(native_minutes))
        )

    index = universal.observation_index(df,references,VARIABLES) if mixed else pd.DatetimeIndex(df.index).sort_values()
    if index.empty:
        st.info(m("no_series"))
        return

    default_start = pd.Timestamp(index.min())
    default_end = pd.Timestamp(index.max())

    if mixed:
        # The global Data filter is the sole time-range authority for native
        # records. A selected-series envelope is computed after selection.
        start,selected_end,end=default_start,default_end,default_end+pd.Timedelta(minutes=1)
    elif native_calendar == "monthly":
        month_options = list(dict.fromkeys(pd.Timestamp(value) for value in index))
        c1, c2 = st.columns(2)
        start = pd.Timestamp(c1.selectbox(
            m("from_month"),
            month_options,
            index=0,
            format_func=lambda value: pd.Timestamp(value).strftime("%Y-%m"),
            key="overlay_start_month",
        ))
        selected_end = pd.Timestamp(c2.selectbox(
            m("through_month"),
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
            m("from_date"),
            value=default_start.date(),
            min_value=date_min,
            max_value=date_max,
            key="overlay_start_date",
        )
        start_time = c2.time_input(
            m("from_time"),
            value=default_start.time(),
            step=step_seconds,
            key="overlay_start_time",
        )
        end_date = c3.date_input(
            m("through_date"),
            value=default_end.date(),
            min_value=date_min,
            max_value=date_max,
            key="overlay_end_date",
        )
        end_time = c4.time_input(
            m("through_time"),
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
        st.error(m("date_order"))
        return

    if start < pd.Timestamp(index.min()) or selected_end > pd.Timestamp(index.max()):
        st.error(m("date_bounds"))
        return


    standard=universal.standard_variables(df,VARIABLES)
    reference_specs=universal.reference_specs(dataset,references,locale) if mixed else {}
    standard,aliases,available_variables=loaded.overlay_choices(df,standard,reference_specs)
    def variable_display(value):
        if value in reference_specs:return reference_specs[value][0]
        text=label(value)+" ["+standard[value][1]+"]"
        if mixed:return text+" · "+tr("overlay.physical_series",locale=locale)
        return text
    if not available_variables:
        st.info(m("no_variables"))
        return
    loaded.render_inventory(st,loaded.inventory_rows(dataset,standard,reference_specs,locale,label),
                            note=True,aliases=bool(aliases))
    resolutions = available_resolution_labels(df)
    max_series=6 if standard or aliases or not mixed else min(6,len(available_variables))
    n_series=1 if max_series==1 else st.slider(m("number_series"), min_value=1, max_value=max_series, value=min(2,len(available_variables)), step=1,key="overlay_number_series")
    preferred = [
        "Dry-bulb temperature",
        "Global horizontal radiation",
        "Relative humidity",
        "Wind speed",
        "Dew-point temperature",
        "Station pressure",
    ]
    defaults = loaded.default_choices(available_variables,reference_specs,preferred)
    specs: list[OverlaySeries] = []

    st.markdown("#### "+loaded.labels(st.session_state)[0]+" — "+m("series"))
    for i in range(n_series):
        col_variable, col_resolution = st.columns([3, 2])
        default_label = defaults[i] if i < len(defaults) else available_variables[min(i, len(available_variables) - 1)]
        variable_label = choice(col_variable,st.session_state,
            m("series_variable",number=str(i+1)),
            available_variables,
            index=available_variables.index(default_label),
            key=f"overlay_variable_{i}",format_func=variable_display,
        )
        reference=reference_specs.get(variable_label)
        admitted=["Native"] if reference is not None else resolutions
        alias=aliases.get(variable_label)
        if alias is not None:admitted=resolutions
        default_resolution = "Native" if reference is not None or i == 0 else ("Daily" if "Daily" in admitted else "Native")
        resolution = choice(col_resolution,st.session_state,
            m("series_resolution",number=str(i+1)),
            admitted,
            index=admitted.index(default_resolution),
            key=f"overlay_resolution_{i}",format_func=lambda v: universal.resolution_label(v,reference,st.session_state,label),
        )
        if reference is not None:
            series_label,column,unit,field=reference
            color_column=field.quantity
            if alias is not None and resolution!="Native":
                _,column,unit=alias
        else:
            series_label=label(variable_label)+" · "+tr("overlay.physical_series",locale=locale) if mixed else variable_label
            column,unit=standard[variable_label]
            color_column=column
        style_labels = ["Solid", "Dashed", "Dotted", "Dash-dot"]
        style_to_dash = {"Solid": "solid", "Dashed": "dash", "Dotted": "dot", "Dash-dot": "dashdot"}
        with st.expander(m("series_style",number=str(i+1)), expanded=False):
            style_col1, style_col2, style_col3, style_col4 = st.columns([1.25, 1.0, 1.0, 1.0])
            line_style = localized_selectbox(style_col1,st.session_state,
                m("line_style"),
                style_labels,
                index=i % len(style_labels),
                key=f"overlay_line_style_{i}",format_func=label,
            )
            line_width = style_col2.slider(
                m("line_width"),
                min_value=0.5,
                max_value=6.0,
                value=2.0,
                step=0.5,
                key=f"overlay_line_width_{i}",
            )
            line_color = style_col3.color_picker(
                m("line_color"),
                value=metric_color(color_column),
                key=f"overlay_line_color_{i}",
            )
            line_opacity = style_col4.slider(
                m("opacity"),
                min_value=0.2,
                max_value=1.0,
                value=1.0,
                step=0.05,
                key=f"overlay_line_opacity_{i}",
            )
        specs.append(
            OverlaySeries(
                series_label,
                column,
                unit,
                resolution,
                color=line_color,
                dash=style_to_dash[line_style],
                width=float(line_width),
                opacity=float(line_opacity),
            )
        )

    # Only the selected rows determine whether a two-axis graph is admissible.
    # A categorical record or three incompatible units requires panels.
    displays=["Overlaid axes","Multi-panel meteogram"]
    if mixed:
        if len({s.unit for s in specs})>2 or any(
                s.column.startswith(universal.PREFIX) and references[s.column[len(universal.PREFIX):]].statistic=="category"
                for s in specs):
            displays=["Multi-panel meteogram"]
    else:
        try:validate_unit_families(specs)
        except ValueError:displays=["Multi-panel meteogram"]
    display=choice(st,st.session_state,m("display_mode"),displays,key="overlay_display_mode",format_func=label)

    if mixed:
        from epw_climate_analyzer import chronological_lod as lod,meteogram_virtual as virtual
        if virtual.supports(specs,references,display):
            try:render_native_meteogram(specs,references,locale,dataset.climate_id,tr("overlay.reference_note",locale=locale))
            except (ValueError,KeyError) as exc:st.error(m("construction_error",reason=str(exc)))
            return
        if lod.supports_overlay(specs,references,display):
            try:
                viewport=lod.viewport_controls(st,specs,references,locale,dataset.climate_id)
                fig,_=universal.build(df,specs,references,display,viewport=viewport)
            except (ValueError,KeyError) as exc:
                st.error(m("construction_error",reason=str(exc)));return
            if virtual.enabled() and virtual.native_specs(specs,references):
                from epw_climate_analyzer import native_export_stream as stream
                render_plot(overlay_display(fig,st.session_state),tr("overlay.reference_note",locale=locale),
                            exact_payload=lambda compressed:stream.prepare(specs,references,compressed=compressed))
            else:
                render_plot(overlay_display(fig,st.session_state),tr("overlay.reference_note",locale=locale),
                            exact_export=lambda:universal.exact_native_export(specs,references))
            return
        try:
            fig,tables=universal.build(df,specs,references,display)
        except universal.CategoricalAxesError:
            st.info(tr("overlay.category_panels",locale=locale));return
        except (ValueError,KeyError) as exc:
            st.error(m("construction_error",reason=str(exc)));return
        st.session_state["_active_filtered_export_df"]=universal.export_table(tables)
        render_plot(overlay_display(fig,st.session_state),tr("overlay.reference_note",locale=locale))
        return

    try:
        families = validate_unit_families(specs) if display=="Overlaid axes" else []
    except ValueError as exc:
        st.error(m("unit_error",reason=str(exc)))
        return

    raw_view = df.loc[(df.index >= start) & (df.index < end)].copy()
    st.session_state["_active_filtered_export_df"] = raw_view
    if raw_view.empty:
        st.warning(m("no_interval"))
        return


    try:
        if display=="Multi-panel meteogram":
            from epw_climate_analyzer.timeseries import build_meteogram_figure
            fig,tables=build_meteogram_figure(df,specs,start,end)
        else:
            fig, tables = build_overlay_figure(df, specs, start, end, title="Climate time-series overlay")
    except (ValueError, KeyError) as exc:
        st.error(m("construction_error",reason=str(exc)))
        return

    st.caption(
        m("aggregation")
    )
    if len(families) == 2:
        st.caption(m("two_axes"))
    render_plot(
        overlay_display(fig,st.session_state),
        m("overlay_note"),
    )


def render_data_quality(epw, df: pd.DataFrame, issues: list[object]) -> None:
    """Render data-quality diagnostics and EPW metadata."""
    from epw_climate_analyzer.i18n import get_locale,tr
    from epw_climate_analyzer.i18n.extended_surface import message,table_display,quality_display,quality_note
    state=st.session_state
    st.header(message(state,"quality_epw"))
    st.subheader(message(state,"epw_location"))
    st.dataframe(table_display(state,pd.DataFrame(location_summary(epw.location).items(), columns=["Field", "Value"]),label_columns=("Field",)), hide_index=True, use_container_width=True)

    st.subheader(message(state,"diagnostics"))
    rows = [{"field": i.field, "issue": i.issue, "count": i.count, "severity": i.severity} for i in issues]
    if rows:
        issue_df = pd.DataFrame(rows)
        st.dataframe(table_display(state,issue_df,label_columns=("issue","severity")), hide_index=True, use_container_width=True)
        fig = px.bar(issue_df, x="field", y="count", color="severity", title="Data-quality issue counts")
        fig.update_layout(template="plotly_white", xaxis_title="Field", yaxis_title="Count")
        render_plot(quality_display(fig,state),quality_note(state,len(rows),int((issue_df["severity"] == "error").sum())))
    else:
        st.markdown("#### "+tr("common.automatic_interpretation",locale=get_locale(state)))
        st.info(quality_note(state,0,0))

    st.subheader(message(state,"missing_field"))
    missing = df.isna().sum().reset_index()
    missing.columns = ["field", "missing_count"]
    missing = missing[missing["missing_count"] > 0].sort_values("missing_count", ascending=False)
    st.dataframe(table_display(state,missing), hide_index=True, use_container_width=True)

    st.subheader(message(state,"header_lines"))
    for line in epw.header_lines:
        st.code(line)


def render_canonical_data_quality(dataset, df: pd.DataFrame) -> None:
    """Render diagnostics/provenance for a provider-neutral historical dataset."""
    from epw_climate_analyzer.historical_capabilities import historical_coverage_summary, historical_variable_coverage

    from epw_climate_analyzer.i18n.runtime import historical_text, historical_message, historical_table, historical_metadata_table
    from epw_climate_analyzer.native_calendar_ui import render_native_download
    state=st.session_state
    def ht(value):return historical_text(state,value)
    def hm(key,**values):return historical_message(state,key,**values)
    st.header(ht("Data quality and source metadata"))
    location = dataset.location
    st.subheader(ht("Station"))
    st.dataframe(
        historical_metadata_table(state,pd.DataFrame(
            {
                "Field": ["Station", "Station ID", "Region", "Country", "Latitude", "Longitude", "Elevation"],
                "Value": [
                    location.city, location.station_id, location.state, location.country,
                    location.latitude, location.longitude, location.elevation_m,
                ],
            }
        ),label_columns=("Field",)),
        hide_index=True,
        use_container_width=True,
    )
    st.subheader(ht("Temporal/source contract"))
    source_interval = float(dataset.temporal.native_interval_minutes)
    analysis_interval = float(df.attrs.get("canonical_analysis_interval_minutes", 60.0))
    st.dataframe(
        historical_metadata_table(state,pd.DataFrame(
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
        ),label_columns=("Field",)),
        hide_index=True,
        use_container_width=True,
    )
    st.caption(
        ht("This page is calculated from the complete loaded provider-native source interval. Ordinary Climate Analyzer pages use the canonical hourly analysis series. The global analysis Data filter is intentionally not applied here, so user-selected months and hours define the period of the displayed data."))
    st.subheader(ht("Native timeline coverage and gaps"))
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
    st.dataframe(historical_table(state,coverage_table,label_columns=('Metric',)), hide_index=True, use_container_width=True)
    st.caption(
        ht("Coverage is measured against the requested source interval at the provider-native cadence. Missing source timestamps are not interpolated. Ordinary hourly analyses omit physically incomplete source hours."))

    per_variable = historical_variable_coverage(df, list(dataset.available_canonical_variables))
    if not per_variable.empty:
        per_variable["coverage_pct"] = per_variable["coverage_pct"].round(2)
        per_variable["observed_hours"] = per_variable["observed_hours"].round(2)
        st.subheader(ht("Native per-variable measured coverage"))
        st.dataframe(historical_table(state,per_variable), hide_index=True, use_container_width=True)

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
                    "Observed provider codes": code_summary or ht("none"),
                }
            )
        st.subheader(ht("Provider quality-flag diagnostics"))
        st.dataframe(historical_table(state,pd.DataFrame(flag_rows)), hide_index=True, use_container_width=True)
        st.caption(
            ht("GeoSphere quality codes are retained verbatim at native source cadence. Climate Analyzer reports their observed distributions and shows the observed frequency of each native quality code."))

    st.subheader(ht("Native missing values by measured field"))
    missing = df[list(dataset.available_canonical_variables)].isna().sum().reset_index()
    missing.columns = ["field", "missing_count"]
    missing = missing[missing["missing_count"] > 0].sort_values("missing_count", ascending=False)
    if missing.empty:
        st.success(ht("No missing values occur in the native measured variables in the loaded source interval."))
    else:
        st.dataframe(historical_table(state,missing), hide_index=True, use_container_width=True)
    with st.expander(ht("Provider provenance"), expanded=False):
        st.write(dataset.provenance.source_name)
        st.code(dataset.provenance.source_reference)
        for note in dataset.provenance.notes:
            st.caption(note)
    # Export the exact loaded native data, not the derived diagnostic frame,
    # hourly analysis or the current global filter.
    render_native_download(st,dataset)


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

    from epw_climate_analyzer.i18n.runtime import historical_text, historical_message, historical_table
    state=st.session_state
    def ht(value):return historical_text(state,value)
    def hm(key,**values):return historical_message(state,key,**values)
    st.header(ht("Hourly climate overview"))
    st.caption(
        ht("This overview uses the canonical hourly analysis series derived from provider-native observations. Physically incomplete source hours are omitted and variable-local missing values remain missing; native-resolution coverage and gaps are reported on Data Quality."))
    quality_frame = coverage_df if coverage_df is not None else df
    coverage = historical_coverage_summary(quality_frame)
    st.caption(
        ht("Coverage indicators describe the complete loaded canonical hourly frame; climate metrics and charts below respect the active global Data filter."))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(ht("Hourly timeline coverage"), f"{float(coverage['timeline_coverage_pct']):.2f}%")
    m2.metric(ht("Hourly analysis records"), f"{int(coverage['observed_records']):,}")
    m3.metric(ht("Missing analysis hours"), f"{int(coverage['missing_timestamp_intervals']):,}")
    m4.metric(ht("Longest analysis gap"), f"{float(coverage['longest_missing_gap_minutes']):g} min")
    st.caption(
        hm("timeline",start=coverage["requested_start"],end=coverage["requested_end"],cadence=f"{float(coverage['native_interval_minutes']):g}",gaps=int(coverage["gap_count"]))
    )

    reverse_labels = {column: label for label, (column, _unit) in VARIABLES.items()}
    requested_columns = [str(column) for column in dataset.available_canonical_variables]
    variable_coverage = historical_variable_coverage(quality_frame, requested_columns)
    if not variable_coverage.empty:
        variable_coverage.insert(0, "Measured variable", variable_coverage["variable"].map(lambda x: reverse_labels.get(str(x), str(x))))
        variable_coverage = variable_coverage.drop(columns=["variable"])
        variable_coverage["coverage_pct"] = variable_coverage["coverage_pct"].round(2)
        variable_coverage["observed_hours"] = variable_coverage["observed_hours"].round(2)
        st.subheader(ht("Hourly-variable availability"))
        st.dataframe(historical_table(state,variable_coverage), hide_index=True, use_container_width=True)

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
        st.subheader(ht("Quick measured-climate metrics"))
        for start in range(0, len(metric_values), 4):
            cols = st.columns(min(4, len(metric_values) - start))
            for col, (label, value) in zip(cols, metric_values[start:start + 4]):
                col.metric(ht(label), value)
    


def render_historical_wind(df: pd.DataFrame) -> None:
    """Backward-compatible entry point; canonical wind UI is source-neutral."""
    render_wind(df)


def render_ground_temperature_page(df: pd.DataFrame, *, source_label: str, native_df: pd.DataFrame | None = None, reference=None) -> None:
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
    if not can_calculate and measured_all.empty and reference is not None:
        reference("Ground temperature",df);return
    if not can_calculate and measured_all.empty:
        st.info(msg("ground.no_observations"))
        return

    calculation_df = df
    calculation_measured_source = measured_source
    represented_years = available_years(df) if can_calculate else []
    active_file = get_active_climate_file() if source_label == "EPW calculated" else None
    if can_calculate and active_file is not None and "tmy" in active_file.name.lower():
        st.caption(msg("ground.typical_source",source=active_file.name))
    elif can_calculate and len(represented_years) > 1 and time_basis(df) == CHRONOLOGICAL:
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
        st.caption(msg("ground.reference_year" if active_file is not None else "ground.single_year",year=str(int(represented_years[0]))))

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
    from epw_climate_analyzer.canonical_analysis_menu import GROUND_NATIVE
    if reference is not None:modes.append(GROUND_NATIVE)
    if not modes:
        st.info(msg("ground.none"))
        return
    key="ground_temperature_analysis"
    if st.session_state.get(key) not in modes:st.session_state[key]=modes[0]
    mode = st.selectbox(msg("common.analysis_type"), modes, key=key,
        format_func=lambda v:msg("ground.mode.native_explorer") if v==GROUND_NATIVE else option(v,GROUND_MODES,locale),
        disabled=len(modes)==1)
    if mode==GROUND_NATIVE:
        reference("Ground temperature",df);return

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
        from epw_climate_analyzer.i18n.report_fonts import FontResourceError
        try:
            gif_bytes = animated_profile_gif_bytes(
                profile, measured if not measured.empty else None, duration_ms=int(gif_speed),
                transparent=settings_from_state(st.session_state).transparent,locale=locale,
            )
        except FontResourceError:
            import logging
            logging.getLogger(__name__).exception("Ground-temperature GIF font unavailable")
            st.warning({
                "de": "GIF-Export nicht verfügbar. Das interaktive Diagramm bleibt verfügbar.",
                "ru": "Экспорт GIF недоступен. Интерактивный график остаётся доступным.",
            }.get(locale, "GIF export unavailable. The interactive chart remains available."))
            render_plot(animated_ground_display(animated_profile_figure(profile, measured if not measured.empty else None),locale),msg("ground.animation_note"))
            return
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

    from epw_climate_analyzer.i18n.runtime import historical_text, historical_message, historical_table
    from epw_climate_analyzer.i18n.widgets import localized_selectbox
    state=st.session_state
    def ht(value):return historical_text(state,value)
    def hm(key,**values):return historical_message(state,key,**values)
    from epw_climate_analyzer.canonical_analysis_menu import heading
    from epw_climate_analyzer.i18n import get_locale
    st.header(heading("Solar and Radiation",get_locale(state)))
    solar = horizontal_irradiance_frame(df)
    specs: list[tuple[str, str, str]] = []
    if has_numeric_observations(df, "global_horizontal_radiation_wh_m2"):
        specs.append(("Global horizontal irradiance", "global_horizontal_irradiance_w_m2", "global_horizontal_radiation_wh_m2"))
    if has_numeric_observations(df, "diffuse_horizontal_radiation_wh_m2"):
        specs.append(("Diffuse horizontal irradiance", "diffuse_horizontal_irradiance_w_m2", "diffuse_horizontal_radiation_wh_m2"))
    if not specs:
        st.info(ht("No measured horizontal radiation observations are available in the selected interval."))
        return

    st.caption(
        ht("GeoSphere cglo/chim originate as measured 10-minute mean horizontal irradiances. The adapter first stores interval irradiation [Wh/m²], and the canonical hourly layer sums those interval energies without changing the energy total. This page converts the hourly Wh/m² value to hourly mean irradiance [W/m²]. DNI and plane-of-array routes remain intentionally unavailable in measured historical mode."))
    options: list[str] = ["Radiation variable explorer", "Monthly radiation", "Radiation totals"]
    if "solar_geometry_site" in df.attrs:
        options.append("Sun path")
    from epw_climate_analyzer.sky_distribution import available_quantities
    if available_quantities(df):
        options.append("Sky radiation distribution")
    has_ghi = any(source == "global_horizontal_radiation_wh_m2" for _, _, source in specs)
    has_temperature = has_numeric_observations(df, "dry_bulb_temperature_c")
    if has_ghi and has_temperature:
        options.extend(["Cooling-risk solar hours", "Reference solar protection screening", "Solar scatter relationships"])
    if "r223_solar_analysis" not in state and "historical_solar_analysis" in state:
        state["r223_solar_analysis"]=state["historical_solar_analysis"]
    chart_group = _select_domain_analysis("Solar and Radiation",options)

    if chart_group == "Radiation variable explorer":
        from epw_climate_analyzer.surface_radiation_views import with_diffuse_fraction,FRACTION
        fraction=with_diffuse_fraction(df)
        labels = [label for label, _, _ in specs]
        if FRACTION in fraction and fraction[FRACTION].notna().any():
            labels.append("Diffuse radiation fraction")
        selected = localized_selectbox(st,state,ht("Variable"), labels, key="historical_solar_variable",format_func=ht)
        if selected=="Diffuse radiation fraction":
            render_generic_variable_page(fraction,[selected],selected,"Solar diffuse fraction",None,fixed_variable_label=selected)
            return
        column = next(column for label, column, _ in specs if label == selected)
        from epw_climate_analyzer.extended_visualization import compatible_types, probability_figure
        chart_type = localized_selectbox(st,state,ht("Chart type"), ["Profile", "Duration curve", "Month-hour heat map", "Histogram"]+compatible_types(solar,column), key="historical_solar_chart",format_func=ht)
        if chart_type in ("Typical daily profile","Monthly occurrence classes","Ridgeline plot"):
            render_extended_variable_chart(solar,column,"W/m²",chart_type,key_prefix="historical_irradiance")
            return
        if chart_type == "Profile":
            fig=render_profile_controls(solar,column,"W/m²",selected,"historical_solar",default="Hourly")
        elif chart_type == "Duration curve":
            axis_representation=localized_selectbox(st,state,ht("Axis representation"),["Physical hours","Probability [%]"],key="historical_solar_duration_axis",format_func=ht)
            fig=probability_figure(solar,column,"W/m²") if axis_representation=="Probability [%]" else duration_chart(solar, column, f"{selected} duration curve", "W/m²", ascending=False)
        elif chart_type == "Month-hour heat map":
            fig = month_hour_heatmap(solar, column, f"{selected} month-hour heat map", "W/m²")
        else:
            bins = st.slider(ht("Histogram bins"), 10, 120, 40, key="historical_solar_bins")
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
        t_threshold = st.slider(ht("Temperature threshold [°C]"), 15.0, 35.0, 24.0, 0.5, key="historical_solar_t_threshold")
        ghi_threshold = st.slider(ht("Mean GHI threshold [W/m²]"), 50.0, 1000.0, 300.0, 25.0, key="historical_solar_ghi_threshold")
        aggregation = localized_selectbox(st,state,ht("Aggregation"), ["Monthly", "Weekly", "Daily", "Seasonal"], index=0, key="historical_solar_threshold_aggregation",format_func=ht)
        from epw_climate_analyzer.aggregations import threshold_observations
        thermal = threshold_observations(solar["dry_bulb_temperature_c"], t_threshold)
        radiant = threshold_observations(solar["global_horizontal_irradiance_w_m2"], ghi_threshold, lower=0)
        condition = (thermal & radiant).where(thermal.notna() & radiant.notna())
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

    from epw_climate_analyzer.i18n.runtime import historical_text, historical_message, historical_table
    state=st.session_state
    def ht(value):return historical_text(state,value)
    def hm(key,**values):return historical_message(state,key,**values)
    historical_pages = available_historical_pages(dataset.data)
    standard_pages=historical_pages
    extra_fields={}
    if dataset.data.attrs.get("r242a_extended_fixed"):
        from epw_climate_analyzer import measured_science as source_science
        from epw_climate_analyzer.geosphere_extra_fields import EXTRA
        source_fields,_=source_science.fields(dataset)
        extra_codes=set(EXTRA.get(dataset.data.attrs["geosphere_resource_id"],{}))
        extra_fields={c:f for c,f in source_fields.items() if c in extra_codes and f.values.notna().any()}
        pages=set(historical_pages)|{source_science.group_for(f) for f in extra_fields.values()}
        historical_pages=tuple(p for p in NAVIGATION_PAGES if p in pages)
    if NAVIGATION_KEY not in st.session_state or st.session_state[NAVIGATION_KEY] not in historical_pages:
        preferred = "Overview" if "Overview" in historical_pages else "Time Series and Overlay"
        st.session_state[NAVIGATION_KEY] = preferred

    page = _sidebar_layout.render_navigation(st,historical_pages,globals().get("_r219_nav_area"))
    if page == "Climate File Source":
        render_climate_file_source()
        return

    from epw_climate_analyzer.observation_coverage import render as render_coverage
    render_coverage(st,dataset.data.attrs,table=page in ("Overview","Data Quality"))
    reference=None
    if extra_fields and any(source_science.group_for(f)==page for f in extra_fields.values()):
        from epw_climate_analyzer.canonical_analysis_menu import reference_groups
        groups=reference_groups(page,source_fields)
        if page not in standard_pages:
            _r237_render_measured_domain(dataset,page,source_fields)
            return
        if groups:
            def reference(mode,standard,*,extras=None):
                return _r237_render_measured_domain(dataset,page,source_fields,
                    analysis_mode=mode,standard_frame=standard,standard_extras=extras)
            reference.modes=tuple(groups)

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
        "Psychrometrics",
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
        if page=="Time Series and Overlay":
            st.caption(hm("prepare_error",error=exc))
            _r243_render_reference_overlay(dataset)
            return
        st.error(hm("prepare_error",error=exc))
        if reference is not None:
            _r237_render_measured_domain(dataset,page,source_fields)
        return

    if page=="Time Series and Overlay":
        _r243_render_reference_overlay(dataset,physical_frame=full_df)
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
        if reference is not None:
            # Missing complete physical hours is not evidence that native
            # reference records are missing. Reuse the already-rendered filter.
            _r237_render_measured_domain(dataset,page,source_fields,standard_frame=filtered_df)
            return
        st.warning(ht("The current filters remove all data. Adjust the date, month or hour filter."))
        return

    source_interval = float(dataset.temporal.native_interval_minutes)
    analysis_interval = float(full_df.attrs.get("canonical_analysis_interval_minutes", 60.0))
    frame_role = str(full_df.attrs.get("canonical_frame_role", "hourly-analysis"))
    climate_area=globals().get("_r219_climate_area",st.sidebar)
    climate_area.write(f"**{dataset.location.city}, {dataset.location.country}**")
    if frame_role == "native-diagnostics":
        climate_area.caption(hm("source_native",cadence=f"{source_interval:g}"))
        if page=="Data Quality":st.caption(hm("rows_native",count=f"{len(filtered_df):,}"))
    else:
        climate_area.caption(
            hm("source_analysis",source=f"{source_interval:g}",analysis=f"{analysis_interval:g}")
        )
        if page=="Data Quality":st.caption(hm("rows_hourly",count=f"{len(filtered_df):,}"))
    if page=="Data Quality":
        with st.expander(ht("Data provenance"), expanded=False):
            st.caption(dataset.provenance.dataset)
            st.caption(hm("cadence_source",value=f"{source_interval:g}"))
            st.caption(hm("cadence_analysis",value=f"{analysis_interval:g}"))
            st.caption(hm("active_frame",role=ht("native source diagnostics" if frame_role == "native-diagnostics" else "canonical hourly analysis")))
            st.caption(hm("calendar",mode=dataset.temporal.calendar_mode))
            if pressure_mode == "Measured station pressure with fallback median":
                st.caption(hm("pressure_measured",value=f"{active_pressure:,.0f}"))
            else:
                st.caption(hm("pressure_calc",value=f"{active_pressure:,.0f}"))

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
        st.caption(ht("Threshold conditions are evaluated on the canonical hourly analysis series. Physically incomplete source hours are absent and contribute no duration."))
        native_ground_df = apply_active_global_filter(prepare_historical_native_diagnostic_frame(dataset))
        render_temperature(
            filtered_df,
            ground_source_label="GeoSphere measured",
            ground_native_df=native_ground_df,
            reference=reference,
        )
    elif page in {"Humidity and Psychrometrics", "Psychrometrics"}:
        st.caption(ht("Moisture-threshold hours are evaluated on the canonical hourly analysis series. Physically incomplete source hours are absent and contribute no duration."))
        render_humidity(filtered_df, pressure_pa=active_pressure,reference=reference,full_df=full_df)
    elif page == "Solar and Radiation":
        render_historical_solar(filtered_df)
    elif page == "Shading analysis":
        render_shading_design(filtered_df)
    elif page == "Outdoor Thermal Comfort":
        render_outdoor_comfort(filtered_df)
    elif page == "Sky and Daylight":
        render_sky_daylight(filtered_df, latitude=float(dataset.location.latitude),reference=reference)
    elif page == "Wind and Ventilation":
        render_wind(filtered_df,reference=reference)
    elif page == "Natural Ventilation":
        st.caption(
            ht("GeoSphere natural-ventilation suitability uses canonical hourly T/RH-derived psychrometrics and, when available, measured hourly wind speed. No EPW-only field is required for this route."))
        render_natural_ventilation(filtered_df, pressure_pa=active_pressure,reference_df=full_df)
    elif page == "HVAC and Passive Design":
        st.caption(
            ht("Historical HVAC/passive-design indicators use canonical hourly temperature and psychrometrics. Solar-shading indicators are included only when measured GHI exists in the selected GeoSphere interval."))
        render_hvac_passive(filtered_df)
    elif page == "Precipitation and Snow":
        native_precipitation_df = apply_active_global_filter(prepare_historical_native_diagnostic_frame(dataset))
        st.caption(
            ht("Dual-resolution semantics: conserved liquid-precipitation totals and measured duration use the canonical hourly analysis frame; source-record occurrence, true native-interval precipitation extremes and snow-state duration/season indices use provider-native observations under the same global Data filter."))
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

    from epw_climate_analyzer import universal_comparison as unified
    comparison_available=unified.navigation_available(st.session_state,None,dataset)
    pages = [p for p in NAVIGATION_PAGES if p != "Climate Anomalies" and (p != "Compare Climates" or comparison_available)]
    if st.session_state.get(NAVIGATION_KEY) not in pages:
        st.session_state[NAVIGATION_KEY] = "Overview"
    page = _sidebar_layout.render_navigation(st,pages,globals().get("_r219_nav_area"))
    if page == "Climate File Source":
        st.session_state.setdefault("climate_source_mode", "Generate climate")
        render_climate_file_source()
        return
    product = st.session_state.get(PRODUCT_KEY)
    if not isinstance(product, EngineProduct) or product.dataset is not dataset:
        st.error(_safe_session_message("source.generated_missing","The selected year has no matching complete output package. Return to the climate source."))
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
        st.warning(_safe_session_message("historical.empty_filter","The current filters remove all data."))
        return
    climate_area=globals().get("_r219_climate_area",st.sidebar)
    climate_area.write(dataset.display_name)
    climate_area.caption(f"{dataset.temporal.calendar_mode} · {dataset.temporal.timezone_name}")
    if page=="Data Quality":st.caption(f"Hourly records: {len(data):,}")
    with st.expander("Sources, definitions and qualification", expanded=False):
        _scope(st, product)
        st.caption(_safe_session_message("source.generated_scope","Hourly states are sampled at interval end; irradiation and precipitation cover the preceding interval. Unavailable fields remain missing."))
    st.caption(_safe_session_message("source.generated_research","Research climate · independent local accuracy and production readiness are not qualified."))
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
    elif page in {"Humidity and Psychrometrics", "Psychrometrics"}:
        st.caption(f"RH, guide curves, distribution bins and contour masks use {full.attrs['ige_display_water_curve']}. "
                   "Point humidity ratios keep their hourly pressure. Guides and RH-bin coordinates use the year's median pressure; the contour's physical envelope uses the lowest source pressure so valid hourly states are retained. Wet-bulb estimates use liquid-water adiabatic saturation at hourly pressure; wet-bulb guide curves remain unavailable.")
        render_humidity(data, pressure_pa=active_pressure, full_df=full, cyclic=False)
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
        render_natural_ventilation(data, pressure_pa=active_pressure, reference_df=full)
    elif page == "HVAC and Passive Design":
        render_hvac_passive(data)
    else:
        st.header(_safe_session_message("historical.quality","Data quality and source metadata"))
        st.dataframe({"Axis": list(product.report["quality"]), "Status": list(product.report["quality"].values())},
                     hide_index=True, width="stretch")
        with st.expander("Source definitions, geometry and calculation report", expanded=True):
            st.json(product.report)
        _downloads(st, product)


def epw_pressure_selection(st,page):
    """Single EPW pressure authority for active analysis and comparison."""
    return _sidebar_layout.pressure_selection(st,page,[
                "Normal pressure: 101325 Pa",
                "EPW station pressure with fallback median",
                "Altitude-derived standard atmosphere pressure",
                "Custom constant pressure",
            ],source="epw",default=1,help=(
                "Default: use the atmospheric station pressure stored in the EPW for each hourly record. "
                "The median valid EPW pressure is used only as a fallback when an EPW pressure value is missing or invalid."
            ))


def main() -> None:
    """Run the Streamlit Climate Analyzer application."""
    import os
    if os.environ.get("IGE_R246A_CENSUS")=="1":
        st.session_state["_r246b_app_runs"]=st.session_state.get("_r246b_app_runs",0)+1
    if os.environ.get("IGE_R244F_BROWSER")=="1":
        st.session_state["_r244f_full_runs"]=st.session_state.get("_r244f_full_runs",0)+1
    if os.environ.get("IGE_R14_DEGREE_FRAGMENT")=="1":
        st.session_state["_r14_full_runs"]=st.session_state.get("_r14_full_runs",0)+1
    st.sidebar.caption("Building Energy Tools")
    from epw_climate_analyzer.i18n.ui import render_language_selector, ui_text
    render_language_selector(st, APP_NAME)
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
    from epw_climate_analyzer import website_performance_probe as web_probe
    startup_started=web_probe.clock()
    stages=ensure_initialized()
    web_probe.record("startup initialization",startup_started)
    deferred=[r["stage"] for r in stages if r["status"] not in ("ready","already loaded") and r["stage"] not in ("UTCI (conditional)","Folium")]
    failed=[row for row in stages if row.get("status")=="failed" and row.get("stage") not in ("UTCI (conditional)","Folium")]
    if failed:
        # Preserve full diagnostics in the server log; the public message
        # deliberately excludes import paths, configuration and secrets.
        import logging
        logging.getLogger(__name__).error("Core startup failed: %s",failed)
        st.error(_safe_session_message("diagnostics.library_init","The server could not initialize required calculation libraries. Please contact the application maintainer; technical details are recorded in the server log."))
        st.stop()
    # Deferred proactive warmup is a diagnostic state, not a user-facing
    # failure. Actual failed initialization above still stops the application;
    # all operation-specific memory admission guards remain in force.
    try:
        from epw_climate_analyzer import p6_report as report_runtime,session_memory as session_runtime
    except ImportError:
        import logging
        logging.getLogger(__name__).exception("Report runtime dependency import failed")
        st.error("A required report library could not be loaded. Please contact the application maintainer; technical details are recorded in the server log.")
        st.stop()
    from epw_climate_analyzer import session_reaper as reaper_runtime
    from epw_climate_analyzer.startup_runtime import current_runtime_guard
    presentation_runtime=current_runtime_guard().ensure_current_legend_runtime()
    if getattr(presentation_runtime,"RUNTIME_PRESENTATION_SCHEMA",None)!="MEM-PERF-R11-TURNTABLE":
        st.error(_safe_session_message("diagnostics.chart3d_reboot","Reboot the app once via Manage app to activate the updated 3D chart presentation."))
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
    lifecycle_started=web_probe.clock()
    high_pressure=begin_rerun(st.session_state,st.session_state.get(NAVIGATION_KEY))
    web_probe.record("memory lifecycle",lifecycle_started)
    _r219_filter_area=st.sidebar.container()
    _r219_filter_panel=None
    report_area=st.sidebar.container()
    service_area=st.sidebar.container()
    if (high_pressure or st.session_state.get(_sidebar_layout.SERVICE_KEY) or
            st.session_state.get(NAVIGATION_KEY,"Climate File Source")!="Climate File Source"):
        st.session_state.pop("_r236_retained_measured_map",None)
    if high_pressure and not st.session_state.get(_sidebar_layout.SERVICE_KEY):
        service_area.warning(setting_text(st.session_state,"High memory pressure · see Service & Diagnostics."))
    if _sidebar_layout.render_service(st,service_area,render_service_memory):
        pages=st.session_state.get("_r219_available_pages")
        if pages:_sidebar_layout.render_navigation(st,pages,_r219_nav_area)
        _r219_climate_area.caption(ui_text(st.session_state, "service.active_climate"))
        return
    if os.environ.get("IGE_R14_BROWSER_QUALIFICATION")=="1":
        render_qualification_snapshot(st,service_area)
    from epw_climate_analyzer.measured_progress import render_receipt as render_download_receipt
    render_download_receipt(st)
    if os.environ.get("IGE_R235Q_EPW_BROWSER")=="1":
        receipt=st.session_state.get("_r244f_hf3_epw_acquisition")
        if receipt is not None:
            import json
            with st.container(key="_r244f_hf3_epw_acquisition"):
                st.text(json.dumps(receipt,sort_keys=True))
    profile_diagnostic("report sidebar status",render_report_status,st,report_area)
    if st.session_state.pop("_mem_r12_reset_notice",False):
        st.success(ui_text(st.session_state, "common.reset_notice"))
    if os.environ.get("IGE_R245B_BROWSER_YEARS"):
        from epw_climate_analyzer.chart_performance_probe import seed_fixture
        seed_fixture(st.session_state,set_active_canonical_climate,NAVIGATION_KEY)
    active_file = get_active_climate_file()
    active_canonical = get_active_canonical_climate()

    from epw_climate_analyzer import measured_comparison as measured_compare
    if measured_compare.enabled():
        from epw_climate_analyzer import universal_comparison as unified
        state=st.session_state
        available=unified.navigation_available(state,active_file,active_canonical)
        if not available and state.get(NAVIGATION_KEY)=="Compare Climates":
            state[NAVIGATION_KEY]="Climate File Source"
        if active_file is None and active_canonical is None and state.get(NAVIGATION_KEY)!="Compare Climates":
            _sidebar_layout.render_navigation(st,("Climate File Source",),_r219_nav_area)
        if available and state.get(NAVIGATION_KEY)=="Compare Climates":
            allowed=state.get("_r219_available_pages",NAVIGATION_PAGES)
            if "Compare Climates" not in allowed:allowed=(*allowed,"Compare Climates")
            _sidebar_layout.render_navigation(st,allowed,_r219_nav_area)
            records=measured_compare.basket(state)
            from epw_climate_analyzer import measured_comparison_ui as compare_ui
            def manager():
                unified.render_manager(st,active_file,active_canonical,
                    render_r223_epw_comparison_basket,
                    lambda slot,accept:compare_ui.editor(st,slot,accept,render_station_catalogue_filters,_r235c_map))
            _ensure_analysis_dependencies(include_solar=False,include_comparison=True)
            pressure_mode,custom_pressure=epw_pressure_selection(st,"Compare Climates")
            from epw_climate_analyzer.measured_memory import AdmissionError
            try:
                render_r223_epw_comparison(active_file,pressure_mode,custom_pressure,DEFAULT_PRESSURE_PA,
                    manager=manager,measured_records=records)
            except AdmissionError as exc:st.warning(str(exc))
            return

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
        from epw_climate_analyzer.measured_memory import analysis
        # Recover from a refused large analysis without normalizing the old
        # measured fields just to render the source browser.
        if st.session_state.get(NAVIGATION_KEY)=="Climate File Source":
            _sidebar_layout.render_navigation(st,st.session_state.get("_r219_available_pages",NAVIGATION_PAGES),_r219_nav_area)
            render_climate_file_source()
            return
        with analysis(active_canonical,st.session_state):
            from epw_climate_analyzer.measured_canonical import enabled as r237_enabled
            measured_domain=_r237_render_measured_domain if r237_enabled() else None
            if active_canonical.data.attrs.get("r233c3_native_only"):
                from epw_climate_analyzer import meteoswiss_ui
                meteoswiss_ui.render_analysis(st,active_canonical,render_climate_file_source,_r219_nav_area,
                    render_reference_overlay=_r243_render_reference_overlay,
                    **({"render_measured_domain":measured_domain} if measured_domain else {}))
                return
            from epw_climate_analyzer import measured_science
            if measured_science.applicable(active_canonical):
                # Direct native analysis route: avoid the legacy monthly wrapper
                # and never pass calendar labels into canonical hourly physics.
                from epw_climate_analyzer import native_calendar_ui
                from types import SimpleNamespace
                native_calendar_ui.render_analysis(SimpleNamespace(st=st,NAVIGATION_PAGES=NAVIGATION_PAGES,
                    NAVIGATION_KEY=NAVIGATION_KEY,_r219_nav_area=_r219_nav_area,
                    render_climate_file_source=render_climate_file_source,
                    render_measured_domain=measured_domain,
                    render_reference_overlay=_r243_render_reference_overlay),active_canonical)
                return
            render_canonical_climate_analysis(active_canonical)
            return

    if NAVIGATION_KEY not in st.session_state or st.session_state[NAVIGATION_KEY] not in NAVIGATION_PAGES:
        st.session_state[NAVIGATION_KEY] = "Overview"

    page = _sidebar_layout.render_navigation(st,NAVIGATION_PAGES,globals().get("_r219_nav_area"))

    if page == "Climate File Source":
        render_climate_file_source()
        return

    pressure_mode,custom_pressure=epw_pressure_selection(st,page)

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

    # EPW has no native wet-bulb field. Only its derived psychrometric route
    # supplies the calculated value; native measured sources retain their provenance.
    if include_psychrometrics and "wet_bulb_temperature_c" in full_df.columns:
        full_df.attrs["calculated_wet_bulb"]=True
    if "tmy" in active_file.name.lower():
        full_df.attrs["canonical_calendar_mode"]="typical_year"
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
    filter_started=web_probe.clock()
    filtered_df = sidebar_filters(full_df)
    web_probe.record("EPW filtering",filter_started)
    if filtered_df.empty and page!="Report":
        st.warning(ui_text(st.session_state,"historical.empty_filter"))
        return

    climate_area=globals().get("_r219_climate_area",st.sidebar)
    climate_area.write(f"**{epw.location.city}, {epw.location.country}**")
    if page=="Data Quality":
        from epw_climate_analyzer.i18n import get_locale
        from epw_climate_analyzer.i18n.formatting import format_number
        locale=get_locale(st.session_state)
        def fmt(value):return format_number(value,locale=locale,decimals=0,grouping=True)
        st.caption(ui_text(st.session_state,"fq14.rows_view",selected=fmt(len(filtered_df)),total=fmt(len(full_df))))
        with st.expander(ui_text(st.session_state,"historical.data_provenance"), expanded=False):
            st.caption(ui_text(st.session_state,"fq14.source_file",name=epw.name))
            st.caption(active_file.source)
            if pressure_mode == "EPW station pressure with fallback median":
                st.caption(ui_text(st.session_state,"fq14.epw_pressure",value=fmt(active_pressure)))
            else:
                st.caption(ui_text(st.session_state,"historical.pressure_calc",value=fmt(active_pressure)))

    from epw_climate_analyzer.p6_report import set_context
    import hashlib
    set_context(st.session_state,page=page,source=active_file.name,location=f"{epw.location.city}, {epw.location.country}",
                df=filtered_df,extra={"pressure mode":pressure_mode,"custom pressure":custom_pressure,"guide pressure Pa":active_pressure},site=epw.location,
                source_id=hashlib.sha256(payload).hexdigest())
    if page == "Report":
        from epw_climate_analyzer.p6_report import render_report
        render_report(filtered_df,full_df)
        return
    if page == "Overview":
        render_overview(epw, filtered_df, full_df, issues, source_name=active_file.name)
    elif page == "Temperature":
        render_temperature(filtered_df, ground_source_label="EPW calculated")
    elif page in {"Humidity and Psychrometrics", "Psychrometrics"}:
        render_humidity(filtered_df, pressure_pa=active_pressure,full_df=full_df,cyclic=True)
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
        from epw_climate_analyzer.i18n import get_locale,tr
        from epw_climate_analyzer.i18n.extended_surface import message as public_message
        st.header(tr("nav.anomalies",locale=get_locale(st.session_state)))
        st.info(public_message(st.session_state,"anomaly_typical"))
    elif page == "Natural Ventilation":
        render_natural_ventilation(filtered_df, pressure_pa=active_pressure,reference_df=full_df)
    elif page == "HVAC and Passive Design":
        render_hvac_passive(filtered_df)
    elif page == "Compare Climates":
        render_r223_epw_comparison(active_file, pressure_mode, custom_pressure, active_pressure)
    else:
        render_data_quality(epw, filtered_df, issues)



def _r243_render_reference_overlay(dataset,fields=None,*,physical_frame=None):
    """Render the canonical Overlay page using one global filter for every field."""
    from epw_climate_analyzer import measured_science as science,universal_overlay as universal
    from epw_climate_analyzer.i18n.public_surface import message
    from epw_climate_analyzer.p6_report import set_context
    _ensure_analysis_dependencies(include_solar=False,include_comparison=False)
    if fields is None:fields,_=science.fields(dataset)
    frame=physical_frame if physical_frame is not None else pd.DataFrame(index=pd.DatetimeIndex([],tz=dataset.data.index.tz))
    try:
        resolution=universal.reference_resolution(dataset,fields)
        from epw_climate_analyzer.scientific_cache import frame as cached_frame
        # Physical preparation options can change the available derived fields.
        # Do not reuse a coordinate envelope across different physical inputs.
        anchor=(universal.filter_anchor(frame,fields,VARIABLES,resolution) if not frame.empty else
            cached_frame(dataset,"reference_filter_anchor",(resolution,tuple(fields)),
                         lambda:universal.filter_anchor(frame,fields,VARIABLES,resolution)))
        if anchor.empty:
            st.header(message(st.session_state,"overlay_header"))
            st.info(message(st.session_state,"no_series"));return
        selected=sidebar_filters(anchor)
        frame,fields=universal.restrict(frame,fields,selected.index)
    except ValueError as exc:
        st.error(str(exc));return
    st.session_state.pop("_active_filtered_export_df",None)
    set_context(st.session_state,page="Time Series and Overlay",source=dataset.display_name,
        location=f"{dataset.location.city}, {dataset.location.country}",site=dataset.location,
        source_id=dataset.climate_id,extra={"time basis":"Chronological",
            "source resolution":resolution,"selected reference labels":len(selected),
            "first timestamp":str(selected.index.min()),"last timestamp":str(selected.index.max())})
    render_time_series_overlay(frame,reference_fields=fields,dataset=dataset)


def _r237_render_measured_domain(dataset,page,fields,*,analysis_mode=None,standard_frame=None,standard_extras=None):
    """Reuse the actual EPW explorer, without inventing hourly source values."""
    from epw_climate_analyzer.measured_canonical import render_domain
    _ensure_analysis_dependencies(include_solar=False,include_comparison=False)
    # Mixed routes already rendered the global Data filter once.
    filters=sidebar_filters if standard_frame is None else apply_active_global_filter
    return render_domain(st,dataset,page,fields,filters,render_generic_variable_page,VARIABLES,render_plot,
        analysis_mode=analysis_mode,standard_frame=standard_frame,standard_extras=standard_extras)

def _execute_page():
    """Per-run UI shell and transient export cleanup; no request stored globally."""
    from epw_climate_analyzer.startup_runtime import begin_script,end_script
    from epw_climate_analyzer import chart_performance_probe as perf_probe
    from epw_climate_analyzer import website_performance_probe as web_probe
    web_token=web_probe.begin()
    probe=perf_probe.begin()
    shell_started=web_probe.clock()
    _render_page_shell()
    web_probe.record("page shell",shell_started)
    token=begin_script(main)
    from epw_climate_analyzer.measured_memory import AdmissionError
    completed=False
    try:
        main()
        completed=True
    except AdmissionError as exc:
        st.warning(str(exc))
        # Recovery must remain reachable even if admission stopped navigation.
        if st.button(_safe_session_message("diagnostics.return_source","Return to climate source"),key="_r244a_return_source"):
            queue_navigation(st.session_state,"Climate File Source");st.rerun()
    finally:
        st.session_state.pop("_active_filtered_export_df",None)
        end_script(token,st.session_state.get(NAVIGATION_KEY,"Climate File Source"))
        try:perf_probe.finish(probe,st,completed)
        finally:web_probe.finish(web_token,st,completed,st.session_state.get(NAVIGATION_KEY,"Climate File Source"))

if __name__ == "__main__":
    import os
    if os.environ.get("IGE_R143_PERSISTENT_APP")=="1":
        from epw_climate_analyzer.persistent_app_runtime import execute
        execute(__file__)
    else:
        _execute_page()

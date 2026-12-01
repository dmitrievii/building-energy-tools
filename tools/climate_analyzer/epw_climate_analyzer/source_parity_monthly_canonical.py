"""Canonical-page UI binding for GeoSphere ``klima-v2-1m``.

The monthly resource changes temporal capabilities, not the product information
architecture. It therefore uses the same top-level analysis pages and shared
chart engines as EPW and higher-resolution GeoSphere resources. Controls that
would imply sub-monthly information are removed or capability-gated.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Mapping

import pandas as pd

from . import geosphere
from .i18n.public_surface import message,shown,table_display
from .i18n.widgets import localized_selectbox,localized_multiselect
from .i18n.filters import filter_text,filter_option,filter_month
from .i18n.formatting import format_number
from .i18n import get_locale,tr
from .geosphere_monthly import (
    MONTHLY_DOI,
    MONTHLY_RESOURCE_ID,
    monthly_coverage_table,
)


MONTHLY_ALLOWED_GENERIC_CHART_TYPES = (
    "Profile with min-mean-max ribbon",
    "Middle 90% range with median",
    "Heat map",
    "Histogram",
    "Monthly boxplot",
    "Monthly violin plot",
)
MONTHLY_ALLOWED_AGGREGATIONS = ("Monthly", "Annual")
MONTHLY_HEATMAP_PERIODS = ("Month",)
MONTHLY_COMPARE_DIMENSIONS = ("Year",)

# Provider monthly statistics that have a direct, physically compatible
# canonical interpretation at the source interval (= one calendar month).
# The provider-native columns remain in the frame as well.
_MONTHLY_CANONICAL_ALIASES: dict[str, str] = {
    "tl_mittel": "dry_bulb_temperature_c",
    "tlmin": "dry_bulb_temperature_min_c",
    "tlmax": "dry_bulb_temperature_max_c",
    "rf_mittel": "relative_humidity_pct",
    "tp_mittel": "dew_point_temperature_c",
    "p": "atmospheric_station_pressure_pa",
    "rr": "liquid_precipitation_depth_mm",
    "so_h": "sunshine_duration_s",
    "tb10_mittel": "ground_temperature_0_10m_c",
    "tb20_mittel": "ground_temperature_0_20m_c",
    "tb50_mittel": "ground_temperature_0_50m_c",
    "tb100_mittel": "ground_temperature_1_00m_c",
    "tb200_mittel": "ground_temperature_2_00m_c",
}


def _normalise_unit(value: object) -> str:
    return str(value or "").strip().lower().replace("℃", "°c").replace(" ", "")


def _alias_scale(provider: str, unit: str) -> float | None:
    normalized = _normalise_unit(unit)
    if provider == "p":
        if normalized in {"hpa", "mbar"}:
            return 100.0
        if normalized == "pa":
            return 1.0
        return None
    if provider == "so_h":
        if normalized in {"h", "hr", "hour", "hours"}:
            return 3600.0
        if normalized in {"s", "sec"}:
            return 1.0
        return None
    return 1.0


def monthly_analysis_frame(dataset: Any) -> pd.DataFrame:
    """Return provider-native monthly data plus safe canonical aliases."""
    source = dataset.data
    frame = source.copy()
    frame.attrs.update(source.attrs)
    metadata = source.attrs.get("geosphere_parameter_metadata", {})
    aliases: dict[str, str] = {}
    if isinstance(metadata, Mapping):
        for provider, canonical in _MONTHLY_CANONICAL_ALIASES.items():
            if provider not in frame.columns:
                continue
            info = metadata.get(provider, {})
            unit = str(info.get("unit") or "") if isinstance(info, Mapping) else ""
            scale = _alias_scale(provider, unit)
            if scale is None:
                continue
            frame[canonical] = pd.to_numeric(frame[provider], errors="coerce") * float(scale)
            aliases[provider] = canonical
    frame.attrs["geosphere_monthly_canonical_aliases"] = aliases
    frame.attrs["canonical_frame_role"] = "native-monthly"
    frame.attrs["canonical_native_resolution"] = "monthly"
    frame.attrs["canonical_calendar_mode"] = dataset.temporal.calendar_mode
    frame.attrs["canonical_analysis_resolution"] = "monthly"
    return frame


def _classify_monthly_parameter(provider: str, long_name: str) -> str | None:
    """Classify one provider parameter into the existing canonical page taxonomy."""
    name = str(provider).strip().lower()
    text = f"{name} {str(long_name).strip().lower()}"

    if (
        name.startswith(("tl", "tb", "ts", "gras", "bet"))
        or name.startswith("temp")
        or name in {"frost", "eis", "sommer", "tropen", "stfrost", "gradt"}
        or "temperatur" in text
        or "frost" in text
    ):
        return "Temperature"
    if (
        name.startswith(("rf", "dampf", "absf", "feucht", "schwuel", "eschwuel", "enth", "aequi", "efftemp"))
        or "feuchte" in text
        or "humidity" in text
        or "dampf" in text
        or "taupunkt" in text
    ):
        return "Humidity and Psychrometrics"
    if name.startswith(("cglo", "global")) or "strahlung" in text or "radiation" in text:
        return "Solar and Radiation"
    if (
        name.startswith(("so", "sonn", "sicht", "nebel", "heit", "trueb", "schoenw"))
        or "sonnen" in text
        or "sunshine" in text
        or "sicht" in text
        or "nebel" in text
        or "cloud" in text
    ):
        return "Sky and Daylight"
    if (
        name.startswith(("bewm", "dd", "w6", "w8", "v60", "v70", "v80", "v100"))
        or "wind" in text
    ):
        return "Wind and Ventilation"
    if (
        name.startswith(("rr", "sch", "sh", "hagel", "graupel", "reif", "raureif"))
        or "niederschlag" in text
        or "precip" in text
        or "schnee" in text
        or "snow" in text
        or "hagel" in text
    ):
        return "Precipitation and Snow"
    return None


def _standard_label_for_column(legacy: Any, column: str) -> str | None:
    for label, value in legacy.VARIABLES.items():
        if isinstance(value, tuple) and len(value) >= 2 and str(value[0]) == str(column):
            return str(label)
    return None


def monthly_variable_registry(legacy: Any, dataset: Any, frame: pd.DataFrame) -> tuple[dict[str, list[str]], dict[str, str]]:
    """Register monthly fields in the shared variable vocabulary and page taxonomy."""
    source = dataset.data
    metadata = source.attrs.get("geosphere_parameter_metadata", {})
    physical = tuple(source.attrs.get("geosphere_selected_physical_parameters", ()))
    aliases = frame.attrs.get("geosphere_monthly_canonical_aliases", {})
    groups: dict[str, list[str]] = defaultdict(list)
    label_to_provider: dict[str, str] = {}
    used_labels: set[str] = set()

    for provider in physical:
        if provider not in frame.columns:
            continue
        info = metadata.get(provider, {}) if isinstance(metadata, Mapping) else {}
        long_name = str(info.get("long_name") or provider) if isinstance(info, Mapping) else str(provider)
        provider_unit = str(info.get("unit") or "") if isinstance(info, Mapping) else ""
        canonical = aliases.get(provider) if isinstance(aliases, Mapping) else None

        label: str
        column: str
        unit: str
        standard = _standard_label_for_column(legacy, str(canonical)) if canonical else None
        if standard:
            label = standard
            column, unit = legacy.VARIABLES[standard]
        else:
            label = long_name
            if label in used_labels or label in legacy.VARIABLES:
                label = f"{long_name} — {provider}"
            column = str(provider)
            unit = provider_unit
            legacy.VARIABLES[label] = (column, unit)

        if label not in used_labels:
            used_labels.add(label)
            label_to_provider[label] = str(provider)
            groups["Time Series and Overlay"].append(label)
            page = _classify_monthly_parameter(str(provider), long_name)
            if page:
                groups[page].append(label)

    return dict(groups), label_to_provider


def monthly_page_names(groups: Mapping[str, list[str]]) -> tuple[str, ...]:
    pages: list[str] = ["Climate File Source", "Overview"]
    for page in (
        "Temperature",
        "Humidity and Psychrometrics",
        "Solar and Radiation",
        "Sky and Daylight",
        "Wind and Ventilation",
        "Precipitation and Snow",
    ):
        if groups.get(page):
            pages.append(page)
    if groups.get("Time Series and Overlay"):
        pages.append("Time Series and Overlay")
        pages.append("Climate Anomalies")
    pages.append("Report")
    pages.append("Data Quality")
    return tuple(pages)


def _monthly_sidebar_filters(legacy: Any, df: pd.DataFrame) -> pd.DataFrame:
    st = legacy.st
    from . import sidebar_layout as layout
    area=getattr(legacy,"_r219_filter_area",st.sidebar)
    panel=getattr(legacy,"_r219_filter_panel",None)
    if panel is None:panel=layout.filter_panel(st,area)
    if df.empty:
        st.session_state["_active_filtered_export_df"] = df
        return df

    source_start = pd.Timestamp(df.index.min())
    source_end = pd.Timestamp(df.index.max())
    years = legacy.available_years(df)
    layout.restore_filters(st.session_state,source_start,source_end,years)
    state=st.session_state
    panel.caption(filter_text(state,"available",
        start=f"{filter_month(state,source_start.month)} {source_start.year}",
        end=f"{filter_month(state,source_end.month)} {source_end.year}"))
    panel.caption(filter_text(state,"monthly_native_note"))

    range_mode = localized_selectbox(
        panel,state,filter_text(state,"range"),
        ["All available", "Year", "Custom"],
        index=0,key="global_data_range_mode",
        format_func=lambda value:filter_option(state,value),
    )
    ranged = df
    selected_year: int | None = None
    start_value = None
    end_value = None
    if range_mode == "Year":
        selected_year = int(
            panel.selectbox(
                filter_text(state,"year"),
                years,
                index=max(len(years) - 1, 0),
                key="global_data_range_year",
            )
        )
        ranged = legacy.filter_year(df, selected_year)
    elif range_mode == "Custom":
        cols = panel.columns(2)
        start_date = cols[0].date_input(
            filter_text(state,"from_date"),
            value=source_start.date(),
            min_value=source_start.date(),
            max_value=source_end.date(),
            key="global_data_range_start_date",
        )
        end_date = cols[1].date_input(
            filter_text(state,"to_date"),
            value=source_end.date(),
            min_value=source_start.date(),
            max_value=source_end.date(),
            key="global_data_range_end_date",
        )
        start_value = pd.Timestamp(start_date)
        end_value = pd.Timestamp(end_date) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
        if start_value > end_value:
            panel.error(filter_text(state,"invalid_range"))
            ranged = df.iloc[0:0].copy()
        else:
            ranged = legacy.filter_datetime_range(df, start=start_value, end=end_value)

    ranged_years = legacy.available_years(ranged) if not ranged.empty else []
    if len(ranged_years) > 1:
        basis = localized_selectbox(
            panel,state,filter_text(state,"basis"),
            [legacy.CHRONOLOGICAL, legacy.CALENDAR_PROFILE, legacy.INTERANNUAL_OVERLAY],
            index=0,key="global_time_basis",
            format_func=lambda value:filter_option(state,value),
            help=filter_text(state,"monthly_basis_help"),
        )
    else:
        basis = legacy.CHRONOLOGICAL
    ranged = legacy.with_time_basis(ranged, basis)

    selected_names = localized_multiselect(
        panel,state,filter_text(state,"months"),
        list(legacy.MONTHS.keys()),
        default=list(legacy.MONTHS.keys()),
        key="global_months_monthly_source",
        format_func=lambda value:filter_month(state,legacy.MONTHS[value]),
    )
    months = [legacy.MONTHS[name] for name in selected_names]
    index = pd.DatetimeIndex(ranged.index)
    filtered = ranged.loc[index.month.isin(months)].copy()
    filtered.attrs.update(ranged.attrs)
    filtered = legacy.with_time_basis(filtered, basis)
    st.session_state["_active_global_filter_spec"] = {
        "range_mode": range_mode,
        "year": selected_year,
        "start": start_value,
        "end": end_value,
        "basis": basis,
        "months": tuple(months),
        "hours": None,
        "native_resolution": "monthly",
    }
    st.session_state["_active_filtered_export_df"] = filtered
    layout.remember_filters(st.session_state)
    layout.filter_summary(area,st.session_state["_active_global_filter_spec"],state)
    return filtered


def _monthly_interpretation(_df: pd.DataFrame, _column: str, label: str, unit: str) -> str:
    suffix = f" [{unit}]" if unit else ""
    return (
        f"{label.capitalize()}{suffix} is shown at the native GeoSphere monthly resolution. "
        "No hourly or daily values are reconstructed, interpolated or inferred."
    )


def _render_monthly_generic(legacy: Any, df: pd.DataFrame, labels: list[str], title: str) -> None:
    if not labels:
        legacy.st.info(message(legacy.st.session_state,"no_monthly_variables"))
        return
    st = legacy.st
    real_selectbox = st.selectbox

    def selectbox(label: str, options: Any, *args: Any, **kwargs: Any):
        values = list(options)
        replacement = None
        if label == "Chart type":
            replacement = [value for value in values if value in MONTHLY_ALLOWED_GENERIC_CHART_TYPES]
        elif label == "Aggregation":
            replacement = list(MONTHLY_ALLOWED_AGGREGATIONS)
        elif label == "Heat-map aggregation":
            replacement = ["Month"]
            kwargs["disabled"] = True
        elif label == "Compare across":
            replacement = ["Year"]
            kwargs["disabled"] = True
        if replacement is not None:
            values = replacement
            kwargs["index"] = 0
        return real_selectbox(label, values, *args, **kwargs)

    st.selectbox = selectbox
    try:
        legacy.render_generic_variable_page(
            df,
            labels,
            labels[0],
            title,
            _monthly_interpretation,
        )
    finally:
        st.selectbox = real_selectbox


def _render_monthly_overview(legacy: Any, dataset: Any, filtered: pd.DataFrame) -> None:
    st = legacy.st
    st.header(message(st.session_state,"overview"))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(message(st.session_state,"first_month"), pd.Timestamp(filtered.index.min()).strftime("%Y-%m"))
    c2.metric(message(st.session_state,"last_month"), pd.Timestamp(filtered.index.max()).strftime("%Y-%m"))
    c3.metric(message(st.session_state,"monthly_records"), format_number(len(filtered),locale=get_locale(st.session_state),decimals=0,grouping=True))
    physical = tuple(dataset.data.attrs.get("geosphere_selected_physical_parameters", ()))
    c4.metric(message(st.session_state,"loaded_variables"), len(physical))
    st.subheader(message(st.session_state,"actual_coverage"))
    st.dataframe(table_display(st.session_state,monthly_coverage_table(dataset.data)), hide_index=True, use_container_width=True)
    st.caption(
        message(st.session_state,"coverage_note")
    )


def _render_monthly_quality(legacy: Any, dataset: Any) -> None:
    st = legacy.st
    data = dataset.data
    st.header(message(st.session_state,"quality"))
    st.subheader(message(st.session_state,"per_variable"))
    st.dataframe(table_display(st.session_state,monthly_coverage_table(data)), hide_index=True, use_container_width=True)

    metadata = data.attrs.get("geosphere_parameter_metadata", {})
    physical = tuple(data.attrs.get("geosphere_selected_physical_parameters", ()))
    rows = []
    for provider in physical:
        info = metadata.get(provider, {}) if isinstance(metadata, Mapping) else {}
        rows.append(
            {
                "Provider": provider,
                "Variable": info.get("long_name") or provider,
                "Unit": info.get("unit") or "",
                "Description": info.get("description") or "",
            }
        )
    st.subheader(message(st.session_state,"metadata"))
    st.dataframe(table_display(st.session_state,pd.DataFrame(rows)), hide_index=True, use_container_width=True)

    flag_columns = [column for column in data.columns if str(column).startswith(geosphere.QUALITY_FLAG_COLUMN_PREFIX)]
    if not flag_columns:
        st.info(message(st.session_state,"no_flags"))
        return
    codebooks = data.attrs.get(geosphere.QUALITY_CODEBOOK_ATTR, {})
    quality_rows: list[dict[str, object]] = []
    for column in flag_columns:
        provider = str(column).removeprefix(geosphere.QUALITY_FLAG_COLUMN_PREFIX)
        counts = pd.to_numeric(data[column], errors="coerce").value_counts(dropna=False)
        codebook = codebooks.get(provider, {}) if isinstance(codebooks, Mapping) else {}
        for code, count in counts.items():
            if pd.isna(code):
                state = message(st.session_state,"missing")
            else:
                code_int = int(code)
                state = str(codebook.get(code_int, code_int)) if isinstance(codebook, Mapping) else str(code_int)
            quality_rows.append({"Provider": provider, "Quality state": state, "Months": int(count)})
    st.subheader(message(st.session_state,"loaded_flags"))
    st.dataframe(table_display(st.session_state,pd.DataFrame(quality_rows)), hide_index=True, use_container_width=True)


def render_monthly_canonical_analysis(legacy: Any, dataset: Any) -> None:
    """Render ``klima-v2-1m`` through the shared canonical page architecture."""
    st = legacy.st
    legacy._ensure_analysis_dependencies(include_solar=False, include_comparison=False)
    full = monthly_analysis_frame(dataset)
    groups, _label_to_provider = monthly_variable_registry(legacy, dataset, full)
    pages = monthly_page_names(groups)

    if legacy.NAVIGATION_KEY not in st.session_state or st.session_state[legacy.NAVIGATION_KEY] not in pages:
        st.session_state[legacy.NAVIGATION_KEY] = "Overview"
    from . import sidebar_layout as layout
    page=layout.render_navigation(st,pages,getattr(legacy,"_r219_nav_area",None))
    if page == "Climate File Source":
        legacy.render_climate_file_source()
        return

    filtered = full if page == "Data Quality" else _monthly_sidebar_filters(legacy, full)
    if filtered.empty and page!="Report":
        st.warning(message(st.session_state,"empty_monthly"))
        return

    climate_area=getattr(legacy,"_r219_climate_area",st.sidebar)
    climate_area.write(f"**{dataset.location.city}, {dataset.location.country}**")
    climate_area.caption("GeoSphere Austria · "+tr("period.monthly",locale=get_locale(st.session_state)).lower())
    if page=="Data Quality":
        st.caption(message(st.session_state,"monthly_count",count=format_number(len(filtered),locale=get_locale(st.session_state),decimals=0,grouping=True)))
        with st.expander(tr("historical.data_provenance",locale=get_locale(st.session_state)),expanded=False):
            st.caption(dataset.provenance.dataset)
            st.caption(message(st.session_state,"doi",doi=MONTHLY_DOI))
            st.caption(message(st.session_state,"native_monthly"))
            st.caption(message(st.session_state,"retained_monthly"))

    from .p6_report import set_context
    set_context(st.session_state,page=page,source=dataset.display_name,location=f"{dataset.location.city}, {dataset.location.country}",df=filtered,extra={"native resolution":"monthly","provider":dataset.provenance.provider},site=dataset.location,source_id=dataset.climate_id)
    if page == "Report":
        from .p6_report import render_report
        render_report(filtered,full)
        return
    if page == "Overview":
        from .p6_dashboard import select_overview
        if not select_overview(filtered,legacy.render_plot,location=f"{dataset.location.city}, {dataset.location.country}",source=dataset.display_name,monthly=True):
            _render_monthly_overview(legacy, dataset, filtered)
        return
    if page == "Data Quality":
        _render_monthly_quality(legacy, dataset)
        return
    if page == "Climate Anomalies":
        from .anomaly_ui import panel
        panel(st,filtered,full,legacy.render_plot)
        return
    if page == "Time Series and Overlay":
        # There is intentionally no monthly Plotly renderer here. The source
        # capability layer forwards into the same canonical overlay renderer as
        # every other source; its only job is to gate resolutions/semantics.
        legacy.render_time_series_overlay(filtered)
        return

    titles = {
        "Temperature": "Temperature and extremes",
        "Humidity and Psychrometrics": "Humidity and psychrometrics",
        "Solar and Radiation": "Solar and radiation",
        "Sky and Daylight": "Sky and daylight",
        "Wind and Ventilation": "Wind and ventilation",
        "Precipitation and Snow": "Precipitation and snow",
    }
    st.header(shown(st.session_state,titles.get(page, page)))
    analysis_label = {
        "Temperature": "Temperature variable explorer",
        "Humidity and Psychrometrics": "Humidity variable explorer",
        "Solar and Radiation": "Solar/radiation variable explorer",
        "Sky and Daylight": "Sky/daylight variable explorer",
        "Wind and Ventilation": "Wind variable explorer",
        "Precipitation and Snow": "Precipitation/snow variable explorer",
    }.get(page, "Variable explorer")
    if page == "Precipitation and Snow" and all(
        c in filtered and pd.to_numeric(filtered[c],errors="coerce").notna().any()
        for c in ("dry_bulb_temperature_c","liquid_precipitation_depth_mm")
    ):
        choice=localized_selectbox(st,st.session_state,message(st.session_state,"analysis"),[analysis_label,"Temperature–precipitation diagrams"],
                            key="monthly_precipitation_diagram_analysis",format_func=lambda value:shown(st.session_state,value))
        if choice=="Temperature–precipitation diagrams":
            legacy.render_climate_summary_charts(filtered)
            return
    else:
        localized_selectbox(st,st.session_state,message(st.session_state,"analysis"), [analysis_label], index=0, disabled=True, key=f"monthly_locked_analysis_{page}",format_func=lambda value:shown(st.session_state,value))
    st.caption(
        message(st.session_state,"monthly_capability")
    )
    _render_monthly_generic(legacy, filtered, groups.get(page, []), titles.get(page, page))


def install_monthly_canonical_ui(proxy: Any, parity: Any) -> None:
    """Bind the native-monthly source to canonical analysis pages."""
    if bool(getattr(proxy, "_GEOSPHERE_MONTHLY_CANONICAL_UI_INSTALLED", False)):
        return
    previous = proxy.render_canonical_climate_analysis

    def render(dataset: Any) -> None:
        resource_id = str(getattr(dataset, "data", pd.DataFrame()).attrs.get("geosphere_resource_id", ""))
        if resource_id == MONTHLY_RESOURCE_ID:
            render_monthly_canonical_analysis(proxy, dataset)
            return
        previous(dataset)

    proxy.render_canonical_climate_analysis = render
    proxy._GEOSPHERE_MONTHLY_CANONICAL_UI_INSTALLED = True

"""F5B runtime presentation; preserve canonical provider fields and diagnostic codes."""
from .locale import get_locale
from .translator import tr
_LABELS = {
    "Station": "compare.station",
    "Country": "compare.country",
    "Latitude": "report.stats.latitude",
    "Longitude": "report.stats.longitude",
    "Elevation": "report.stats.elevation",
    "Value": "explorer.value",
    "Metric": "compare.d9_metric",
    "Analysis type": "common.analysis_type",
    "Variable": "explorer.variable",
    "Chart type": "explorer.chart_type",
    "Duration curve": "explorer.duration",
    "Histogram": "explorer.histogram",
    "Physical hours": "explorer.physical_hours",
    "Probability [%]": "explorer.probability",
    "Axis representation": "explorer.axis_representation",
    "Histogram bins": "explorer.bins",
    "Monthly radiation": "solar.analysis.monthly",
    "Radiation totals": "solar.analysis.totals",
    "Sun path": "solar.analysis.sunpath",
    "Cooling-risk solar hours": "solar.analysis.cooling",
    "Reference solar protection screening": "solar.analysis.protection",
    "Diffuse radiation fraction": "solar.fraction",
    "Aggregation": "common.aggregation",
    "Monthly": "period.monthly",
    "Weekly": "period.weekly",
    "Daily": "period.daily",
    "Seasonal": "period.seasonal",
    "Typical daily profile": "explorer.diurnal",
    "Data quality and source metadata": "historical.quality",
    "Temporal/source contract": "historical.contract",
    "Native timeline coverage and gaps": "historical.coverage",
    "Native per-variable measured coverage": "historical.native_variable",
    "Provider quality-flag diagnostics": "historical.flags",
    "Native missing values by measured field": "historical.missing",
    "No missing values occur in the native measured variables in the loaded source interval.": "historical.no_missing",
    "Provider provenance": "historical.provenance",
    "Hourly climate overview": "historical.overview",
    "Hourly-variable availability": "historical.hourly_variable",
    "Quick measured-climate metrics": "historical.quick",
    "Hourly timeline coverage": "historical.hourly_coverage",
    "Hourly analysis records": "historical.hourly_records",
    "Missing analysis hours": "historical.missing_hours",
    "Longest analysis gap": "historical.longest_gap",
    "Hourly mean temperature": "historical.mean_t",
    "Hourly minimum temperature": "historical.min_t",
    "Hourly maximum temperature": "historical.max_t",
    "Mean relative humidity": "historical.mean_rh",
    "Mean wind speed": "historical.mean_wind",
    "Measured GHI total": "historical.ghi_total",
    "Measured horizontal solar radiation": "historical.solar",
    "No measured horizontal radiation observations are available in the selected interval.": "historical.solar_empty",
    "Horizontal irradiance explorer": "historical.solar_explorer",
    "Global horizontal irradiance": "historical.ghi",
    "Diffuse horizontal irradiance": "historical.dhi",
    "Temperature vs GHI": "historical.temp_ghi",
    "Sky radiation distribution": "historical.sky",
    "Profile": "historical.profile",
    "Month-hour heat map": "historical.heatmap",
    "Temperature threshold [°C]": "historical.temperature_threshold",
    "Mean GHI threshold [W/m²]": "historical.ghi_threshold",
    "Data provenance": "historical.data_provenance",
    "The current filters remove all data. Adjust the date, month or hour filter.": "historical.empty_filter",
    "native source diagnostics": "historical.native",
    "canonical hourly analysis": "historical.canonical",
    "Field": "historical.field",
    "Station ID": "historical.station_id",
    "Region": "historical.region",
    "Provider": "historical.provider",
    "Dataset": "historical.dataset",
    "Calendar mode": "historical.calendar_mode",
    "Source cadence": "historical.source_cadence",
    "Canonical analysis cadence": "historical.analysis_cadence",
    "Timezone": "historical.timezone",
    "First source timestamp": "historical.first_timestamp",
    "Last source timestamp": "historical.last_timestamp",
    "Source records in loaded interval": "historical.source_records",
    "Timeline coverage": "historical.timeline_coverage",
    "Expected source records": "historical.expected_records",
    "Observed timestamps": "historical.observed_timestamps",
    "Missing source intervals": "historical.missing_intervals",
    "Gap segments": "historical.gap_segments",
    "Longest missing gap": "historical.longest_missing",
    "Observed duration": "historical.observed_duration",
    "Expected duration": "historical.expected_duration",
    "Provider parameter": "historical.parameter",
    "Flag records": "historical.flag_records",
    "Missing flags": "historical.missing_flags",
    "Observed provider codes": "historical.codes",
    "none": "historical.none",
    "Measured variable": "historical.measured_variable",
    "Missing values": "historical.missing_count",
    "Coverage [%]": "historical.coverage_pct",
    "Observed hours": "historical.observed_hours",
    "This page is calculated from the complete loaded provider-native source interval. Ordinary Climate Analyzer pages use the canonical hourly analysis series. The global analysis Data filter is intentionally not applied here, so user-selected months and hours define the period of the displayed data.": "historical.native_note",
    "Coverage is measured against the requested source interval at the provider-native cadence. Missing source timestamps are not interpolated. Ordinary hourly analyses omit physically incomplete source hours.": "historical.coverage_note",
    "GeoSphere quality codes are retained verbatim at native source cadence. Climate Analyzer reports their observed distributions and shows the observed frequency of each native quality code.": "historical.flags_note",
    "This overview uses the canonical hourly analysis series derived from provider-native observations. Physically incomplete source hours are omitted and variable-local missing values remain missing; native-resolution coverage and gaps are reported on Data Quality.": "historical.overview_note",
    "Coverage indicators describe the complete loaded canonical hourly frame; climate metrics and charts below respect the active global Data filter.": "historical.filter_note",
    "GeoSphere cglo/chim originate as measured 10-minute mean horizontal irradiances. The adapter first stores interval irradiation [Wh/m²], and the canonical hourly layer sums those interval energies without changing the energy total. This page converts the hourly Wh/m² value to hourly mean irradiance [W/m²]. DNI and plane-of-array routes remain intentionally unavailable in measured historical mode.": "historical.solar_note",
    "Threshold conditions are evaluated on the canonical hourly analysis series. Physically incomplete source hours are absent and contribute no duration.": "historical.temp_note",
    "Moisture-threshold hours are evaluated on the canonical hourly analysis series. Physically incomplete source hours are absent and contribute no duration.": "historical.humidity_note",
    "GeoSphere natural-ventilation suitability uses canonical hourly T/RH-derived psychrometrics and, when available, measured hourly wind speed. No EPW-only field is required for this route.": "historical.nv_note",
    "Historical HVAC/passive-design indicators use canonical hourly temperature and psychrometrics. Solar-shading indicators are included only when measured GHI exists in the selected GeoSphere interval.": "historical.hvac_note",
    "Dual-resolution semantics: conserved liquid-precipitation totals and measured duration use the canonical hourly analysis frame; source-record occurrence, true native-interval precipitation extremes and snow-state duration/season indices use provider-native observations under the same global Data filter.": "historical.precip_note",
    "field": "historical.field",
    "missing_count": "historical.missing_count",
    "coverage_pct": "historical.coverage_pct",
    "observed_hours": "historical.observed_hours"
}

def historical_text(state, value):
    key=_LABELS.get(value)
    return tr(key,locale=get_locale(state)) if key else value

def historical_message(state, key, **fields):
    return tr("historical."+key,locale=get_locale(state),**{k:str(v) for k,v in fields.items()})

def diagnostics_text(state,key,**fields):
    return tr("diagnostics."+key,locale=get_locale(state),**{k:str(v) for k,v in fields.items()})

def diagnostic_value(state,value):
    return diagnostics_text(state,"unavailable") if value=="Unavailable" else diagnostics_text(state,"unknown") if value=="unknown" else str(value)

def historical_table(state, frame, *, label_columns=()):
    """Translate a display copy, not the scientific frame or provider codes."""
    out=frame.copy()
    for col in label_columns:
        if col in out.columns:
            out[col]=out[col].map(lambda v:historical_text(state,v) if isinstance(v,str) else v)
    return out.rename(columns=lambda c:historical_text(state,c) if isinstance(c,str) else c)


def historical_metadata_table(state, frame, *, label_columns=("Field",)):
    """Display heterogeneous key/value metadata as text, not mixed Arrow objects.

    This is deliberately separate from historical_table: quantitative
    coverage tables and observation exports must retain numeric dtypes.
    """
    out=frame.copy()
    if "Value" in out.columns:
        out["Value"]=out["Value"].astype("string")
    return historical_table(state,out,label_columns=label_columns)

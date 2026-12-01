"""Shared presentation-only labels for canonical monthly and time-series pages."""
import re
from .translator import tr
from .locale import get_locale
from .explorer import option_label
from .temperature_specific import mark_specific

_LABELS = {
    "Analysis type": "analysis",
    "Time series and overlay": "overlay_header",
    "Time series overlay": "overlay_view",
    "Multivariate analysis": "multivariate",
    "Critical event viewer": "event_viewer",
    "Source resolution: calendar month. Choose whole published months and overlay up to six series. No sub-monthly timestamps are reconstructed or interpolated.": "monthly_resolution",
    "No time-series records are available.": "no_series",
    "From month": "from_month",
    "Through month": "through_month",
    "From date": "from_date",
    "From time": "from_time",
    "Through date": "through_date",
    "Through time": "through_time",
    "The end timestamp must not be earlier than the start timestamp.": "date_order",
    "The selected time range must stay inside the loaded source calendar.": "date_bounds",
    "No numeric climate variables are available for overlay.": "no_variables",
    "Display mode": "display_mode",
    "Overlaid axes": "axes",
    "Multi-panel meteogram": "meteogram",
    "Number of series": "number_series",
    "Series": "series",
    "Line style": "line_style",
    "Solid": "solid",
    "Dashed": "dashed",
    "Dotted": "dotted",
    "Dash-dot": "dash_dot",
    "Line width": "line_width",
    "Line color": "line_color",
    "Opacity": "opacity",
    "The selected interval contains no source records.": "no_interval",
    "All series share the same absolute X-axis. Aggregated series use calendar-aligned complete bins before the selected viewport is applied. Extensive interval quantities are summed, state/intensive quantities are averaged, and wind direction uses a circular mean.": "aggregation",
    "Two physical unit families are shown on separate left and right Y-axes.": "two_axes",
    "The overlay preserves one common time axis for every series. Different temporal resolutions are displayed without upsampling or interpolation; complete aggregation bins retain their physical meaning even when only part of a bin falls inside the visible range.": "overlay_note",
    "Climate time-series overlay": "overlay_title",
    "Climate meteogram": "meteogram_title",
    "Climate overview": "overview",
    "First month": "first_month",
    "Last month": "last_month",
    "Monthly records": "monthly_records",
    "Loaded variables": "loaded_variables",
    "Actual per-variable coverage": "actual_coverage",
    "Coverage is evaluated independently for each provider variable. A valid early sunshine series is retained even when another variable starts later.": "coverage_note",
    "Data quality": "quality",
    "Per-variable coverage": "per_variable",
    "Loaded parameter metadata": "metadata",
    "No quality flags were loaded. Flag transfer is opt-in at source selection.": "no_flags",
    "Loaded quality flags": "loaded_flags",
    "The current Data filter removes all monthly records.": "empty_monthly",
    "Native resolution: monthly": "native_monthly",
    "Native monthly observations are retained.": "retained_monthly",
    "Native monthly source: sub-monthly analyses are unavailable. Only graph operations that remain physically meaningful for published monthly statistics are enabled.": "monthly_capability",
    "No variables for this analysis are available in the active monthly dataset.": "no_monthly_variables",
    "Variable": "variable",
    "Provider": "provider",
    "Unit": "unit",
    "Description": "description",
    "First available": "first_available",
    "Last available": "last_available",
    "Available months": "available_months",
    "Rows": "rows",
    "Coverage [%]": "coverage",
    "Quality state": "quality_state",
    "Months": "months",
    "missing": "missing",
    "Temperature variable explorer": "temp_explorer",
    "Humidity variable explorer": "humidity_explorer",
    "Solar/radiation variable explorer": "solar_explorer",
    "Sky/daylight variable explorer": "sky_explorer",
    "Wind variable explorer": "wind_explorer",
    "Precipitation/snow variable explorer": "precip_explorer",
    "Variable explorer": "variable_explorer",
    "Temperature–precipitation diagrams": "temp_precip",
    "Temperature and extremes": "temp_title",
    "Humidity and psychrometrics": "humidity_title",
    "Solar and radiation": "solar_title",
    "Sky and daylight": "sky_title",
    "Wind and ventilation": "wind_title",
    "Precipitation and snow": "precip_title",
    "Climate summary": "climate_summary",
    "Annual climate dashboard": "annual_dashboard",
    "Building design dashboard": "design_dashboard",
    "Dashboard year": "dashboard_year",
    "No data for dashboard.": "no_dashboard",
    "Active Data filter retained; dashboard plots use real chronological months. Totals are selected-period totals, not annualized. Missing values are excluded, not zero-filled.": "dashboard_scope",
    "Unavailable": "unavailable",
    "Mean of monthly temperature values": "monthly_temperature_mean",
    "Mean air temperature": "mean_air_temp",
    "Arithmetic mean of valid selected published monthly values.": "monthly_temperature_help",
    "Mean of valid selected observations.": "mean_observations",
    "GHI total": "ghi_total",
    "Horizontal irradiation, summed from source interval energy.": "ghi_help",
    "Mean wind speed": "mean_wind",
    "Valid speed observations.": "wind_help",
    "Precipitation total": "rain_total",
    "Valid selected depth records.": "rain_help",
    "Minimum / maximum monthly mean": "monthly_extrema",
    "Minimum / maximum sampled temperature": "sample_extrema",
    "Extrema of monthly means.": "monthly_extrema_help",
    "Sample extrema, not continuous extremes.": "sample_extrema_help",
    "Mean relative humidity": "mean_rh",
    "Valid selected relative humidity.": "rh_help",
    "Mean humidity ratio": "mean_w",
    "Dry-air mass basis.": "w_help",
    "Monthly temperature profile": "temp_profile",
    "Sample minimum": "sample_min",
    "Sample maximum": "sample_max",
    "Monthly precipitation": "monthly_rain",
    "Depth [mm]": "depth_axis",
    "Seasonal outdoor moisture": "seasonal_moisture",
    "Relative humidity and absolute water content on a dry-air mass basis are distinct. High humidity ratio indicates a potential latent ventilation load; indoor condensation requires separate surface-temperature assessment.": "moisture_note",
    "Monthly horizontal solar irradiation": "monthly_ghi",
    "The observed seasonal solar resource indicates periods where solar gains, photovoltaics and solar protection merit investigation.": "ghi_note",
    "Wind distribution": "wind_distribution",
    "Variable coverage": "variable_coverage",
    "Valid records": "valid_records",
    "Selected records": "selected_records_header",
    "Design assumptions": "design_assumptions",
    "NV minimum temperature [°C]": "nv_min",
    "NV maximum temperature [°C]": "nv_max",
    "NV humidity ratio limit [g/kg]": "nv_w",
    "Night flushing · hot-day threshold [°C]": "night_hot",
    "Night flushing · maximum night temperature [°C]": "night_cool",
    "Heating indoor [°C]": "heat_i",
    "Heating limit [°C]": "heat_l",
    "Cooling indoor [°C]": "cool_i",
    "Cooling limit [°C]": "cool_l",
    "Solar protection screening: T ≥24 °C and mean GHI ≥250 W/m². Night: 22:00–06:59. NV: all selected hours, no additional wind filter. Other detailed design page settings are independent.": "screening_scope",
    "Check the temperature limits.": "check_limits",
    "Complete daily means; HGT/KGT reference and selection temperatures above.": "degree_help",
    "Heating and cooling degree days": "degree_title",
    "Natural ventilation": "natural_ventilation",
    "Night flushing": "night_flushing",
    "Solar protection screening": "solar_screening",
    "No valid candidate hours.": "no_candidate",
    "Climatic screening highlights the months when horizontal solar exposure and warm outdoor air coincide.": "solar_note",
    "Include UTCI screening": "include_utci",
    "Source wind multiplier to 10 m": "wind_multiplier",
    "Uniform radiant offset 0 K (MRT = air temperature); not sun-exposed or urban MRT. UTCI is a screening candidate; invalid domain inputs excluded.": "utci_scope",
    "UTCI thermal stress · monthly": "utci_title",
    "Include ventilation conditioning loads": "include_loads",
    "Outdoor airflow [m³/h]": "airflow",
    "Ventilation conditioning loads": "loads_title",
    "Ventilation load deadband requires ordered temperature and moisture limits.": "load_limits",
    "Valid hours": "valid_hours",
    "Temperature [°C]": "temperature_axis",
    "Relative humidity [%]": "rh_axis",
    "Humidity ratio [g/kg]": "w_axis",
    "Sensible heating": "sensible_heating",
    "Sensible cooling": "sensible_cooling",
    "Humidification": "humidification",
    "Dehumidification": "dehumidification",
    "Latent humidification": "latent_humidification",
    "Latent dehumidification": "latent_dehumidification"
}

def message(state,key,**values):
    return tr("public."+key,locale=get_locale(state),**values)

def shown(state,value):
    if not isinstance(value,str) or get_locale(state)=="en":return value
    key=_LABELS.get(value)
    return message(state,key) if key else option_label(value,get_locale(state))

def table_display(state,table):
    """Rename display headers only. Source values/identifiers remain original."""
    return table.rename(columns={column:message(state,_LABELS[column]) for column in table.columns if isinstance(column,str) and column in _LABELS})

def overlay_display(fig,state):
    """Keep canonical scientific arrays and chart identity; localize presentation."""
    locale=get_locale(state)
    if locale=="en":return fig
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    def name(value):
        if " · " in value:
            a,b=value.rsplit(" · ",1)
            return option_label(a,locale)+" · "+option_label(b,locale)
        if " — " in value:
            a,b=value.rsplit(" — ",1)
            return option_label(a,locale)+" — "+b
        return option_label(value,locale)
    names={str(trace.name or ""):name(str(trace.name or "")) for trace in fig.data}
    for trace in fig.data:
        old=str(trace.name or "")
        hover=getattr(trace,"hovertemplate",None)
        if hover and old and hover.startswith(old+"<br>"):
            trace.hovertemplate=names[old]+hover[len(old):]
    for ann in fig.layout.annotations or ():
        if ann.text:ann.text=name(ann.text)
    return mark_specific(fig,locale=locale,title_key="public.meteogram_title" if fig.layout.title.text=="Climate meteogram" else "public.overlay_title",names=names,labels={"Time":option_label("Time",locale)})

def dashboard_display(fig,state):
    """Use canonical presentation identity for dashboard figures, not new data."""
    locale=get_locale(state)
    title=str(fig.layout.title.text or "")
    if locale=="en":return fig
    from .chart_identity import freeze_chart_identity
    from .utci import shown as utci_label
    from .temperature import TRACE_KEYS
    freeze_chart_identity(fig)
    names={}
    for trace in fig.data:
        old=str(trace.name or "")
        if old in TRACE_KEYS:names[old]=tr(TRACE_KEYS[old],locale=locale)
        else:
            translated=shown(state,old)
            names[old]=utci_label(old,locale) if translated==old else translated
    if title.endswith(" · monthly availability"):
        key="availability_title";values={"strategy":shown(state,title.removesuffix(" · monthly availability"))}
    else:
        key=_LABELS.get(title);values={}
    if not key:return fig
    axes={str(getattr(fig.layout,k).title.text):shown(state,str(getattr(fig.layout,k).title.text))
          for k in fig.layout._props if re.fullmatch(r"[xy]axis\d*",k) and getattr(fig.layout,k).title.text}
    return mark_specific(fig,locale=locale,title_key="public."+key,title_values=values,names=names,labels=axes)

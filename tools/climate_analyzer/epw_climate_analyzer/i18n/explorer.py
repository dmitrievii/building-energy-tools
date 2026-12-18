"""R2.23 D2A: explicit explorer labels and calendar display, never coordinate translation."""
import re
from .translator import tr
from .locale import get_locale

# Atmospheric context uses the same canonical field IDs and units as the EPW
# source registry. Only the presentation labels are translated.
ATMOSPHERIC_QUANTITIES = {
    "Horizontal infrared radiation": ("horizontal_infrared_radiation_intensity_wh_m2", "Wh/m²", "infrared"),
    "Extraterrestrial horizontal radiation": ("extraterrestrial_horizontal_radiation_wh_m2", "Wh/m²", "extra_horizontal"),
    "Extraterrestrial direct normal radiation": ("extraterrestrial_direct_normal_radiation_wh_m2", "Wh/m²", "extra_direct"),
    "Zenith luminance": ("zenith_luminance_cd_m2", "cd/m²", "zenith"),
    "Visibility": ("visibility_km", "km", "visibility"),
    "Ceiling height": ("ceiling_height_m", "m", "ceiling"),
    "Precipitable water": ("precipitable_water_mm", "mm", "water"),
    "Aerosol optical depth": ("aerosol_optical_depth_thousandths", "0.001", "aerosol"),
    "Albedo": ("albedo", "-", "albedo"),
    "Days since last snowfall": ("days_since_last_snowfall", "d", "snowfall"),
}
GROUND_TEMPERATURE_DEPTHS = {"ground_temperature_0_10m_c": "0.10", "ground_temperature_0_20m_c": "0.20", "ground_temperature_0_50m_c": "0.50"}

ATMOSPHERIC_COLUMNS = {column: (label, unit, "source_parity.atmosphere_" + key)
                       for label, (column, unit, key) in ATMOSPHERIC_QUANTITIES.items()}

LABELS = {
    **{label: "source_parity.atmosphere_" + key
       for label, (_, _, key) in ATMOSPHERIC_QUANTITIES.items()},
    "Liquid precipitation depth": "precip.depth",
    "Precipitation duration": "precip.duration_min",
    "Snow depth": "precip.snow_depth",
    "Distribution basis": "precip.distribution_basis",
    "Wet intervals only": "precip.wet_only",
    "All intervals including dry periods": "precip.all_intervals",

    "Variable": "explorer.variable",
    "Chart type": "explorer.chart_type",
    "Time series / Profile": "explorer.profile",
    "Heat map": "explorer.heatmap",
    "Duration curve": "explorer.duration",
    "Histogram": "explorer.histogram",
    "Monthly boxplot": "explorer.box",
    "Monthly violin plot": "explorer.violin",
    "Typical daily profile": "explorer.diurnal",
    "Monthly occurrence classes": "explorer.occurrence",
    "Ridgeline plot": "explorer.ridge",
    "Amplitude": "explorer.amplitude",
    "Native": "explorer.native",
    "Observed values": "explorer.observed",
    "Calculated values": "explorer.calculated_values",
    "Observed value": "explorer.observed_value",
    "Yearly values": "explorer.yearly",
    "Min–mean–max": "explorer.min_mean_max",
    "P05–median–P95": "explorer.percentile",
    "Median": "explorer.median",
    "Total": "explorer.total",
    "Circular mean": "explorer.circular_mean",
    "Statistic": "explorer.statistic",
    "Heat-map aggregation": "explorer.heatmap_aggregation",
    "Compare across": "explorer.compare_across",
    "Day": "explorer.day",
    "Week": "explorer.week",
    "Month": "explorer.month",
    "Year": "explorer.year",
    "Hour of day": "explorer.hour",
    "Time": "explorer.time",
    "Hours": "explorer.hours",
    "Days": "explorer.days",
    "Percentage": "explorer.percentage",
    "Sorted duration [h]": "explorer.sorted_duration",
    "Ascending order": "explorer.ascending",
    "Axis representation": "explorer.axis_representation",
    "Physical hours": "explorer.physical_hours",
    "Probability [%]": "explorer.probability",
    "Histogram bins": "explorer.bins",
    "Minimum dry-bulb temperature": "explorer.ground_min",
    "Maximum dry-bulb temperature": "explorer.ground_max",
    "Dry-bulb temperature minimum": "explorer.ground_min",
    "Dry-bulb temperature maximum": "explorer.ground_max",
    "Dry-bulb temperature": "quantity.dry_bulb",
    "Dew-point temperature": "quantity.dew_point",
    "Wet-bulb temperature": "quantity.wet_bulb",
    "Relative humidity":"quantity.relative_humidity","Humidity ratio":"quantity.humidity_ratio",
    "Moist-air enthalpy":"quantity.enthalpy","Specific volume":"quantity.specific_volume",
    "Moist-air density":"quantity.moist_air_density","Station pressure":"quantity.station_pressure",
    "Wind speed":"quantity.wind_speed","Wind direction":"quantity.wind_direction",
    "Wind gust speed":"wind.gust_speed","Wind gust direction":"wind.gust_direction",
    "Global horizontal illuminance":"quantity.illuminance",
    "Direct normal illuminance":"sky.direct_lux",
    "Diffuse horizontal illuminance":"sky.diffuse_lux",
    "Total sky cover":"sky.total_cover",
    "Opaque sky cover":"sky.opaque_cover",
    "Sunshine duration":"sky.sunshine",
    "Measured sunshine duration":"sky.sunshine",
    "tenths":"sky.tenths",
    "Global horizontal radiation":"quantity.global_horizontal_irradiation",
    "Global horizontal irradiation":"quantity.global_horizontal_irradiation",
    "Direct normal radiation":"quantity.direct_normal_irradiation",
    "Direct normal irradiation":"quantity.direct_normal_irradiation",
    "Diffuse horizontal radiation":"quantity.diffuse_horizontal_irradiation",
    "Diffuse horizontal irradiation":"quantity.diffuse_horizontal_irradiation",
    "Diffuse fraction":"solar.explorer.fraction",
    "Diffuse radiation fraction":"solar.explorer.fraction",
    "Total POA":"solar.explorer.poa",
    "Reference vertical POA":"solar.explorer.poa",
    "Direct POA":"solar.explorer.direct",
    "Reference direct POA":"solar.explorer.direct",
    "Sky diffuse POA":"solar.explorer.sky",
    "Reference sky-diffuse POA":"solar.explorer.sky",
    "Ground-reflected POA":"solar.explorer.ground",
    "Reference ground-reflected POA":"solar.explorer.ground",
    "Distribution grouping": "explorer.distribution_group",
    "Common distribution bins": "explorer.distribution_bins",
    "Show median and P05–P95": "explorer.quantiles",
    "Profile months": "explorer.profile_months",
    "Profile display": "explorer.profile_display",
    "Overlay": "explorer.overlay",
    "Small multiples": "explorer.small_multiples",
    "Centre statistic": "explorer.centre",
    "Variability band": "explorer.band",
    "Min–max": "explorer.minmax",
    "None": "explorer.none",
    "Occurrence basis": "explorer.occurrence_basis",
    "Daily statistic": "explorer.daily_statistic",
    "Class boundaries (comma-separated)": "explorer.class_boundaries",
    "Lower 5% boundary (P05)": "explorer.p05",
    "Upper 5% boundary (P95)": "explorer.p95",
    "Aggregation": "common.aggregation",
    "Representation": "common.representation",
    "Period": "temperature.degree.period",
    "Mean": "stat.mean",
    "Minimum": "stat.minimum",
    "Maximum": "stat.maximum",
    "Hourly": "period.hourly",
    "Daily": "period.daily",
    "Weekly": "period.weekly",
    "Monthly": "period.monthly",
    "Seasonal": "period.seasonal",
    "Annual": "period.annual",
    "Winter": "season.winter",
    "Spring": "season.spring",
    "Summer": "season.summer",
    "Autumn": "season.autumn",
    "Value":"explorer.value","Date":"explorer.date","Probability density":"explorer.density",
    "Bin centre":"explorer.bin_centre","Constant value":"explorer.constant",
    "Observed hours":"explorer.observed_hours","Observed days":"explorer.observed_days",
    "Day of year":"explorer.day_of_year","Quantiles":"explorer.quantile","Share of observed intervals [%]":"explorer.share"
}
MONTHS = [["Jan","January"],["Feb","February"],["Mar","March"],["Apr","April"],["May","May"],["Jun","June"],["Jul","July"],["Aug","August"],["Sep","September"],["Oct","October"],["Nov","November"],["Dec","December"]]
PENDING = "ige_i18n_explorer_presentation"
CAPTURE_LOCALE = "ige_i18n_capture_locale"


def explorer_locale(state):
    # The session language is the sole authority for the shared controls.
    # Scientific representation admission remains independent.
    return get_locale(state)


def label(value, locale):
    if isinstance(value,str):
        match=re.fullmatch(r"Ground temperature (0\.10|0\.20|0\.50) m( \[°C\])?",value)
        if match and locale!="en":
            from .formatting import format_number
            return tr("quantity.ground_temperature_depth",locale=locale,depth=format_number(float(match.group(1)),locale=locale,decimals=2))+(match.group(2) or "")
    key = LABELS.get(value)
    if key:return tr(key, locale=locale)
    if isinstance(value,str):
        for quantity in LABELS:
            if not LABELS[quantity].startswith(("solar.explorer.","quantity.global_horizontal_irradiation","quantity.direct_normal_irradiation","quantity.diffuse_horizontal_irradiation","quantity.wind_","wind.gust_","sky.","quantity.illuminance","precip.","source_parity.atmosphere_")):continue
            if value.startswith(quantity+" ["):
                suffix=value[len(quantity):]
                if LABELS[quantity].startswith("sky.") and suffix==" [tenths]":suffix=" ["+tr("sky.tenths",locale=locale)+"]"
                return tr(LABELS[quantity],locale=locale)+suffix
    return value


def calendar_label(value, locale):
    if locale == "en" or not isinstance(value, str):
        return value
    # Calendar tick labels only. Preserve HTML separators, numeric values,
    # original coordinates, year/ordinal and user-provided text.
    parts = value.split("<br>")
    for index, part in enumerate(parts):
        match = re.fullmatch(r"([A-Za-z]+)(\s+\d{4})?", part.strip())
        if not match:
            continue
        token, suffix = match.group(1), match.group(2) or ""
        if token in ("Winter", "Spring", "Summer", "Autumn"):
            parts[index] = label(token, locale) + suffix
            continue
        for n, (short, full) in enumerate(MONTHS, 1):
            if token == short or token == full:
                form = "short" if token == short else "long"
                parts[index] = tr(f"calendar.month_{n}_{form}", locale=locale) + suffix
                break
    return "<br>".join(parts)


def class_label(value,locale):
    if locale=="en":return value
    for source,key in (("Dry (= 0)","dry_zero"),("Snow-free (= 0)","snow_zero")):
        if value.startswith(source):value=tr("precip."+key,locale=locale)+value[len(source):]
    for source,key in (("No recorded illuminance (= 0)","dark_class"),("Clear (= 0)","clear_zero"),("No opaque cover (= 0)","opaque_zero"),("No recorded sunshine (= 0)","sun_zero")):
        if value.startswith(source):value=tr("sky."+key,locale=locale)+value[len(source):]
    for source,key in (("No recorded radiation (= 0)","zero_class"),("No diffuse fraction (= 0)","fraction_class")):
        if value.startswith(source):value=tr("solar.explorer."+key,locale=locale)+value[len(source):]
    return re.sub(r"(?<=\d)\.(?=\d)",",",value)


def option_label(value, locale):
    return calendar_label(label(value, locale), locale)


def mark_explorer(fig, *, locale, quantity, chart_type, period=None, representation=None,
                  comparison=None, statistic=None):
    # The English localization boundary is an exact serialization no-op.
    # Canonical identity is captured separately by the shared renderer.
    if locale == "en":
        return fig
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if chart_type == "Time series / Profile" and period and representation:
        title = tr("explorer.profile_title", locale=locale, quantity=label(quantity, locale),
                   period=label(period, locale), representation=label(representation, locale))
    elif chart_type == "Heat map" and period and comparison and statistic:
        title = tr("explorer.heatmap_title", locale=locale, quantity=label(quantity, locale),
                   period=label(period, locale), comparison=label(comparison, locale),
                   statistic=label(statistic, locale), representation=label(chart_type, locale))
    else:
        title = tr("explorer.title", locale=locale, quantity=label(quantity, locale),
                   representation=label(chart_type, locale))
    meta = dict(fig.layout.meta or {})
    meta[PENDING] = {"locale": locale, "title": title,
                     "canonical_title": str(fig.layout.title.text or ""),
                     "chart_type": chart_type,
                     "solar": LABELS.get(quantity,"").startswith(("solar.explorer.","quantity.global_horizontal_irradiation","quantity.direct_normal_irradiation","quantity.diffuse_horizontal_irradiation")),
                     "sky": LABELS.get(quantity,"").startswith(("sky.","quantity.illuminance","source_parity.atmosphere_")),
                     "precip": LABELS.get(quantity,"").startswith("precip.")}
    fig.update_layout(meta=meta)
    return fig


def localize_calendar_ticks(fig, locale):
    if locale == "en":
        return fig
    for name in tuple(fig.layout._props):
        if not re.fullmatch(r"[xy]axis\d*", name):
            continue
        axis = getattr(fig.layout, name)
        if axis.ticktext is not None:
            axis.ticktext = [calendar_label(v, locale) for v in axis.ticktext]
        # Seasonal categories may have no explicit ticktext. Use the existing
        # category coordinates rather than rewriting the underlying arrays.
        elif axis.categoryarray is not None and axis.tickvals is None:
            values = list(axis.categoryarray)
            shown = [calendar_label(v, locale) for v in values]
            if values != shown:
                axis.update(tickmode="array", tickvals=values, ticktext=shown)
    return fig


def apply_explorer_display(fig, *, print_copy=False):
    """Call after canonical reflow and chart overrides. No new scientific data."""
    meta = dict(fig.layout.meta or {})
    spec = meta.get(PENDING)
    if not spec:
        return fig
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    meta = dict(fig.layout.meta or {})
    locale = spec["locale"]
    solar=bool(spec.get("solar") or spec.get("sky") or spec.get("precip"))
    solar_labels={"Series":"series","Curve position":"curve_position","Equivalent hours":"equivalent_hours","Quantile":"quantile_value","Actual inclusive tail":"inclusive_tail","Exceedance frequency [%]":"exceedance","Cumulative frequency [%]":"cumulative","Sorted duration":"sorted_duration","Sum":"sum","Hour":"hour","Count":"count","Frequency":"frequency","Number of observations":"distribution_count"} if solar else {}
    def display(value):
        key=solar_labels.get(value)
        return tr("solar.explorer."+key,locale=locale) if key else label(value,locale)
    prefs = meta.get("r220_chart_overrides", {})
    # The current editor is authoritative; never translate a user override.
    if not print_copy and not prefs.get("title"):
        fig.layout.title.text = spec["title"]
    for name in tuple(fig.layout._props):
        if re.fullmatch(r"[xy]axis\d*", name):
            axis = getattr(fig.layout, name)
            if not prefs.get("axes", {}).get(name, {}).get("title") and axis.title.text:
                axis.title.text = spec.get("explicit_labels",{}).get(axis.title.text,display(axis.title.text))
    for trace in fig.data:
        old = str(trace.name or "")
        if old in spec.get("explicit_names",{}):
            trace.name=spec["explicit_names"][old]
        elif old in LABELS:
            trace.name = label(old, locale)
        elif spec["chart_type"] in ("Typical daily profile","Ridgeline plot"):
            trace.name = calendar_label(old,locale)
        elif spec["chart_type"]=="Monthly occurrence classes":
            trace.name=class_label(old,locale)
        hover=getattr(trace,"hovertemplate",None)
        if hover:
            if solar and spec["chart_type"] in ("Typical daily profile","Ridgeline plot") and old:
                prefix=old+"<br>"
                if hover.startswith(prefix):hover=calendar_label(old,locale)+"<br>"+hover[len(prefix):]
            sources=("Maximum","Minimum","Mean","Median","Value","Date","Sorted duration [h]","Bin centre","Probability density","Constant value")
            if solar:sources+=("Observed hours","Upper 5% boundary (P95)","Lower 5% boundary (P05)",*solar_labels)
            for source in sources:
                translated=display(source)
                for sep in (": ","="," "):
                    hover=re.sub(r"(^|<br>)"+re.escape(source+sep),lambda m:m.group(1)+translated+sep,hover)
            trace.hovertemplate=hover
    if not prefs.get("legend_title") and fig.layout.legend.title.text:
        fig.layout.legend.title.text=spec.get("explicit_labels",{}).get(fig.layout.legend.title.text,display(fig.layout.legend.title.text) if solar else fig.layout.legend.title.text)
    if "legend2" in fig.layout._props and fig.layout.legend2.title.text:
        old=fig.layout.legend2.title.text
        fig.layout.legend2.title.text=spec.get("explicit_labels",{}).get(old,old)
    if solar and spec["chart_type"]=="Typical daily profile":
        for ann in fig.layout.annotations or ():
            if ann.text:ann.text=calendar_label(ann.text,locale)
    localize_calendar_ticks(fig, locale)
    # Capture narrative language independently of presentation language.
    meta[CAPTURE_LOCALE] = locale
    meta.setdefault("ige_i18n_interpretation_locale", "en")
    fig.update_layout(meta=meta)
    return fig

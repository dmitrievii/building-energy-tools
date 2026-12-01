"""Historical source and comparison presentation; canonical data remain untouched."""
from . import tr,get_locale
from .extended_surface import shown as extended_label,number
from .comparison import shown as comparison_label
from .explorer import calendar_label
from .humidity import psych_option

LABELS={
    "Compare climates": "nav.compare",
    "Remove": "compare.remove",
    "Reference climate": "compare.reference",
    "Comparison months": "compare.months",
    "Comparison hour range": "compare.hours",
    "Temperature chart": "compare.temp_chart",
    "Duration curve": "explorer.duration",
    "Heatmap": "explorer.heatmap",
    "Psychrometric chart": "humidity.analysis.chart",
    "Representation": "compare.representation",
    "Points": "psych.points",
    "Distribution grid": "psych.grid",
    "Climate contour": "psych.contour",
    "Solar chart": "compare.solar_chart",
    "Sun path": "compare.sun_path",
    "Orientation-tilt heatmap": "compare.orientation_tilt",
    "Radiation component": "solar.final.component",
    "Solar metric": "compare.solar_metric",
    "Wind chart": "compare.wind_chart",
    "Wind rose": "compare.rose",
    "NV Tmin [°C]": "public.nv_min",
    "NV Tmax [°C]": "public.nv_max",
    "NV dmax [g/kg]": "public.nv_w",
    "NV chart": "compare.d9_chart",
    "Target climate": "compare.target",
    "Difference variable": "compare.d9_diff_var",
    "Monthly": "period.monthly",
    "Local standard time": "journey.clock_standard",
    "UTC / provider time": "journey.clock_utc",
    "Provider timestamps remain unchanged. This selection only defines the clock used for hour-of-day, occupancy, day/night, calendar heatmaps and other building-design analyses.": "journey.clock_help",
    "All observations": "journey.quality_all",
    "Automatically or manually checked": "journey.quality_checked",
    "Manually checked only": "journey.quality_manual",
    "All observations preserves the provider series. Restrictive modes mask only physical variables whose matching provider quality flag is not in the selected checked class; unrelated variables remain available.": "journey.quality_help",
    "Time-series resolution": "journey.timeseries_resolution",
    "Canonical hourly": "journey.canonical_hourly",
    "Derived psychrometrics / solar on native series": "journey.native_derived",
    "Source-neutral comparison: EPW typical years and measured GeoSphere historical climates share the same canonical hourly engines. Measured and calculated quantities retain their provenance.": "journey.compare_scope",
    "Comparison basket": "journey.basket",
    "Add current measured climate to comparison": "journey.add_measured",
    "The current measured climate is already in the comparison basket.": "journey.already_measured",
    "Measured/canonical climates in basket": "journey.measured_basket",
    "Add at least two climates (EPW and/or GeoSphere) to enable comparison charts.": "journey.compare_min",
    "Historical comparison basis": "journey.compare_basis",
    "Calendar mean year": "journey.calendar_mean",
    "Latest available year": "journey.latest_year",
    "Calendar mean year averages equivalent calendar hours across real years before annual totals are calculated. Latest available year keeps one real year. EPW typical-year climates are unchanged.": "journey.compare_basis_help",
    "The comparison filters remove all data for at least one climate.": "journey.compare_empty_filter",
    "Temperature comparison requires dry-bulb temperature in every climate.": "journey.temp_required",
    "Psychrometric comparison requires T, RH and derived humidity ratio in every climate.": "journey.psych_required",
    "Monthly mean": "journey.monthly_mean",
    "Ranking": "journey.ranking",
    "Moisture chart": "journey.moisture_chart",
    "Humidity-ratio ranking": "journey.moisture_ranking",
    "Monthly radiation": "journey.monthly_radiation",
    "Façade orientation": "journey.facade",
    "Solar ranking": "journey.solar_ranking",
    "No common radiation component is available across all climates.": "journey.rad_required",
    "Solar geometry is unavailable for at least one climate.": "journey.solar_geometry_required",
    "Façade irradiation requires GHI, DHI and measured/calculated DNI in every climate.": "journey.facade_required",
    "Orientation-tilt analysis requires GHI, DHI and measured/calculated DNI in every climate.": "journey.tilt_required",
    "No common solar ranking metric is available.": "journey.solar_metric_empty",
    "Wind comparison requires paired wind speed and direction in every climate.": "journey.wind_required",
    "Monthly profile": "journey.monthly_profile",
    "Natural-ventilation comparison requires temperature and humidity ratio in every climate.": "journey.nv_required",
    "Monthly hours": "journey.monthly_hours",
    "Difference heatmap": "journey.difference_heatmap",
    "Passive/HVAC chart": "journey.passive_chart",
    "Strategy totals": "journey.strategy_totals",
    "Strategy calendar": "journey.strategy_calendar",
    "HVAC ranking": "journey.hvac_ranking",
    "HVAC metric": "journey.hvac_metric",
    "No common difference variable is available.": "journey.difference_empty",
    "Difference target": "journey.difference_target",
    "Difference view": "journey.difference_view",
    "Day × hour heatmap": "journey.day_hour",
    "No comparison metrics are available.": "journey.summary_empty",
    "The selected climates do not share enough variables for an automatic summary.": "journey.summary_insufficient"
}

def message(state,key,**values):
    return tr("journey."+key,locale=get_locale(state),**values)

def shown(state,value):
    if not isinstance(value,str):return value
    locale=get_locale(state)
    if locale=="en":return value
    if value in LABELS:return tr(LABELS[value],locale=locale)
    label=comparison_label(value,locale)
    return extended_label(state,value) if label==value else label

def historical_summary(metrics,reference,locale):
    from ..comparison_engine import comparison_interpretation
    if locale=="en":return comparison_interpretation(metrics,reference)
    state={"_ige_i18n_locale":locale}
    def m(key,**values):return message(state,key,**values)
    if metrics.empty:return m("summary_empty")
    parts=[]
    temp=metrics.dropna(subset=["Annual mean T [°C]"])
    if not temp.empty:
        warm=temp.loc[temp["Annual mean T [°C]"].idxmax()]
        cold=temp.loc[temp["Annual mean T [°C]"].idxmin()]
        parts.append(m("summary_temp",warm=str(warm["Climate"]),cold=str(cold["Climate"]),high=number(warm["Annual mean T [°C]"],locale,1),low=number(cold["Annual mean T [°C]"],locale,1)))
    solar=metrics.dropna(subset=["Annual GHI [kWh/m²]"])
    if not solar.empty:
        leader=solar.loc[solar["Annual GHI [kWh/m²]"].idxmax()]
        parts.append(m("summary_solar",name=str(leader["Climate"]),value=number(leader["Annual GHI [kWh/m²]"],locale,0)))
    if reference and reference in set(metrics["Climate"]) and not temp.empty:
        ref=temp[temp["Climate"]==reference]
        other=temp[temp["Climate"]!=reference].copy()
        if not ref.empty and not other.empty:
            other["delta"]=other["Annual mean T [°C]"]-float(ref.iloc[0]["Annual mean T [°C]"])
            largest=other.loc[other["delta"].abs().idxmax()]
            delta=float(largest["delta"])
            parts.append(m("summary_delta",reference=str(reference),name=str(largest["Climate"]),delta=("+" if delta>=0 else "")+number(delta,locale,1)))
    return " ".join(parts) if parts else m("summary_insufficient")

"""R2.27: Overview presentation; canonical statistics remain unchanged."""
from __future__ import annotations
import re
import math
import pandas as pd
from .translator import tr
from .formatting import format_number,format_datetime,format_date
from .explorer import calendar_label
from .temperature_specific import mark_specific

LABELS = {
    "EPW Climate Analyzer": "overview.label_001",
    "Interactive climate-analysis dashboard for architecture and HVAC decision support.": "overview.label_002",
    "Location": "overview.label_003",
    "Supported chart families": "overview.label_004",
    "Time-series profiles with hourly, daily, weekly, monthly and seasonal aggregation": "overview.label_005",
    "Min/mean/max ribbons and percentile bands": "overview.label_006",
    "Day-hour, week-hour and month-hour heatmaps": "overview.label_007",
    "Duration curves, histograms, boxplots and violin plots": "overview.label_008",
    "Psychrometric T-d and i-d charts": "overview.label_009",
    "Wind roses, sun-path plots and façade-radiation charts": "overview.label_010",
    "Precipitation totals, precipitation-record occurrence, snow depth and snow-cover occurrence": "overview.label_011",
    "Natural-ventilation, night-flushing, shading, economizer and latent-load indicators": "overview.label_012",
    "EPW data-quality diagnostics": "overview.label_013",
    "Calculated EPW statistics": "overview.label_014",
    "All metrics below are calculated from the active EPW hourly data and the derived psychrometric, solar-position and decision-indicator columns.": "overview.label_015",
    "Dataset": "overview.label_016",
    "Temperature": "overview.label_017",
    "Humidity and psychrometrics": "overview.label_018",
    "Solar and daylight": "overview.label_019",
    "Wind": "overview.label_020",
    "Sky, precipitation and snow": "overview.label_021",
    "Decision indicators": "overview.label_022",
    "Monthly summary": "overview.label_023",
    "Seasonal summary": "overview.label_024",
    "Extreme days": "overview.label_025",
    "Monthly chart metric": "overview.label_026",
    "Seasonal chart metric": "overview.label_027",
    "Extreme-day ranking": "overview.label_028",
    "Download CSV": "overview.label_029",
    "Field": "overview.label_030",
    "Value": "overview.label_031",
    "Metric": "overview.label_032",
    "Unit": "overview.label_033",
    "Interpretation": "overview.label_034",
    "City": "overview.label_035",
    "State": "overview.label_036",
    "Country": "overview.label_037",
    "Source": "overview.label_038",
    "Latitude": "overview.label_039",
    "Longitude": "overview.label_040",
    "UTC offset": "overview.label_041",
    "Elevation [m]": "overview.label_042",
    "Month": "overview.label_043",
    "Season": "overview.label_044",
    "Hours": "overview.label_045",
    "Date": "overview.label_046",
    "timestamp": "overview.label_046",
    "n/a": "overview.label_047",
    "cells": "overview.label_048",
    "tenths": "overview.label_049",
    "g/kg dry air": "overview.label_050",
    "kJ/kg dry air": "overview.label_051",
    "Hourly records": "overview.label_052",
    "Expected typical-year coverage": "overview.label_053",
    "First timestamp": "overview.label_054",
    "Last timestamp": "overview.label_055",
    "Leap-day records": "overview.label_056",
    "Valid dry-bulb coverage": "overview.label_057",
    "Missing values after EPW sentinel cleanup": "overview.label_058",
    "Mean dry-bulb temperature": "overview.label_059",
    "Minimum dry-bulb temperature": "overview.label_060",
    "Maximum dry-bulb temperature": "overview.label_061",
    "Dry-bulb P01 / P99": "overview.label_062",
    "Dry-bulb P05 / P95": "overview.label_063",
    "Mean daily temperature amplitude": "overview.label_064",
    "Maximum daily temperature amplitude": "overview.label_065",
    "Frost hours": "overview.label_066",
    "Very hot hours above 30 °C": "overview.label_067",
    "Tropical nights": "overview.label_068",
    "Mean relative humidity": "overview.label_069",
    "Relative humidity P05 / P95": "overview.label_070",
    "Mean humidity ratio": "overview.label_071",
    "Humidity ratio P05 / P95": "overview.label_072",
    "Maximum dew-point temperature": "overview.label_073",
    "Maximum wet-bulb temperature": "overview.label_074",
    "Moist-air enthalpy P95": "overview.label_075",
    "Dry-air hours below 3 g/kg": "overview.label_076",
    "Humid-air hours above 10 g/kg": "overview.label_077",
    "High-enthalpy hours above 55 kJ/kg": "overview.label_078",
    "Annual GHI": "overview.label_079",
    "Annual DNI": "overview.label_080",
    "Annual DHI": "overview.label_081",
    "Diffuse share of GHI": "overview.label_082",
    "Peak GHI": "overview.label_083",
    "Solar hours above 300 Wh/m²": "overview.label_084",
    "Daylight hours above 10,000 lux": "overview.label_085",
    "Mean wind speed": "overview.label_086",
    "Wind speed P05 / P95": "overview.label_087",
    "Maximum wind speed": "overview.label_088",
    "Calm hours below 1 m/s": "overview.label_089",
    "Strong-wind hours above 8 m/s": "overview.label_090",
    "Dominant wind-direction sector": "overview.label_091",
    "Mean total sky cover": "overview.label_092",
    "Clear-sky hours": "overview.label_093",
    "Overcast hours": "overview.label_094",
    "Liquid precipitation depth": "overview.label_095",
    "Wet hours": "overview.label_096",
    "Maximum hourly precipitation": "overview.label_097",
    "Maximum snow depth": "overview.label_098",
    "Heating degree-days, base 18 °C": "overview.label_099",
    "Cooling degree-days, base 26 °C": "overview.label_100",
    "Heating-indicated hours below 18 °C": "overview.label_101",
    "Cooling-indicated hours above 26 °C": "overview.label_102",
    "Comfort-zone outdoor-air hours": "overview.label_103",
    "Natural-ventilation default hours": "overview.label_104",
    "Night-flushing default hours": "overview.label_105",
    "Solar-shading indicator hours": "overview.label_106",
    "Air-side economizer default hours": "overview.label_107",
    "Dehumidification indicator hours": "overview.label_108",
    "Humidification indicator hours": "overview.label_109",
    "Mean dry-bulb [°C]": "overview.label_110",
    "Min dry-bulb [°C]": "overview.label_111",
    "Max dry-bulb [°C]": "overview.label_112",
    "Mean daily amplitude [K]": "overview.label_113",
    "Mean RH [%]": "overview.label_114",
    "Mean humidity ratio [g/kg]": "overview.label_115",
    "Mean enthalpy [kJ/kg]": "overview.label_116",
    "Mean wind speed [m/s]": "overview.label_117",
    "Precipitation [mm]": "overview.label_118",
    "Natural-ventilation hours": "overview.label_119",
    "Coldest days": "overview.label_120",
    "Hottest days": "overview.label_121",
    "Highest-enthalpy days": "overview.label_122",
    "Most humid days": "overview.label_123",
    "Highest-radiation days": "overview.label_124",
    "Windiest days": "overview.label_125",
    "Wettest days": "overview.label_126",
    "mean_dry_bulb_c": "overview.label_127",
    "min_dry_bulb_c": "overview.label_128",
    "max_dry_bulb_c": "overview.label_129",
    "max_dew_point_c": "overview.label_130",
    "max_humidity_ratio_g_kg": "overview.label_131",
    "max_enthalpy_kj_kg": "overview.label_132",
    "ghi_kwh_m2": "overview.label_133",
    "max_wind_speed_m_s": "overview.label_134",
    "precipitation_mm": "overview.label_135",
    "Number of rows used for the current statistics scope.": "overview.label_136",
    "Reference denominator is 8,760 h or 8,784 h when leap-day records exist.": "overview.label_137",
    "Start of the active EPW time axis.": "overview.label_138",
    "End of the active EPW time axis.": "overview.label_139",
    "EPW files are usually typical years without leap day, but measured files may include it.": "overview.label_140",
    "Share of rows with usable outdoor dry-bulb temperature.": "overview.label_141",
    "Missing-value count after replacing standard EPW sentinel values.": "overview.label_142",
    "Annual or filtered-period average outdoor temperature.": "overview.label_143",
    "Extreme but less noise-sensitive temperature bounds.": "overview.label_144",
    "Useful climate envelope for early HVAC and passive-design screening.": "overview.label_145",
    "Average daily max-min spread; high values indicate night-cooling and thermal-mass potential.": "overview.label_146",
    "Largest daily outdoor temperature swing.": "overview.label_147",
    "Hours with outdoor temperature below 0 °C.": "overview.label_148",
    "Outdoor overheating severity indicator.": "overview.label_149",
    "Complete calendar days with daily minimum temperature at or above 20 °C.": "overview.label_150",
    "Average outdoor relative humidity.": "overview.label_151",
    "Humidity range excluding the most extreme 10% of hours.": "overview.label_152",
    "Psychrometric moisture content calculated from EPW temperature, RH and pressure.": "overview.label_153",
    "Lower and upper moisture-content percentiles for humidification and dehumidification screening.": "overview.label_154",
    "Relevant for evaporative cooling and heat-rejection concepts.": "overview.label_155",
    "Outdoor-air total heat indicator for economizer and cooling analysis.": "overview.label_156",
    "Potential humidification or very dry outdoor-air periods.": "overview.label_157",
    "Potential dehumidification or latent-load periods.": "overview.label_158",
    "Outdoor-air hours where air-side economizer use is usually limited.": "overview.label_159",
    "Global horizontal irradiation summed from EPW hourly radiation.": "overview.label_160",
    "Direct-normal irradiation summed from EPW hourly radiation.": "overview.label_161",
    "Diffuse-horizontal irradiation summed from EPW hourly radiation.": "overview.label_162",
    "High values indicate a cloudier/diffuse-light-dominated solar climate.": "overview.label_163",
    "Hours relevant for shading, PV and solar-gain assessment.": "overview.label_164",
    "Simple daylight-availability indicator from EPW illuminance.": "overview.label_165",
    "Average wind speed from EPW.": "overview.label_166",
    "Lower and upper wind-speed percentiles for assessing low-wind conditions and high-wind exposure.": "overview.label_167",
    "Low wind-speed hours; relevant for natural ventilation and outdoor comfort.": "overview.label_168",
    "Potential wind discomfort or façade-exposure periods.": "overview.label_169",
    "Most frequent direction sector for hours with wind speed at least 0.5 m/s.": "overview.label_170",
    "Average EPW total sky-cover value.": "overview.label_171",
    "Hours with total sky cover at or below 2 tenths.": "overview.label_172",
    "Hours with total sky cover at or above 8 tenths.": "overview.label_173",
    "Total precipitation depth from EPW when the field is available.": "overview.label_174",
    "Hours with positive liquid precipitation depth.": "overview.label_175",
    "Peak hourly precipitation depth in the EPW field.": "overview.label_176",
    "Maximum EPW snow-depth field value.": "overview.label_177",
    "Outdoor-air severity proxy; not a building load.": "overview.label_178",
    "Outdoor-air cooling severity proxy; not a building load.": "overview.label_179",
    "Simple outdoor-air threshold.": "overview.label_180",
    "Temperature between 20 and 26 °C (inclusive) and humidity ratio ≤ 12 g/kg.": "overview.label_181",
    "Default limits: 16–26 °C (inclusive) and humidity ratio 0–9 g/kg (inclusive).": "overview.label_182",
    "Default indicator: hot day followed by cool night hours.": "overview.label_183",
    "Default indicator: outdoor temperature ≥ 24 °C and GHI ≥ 250 Wh/m².": "overview.label_184",
    "Default indicator: outdoor enthalpy < 50 kJ/kg and dry-bulb temperature 5–24 °C (inclusive).": "overview.label_185",
    "Default indicator: humidity ratio above 10 g/kg.": "overview.label_186",
    "Default indicator: humidity ratio below 3 g/kg.": "overview.label_187",
    "heating-dominated": "overview.label_188",
    "cooling-dominated": "overview.label_189",
    "No EPW rows are available for the selected statistics scope.": "overview.label_190"
}
# International symbols and source identifiers are not prose translations.
INVARIANT = {"WMO","°C","K","%","h","d","deg","m/s","mm","cm","mm/h","kWh/m²","Wh/m²","K·d","GHI [kWh/m²]","DNI [kWh/m²]","DHI [kWh/m²]","HDD18 [K·d]","CDD26 [K·d]",""}
CHART_FAMILIES = ["Time-series profiles with hourly, daily, weekly, monthly and seasonal aggregation","Min/mean/max ribbons and percentile bands","Day-hour, week-hour and month-hour heatmaps","Duration curves, histograms, boxplots and violin plots","Psychrometric T-d and i-d charts","Wind roses, sun-path plots and façade-radiation charts","Precipitation totals, precipitation-record occurrence, snow depth and snow-cover occurrence","Natural-ventilation, night-flushing, shading, economizer and latent-load indicators","EPW data-quality diagnostics"]

def msg(key,locale,**fields):
    return tr("overview."+key,locale=locale,**fields)

def label(value,locale):
    if not isinstance(value,str):return value
    key=LABELS.get(value)
    if locale=="en" and key not in {f"overview.label_{i}" for i in range(120,136)} | {"overview.label_089","overview.label_046"}:return value
    if key:return tr(key,locale=locale)
    if value in INVARIANT:return value
    return calendar_label(value,locale)

def number(value,locale,decimals=1,grouping=True):
    return format_number(float(value),locale=locale,decimals=decimals,grouping=grouping) if math.isfinite(float(value)) else label("n/a",locale)

def local_value(value,locale):
    """Translate only known formatted statistics; never rewrite source data."""
    if locale=="en" or not isinstance(value,str):return value
    if value=="n/a":return label(value,locale)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}",value):
        return format_datetime(pd.Timestamp(value),locale=locale,include_year=True)
    pattern=r"[-+]?\d[\d,]*(?:\.\d+)?"
    if re.fullmatch(pattern+rf"(?: / {pattern}| \({pattern}%\))?",value):
        def replace(m):
            token=m.group(0)
            return number(float(token.replace(",","")),locale,len(token.split(".")[1]) if "." in token else 0)
        return re.sub(pattern,replace,value)
    return value

def note(value,locale):
    if value in ("Start of the active EPW time axis.", "End of the active EPW time axis."):
        return tr(LABELS[value],locale=locale)
    if locale=="en":return value
    if value.startswith("Timestamp: ") and value.endswith("."):
        return msg("timestamp",locale,time=local_value(value[11:-1],locale))
    return label(value,locale)

def table_display(table,locale,*,kind):
    """Copy and translate display labels; retain numeric columns for CSV."""
    result=table.copy(deep=True)
    if kind=="extremes":
        return result.rename(columns=lambda c:label(c,locale))
    if locale=="en":
        if kind=="metrics":
            result["Interpretation"]=result["Interpretation"].map(lambda v:note(v,locale))
        return result
    if kind=="metrics":
        for col in ("Metric","Unit"):
            result[col]=result[col].map(lambda v:label(v,locale))
        result["Value"]=result["Value"].map(lambda v:local_value(v,locale))
        result["Interpretation"]=result["Interpretation"].map(lambda v:note(v,locale))
    elif kind=="location":
        result["Field"]=result["Field"].map(lambda v:label(v,locale))
    else:
        for col in ("Month","Season"):
            if col in result:result[col]=result[col].map(lambda v:calendar_label(v,locale))
        # ISO date coordinates remain machine-readable in the CSV.
    return result.rename(columns=lambda c:label(c,locale))

def season_grouping_text(df,locale):
    """Describe the actual represented month memberships, not assumed latitude."""
    groups=[]
    for season in ("Winter","Spring","Summer","Autumn"):
        months=sorted(set(df.loc[df["season"]==season,"month_index"].dropna().astype(int)))
        if months:
            groups.append(calendar_label(season,locale)+": "+", ".join(
                calendar_label(pd.Timestamp(2001,month,1).strftime("%b"),locale) for month in months))
    return tr("overview.season_grouping",locale=locale,groups="; ".join(groups))


def formatted_summary_display(presented,canonical,locale):
    """Format visible numeric values only; CSV remains numeric and unchanged."""
    result=presented.copy()
    for col in canonical.columns:
        if pd.api.types.is_numeric_dtype(canonical[col]):
            decimals=0 if col=="Hours" or col.endswith("hours") or col.startswith(("HDD18","CDD26")) else 1
            result[label(col,locale)]=canonical[col].map(lambda v:number(v,locale,decimals) if pd.notna(v) else label("n/a",locale))
    return result


def extreme_date_display(table,locale,source_name):
    result=table.copy()
    date_col=label("Date",locale)
    if date_col in result:
        def fmt(value):
            if pd.isna(value):return value
            return format_date(pd.Timestamp(value),locale=locale,include_year="tmy" not in str(source_name or "").lower())
        result[date_col]=result[date_col].map(fmt)
    return result


def csv_bytes(table,locale):
    # Numeric columns remain machine-readable; UTF-8 BOM aids spreadsheet import.
    return table.to_csv(index=False).encode("utf-8-sig" if locale!="en" else "utf-8")

def chart_display(fig,table,axis,metric,locale):
    if locale=="en":return fig
    title_key="overview.monthly_title" if axis=="Month" else "overview.seasonal_title"
    fig.update_xaxes(tickmode="array",tickvals=table[axis].tolist(),
                     ticktext=[calendar_label(v,locale) for v in table[axis]])
    for trace in fig.data:
        if trace.type!="bar":continue
        trace.customdata=[[calendar_label(v,locale),number(y,locale,0 if metric=="Hours" or metric.endswith("hours") or metric.startswith(("HDD18","CDD26")) else 1)]
                          for v,y in zip(trace.x,trace.y)]
        trace.hovertemplate=label(axis,locale)+": %{customdata[0]}<br>"+label(metric,locale)+": %{customdata[1]}<extra></extra>"
    return mark_specific(fig,locale=locale,title_key=title_key,
        title_values={"metric":label(metric,locale)},
        labels={axis:label(axis,locale),metric:label(metric,locale)})

def interpretation(df,locale):
    from ..statistics import climate_statistics_interpretation,climate_statistics_values
    if locale=="en":return climate_statistics_interpretation(df)
    if df.empty:return label("No EPW rows are available for the selected statistics scope.",locale)
    a=climate_statistics_values(df)
    return msg("summary",locale,records=number(len(df),locale,0),
        temperature=number(a["mean_t"],locale),dominant=label(a["dominant"],locale),
        hdd=number(a["hdd"],locale,0),cdd=number(a["cdd"],locale,0),ghi=number(a["ghi"],locale,0),
        nv=number(a["nv_hours"],locale,0),dehum=number(a["dehum_hours"],locale,0))

def quality(issue_count,error_count,locale):
    from ..interpretations import data_quality_interpretation
    if locale=="en":return data_quality_interpretation(issue_count,error_count)
    if not issue_count:return tr("extended.no_quality_issue",locale=locale)
    return tr("extended.quality_issues_note",locale=locale,count=number(issue_count,locale,0),errors=number(error_count,locale,0))

# Stable semantic IDs for calendar-summary choices; statistics remain canonical.
SUMMARY_METRIC_COLUMNS = {
    "hours": "Hours", "temperature": "Mean dry-bulb [°C]",
    "temperature_min": "Min dry-bulb [°C]", "temperature_max": "Max dry-bulb [°C]",
    "daily_amplitude": "Mean daily amplitude [K]", "relative_humidity": "Mean RH [%]",
    "humidity_ratio": "Mean humidity ratio [g/kg]", "enthalpy": "Mean enthalpy [kJ/kg]",
    "ghi": "GHI [kWh/m²]", "dni": "DNI [kWh/m²]", "dhi": "DHI [kWh/m²]",
    "wind_speed": "Mean wind speed [m/s]", "hdd18": "HDD18 [K·d]",
    "cdd26": "CDD26 [K·d]", "precipitation": "Precipitation [mm]",
    "clear_sky_hours": "Clear-sky hours", "overcast_hours": "Overcast hours",
    "natural_ventilation_hours": "Natural-ventilation hours",
}

def summary_metric_choices(table, axis):
    reverse = {column: metric for metric, column in SUMMARY_METRIC_COLUMNS.items()}
    return [reverse[c] for c in table if c != axis and pd.api.types.is_numeric_dtype(table[c])]

def summary_metric_selector(area, state, table, axis, locale):
    from .widgets import localized_selectbox
    choices = summary_metric_choices(table, axis)
    if not choices:
        return None
    key = "r227_metric_" + axis
    previous = state.get(key)
    if previous in SUMMARY_METRIC_COLUMNS.values():
        state[key] = next(k for k, v in SUMMARY_METRIC_COLUMNS.items() if v == previous)
    metric = localized_selectbox(area, state,
        label("Monthly chart metric" if axis == "Month" else "Seasonal chart metric", locale),
        choices, key=key, index=choices.index("temperature") if "temperature" in choices else 0,
        format_func=lambda value: label(SUMMARY_METRIC_COLUMNS[value], locale))
    return SUMMARY_METRIC_COLUMNS[metric]

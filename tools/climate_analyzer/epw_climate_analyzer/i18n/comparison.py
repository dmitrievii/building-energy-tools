"""E9A canonical comparison display adapter. User-defined names and CSV identifiers are not translated."""
from .translator import tr
from .explorer import calendar_label
from .formatting import format_number

LABELS={
  "Manage climates": "manage",
  "Summary": "summary",
  "Temperature": "temperature",
  "Humidity / Psychrometrics": "humidity",
  "Solar": "solar",
  "Wind": "wind",
  "Natural ventilation": "nv",
  "Passive / HVAC": "passive",
  "Difference to reference": "difference",
  "Data quality": "quality",
  "Auto": "auto",
  "Overlay": "overlay",
  "Small multiples": "small",
  "Ranked summary": "ranked",
  "Climate": "climate",
  "City": "city",
  "Country": "country",
  "Latitude [deg]": "lat",
  "Longitude [deg]": "lon",
  "Elevation [m]": "elev",
  "Annual mean T [°C]": "mean_t",
  "Annual min T [°C]": "min_t",
  "Annual max T [°C]": "max_t",
  "T P01 [°C]": "p01",
  "T P99 [°C]": "p99",
  "HDD18 [K·h]": "hdd",
  "CDD26 [K·h]": "cdd",
  "Frost hours [h]": "frost",
  "Hot hours >30 °C [h]": "hot",
  "Tropical nights [d]": "tropical",
  "Mean humidity ratio [g/kg]": "mean_d",
  "Humidity ratio P95 [g/kg]": "p95_d",
  "Hours d >10 g/kg [h]": "high_d",
  "Hours d <3 g/kg [h]": "low_d",
  "Enthalpy P95 [kJ/kg]": "enthalpy",
  "Maximum wet-bulb [°C]": "wetbulb",
  "Annual GHI [kWh/m²]": "ghi",
  "Annual DNI [kWh/m²]": "dni",
  "Annual DHI [kWh/m²]": "dhi",
  "Diffuse share [%]": "diffuse",
  "Mean wind speed [m/s]": "wind_mean",
  "Wind speed P95 [m/s]": "wind_p95",
  "Calm hours <1 m/s [h]": "calm",
  "Strong wind hours >8 m/s [h]": "strong",
  "Comfort hours [h]": "comfort",
  "Natural ventilation hours [h]": "nv_hours",
  "Night flushing hours [h]": "night",
  "Shading indicator hours [h]": "shade",
  "Economizer hours [h]": "econ",
  "Dehumidification hours [h]": "dehum",
  "Humidification hours [h]": "humid",
  "Data-quality issue count": "issues",
  "Data-quality error count": "errors",
  "Diagnostic issues": "issues",
  "Rows": "rows",
  "selected_hours": "selected_hours",
  "valid_hours": "valid_hours",
  "coverage_pct": "coverage",
  "Missing dry_bulb_temperature_c": "missing_t",
  "Missing relative_humidity_pct": "missing_rh",
  "Missing global_horizontal_radiation_wh_m2": "missing_ghi",
  "Missing direct_normal_radiation_wh_m2": "missing_dni",
  "Missing diffuse_horizontal_radiation_wh_m2": "missing_dhi",
  "Missing wind_speed_m_s": "missing_wind",
  "Missing wind_direction_deg": "missing_dir"
}

def msg(key,locale="en",**values):
    return tr("compare."+key,locale=locale,**values)

def shown(value,locale="en"):
    return msg(LABELS[value],locale) if value in LABELS else calendar_label(value,locale)

def table_display(table,locale="en"):
    return table.rename(columns={key:shown(key,locale) for key in table.columns})

def number(v,locale="en",decimals=1):
    return format_number(float(v),locale=locale,decimals=decimals,grouping=True)

"""R2.35B: explicit physical quantities, native statistics and analysis admission.

Normalization never implies equal observation windows or comparable statistics.
Keep the active source frame authoritative. Field projections are ephemeral.
"""
from dataclasses import dataclass
import os
import numpy as np
import pandas as pd
from .climate_model import CANONICAL_VARIABLES
from .canonical_hourly import canonical_hourly_analysis_frame
from . import dwd as dw
from . import dwd_calendar as kl
from .dwd_provider import _canonical_unit
from .meteoswiss_ui import normalize_field

TOTAL="total_precipitation_depth_mm"
PAGES=("Temperature","Humidity and Psychrometrics","Solar and Radiation","Sky and Daylight",
       "Wind and Ventilation","Precipitation and Snow")
BASE=("Climate File Source","Overview","Time Series and Overlay","Data Quality")
RES={"t":"10min","h":"hourly","d":"daily","m":"monthly","y":"annual"}
# Canonical physical identity is deliberately separate from statistical identity.
GROUPS={
 "dry_bulb_temperature_c":PAGES[0],"dry_bulb_temperature_min_c":PAGES[0],
 "dry_bulb_temperature_max_c":PAGES[0],"air_temperature_0_05m_c":PAGES[0],
 "air_temperature_0_05m_min_c":PAGES[0],
 "mean_daily_temperature_max_c":PAGES[0],"mean_daily_temperature_min_c":PAGES[0],
 "relative_humidity_pct":PAGES[1],"dew_point_temperature_c":PAGES[1],
 "atmospheric_station_pressure_pa":PAGES[1],"vapour_pressure_pa":PAGES[1],
 "global_horizontal_radiation_wh_m2":PAGES[2],
 "diffuse_horizontal_radiation_wh_m2":PAGES[2],
 "horizontal_infrared_radiation_intensity_wh_m2":PAGES[2],
 "sunshine_duration_s":PAGES[3],"total_sky_cover_tenths":PAGES[3],
 "wind_speed_m_s":PAGES[4],"wind_direction_deg":PAGES[4],
 "wind_gust_speed_m_s":PAGES[4],"wind_force_beaufort":PAGES[4],
 TOTAL:PAGES[5],"calendar_day_precipitation_mm":PAGES[5],
 "maximum_daily_precipitation_mm":PAGES[5],"liquid_precipitation_depth_mm":PAGES[5],
 "precipitation_duration_min":PAGES[5],"snow_depth_cm":PAGES[5],
 "automatic_snow_depth_cm":PAGES[5],"manual_snow_depth_cm":PAGES[5],
}
for k in CANONICAL_VARIABLES:
    if k.startswith("ground_temperature_"):GROUPS[k]=PAGES[0]
GROUPS.update({"air_temperature_0_05m_provider_reference_c":PAGES[0],"sea_level_pressure_provider_reduced_pa":PAGES[1],"wind_vector_mean_speed_m_s":PAGES[4],"air_temperature_0_05m_max_c":PAGES[0],
               "sea_level_pressure_qff_pa":PAGES[1],"sea_level_pressure_qnh_pa":PAGES[1],
               "geopotential_height_700hpa_m":PAGES[1],"geopotential_height_850hpa_m":PAGES[1],
               "wind_gust_direction_deg":PAGES[4],"fao_reference_evaporation_mm":PAGES[5],
               "ground_temperature_0_05m_c":PAGES[0]})

@dataclass(frozen=True)
class Field:
    code:str
    quantity:str
    unit:str
    statistic:str
    resolution:str
    reference:str
    values:pd.Series
    bounds:pd.DataFrame|None=None
    evidence:str=""
    domain:str|None=None
    native_title:str=""
    native_only:bool=False
    calendar:str="utc_reference"
    page:str=""
    display_name:str=""
    def __post_init__(self):
        if not self.values.index.is_unique or self.values.index.tz is None:
            raise ValueError("Unique aware reference labels required")
        if self.bounds is not None and not self.bounds.index.equals(self.values.index):
            raise ValueError("Physical bounds must match source labels")

def group_for(field):
    if field.domain or field.page:return field.domain or field.page
    if field.quantity.startswith("ground_temperature_"):return PAGES[0]
    return GROUPS.get(field.quantity)

# Exact DWD KL identity; means of daily extrema are NOT period extrema;
# Beaufort scale remains Beaufort; total precipitation is not liquid-only.
DWD_CAL={
 "daily":{"TMK":"dry_bulb_temperature_c","TXK":"dry_bulb_temperature_max_c",
          "TNK":"dry_bulb_temperature_min_c","TGK":"air_temperature_0_05m_min_c",
          "UPM":"relative_humidity_pct","PM":"atmospheric_station_pressure_pa",
          "VPM":"vapour_pressure_pa","FX":"wind_gust_speed_m_s","FM":"wind_speed_m_s",
          "RSK":TOTAL,"SDK":"sunshine_duration_s","NM":"total_sky_cover_tenths","SHK_TAG":"snow_depth_cm"},
 "monthly":{"MO_TT":"dry_bulb_temperature_c","MO_TX":"mean_daily_temperature_max_c",
            "MO_TN":"mean_daily_temperature_min_c","MX_TX":"dry_bulb_temperature_max_c",
            "MX_TN":"dry_bulb_temperature_min_c","MX_FX":"wind_gust_speed_m_s",
            "MO_FK":"wind_force_beaufort","MO_N":"total_sky_cover_tenths",
            "MO_SD_S":"sunshine_duration_s","MO_RR":TOTAL,"MX_RS":"maximum_daily_precipitation_mm"},
 "annual":{"JA_TT":"dry_bulb_temperature_c","JA_TX":"mean_daily_temperature_max_c",
           "JA_TN":"mean_daily_temperature_min_c","JA_MX_TX":"dry_bulb_temperature_max_c",
           "JA_MX_TN":"dry_bulb_temperature_min_c","JA_MX_FX":"wind_gust_speed_m_s",
           "JA_FK":"wind_force_beaufort","JA_N":"total_sky_cover_tenths",
           "JA_SD_S":"sunshine_duration_s","JA_RR":TOTAL,"JA_MX_RS":"maximum_daily_precipitation_mm"}
}
UNITS={k:v.unit for k,v in CANONICAL_VARIABLES.items()}
UNITS.update({TOTAL:"mm","calendar_day_precipitation_mm":"mm","maximum_daily_precipitation_mm":"mm",
 "air_temperature_0_05m_c":"°C","air_temperature_0_05m_min_c":"°C","mean_daily_temperature_max_c":"°C",
 "mean_daily_temperature_min_c":"°C","vapour_pressure_pa":"Pa","wind_force_beaufort":"Bft",
 "automatic_snow_depth_cm":"cm","manual_snow_depth_cm":"cm"})
UNITS.update({"air_temperature_0_05m_max_c":"°C","sea_level_pressure_qff_pa":"Pa",
    "sea_level_pressure_qnh_pa":"Pa","geopotential_height_700hpa_m":"m",
    "geopotential_height_850hpa_m":"m","fao_reference_evaporation_mm":"mm",
    "ground_temperature_0_05m_c":"°C"})
from .dwd_daily import BY_QUANTITY as DAILY_QUANTITIES, spec as daily_spec
from .dwd_calendar_products import BY_QUANTITY as CALENDAR_QUANTITIES, spec as calendar_spec
GROUPS.update({q:f.group for q,f in CALENDAR_QUANTITIES.items()})
UNITS.update({q:f.target for q,f in CALENDAR_QUANTITIES.items()})
GROUPS.update({q:f.group for q,f in DAILY_QUANTITIES.items()})
GROUPS["dwd_daily_kl_precipitation_form"]=PAGES[5]
UNITS.update({q:f.target for q,f in DAILY_QUANTITIES.items()})
UNITS["dwd_daily_kl_precipitation_form"]="code"

from .geosphere_extra_fields import NUMERIC_UNITS
UNITS.update(NUMERIC_UNITS)

from .dwd_hourly_registry import F as HOURLY_EXTRA, BY_QUANTITY as HOURLY_QUANTITIES, project_values as hourly_values
GROUPS.update({q:f.group for q,f in HOURLY_QUANTITIES.items()})
UNITS.update({q:f.unit for q,f in HOURLY_QUANTITIES.items()})

from .dwd_10min_registry import FIELDS as EXTRA_10MIN, BY_QUANTITY as EXTRA_QUANTITIES
GROUPS.update({q:f.group for q,f in EXTRA_QUANTITIES.items()})
UNITS.update({q:("deg" if q=="wind_gust_direction_deg" else f.unit) for q,f in EXTRA_QUANTITIES.items()})

# Source-exact descriptions recovered from official census artifact 15745351937.
# These describe published values only; not cross-provider aggregation approval.
AT_ROWS = """
daily|tl_mittel|dry_bulb_temperature_c|°C|midrange_extrema|Lufttemperatur in 2m Höhe, Mittelwert berechnet aus (tlmax + tlmin)/2
daily|tlmin|dry_bulb_temperature_min_c|°C|min|Lufttemperatur in 2m Höhe, Minimum der Zehnminutenwerte (tlmin) von 18:10 UTC Vortag - 18:00 UTC aktueller Tag
daily|tlmax|dry_bulb_temperature_max_c|°C|max|Lufttemperatur in 2m Höhe, Maximum der Zehnminutenwerte (tlmax) von 18:10 UTC Vortag - 18:00 UTC aktueller Tag
daily|rf_mittel|relative_humidity_pct|%|scheduled_sample_mean|Relative Feuchte, Tagesmittel aus den Beobachtungsterminen I,II,III (06,13,18 UTC)
daily|vv_mittel|wind_speed_m_s|m/s|scheduled_sample_mean|Windgeschwindigkeit, Tagesmittel aus den Beobachtungsterminen I,II,III (06,13,18 UTC)
daily|ffx|wind_gust_speed_m_s|m/s|max|Windgeschwindigkeit, Tagesmaximum aus den Stundenwerten 0-24 Uhr MOZ (23 Vortag - 23 Tag UTC)
daily|cglo_j|global_horizontal_radiation_wh_m2|J/cm²|sum|Globalstrahlung, kalibrierte 24-Stundensumme aus den Stundenwerten 0-24 Uhr MOZ (23 Vortag - 23 Tag UTC)
daily|so_h|sunshine_duration_s|h|sum|Sonnenscheindauer, Summe aus den Stundenwerten 0-24 Uhr MOZ (23 Vortag - 23 Tag UTC)
daily|rr|total_precipitation_depth_mm|mm|sum|Niederschlag, 24-Stundensumme der Einminutenwerte von 06:01 UTC bis 06:00 UTC des Folgetags, -1=kein Niederschlag, 0=weniger als 1/10 mm
daily|sh|automatic_snow_depth_cm|cm|sample|Gesamtschneehöhe, aus automatischer Schneepegelmessung, Offset korrigiert, zum Beobachtungstermin I (06 UTC), -1=kein Schnee
daily|sh_manu|manual_snow_depth_cm|cm|sample|Gesamtschneehöhe, Handmessung zum Beobachtungstermin I (06 UTC), -1=kein Schnee
monthly|tl_mittel|dry_bulb_temperature_c|°C|provider_mean|Lufttemperatur in 2m Höhe, Monats-Mittelwert aus Termin- und Extremwerten
monthly|tlmin|dry_bulb_temperature_min_c|°C|min|Lufttemperatur in 2m Höhe, Monats-Minimum aus 24-Stunden-Minimalwerten
monthly|tlmax|dry_bulb_temperature_max_c|°C|max|Lufttemperatur in 2m Höhe, Monats-Maximum aus 24-Stunden-Maximalwerten
monthly|rf_mittel|relative_humidity_pct|%|mean_of_daily_means|Relativen Feuchte, Monats-Mittelwert aller Tagesmittel
monthly|vv_mittel|wind_speed_m_s|m/s|mean_of_daily_means|Windgeschwindigkeit, Monats-Mittelwert aus 24-Stunden-Mittelwerten
monthly|cglo_j|global_horizontal_radiation_wh_m2|J/cm²|sum|Globalstrahlung, Monatssumme aus Stundenwerten, kalibriert
monthly|so_h|sunshine_duration_s|h|sum|Sonnenscheindauer, Monatssumme der Stundenwerte
monthly|rr|total_precipitation_depth_mm|mm|sum|Niederschlag, Monatssumme aus 24-Stundensummen zum Terminwert I (6 UTC)
annual|tl_mittel|dry_bulb_temperature_c|°C|provider_mean|Jahresmittelwert der 2m Lufttemperatur
annual|tlmin|dry_bulb_temperature_min_c|°C|min|Absolutes Jahresminimum der 2m Lufttemperatur
annual|tlmax|dry_bulb_temperature_max_c|°C|max|Absolutes Jahresmaximum der 2m Lufttemperatur
annual|rf_mittel|relative_humidity_pct|%|provider_mean|Jahresmittelwert der relativen Feuchte
annual|vv_mittel|wind_speed_m_s|m/s|provider_mean|Jahresmittelwert der Windgeschwindigkeit
annual|so_h|sunshine_duration_s|h|sum|Jahressumme der Sonnenscheindauer
annual|rr|total_precipitation_depth_mm|mm|sum|Jahressumme des Niederschlags
annual|bewm_mittel|total_sky_cover_tenths|1/10|provider_mean|Jahresmittelwert der Bewölkung
""".strip()
AT_CAL={}
for line in AT_ROWS.splitlines():
    res,code,q,unit,stat,desc=line.split("|")
    AT_CAL[res,code]=(q,unit,stat,desc)

def _text(x):return " ".join(str(x).split()).casefold()
def enabled():
    return os.environ.get("IGE_R235_MEASURED")=="1" and os.environ.get("IGE_R235B_SCIENCE")=="1"

def extended_fixed_only(dataset):
    a=dataset.data.attrs
    return bool(a.get("r242a_extended_fixed")) and not any(
        pd.to_numeric(dataset.data[c],errors="coerce").notna().any()
        for c in dataset.available_canonical_variables)

def applicable(dataset):
    a=dataset.data.attrs
    return enabled() and (extended_fixed_only(dataset) or a.get("r233c3_native_only") is True or
        a.get("native_observation_capability_only") is True or
        a.get("native_calendar_capability_only") is True or
        (a.get("r235_provider_binding",{}).get("provider")=="geosphere" and
         a.get("canonical_native_resolution")=="monthly"))

def _physical(values,q):
    v=pd.to_numeric(values,errors="coerce").astype(float)
    v=v.where(np.isfinite(v))
    if q=="relative_humidity_pct":v=v.where(v.between(0,100))
    elif q in ("wind_direction_deg","wind_gust_direction_deg"):v=v.where(v.between(0,360))
    elif q=="dwd_precipitation_indicator":v=v.where(v.isin((0,1,2,3)))
    elif q=="total_sky_cover_tenths":v=v.where(v.between(0,10))
    elif q=="atmospheric_station_pressure_pa":v=v.where(v.between(30000,120000))
    elif q=="wind_force_beaufort":v=v.where(v.between(0,12))
    elif q.endswith("_c"):v=v.where(v>-273.15)
    else:v=v.where(v>=0)
    return v

def _convert(v,source,target):
    factors={("hPa","Pa"):100.,("h","s"):3600.,("1/8","tenths"):1.25,
             ("1/10","tenths"):1.,("J/cm²","Wh/m²"):10000./3600.}
    if source==target:return v
    if (source,target) not in factors:raise ValueError("Unqualified unit conversion")
    return v*factors[source,target]

def _unit(q):
    return "tenths" if q=="total_sky_cover_tenths" else UNITS[q]

def _field(code,q,stat,res,reference,v,*,bounds=None,evidence=""):
    return Field(code,q,_unit(q),stat,res,reference,_physical(v,q),bounds,evidence)

def _swiss(dataset):
    f=dataset.data;a=f.attrs;out={};refused={}
    from .measured_memory import checkpoint
    for code in a["source_parameter_audit"]:
        try:
            checkpoint("MeteoSwiss scientific field normalization",16*1024**2+len(f)*112)
            norm=normalize_field(f,a["network"],code,a["source_parameter_audit"],a["inventory_windows"])
            q=norm.attrs["quantity"]
            if q=="total_precipitation_mm":q=TOTAL
            if norm.attrs.get("native_only"):
                from .analytical_coverage import swiss_native_field
                out[code]=swiss_native_field(a["network"],code,norm,a["source_parameter_audit"][code])
                del norm
                continue
            if q not in GROUPS:
                raise ValueError("No qualified physical diagram")
            if norm.attrs["unit"]!=_unit(q):raise ValueError("Canonical unit mismatch")
            res=RES[a["resolution"]];stat=norm.attrs["statistic"]
            bounds=norm[["start","end","hours"]].copy(deep=True)
            ref=norm.attrs.get("timing","provider_reference")
            if stat=="energy_from_mean":stat="sum"
            # The normalizer owns source-specific range/identity validation.
            # Do not impose a second generic positivity gate on signed fields.
            out[code]=Field(code,q,_unit(q),stat,res,ref,norm.value.copy(deep=True),bounds,
                evidence="MeteoSwiss exact registry + inventory; "+a["network"]+" / "+a["series_kind"],
                native_title=a["source_parameter_audit"][code].get("description",""),
                calendar=norm.attrs.get("statistic_calendar",a.get("calendar","utc_reference")))
            del norm
        except (ValueError,KeyError) as exc:refused[code]=str(exc)
    return out,refused

def _dwd(dataset):
    f=dataset.data;a=f.attrs;res=a["canonical_native_resolution"]
    meta=a.get("native_parameter_metadata",{});out={};refused={}
    fixed=res in ("10min","hourly")
    mapping={}
    if fixed:
        minutes=10 if res=="10min" else 60
        mapping={q:(product+":"+code,code) for product,spec in dw.products_for(minutes).items()
                    for code,(q,_) in spec[2].items()}
    for code,m in meta.items():
        try:
            if fixed:
                q=code
                native_id,field=mapping[q]
                if m["long_name"]!=native_id or m["unit"]!=_canonical_unit(q):
                    raise ValueError("DWD binding identity mismatch")
                if q not in GROUPS:raise ValueError("No common quantity")
                if q==TOTAL or q.endswith("_wh_m2") or q in ("sunshine_duration_s","precipitation_duration_min"):
                    stat="sum"
                elif q=="wind_gust_speed_m_s":stat="max"
                elif q=="wind_direction_deg":stat="direction"
                else:stat="provider_reference_value"
                extra=HOURLY_EXTRA.get((native_id.split(":",1)[0],field)) if minutes==60 else None
                if extra:stat=extra.statistic
                if minutes==10 and field in EXTRA_10MIN:stat=EXTRA_10MIN[field].statistic
                reference="DWD stored reference label; exact measurement windows not inferred"
                if native_id.startswith("solar:") and minutes==60:
                    reference="DWD ST approximate nearest-hour reference"
                if extra:
                    out[code]=Field(native_id,q,extra.unit,stat,res,reference,hourly_values(q,f[code]),
                                    evidence=extra.label+"; "+m.get("description",""))
                elif stat=="category":
                    values=_physical(f[code],q).map(lambda v:str(int(v)) if pd.notna(v) and float(v).is_integer() else pd.NA).astype("string")
                    out[code]=Field(native_id,q,_unit(q),stat,res,reference,values,evidence=EXTRA_10MIN[field].description)
                else:
                    out[code]=_field(native_id,q,stat,res,reference,f[code],evidence=(EXTRA_10MIN[field].description+"; " if minutes==10 and field in EXTRA_10MIN else "")+m.get("description",""))
            elif res=="daily" and ":" in code:
                spec=daily_spec(code)
                if m["unit"]!=spec.unit or m["statistic"]!=spec.statistic or m.get("product")!=code.split(":",1)[0]:
                    raise ValueError("Daily product binding identity mismatch")
                values=f[code].astype("string") if spec.statistic=="category" else pd.to_numeric(f[code],errors="coerce").astype(float)*spec.factor
                if spec.statistic!="category":values=_physical(values,spec.quantity)
                out[code]=Field(code,spec.quantity,spec.target,spec.statistic,res,
                    "DWD published daily reference date; no physical day window inferred",values,evidence=spec.names[0])
            elif res in ("monthly","annual") and ":" in code:
                spec=calendar_spec(res,code)
                if m["unit"]!=spec.unit or m["statistic"]!=spec.statistic or m.get("product")!=code.split(":",1)[0]:
                    raise ValueError("Calendar product binding identity mismatch")
                values=pd.to_numeric(f[code],errors="coerce").astype(float)
                out[code]=Field(code,spec.quantity,spec.target,spec.statistic,res,
                    "DWD published calendar reference period; no physical observation window inferred",
                    values,evidence=spec.names[0])
            elif res=="daily" and code=="RSKF":
                if m["unit"]!="code" or m["statistic"]!="provider_defined":raise ValueError("KL code identity mismatch")
                values=f[code].map(lambda v: str(int(v)) if pd.notna(v) and float(v).is_integer() else pd.NA).astype("string")
                out[code]=Field(code,"dwd_daily_kl_precipitation_form","code","category",res,"Published KL calendar label",values,evidence="Original precipitation form code; no arithmetic interpretation")
            else:
                q=DWD_CAL[res][code];spec=kl.FIELDS[res][code]
                if m["unit"]!=spec.unit or m["statistic"]!=spec.statistic:
                    raise ValueError("DWD KL metadata mismatch")
                stat="mean_of_daily_extrema" if q.startswith("mean_daily_temperature_") else spec.statistic
                out[code]=_field(code,q,stat,res,"Published KL calendar label; no measurement window",
                    _convert(pd.to_numeric(f[code],errors="coerce"),spec.unit,_unit(q)),
                    evidence=spec.description)
        except (ValueError,KeyError) as exc:refused[code]=str(exc)
    return out,refused

# Safe source-native scalar presentation is deliberately distinct from a
# harmonized physical alias. Unknown units, categorical values, dates and
# clock tokens do not enter arithmetic charts.
NATIVE_SCALAR_UNITS=frozenset(("°C","hPa","%","1/10","1/100","mm","cm","m","Beaufort","m/s","J/cm²","h","g/m³","kJ/kg","Anzahl"))

def _at_native_scalar(dataset,code,m,res):
    f=dataset.data
    binding=f.attrs.get("r235_provider_binding",{})
    if binding.get("provider")!="geosphere" or binding.get("resolution")!=res or not any(
            x["native_id"]==code and x["output_column"]==code for x in binding.get("fields",())):
        raise ValueError("No exact native source binding")
    unit=m.get("unit");desc=m.get("description","");label=m.get("long_name") or desc
    from .geosphere_extra_fields import is_count,is_native_token,daily_native_kind
    kind=daily_native_kind(code,unit,desc,m.get("code_list_ref","")) if res=="daily" else None
    if kind:
        q="geosphere_native_daily_"+code
        reference="Published observation term; no common physical observation window inferred"
        if kind=="cloud_tenths":
            values=pd.to_numeric(f[code],errors="coerce").astype(float)
            values=values.where(values.between(0,10)&values.mod(1).eq(0))
            return Field(code,q,"tenths","provider_reference_value",res,reference,values,
                evidence=desc+"; c9: 99 no information",domain=PAGES[3],native_only=True,native_title=label)
        domain=PAGES[3] if kind=="sky_category" else PAGES[4] if kind.startswith("wind") else PAGES[5]
        # Nominal observations retain original tokens. Do not average codes,
        # map sector zero to north, or interpret unknown weather as absence.
        values=f[code].astype("string")
        return Field(code,q,unit or "code","category",res,reference,values,
            evidence=desc,domain=domain,native_only=True,native_title=label)
    count=is_count(code,unit,desc)
    if ((unit not in NATIVE_SCALAR_UNITS and not count) or not desc or not label
            or is_native_token(code,unit,desc,m.get("code_list_ref",""))):
        raise ValueError("Native code, clock, date or unqualified scalar unit; no arithmetic diagram")
    if count and not unit:unit="count"
    from .measured_parameter_order import physical_key
    from .measured_variable_table import Row
    rank=physical_key(Row(code,unit,"","provider_defined",label,sort_description=label+" "+desc))[0]
    groups={0:PAGES[0],1:PAGES[0],2:PAGES[1],3:PAGES[1],4:PAGES[4],5:PAGES[2],6:PAGES[3],7:PAGES[5],8:PAGES[5]}
    # Unique source identity: no inferred cross-provider alias or sum.
    values=pd.to_numeric(f[code],errors="coerce").astype(float)
    values=values.where(np.isfinite(values))
    return Field(code,"geosphere_native_"+res+"_"+code,unit,"provider_reference_value",res,
        "Published native labels; source units and original statistic; descriptive records only",
        values,evidence=desc,page=groups.get(rank,"Time Series and Overlay"),display_name=label,native_only=True,native_title=label)

def _at(dataset):
    f=dataset.data;a=f.attrs;res=a["canonical_native_resolution"]
    meta=a.get("geosphere_parameter_metadata",{});out={};refused={}
    from .ground_temperature import native_monthly_ground_frame
    ground=native_monthly_ground_frame(dataset) if res=="monthly" else pd.DataFrame()
    for code,m in meta.items():
        try:
            import re
            match=re.fullmatch(r"tb(\d+)_mittel",code)
            depth=0 if code=="gras0" else int(match[1]) if match else None
            if depth is not None:
                q=f"ground_temperature_{depth//100}_{depth%100:02d}m_c"
                if q in ground:
                    out[code]=Field(code,q,"°C","mean",res,"Published monthly soil mean; no common physical observation window",ground[q],
                        evidence=m["description"],domain=PAGES[0])
                    continue
            if (res,code) not in AT_CAL:
                out[code]=_at_native_scalar(dataset,code,m,res)
                continue
            q,unit,stat,desc=AT_CAL[res,code]
            if m["unit"]!=unit or _text(m["description"])!=_text(desc):
                raise ValueError("Official GeoSphere description/unit changed")
            v=pd.to_numeric(f[code],errors="coerce")
            if res=="daily" and code in ("rr","sh","sh_manu"):
                v=v.mask(v.eq(-1),0.)
            out[code]=_field(code,q,stat,res,"Published calendar label; "+desc,
               _convert(v,unit,_unit(q)),evidence="R2.34C-Q official census artifact 15745351937")
        except (ValueError,KeyError) as exc:refused[code]=str(exc)
    return out,refused

def _fields(dataset):
    if dataset.data.attrs.get("r233c3_native_only"):return _swiss(dataset)
    if dataset.climate_id.startswith("dwd:"):return _dwd(dataset)
    if dataset.climate_id.startswith("geosphere:"):
        if dataset.data.attrs.get("r235_provider_binding",{}).get("resolution") in ("10min","hourly"):
            from .measured_comparison import _at_fixed
            return _at_fixed(dataset)
        return _at(dataset)
    return {},{}

def fields(dataset):
    """Reuse qualified source fields; protect cached values/bounds from mutation."""
    from dataclasses import replace
    from .scientific_cache import cached
    def clone(result):
        values,refused=result
        return ({key:replace(f,values=f.values.copy(deep=True),
                 bounds=None if f.bounds is None else f.bounds.copy(deep=True))
                 for key,f in values.items()},dict(refused))
    return cached(dataset,"native_fields",(),lambda:_fields(dataset),clone)

def pages(fields):
    from .analytical_coverage import field_group
    groups={field_group(f) for f in fields.values() if f.values.notna().any()}
    from .measured_comparison import enabled as compare_enabled
    return (*BASE,*[p for p in PAGES if p in groups],*(("Compare Climates",) if compare_enabled() else ()))

def exact_hourly(field):
    """Reuse strict canonical reducer only for proven, grid-aligned intervals.

    No sample-to-mean promotion, direction interpolation or calendar upsampling.
    Source reference labels stay untouched; analysis index uses interval starts.
    """
    if field.native_only or field.resolution not in ("10min","hourly") or field.bounds is None:
        raise ValueError("No qualified fixed physical interval")
    if field.statistic not in ("mean","sum","min","max") or field.quantity not in CANONICAL_VARIABLES:
        raise ValueError("No qualified canonical interval reduction")
    b=field.bounds
    minutes=10 if field.resolution=="10min" else 60
    valid=field.values.notna()
    if not valid.any():raise ValueError("No valid values")
    if b.start.isna().any() or b.end.isna().any() or not (b.end-b.start).eq(pd.Timedelta(minutes=minutes)).all():
        raise ValueError("Unknown or nonuniform physical interval")
    idx=pd.DatetimeIndex(b.start)
    if (idx.minute%minutes!=0).any() or idx.has_duplicates:
        raise ValueError("Physical windows not aligned to canonical hour")
    # Canonical aggregation semantics must match provider statistic.
    if CANONICAL_VARIABLES[field.quantity].aggregation!=field.statistic:
        raise ValueError("Statistic does not match canonical reduction")
    frame=pd.DataFrame({field.quantity:field.values.to_numpy()},index=idx)
    return canonical_hourly_analysis_frame(frame,source_interval_minutes=minutes)[field.quantity]

def heatmap_matrix(field):
    """Hourly native labels or fully qualified Swiss hour windows only."""
    if field.native_only or field.resolution not in ("10min","hourly"):
        raise ValueError("No qualified day-hour heat map for native-only or calendar values")
    if "direction" in field.quantity or field.statistic in ("direction","paired_max_direction","category"):
        raise ValueError("Circular or categorical observations require a non-scalar heat map")
    if field.bounds is not None:
        # Fixed interval statistics may become hourly only by exact reduction.
        try:
            v=exact_hourly(field)
            mode="Qualified UTC interval start"
        except ValueError:
            if field.statistic!="sample":raise
            v=field.values;mode="Native UTC observation samples"
    else:
        if "approximate" in field.reference.lower() or field.resolution!="hourly":
            raise ValueError("Reference timing not qualified for hourly heat map")
        v=field.values;mode="Provider hourly reference labels; not interval duration"
    if not v.notna().any():raise ValueError("No complete numeric hour")
    idx=pd.DatetimeIndex(v.index)
    # Samples at 10-min cadence are not silently averaged into hourly cells.
    if idx.floor("h").has_duplicates or (idx.minute!=0).any():
        raise ValueError("Multiple or off-grid observations per hour")
    table=pd.DataFrame({"value":v.to_numpy(),"date":idx.strftime("%Y-%m-%d"),"hour":idx.hour})
    return table.pivot(index="date",columns="hour",values="value").reindex(columns=range(24)),mode

def psychrometric_mean_state(fields):
    """Derived psychrometric state of matching measured means; not mean humidity ratio."""
    names=("dry_bulb_temperature_c","relative_humidity_pct","atmospheric_station_pressure_pa")
    selected=[]
    for q in names:
        candidates=[f for f in fields.values() if f.quantity==q]
        if len(candidates)!=1:raise ValueError("Missing or ambiguous measured temperature/RH/station pressure")
        selected.append(candidates[0])
    if len({f.resolution for f in selected})!=1 or any(f.statistic!="mean" for f in selected):
        raise ValueError("Matching fixed interval means required")
    if selected[0].resolution!="hourly" or any(f.bounds is None for f in selected):
        raise ValueError("Psychrometric mean-state requires proven hourly windows")
    if any(not f.values.index.equals(selected[0].values.index) or
           not f.bounds.equals(selected[0].bounds) for f in selected):
        raise ValueError("Physical observation windows differ")
    # Require exact, grid-aligned physical bounds; no pressure fallback.
    for f in selected:exact_hourly(f)
    frame=pd.concat([f.values.rename(f.quantity) for f in selected],axis=1).dropna()
    if frame.empty:raise ValueError("No coincident valid measured values")
    from .psychrometrics import add_psychrometric_properties
    return add_psychrometric_properties(frame,calculate_inverse=False)

def report(fields,refused):
    from .analytical_coverage import field_contract
    rows=[dict(field_contract(f),reference=f.reference,
        admission="source-native descriptive diagram" if f.native_only else "native physical diagram")
        for f in fields.values()]
    rows.extend(dict(code=c,admission="native only",evidence=why,charts=[],heatmap_dimensions=[])
                for c,why in refused.items())
    return pd.DataFrame(rows)

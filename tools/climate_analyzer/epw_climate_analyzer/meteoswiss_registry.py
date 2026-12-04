"""C2B candidate: exact-code scientific registry for SwissMetNet.

Independent of production registries. All official metadata rows are reconciled,
but no unknown code or guessed unit is automatically admitted.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import numpy as np
import pandas as pd

from .meteoswiss_audit import native_bounds
from .meteoswiss_physics import _column, inventory_windows, parameter_dictionary
from .meteoswiss_native_statistics import native_spec, native_metadata_matches, normalize_native

@dataclass(frozen=True)
class Parameter:
    resolution: str
    quantity: str
    source_unit: str
    unit: str
    statistic: str
    timing: str
    scale: float = 1.0
    low: float | None = None
    high: float | None = None
    height_m: float | None = None
    depth_m: float | None = None

REGISTRY: dict[str, Parameter] = {}

def _add(code, r, q, src, unit, stat, timing=None, scale=1., low=None, high=None, height=None, depth=None):
    if code in REGISTRY:
        raise ValueError("Duplicate scientific code: " + code)
    if timing is None:
        timing = "sample" if stat == "sample" else "interval"
    REGISTRY[code] = Parameter(r, q, src, unit, stat, timing, scale, low, high, height, depth)

# Exact identifiers documented by Wetterdienst, plus explicitly documented
# MeteoSwiss main parameters. Not an exhaustive claim about official CSV.
for r in "thdmy":
    suffix = "s0" if r == "t" else r+"0"
    mean = "sample" if r == "t" else "mean"
    for prefix,q,height in (("tre200","dry_bulb_temperature_c",2.),("tre005","air_temperature_0_05m_c",.05)):
        _add(prefix+suffix,r,q,"c","°C",mean,height=height)
        if r != "t":
            _add(prefix+r+"n",r,q.replace("_c","_min_c"),"c","°C","min",height=height)
            if prefix == "tre200" or r != "h":
                _add(prefix+r+"x",r,q.replace("_c","_max_c"),"c","°C","max",height=height)
    _add("ure200"+suffix,r,"relative_humidity_pct","%","%",mean,low=0,high=100,height=2.)
    for prefix,q in (("presta","atmospheric_station_pressure_pa"),("pp0qff","sea_level_pressure_qff_pa"),
                     ("pva200","vapour_pressure_pa")):
        _add(prefix+suffix,r,q,"hpa","Pa",mean,scale=100.,low=0,height=2. if prefix=="pva200" else None)
    if r in "th":
        _add("tde200"+suffix,r,"dew_point_temperature_c","c","°C",mean,height=2.)
    for depth in (5,10,20):
        d = depth/100.
        s = "s0" if r=="t" else "hs" if r=="h" else r+"0"
        _add(f"tso{depth:03d}"+s,r,f"ground_temperature_0_{depth:02d}m_c","c","°C",
             "sample" if r in "th" else "mean",depth=d)
    a = "z" if r=="t" else r
    _add("fkl010"+a+"0",r,"wind_speed_m_s","m/s","m/s","mean",low=0,height=10.)
    _add("fkl010"+a+"1",r,"wind_gust_speed_m_s","m/s","m/s","max",low=0,height=10.)
    if r in "thd":
        _add("dkl010"+a+"0",r,"wind_direction_deg","deg","deg","direction",low=0,high=360,height=10.)
    for prefix,q in (("gre000","global_horizontal_radiation_wh_m2"),
                     ("oli000","horizontal_infrared_radiation_intensity_wh_m2"),
                     ("ods000","diffuse_horizontal_radiation_wh_m2")):
        if prefix == "ods000" and r in "my":
            continue
        _add(prefix+a+"0",r,q,"w/m2","Wh/m²","energy_from_mean",low=0)
    _add("sre000"+a+"0",r,"sunshine_duration_s","min","s","sum",scale=60.,low=0)
    _add("rre150"+a+"0",r,"total_precipitation_mm","mm","mm","sum",
         timing="precipitation_day" if r=="d" else "provider_calendar_precipitation" if r in "my" else "interval",low=0)
    if r in "thd":
        _add("htoaut"+("s0" if r=="t" else "hs" if r=="h" else "d0"),r,"automatic_snow_depth_cm","cm","cm","sample",
             timing="snow_06utc" if r=="d" else "sample",low=0)
_add("rka150d0","d","calendar_day_precipitation_mm","mm","mm","sum",timing="calendar_day_precipitation",low=0)
_add("erefaod0","d","fao_reference_evaporation_mm","mm","mm","sum",low=0)
_add("fu3010z0","t","wind_speed_m_s","km/h","m/s","mean",scale=1/3.6,low=0,height=10.)
_add("fu3010z1","t","wind_gust_speed_m_s","km/h","m/s","max",scale=1/3.6,low=0,height=10.)
_add("pp0qnhs0","t","sea_level_pressure_qnh_pa","hpa","Pa","sample",scale=100.,low=0)
_add("ppz850s0","t","geopotential_height_850hpa_m","m","m","sample")
_add("ppz700s0","t","geopotential_height_700hpa_m","m","m","sample")

def unit_key(unit):
    u = str(unit).strip().lower().replace(" ","").replace("²","2").replace("°","")
    return {"degree_celsius":"c","degc":"c","celsius":"c","percent":"%",
            "degree":"deg","degrees":"deg","hectopascal":"hpa","mbar":"hpa",
            "meter_per_second":"m/s","kilometer_per_hour":"km/h","kmh":"km/h",
            "watt_per_square_meter":"w/m2","w/m^2":"w/m2","minute":"min","minutes":"min",
            "millimeter":"mm","centimeter":"cm","meter":"m","metre":"m"}.get(u,u or ("deg" if str(unit).strip()=="°" else ""))

def stat_matches(text, stat):
    patterns = {"sample":r"\b(current|instantaneous|morning measurement|point measurement)\b",
                "mean":r"\b(mean|average)\b","direction":r"\b(mean|average)\b",
                "energy_from_mean":r"\b(mean|average)\b","sum":r"\b(sum|total)\b",
                "min":r"\b(minimum|min)\b","max":r"\b(maximum|max)\b"}
    return bool(re.search(patterns[stat],str(text),re.I))

def timing_matches(text, spec):
    # The UTC calendar-day variant is independently documented; require
    # explicit confirmation from the observation dictionary, not forecast data.
    if spec.timing != "calendar_day_precipitation":
        return True
    desc = str(text).lower().replace(" ", "")
    return ("utc" in desc and "00:00" in desc and ("24:00" in desc or desc.count("00:00") >= 2)) or "0utc-0utc" in desc


def reconcile_dictionary(raw):
    """Retain every official dictionary row and report unresolved codes."""
    key=_column(raw,("parameter_shortname","parameter_id","parameter","parameter_code","parameter_abbr"))
    unit=_column(raw,("parameter_unit","unit","unit_of_measurement"))
    desc=_column(raw,("parameter_description_en","parameter_name_en","parameter_longname_en","description_en","description"))
    resolution=_column(raw,("parameter_granularity","granularity","parameter_resolution","parameter_time_interval","time_interval"))
    result={}
    aliases={"10min":"t","10minutes":"t","10-minute":"t","t":"t","hourly":"h","1h":"h","h":"h",
             "daily":"d","1d":"d","d":"d","monthly":"m","1m":"m","m":"m",
             "annual":"y","yearly":"y","1y":"y","y":"y"}
    for _,row in raw.iterrows():
        if pd.isna(row[key]):
            raise ValueError("Missing official code")
        code=str(row[key]).strip()
        if not code or code in result:
            raise ValueError("Empty or duplicate official code")
        spec=REGISTRY.get(code)
        r=aliases.get(str(row[resolution]).lower().strip().replace(" ",""))
        state="unmapped"
        if spec is not None:
            state="metadata_mismatch"
            if r==spec.resolution and unit_key(row[unit])==spec.source_unit and stat_matches(row[desc],spec.statistic) and timing_matches(row[desc],spec):
                state="matched"
        published=native_spec("smn",code)
        if published is not None:
            state="native_matched" if native_metadata_matches(published,r,row[unit],row[desc]) else "metadata_mismatch"
        result[code]={"status":state,"resolution":r,"unit":str(row[unit]),"description":str(row[desc]),
                      "metadata":{str(k):None if pd.isna(v) else str(v) for k,v in row.items()}}
    return result

def bounds_for(index, spec):
    idx=pd.DatetimeIndex(index)
    if idx.tz is None or idx.has_duplicates or idx.hasnans:
        raise ValueError("Unique UTC-aware timestamps required")
    idx=idx.tz_convert("UTC")
    if spec.statistic=="sample":
        if spec.timing=="snow_06utc":
            stamp=idx+pd.Timedelta(hours=6)
        elif spec.resolution=="h" and (idx.year<2018).any():
            # Historical sample timestamp within SYNOP is not established by
            # aggregate schedule; retain source reference and refuse physical placement.
            raise ValueError("Historical hourly instantaneous timing unverified")
        else:
            stamp=idx
        return pd.DataFrame({"start":stamp,"end":stamp,"hours":0.},index=idx)
    b=native_bounds(idx,spec.resolution,daily_kind="precipitation_snow" if spec.timing=="precipitation_day" else "ordinary")
    return b

def normalize_parameter(raw, code, registry_audit, windows):
    """One variable, its own temporal bounds and admission audit.

    Does not merge equal-looking aliases or conflate snapshot and mean.
    Inventory dates are inclusive reference bounds; exact end timestamps
    remain inclusive, without assuming midnight signifies a whole day.
    """
    if registry_audit.get(code,{}).get("status")=="native_matched":
        return normalize_native(raw,"smn",code,registry_audit,windows)
    if code not in REGISTRY or registry_audit.get(code,{}).get("status")!="matched":
        raise ValueError("Parameter not reconciled against official metadata")
    s=REGISTRY[code]
    if raw.attrs.get("resolution")!=s.resolution or code not in raw or not windows.get(code):
        raise ValueError("Wrong resolution, unavailable field or missing inventory")
    b=bounds_for(raw.index,s)
    v=pd.to_numeric(raw[code],errors="coerce").astype(float)
    v.index=b.index
    admitted=np.zeros(len(v),dtype=bool)
    for lo,hi in windows[code]:
        admitted |= np.asarray((v.index>=lo)&((v.index<=hi) if hi is not None else True))
    valid=np.isfinite(v)&admitted
    if s.low is not None:
        valid &= v>=s.low
    if s.high is not None:
        valid &= v<=s.high
    if s.quantity in ("atmospheric_station_pressure_pa","sea_level_pressure_qff_pa","sea_level_pressure_qnh_pa"):
        valid &= v>0
    if s.quantity=="sunshine_duration_s":
        valid &= v*60<=b.hours*3600
    x=v.where(valid)*s.scale
    if s.statistic=="energy_from_mean":
        x=x*b.hours
    out=b.copy()
    out["value"]=x
    out["source_value"]=raw[code].to_numpy()
    out["validation"]=np.where(raw[code].isna(),"missing",np.where(valid,"valid","rejected"))
    out.attrs.update(quantity=s.quantity,unit=s.unit,statistic=s.statistic,source_code=code,
                     resolution=s.resolution,timing=s.timing,station_id=raw.attrs.get("station_id"),
                     provider="meteoswiss",source_manifest=raw.attrs.get("archive_manifest",[]),
                     source_reference=raw.attrs.get("source_reference",""),
                     source_lifecycle=raw.attrs.get("archive_lifecycle","unknown"),
                     provider_quality="unknown",observation_status="observed")
    return out

def normalize_all(raw, audit, windows):
    """Every source column is accounted for, including nonphysical flags."""
    accepted,report={},{}
    for c in raw.columns:
        if audit.get(c,{}).get("status") not in ("matched","native_matched"):
            report[c]={"status":"unmapped_or_unreconciled"}
            continue
        try:
            values=normalize_parameter(raw,c,audit,windows)
            accepted[c]=values
            report[c]={"status":("native_mapped" if values.attrs.get("native_only") else "mapped") if values.value.notna().any() else "no_valid_values",
                       "valid":int(values.value.count()),"quantity":values.attrs["quantity"]}
        except ValueError as exc:
            report[c]={"status":"refused","reason":str(exc)}
    return accepted,report

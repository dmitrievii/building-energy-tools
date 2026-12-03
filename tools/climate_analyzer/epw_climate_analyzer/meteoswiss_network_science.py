"""C2C network-specific parameter admission and long-term climate operators.

Only explicit candidate code mappings with matching official dictionary units,
descriptions and inventory windows are allowed. Unknown official fields are
retained in source evidence. No implicit original/homogenized splicing.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import numpy as np
import pandas as pd

from .meteoswiss_networks import NETWORKS
from .meteoswiss_registry import REGISTRY, unit_key, stat_matches, bounds_for, Parameter, timing_matches
from .meteoswiss_physics import _column, inventory_windows
from .meteoswiss_native_statistics import native_spec, native_metadata_matches, normalize_native

@dataclass(frozen=True)
class NetworkParameter:
    spec: Parameter
    series_kind: str
    description_pattern: str

def _params(network):
    n=NETWORKS[network]
    out={}
    if network in ("nbcn","nbcn-precip"):
        # Exact candidate codes; no derivation from name alone at runtime.
        for r in n.resolutions:
            if network=="nbcn":
                for suffix,quantity,stat in (("0","dry_bulb_temperature_c","mean"),
                        ("n","dry_bulb_temperature_min_c","min"),
                        ("x","dry_bulb_temperature_max_c","max")):
                    out["ths200"+r+suffix]=NetworkParameter(
                        Parameter(r,quantity,"c","°C",stat,"interval",height_m=2.),
                        "homogenized",r"homogen|homogeneous")
            if r in "my":
                out["rhs150"+r+"0"]=NetworkParameter(
                    Parameter(r,"total_precipitation_mm","mm","mm","sum","provider_calendar_precipitation",low=0),
                    "homogenized",r"homogen|homogeneous")
                if network=="nbcn":
                    for prefix,q,u,target,stat,timing,scale in (
                        ("shs000","sunshine_duration_s","min","s","sum","interval",60.),
                        ("ghs000","global_horizontal_radiation_wh_m2","w/m2","Wh/m²","energy_from_mean","interval",1.),
                        ("fhs010","wind_speed_m_s","m/s","m/s","mean","interval",1.),
                        ("phs200","vapour_pressure_pa","hpa","Pa","mean","interval",100.),
                    ):
                        out[prefix+r+"0"]=NetworkParameter(
                            Parameter(r,q,u,target,stat,timing,scale=scale,low=0),
                            "homogenized",r"homogen|homogeneous")
        # Published deviations/norm percentages are not absolute observations.
        # Keep them raw, never map a suffix v to the physical mean.
    elif network in ("smn","smn-precip","nime"):
        for code,s in REGISTRY.items():
            if s.resolution not in n.resolutions:
                continue
            if network!="smn" and s.quantity not in ("total_precipitation_mm","calendar_day_precipitation_mm"):
                continue
            out[code]=NetworkParameter(s,n.series_kind,r".+")
        if network=="nime":
            out["hto000d0"]=NetworkParameter(
                Parameter("d","manual_snow_depth_cm","cm","cm","sample","snow_06utc",low=0),
                "manual",r"snow")
            # Fresh snowfall is an accumulation, not a snapshot. Preserve
            # its native code raw until official interval semantics are verified.
    # Totaliser annual labels are unqualified: raw transport only.
    return out

NETWORK_PARAMETERS={k:_params(k) for k in NETWORKS}

def dictionary_audit(network,raw):
    specs=NETWORK_PARAMETERS[network]
    code=_column(raw,("parameter_shortname","parameter_id","parameter","parameter_code","parameter_abbr"))
    unit=_column(raw,("parameter_unit","unit","unit_of_measurement"))
    desc=_column(raw,("parameter_description_en","parameter_name_en","parameter_longname_en","description_en","description"))
    gran=_column(raw,("parameter_granularity","granularity","parameter_resolution","parameter_time_interval","time_interval"))
    aliases={"10min":"t","10minutes":"t","10-minute":"t","t":"t","hourly":"h","1h":"h","h":"h",
             "daily":"d","1d":"d","d":"d","monthly":"m","1m":"m","m":"m","annual":"y","yearly":"y","1y":"y","y":"y"}
    result={}
    for _,row in raw.iterrows():
        if pd.isna(row[code]):
            raise ValueError("Missing official code")
        k=str(row[code]).strip()
        if not k or k in result:
            raise ValueError("Empty or duplicate official code")
        s=specs.get(k)
        status="unmapped"
        resolution=aliases.get(str(row[gran]).strip().lower().replace(" ",""))
        description=str(row[desc])
        if s:
            status="metadata_mismatch"
            sample_ok=(s.spec.timing=="snow_06utc" and
                       bool(re.search(r"morning|6\s*utc|06:00",description,re.I)))
            extrema_ok=(s.spec.statistic not in ("min","max") or
                        (not re.search(r"mean|average",description,re.I) and
                         (s.spec.resolution=="d" or bool(re.search(r"absolute|extreme",description,re.I)))))
            if (resolution==s.spec.resolution and unit_key(row[unit])==s.spec.source_unit and extrema_ok and
                (stat_matches(description,s.spec.statistic) or sample_ok) and
                re.search(s.description_pattern,description,re.I) and timing_matches(description,s.spec)):
                status="matched"
        published=native_spec(network,k)
        if published is not None:
            status="native_matched" if native_metadata_matches(published,resolution,row[unit],description) else "metadata_mismatch"
        result[k]={"status":status,"resolution":resolution,"unit":str(row[unit]),
                   "description":description,
                   "metadata":{str(c):None if pd.isna(v) else str(v) for c,v in row.items()}}
    return result

def normalize_network_parameter(raw,code,audit,windows):
    network=raw.attrs.get("network")
    if network in NETWORKS and audit.get(code,{}).get("status")=="native_matched":
        if raw.attrs.get("series_kind")!=NETWORKS[network].series_kind:
            raise ValueError("Wrong network series kind")
        return normalize_native(raw,network,code,audit,windows)
    if network not in NETWORKS or audit.get(code,{}).get("status")!="matched":
        raise ValueError("Unreconciled network parameter")
    p=NETWORK_PARAMETERS[network].get(code)
    if p is None or raw.attrs.get("series_kind")!=p.series_kind:
        raise ValueError("Wrong network series kind")
    s=p.spec
    if code not in raw or raw.attrs.get("resolution")!=s.resolution or not windows.get(code):
        raise ValueError("Wrong resolution or missing inventory")
    # Monthly/annual precipitation totals are native published values; their
    # exact physical bounds are not assumed and not used for reaggregation.
    if s.timing=="provider_calendar_precipitation":
        idx=pd.DatetimeIndex(raw.index)
        if idx.tz is None or idx.has_duplicates or idx.hasnans:
            raise ValueError("Invalid calendar labels")
        b=pd.DataFrame({"start":pd.NaT,"end":pd.NaT,"hours":np.nan},index=idx)
    else:
        b=bounds_for(raw.index,s)
    v=pd.to_numeric(raw[code],errors="coerce").astype(float)
    eligible=np.zeros(len(v),dtype=bool)
    for lo,hi in windows[code]:
        eligible |= np.asarray((v.index>=lo)&((v.index<=hi) if hi is not None else True))
    valid=np.isfinite(v)&eligible
    if s.low is not None: valid &= v>=s.low
    if s.high is not None: valid &= v<=s.high
    if s.quantity=="atmospheric_station_pressure_pa": valid &= v>0
    if s.quantity=="sunshine_duration_s": valid &= v*60<=b.hours*3600
    x=v.where(valid)*s.scale
    if s.statistic=="energy_from_mean": x=x*b.hours
    out=b.copy(); out["value"]=x; out["source_value"]=raw[code].to_numpy()
    out["validation"]=np.where(raw[code].isna(),"missing",np.where(valid,"valid","rejected"))
    out.attrs.update(network=network,series_kind=p.series_kind,provider="meteoswiss",
        station_id=raw.attrs.get("station_id"),resolution=s.resolution,quantity=s.quantity,
        unit=s.unit,statistic=s.statistic,timing=s.timing,source_code=code,
        calendar=raw.attrs.get("calendar"),source_reference=raw.attrs.get("source_reference",""),
        source_sha256=raw.attrs.get("source_sha256"),archive_manifest=raw.attrs.get("archive_manifest",[]),
        provider_quality="unknown",
        observation_status="provider_homogenized" if p.series_kind=="homogenized" else "observed",
        statistical_derivation_warning=bool(p.series_kind=="homogenized" and s.resolution=="d"))
    return out

def _series(f,required_resolution):
    if (f.attrs.get("network") not in ("nbcn","nbcn-precip") or f.attrs.get("series_kind")!="homogenized"
        or f.attrs.get("resolution")!=required_resolution
        or f.attrs.get("calendar")!="utc_reference" or f.attrs.get("station_id") is None):
        raise ValueError("Requires one native homogenized NBCN series")
    if f.attrs.get("quantity") not in ("dry_bulb_temperature_c","total_precipitation_mm"):
        raise ValueError("Long-term operator not qualified for this quantity")
    if not isinstance(f.index,pd.DatetimeIndex) or f.index.tz is None or f.index.has_duplicates or f.index.hasnans:
        raise ValueError("Unique UTC-aware native reference labels required")
    idx=f.index.tz_convert("UTC")
    if ((idx.day!=1)|(idx.hour!=0)|(idx.minute!=0)|(idx.second!=0)).any():
        raise ValueError("Invalid native calendar labels")
    if required_resolution=="y" and (idx.month!=1).any():
        raise ValueError("Not native calendar-year labels")
    v=pd.Series(pd.to_numeric(f.value,errors="raise").to_numpy(dtype=float),index=idx).sort_index()
    return v.where(np.isfinite(v))

def monthly_anomalies(f,baseline_start=1991,baseline_end=2020):
    """Same-calendar-month absolute anomalies, no imputation.

    Complete baseline required for every month. Baseline is calculated from
    the selected homogeneous series, not misrepresented as official normals.
    """
    v=_series(f,"m")
    if baseline_end>=pd.Timestamp.now(tz="UTC").year:
        raise ValueError("Reference period must consist of completed years")
    if baseline_end-baseline_start!=29:
        raise ValueError("A complete 30-year reference period is required")
    expected=pd.date_range(f"{baseline_start}-01-01",f"{baseline_end}-12-01",freq="MS",tz="UTC")
    base=v.reindex(expected)
    if base.isna().any():
        raise ValueError("Incomplete monthly reference period")
    normals=base.groupby(base.index.month).mean()
    current_month=pd.Timestamp.now(tz="UTC").normalize().replace(day=1)
    v=v.loc[v.index<current_month]
    all_months=pd.date_range(v.index.min(),v.index.max(),freq="MS",tz="UTC")
    v=v.reindex(all_months)
    result=pd.DataFrame({"value":v,"baseline_mean":normals.reindex(v.index.month).to_numpy()},index=v.index)
    result["anomaly"]=result.value-result.baseline_mean
    result.attrs.update(f.attrs)
    result.attrs.update(baseline_years=(baseline_start,baseline_end),
        baseline_kind="computed_from_selected_homogenized_series_not_official_norm",
        observation_status="derived")
    return result

def annual_trend(f,*,start_year,end_year,min_years=30,min_coverage=1.0):
    """Descriptive OLS slope per decade on native annual NBCN values.

    Missing years are explicit; no significance claim or extrapolation.
    Default requires complete 30+ calendar years.
    """
    v=_series(f,"y")
    if end_year>=pd.Timestamp.now(tz="UTC").year:
        raise ValueError("Current or future annual values may be incomplete")
    if not 0<min_coverage<=1 or min_years<10 or end_year-start_year+1<min_years:
        raise ValueError("Insufficient or invalid trend request")
    years=np.arange(start_year,end_year+1)
    expected=pd.to_datetime([f"{y}-01-01" for y in years],utc=True)
    values=v.reindex(expected).to_numpy(dtype=float)
    good=np.isfinite(values); n=int(good.sum())
    coverage=n/len(years)
    if n<min_years or coverage<min_coverage:
        raise ValueError("Insufficient observed years for requested trend")
    x=years[good].astype(float); y=values[good]
    centered=x-x.mean()
    slope=float(np.dot(centered,y-y.mean())/np.dot(centered,centered))
    return {"slope_per_decade":10*slope,"unit":f.attrs.get("unit"),
            "station_id":f.attrs["station_id"],"network":f.attrs["network"],
            "quantity":f.attrs.get("quantity"),"start_year":start_year,"end_year":end_year,
            "observed_years":n,"expected_years":len(years),"coverage":coverage,
            "missing_years":years[~good].tolist(),"method":"OLS descriptive, no significance test",
            "source_kind":"homogenized","source_reference":f.attrs.get("source_reference",""),
            "archive_manifest":f.attrs.get("archive_manifest",[])}

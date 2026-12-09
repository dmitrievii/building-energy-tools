"""C2B isolated physical operators, calendar aggregation and scientific gates.

No changes to DWD/GeoSphere engines. Candidate rules must be wired and
qualified across providers before production registration.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

def convert_physical(values, source_unit, target_unit):
    """Explicit dimension-safe conversion; irradiance needs interval hours."""
    if source_unit==target_unit:
        return values
    factors={("hPa","Pa"):100.,("km/h","m/s"):1/3.6,
             ("min","s"):60.,("J/cm²","Wh/m²"):10000/3600,
             ("kJ/m²","Wh/m²"):1000/3600}
    if (source_unit,target_unit) not in factors:
        raise ValueError("Unsupported or dimensionally inconsistent conversion")
    return values*factors[source_unit,target_unit]

def irradiation(mean_w_m2, interval_hours):
    if np.any(np.asarray(interval_hours)<=0):
        raise ValueError("Positive physical duration required")
    return mean_w_m2*interval_hours

def humidity_ratio(vapour_pressure_pa, station_pressure_pa):
    """kg/kg dry air; invalid physical inputs remain missing."""
    v,p=np.broadcast_arrays(np.asarray(vapour_pressure_pa,dtype=float),np.asarray(station_pressure_pa,dtype=float))
    with np.errstate(divide="ignore",invalid="ignore"):
        return np.where(np.isfinite(v)&np.isfinite(p)&(v>=0)&(p>v),.62198*v/(p-v),np.nan)

def circular_mean(degrees, weights=None):
    a=np.asarray(degrees,dtype=float)
    w=np.ones_like(a) if weights is None else np.asarray(weights,dtype=float)
    if a.shape!=w.shape:
        raise ValueError("Direction and weight arrays must align")
    valid=np.isfinite(a)&np.isfinite(w)&(a>=0)&(a<=360)&(w>0)
    if not valid.any():
        return np.nan
    x=np.sum(w[valid]*np.cos(np.deg2rad(a[valid])))
    y=np.sum(w[valid]*np.sin(np.deg2rad(a[valid])))
    if np.hypot(x,y)<=1e-12*np.sum(w[valid]):
        return np.nan
    angle=np.rad2deg(np.arctan2(y,x))%360
    return 0. if np.isclose(angle,360,rtol=0,atol=1e-10) else angle

def quality_semantics(provider, raw_flag=None, *, meanings=None, lifecycle="unknown",
                      validation="unknown", observation="unknown", revision=None,
                      retrieved_at=None):
    """Raw flags are never replaced with locally inferred approval."""
    if provider=="meteoswiss":
        meaning="unknown"
        review="unknown"
    else:
        meaning=(meanings or {}).get(raw_flag,"unknown")
        review="unknown" # a code's meaning need not establish manual review
    return {"provider":provider,"provider_quality_raw":raw_flag,
            "provider_quality_meaning":meaning,"review_status":review,
            "source_lifecycle":lifecycle,"validation_status":validation,
            "observation_status":observation,"source_revision":revision,
            "retrieved_at":retrieved_at}

def _bucket(stamp, target, offset):
    """UTC calendar boundaries or explicitly requested shifted days."""
    x=stamp-offset
    if target=="day":
        a=x.normalize(); b=a+pd.Timedelta(days=1)
    elif target=="week":
        a=x.normalize()-pd.Timedelta(days=x.weekday()); b=a+pd.Timedelta(days=7)
    elif target=="month":
        a=x.normalize().replace(day=1); b=a+pd.offsets.MonthBegin(1)
    elif target=="season":
        # Meteorological DJF, MAM, JJA, SON; DJF labeled by December.
        year=x.year-1 if x.month in (1,2) else x.year
        month=12 if x.month in (12,1,2) else 3 if x.month<=5 else 6 if x.month<=8 else 9
        a=pd.Timestamp(year=year,month=month,day=1,tz="UTC")
        b=a+pd.DateOffset(months=3)
    elif target=="year":
        a=x.normalize().replace(month=1,day=1); b=a+pd.offsets.YearBegin(1)
    else:
        raise ValueError("Unsupported target calendar")
    return a+offset,b+offset

_RANK={"t":0,"h":1,"d":2,"m":3,"y":4}
_TARGET={"day":2,"week":2,"month":3,"season":3,"year":4}

def calendar_aggregate(series, target, *, min_coverage=1., day_offset_hours=0):
    """Aggregate a single normalized series with actual per-record bounds.

    No splitting coarse totals or extrema between target bins. No extrapolation.
    Report physical duration coverage; default suppresses incomplete buckets.
    Snapshot means and direction require separate sample/vector policies.
    """
    if series.attrs.get("native_only"):
        raise ValueError("Published native statistic is not qualified for reaggregation")
    if not 0<min_coverage<=1 or day_offset_hours not in (0,6):
        raise ValueError("Invalid coverage or calendar offset")
    r,stat=series.attrs.get("resolution"),series.attrs.get("statistic")
    if r not in _RANK or target not in _TARGET or _RANK[r]>_TARGET[target]:
        raise ValueError("Coarser observations cannot reconstruct finer calendar bins")
    if stat not in ("mean","sum","min","max","energy_from_mean"):
        raise ValueError("Snapshot and direction need explicit sample/vector statistics")
    if series.attrs.get("timing")=="provider_calendar_precipitation":
        raise ValueError("Published monthly/annual precipitation boundary convention needs qualification")
    if series.attrs.get("timing")=="calendar_day_precipitation" and day_offset_hours!=0:
        raise ValueError("UTC calendar-day precipitation requires zero day offset")
    if series.attrs.get("timing")=="precipitation_day" and day_offset_hours!=6:
        raise ValueError("Daily precipitation requires an explicit 06 UTC calendar")
    offset=pd.Timedelta(hours=day_offset_hours)
    f=series.sort_values("start")
    groups={}
    last=None
    for row in f.itertuples():
        a,b=pd.Timestamp(row.start),pd.Timestamp(row.end)
        if a.tz is None or b.tz is None or b<=a or (last is not None and a<last):
            raise ValueError("Missing timezone, invalid duration or overlapping physical intervals")
        a,b=a.tz_convert("UTC"),b.tz_convert("UTC")
        last=b
        left,right=_bucket(a,target,offset)
        if b>right:
            raise ValueError("Source interval crosses target boundary; no inferred apportionment")
        groups.setdefault(left,[]).append((float(row.value) if pd.notna(row.value) else np.nan,(b-a)/pd.Timedelta(hours=1),right))
    if not groups:
        return pd.DataFrame(columns=["value","coverage","observed_hours","expected_hours"])
    # Explicitly materialize empty buckets between first and last observed bucket.
    rows=[]
    left=min(groups)
    while left<=max(groups):
        _,right=_bucket(left,target,offset)
        vals=groups.get(left,[])
        x=np.array([v[0] for v in vals],dtype=float)
        w=np.array([v[1] for v in vals],dtype=float)
        valid=np.isfinite(x)
        observed=float(w[valid].sum())
        expected=float((right-left)/pd.Timedelta(hours=1))
        coverage=observed/expected
        value=np.nan
        if valid.any() and coverage+1e-12>=min_coverage:
            if stat=="mean": value=float(np.average(x[valid],weights=w[valid]))
            elif stat in ("sum","energy_from_mean"): value=float(x[valid].sum())
            elif stat=="min": value=float(x[valid].min())
            elif stat=="max": value=float(x[valid].max())
        rows.append((left,value,coverage,observed,expected))
        left=right
    out=pd.DataFrame(rows,columns=["period","value","coverage","observed_hours","expected_hours"]).set_index("period")
    out["coverage_status"]=np.where(out.coverage>=1-1e-12,"complete_interval_labels",
        np.where(out.value.notna(),"partial_observed_only","insufficient_coverage"))
    out.attrs.update(series.attrs)
    out.attrs.update(coverage_definition="valid_source_interval_duration; internal source completeness not inferred",
                     aggregation_target=target,observation_status="derived",
                     min_coverage=min_coverage,day_offset_hours=day_offset_hours)
    return out

# Gates are analysis-specific, not blanket page admission. Data availability
# does not imply the complete source-specific scientific engine is connected.
# Required quantities must coexist at identical physical intervals.
RULES={
    "temperature_statistics":(("dry_bulb_temperature_c",), "y"),
    "humidity_statistics":(("relative_humidity_pct",),"y"),
    "hourly_temperature_profile":(("dry_bulb_temperature_c",),"h"),
    "day_hour_heatmap":(("dry_bulb_temperature_c",),"h"),
    "psychrometric_samples":(("dry_bulb_temperature_c","relative_humidity_pct","atmospheric_station_pressure_pa"),"h"),
    "ghi_energy":(("global_horizontal_radiation_wh_m2",),"y"),
    "dhi_energy":(("diffuse_horizontal_radiation_wh_m2",),"y"),
    "hourly_radiation_profile":(("global_horizontal_radiation_wh_m2",),"h"),
    "facade_radiation":(("global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2"),"h"),
    "sunshine_duration":(("sunshine_duration_s",),"y"),
    "wind_speed_statistics":(("wind_speed_m_s",),"y"),
    "wind_rose":(("wind_speed_m_s","wind_direction_deg"),"h"),
    "precipitation_totals":(("total_precipitation_mm",),"y"),
    "automatic_snow_samples":(("automatic_snow_depth_cm",),"d"),
    "daily_degree_days":(("dry_bulb_temperature_c",),"d"),
    "natural_ventilation":(("dry_bulb_temperature_c","relative_humidity_pct","wind_speed_m_s","wind_direction_deg"),"h"),
    "interannual_temperature_statistics":(("dry_bulb_temperature_c",),"y"),
    "interannual_ghi":(("global_horizontal_radiation_wh_m2",),"y"),
    "hourly_overheating_inputs":(("dry_bulb_temperature_c",),"h"),
    "hvac_design_inputs":(("dry_bulb_temperature_c","relative_humidity_pct","atmospheric_station_pressure_pa"),"h"),
    "outdoor_thermal_comfort_inputs":(("dry_bulb_temperature_c","relative_humidity_pct","wind_speed_m_s","global_horizontal_radiation_wh_m2"),"h"),
}
_CAPABILITY_QUANTITIES=frozenset(q for required,_ in RULES.values() for q in required)
# Exact timestamp triples. Awareness is part of timestamp identity; NaT is
# a common missing-bound sentinel, not a physical interval. No value rounding.
_COINCIDENCE_DTYPE=np.dtype([("reference","i8"),("start","i8"),("end","i8"),
    ("reference_aware","u1"),("start_aware","u1"),("end_aware","u1")])
_NAT=np.iinfo(np.int64).min

def capability_input(frame):
    """Only eligibility metadata, finite mask and original temporal keys.

    Other normalized columns (source values, validation strings, duration)
    have no role in capability(). Full scientific normalization remains
    available on demand through the original normalize_field operator.
    """
    if frame.attrs.get("quantity") not in _CAPABILITY_QUANTITIES:
        return None
    from .measured_memory import checkpoint
    checkpoint("MeteoSwiss compact capability input",16*1024**2+len(frame)*32)
    result=pd.DataFrame({"start":frame.start.copy(deep=True),
                         "end":frame.end.copy(deep=True),
                         "value":np.where(np.isfinite(frame.value),np.float32(1),np.float32(np.nan))},
                        index=frame.index,copy=False)
    result.attrs=dict(frame.attrs)
    return result

def _datetime_keys(frame):
    arrays=[]
    for values in (frame.index,frame.start,frame.end):
        # The production normalizers emit only datetime64 or datetime64tz.
        # Non-datetime public callers use the retained exact compatibility path.
        if not pd.api.types.is_datetime64_any_dtype(values.dtype):
            return None
        index=pd.DatetimeIndex(values)
        try:
            arrays.append((index.as_unit("ns").asi8,index.tz is not None))
        except (OverflowError,ValueError):
            return None
    return arrays

def _same_time(a,b):
    x,aware=a;y,other=b
    equal=x==y
    if aware!=other:equal &= x==_NAT
    return equal

def _coincidence_count(frames):
    """Count unique finite observation triples, never just matching labels.

    The common production path is aligned, unique reference labels: boolean
    masks suffice. The general datetime route uses fixed-width structured
    keys and exact set intersection, including duplicate/NaT semantics.
    """
    from .measured_memory import checkpoint
    if not frames:return 0
    count=max(len(f) for f in frames)
    checkpoint("MeteoSwiss temporal coincidence",16*1024**2+count*(48+8*len(frames)))
    arrays=[_datetime_keys(f) for f in frames]
    if any(a is None for a in arrays):
        # Maintain the previous public semantics for nonstandard object keys;
        # never allocate this expensive path without admission under a lease.
        checkpoint("MeteoSwiss non-datetime coincidence",16*1024**2+sum(len(f)*320 for f in frames))
        common=None
        for f in frames:
            good=f.loc[np.isfinite(f.value)]
            keys=set(zip(good.index,good.start,good.end))
            common=keys if common is None else common&keys
        return len(common or ())
    first=frames[0]
    base=arrays[0]
    if first.index.is_unique and all(len(f)==len(first) and _same_time(base[0],a[0]).all()
                                       for f,a in zip(frames,arrays)):
        mask=np.asarray(np.isfinite(first.value),dtype=bool).copy()
        for f,a in zip(frames[1:],arrays[1:]):
            mask &= np.asarray(np.isfinite(f.value),dtype=bool)
            mask &= _same_time(base[1],a[1])
            mask &= _same_time(base[2],a[2])
        return int(np.count_nonzero(mask))
    # General case: exact triples, deduplicated. Never build Python timestamps
    # or tuples for each observation on the normalized datetime path.
    checkpoint("MeteoSwiss unaligned coincidence",16*1024**2+count*160)
    common=None
    for f,a in zip(frames,arrays):
        valid=np.asarray(np.isfinite(f.value),dtype=bool)
        keys=np.empty(int(np.count_nonzero(valid)),dtype=_COINCIDENCE_DTYPE)
        for name,(values,aware) in zip(("reference","start","end"),a):
            keys[name]=values[valid]
            keys[name+"_aware"]=(keys[name]!=_NAT) if aware else 0
        keys=np.unique(keys)
        common=keys if common is None else np.intersect1d(common,keys,assume_unique=True)
        if not len(common):return 0
    return len(common)

def capability(analysis, normalized, *, min_samples=1):
    if analysis not in RULES:
        return False,"unqualified_analysis"
    required,limit=RULES[analysis]
    if min_samples<1:
        raise ValueError("Positive sample threshold required")
    choices={}
    for q in required:
        options=[f for f in normalized.values() if f.attrs.get("quantity")==q and
                 f.attrs.get("resolution") in _RANK and _RANK[f.attrs["resolution"]]<=_RANK[limit]]
        if len(options)!=1:
            return False,"missing_or_ambiguous_quantity:"+q
        f=options[0]
        if analysis=="daily_degree_days" and not (f.attrs["resolution"]=="d" and f.attrs.get("statistic")=="mean"):
            return False,"daily_mean_required"
        if analysis in ("ghi_energy","dhi_energy","hourly_radiation_profile","facade_radiation") and f.attrs.get("statistic") not in ("energy_from_mean","sum"):
            return False,"interval_energy_required"
        if analysis=="facade_radiation" and f.attrs.get("resolution")=="h" and (f.index.year<2018).any():
            return False,"synop_geometry_not_qualified"
        choices[q]=f
    identity_keys=("station_id","resolution","provider","network","series_kind","calendar")
    if any(not f.attrs.get(k) for f in choices.values() for k in ("station_id","resolution","provider")):
        return False,"missing_source_identity"
    if len({tuple(f.attrs.get(k) for k in identity_keys) for f in choices.values()})!=1:
        return False,"mixed_station_provider_resolution_or_network"
    if _coincidence_count(tuple(choices.values()))<min_samples:
        return False,"insufficient_coincident_valid_observations"
    return True,"candidate_input_contract_only"


def wind_direction_statistics(direction, speed, *, calm_threshold_m_s=0.0, weighting="duration"):
    """Match direction and scalar speed on station, provider and physical bounds.

    Exclude calm and undefined values; do not infer a provider calm code. The
    returned direction is an explicit derived circular statistic, not the
    provider's published vector mean. Speed weighting is optional.
    """
    if calm_threshold_m_s<0 or weighting not in ("duration","speed_duration"):
        raise ValueError("Invalid calm or direction weighting policy")
    for key in ("station_id","provider","resolution"):
        if not direction.attrs.get(key) or not speed.attrs.get(key):
            raise ValueError("Missing wind series identity")
    for key in ("station_id","provider","resolution","network","series_kind","calendar"):
        if direction.attrs.get(key)!=speed.attrs.get(key):
            raise ValueError("Wind series must share station, provider, resolution and network")
    if direction.attrs.get("quantity")!="wind_direction_deg" or speed.attrs.get("quantity")!="wind_speed_m_s":
        raise ValueError("Wind direction and scalar speed required")
    if direction.attrs.get("statistic")!="direction" or speed.attrs.get("statistic")!="mean":
        raise ValueError("Matching direction and scalar mean statistics required")
    def keyed(f):
        if f.index.has_duplicates:
            raise ValueError("Duplicate reference timestamp")
        x=f[["start","end","value"]].copy()
        x["reference"]=x.index
        return x
    joined=keyed(direction).merge(keyed(speed),on=["reference","start","end"],suffixes=("_d","_s"),validate="one_to_one")
    hours=(joined.end-joined.start)/pd.Timedelta(hours=1)
    d=joined.value_d.to_numpy(dtype=float)
    s=joined.value_s.to_numpy(dtype=float)
    h=hours.to_numpy(dtype=float)
    valid=np.isfinite(d)&np.isfinite(s)&np.isfinite(h)&(h>0)&(d>=0)&(d<=360)&(s>=0)
    calm=valid&(s<=calm_threshold_m_s)
    admitted=valid&~calm
    weights=h[admitted]*(s[admitted] if weighting=="speed_duration" else 1)
    return {"direction_deg":circular_mean(d[admitted],weights),"matched_records":len(joined),
            "valid_records":int(admitted.sum()),"calm_records":int(calm.sum()),
            "invalid_records":int((~valid).sum()),"weighting":weighting,
            "calm_threshold_m_s":calm_threshold_m_s,"observation_status":"derived"}

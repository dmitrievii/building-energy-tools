"""Exact source-code registry for published statistics outside generic models.

Evidence: GitHub Actions artifacts 15743263191, 15743754312,
15745610006, 15743582903, 15742953202. Descriptions/units are the
provider dictionary, not inferred from code suffixes. Native-only does
not certify physical measurement bounds, quality, or cross-period operators.
"""
from dataclasses import dataclass
import re
import numpy as np
import pandas as pd

@dataclass(frozen=True)
class NativeStatistic:
    resolution: str
    unit: str
    description: str
    statistic: str
    quantity: str
    calendar: str = "utc_reference"
    scale: float = 1.
    output_unit: str | None = None

# code | cadence | original unit | original English description
# Distinct source identities are maintained even where normalized units agree.
_SMN = """erefaod0|d|mm/d|Reference evaporation from FAO; daily total
erefaoh0|h|mm/h|Reference evaporation from FAO; hourly total
erefaom0|m|mm/d|Reference evaporation from FAO; monthly total
erefaoy0|y|mm/d|Reference evaporation from FAO; annual total
fkl010d3|d|m/s|Gust peak (three seconds); daily maximum in m/s
fkl010h3|h|m/s|Gust peak (three seconds); hourly maximum in m/s
fkl010z3|t|m/s|Gust peak (three seconds); maximum in m/s
fu3010d0|d|km/h|Wind speed scalar; daily mean in km/h
fu3010d1|d|km/h|Gust peak (one second); daily maximum in km/h
fu3010d3|d|km/h|Gust peak (three seconds); daily maximum in km/h
fu3010h0|h|km/h|Wind speed scalar; hourly mean in km/h
fu3010h1|h|km/h|Gust peak (one second); hourly maximum in km/h
fu3010h3|h|km/h|Gust peak (three seconds); hourly maximum in km/h
fu3010m0|m|km/h|Wind speed scalar; monthly mean in km/h
fu3010m1|m|km/h|Gust peak (one second); monthly maximum in km/h
fu3010y0|y|km/h|Wind speed scalar; annual mean in km/h
fu3010y1|y|km/h|Gust peak (one second); annual maximum in km/h
fu3010z3|t|km/h|Gust peak (three seconds); maximum in km/h
fve010h0|h|m/s|Wind speed vectorial; hourly mean in m/s
fve010z0|t|m/s|Wind speed vectorial; ten minutes mean in m/s
olo000d0|d|W/m²|Longwave outgoing radiation; daily mean
olo000h0|h|W/m²|Longwave outgoing radiation; hourly mean
olo000m0|m|W/m²|Longwave outgoing radiation; monthly mean
olo000y0|y|W/m²|Longwave outgoing radiation; yearly mean
olo000z0|t|W/m²|Longwave outgoing radiation; ten minute mean
osr000d0|d|W/m²|Shortwave reflected radiation; daily mean
osr000h0|h|W/m²|Shortwave reflected radiation; hourly mean
osr000m0|m|W/m²|Shortwave reflected radiation; monthly mean
osr000y0|y|W/m²|Shortwave reflected radiation; yearly mean
osr000z0|t|W/m²|Shortwave reflected radiation; ten minute mean
pp0qnhd0|d|hPa|Atmospheric pressure reduced to sea level according to standard atmosphere (QNH); daily mean
pp0qnhh0|h|hPa|Atmospheric pressure reduced to sea level according to standard atmosphere (QNH); hourly mean
pp0qnhm0|m|hPa|Atmospheric pressure reduced to sea level according to standard atmosphere (QNH); monthly mean
pp0qnhy0|y|hPa|Atmospheric pressure reduced to sea level according to standard atmosphere (QNH); annual mean
ppz700d0|d|gpm|Geopotential height of the 700 hPA level; daily mean
ppz700h0|h|gpm|Geopotential height of the 700 hPA level; hourly mean
ppz700m0|m|gpm|Geopotential height of the 700 hPA level; monthly mean
ppz700s0|t|gpm|Geopotential height of the 700 hPA level; current value
ppz700y0|y|gpm|Geopotential height of the 700 hPA level; yearly mean
ppz850d0|d|gpm|Geopotential height of the 850 hPA level; daily mean
ppz850h0|h|gpm|Geopotential height of the 850 hPA level; hourly mean
ppz850m0|m|gpm|Geopotential height of the 850 hPA level; monthly mean
ppz850s0|t|gpm|Geopotential height of the 850 hPA level; current value
ppz850y0|y|gpm|Geopotential height of the 850 hPA level; yearly mean
rreetsd0|d|mm|Hydrologic registration (hydrologic balance, R-ETS); daily total
rreetsm0|m|mm|Hydrologic registration (hydrologic balance, R-ETS); monthly total
rreetsy0|y|mm|Hydrologic registration (hydrologic balance, R-ETS); annual total
sremaxdv|d|%|Sunshine duration; in relation to absolute daily total
sremaxmv|m|%|Sunshine duration; relation of the monthly total to the possible maximum
sremaxyv|y|%|Sunshine duration; relation of the annual total to the possible maximum
tnd00nm0|m|No|Frost days (minimum lower than 0 degrees C); monthly total
tnd00ny0|y|No|Frost days (minimum lower than 0 degrees C); annual total
tnd00xm0|m|No|Ice days (maximum lower than 0 degrees C); monthly total
tnd00xy0|y|No|Ice days (maximum lower than 0 degrees C); annual total
tnd20nm0|m|No|Tropical nights; monthly total
tnd20ny0|y|No|Tropical nights; annual total
tnd25xm0|m|No|Summer days (maximum 25 degrees C or higher); monthly total
tnd25xy0|y|No|Summer days (maximum 25 degrees C or higher); annual total
tnd30xm0|m|No|Heat days (maximum 30 degrees C or higher); monthly total
tnd30xy0|y|No|Heat days (maximum 30 degrees C or higher); annual total
tnd35xm0|m|No|Very hot days; number of days in a month with daily maximum temperature >= 35 degree C
tnd35xy0|y|No|Very hot days; number of days in a year with daily maximum temperature >= 35 degree C
tresurs0|t|°C|Air temperature at surface; current value
wcc006d0|d|min|Foehn index; daily value
wcc006h0|h|min|Foehn index; hour value
wcc006s0|t|Code|Foehn index
xcd000d0|d|°C|Cooling Degree Day (CDD)
xcd000m0|m|°C|Cooling Degree Day (CDD); monthly total
xcd000y0|y|°C|Cooling Degree Day (CDD); annual total
xchills0|t|°C|Chill temperature; current value
xno000d0|d|°C|Heating degrees (HGT12/20)
xno000m0|m|°C|Heating degrees (HGT12/20); monthly total
xno000y0|y|°C|Heating degrees (HGT12/20); annual total
xno012d0|d|°C|Heating degrees (ATD12/12)
xno012m0|m|°C|Heating degrees (ATD12/12); monthly total
xno012y0|y|°C|Heating degrees (ATD12/12); annual total"""
_PRECIP="""rh9120mv|m|%|Precipitation; relation of the homogeneous monthly total to the norm 9120
rh9120yv|y|%|Precipitation; relation of the homogeneous yearly total to the norm 9120
rhs001m0|m|No|Number of days in a month when precipitation was >= 1mm
rhs001y0|y|No|Number of days in a year when precipitation was >= 1mm
rhs001yx|y|No|Maximum number of consecutive days per year with precipitation>=1mm
rhsdryyx|y|No|Longest sequence of dry days (daily total precipitation < 1 mm) of the year, homogeneous"""
_NBCN="""fh9120mv|m|%|Wind speed scalar; relation of the homogeneous monthly mean to the norm 9120
fh9120yv|y|%|Wind speed scalar; relation of the homogeneous yearly mean to the norm 9120
gh9120mv|m|%|Global radiation; relation of the homogeneous monthly mean to the norm 9120
gh9120yv|y|%|Global radiation; relation of the homogeneous yearly mean to the norm 9120
ph9120mv|m|hPa|Atmospheric pressure at barometric altitude (QFE); deviation of the homogeneous monthly mean to the norm 9120
ph9120yv|y|hPa|Atmospheric pressure at barometric altitude (QFE); deviation of the homogeneous yearly mean from the norm 9120
phsstam0|m|hPa|Atmospheric pressure at barometric altitude (QFE); homogeneous monthly mean
phsstay0|y|hPa|Atmospheric pressure at barometric altitude (QFE); homogeneous annual mean
pv9120mv|m|hPa|Vapour pressure 2 m above ground; deviation of the homogeneous monthly mean to the norm 9120
pv9120yv|y|hPa|Vapour pressure 2 m above ground; deviation of the homogeneous yearly mean to the norm 9120
pva2hsm0|m|hPa|Vapour pressure 2 m above ground; homogeneous monthly mean
pva2hsy0|y|hPa|Vapour pressure 2 m above ground; homogeneous annual mean
sh9120mv|m|%|Sunshine duration; relation of the homogeneous monthly total to the norm 9120
sh9120yv|y|%|Sunshine duration: relation of the homogeneous yearly total to the norm 9120
th9120dv|d|°C|Air temperature 2 m above ground; deviation of the homogeneous daily mean (statistically derived) to the norm 9120
th9120mv|m|°C|Air temperature 2 m above ground; deviation of the homogeneous monthly mean to the norm 9120
th9120yv|y|°C|Air temperature 2 m above ground; deviation of the homogeneous yearly mean from the norm 9120
th91dndv|d|°C|Air temperature 2 m above ground; deviation of the homogeneous daily minimum (statistically derived) to the norm 9120
th91dnmv|m|°C|Air temperature 2 m above ground; deviation of the homogeneous monthly mean of the daily minima to the norm 9120
th91dnyv|y|°C|Air temperature 2 m above ground; deviation of the homogeneous yearly mean of the daily minima to the norm 9120
th91dxdv|d|°C|Air temperature 2 m above ground; deviation of the homogeneous daily maximum (statistically derived) to the norm 9120
th91dxmv|m|°C|Air temperature 2 m above ground; deviation of the homogeneous monthly mean of the daily maxima to the norm 9120
th91dxyv|y|°C|Air temperature 2 m above ground; deviation of the homogeneous yearly mean of the daily maxima to the norm 9120
thl200mn|m|°C|Air temperature 2 m above ground; absolute monthly minimum, homogeneous
thl200mx|m|°C|Air temperature 2 m above ground; absolute monthly maximum, homogeneous
thl200yn|y|°C|Air temperature 2 m above ground; absolute annual minimum, homogeneous
thl200yx|y|°C|Air temperature 2 m above ground; absolute annual maximum, homogeneous
ths00nm0|m|No|Frost days (minimum lower than 0 degrees C); monthly total, homogeneous
ths00ny0|y|No|Frost days (minimum lower than 0 degrees C); annual total, homogeneous
ths00xm0|m|No|Ice days (maximum lower than 0 degrees C); monthly total, homogeneous
ths00xy0|y|No|Ice days (maximum lower than 0 degrees C); annual total, homogeneous
ths20nm0|m|No|Tropical nights; monthly total, homogeneous
ths20ny0|y|No|Tropical nights; annual total, homogeneous
ths25xm0|m|No|Summer days (maximum 25 degrees C or higher); monthly total, homogeneous
ths25xy0|y|No|Summer days (maximum 25 degrees C or higher); annual total, homogeneous
ths2dymn|m|°C|Air temperature 2 m above ground; homogeneous monthly mean of the daily minima
ths2dymx|m|°C|Air temperature 2 m above ground; homogeneous monthly mean of the daily maximum
ths2dyyn|y|°C|Air temperature 2 m above ground; homogeneous yearly mean of the daily minima
ths2dyyx|y|°C|Air temperature 2 m above ground; homogeneous yearly mean of the daily maxima
ths30xm0|m|No|Heat days (maximum 30 degrees C or higher); monthly total, homogeneous
ths30xy0|y|No|Heat days (maximum 30 degrees C or higher); annual total, homogeneous
ths35xm0|m|No|Very hot days; number of days in a month with daily maximum temperature >= 35 degree C, homogeneous
ths35xy0|y|No|Very hot days; number of days in a year with daily maximum temperature >= 35 degree C, homogeneous
xhs000m0|m|°C|Heating degrees (HGT12/20); monthly total, homogeneous
xhs000y0|y|°C|Heating degrees (HGT12/20); annual total, homogeneous
xhs00om0|m|°C|Cooling Degree Day (CDD); monthly total, homogeneous
xhs00oy0|y|°C|Cooling Degree Day (CDD); annual total, homogeneous
xhs012m0|m|°C|Heating degrees (ATD12/12); monthly total, homogeneous
xhs012y0|y|°C|Heating degrees (ATD12/12); annual total, homogeneous"""
_NIME="""hnd000l0|y|No|Snow depth; number of days in a year with measurable snow, total from August to July
hnd000m0|m|No|Snow depth; number of days in a month with measurable snow
hnd000y0|y|No|Snow depth; number of days in a year with measurable snow
hns000d0|d|cm|Fresh snow; daily total 6 UTC - 6 UTC following day
hns000l0|y|cm|Fresh snow; total from August to July
hns000m0|m|cm|Fresh snow; monthly total of the daily measurements
hns000y0|y|cm|Fresh snow; annual total of the daily merasurements
hnsnd0l0|y|No|Fresh snow; number of days in a year with measurable fresh snow, total from August to July
hnsnd0m0|m|No|Fresh snow; number of days in a month with measurable fresh snow
hnsnd0y0|y|No|Fresh snow; number of days in a year with measurable fresh snow
hto000l0|y|cm|Snow depth; annual mean from August to July
hto000m0|m|cm|Snow depth; monthly mean
hto000y0|y|cm|Snow depth; annual mean"""
_TOT="rre250c0|y|mm|Precipitation; reduced value; total reduced to hydrological year (1.10. to 30.9.)"

def _text(x):
    return " ".join(str(x).strip().casefold().split())

def _make(network,table):
    out={}
    for line in table.splitlines():
        code,r,u,d=line.split("|",3)
        desc=d.casefold()
        # Metadata is explicit above. These categories describe the published
        # statistic, not authorization to derive new intervals or quantities.
        if u=="Code": stat="categorical"
        elif "deviation" in desc: stat="deviation_from_norm"
        elif "relation" in desc: stat="relative_to_norm" if "norm 9120" in desc else "relative_sunshine"
        elif u=="No": stat="longest_run" if "consecutive" in desc or "sequence" in desc else "event_count"
        elif "degree day" in desc or "heating degrees" in desc: stat="provider_degree_index"
        elif "foehn" in desc: stat="provider_index_duration"
        elif "reference evaporation" in desc: stat="published_evaporation"
        elif "mean of the daily" in desc: stat="mean_of_daily_extrema"
        elif "maximum" in desc: stat="maximum"
        elif "minimum" in desc: stat="minimum"
        elif "mean" in desc: stat="mean"
        elif "current" in desc: stat="snapshot"
        elif "total" in desc: stat="total"
        else: raise ValueError("Unclassified native statistic: "+code)
        cal=("hydrological_year" if network=="tot" else
             "snow_year_aug_jul" if "august to july" in desc else
             "day_06utc" if "6 utc - 6 utc" in desc else "utc_reference")
        scale,target=(100.,"Pa") if u=="hPa" else (1/3.6,"m/s") if u=="km/h" else (1.,None)
        quantity=f"meteoswiss:{network}:{code}"
        out[code]=NativeStatistic(r,u,d,stat,quantity,cal,scale,target)
    return out

NATIVE_REGISTRY={k:_make(k,t) for k,t in {
    "smn":_SMN,"nbcn":_NBCN+"\n"+_PRECIP,"nbcn-precip":_PRECIP,
    "nime":_NIME,"tot":_TOT}.items()}

def native_spec(network,code):
    return NATIVE_REGISTRY.get(network,{}).get(code)

def native_metadata_matches(spec,resolution,unit,description):
    return (resolution==spec.resolution and _text(unit)==_text(spec.unit)
            and _text(description)==_text(spec.description))

def normalize_native(raw,network,code,audit,windows):
    spec=native_spec(network,code)
    if spec is None or audit.get(code,{}).get("status")!="native_matched":
        raise ValueError("Native statistic not reconciled against official metadata")
    if raw.attrs.get("provider","meteoswiss")!="meteoswiss" or not raw.attrs.get("station_id"):
        raise ValueError("Missing or invalid native source identity")
    if raw.attrs.get("network",network)!=network or raw.attrs.get("resolution")!=spec.resolution:
        raise ValueError("Wrong network or resolution")
    if code not in raw or not windows.get(code):
        raise ValueError("Missing native field or inventory")
    idx=pd.DatetimeIndex(raw.index)
    if idx.tz is None or idx.has_duplicates or idx.hasnans:
        raise ValueError("Invalid native reference labels")
    idx=idx.tz_convert("UTC")
    eligible=np.zeros(len(idx),dtype=bool)
    for lo,hi in windows[code]:
        eligible |= np.asarray((idx>=lo)&((idx<=hi) if hi is not None else True))
    source=raw[code]
    if spec.statistic=="categorical":
        # Codes are provider symbols, never interpreted as numbers or quality.
        values=source.astype("string")
        valid=eligible & values.notna().to_numpy()
        values=values.where(valid)
    else:
        values=pd.to_numeric(source,errors="coerce").astype(float)
        valid=eligible & np.isfinite(values.to_numpy())
        if spec.statistic in ("event_count","longest_run"):
            valid &= (values.to_numpy()>=0)&(values.to_numpy()%1==0)
        values=values.where(valid)*spec.scale
    f=pd.DataFrame({"start":pd.NaT,"end":pd.NaT,"hours":np.nan},index=idx)
    f["value"]=values.to_numpy()
    f["source_value"]=source.to_numpy()
    f["validation"]=np.where(source.isna(),"missing",np.where(valid,"valid","rejected"))
    f.attrs.update(raw.attrs)
    f.attrs.update(provider="meteoswiss",network=network,source_code=code,
        quantity=spec.quantity,statistic=spec.statistic,resolution=spec.resolution,
        unit=spec.output_unit or spec.unit,source_unit=spec.unit,source_description=spec.description,
        statistic_calendar=spec.calendar,measurement_bounds_known=False,
        native_only=True,timing="native_published_unqualified_bounds",provider_quality="unknown",
        observation_status="provider_homogenized" if raw.attrs.get("series_kind")=="homogenized" else "observed")
    return f

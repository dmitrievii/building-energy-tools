"""Presentation-only ordering and evidence-aware catalogue availability."""
from __future__ import annotations
from dataclasses import dataclass
import re
import pandas as pd

GROUPS=(
("dry_bulb_temperature","mean_daily_temperature","air_temperature_","wet_bulb_temperature","dwd_count_tropical_nights","dwd_count_frost_days","dwd_count_ice_days","dwd_count_summer_days","dwd_count_hot_days"),
("ground_temperature_",),
("relative_humidity","dew_point_temperature","dwd_calculated_dew_point_temperature","vapour_pressure","absolute_humidity","humidity_ratio"),
("atmospheric_station_pressure","sea_level_pressure_qff","sea_level_pressure_qnh","sea_level_pressure","dwd_moisture_barometric_pressure"),
("wind_speed","wind_vector_mean_speed","wind_direction","wind_gust_speed","wind_gust_direction","wind_force"),
("global_horizontal_radiation","direct_normal_radiation","diffuse_horizontal_radiation","horizontal_infrared_radiation"),
("total_sky_cover","sunshine_duration","dwd_daily_solar_sunshine_duration","dwd_cloudiness_total_sky_cover","dwd_cloud_type_total_sky_cover","dwd_cloud_layer","dwd_cloudiness_cloud_observation_method","dwd_cloud_type_cloud_observation_method","dwd_solar_sunshine_duration","dwd_visibility"),
("total_precipitation","liquid_precipitation","calendar_day_precipitation","maximum_daily_precipitation","precipitation_duration","precipitation_form","dwd_daily_kl_precipitation_form","dwd_daily_rr_precipitation_depth","dwd_daily_rr_precipitation_form","dwd_daily_event","dwd_daily_rr_event","dwd_calendar_rr_precipitation_total","dwd_calendar_rr_precipitation_max","dwd_count_precip_ge","dwd_count_event","dwd_precipitation_indicator","dwd_hourly_precipitation_indicator","dwd_hourly_precipitation_form","dwd_weather_phenomenon"),
("snow_depth","automatic_snow_depth","manual_snow_depth","dwd_daily_rr_snow_depth","dwd_daily_wa_snow_depth","snow_sample_depth","snow_water","snow_sample_water","fresh_snow","dwd_calendar_rr_fresh_snow_total","dwd_calendar_rr_snow_depth_sum","dwd_count_snow_ge"),
("fao_reference_evaporation","evaporation","evapotranspiration"),
)
PATTERNS=(
(1,r"ground temperature|soil temperature|temperature of (?:the )?soil|bodentemperatur|erdtemperatur|temperatura del suelo|температура грунта"),
(2,r"humidity|dew.point|vapou?r pressure|feuchte|taupunkt|dampfdruck|humedad|влажност|точк[аи] росы"),
(3,r"atmospheric pressure|air pressure|station pressure|sea.level pressure|luftdruck|давление воздуха"),
(4,r"\bwind\b|windgeschwindigkeit|windrichtung|gust|böe|rafaga|ветер|порыв"),
(5,r"radiation|irradiance|irradiation|strahlung|radiación|радиац"),
(6,r"cloud|sunshine|bewölkung|sonnenschein|nubosidad|облачност|сияни"),
(8,r"snow|schnee|nieve|снег"),
(9,r"evaporation|evapotranspiration|verdunstung|evaporación|испарени"),
(7,r"precipitation|rainfall|niederschlag|precipitación|осадк"),
(0,r"air temperature|lufttemperatur|temperatura del aire|температура воздуха"),
)
STATS={"sample":0,"provider_reference_value":0,"mean":1,"provider_mean":1,"scheduled_sample_mean":1,
       "mean_of_daily_means":1,"midrange_extrema":1,"min":2,"max":3,"mean_of_daily_extrema":4,
       "sum":5,"duration":6,"direction":7,"paired_max_direction":8}
DEPTH=re.compile(r"ground_temperature_(\d+)_(\d+)m_c")
HEIGHT=re.compile(r"air_temperature_(\d+)_(\d+)m(?:_|$)")
LENGTH=re.compile(r"(?<![\w\d])([0-9]+(?:[.,][0-9]+)?)\s*(mm|cm|m)\b",re.I)
def _metres(match):
    return float(match[1]+"."+match[2])
def _length(desc):
    vals={float(n.replace(",","."))*{"mm":.001,"cm":.01,"m":1}[u.lower()] for n,u in LENGTH.findall(desc)}
    return next(iter(vals)) if len(vals)==1 else None
def physical_key(row):
    """Native description fallback affects presentation only, never physics."""
    q=row.quantity or "";desc=row.sort_description or row.description or "";low=desc.casefold()
    group,sub=10,0
    for i,families in enumerate(GROUPS):
        for j,f in enumerate(families):
            if q==f or q.startswith(f+"_") or (f.endswith("_") and q.startswith(f)):
                group,sub=i,j;break
        if group!=10:break
    if group==10:
        for i,pattern in PATTERNS:
            if re.search(pattern,low,re.I):
                group=i;sub=99;break
    depth=height=None
    if group==1:
        m=DEPTH.fullmatch(q)
        depth=_metres(m) if m else _length(desc)
        sub=0
    if group==6 and q.startswith("dwd_cloud_layer_"):
        layer=re.match(r"dwd_cloud_layer_(\d+)_",q)
        if layer:
            # Keep each reported layer together; cover, height, type, abbreviation.
            sub=10+int(layer[1])*10+next((i for i,s in enumerate(("cover_tenths","base_height_m","type_code","type_abbreviation")) if q.endswith(s)),9)
    if group==0:
        m=HEIGHT.match(q)
        height=2. if q.startswith("dry_bulb_temperature") or q.startswith("mean_daily_temperature") else _metres(m) if m else _length(desc)
        if height is not None:sub=0
    stat=STATS.get(row.statistic,99)
    if stat==99: # native descriptive ordering only
        if re.search(r"maximum|maximal|höchst|\bmax\b",low):stat=3
        elif re.search(r"minimum|minimal|tiefst|\bmin\b",low):stat=2
        elif re.search(r"mean|average|mittel",low):stat=1
    if "_min_c" in q or q.startswith("mean_daily_temperature_min"):stat=2 if not q.startswith("mean_daily") else 4
    if "_max_c" in q or q.startswith("mean_daily_temperature_max"):stat=3 if not q.startswith("mean_daily") else 5
    coordinate=depth if depth is not None else -height if height is not None else float("inf")
    # Threshold families sort by numeric threshold, not lexical source code.
    threshold=re.search(r"dwd_count_(?:precip|snow)_ge_(\d+)_(\d+)_",q)
    if threshold:coordinate=float(threshold[1]+"."+threshold[2])
    return (group,coordinate,sub,stat,row.code.casefold(),row.code)
def ordered(rows):
    return tuple(sorted(rows,key=physical_key))

@dataclass(frozen=True)
class Availability:
    status:str
    evidence:str
    first:str|None=None
    last:str|None=None

def windows_status(windows,first,last,evidence):
    """Union of inclusive published date envelopes, not numeric coverage."""
    lo,hi=pd.Timestamp(first).date(),pd.Timestamp(last).date()
    if hi<lo:return Availability("unknown",evidence)
    spans=[];dates=[]
    for a,b in windows:
        if a is None:return Availability("unknown",evidence)
        a=pd.Timestamp(a).date();b=pd.Timestamp(b).date() if b is not None else None
        if b is not None and b<a:raise ValueError("Reversed availability envelope")
        dates.append((a,b))
        x,y=max(a,lo),min(b if b is not None else hi,hi)
        if x<=y:spans.append((x,y))
    if not dates:return Availability("unknown",evidence)
    earliest=min(a for a,b in dates).isoformat()
    latest=None if any(b is None for a,b in dates) else max(b for a,b in dates).isoformat()
    if not spans:return Availability("outside",evidence,earliest,latest)
    merged=[]
    for a,b in sorted(spans):
        if merged and (a-merged[-1][1]).days<=1:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    full=len(merged)==1 and merged[0]==(lo,hi)
    return Availability("overlap" if full else "partial",evidence,earliest,latest)

def dwd_availability(adapter,station,rows,first,last):
    from .dwd_provider import FIXED
    from .dwd_universal_ui import _resolve_dates
    start,stop=_resolve_dates(station.collection,first,last)
    last=(stop-pd.Timedelta(days=1)).date()
    groups={}
    fixed=station.collection.resolution in FIXED
    for archive in adapter._archives(station):
        group=archive.product
        groups.setdefault(group,[]).append((archive.start,archive.end))
    return {r.code:windows_status(groups.get(r.code.split(":",1)[0] if fixed or ":" in r.code else "kl",()),start.date(),last,"archive") for r in rows}

def swiss_availability(rows,windows,first,last):
    return {r.code:windows_status(windows.get(r.code,()),first,last,"inventory") for r in rows}

def at_availability(rows,coverage):
    from .provider_contract import Evidence
    known={c.variable_id:c for c in coverage if c.variable_id is not None}
    return {r.code:Availability("station","station") if r.code in known and known[r.code].evidence==Evidence.STATION else Availability("unknown","resource") for r in rows}

TEXT={
"en":("Hide parameters outside the selected period","Availability is based on source metadata, not verified observations. Unknown availability remains selectable.","Dataset support; station availability unknown","Station support; period unknown","Envelope covers requested dates","Envelope partially overlaps","Outside source envelope","Resource metadata","Station metadata","Archive product","Parameter inventory"),
"de":("Parameter außerhalb des Zeitraums ausblenden","Verfügbarkeit basiert auf Metadaten, nicht auf geprüften Messwerten. Unbekannte Verfügbarkeit bleibt auswählbar.","Datensatz unterstützt; Station unbekannt","Station unterstützt; Zeitraum unbekannt","Quellzeitraum deckt Auswahl ab","Quellzeitraum überschneidet sich teilweise","Außerhalb des Quellzeitraums","Datensatzmetadaten","Stationsmetadaten","Archivprodukt","Parameterinventar"),
"es":("Ocultar parámetros fuera del período","Disponibilidad según metadatos, no observaciones verificadas. Se pueden seleccionar parámetros de disponibilidad desconocida.","Admitido por el conjunto; estación desconocida","Admitido por la estación; período desconocido","Intervalo fuente cubre las fechas","Solapamiento parcial","Fuera del intervalo fuente","Metadatos del conjunto","Metadatos de estación","Producto de archivo","Inventario de parámetros"),
"ru":("Скрыть величины вне выбранного периода","Доступность по метаданным, не по проверенным наблюдениям. Неизвестная доступность не препятствует выбору.","Поддерживается датасетом; наличие на станции неизвестно","Поддерживается станцией; период неизвестен","Интервал источника покрывает запрос","Частичное пересечение интервалов","Вне интервала источника","Метаданные датасета","Метаданные станции","Архивный продукт","Инвентаризация параметров")}
def availability_label(value,locale):
    t=TEXT.get(locale,TEXT["en"])
    status=dict(zip(("unknown","station","overlap","partial","outside"),t[2:7]))[value.status]
    evidence=dict(zip(("resource","station","archive","inventory"),t[7:11]))[value.evidence]
    span="" if not value.first else " · "+value.first+" – "+(value.last or "…")
    return status+" · "+evidence+span

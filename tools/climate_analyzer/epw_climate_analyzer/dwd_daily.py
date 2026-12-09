"""Daily DWD product registry and native date-label archive reader.

Official v24.3 PDFs for EB, RR, ST and Wa; weather field descriptions
corroborated by Wetterdienst's DWD daily registry. Weather tokens are
not interpreted as event counts without a qualified code dictionary.
"""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from io import BytesIO,TextIOWrapper
from pathlib import PurePosixPath
from urllib.parse import urlsplit
from zipfile import ZipFile
import csv,re
import pandas as pd
import requests
from . import dwd_calendar as kl

@dataclass(frozen=True)
class Field:
    quantity:str
    unit:str
    target:str
    statistic:str
    group:str
    names:tuple
    quality_group:str|None
    factor:float=1.

T="Temperature";R="Solar and Radiation";S="Sky and Daylight";P="Precipitation and Snow"
FIELDS={}
def add(p,c,q,u,stat,group,names,qc,target=None,factor=1.):
    FIELDS.setdefault(p,{})[c]=Field(q,u,target or u,stat,group,tuple(names),qc,factor)
for d in (2,5,10,20,50):
    add("soil_temperature",f"V_TE{d:03d}M",f"ground_temperature_0_{d:02d}m_c","°C","provider_reference_value",T,
        (f"Daily soil temperature at {d} cm",f"Tägliche Bodentemperatur in {d} cm",f"Temperatura diaria del suelo a {d} cm",f"Суточная температура грунта на глубине {d} см"),"QN_2")
for c,q,n in (
    ("ATMO_STRAHL","horizontal_infrared_radiation_intensity_wh_m2",("Downward longwave radiation","Langwellige Gegenstrahlung","Radiación de onda larga descendente","Нисходящее длинноволновое излучение")),
    ("FD_STRAHL","diffuse_horizontal_radiation_wh_m2",("Diffuse solar radiation","Diffuse Solarstrahlung","Radiación solar difusa","Рассеянная солнечная радиация")),
    ("FG_STRAHL","global_horizontal_radiation_wh_m2",("Global solar radiation","Globalstrahlung","Radiación solar global","Суммарная солнечная радиация"))):
    add("solar",c,q,"J/cm²","sum",R,n,"QN_592","Wh/m²",10000/3600)
add("solar","SD_STRAHL","dwd_daily_solar_sunshine_duration_s","h","sum",S,("Sunshine duration (ST)","Sonnenscheindauer (ST)","Duración de insolación (ST)","Продолжительность солнечного сияния (ST)"),"QN_592","s",3600)
add("more_precip","RS","dwd_daily_rr_precipitation_depth_mm","mm","sum",P,("Daily precipitation (RR)","Tagesniederschlag (RR)","Precipitación diaria (RR)","Суточные осадки (RR)"),"QN_6")
add("more_precip","RSF","dwd_daily_rr_precipitation_form","code","category",P,("Precipitation form (RR)","Niederschlagsform (RR)","Forma de precipitación (RR)","Форма осадков (RR)"),"QN_6")
add("more_precip","SH_TAG","dwd_daily_rr_snow_depth_cm","cm","provider_reference_value",P,("Snow pack depth (RR)","Schneehöhe (RR)","Espesor de nieve (RR)","Высота снежного покрова (RR)"),"QN_6")
add("more_precip","NSH_TAG","fresh_snow_depth_cm","cm","provider_reference_value",P,("Fresh snow depth","Neuschneehöhe","Espesor de nieve fresca","Высота свежего снега"),"QN_6")
for c,q,u,n in (
    ("ASH_6","snow_sample_depth_cm","cm",("Sampled snow depth","Ausgestochene Schneehöhe","Espesor de nieve muestreada","Высота отобранного образца снега")),
    ("SH_TAG","dwd_daily_wa_snow_depth_cm","cm",("Snow pack depth (Wa)","Schneehöhe (Wa)","Espesor de nieve (Wa)","Высота снежного покрова (Wa)")),
    ("WASH_6","snow_water_equivalent_mm","mm",("Total snow pack water equivalent","Wasseräquivalent der Gesamtschneehöhe","Equivalente en agua del manto nivoso","Водный эквивалент снежного покрова")),
    ("WAAS_6","snow_sample_water_equivalent_mm","mm",("Sampled snow water equivalent","Wasseräquivalent der ausgestochenen Schneehöhe","Equivalente en agua de la muestra","Водный эквивалент образца снега"))):
    add("water_equiv",c,q,u,"provider_reference_value",P,n,"QN_6")
EVENTS={
"NEBEL":("Fog","Nebel","Niebla","Туман"),
"GEWITTER":("Thunderstorm","Gewitter","Tormenta eléctrica","Гроза"),
"STURM_6":("Wind event ≥6 Bft","Windereignis ≥6 Bft","Viento ≥6 Bft","Ветер ≥6 баллов Бофорта"),
"STURM_8":("Wind event ≥8 Bft","Windereignis ≥8 Bft","Viento ≥8 Bft","Ветер ≥8 баллов Бофорта"),
"TAU":("Dew","Tau","Rocío","Роса"),
"GLATTEIS":("Glaze ice","Glatteis","Hielo","Гололёд"),
"REIF":("Hoar frost","Reif","Escarcha","Иней"),
"GRAUPEL":("Graupel","Graupel","Granizo blando","Снежная крупа"),
"HAGEL":("Hail","Hagel","Granizo","Град")}
for p,codes,prefix in (("weather_phenomena",EVENTS,""),("more_weather_phenomena",("GRAUPEL","HAGEL","NEBEL","GEWITTER"),"RR_")):
    for c in codes:
        add(p,prefix+c,"dwd_daily_"+prefix.lower()+"event_"+c.lower(),"code","category",P,
            tuple(s+(" (RR)" if prefix else "") for s in EVENTS[c]),None)
PRODUCTS=("kl","soil_temperature","solar","more_precip","water_equiv","weather_phenomena","more_weather_phenomena")
BY_QUANTITY={f.quantity:f for fs in FIELDS.values() for f in fs.values()}
def spec(code):
    p,c=code.split(":",1)
    return FIELDS[p][c]
def variable_id(p,c):return c if p=="kl" else p+":"+c
def product_for(code):return code.split(":",1)[0] if ":" in code else "kl"
def qgroup(p,qn):return qn if p=="kl" else p+":"+qn
def field_qgroup(p,f):return qgroup(p,f.quality_group) if f.quality_group else p+":QN*" 
BASE=kl.BASE+"daily/"
PREFIX={"kl":"tageswerte_KL","soil_temperature":"tageswerte_EB","more_precip":"tageswerte_RR","water_equiv":"tageswerte_Wa","weather_phenomena":"wetter_tageswerte","more_weather_phenomena":"wetter_tageswerte_RR","solar":"tageswerte_ST"}
STATION_FILE={"kl":"KL_Tageswerte_Beschreibung_Stationen.txt","soil_temperature":"EB_Tageswerte_Beschreibung_Stationen.txt","more_precip":"RR_Tageswerte_Beschreibung_Stationen.txt","water_equiv":"Wa_Tageswerte_Beschreibung_Stationen.txt","weather_phenomena":"wetter_tageswerte_Beschreibung_Stationen.txt","more_weather_phenomena":"rr_wetter_tageswerte_Beschreibung_Stationen.txt","solar":"ST_Tageswerte_Beschreibung_Stationen.txt"}
def directory(p):return BASE+p+("/" if p=="solar" else "/historical/")
def station_url(p):
    # The historical daily weather directory has no station list; use the
    # official recent directory's metadata only, never its observations.
    return (BASE+p+"/recent/" if p=="weather_phenomena" else directory(p))+STATION_FILE[p]
def get(url):
    u=urlsplit(url)
    allowed=False
    for p in PRODUCTS:
        if url in (directory(p),station_url(p)):allowed=True;break
        prefix=directory(p)
        if url.startswith(prefix):
            name=url[len(prefix):]
            suffix=r"_[0-9]{5}_row\.zip" if p=="solar" else r"_[0-9]{5}_[0-9]{8}_[0-9]{8}_hist\.zip"
            if re.fullmatch(re.escape(PREFIX[p])+suffix,name):allowed=True;break
    if not allowed or u.scheme!="https" or u.netloc!="opendata.dwd.de" or u.query or u.fragment:
        raise ValueError("Invalid official daily product URL")
    from .source_acquisition import source_bytes,collect_chunks
    def download():
        with requests.get(url,timeout=(10,90),stream=True,allow_redirects=False) as response:
            if response.status_code!=200:raise ValueError("DWD daily HTTP "+str(response.status_code))
            return collect_chunks(response.iter_content(65536),kl.MAX_ZIP,error="Daily download exceeds budget")
    return source_bytes("dwd",url,None,kl.MAX_ZIP,download)


def parse_index(p,html,metadata):
    parser=kl.Links();parser.feed(html)
    suffix=r"_([0-9]{5})_row\.zip" if p=="solar" else r"_([0-9]{5})_([0-9]{8})_([0-9]{8})_hist\.zip"
    pattern=re.compile(re.escape(PREFIX[p])+suffix)
    by_id=metadata.set_index("station_id")
    out={}
    for href in parser.links:
        m=pattern.fullmatch(href)
        if not m:continue
        sid=m[1]
        if sid not in by_id.index:continue
        if p=="solar":
            r=by_id.loc[sid];a,b=kl.parse_date(r.metadata_start),kl.parse_date(r.metadata_end)
        else:a,b=kl.parse_date(m[2]),kl.parse_date(m[3])
        if b<a:raise ValueError("Reversed daily archive")
        url=directory(p)+href
        out[url]=kl.Archive("daily",sid,a,b,url,p)
    if not out:raise ValueError("No matching daily station archives: "+p)
    return tuple(sorted(out.values(),key=lambda x:(x.station_id,x.start,x.end)))
def fetch_catalogue(getter=get):
    from .dwd import parse_station_metadata
    frames=[];archives=[]
    for p in PRODUCTS:
        md=parse_station_metadata(getter(station_url(p)))
        files=parse_index(p,getter(directory(p)).decode("utf-8"),md)
        frames.append(md.loc[md.station_id.isin({a.station_id for a in files})])
        archives.extend(files)
    rows=pd.concat(frames,ignore_index=True).sort_values("metadata_end").drop_duplicates("station_id",keep="last").copy()
    by_id={}
    for a in archives:by_id.setdefault(a.station_id,[]).append(a)
    rows["valid_from"]=rows.station_id.map(lambda k:min(a.start for a in by_id[k]).isoformat())
    rows["valid_to"]=rows.station_id.map(lambda k:max(a.end for a in by_id[k]).isoformat())
    rows["has_global_radiation"]=rows.station_id.map(lambda k:any(a.product=="solar" for a in by_id[k]))
    rows["has_sunshine"]=rows.station_id.map(lambda k:any(a.product in ("solar","kl") for a in by_id[k]))
    rows["station_type"]="DWD CDC daily";rows["is_active"]=None
    return rows.reset_index(drop=True),tuple(archives)

def read_archive(a,payload,selected,start,stop):
    if a.product=="kl":return kl.read_archive(a,payload,selected,start,stop)
    if a.resolution!="daily":raise ValueError("Wrong daily resolution")
    kl.period_count("daily",start,stop)
    selected=tuple(selected);specs=FIELDS[a.product]
    if not selected or len(set(selected))!=len(selected) or not set(selected)<=specs.keys():raise ValueError("Unknown daily field")
    if len(payload)>kl.MAX_ZIP:raise ValueError("Oversized daily ZIP")
    rows={}
    with ZipFile(BytesIO(payload)) as z:
        # Weather products have alternative member names. Match exactly one
        # bounded tabular member by required station/date/selected columns.
        candidates=[]
        for m in z.infolist():
            name=PurePosixPath(m.filename).name.lower()
            if not name.endswith((".txt",".csv")) or name.startswith(("metadaten","beschreibung","hinweis","liesmich")):continue
            if m.file_size>kl.MAX_TEXT:raise ValueError("Oversized daily member")
            with z.open(m) as f:
                header=[x.strip().upper() for x in next(csv.reader([f.readline(65536).decode("latin-1")],delimiter=";"),[])]
            if {"STATIONS_ID","MESS_DATUM",*selected}<=set(header):candidates.append((m,header))
        if len(candidates)!=1:raise ValueError("Required daily columns missing or ambiguous product member")
        m,header=candidates[0]
        if len(set(header))!=len(header):raise ValueError("Duplicate daily columns")
        qn=tuple(h for h in header if re.fullmatch(r"QN(?:_[0-9]+)?",h))
        with z.open(m) as member,TextIOWrapper(member,encoding="latin-1",newline="") as stream:
            reader=csv.reader(stream,delimiter=";");next(reader)
            for vals in reader:
                if not vals or all(not v.strip() for v in vals):continue
                if len(vals)!=len(header):raise ValueError("Malformed daily row width")
                raw=dict(zip(header,(v.strip() for v in vals)))
                sid=raw["STATIONS_ID"]
                if not re.fullmatch(r"[0-9]{1,5}",sid) or sid.zfill(5)!=a.station_id:raise ValueError("Daily station identity mismatch")
                label=kl.parse_date(raw["MESS_DATUM"])
                if not a.start<=label<=a.end:raise ValueError("Daily record outside archive envelope")
                if not start<=label<stop:continue
                if label in rows:raise ValueError("Duplicate daily calendar label")
                row={}
                for c in selected:
                    v=raw[c]
                    row[c]=(None if v in ("","-999","-999.0") else v) if specs[c].statistic=="category" else kl._number(v)
                row.update({q:kl._number(raw[q]) for q in qn})
                row.update(MESS_DATUM=raw["MESS_DATUM"],_declared_complete_label_period=True)
                rows[label]=row
        receipt={"url":a.url,"sha256":sha256(payload).hexdigest(),"product_member":m.filename,"product":a.product,
                 "header":header,"quality_columns":qn,"metadata_members":tuple(x.filename for x in z.infolist() if x!=m)}
    return rows,receipt

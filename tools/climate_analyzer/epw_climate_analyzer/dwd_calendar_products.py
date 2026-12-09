"""R2.42E: native historical monthly and annual DWD station products.

Product identity, native dates, report-level QC and archive evidence remain
separate. Index counts are days, not event codes or hourly reconstructions.
"""
from datetime import timedelta
from io import BytesIO, TextIOWrapper
from hashlib import sha256
from pathlib import PurePosixPath
from zipfile import ZipFile
from urllib.parse import urlsplit
import csv
import re
import pandas as pd
import requests

from . import dwd_calendar as kl
from .dwd_daily import Field, EVENTS, variable_id, product_for, qgroup

PRODUCTS = ("kl", "climate_indices", "precipitation_indices", "more_precip", "weather_phenomena")
PATHS = {"kl":"kl", "climate_indices":"climate_indices/kl",
         "precipitation_indices":"climate_indices/precip",
         "more_precip":"more_precip", "weather_phenomena":"weather_phenomena"}
RESOLUTIONS = ("monthly", "annual")
FIELDS = {}
for res, pre in (("monthly", "MO"), ("annual", "JA")):
    fs = FIELDS[res] = {}
    def add(p, suffix, quantity, unit, stat, names, qc, group="Precipitation and Snow", absolute=False):
        code = suffix if absolute else pre+"_"+suffix
        fs.setdefault(p,{})[code] = Field(quantity,unit,unit,stat,group,tuple(names),qc)
    for code, ident, names in (
        ("TROPENNAECHTE","tropical_nights",("Tropical nights","Tropennächte","Noches tropicales","Тропические ночи")),
        ("FROSTTAGE","frost_days",("Frost days","Frosttage","Días de helada","Дни с заморозками")),
        ("SOMMERTAGE","summer_days",("Summer days","Sommertage","Días de verano","Летние дни")),
        ("HEISSE_TAGE","hot_days",("Hot days","Heiße Tage","Días calurosos","Жаркие дни")),
        ("EISTAGE","ice_days",("Ice days","Eistage","Días de hielo","Морозные дни"))):
        add("climate_indices",code,"dwd_count_"+ident,"d","sum",names,"QN_4","Temperature")
    for threshold in ("0_1","1_0","2_5","5_0","10_0","20_0"):
        v=threshold.replace("_",".")
        add("precipitation_indices","RR_GE_"+threshold+"_MM","dwd_count_precip_ge_"+threshold+"_mm","d","sum",
            (f"Days with precipitation ≥ {v} mm",f"Tage mit Niederschlag ≥ {v} mm",
             f"Días con precipitación ≥ {v} mm",f"Дни с осадками ≥ {v} мм"),"QN_6")
    for threshold in ("1_0","5_0"):
        v=threshold.replace("_",".")
        add("precipitation_indices","SH_GE_"+threshold+"_CM","dwd_count_snow_ge_"+threshold+"_cm","d","sum",
            (f"Days with snow depth ≥ {v} cm",f"Tage mit Schneehöhe ≥ {v} cm",
             f"Días con nieve ≥ {v} cm",f"Дни со снегом ≥ {v} см"),"QN_6")
    add("more_precip","NSH","dwd_calendar_rr_fresh_snow_total_cm","cm","sum",
        ("Total fresh snow depth (RR)","Neuschneesumme (RR)","Suma de nieve nueva (RR)","Сумма высоты свежего снега (RR)"),"QN_6")
    add("more_precip","RR","dwd_calendar_rr_precipitation_total_mm","mm","sum",
        ("Total precipitation (RR)","Niederschlagssumme (RR)","Precipitación total (RR)","Суммарные осадки (RR)"),"QN_6")
    # Sum of daily pack heights is neither snowfall nor a snapshot of snow depth.
    add("more_precip","SH_S","dwd_calendar_rr_snow_depth_sum_cm","cm","sum",
        ("Sum of daily snow-pack depths (RR)","Summe täglicher Schneehöhen (RR)",
         "Suma de espesores diarios del manto nivoso (RR)","Сумма суточных высот снежного покрова (RR)"),"QN_6")
    add("more_precip","MX_RS" if res=="monthly" else "JA_MX_RS","dwd_calendar_rr_precipitation_max_mm","mm","max",
        ("Maximum daily precipitation (RR)","Maximaler Tagesniederschlag (RR)",
         "Precipitación diaria máxima (RR)","Максимальные суточные осадки (RR)"),"QN_6",absolute=True)
    for code in ("STURM_6","STURM_8","GEWITTER","GLATTEIS","GRAUPEL","HAGEL","NEBEL","TAU"):
        n=EVENTS[code]
        add("weather_phenomena",code,"dwd_count_event_"+code.lower(),"d","sum",
            ("Days: "+n[0],"Tage: "+n[1],"Días: "+n[2],"Дни: "+n[3]),"QN_4")

BY_QUANTITY={f.quantity:f for products in FIELDS.values() for fs in products.values() for f in fs.values()}

def spec(res,code):
    p,c=code.split(":",1)
    return FIELDS[res][p][c]

def directory(res,p):
    if res not in RESOLUTIONS or p not in PRODUCTS:raise ValueError("Invalid calendar product")
    return kl.BASE+res+"/"+PATHS[p]+"/historical/"

def prefix(res,p):
    word=kl.NAMES[res][0]
    return "wetter_"+word if p=="weather_phenomena" else word+"_"+{
        "kl":"KL","climate_indices":"KLINDEX","precipitation_indices":"RRINDEX","more_precip":"RR"}[p]

def station_url(res,p):
    if p=="climate_indices":p="kl"
    if p=="precipitation_indices":p="more_precip"
    if p=="kl":return kl.station_list_url(res)
    if p=="more_precip":return directory(res,p)+"RR_"+kl.NAMES[res][1]+"_Beschreibung_Stationen.txt"
    if p=="weather_phenomena":
        return directory(res,p).replace("/historical/","/recent/")+prefix(res,p)+"_Beschreibung_Stationen.txt"
    raise ValueError("Unknown metadata source")

def pattern(res,p):
    return re.compile(re.escape(prefix(res,p))+r"_([0-9]{5})_([0-9]{8})_([0-9]{8})_hist\.zip")

def get(url):
    u=urlsplit(url)
    allowed=any(url in (directory(r,p),station_url(r,p)) or
        (url.startswith(directory(r,p)) and pattern(r,p).fullmatch(url[len(directory(r,p)):]))
        for r in RESOLUTIONS for p in PRODUCTS)
    if not allowed or u.scheme!="https" or u.netloc!="opendata.dwd.de" or u.query or u.fragment:
        raise ValueError("Invalid official calendar product URL")
    from .source_acquisition import source_bytes,collect_chunks
    def download():
        with requests.get(url,timeout=(10,90),stream=True,allow_redirects=False) as response:
            if response.status_code!=200:raise ValueError("DWD calendar HTTP "+str(response.status_code))
            return collect_chunks(response.iter_content(65536),kl.MAX_ZIP,error="Calendar download exceeds budget")
    return source_bytes("dwd",url,None,kl.MAX_ZIP,download)


def parse_index(res,p,html,metadata):
    parser=kl.Links();parser.feed(html)
    ids=set(metadata.station_id.astype(str));out={}
    for href in parser.links:
        m=pattern(res,p).fullmatch(href)
        if not m:continue
        sid,a,b=m.groups()
        if sid not in ids:continue
        a,b=kl.parse_date(a),kl.parse_date(b)
        if b<a:raise ValueError("Reversed calendar archive")
        url=directory(res,p)+href
        out[url]=kl.Archive(res,sid,a,b,url,p)
    if not out:raise ValueError("No matching calendar station archives: "+p)
    return tuple(sorted(out.values(),key=lambda x:(x.station_id,x.start,x.end)))

def fetch_catalogue(res,getter=get):
    from .dwd import parse_station_metadata
    frames=[];archives=[];metadata={}
    for p in PRODUCTS:
        url=station_url(res,p)
        if url not in metadata:metadata[url]=parse_station_metadata(getter(url))
        md=metadata[url]
        assets=parse_index(res,p,getter(directory(res,p)).decode("utf-8"),md)
        frames.append(md.loc[md.station_id.isin({a.station_id for a in assets})])
        archives.extend(assets)
    rows=pd.concat(frames,ignore_index=True).sort_values("metadata_end").drop_duplicates("station_id",keep="last").copy()
    by_id={}
    for a in archives:by_id.setdefault(a.station_id,[]).append(a)
    rows["valid_from"]=rows.station_id.map(lambda k:min(a.start for a in by_id[k]).isoformat())
    rows["valid_to"]=rows.station_id.map(lambda k:max(a.end for a in by_id[k]).isoformat())
    rows["has_global_radiation"]=None
    rows["has_sunshine"]=None
    rows["station_type"]="DWD CDC historical "+res
    rows["is_active"]=None
    return rows.reset_index(drop=True),tuple(archives)

def read_archive(a,payload,selected,start,stop):
    if a.resolution not in RESOLUTIONS:raise ValueError("Wrong calendar resolution")
    if a.product=="kl":return kl.read_archive(a,payload,selected,start,stop)
    kl.period_count(a.resolution,start,stop)
    selected=tuple(selected);specs=FIELDS[a.resolution][a.product]
    if not selected or len(set(selected))!=len(selected) or not set(selected)<=specs.keys():
        raise ValueError("Unknown calendar field")
    if len(payload)>kl.MAX_ZIP:raise ValueError("Oversized calendar ZIP")
    rows={};dates=("MESS_DATUM_BEGINN","MESS_DATUM_ENDE")
    with ZipFile(BytesIO(payload)) as z:
        candidates=[]
        for m in z.infolist():
            name=PurePosixPath(m.filename).name.lower()
            if not name.endswith((".txt",".csv")) or name.startswith(("metadaten","beschreibung","hinweis","liesmich")):continue
            if m.file_size>kl.MAX_TEXT:raise ValueError("Oversized calendar member")
            with z.open(m) as f:
                header=[x.strip().upper() for x in next(csv.reader([f.readline(65536).decode("latin-1")],delimiter=";"),[])]
            if {"STATIONS_ID",*dates,*selected}<=set(header):candidates.append((m,header))
        if len(candidates)!=1:raise ValueError("Required calendar columns missing or ambiguous product member")
        m,header=candidates[0]
        if len(set(header))!=len(header):raise ValueError("Duplicate calendar columns")
        qn=tuple(h for h in header if re.fullmatch(r"QN(?:_[0-9]+)?",h))
        with z.open(m) as member,TextIOWrapper(member,encoding="latin-1",newline="") as stream:
            reader=csv.reader(stream,delimiter=";");next(reader)
            for vals in reader:
                if not vals or all(not v.strip() for v in vals):continue
                if len(vals)!=len(header):raise ValueError("Malformed calendar row width")
                raw=dict(zip(header,(v.strip() for v in vals)))
                sid=raw["STATIONS_ID"]
                if not re.fullmatch(r"[0-9]{1,5}",sid) or sid.zfill(5)!=a.station_id:
                    raise ValueError("Calendar station identity mismatch")
                begin,end=map(kl.parse_date,(raw[dates[0]],raw[dates[1]]))
                label=kl.period_start(a.resolution,begin)
                if end<begin or end>=kl.next_period(a.resolution,label) or begin<a.start or end>a.end:
                    raise ValueError("Invalid declared calendar span")
                if not start<=label<stop:continue
                if label in rows:raise ValueError("Duplicate calendar label")
                row={c:kl._number(raw[c]) for c in (*selected,*qn)}
                for c in selected:
                    v=row[c]
                    if v is not None and specs[c].unit=="d" and (v<0 or v!=int(v) or v>(end-begin).days+1):
                        raise ValueError("Invalid published count of days: "+c)
                row.update({c:raw[c] for c in dates})
                row["_declared_complete_label_period"]=(begin==label and end==kl.next_period(a.resolution,label)-timedelta(days=1))
                rows[label]=row
        receipt={"url":a.url,"sha256":sha256(payload).hexdigest(),"product_member":m.filename,
                 "product":a.product,"header":header,"quality_columns":qn,
                 "metadata_members":tuple(x.filename for x in z.infolist() if x!=m)}
    return rows,receipt

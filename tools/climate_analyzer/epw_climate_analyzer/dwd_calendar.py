"""DWD native KL calendar archives. Date labels are not UTC measurement windows."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from io import BytesIO, TextIOWrapper
from math import isfinite
from zipfile import ZipFile
from hashlib import sha256
import csv
import re

BASE = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/"
MAX_ZIP = 32 * 1024 * 1024
MAX_TEXT = 128 * 1024 * 1024

# Official v24.3/24.03 daily/monthly specifications; annual field identity
# additionally supported by the official annual time-series index and Hamburg
# education portal's archived product example. Annual units remain unreviewed
# where not independently established. No automatic cross-resolution mapping.
@dataclass(frozen=True)
class Field:
    unit: str
    statistic: str
    description: str
    quality_group: str | None

DAILY = {
    "FX": Field("m/s","max","Peak wind gust","QN_3"),
    "FM": Field("m/s","mean","Mean wind velocity","QN_3"),
    "RSK": Field("mm","sum","Precipitation depth (not liquid-only)","QN_4"),
    "RSKF": Field("code","provider_defined","Precipitation form","QN_4"),
    "SDK": Field("h","sum","Sunshine duration","QN_4"),
    "SHK_TAG": Field("cm","provider_defined","Snow cover depth","QN_4"),
    "NM": Field("1/8","mean","Mean cloud cover","QN_4"),
    "VPM": Field("hPa","mean","Mean vapour pressure","QN_4"),
    "PM": Field("hPa","mean","Mean station pressure","QN_4"),
    "TMK": Field("°C","mean","Mean air temperature","QN_4"),
    "UPM": Field("%","mean","Mean relative humidity","QN_4"),
    "TXK": Field("°C","max","Maximum air temperature at 2 m","QN_4"),
    "TNK": Field("°C","min","Minimum air temperature at 2 m","QN_4"),
    "TGK": Field("°C","min","Minimum air temperature at 5 cm","QN_4"),
}
MONTHLY = {
    "MO_N": Field("1/8","mean","Mean cloud cover","QN_4"),
    "MO_TT": Field("°C","mean","Mean air temperature","QN_4"),
    "MO_TX": Field("°C","mean","Mean of daily temperature maxima","QN_4"),
    "MO_TN": Field("°C","mean","Mean of daily temperature minima","QN_4"),
    "MO_FK": Field("Bft","mean","Mean wind force on Beaufort scale","QN_4"),
    "MX_TX": Field("°C","max","Highest daily temperature maximum","QN_4"),
    "MX_FX": Field("m/s","max","Maximum daily wind speed","QN_4"),
    "MX_TN": Field("°C","min","Lowest daily temperature minimum","QN_4"),
    "MO_SD_S": Field("h","sum","Total sunshine duration","QN_4"),
    "MO_RR": Field("mm","sum","Total precipitation depth","QN_6"),
    "MX_RS": Field("mm","max","Largest daily precipitation depth","QN_6"),
}
ANNUAL = {
    "JA_N": Field("unreviewed","mean","Mean cloud cover",None),
    "JA_TT": Field("°C","mean","Mean air temperature",None),
    "JA_TX": Field("°C","mean","Mean of daily temperature maxima",None),
    "JA_TN": Field("°C","mean","Mean of daily temperature minima",None),
    "JA_FK": Field("unreviewed","mean","Mean wind force",None),
    "JA_MX_TX": Field("°C","max","Highest air temperature",None),
    "JA_MX_FX": Field("unreviewed","max","Peak wind gust",None),
    "JA_MX_TN": Field("°C","min","Lowest air temperature",None),
    "JA_SD_S": Field("unreviewed","sum","Total sunshine duration",None),
    "JA_RR": Field("unreviewed","sum","Total precipitation depth",None),
    "JA_MX_RS": Field("unreviewed","max","Maximum precipitation depth",None),
}
FIELDS = {"daily":DAILY,"monthly":MONTHLY,"annual":ANNUAL}
NAMES = {"daily":("tageswerte","Tageswerte"),
         "monthly":("monatswerte","Monatswerte"),
         "annual":("jahreswerte","Jahreswerte")}

@dataclass(frozen=True)
class Archive:
    resolution: str
    station_id: str
    start: date
    end: date
    url: str

def directory(resolution):
    if resolution not in NAMES:
        raise ValueError("Unsupported KL resolution")
    return BASE+resolution+"/kl/historical/"

def station_list_url(resolution):
    return directory(resolution)+"KL_"+NAMES[resolution][1]+"_Beschreibung_Stationen.txt"

def parse_date(value):
    if not re.fullmatch(r"[0-9]{8}", value):
        raise ValueError("Invalid native calendar date")
    return datetime.strptime(value,"%Y%m%d").date()

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            self.links.append(dict(attrs).get("href",""))

def parse_index(resolution,html):
    parser=Links()
    parser.feed(html)
    pattern=re.compile(NAMES[resolution][0]+r"_KL_([0-9]{5})_([0-9]{8})_([0-9]{8})_hist\.zip")
    out={}
    for href in parser.links:
        match=pattern.fullmatch(href)
        if not match:
            continue
        sid,a,b=match.groups()
        start,end=parse_date(a),parse_date(b)
        if end<start:
            raise ValueError("Reversed archive dates")
        url=directory(resolution)+href
        out[url]=Archive(resolution,sid,start,end,url)
    if not out:
        raise ValueError("No matching historical KL archives")
    return tuple(sorted(out.values(),key=lambda x:(x.station_id,x.start,x.end)))

def period_start(resolution,day):
    if resolution=="daily":
        return day
    if resolution=="monthly":
        return day.replace(day=1)
    if resolution=="annual":
        return day.replace(month=1,day=1)
    raise ValueError("Unsupported calendar resolution")

def next_period(resolution,day):
    if day!=period_start(resolution,day):
        raise ValueError("Unaligned calendar label")
    if resolution=="daily":
        return day+timedelta(days=1)
    if resolution=="monthly":
        return date(day.year+(day.month==12),day.month%12+1,1)
    return date(day.year+1,1,1)

def period_count(resolution,start,stop):
    if type(start) is not date or type(stop) is not date or start>=stop:
        raise ValueError("Nonempty date interval required")
    if start!=period_start(resolution,start) or stop!=period_start(resolution,stop):
        raise ValueError("Request must select complete calendar labels")
    if resolution=="daily":
        return (stop-start).days
    if resolution=="monthly":
        return (stop.year-start.year)*12+stop.month-start.month
    return stop.year-start.year

def _number(value):
    if value=="":
        return None
    n=float(value)
    if n==-999:
        return None
    if not isfinite(n):
        raise ValueError("Nonfinite native numeric value")
    return n

def read_archive(archive,payload,selected,start,stop):
    """Return records and archive receipt. Preserve declared dates and QN codes.

    UTC midnight is assigned later only as an index coordinate. A partial
    declared calendar span is retained and marked; it is not full-period proof.
    """
    resolution=archive.resolution
    period_count(resolution,start,stop)
    selected=tuple(selected)
    if not selected or len(set(selected))!=len(selected) or not set(selected)<=FIELDS[resolution].keys():
        raise ValueError("Unknown or duplicate native KL variable")
    if len(payload)>MAX_ZIP:
        raise ValueError("Oversized compressed KL archive")
    rows={}
    with ZipFile(BytesIO(payload)) as z:
        members=[m for m in z.infolist() if m.filename.lower().startswith("produkt_") and m.filename.lower().endswith(".txt")]
        if len(members)!=1 or members[0].file_size>MAX_TEXT:
            raise ValueError("Unexpected or oversized KL data member")
        receipt={"url":archive.url,"sha256":sha256(payload).hexdigest(),
                 "product_member":members[0].filename,
                 "metadata_members":tuple(m.filename for m in z.infolist() if m!=members[0])}
        with z.open(members[0]) as member, TextIOWrapper(member,encoding="latin-1",newline="") as stream:
            reader=csv.reader(stream,delimiter=";")
            header=[v.strip() for v in next(reader)]
            if len(set(header))!=len(header):
                raise ValueError("Duplicate KL column")
            dates=("MESS_DATUM",) if resolution=="daily" else ("MESS_DATUM_BEGINN","MESS_DATUM_ENDE")
            required={"STATIONS_ID",*dates,*selected}
            if not required<=set(header):
                raise ValueError("Required native KL columns missing")
            qn=tuple(h for h in header if re.fullmatch(r"QN(?:_[0-9]+)?",h))
            receipt["quality_columns"]=qn
            for values in reader:
                if not values or all(not v.strip() for v in values):
                    continue
                if len(values)!=len(header):
                    raise ValueError("Malformed KL row width")
                raw=dict(zip(header,(v.strip() for v in values)))
                sid=raw["STATIONS_ID"]
                if not re.fullmatch(r"[0-9]{1,5}",sid) or sid.zfill(5)!=archive.station_id:
                    raise ValueError("KL archive station identity mismatch")
                begin=parse_date(raw[dates[0]])
                end=parse_date(raw[dates[-1]])
                label=period_start(resolution,begin)
                if end<begin or end>=next_period(resolution,label):
                    raise ValueError("Invalid declared calendar span")
                if begin<archive.start or end>archive.end:
                    raise ValueError("KL record outside archive date envelope")
                if not start<=label<stop:
                    continue
                if label in rows:
                    raise ValueError("Duplicate KL calendar label")
                row={k:_number(raw[k]) for k in (*selected,*qn)}
                row.update({name:raw[name] for name in dates})
                row["_declared_complete_label_period"]=(begin==label and end==next_period(resolution,label)-timedelta(days=1))
                rows[label]=row
    return rows,receipt

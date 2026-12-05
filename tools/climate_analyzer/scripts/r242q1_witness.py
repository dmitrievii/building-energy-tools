"""Bounded archive discovery; discovery is not qualification.

Find a raw nonmissing candidate in a requested official source column, then
the ordinary adapter, clock/identity checks and chart policy must confirm it.
No fabricated values or bypass of archive validation.
"""
from io import BytesIO
from zipfile import ZipFile
from datetime import timedelta
import csv
import math
from epw_climate_analyzer import dwd

def candidate_windows(archive,payload,codes):
    codes=set(codes);found={}
    with ZipFile(BytesIO(payload)) as z:
        members=[m for m in z.infolist() if m.filename.lower().startswith("produkt_") and m.filename.lower().endswith(".txt")]
        if len(members)!=1 or members[0].file_size>dwd.MAX_PRODUCT:
            raise ValueError("Unexpected or oversized product")
        from io import TextIOWrapper
        with z.open(members[0]) as raw,TextIOWrapper(raw,encoding="latin-1",newline="") as stream:
            reader=csv.reader(stream,delimiter=";")
            header=[x.strip().upper() for x in next(reader)]
            if len(set(header))!=len(header):raise ValueError("Duplicate archive header")
            positions={c:header.index(c) for c in codes if c in header}
            time_pos=header.index("MESS_DATUM")
            for row in reader:
                if len(row)!=len(header):continue
                for c,pos in positions.items():
                    if c in found:continue
                    try:v=float(row[pos].strip())
                    except ValueError:continue
                    if not math.isfinite(v) or v==-999:continue
                    from datetime import date
                    stamp=row[time_pos].strip()
                    try:day=date(int(stamp[:4]),int(stamp[4:6]),int(stamp[6:8]))
                    except ValueError:continue
                    if archive.start.date()<=day<=archive.end.date():found[c]=day
                if len(found)==len(positions):break
    return {c:(max(day-timedelta(days=1),archive.start.date()),
               min(day+timedelta(days=1),archive.end.date())) for c,day in found.items()}

def diverse_archives(archives,limit=24):
    """First archive per station, with modern and old periods interleaved."""
    ordered=sorted(archives,key=lambda a:(a.end,a.station_id),reverse=True)
    by={}
    for a in ordered:by.setdefault(a.station_id,[]).append(a)
    stations=list(by)
    if len(stations)>limit:
        stations=[stations[round(i*(len(stations)-1)/(limit-1))] for i in range(limit)]
    result=[]
    for i in range(max((len(by[s]) for s in stations),default=0)):
        for s in stations:
            if i<len(by[s]):result.append(by[s][i])
            if len(result)>=limit:return result
    return result

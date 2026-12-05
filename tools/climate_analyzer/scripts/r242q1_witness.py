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

def candidate_windows(archive,payload,codes,*,diagnostics=None):
    """Discover candidates using the same clock admission as production.

    Never stop on the first raw value if its timestamp is not admitted.
    Count raw nonmissing and clock-admitted records separately. Metadata
    conflicts and unqualified historical times are still refused.
    """
    import pandas as pd
    from epw_climate_analyzer.dwd_time import read_time_spans,qualify_hourly_clock
    codes=set(codes);found={};minutes=getattr(archive,"minutes",10)
    detail={c:{"raw_nonmissing":0,"clock_admitted":0,"clock_refused":0} for c in codes}
    with ZipFile(BytesIO(payload)) as z:
        members=[m for m in z.infolist() if m.filename.lower().startswith("produkt_") and m.filename.lower().endswith(".txt")]
        if len(members)!=1 or members[0].file_size>dwd.MAX_PRODUCT:
            raise ValueError("Unexpected or oversized product")
        spans=read_time_spans(z,archive.station_id) if minutes==60 else ()
        from io import TextIOWrapper
        with z.open(members[0]) as raw,TextIOWrapper(raw,encoding="latin-1",newline="") as stream:
            reader=csv.reader(stream,delimiter=";")
            header=[x.strip().upper() for x in next(reader)]
            if len(set(header))!=len(header):raise ValueError("Duplicate archive header")
            positions={c:header.index(c) for c in codes if c in header}
            time_pos=header.index("MESS_DATUM")
            station_pos=header.index("STATIONS_ID")
            from itertools import islice
            import numpy as np
            while True:
                batch=list(islice(reader,8192))
                if not batch:break
                if any(len(row)!=len(header) for row in batch):
                    raise ValueError("Malformed archive data row")
                if any(row[station_pos].strip().zfill(5)!=archive.station_id for row in batch):
                    raise ValueError("DWD discovery station mismatch")
                stamps=pd.to_datetime(pd.Series([row[time_pos].strip() for row in batch]),
                    format="%Y%m%d%H" if minutes==60 else "%Y%m%d%H%M",utc=True,errors="raise")
                for c,pos in positions.items():
                    values=pd.to_numeric(pd.Series([row[pos].strip() for row in batch]),errors="coerce")
                    present=values.notna()&np.isfinite(values)&values.ne(-999)
                    detail[c]["raw_nonmissing"]+=int(present.sum())
                    if minutes==60:
                        labels,allowed,_=qualify_hourly_clock(stamps,c,spans,dwd.HOURLY_MIN_UTC)
                    else:
                        labels=stamps.where(stamps>=dwd.MIN_UTC,stamps-pd.Timedelta(hours=1))
                        allowed=pd.Series(True,index=stamps.index)
                    valid=present&allowed&labels.dt.minute.mod(minutes).eq(0)
                    detail[c]["clock_admitted"]+=int(valid.sum())
                    detail[c]["clock_refused"]+=int((present&~valid).sum())
                    if c in found or not valid.any():continue
                    for day in labels.loc[valid].dt.date:
                        if archive.start.date()<=day<=archive.end.date():
                            found[c]=day;break
                if set(found)==set(positions):break
    if diagnostics is not None:diagnostics.update(detail)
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

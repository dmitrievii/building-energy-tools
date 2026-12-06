"""Station/parameter reference-time metadata from DWD's own ZIP members.

A reference-time description is not necessarily the encoding of the stored
timestamp. In particular older MEZ wind labels may describe the observation
window rather than the stored clock. Do not shift these automatically.
"""
from dataclasses import dataclass
import re
from pathlib import PurePosixPath

import pandas as pd

@dataclass(frozen=True)
class TimeSpan:
    field: str
    start: pd.Timestamp
    end: pd.Timestamp
    reference: str
    explicit_stamp: bool
    source: str
    allowed_hours: tuple[int,...]=()

def _emd_soil_hours(field,description):
    """Exact eMD soil-origin metadata, never a generic MEZ inference.

    DWD's archived observation terms are 01/04/07/.../22 MEZ. The independent
    Wetterdienst clock audit (GH-3029; October 2026) confirms those stored
    labels for eMD soil records. Require the exact origin and term lists in
    the official archive before shifting by one fixed hour.
    """
    if not re.fullmatch(r"V_TE(?:002|005|010|020|050|100)",field):
        return ()
    t=" ".join(description.upper().split())
    if ("DATEN DER ERDBODENTEMPERATUR AUS DEM ARCHIV DES EMD" not in t
            or "SYNOPTISCHE HAUPTTERMINE" not in t):
        return ()
    if not re.search(r"01\s*,\s*07\s*,\s*13\s*,\s*19\s+MEZ",t):
        return ()
    if not re.search(r"01\s*,\s*04\s*,\s*07\s*,\s*10\s*,\s*13\s*,\s*16\s*,\s*19\s*,\s*22\s+MEZ",t):
        return ()
    return (1,4,7,10,13,16,19,22)

def read_time_spans(z, station_id):
    spans=[]
    for member in z.infolist():
        name=PurePosixPath(member.filename).name
        if not name.lower().startswith("metadaten_parameter") or not name.lower().endswith(".txt"):
            continue
        if member.file_size>2*1024*1024:
            raise ValueError("Oversized DWD parameter metadata")
        payload=z.read(member)
        try:
            content=payload.decode("utf-8-sig")
        except UnicodeDecodeError:
            content=payload.decode("latin-1")
        for line in content.splitlines():
            parts=[p.strip() for p in line.split(";")]
            if len(parts)<8 or not parts[0].isdigit():
                continue
            if parts[0].zfill(5)!=station_id:
                raise ValueError("DWD time metadata station identity mismatch")
            if not re.fullmatch(r"\d{8}",parts[1]) or not re.fullmatch(r"\d{8}",parts[2]):
                continue
            # Zusatz-Info is the final column. Description can mention a
            # different time basis of an ancillary daily measurement.
            remark=parts[-1]
            field=parts[4].upper()
            text=remark.upper()
            zones=set(re.findall(r"\b(?:UTC|MEZ|WOZ|MOZ|MESZ)\b",text))
            reference=next(iter(zones)) if len(zones)==1 else "UNKNOWN"
            explicit=bool(re.search(r"\b(?:ZEITSTEMPEL|TIMESTAMP)\b",text))
            # Documented eMD temperature archive clock, not a generic MEZ rule.
            if field in ("TT_TU","RF_TU") and re.search(r"MEZ\s*\(MD\)",text):
                explicit=True
            allowed_hours=()
            # eMD soil metadata put the source terms in the preceding column,
            # while Zusatz-Info merely says "Stundenwerte". Never extrapolate
            # this rule to other MEZ/MOZ historical measurement conventions.
            if reference=="UNKNOWN" and text.strip()=="STUNDENWERTE":
                allowed_hours=_emd_soil_hours(field,parts[-2])
                if allowed_hours:reference="MEZ";explicit=True
            try:
                begin=pd.to_datetime(parts[1],format="%Y%m%d",utc=True)
                end=pd.to_datetime(parts[2],format="%Y%m%d",utc=True)+pd.Timedelta(days=1)
            except ValueError:
                continue
            if end<=begin:
                continue
            spans.append(TimeSpan(field,begin,end,reference,explicit,name,allowed_hours))
    return tuple(spans)

def qualify_hourly_clock(stamps, field, spans, modern_min):
    """Return timestamp and eligibility per field; fail closed for old gaps.

    Modern unknown metadata retain the previous candidate UTC assumption.
    Explicit non-UTC reference metadata override that assumption.
    MEZ is shifted only for an explicit statement about encoded timestamps.
    WOZ/MOZ/MESZ are not converted to fabricated regular UTC hours.
    """
    admitted=stamps.ge(modern_min).copy()
    shifted=stamps.copy()
    matched=pd.Series(False,index=stamps.index)
    zone=pd.Series("modern_candidate_utc",index=stamps.index,dtype=object)
    zone.loc[~admitted]="unresolved"
    for span in (s for s in spans if s.field==field):
        hit=stamps.ge(span.start)&stamps.lt(span.end)
        overlap=matched&hit
        label=span.reference+("_timestamp" if span.explicit_stamp else "")+("_emd_soil" if span.allowed_hours else "")
        conflict=overlap&zone.ne(label)
        fresh=hit&~matched
        matched|=hit
        zone.loc[fresh]=label
        accepted=span.reference=="UTC" or (span.reference=="MEZ" and span.explicit_stamp)
        admitted.loc[fresh]=accepted if span.reference!="UNKNOWN" else stamps.loc[fresh].ge(modern_min)
        if span.reference=="MEZ" and span.explicit_stamp:
            if span.allowed_hours:
                eligible=stamps.dt.hour.isin(span.allowed_hours)&stamps.dt.minute.eq(0)
                bad=fresh&~eligible
                admitted.loc[bad]=False
                zone.loc[bad]="unqualified_emd_soil_term"
            shifted.loc[fresh]=stamps.loc[fresh]-pd.Timedelta(hours=1)
        admitted.loc[conflict]=False
        zone.loc[conflict]="conflict"
    return shifted,admitted,zone


def align_solar_reference(stamps):
    """Approximate nearest-hour labels, not a redistribution of interval energy.

    Half hours go to the following hour. Original minute labels and signed
    offsets must remain available. No assumption of exact UTC hour boundaries
    or uniform intra-hour irradiance is made. The caller must reject collisions.
    """
    aligned=(stamps+pd.Timedelta(minutes=30)).dt.floor("h")
    offsets=(stamps-aligned).dt.total_seconds()/60.0
    return aligned,offsets

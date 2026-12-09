"""Bounded exact native export: one canonical CSV, optionally deflated.

Every selected filtered source record is serialized in configured series order.
No presentation viewport or panel-page input. Keep a single bounded chunk,
spool output to disk, then admit the final Streamlit download buffer explicitly.
"""
from dataclasses import replace
from tempfile import TemporaryFile
from zipfile import ZipFile,ZIP_DEFLATED
import codecs
import pandas as pd
from . import universal_overlay as u
from .measured_memory import checkpoint,AdmissionError
from .meteogram_virtual import native_specs

MIB=1024**2
CHUNK_ROWS=32768
MAX_CSV_BYTES=256*MIB
MAX_ZIP_BYTES=128*MIB
MAX_UNCOMPRESSED_BYTES=2*1024*MIB

def iter_csv(specs,fields,*,chunk_rows=CHUNK_ROWS):
    if not native_specs(specs,fields) or not 1<=chunk_rows<=CHUNK_ROWS:
        raise ValueError("Invalid exact native export specification")
    # Canonical combined table uses a common datetime dtype for these native
    # sources. Refuse mixed timezones rather than change timestamp formatting.
    zones={str(fields[s.column[len(u.PREFIX):]].values.index.tz) for s in specs}
    if len(zones)!=1:raise ValueError("Mixed native timestamp zones require the original export route")
    first=True
    for spec in specs:
        f=fields[spec.column[len(u.PREFIX):]]
        for start in range(0,len(f.values),chunk_rows):
            v=f.values.iloc[start:start+chunk_rows]
            checkpoint("Exact native export chunk",16*MIB+len(v)*640)
            cropped=replace(f,values=v,bounds=None)
            table=u._native_table(cropped,spec,v.index[0],v.index[-1]+pd.Timedelta(nanoseconds=1)).set_index("timestamp")
            payload=table.to_csv(index=True,index_label="timestamp",header=first).encode("utf-8")
            if first:payload=codecs.BOM_UTF8+payload
            first=False
            yield payload
            del table,payload,cropped,v
    if first:raise ValueError("No source records to export")

def prepare(specs,fields,*,compressed):
    limit=MAX_ZIP_BYTES if compressed else MAX_CSV_BYTES
    total=0
    with TemporaryFile(mode="w+b") as spool:
        def write(target):
            nonlocal total
            for block in iter_csv(specs,fields):
                total+=len(block)
                if total>(MAX_UNCOMPRESSED_BYTES if compressed else limit):
                    raise AdmissionError("Exact export exceeds the bounded output size. Use ZIP or reduce the scientific filter.")
                target.write(block)
                if spool.tell()>limit:
                    raise AdmissionError("Exact export exceeds the bounded download size. Reduce the scientific filter.")
        if compressed:
            with ZipFile(spool,"w",compression=ZIP_DEFLATED,compresslevel=3,allowZip64=True) as archive:
                with archive.open("filtered_native.csv","w",force_zip64=True) as member:write(member)
        else:write(spool)
        size=spool.tell()
        if size>limit:raise AdmissionError("Exact export exceeds the bounded download size. Reduce the scientific filter.")
        # Streamlit still owns a byte buffer; do not pretend its download
        # widget is a direct streaming HTTP endpoint.
        checkpoint("Exact native export download buffer",16*MIB+size*3)
        spool.seek(0)
        data=spool.read()
        if len(data)!=size:raise IOError("Incomplete export spool")
        return data

def export_label(locale):
    return {"de":"Gefilterte Daten · ZIP (CSV)","es":"Datos filtrados · ZIP (CSV)","ru":"Отфильтрованные данные · ZIP (CSV)"}.get(locale,"Filtered data · ZIP (CSV)")

def export_note(locale):
    return {"de":"Der exakte CSV-/ZIP-Export enthält alle konfigurierten Reihen unabhängig von der sichtbaren Seite. ZIP reduziert den Downloadpuffer.",
        "es":"CSV y ZIP contienen todas las series configuradas, independientemente de los paneles visibles. ZIP reduce el tamaño de descarga.",
        "ru":"CSV и ZIP содержат все настроенные ряды независимо от видимых панелей. ZIP уменьшает размер загрузки."}.get(locale,"Exact CSV and ZIP contain every filtered record of all configured series, independent of the visible panels. ZIP reduces the download buffer.")

"""Bounded multi-panel publication and complete compressed native export."""
import argparse,io,json,gc,traceback
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile
import numpy as np
import pandas as pd
from epw_climate_analyzer import meteogram_virtual as v,native_export_stream as stream,universal_overlay as u,measured_memory as mem
from epw_climate_analyzer.chronological_lod import View
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer.measured_science import Field
from scripts.r247a_census import dates,labels,digest
from scripts.r247a_incidents import atomic_json
from scripts.r244b_performance_qualification import reading

def verify_archive(payload,specs,fields):
    """Independent CSV decoder, checks every source row and metadata."""
    rows=0;missing=0
    with ZipFile(io.BytesIO(payload)) as z:
        assert z.namelist()==["filtered_native.csv"]
        with z.open("filtered_native.csv") as f:
            for block in pd.read_csv(f,chunksize=32768,float_precision="round_trip",
                    dtype={"source_code":str,"series":str,"value":float}):
                pos=0
                while pos<len(block):
                    i,off=divmod(rows,len(fields["0"].values))
                    assert i<len(specs)
                    field=fields[str(i)]
                    n=min(len(block)-pos,len(field.values)-off)
                    piece=block.iloc[pos:pos+n]
                    expected=field.values.iloc[off:off+n]
                    np.testing.assert_array_equal(pd.to_datetime(piece.timestamp,utc=True).array.as_unit("ns").asi8,
                        expected.index.as_unit("ns").asi8)
                    np.testing.assert_array_equal(piece.value.to_numpy(),expected.to_numpy())
                    for col,val in (("source_code",field.code),("series",specs[i].label),("variable",field.quantity),
                        ("unit",field.unit),("resolution",field.resolution),("aggregation",field.statistic),
                        ("time_kind","reference_label"),("source_reference",field.reference)):
                        assert piece[col].eq(val).all(),col
                    missing+=int(piece.value.isna().sum());rows+=n;pos+=n
        assert rows==sum(len(f.values) for f in fields.values())
        return {"rows":rows,"missing":missing,"uncompressed_bytes":z.getinfo("filtered_native.csv").file_size,
                "timestamp_parity":"PASS","value_parity":"PASS","metadata_parity":"PASS"}

def main(a):
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    first,last=dates(a.years);idx=labels(first,last,a.resolution)
    report={"schema":1,"years":a.years,"resolution":a.resolution,"width":a.width,"rows":len(idx),
            "initial":reading(),"operations":[],"status":"RUNNING"}
    atomic_json(out/"report.json",report)
    assert report["initial"]["limit"]==1536*mem.MIB
    fields={};specs=[];base=pd.DataFrame(index=idx[:0])
    x=np.arange(len(idx),dtype=float)
    for i in range(a.width):
        y=np.round(np.sin(x*.037+i)*15,5);y[(i+1)*7::157]=np.nan
        y[173]=12345.+i;y[179]=-12345.-i
        f=Field(str(i),"dry_bulb_temperature_c","°C","mean",a.resolution,"native",pd.Series(y,index=idx))
        fields[str(i)]=f;specs.append(OverlaySeries(f"T{i}","native:"+str(i),"°C","Native"))
    del x,y
    original=[digest(f.values.to_frame()) for f in fields.values()]
    full=v.common_view(specs,fields)
    detail=View(idx[100],idx[100]+pd.Timedelta(days=7),400)
    baseline={"status":"RUNNING"};report["baseline"]=baseline
    fig=tables=payload=None
    try:
        with mem.operation("R247D original meteogram",16*mem.MIB):
            t=perf_counter();fig,tables=u.build(base,specs,fields,"Multi-panel meteogram")
            baseline["build_seconds"]=perf_counter()-t
            mem.chart_checkpoint(fig);t=perf_counter();payload=fig.to_json()
            baseline.update(status="PASS",serialized_bytes=len(payload.encode()),serialize_seconds=perf_counter()-t)
    except mem.AdmissionError as exc:baseline.update(status="SAFE_REFUSAL",reason=str(exc))
    finally:fig=tables=payload=None
    gc.collect()
    pages=(a.width+1)//2
    # Visit every page for overview and last-page detail. No unmounted panel
    # is constructed during a given operation, independently witnessed.
    original_panel=v.panel;calls=[]
    def witness(spec,field,view,ordinal,**kw):
        calls.append(ordinal);return original_panel(spec,field,view,ordinal,**kw)
    v.panel=witness
    try:
        for mode,view,numbers in (("overview",full,range(1,pages+1)),("detail",detail,[pages])):
            for number in numbers:
                page=v.Page(number,2,a.width)
                name=f"{mode}-{number}"
                item={"name":name,"status":"RUNNING","page":number,"mode":mode}
                report["operations"].append(item);calls.clear();t=perf_counter()
                with mem.operation("R247D page",16*mem.MIB):
                    pairs=list(v.iter_panels(specs,fields,view,page))
                    item["build_seconds"]=perf_counter()-t
                    assert calls==[i+1 for i in page.indices]
                    item["panel_ordinals"]=calls.copy();item["panels"]=[]
                    bytes_total=0
                    for i,fig in pairs:
                        meta=fig.layout.meta["r247d_panel"]
                        assert meta["status"]=="PASS" and meta["ordinal"]==i+1
                        assert meta["mode"]==("extrema" if mode=="overview" else "exact")
                        trace=fig.data[0];field=fields[str(i)]
                        for stamp,value in zip(trace.x,trace.y):
                            if stamp is None:assert value is None;continue
                            source=field.values.loc[pd.Timestamp(stamp)]
                            assert (pd.isna(source) and value is None) or value==source
                        if mode=="overview":
                            finite=[x for x in trace.y if x is not None]
                            assert min(finite)==field.values.min() and max(finite)==field.values.max()
                        else:
                            expected=field.values.loc[(field.values.index>=view.start)&(field.values.index<view.end)]
                            assert [pd.Timestamp(x) for x in trace.x if x is not None]==list(expected.index)
                        t=perf_counter();payload=fig.to_json();size=len(payload.encode());bytes_total+=size
                        item["panels"].append({**meta,"serialized_bytes":size,"serialize_seconds":perf_counter()-t})
                        # One representative first/last page figure per mode for
                        # isolated transport/render evidence. Actual 2-panel
                        # browser qualification is a separate fixture.
                        if number in (1,pages) and i==page.indices.start:
                            item.update(file=name+".json",trace_count=len(fig.data),serialized_bytes=size)
                            (out/item["file"]).write_text(payload,encoding="utf-8")
                        del payload
                    item.update(status="PASS",page_bytes=bytes_total)
                del pairs,fig,trace
                gc.collect();item["memory"]=reading();atomic_json(out/"report.json",report)
    finally:v.panel=original_panel
    try:
        with mem.operation("R247D explicit compressed exact export",16*mem.MIB):
            t=perf_counter();payload=stream.prepare(specs,fields,compressed=True)
            export={"status":"PASS","bytes":len(payload),"prepare_seconds":perf_counter()-t}
            mem.checkpoint("Independent exact export verification",32*mem.MIB+len(payload)*2)
            t=perf_counter();export.update(verify_archive(payload,specs,fields))
            export["verify_seconds"]=perf_counter()-t;del payload
            report["export"]=export
    except mem.AdmissionError as exc:report["export"]={"status":"SAFE_REFUSAL","reason":str(exc)}
    # Mandatory recovery of the earlier two-variable 10-minute refusal,
    # and full six-series hourly exports. Larger stress cases may refuse.
    if a.width<=6 and (a.resolution=="hourly" or a.width==2):
        assert report["export"]["status"]=="PASS",report["export"]
    assert original==[digest(f.values.to_frame()) for f in fields.values()]
    assert all(o["status"]=="PASS" and len(o["panels"])<=2 and o["page_bytes"]<1024**2 for o in report["operations"])
    report.update(status="PASS",source_identity="PASS",final=reading())
    atomic_json(out/"report.json",report);print("R247D "+json.dumps(report,default=str),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--years",type=int,required=True);p.add_argument("--resolution",required=True)
    p.add_argument("--width",type=int,required=True);p.add_argument("--out",required=True)
    main(p.parse_args())

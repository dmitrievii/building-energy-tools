"""Matched isolated Plotly benchmark, using the actual overlay builder."""
import argparse,json,os,gc
from pathlib import Path
from time import perf_counter
import numpy as np
import pandas as pd
from epw_climate_analyzer import universal_overlay as u,measured_memory as mem
from epw_climate_analyzer.chronological_lod import View,full_view
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer.measured_science import Field
from scripts.r247a_census import dates,labels,digest
from scripts.r247a_incidents import atomic_json
from scripts.r244b_performance_qualification import reading

def main(a):
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    first,last=dates(a.years);idx=labels(first,last,a.resolution)
    report={"schema":1,"years":a.years,"resolution":a.resolution,"width":a.width,"rows":len(idx),
            "initial":reading(),"operations":[],"status":"RUNNING"}
    atomic_json(out/"report.json",report)
    assert report["initial"]["limit"]==1536*mem.MIB
    fields={};specs=[];base=pd.DataFrame(index=idx[:0])
    for i in range(a.width):
        y=np.round(np.sin(np.arange(len(idx))*.037+i)*15,5)
        y[(i+1)*7::157]=np.nan;y[173]=12345.+i;y[179]=-12345.-i
        f=Field(str(i),"dry_bulb_temperature_c","°C","mean",a.resolution,"native",pd.Series(y,index=idx))
        fields[str(i)]=f;specs.append(OverlaySeries(f"T{i}","native:"+str(i),"°C","Native"))
    original=[digest(f.values.to_frame()) for f in fields.values()]
    os.environ["IGE_R247C_CHRONOLOGICAL_LOD"]="1"
    full=full_view(specs,fields)
    detail=View(idx[100],idx[100]+pd.Timedelta(days=7),400)
    def run(name,view):
        item={"name":name,"status":"RUNNING"}
        report["operations"].append(item)
        try:
            t=perf_counter()
            with mem.operation("R247C figure",16*mem.MIB):
                fig,tables=u.build(base,specs,fields,"Overlaid axes",viewport=view)
                item["build_seconds"]=perf_counter()-t
                t=perf_counter()
                mem.chart_checkpoint(fig)
                payload=fig.to_json()
                item["serialize_seconds"]=perf_counter()-t
                item["serialized_bytes"]=len(payload.encode())
                item["trace_count"]=len(fig.data)
                item["file"]=name+".json"
                (out/item["file"]).write_text(payload,encoding="utf-8")
                item["vertices"]=sum(len(t.y) for t in fig.data)
                if view is not None:
                    assert not tables
                    item["lod"]=[t.meta["r247c_lod"] for t in fig.data]
                    for s,t in zip(specs,fig.data):
                        field=fields[s.column[7:]]
                        for x,y in zip(t.x,t.y):
                            if x is None:assert y is None;continue
                            value=field.values.loc[pd.Timestamp(x)]
                            assert (pd.isna(value) and y is None) or value==y
                        if name=="overview":
                            finite=[y for y in t.y if y is not None]
                            assert min(finite)==field.values.min() and max(finite)==field.values.max()
                        else:
                            expected=field.values.loc[(field.values.index>=view.start)&(field.values.index<view.end)]
                            assert t.meta["r247c_lod"]["mode"]=="exact"
                            assert [pd.Timestamp(x) for x in t.x if x is not None]==list(expected.index)
                else:
                    item["export_digest"]=digest(u.export_table(tables))
                item["status"]="PASS"
        except mem.AdmissionError as exc:item.update(status="SAFE_REFUSAL",reason=str(exc))
        except Exception as exc:item.update(status="FAIL",error=repr(exc))
        finally:
            gc.collect();item["memory"]=reading();atomic_json(out/"report.json",report)
    # Baseline is only attempted under the existing memory guard.
    run("baseline",None);run("overview",full);run("detail",detail)
    # Explicit exact export parity, not a chart-build side effect.
    try:
        with mem.operation("R247C explicit exact export",16*mem.MIB):
            t=perf_counter()
            table=u.exact_native_export(specs,fields)
            report["exact_export"]={"status":"PASS","rows":len(table),"digest":digest(table),"seconds":perf_counter()-t}
            assert len(table)==len(idx)*len(fields)
    except mem.AdmissionError as exc:report["exact_export"]={"status":"SAFE_REFUSAL","reason":str(exc)}
    assert original==[digest(f.values.to_frame()) for f in fields.values()]
    report["source_identity"]="PASS"
    b,o,d=report["operations"]
    assert o["status"]==d["status"]=="PASS"
    if b["status"]=="PASS":
        assert report["exact_export"]["status"]=="PASS"
        assert b["export_digest"]==report["exact_export"]["digest"]
        assert o["serialized_bytes"]<b["serialized_bytes"]*.2
    assert all(x["status"] in ("PASS","SAFE_REFUSAL") for x in report["operations"])
    report["status"]="PASS";report["final"]=reading()
    atomic_json(out/"report.json",report)
    print("R247C "+json.dumps(report,default=str),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--years",type=int,required=True);p.add_argument("--resolution",required=True)
    p.add_argument("--width",type=int,required=True);p.add_argument("--out",required=True)
    main(p.parse_args())

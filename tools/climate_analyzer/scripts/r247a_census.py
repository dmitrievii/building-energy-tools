"""R2.47A qualification-only long-term climate workload census.
No production feature or numerical-policy change. Run one case per fresh
1536 MiB container. Distinguish safe refusal, incomplete source and failure.
"""
import argparse
from contextlib import contextmanager
from datetime import date
from pathlib import Path
import gc
import hashlib
import json
from time import perf_counter
import traceback
import numpy as np
import pandas as pd
from epw_climate_analyzer import measured_memory as mem
from epw_climate_analyzer import p66_memory
from epw_climate_analyzer import universal_overlay as overlay
from epw_climate_analyzer import measured_science as science
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export
from epw_climate_analyzer.timeseries import OverlaySeries
from epw_climate_analyzer.climate_model import CanonicalClimateDataset,ClimateLocation,ClimateTemporalMetadata,ClimateProvenance
from epw_climate_analyzer.scientific_cache import inventory
from scripts.r244b_performance_qualification import reading
from scripts.r243q_live_matrix import CODES,STATIONS
from scripts.r247a_incidents import AcquisitionJournal,exception_chain,atomic_json

RES={"10min":("10min",10),"hourly":("h",60),"daily":("D",1440),"monthly":("MS",43200),"annual":("YS",525600)}
YEARS=(1,10,25,47,100)
WIDTHS=(1,5,10,20,50)
END_47=date(2026,12,8)
QUANTITIES=(("dry_bulb_temperature_c","°C",11,12),("relative_humidity_pct","%",65,25),
    ("wind_speed_m_s","m/s",4,3),("atmospheric_station_pressure_pa","Pa",101325,1500),
    ("dew_point_temperature_c","°C",5,8))

def dates(years):
    return date(1980,1,1), END_47 if years==47 else date(1979+years,12,31)

def labels(first,last,res):
    return pd.date_range(first,pd.Timestamp(last)+pd.Timedelta(days=1),freq=RES[res][0],inclusive="left",tz="UTC")

def save(path,data):
    atomic_json(path,data)

@contextmanager
def stage(record,name):
    t=perf_counter(); before=reading()
    try:yield
    finally:
        record.setdefault("stages",[]).append({"name":name,"seconds":perf_counter()-t,"before":before,"after":reading()})

def digest(frame):
    h=hashlib.sha256()
    h.update(str(tuple(frame.columns)).encode())
    h.update(pd.util.hash_pandas_object(frame,index=True).to_numpy().tobytes())
    return h.hexdigest()

def synthetic(first,last,res,n):
    idx=labels(first,last,res)
    x=np.arange(len(idx),dtype=float)
    values={};fields={}
    for i in range(n):
        q,unit,center,amp=QUANTITIES[i] if i<len(QUANTITIES) else (f"synthetic_scalar_{i+1}","synthetic unit",float(i+10),5.)
        v=np.round(center+amp*np.sin(x/(23+i)*.13)+amp*.2*np.cos(x/(3+i)),2)
        if len(idx)>1:v[(i*7)%157::157]=np.nan
        values[q]=v
    frame=pd.DataFrame(values,index=idx)
    ds=CanonicalClimateDataset("synthetic:r247a","Synthetic R2.47A",frame,
        ClimateLocation(48.,16.,200.,"Fixture","AT","AUT","fixture"),
        ClimateTemporalMetadata(RES[res][1],"historical","UTC","unknown"),
        ClimateProvenance("Synthetic","R2.47A workload","fixture","Synthetic"))
    for i,(q,v) in enumerate(ds.data.items()):
        unit=QUANTITIES[i][1] if i<len(QUANTITIES) else "synthetic unit"
        fields[str(i)]=Field(str(i),q,unit,"provider_reference_value",res,"Synthetic reference labels",v)
    return ds,fields

def live_plan(provider,res,selector):
    # Use the same admitted catalogue and fixed station identities as R2.43Q.
    from epw_climate_analyzer import measured_startup as store
    from epw_climate_analyzer import measured_integration as at
    from epw_climate_analyzer import dwd_universal_ui as de
    from epw_climate_analyzer import meteoswiss_ui as ch
    from epw_climate_analyzer.provider_contract import StationKey
    from epw_climate_analyzer.measured_variable_table import at_rows,dwd_rows,swiss_rows
    seed=store.read_index(store.seed_path())
    key="meteoswiss:smn" if provider=="meteoswiss" else provider
    _,_,aa,dd,bundles,_=store.restore_selected(seed,key)
    sid=STATIONS[provider][0]
    pair=CODES[provider][res]
    if provider=="geosphere":
        collection=next(k for k in at.AT_KEYS if k.resolution.value==res)
        variables=at.at_variables(aa,StationKey(collection,sid))
        rows=at_rows(collection,variables,at.geo.parse_parameters(aa.metadata(collection)))
        fetch=lambda first,last,codes:at.load_at(aa,collection,sid,codes,first,last)
    elif provider=="dwd":
        collection=next(k for k in de.COLLECTIONS if k.resolution.value==res)
        variables={v.native_id:v for v in dd.variables(StationKey(collection,sid))}
        rows=dwd_rows(collection,variables)
        fetch=lambda first,last,codes:de.load_dataset(dd,collection,sid,codes,first,last)
    else:
        bundle=bundles[key];native="thdmy"[list(RES).index(res)]
        _,_,_,windows=ch.station_context(bundle,sid)
        variables=ch.variables_for(bundle,windows,native)
        rows=swiss_rows(bundle["network"],variables)
        fetch=lambda first,last,codes:ch.load_dataset(bundle,sid,native,first,last,codes)
    # The all-variable request includes all admitted native rows; categorical
    # variables are reported but not forced into numeric statistical charts.
    codes=list(dict.fromkeys([c for c in pair if c in variables]+[r.code for r in rows]))
    if not set(pair)<=set(codes):raise ValueError("Representative source pair absent from fixed station inventory")
    chosen=tuple(codes if selector=="all" else codes[:int(selector)])
    return seed["id"],sid,chosen,len(codes),fetch

def publish(fig,name,out,item):
    from plotly import io as pio
    mem.chart_checkpoint(fig)
    with stage(item,"serialize"):
        payload=pio.to_json(fig,validate=True)
    file=name+".json"
    (out/file).write_text(payload,encoding="utf-8")
    item.update(file=file,serialized_bytes=len(payload.encode("utf-8")),trace_count=len(fig.data),
        plot_points=sum(len(t.y) if t.y is not None else 0 for t in fig.data if hasattr(t,"y")))
    del payload

def memory_composition():
    value=p66_memory._memory_reading()
    if value is None:return {}
    try:
        stats=dict(line.split() for line in (value[2]/"memory.stat").read_text().splitlines())
        return {k:int(stats[k]) for k in ("anon","file","shmem","inactive_file","active_file","kernel","slab") if k in stats}
    except (OSError,ValueError):return {}

def run_operation(report,name,out,ds,state,fn,*,bound=None):
    item={"name":name,"status":"RUNNING","memory_composition_before":memory_composition()};report["operations"].append(item)
    t=perf_counter()
    try:
        lease=mem.analysis(ds,state) if bound is None else mem.bound_analysis(ds,state,**bound)
        with lease as admission_receipt:
            if bound is not None:item["bound_admission"]={**bound,**admission_receipt}
            fn(item)
        item["status"]="PASS"
    except mem.AdmissionError as exc:
        item.update(status="SAFE_REFUSAL",reason=str(exc))
    except Exception as exc:
        item.update(status="FAIL",error=repr(exc),traceback=traceback.format_exc())
    finally:
        gc.collect();p66_memory._trim_allocator()
        item.update(seconds=perf_counter()-t,after=reading(),memory_composition_after=memory_composition())
        save(out/"report.json",report)

def analyze(ds,fields,out,report):
    import os
    from epw_climate_analyzer import chronological_lod as lod,meteogram_virtual as virtual,native_export_stream as stream
    integrated=os.environ.get("IGE_R247Q_CENSUS")=="1"
    from epw_climate_analyzer import charts
    from epw_climate_analyzer.exporting import dataframe_to_csv_bytes
    from epw_climate_analyzer.historical import prepare_historical_analysis_frame
    from epw_climate_analyzer.chart_presentation import ChartPresentationSettings,apply_chart_presentation
    from epw_climate_analyzer.observed_plot_range import measured_plot_frame
    state={"active_canonical_climate":ds}
    numeric={k:f for k,f in fields.items() if f.statistic!="category" and f.values.count()>0}
    assert numeric,"No numeric observed fields"
    report["numeric_fields"]=len(numeric)
    report["coverage"]=[{"code":f.code,"quantity":f.quantity,"unit":f.unit,"records":len(f.values),
        "valid":int(f.values.count()),"first_valid":str(f.values.first_valid_index()),
        "last_valid":str(f.values.last_valid_index())} for f in fields.values()]
    before=digest(ds.data)
    key,field=next(iter(numeric.items()))
    def prep(item):
        if field.resolution in ("hourly","10min"):
            with stage(item,"historical_preparation"):
                prepared=prepare_historical_analysis_frame(ds)
            item["prepared_columns"]=len(prepared.columns)
        else:
            with stage(item,"native_projection"):
                prepared=project(field)
            item["prepared_columns"]=len(prepared.columns)
        item["cache"]=inventory(state)
    for repeat in ("cold","warm"):run_operation(report,"preparation-"+repeat,out,ds,state,prep)
    def single(item,kind):
        with stage(item,"native_projection"):
            frame=project(field)
        with stage(item,"filter"):
            frame=measured_plot_frame(frame,field.quantity)
        with stage(item,"figure"):
            q,title,unit=field.quantity,field.quantity,field.unit
            if kind=="histogram":fig=charts.histogram_chart(frame,q,title,unit,record_counts=True)
            elif kind=="box":fig=charts.monthly_box_chart(frame,q,title,unit)
            else:
                policy=admission(field,frame,lazy=True)
                period="Month" if field.resolution=="monthly" else "Day"
                matrix=policy.heatmap_matrix_for(frame,q,period,"Year","Mean")
                fig=charts.matrix_heatmap(matrix,title,"Calendar period","Year",unit)
            apply_chart_presentation(fig,ChartPresentationSettings())
        publish(fig,kind,out,item)
    for kind in (["histogram","box","heatmap-year"] if field.resolution in ("hourly","10min","daily") else ["histogram","heatmap-year"] if field.resolution=="monthly" else ["histogram"]):
        run_operation(report,kind,out,ds,state,lambda item,k=kind:single(item,k),
            bound={"kind":kind,"rows":len(field.values)} if integrated else None)
    def overlay_case(item,display,subset):
        specs=[OverlaySeries(f.code,"native:"+str(k),f.unit,"Native") for k,f in subset.items()]
        if integrated:
            if virtual.supports(specs,subset,display):
                view=virtual.common_view(specs,subset)
                # Record all pages, publish representative first page panel
                # through the original isolated browser harness.
                item["route"]="virtual-native-meteogram";item["pages"]=[]
                with stage(item,"overlay"):
                    for n in range(1,(len(specs)+1)//2+1):
                        page=virtual.Page(n,2,len(specs));panels=[]
                        for i,fig in virtual.iter_panels(specs,subset,view,page):
                            panels.append(dict(fig.layout.meta["r247d_panel"]))
                            if n==1 and i==0:publish(fig,item["name"],out,item)
                            del fig
                        item["pages"].append(panels)
                with stage(item,"csv"):
                    payload=stream.prepare(specs,subset,compressed=True)
                item["csv_bytes"]=len(payload);item["export_format"]="zip"
                item["export_rows"]=sum(len(f.values) for f in subset.values())
                return
            if lod.supports_overlay(specs,subset,display):
                item["route"]="progressive-native-overlay"
                with stage(item,"overlay"):
                    fig,_=overlay.build(pd.DataFrame(index=ds.data.index[:0]),specs,subset,display,viewport=lod.full_view(specs,subset))
                publish(fig,item["name"],out,item)
                del fig
                with stage(item,"csv"):
                    payload=stream.prepare(specs,subset,compressed=True)
                item["csv_bytes"]=len(payload);item["export_format"]="zip"
                item["export_rows"]=sum(len(f.values) for f in subset.values())
                return
        item["route"]="legacy-native-overlay"
        with stage(item,"overlay"):
            fig,tables=overlay.build(pd.DataFrame(index=ds.data.index[:0]),specs,subset,display)
        with stage(item,"exact_table_check"):
            for t,f in zip(tables,subset.values()):
                assert pd.DatetimeIndex(t.timestamp).equals(f.values.index)
                np.testing.assert_array_equal(t.value.to_numpy(dtype=float),f.values.to_numpy(dtype=float))
        publish(fig,item["name"],out,item)
        del fig
        with stage(item,"export_table"):
            table=overlay.export_table(tables)
        assert len(table)==sum(len(f.values) for f in subset.values())
        with stage(item,"csv"):
            mem.checkpoint("R247A CSV",16*mem.MIB+len(table)*(48+32*len(table.columns)))
            payload=dataframe_to_csv_bytes(table)
        item["csv_bytes"]=len(payload);item["export_rows"]=len(table)
    # Multi-panel tests every loaded numeric field; overlay admits at most two
    # distinct units by the canonical contract, so use first two unit families.
    units=list(dict.fromkeys(f.unit for f in numeric.values()))[:2]
    two={k:f for k,f in numeric.items() if f.unit in units}
    def bound_route(subset,display):
        if not integrated:return None
        specs=[OverlaySeries(f.code,"native:"+str(k),f.unit,"Native") for k,f in subset.items()]
        route=("virtual-native-meteogram" if virtual.supports(specs,subset,display) else
               "progressive-native-overlay" if lod.supports_overlay(specs,subset,display) else None)
        if route is None:return None
        return {"kind":route,"rows":max(len(f.values) for f in subset.values()),"fields":len(subset)}
    run_operation(report,"overlay",out,ds,state,lambda item:overlay_case(item,"Overlaid axes",two),
        bound=bound_route(two,"Overlaid axes"))
    run_operation(report,"meteogram",out,ds,state,lambda item:overlay_case(item,"Multi-panel meteogram",numeric),
        bound=bound_route(numeric,"Multi-panel meteogram"))
    def export_one(item):
        with stage(item,"projection"):frame=project(field)
        with stage(item,"csv"):payload=normalized_export(frame,field)
        item["csv_bytes"]=len(payload);item["export_rows"]=len(frame)
    run_operation(report,"native-export",out,ds,state,export_one,
        bound={"kind":"native-export","rows":len(field.values)} if integrated else None)
    assert digest(ds.data)==before,"Source mutated"
    assert state["active_canonical_climate"] is ds
    report["source_identity"]="PASS"

def run(args):
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    first,last=dates(args.years) if args.provider=="synthetic" or args.years!=1 else (date(2024,1,1),date(2024,12,31))
    n=mem.requested_rows(first,last,args.resolution)
    report={"schema":1,"provider":args.provider,"resolution":args.resolution,"years":args.years,
        "width":args.width,"requested":[str(first),str(last)],"requested_rows":n,
        "initial":reading(),"operations":[],"status":"RUNNING"}
    journal=AcquisitionJournal(out/"acquisition.jsonl")
    save(out/"report.json",report)
    try:
        assert report["initial"]["limit"]==1536*mem.MIB,"Real 1536 MiB cgroup required"
        if args.provider=="synthetic":
            with stage(report,"acquisition"):
                with mem.operation("Synthetic allocation",mem.request_bytes(n,int(args.width))):
                    ds,fields=synthetic(first,last,args.resolution,int(args.width))
            assert len(ds.data)==n
        else:
            with stage(report,"catalogue"):
                seed,sid,codes,available,fetch=live_plan(args.provider,args.resolution,args.width)
            report.update(seed=seed,station=sid,selected=list(codes),available=available)
            if args.width!="all" and len(codes)<int(args.width):
                report["selection_shortfall"]=int(args.width)-len(codes)
            report["request_estimated_bytes"]=mem.request_bytes(n,len(codes),provider=args.provider)
            save(out/"report.json",report)
            with stage(report,"live_acquisition"),journal.capture(args.provider):
                with mem.operation("Measured download",report["request_estimated_bytes"]):
                    journal.event("admitted")
                    from epw_climate_analyzer.source_acquisition import source_scope
                    with source_scope() as scope:
                        ds=fetch(first,last,codes)
                        journal.event("source_returned",rows=len(ds.data),columns=len(ds.data.columns))
                        mem.checkpoint("Measured dataset activation",mem.analysis_bytes(len(ds.data),len(ds.data.columns)))
                        journal.event("activation_admitted")
                        if scope is not None:report["source_transport"]=dict(scope["receipt"])
            report["memory_after_acquisition"]=memory_composition()
            with stage(report,"field_binding"):
                if args.provider=="meteoswiss":
                    # Match the production measured-operation admission boundary.
                    with mem.operation("MeteoSwiss field binding",mem.analysis_bytes(len(ds.data),len(ds.data.columns))):
                        fields,rejected=science.fields(ds)
                else:
                    fields,rejected=science.fields(ds)
            report["memory_after_binding"]=memory_composition()
            report["rejected_fields"]={str(k):str(v) for k,v in rejected.items()}
            missing=set(codes)-{f.code for f in fields.values() if f.values.count()>0}
            report["unavailable_selected_codes"]=sorted(missing)
            report["source_reference"]=ds.provenance.source_reference
        report.update(rows=len(ds.data),columns=len(ds.data.columns),observed=[str(ds.start),str(ds.end)],
            frame_bytes=int(ds.data.memory_usage(index=True,deep=True).sum()),coverage_ratio=len(ds.data)/n)
        report["source_digest"]=digest(ds.data)
        analyze(ds,fields,out,report)
        report["status"]="FAIL" if any(o["status"]=="FAIL" for o in report["operations"]) else "PARTIAL" if any(o["status"]=="SAFE_REFUSAL" for o in report["operations"]) or report.get("unavailable_selected_codes") or report.get("selection_shortfall") or (args.provider!="synthetic" and len(ds.data)<n) else "PASS"
    except mem.AdmissionError as exc:
        report.update(status="SAFE_REFUSAL",reason=str(exc))
    except Exception as exc:
        report.update(status="FAIL",error=repr(exc),exception_chain=exception_chain(exc),traceback=traceback.format_exc())
    finally:
        report["final"]=reading()
        report["acquisition_diagnostics"]=journal.summary()
        save(out/"report.json",report)
        print("R247A CASE "+json.dumps(report,default=str),flush=True)
    return report["status"]!="FAIL"

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--provider",choices=["synthetic",*CODES],required=True)
    p.add_argument("--resolution",choices=RES,required=True)
    p.add_argument("--years",type=int,choices=YEARS,required=True)
    p.add_argument("--width",required=True)
    p.add_argument("--out",required=True)
    raise SystemExit(0 if run(p.parse_args()) else 1)

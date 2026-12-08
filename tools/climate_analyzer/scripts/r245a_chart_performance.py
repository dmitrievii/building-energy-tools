"""R2.45A same-runner cold/warm statistical and payload benchmark.

Synthetic hourly temperature only; no provider download is timed. The
reference is the current small-series raw renderer (not a historical app
release). Browser transfer/rendering is measured separately by the JS harness.
"""
import argparse,json
from pathlib import Path
from time import perf_counter
import numpy as np
import pandas as pd
import plotly.io as pio
from plotly.offline import get_plotlyjs
from epw_climate_analyzer import charts,aggregations as agg,longterm_chart_kernels as kernels,measured_memory as m
from epw_climate_analyzer import p66_memory
from epw_climate_analyzer.climate_model import CanonicalClimateDataset,ClimateLocation,ClimateTemporalMetadata,ClimateProvenance
from epw_climate_analyzer.historical import prepare_historical_analysis_frame
from epw_climate_analyzer.scientific_cache import inventory
from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation
from epw_climate_analyzer.observed_plot_range import measured_plot_frame

Q="dry_bulb_temperature_c"
def clock(fn):
    start=perf_counter();value=fn();return value,perf_counter()-start

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--years",type=int,required=True)
    years=parser.parse_args().years
    out=Path("artifacts/r245a");out.mkdir(parents=True,exist_ok=True)
    # Reproduce the user's requested calendar interval exactly for 47 years.
    end="2026-12-09" if years==47 else f"{1980+years}-01-01"
    idx=pd.date_range("1980-01-01",end,freq="h",inclusive="left",tz="UTC")
    x=np.arange(len(idx),dtype=float)
    values=np.round(11+11*np.sin(x/(365.2425*24)*2*np.pi)+3*np.sin(x/24*2*np.pi),1)
    values[::157]=np.nan
    frame=pd.DataFrame({Q:values},index=idx)
    ds=CanonicalClimateDataset("synthetic:r245a","Synthetic hourly air temperature",frame,
        ClimateLocation(48.,16.,200.,"Fixture","AT","AUT","fixture"),
        ClimateTemporalMetadata(60,"historical","UTC","unknown"),
        ClimateProvenance("Synthetic","Chart workload","fixture","Synthetic"))
    state={"active_canonical_climate":ds}
    del x,values,frame
    reading=p66_memory._memory_reading()
    assert reading is not None and reading[1]==1536*m.MIB,"Real 1536 MiB cgroup required"
    evidence={"years":years,"rows":len(idx),"synthetic":True,"start":str(idx[0]),"end":str(idx[-1]),
              "memory_limit":reading[1],"operations":[]}
    from epw_climate_analyzer import duration_compression as duration
    threshold=kernels.MIN_ROWS
    duration_threshold=duration.MIN_ROWS
    cases={
        "heatmap-day":("Heat map",("day","Hour of day","Mean"),lambda df:charts.temporal_heatmap_chart(df,Q,"day","Hour of day","Mean","Temperature heat map","°C")),
        "heatmap-year":("Heat map",("day","Year","Mean"),lambda df:charts.temporal_heatmap_chart(df,Q,"day","Year","Mean","Temperature heat map","°C")),
        "duration":("Duration curve",("all",False,"hours"),lambda df:charts.duration_chart(df,Q,"Temperature duration curve","°C")),
        "histogram":("Histogram",("all",),lambda df:charts.histogram_chart(df,Q,"Temperature histogram","°C",bins=40)),
        "box":("Monthly boxplot",("all",),lambda df:charts.monthly_box_chart(df,Q,"Temperature monthly boxplot","°C")),
    }
    try:
        # Keep benchmark artifacts and checks distinct from production latency.
        for mode in ("raw","cold","warm"):
            kernels.MIN_ROWS=10**12 if mode=="raw" else threshold
            duration.MIN_ROWS=10**12 if mode=="raw" else duration_threshold
            for name,(kind,args,build) in cases.items():
                with m.analysis(ds,state):
                    full,prep=clock(lambda:prepare_historical_analysis_frame(ds,analysis_clock_mode="utc"))
                    filtered,filt=clock(lambda:measured_plot_frame(
                        agg.filter_by_months_and_hours(full,months=list(range(1,13)),hours=list(range(24))),Q))
                    fig,build_seconds=clock(lambda:build(filtered))
                    note,narrative=clock(lambda:generic_figure_interpretation(filtered,fig,kind,domain="Temperature",column=Q,args=args))
                    m.chart_checkpoint(fig)
                    payload,serialization=clock(lambda:pio.to_json(fig,validate=True))
                    assert note and len(fig.data)
                    path=f"{mode}-{name}.json"
                    (out/path).write_text(payload,encoding="utf-8")
                    trace=fig.data[0]
                    contract=(trace.meta or {}).get("r245b_duration",{}) if isinstance(trace.meta,dict) else {}
                    item=dict(mode=mode,chart=name,file=path,preparation_seconds=prep,
                        vertices=len(trace.y) if name=="duration" else None,
                        original_ranks=contract.get("count") if name=="duration" else None,
                        filtering_seconds=filt,figure_build_seconds=build_seconds,
                        interpretation_seconds=narrative,serialization_seconds=serialization,
                        serialized_bytes=len(payload.encode()),cache=inventory(state))
                    evidence["operations"].append(item)
                    print(json.dumps(item,default=str),flush=True)
                    del full,filtered,fig,payload
        by={(v["mode"],v["chart"]):v for v in evidence["operations"]}
        if len(idx)>=threshold:
            for name in ("histogram","box"):
                assert by["cold",name]["serialized_bytes"]<by["raw",name]["serialized_bytes"],name+" not compact"
            assert inventory(state).get("hits",0)>0,"No scientific cache reuse"
        if len(idx)>=duration_threshold:
            assert by["cold","duration"]["vertices"]<by["raw","duration"]["vertices"]*.5
            assert by["cold","duration"]["original_ranks"]==by["raw","duration"]["vertices"]
            assert by["cold","duration"]["serialized_bytes"]<by["raw","duration"]["serialized_bytes"]*.5
        evidence["status"]="PASS"
    except BaseException as exc:
        evidence.update(status="FAIL",error=repr(exc));raise
    finally:
        kernels.MIN_ROWS=threshold
        duration.MIN_ROWS=duration_threshold
        evidence["cache"]=inventory(state)
        (out/"server-timing.json").write_text(json.dumps(evidence,indent=2,default=str))
    (out/"plotly.min.js").write_text(get_plotlyjs(),encoding="utf-8")
    (out/"index.html").write_text('<!doctype html><meta charset="utf-8"><script src="plotly.min.js"></script><div id="chart" style="width:1200px;height:720px"></div>',encoding="utf-8")

if __name__=="__main__":main()

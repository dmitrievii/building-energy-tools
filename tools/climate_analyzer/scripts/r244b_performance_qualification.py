"""R2.44B: same R2.44A workload, with per-stage and cache receipts."""
import argparse
from datetime import date,timedelta
from pathlib import Path
import gc
import json
from time import perf_counter
import numpy as np
import pandas as pd
from epw_climate_analyzer import measured_memory as m
from epw_climate_analyzer import p66_memory
from epw_climate_analyzer.scientific_cache import inventory
from epw_climate_analyzer.byte_cache import clear_session_caches
from epw_climate_analyzer.climate_model import (
    CanonicalClimateDataset,ClimateLocation,ClimateTemporalMetadata,ClimateProvenance,
)
from epw_climate_analyzer.historical import prepare_historical_analysis_frame,clear_historical_hourly_cache
from epw_climate_analyzer.measured_science import Field
from epw_climate_analyzer import universal_overlay as u
from epw_climate_analyzer.timeseries import OverlaySeries

def reading():
    v=p66_memory._memory_reading()
    if v is None:return {}
    used,limit,root=v
    try:peak=int((root/"memory.peak").read_text())
    except (OSError,ValueError):peak=None
    return {"used":used,"limit":limit,"peak":peak}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--years",type=int,required=True)
    years=parser.parse_args().years
    start=date(1990,1,1);stop=date(1990+years,1,1)
    end=stop-timedelta(days=1)
    rows=m.requested_rows(start,end,"hourly")
    evidence={"years":years,"rows":rows,"synthetic":True,"initial":reading(),"operations":[]}
    assert evidence["initial"].get("limit")==1536*m.MIB,"Real enforced cgroup required"
    out=Path("artifacts/r244b");out.mkdir(parents=True,exist_ok=True)
    receipt=out/f"{years}-years.json"
    try:
        with m.operation("Synthetic source",m.request_bytes(rows,5)):
            idx=pd.date_range(start=str(start),end=str(stop),freq="h",inclusive="left",tz="UTC")
            x=np.arange(len(idx),dtype=float)
            frame=pd.DataFrame({"dry_bulb_temperature_c":10+8*np.sin(x/100),
                "dew_point_temperature_c":5+4*np.sin(x/100),
                "relative_humidity_pct":np.full(len(idx),70.),
                "wind_speed_m_s":np.full(len(idx),3.),
                "atmospheric_station_pressure_pa":np.full(len(idx),101325.)},index=idx)
            ds=CanonicalClimateDataset("synthetic:hourly","Synthetic memory fixture",frame,
                ClimateLocation(48.,16.,200.,"Fixture","AT","AUT","fixture"),
                ClimateTemporalMetadata(60,"historical","UTC","unknown"),
                ClimateProvenance("Synthetic","Memory qualification","fixture","Synthetic"))
            del x,frame
        assert len(ds.data)==rows
        state={"active_canonical_climate":ds,"_p6_report_items":["fixture"]}
        for n in (1,2,1):
            t=perf_counter(); before=reading()
            item={"series":n,"before":before}
            try:
                with m.analysis(ds,state):
                    stage=perf_counter()
                    prepared=prepare_historical_analysis_frame(ds)
                    item["preparation_seconds"]=perf_counter()-stage
                    item["cache_after_preparation"]=inventory(state)
                    cols=["dry_bulb_temperature_c","dew_point_temperature_c"][:n]
                    fields={str(i):Field(str(i),c,"°C","provider_reference_value","hourly",
                        "Synthetic reference labels",ds.data[c]) for i,c in enumerate(cols)}
                    specs=[OverlaySeries(str(i),"native:"+str(i),"°C","Native") for i in range(n)]
                    stage=perf_counter()
                    fig,tables=u.build(prepared,specs,fields,"Overlaid axes")
                    item["overlay_seconds"]=perf_counter()-stage
                    stage=perf_counter()
                    result=u.export_table(tables)
                    item["export_table_seconds"]=perf_counter()-stage
                    assert len(result)==rows*n
                    for i,c in enumerate(cols):
                        assert tables[i].timestamp.tolist()==ds.data.index.tolist()
                        np.testing.assert_array_equal(tables[i].value.to_numpy(),ds.data[c].to_numpy())
                    m.chart_checkpoint(fig)
                    stage=perf_counter()
                    payload=fig.to_json()
                    item["serialization_seconds"]=perf_counter()-stage
                    assert len(payload)>rows
                    item.update(status="PASS",records=len(result),serialized_bytes=len(payload),during=reading())
                    del payload,result,fig,tables,fields,specs,prepared
            except m.AdmissionError as exc:
                item.update(status="SAFE_REFUSAL",reason=str(exc),during=reading())
                if years<=37:raise
            finally:
                assert state["active_canonical_climate"] is ds
                assert state["_p6_report_items"]==["fixture"]
                gc.collect();p66_memory._trim_allocator()
                item.update(seconds=perf_counter()-t,after=reading())
                evidence["operations"].append(item)
        evidence["scientific_cache"]=inventory(state)
        if years<=37:
            assert evidence["scientific_cache"].get("hits",0)>=2,"Repeated exact preparation was not reused"
            assert evidence["scientific_cache"].get("builds")==1,"Unexpected repeated preparation"
        clear_session_caches(state)
        clear_historical_hourly_cache()
        try:
            with m.operation("Impossible request",1536*m.MIB,state=state):
                raise AssertionError("Over-budget request was admitted")
        except m.AdmissionError:
            evidence["over_budget_refusal"]="PASS"
        assert state["active_canonical_climate"] is ds
        evidence["status"]="PASS"
    except BaseException as exc:
        evidence.update(status="FAIL",error=repr(exc))
        raise
    finally:
        evidence["final"]=reading()
        receipt.write_text(json.dumps(evidence,indent=2,default=str))
        print(json.dumps(evidence,indent=2,default=str),flush=True)

if __name__=="__main__":main()

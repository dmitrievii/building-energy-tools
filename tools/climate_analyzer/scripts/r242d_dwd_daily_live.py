"""Official historical daily source and chart sample audit, including ST rows."""
from pathlib import Path
from datetime import date
from concurrent.futures import ThreadPoolExecutor
import json,re
import pandas as pd
from epw_climate_analyzer import dwd_daily as d,dwd_calendar as kl
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.measured_science import fields
from epw_climate_analyzer.measured_canonical import project,admission,categorical_figure
from epw_climate_analyzer.observation_coverage import ATTR

def qualify(p,rows,archives):
    fs=kl.DAILY if p=="kl" else d.FIELDS[p]
    files=[a for a in archives if a.product==p]
    info={"archive_count":len(files),"registered":sorted(fs),"samples":[]}
    witnessed=set();seen=set()
    years=(2024,2010,1985,1965) if "weather_phenomena" in p else (2024,2010,1985)
    for year in years:
        candidates=[a for a in files if a.start.year<=year<=a.end.year]
        candidates.sort(key=lambda a:(a.station_id not in ("00403","01048","00044","00164","00183","00691","00021"),a.station_id))
        for a in candidates[:6]:
            if (a.url,year) in seen:continue
            seen.add((a.url,year))
            try:
                payload=d.get(a.url)
                first=max(date(year,1,1),a.start);last=min(date(year,12,31),a.end)
                selected=tuple(d.variable_id(p,c) for c in fs)
                adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),calendar_get=lambda _:payload)
                ds=load_dataset(adapter,COLLECTIONS[2],a.station_id,selected,first,last)
                receipts=ds.data.attrs["dwd_archive_receipts"]
                header=receipts[0].get("header")
                if header is not None:
                    unknown=[c for c in header if c not in fs and c not in ("STATIONS_ID","MESS_DATUM","EOR") and not re.fullmatch(r"QN(?:_\d+)?",c)]
                    if unknown:raise ValueError("Unclassified daily source fields: "+str(unknown))
                result,refused=fields(ds)
                if refused:raise ValueError("Unqualified chart bindings: "+str(refused))
                found=set();charts={}
                for f in result.values():
                    if f.values.notna().any():
                        x=project(f);policy=admission(f,x)
                        if f.statistic=="category":
                            fig=categorical_figure(x,f,"Category frequency",("Code","Count"))
                            assert sum(fig.data[0].y)==f.values.notna().sum()
                        found.add(f.code.split(":")[-1])
                        charts[f.code]={"quantity":f.quantity,"unit":f.unit,"statistic":f.statistic,"charts":list(policy.charts)}
                witnessed.update(found)
                info["samples"].append({"station":a.station_id,"year":year,"receipts":receipts,
                    "observed":sorted(found),"charts":charts,"coverage":ds.data.attrs[ATTR]})
                if witnessed==set(fs):break
            except Exception as exc:info["samples"].append({"station":a.station_id,"year":year,"error":str(exc)})
        if witnessed==set(fs):break
    info["witnessed"]=sorted(witnessed)
    info["unobserved"]=sorted(set(fs)-witnessed)
    return p,info
def run(out):
    out.mkdir(parents=True,exist_ok=True)
    adapter=DWDProviderAdapter()
    rows,archives=adapter.bundle(COLLECTIONS[2])
    with ThreadPoolExecutor(max_workers=3) as pool:
        products=dict(pool.map(lambda p:qualify(p,rows,archives),d.PRODUCTS))
    errors={p:v["unobserved"] for p,v in products.items() if v["unobserved"]}
    report={"station_count":len(rows),"archive_count":len(archives),"products":products,"errors":errors}
    (out/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str))
    print(json.dumps({p:{k:v for k,v in x.items() if k!="samples"} for p,x in products.items()},indent=2))
    print("Errors:",errors)
    return not errors
if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r242d-dwd-daily")) else 1)

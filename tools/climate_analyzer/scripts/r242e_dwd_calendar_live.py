"""Live archive, source schema and canonical chart qualification; fail closed."""
from pathlib import Path
from datetime import date
from concurrent.futures import ThreadPoolExecutor
import json,re
from epw_climate_analyzer import dwd_calendar_products as c,dwd_calendar as kl
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.measured_science import fields
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export

def qualify(key,p,rows,archives):
    res=key.resolution.value
    fs=kl.FIELDS[res] if p=="kl" else c.FIELDS[res][p]
    files=[a for a in archives if a.product==p]
    info={"archive_count":len(files),"registered":sorted(fs),"samples":[]}
    witnessed=set();seen=set();schema_errors=[]
    for year in (2024,2010,1985,1965):
        candidates=[a for a in files if a.start.year<=year<=a.end.year]
        candidates.sort(key=lambda a:(a.station_id not in ("00403","01048","00044","00164","00183","00691","00021"),a.station_id))
        for a in candidates[:8]:
            if (a.url,year) in seen:continue
            seen.add((a.url,year))
            try:
                payload=c.get(a.url)
                first=max(date(year,1,1),a.start);last=min(date(year,12,31),a.end)
                selected=tuple(c.variable_id(p,code) for code in fs)
                adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),calendar_get=lambda _:payload)
                ds=load_dataset(adapter,key,a.station_id,selected,first,last)
                receipts=ds.data.attrs["dwd_archive_receipts"]
                header=receipts[0].get("header")
                if header is not None:
                    unknown=[v for v in header if v not in fs and v not in ("STATIONS_ID","MESS_DATUM_BEGINN","MESS_DATUM_ENDE","EOR") and not re.fullmatch(r"QN(?:_\d+)?",v)]
                    if unknown:
                        schema_errors.append({"station":a.station_id,"unknown":unknown})
                        raise ValueError("Unclassified calendar source fields: "+str(unknown))
                result,refused=fields(ds)
                if refused:raise ValueError("Unqualified chart bindings: "+str(refused))
                found=set();charts={}
                for f in result.values():
                    if f.values.notna().any():
                        x=project(f);policy=admission(f,x)
                        assert len(normalized_export(x,f))>0
                        assert f.resolution==res and policy.periods==("Native",)
                        assert "Histogram" in policy.charts and "Duration curve" in policy.charts
                        found.add(f.code.split(":")[-1])
                        charts[f.code]={"quantity":f.quantity,"unit":f.unit,"statistic":f.statistic,"charts":list(policy.charts)}
                witnessed.update(found)
                info["samples"].append({"station":a.station_id,"year":year,"receipts":receipts,"observed":sorted(found),"charts":charts})
                if witnessed==set(fs):break
            except Exception as exc:info["samples"].append({"station":a.station_id,"year":year,"error":str(exc)})
        if witnessed==set(fs):break
    info["witnessed"]=sorted(witnessed)
    info["unobserved"]=sorted(set(fs)-witnessed)
    info["schema_errors"]=schema_errors
    return p,info

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    adapter=DWDProviderAdapter();report={};errors={}
    for key in COLLECTIONS[3:]:
        res=key.resolution.value
        try:
            rows,archives=adapter.bundle(key)
            with ThreadPoolExecutor(max_workers=3) as pool:
                products=dict(pool.map(lambda p:qualify(key,p,rows,archives),c.PRODUCTS))
            report[res]={"station_count":len(rows),"archive_count":len(archives),"products":products}
            errors.update({res+"/"+p:{"unobserved":v["unobserved"],"schema_errors":v["schema_errors"]} for p,v in products.items() if v["unobserved"] or v["schema_errors"]})
        except Exception as exc:errors[res]=str(exc)
    (out/"report.json").write_text(json.dumps({"resolutions":report,"errors":errors},indent=2,ensure_ascii=False,default=str))
    print(json.dumps({r:{p:{k:v for k,v in x.items() if k!="samples"} for p,x in rr["products"].items()} for r,rr in report.items()},indent=2))
    print("Errors:",errors)
    return not errors
if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r242e-dwd-calendar")) else 1)

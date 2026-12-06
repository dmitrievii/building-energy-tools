"""Live historical sample audit for six documented 10-minute products.

No recent/now data are used for production admission. All source headers
are compared against the exact registry; unobserved values remain explicit.
"""
from pathlib import Path
from datetime import date,timedelta
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import json
from epw_climate_analyzer import dwd
from epw_climate_analyzer.dwd_10min_registry import EXCLUDED
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.measured_science import fields
from epw_climate_analyzer.measured_canonical import project,admission
from epw_climate_analyzer.observation_coverage import ATTR

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    adapter=DWDProviderAdapter()
    key=COLLECTIONS[0]
    rows,archives=adapter.bundle(key)
    report={"station_count":len(rows),"archive_count":len(archives),"products":{},"excluded":EXCLUDED,"errors":[]}
    for product,(_,_,mapping) in dwd.PRODUCTS.items():
        candidates=[a for a in archives if a.product==product and a.start.year<=2024<=a.end.year]
        candidates.sort(key=lambda a:(a.station_id not in ("00044","00011","00096","00164","00020"),a.station_id))
        info={"archive_count":sum(a.product==product for a in archives),"registered":sorted(mapping),"samples":[]}
        report["products"][product]=info
        witnessed=set()
        seen=set()
        for a in candidates:
            if a.station_id in seen:continue
            seen.add(a.station_id)
            if len(seen)>4:break
            try:
                payload=dwd._get(a.url)
                with ZipFile(BytesIO(payload)) as z:
                    member=next(n for n in z.namelist() if n.lower().startswith("produkt_") and n.lower().endswith(".txt"))
                    with z.open(member) as f:header=[c.strip() for c in f.readline().decode("latin-1").split(";")]
                unclassified=set(header)-set(mapping)-{"STATIONS_ID","MESS_DATUM","QN","eor"}
                if unclassified:raise ValueError("Unclassified historical fields: "+str(sorted(unclassified)))
                if set(mapping)-set(header):raise ValueError("Missing historical schema fields")
                # Bound adapter uses exact source archive + original station catalogue.
                local=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),fixed_get=lambda url:payload if url==a.url else dwd._get(url))
                selected=tuple(product+":"+c for c in mapping)
                first=max(date(2024,6,1),a.start.date())
                last=min(first+timedelta(days=6),a.end.date())
                if first>last:continue
                ds=load_dataset(local,key,a.station_id,selected,first,last)
                cov=ds.data.attrs[ATTR]
                found={r["code"].split(":")[1] for r in cov["fields"] if r["numeric"]+r["native_text"]}
                fs,refused=fields(ds)
                if refused:raise ValueError("Unqualified chart bindings: "+str(refused))
                charts={}
                for f in fs.values():
                    if f.values.notna().any():
                        p=admission(f,project(f))
                        charts[f.code]={"quantity":f.quantity,"unit":f.unit,"statistic":f.statistic,
                            "charts":list(p.charts),"heatmap_dimensions":list(p.heatmap_dimensions())}
                witnessed.update(found)
                info["samples"].append({"station":a.station_id,"archive":a.url,"sha256":sha256(payload).hexdigest(),
                    "header":header,"observed":sorted(found),"charts":charts,"coverage":cov})
                if witnessed==set(mapping):break
            except Exception as exc:info["samples"].append({"station":a.station_id,"error":str(exc)})
        if set(mapping)-witnessed:
            from scripts.r242q1_witness import candidate_windows,diverse_archives
            for a in diverse_archives([a for a in archives if a.product==product],24):
                if not set(mapping)-witnessed:break
                try:
                    payload=dwd._get(a.url)
                    windows=candidate_windows(a,payload,set(mapping)-witnessed)
                    local=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),fixed_get=lambda _:payload)
                    for code,(first,last) in windows.items():
                        ds=load_dataset(local,key,a.station_id,(product+":"+code,),first,last)
                        fs,refused=fields(ds)
                        if refused:raise ValueError(str(refused))
                        f=next(iter(fs.values()))
                        if not f.values.notna().any():continue
                        policy=admission(f,project(f))
                        witnessed.add(code)
                        info["samples"].append({"station":a.station_id,"archive":a.url,"sha256":sha256(payload).hexdigest(),
                            "date_range":[str(first),str(last)],"observed":[code],"charts":list(policy.charts),"coverage":ds.data.attrs[ATTR]})
                except Exception as exc:info["samples"].append({"station":a.station_id,"archive":a.url,"error":str(exc)})
        info["witnessed"]=sorted(witnessed)
        info["unobserved"]=sorted(set(mapping)-witnessed)
        if info["unobserved"]:report["errors"].append({"product":product,"unobserved":info["unobserved"]})
        (out/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str))
    print(json.dumps({k:{n:v for n,v in i.items() if n!="samples"} for k,i in report["products"].items()},indent=2))
    print("Errors:",report["errors"])
    return not report["errors"]
if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r242b-dwd")) else 1)

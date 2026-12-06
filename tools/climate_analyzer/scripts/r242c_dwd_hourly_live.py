"""Acquire real historical hourly catalogue and sample all 15 products.

Header census retains each missing/unclassified field; source observation
witnesses are explicit. Source metadata, not archive names, control clocks.
"""
from pathlib import Path
from datetime import date
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from concurrent.futures import ThreadPoolExecutor
import json,re
from epw_climate_analyzer import dwd
from epw_climate_analyzer.dwd_provider import DWDProviderAdapter,COLLECTIONS
from epw_climate_analyzer.dwd_universal_ui import load_dataset
from epw_climate_analyzer.measured_science import fields
from epw_climate_analyzer.measured_canonical import project,admission,categorical_figure
from epw_climate_analyzer.observation_coverage import ATTR

def qualify(product,rows,archives):
    mapping=dwd.HOURLY_PRODUCTS[product][2]
    all_files=[a for a in archives if a.product==product]
    # Include historical shallow soil sensors and modern complete records.
    years=(2024,2015) if product=="soil_temperature" else (2024,2018)
    info={"archive_count":len(all_files),"registered":sorted(mapping),"samples":[]}
    witnessed=set();seen=set()
    for year in years:
        candidates=[a for a in all_files if a.start.year<=year<=a.end.year]
        candidates.sort(key=lambda a:(a.station_id not in ("00433","01048","00044","00164","00096","00125"),a.station_id))
        for a in candidates[:6]:
            if (a.url,year) in seen:continue
            seen.add((a.url,year))
            try:
                payload=dwd._get(a.url)
                with ZipFile(BytesIO(payload)) as z:
                    member=next(n for n in z.namelist() if n.lower().startswith("produkt_") and n.lower().endswith(".txt"))
                    with z.open(member) as f:header=[c.strip().upper() for c in f.readline().decode("latin-1").split(";")]
                other=[c for c in header if c not in mapping and c not in ("STATIONS_ID","MESS_DATUM","MESS_DATUM_WOZ","EOR") and not re.fullmatch(r"QN(?:_\d+)?",c)]
                missing=sorted(set(mapping)-set(header))
                if other or missing:
                    info["samples"].append({"station":a.station_id,"header":header,"missing":missing,"unclassified":other})
                    continue
                adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),fixed_get=lambda _:payload)
                first=max(date(year,1,1),a.start.date())
                last=min(date(year,12,31),a.end.date())
                ds=load_dataset(adapter,COLLECTIONS[1],a.station_id,tuple(product+":"+c for c in mapping),first,last)
                cov=ds.data.attrs[ATTR]
                fs,refused=fields(ds)
                if refused:raise ValueError("Unqualified field bindings: "+str(refused))
                charts={}
                found=set()
                for f in fs.values():
                    if f.values.notna().any():
                        x=project(f);policy=admission(f,x)
                        if f.statistic=="category":
                            fig=categorical_figure(x,f,"Category frequency",("Code","Count"))
                            assert sum(fig.data[0].y)==f.values.notna().sum()
                        found.add(f.code.split(":")[1])
                        charts[f.code]={"quantity":f.quantity,"unit":f.unit,"statistic":f.statistic,"charts":list(policy.charts),"heatmap_dimensions":list(policy.heatmap_dimensions())}
                witnessed.update(found)
                info["samples"].append({"station":a.station_id,"archive":a.url,"year":year,"sha256":sha256(payload).hexdigest(),
                    "header":header,"observed":sorted(found),"charts":charts,"coverage":cov})
                if witnessed==set(mapping):break
            except Exception as exc:info["samples"].append({"station":a.station_id,"year":year,"error":str(exc)})
        if witnessed==set(mapping):break
    if set(mapping)-witnessed:
        from scripts.r242q1_witness import candidate_windows,diverse_archives
        # DWD publishes field-specific long-series station lists. Prefer the
        # exact historical V_TE002 inventory (2026-08-21) and eMD candidates,
        # not another sample of recent archives with an empty 2 cm column.
        if product=="soil_temperature" and "V_TE002" not in witnessed:
            ids=("03988","00599","01503","03404","02147","00662","00003","00403",
                 "02261","01639","01303","00232","00691","01018","03023","04466",
                 "04745","02667","02522","03631","03730","05155","03093","05440",
                 "01975","01048","00867","00591","04592","01550","00044")
            priority=sorted((a for a in all_files if a.station_id in ids),
                            key=lambda a:(ids.index(a.station_id),a.start))
            candidates=list(dict.fromkeys((*priority,*diverse_archives(all_files,16))))[:64]
        else:candidates=diverse_archives(all_files,32)
        for a in candidates:
            if not set(mapping)-witnessed:break
            try:
                payload=dwd._get(a.url)
                discovery={}
                windows=candidate_windows(a,payload,set(mapping)-witnessed,diagnostics=discovery)
                from epw_climate_analyzer.dwd_time import read_time_spans
                metadata_lines={}
                with ZipFile(BytesIO(payload)) as z:
                    spans=read_time_spans(z,a.station_id)
                    for member in z.infolist():
                        if "metadaten_parameter" not in member.filename.lower() or not member.filename.lower().endswith(".txt"):continue
                        if member.file_size>2*1024*1024:continue
                        b=z.read(member)
                        try:txt=b.decode("utf-8-sig")
                        except UnicodeDecodeError:txt=b.decode("latin-1")
                        metadata_lines[member.filename]=[line for line in txt.splitlines()
                            if any(";" + code + ";" in line.upper() for code in discovery)]
                info["samples"].append({"station":a.station_id,"archive":a.url,"sha256":sha256(payload).hexdigest(),
                    "discovery":discovery,"candidate_dates":{k:[str(v[0]),str(v[1])] for k,v in windows.items()},
                    "source_parameter_metadata":metadata_lines,
                    "clock_spans":[dict(field=x.field,start=str(x.start),end=str(x.end),reference=x.reference,
                        explicit=x.explicit_stamp,allowed_hours=x.allowed_hours,source=x.source)
                        for x in spans if x.field in discovery]})
                adapter=DWDProviderAdapter(catalogue_loader=lambda _:(rows,(a,)),fixed_get=lambda _:payload)
                for code,(first,last) in windows.items():
                    ds=load_dataset(adapter,COLLECTIONS[1],a.station_id,(product+":"+code,),first,last)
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
    return product,info
def run(out):
    out.mkdir(parents=True,exist_ok=True)
    adapter=DWDProviderAdapter()
    rows,archives=adapter.bundle(COLLECTIONS[1])
    with ThreadPoolExecutor(max_workers=3) as pool:
        products=dict(pool.map(lambda p:qualify(p,rows,archives),dwd.HOURLY_PRODUCTS))
    errors={p:v["unobserved"] for p,v in products.items() if v["unobserved"]}
    report={"station_count":len(rows),"archive_count":len(archives),"products":products,"errors":errors}
    (out/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str))
    print(json.dumps({p:{k:v for k,v in x.items() if k!="samples"} for p,x in products.items()},indent=2))
    print("Errors:",errors)
    return not errors
if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r242c-dwd-hourly")) else 1)

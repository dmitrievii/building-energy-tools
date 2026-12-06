"""Live R2.42A: official census, real source samples and canonical chart receipts."""
from datetime import date
from pathlib import Path
import json
import pandas as pd
from epw_climate_analyzer import geosphere as geo
from epw_climate_analyzer.geosphere_calendar import GeoSphereCalendarAdapter
from epw_climate_analyzer.geosphere_extra_fields import EXTRA,is_native_token
from epw_climate_analyzer.measured_integration import AT_KEYS,load_at,at_variables
from epw_climate_analyzer.provider_contract import StationKey
from epw_climate_analyzer.observation_coverage import ATTR
from epw_climate_analyzer.measured_science import fields
from epw_climate_analyzer.measured_canonical import project,admission
from scripts.r241_parameter_census import at_census,write

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    adapter=GeoSphereCalendarAdapter()
    result={"resources":{},"errors":[]}
    for key in AT_KEYS:
        try:
            meta=adapter.metadata(key)
            rows=at_census(key,meta)
            physical=[r for r in rows if r["state"]!="qc"]
            missing=[r["code"] for r in physical if r["state"]!="integrated"]
            write(out/(key.collection+"-metadata.json"),rows)
            info={"official_fields":len(physical),"registered":len(physical)-len(missing),"unregistered":missing,
                  "samples":[],"witnessed":[]}
            result["resources"][key.collection]=info
            if missing:raise ValueError("Unregistered official fields: "+str(missing))
            fixed=key.collection in EXTRA
            selected=tuple(EXTRA[key.collection]) if fixed else tuple(r["code"] for r in physical)
            candidates=[s.key.native_id for s in adapter.stations(key)]
            preferred=[x for x in ("105","112","139","140","150","110") if x in candidates]
            if not preferred:preferred=candidates[:3]
            witnessed=set()
            for sid in preferred[:4] if fixed else preferred[:1]:
                try:
                    sk=StationKey(key,sid);allowed=at_variables(adapter,sk)
                    codes=tuple(c for c in selected if c in allowed)
                    if not codes:continue
                    ds=load_at(adapter,key,sid,codes,date(2024,6,1) if fixed else date(2024,1,1),
                               date(2024,6,3) if fixed else date(2024,12,31))
                    cov=ds.data.attrs[ATTR]
                    observed={r["code"] for r in cov["fields"] if r["numeric"]+r["native_text"]>0}
                    witnessed.update(observed)
                    fs,refused=fields(ds)
                    charts={}
                    for code,f in fs.items():
                        if f.values.notna().any():
                            p=admission(f,project(f))
                            charts[code]={"quantity":f.quantity,"unit":f.unit,"statistic":f.statistic,
                                "charts":list(p.charts),"heatmap_dimensions":list(p.heatmap_dimensions())}
                    info["samples"].append({"station":sid,"requested":len(codes),"observed":sorted(observed),
                         "charts":charts,"refused":refused,"coverage":cov})
                    if fixed and set(selected)<=witnessed:break
                except Exception as exc:info["samples"].append({"station":sid,"error":str(exc)})
            # Previous qualification used only four stations in June 2024.
            # Search independent station epochs, prioritising low elevations
            # for reduced pressure, and keep each exact source receipt.
            if fixed and set(selected)-witnessed:
                stations=geo.station_catalog(meta).copy()
                stations=stations.sort_values(["elevation_m","station_id"],na_position="last")
                attempts=0
                for year in (2026,2025,2018,2005,1995):
                    if not set(selected)-witnessed or attempts>=60:break
                    stamp=pd.Timestamp(f"{year}-01-15",tz="UTC")
                    lo=pd.to_datetime(stations.valid_from,utc=True,errors="coerce")
                    hi=pd.to_datetime(stations.valid_to,utc=True,errors="coerce")
                    active=stations.loc[(lo.isna()|lo.le(stamp))&(hi.isna()|hi.ge(stamp))]
                    # Cover several elevation bands and geographic regions;
                    # prior HF1 lowland control requests already proved null pred.
                    low=active.loc[active.elevation_m.le(750)]
                    near_airports=active.loc[active.name.str.contains("Flughafen|Flugplatz|Hohe Warte",case=False,na=False)]
                    regional=low.groupby("state",sort=False,dropna=False).head(1)
                    sites=pd.concat((near_airports.head(5),regional,active.iloc[::max(1,len(active)//5)].head(5)))
                    for sid in sites.station_id.astype(str).drop_duplicates().head(12):
                        if not set(selected)-witnessed or attempts>=60:break
                        attempts+=1
                        try:
                            sk=StationKey(key,sid);allowed=at_variables(adapter,sk)
                            codes=tuple(c for c in selected if c not in witnessed and c in allowed)
                            if not codes:continue
                            first=pd.Timestamp(f"{year}-01-15",tz="UTC")
                            end=first+pd.Timedelta(days=3)-pd.Timedelta(minutes=10 if key.resolution.value=="10min" else 60)
                            # Probe the exact original values before normalization.
                            # A simultaneously requested station pressure is a control,
                            # never a substitute for provider-reduced pressure.
                            raw,refs=geo.fetch_station_provider_frame(station_id=sid,start=first,end=end,
                                provider_parameters=tuple(dict.fromkeys((*codes,"p"))),resource_id=key.collection,
                                strict_identity=True)
                            counts={c:int(pd.to_numeric(raw[c],errors="coerce").notna().sum()) if c in raw else 0
                                for c in (*codes,"p")}
                            info["samples"].append({"station":sid,"year":year,"raw_source_counts":counts,
                                "raw_source_rows":len(raw),"source_references":refs})
                            if not any(counts[c] for c in codes):continue
                            ds=load_at(adapter,key,sid,codes,date(year,1,15),date(year,1,17))
                            fs,refused=fields(ds)
                            observed=set();charts={}
                            for code,f in fs.items():
                                if not f.values.notna().any():continue
                                p=admission(f,project(f));observed.add(code)
                                charts[code]=list(p.charts)
                            witnessed.update(observed)
                            info["samples"].append({"station":sid,"year":year,"observed":sorted(observed),
                                "charts":charts,"refused":refused,"coverage":ds.data.attrs[ATTR]})
                        except Exception as exc:info["samples"].append({"station":sid,"year":year,"error":str(exc)})
            info["witnessed"]=sorted(witnessed)
            info["unobserved_sample_fields"]=sorted(set(selected)-witnessed)
            if fixed and set(selected)-witnessed:
                raise ValueError("No live sample witness for some residual fields: "+str(info["unobserved_sample_fields"]))
            if not fixed and not witnessed:
                raise ValueError("No live native calendar sample")
        except Exception as exc:result["errors"].append({"resource":key.collection,"error":str(exc)})
        write(out/"summary.json",result)
    print(json.dumps({k:{x:y for x,y in v.items() if x!="samples"} for k,v in result["resources"].items()},ensure_ascii=False,indent=2))
    print("Errors:",result["errors"])
    return not result["errors"]

if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r242a-geosphere")) else 1)

"""Exhaustive analytical inventory of the current committed registries.

The deterministic chart fixtures prove routing and native-statistic policy
only; they do not prove source archive availability. Unknown/mismatched
official metadata and independent A/B/C branches remain explicit.
"""
from pathlib import Path
from types import SimpleNamespace
import json
from collections import Counter
import pandas as pd

from epw_climate_analyzer import measured_science as science, measured_startup as store
from epw_climate_analyzer import dwd as dw, dwd_calendar as kl, dwd_daily as daily
from epw_climate_analyzer import dwd_calendar_products as cal
from epw_climate_analyzer.dwd_provider import COLLECTIONS,FIXED,_canonical_unit
from epw_climate_analyzer import geosphere as geo
from epw_climate_analyzer import measured_integration as at
from epw_climate_analyzer import meteoswiss_ui as ch
from epw_climate_analyzer.meteoswiss_native_statistics import NATIVE_REGISTRY
from epw_climate_analyzer.meteoswiss_registry import REGISTRY
from epw_climate_analyzer.meteoswiss_network_science import NETWORK_PARAMETERS
from epw_climate_analyzer.meteoswiss_networks import NETWORKS
from epw_climate_analyzer.analytical_coverage import field_contract
from epw_climate_analyzer.measured_canonical import project,admission,normalized_export

def labels(res):
    return pd.date_range("2024-01-01",periods=3,
        freq={"10min":"10min","hourly":"h","daily":"D","monthly":"MS","annual":"YS"}[res],tz="UTC")
def dataset(id,frame):
    return SimpleNamespace(climate_id=id,data=frame)
def row(provider,collection,source_code,res,**kw):
    return dict(provider=provider,collection=collection,source_code=source_code,source_resolution=res,**kw)
def describe(provider,collection,source_code,res,field,reason=None):
    if field is None:return row(provider,collection,source_code,res,status="not_admitted",reason=str(reason),charts=[])
    info=field_contract(field,check_hourly=True)
    if not info["domain"] or not info["charts"]:raise ValueError("Missing canonical route "+str(source_code))
    assert len(normalized_export(project(field),field))>0
    return row(provider,collection,source_code,res,status="source_native" if field.native_only else "physical",
        fixture_only=True,**info)

def dwd_rows():
    out=[]
    for key in COLLECTIONS:
        res=key.resolution.value
        if key.resolution in FIXED:
            for p,(_,_,mapping,*_) in dw.products_for(FIXED[key.resolution]).items():
                for code,(q,_) in mapping.items():
                    f=pd.DataFrame({q:[1.,2.,3.]},index=labels(res))
                    f.attrs.update(canonical_native_resolution=res,native_parameter_metadata={
                        q:dict(long_name=p+":"+code,unit=_canonical_unit(q),description="Registered fixed source")})
                    admitted,rejected=science.fields(dataset("dwd:fixture",f))
                    out.append(describe("dwd",key.collection,p+":"+code,res,admitted.get(q),rejected.get(q)))
            continue
        products={"kl":kl.FIELDS[res],**(daily.FIELDS if res=="daily" else cal.FIELDS[res])}
        for p,fs in products.items():
            for code,s in fs.items():
                native=code if p=="kl" else p+":"+code
                is_category=(s.statistic=="category" or code=="RSKF")
                f=pd.DataFrame({native:(["0","1","0"] if is_category and code!="RSKF" else [1.,2.,3.])},index=labels(res))
                f.attrs.update(canonical_native_resolution=res,native_parameter_metadata={
                    native:dict(unit=s.unit,statistic=s.statistic,product=p)})
                admitted,rejected=science.fields(dataset("dwd:fixture",f))
                out.append(describe("dwd",key.collection,native,res,admitted.get(native),rejected.get(native)))
    return out

def swiss_fixture(network,code,spec):
    res=science.RES[spec.resolution];idx=labels(res)
    value="01" if spec.statistic=="categorical" else -2 if spec.statistic=="deviation_from_norm" else 2
    raw=pd.DataFrame({code:[value,value,None]},index=idx)
    audit=dict(status="native_matched",resolution=spec.resolution,unit=spec.unit,description=spec.description)
    raw.attrs.update(provider="meteoswiss",station_id="BER",network=network,resolution=spec.resolution,
        series_kind=NETWORKS[network].series_kind,source_parameter_audit={code:audit},
        inventory_windows={code:[(idx[0],None)]},r233c3_native_only=True)
    return raw

def swiss_rows(seed):
    out=[]
    for network,n in ch.NETWORKS.items():
        bundle=store.read_details(seed,n.dataset_key)["ch_bundles"][n.dataset_key]
        audit=bundle["audit"];known=NATIVE_REGISTRY.get(network,{})
        for code,a in audit.items():
            res=science.RES.get(a.get("resolution"),a.get("resolution"))
            if a["status"]=="native_matched" and code in known:
                raw=swiss_fixture(network,code,known[code])
                # Use the actual frozen source dictionary, not fixture metadata.
                raw.attrs["source_parameter_audit"]={code:a}
                admitted,rejected=science.fields(dataset("meteoswiss:fixture",raw))
                out.append(describe("meteoswiss",network,code,res,admitted.get(code),rejected.get(code)))
            elif a["status"]=="matched":
                s=REGISTRY.get(code) if network=="smn" else getattr(NETWORK_PARAMETERS[network].get(code),"spec",None)
                q=science.TOTAL if s and s.quantity=="total_precipitation_mm" else getattr(s,"quantity",None)
                if s is None or q not in science.GROUPS:
                    out.append(row("meteoswiss",network,code,res,status="not_admitted",reason="No physical route",charts=[]));continue
                idx=labels(res)
                stat="sum" if s.statistic=="energy_from_mean" else s.statistic
                field=science.Field(code,q,science._unit(q),stat,res,"Fixture; physical mapping only",
                    pd.Series([2.,3.,4.],index=idx),evidence=a.get("description",""))
                out.append(describe("meteoswiss",network,code,res,field))
            else:
                out.append(row("meteoswiss",network,code,res,status="not_admitted",reason=a["status"],charts=[]))
    return out

def at_rows(seed):
    out=[]
    meta=store.read_details(seed,"geosphere")["at_meta"]
    for key in at.AT_KEYS:
        res=key.resolution.value;params=geo.parse_parameters(meta[key])
        fixed=res in ("10min","hourly")
        specs=geo.supported_parameter_mapping(meta[key],resource_id=key.collection) if fixed else {}
        from epw_climate_analyzer.geosphere_extra_fields import record_token_kind,EXTRA
        for code,p in params.items():
            if code.endswith("_flag"):
                out.append(row("geosphere",key.collection,code,res,status="quality_metadata",charts=[]));continue
            token=record_token_kind(code,p.unit,p.description,p.code_list_ref)
            if token and (not fixed or code in specs):
                out.append(row("geosphere",key.collection,code,res,status="native_record",
                    native_kind=token,route="native record table and CSV",charts=[],numeric=False))
                continue
            if fixed and code in specs:
                spec=specs[code];q=spec.canonical_name
                if q not in science.GROUPS:
                    out.append(row("geosphere",key.collection,code,res,status="not_admitted",reason="No physical route",charts=[]));continue
                stat={"minimum":"min","maximum":"max","sum":"sum","duration":"sum",
                    "paired with maximum gust":"paired_max_direction","mean irradiance converted to interval irradiation":"sum"}.get(spec.interval_semantics,"provider_reference_value")
                extra=EXTRA.get(key.collection,{}).get(code)
                if extra:stat={"provider_defined":"provider_reference_value"}.get(extra.statistic,extra.statistic)
                field=science.Field(code,q,science._unit(q),stat,res,"Fixture; fixed source mapping",
                    pd.Series([2.,3.,4.],index=labels(res)),evidence=p.description)
                out.append(describe("geosphere",key.collection,code,res,field));continue
            if not fixed:
                f=pd.DataFrame({code:[1.,2.,3.]},index=labels(res))
                f.attrs.update(canonical_native_resolution=res,geosphere_parameter_metadata={code:dict(unit=p.unit,description=p.description,long_name=p.long_name,code_list_ref=p.code_list_ref)},
                    r235_provider_binding={"provider":"geosphere","resolution":res,"fields":[{"native_id":code,"output_column":code}]})
                admitted,rejected=science.fields(dataset("geosphere:fixture",f))
                out.append(describe("geosphere",key.collection,code,res,admitted.get(code),rejected.get(code)))
            else:out.append(row("geosphere",key.collection,code,res,status="not_admitted",reason="Source fixed field not registered or metadata unresolved",charts=[]))
    return out

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    seed=store.read_index(store.seed_path())
    rows=dwd_rows()+swiss_rows(seed)+at_rows(seed)
    summary={}
    for provider in ("geosphere","dwd","meteoswiss"):
        chosen=[r for r in rows if r["provider"]==provider]
        summary[provider]=dict(Counter(r["status"] for r in chosen))
    failures=[r for r in rows if r["status"]=="not_admitted" and r["provider"]=="dwd"]
    # All registered DWD calendar and exact Swiss native fields must route.
    # A/B/C independent branches and previously unmapped metadata are
    # documented gaps, not falsely reported as fully qualified.
    required_swiss={(network,code) for network,fs in NATIVE_REGISTRY.items() for code in fs}
    actual_swiss={(r["collection"],r["source_code"]) for r in rows if r["provider"]=="meteoswiss" and r["status"]=="source_native"}
    missing_swiss=sorted(required_swiss-actual_swiss)
    at_refusals=[r for r in rows if r["provider"]=="geosphere" and r["status"]=="not_admitted"]
    report={"scope":"committed source dictionaries + deterministic chart policy fixtures; not live observation coverage",
        "seed_id":seed["id"],"summary":summary,"rows":rows,
        "registered_dwd_refusals":failures,"native_swiss_missing":missing_swiss,"geosphere_unresolved":at_refusals}
    (out/"matrix.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str))
    pd.DataFrame(rows).to_csv(out/"matrix.csv",index=False)
    print(json.dumps({"summary":summary,"registered_dwd_refusals":failures,"native_swiss_missing":missing_swiss},indent=2,default=str))
    print("GeoSphere unresolved:",[(r["collection"],r["source_code"],r["reason"]) for r in at_refusals])
    return not failures and not missing_swiss and not at_refusals
if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r242f-analytical-census")) else 1)

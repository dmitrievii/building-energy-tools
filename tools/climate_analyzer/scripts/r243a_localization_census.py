"""Audit actual admitted source identities against four-language names.

The source metadata are the verified production seed, not a hand-picked
sample. No provider data are downloaded and no observations are fabricated.
Analytical admission and localization coverage are independent gates.
"""
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
import json
from epw_climate_analyzer import measured_startup as store, geosphere as geo
from epw_climate_analyzer import measured_integration as at, meteoswiss_ui as ch
from epw_climate_analyzer.measured_variable_table import Row, at_rows, swiss_rows, localized_names, LANGS
from scripts.r242f_analytical_census import dwd_rows,at_rows as at_analytical,swiss_rows as ch_analytical

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    seed=store.read_index(store.seed_path())
    meta=store.read_details(seed,"geosphere")["at_meta"]
    rows=[]
    def record(provider,collection,res,r,route="table"):
        labels=localized_names(r)
        rows.append(dict(provider=provider,collection=collection,resolution=res,code=r.code,
            unit=r.unit,quantity=r.quantity,statistic=r.statistic,source=r.description,
            route=route,localized=bool(labels and len(labels)==4 and all(labels)),
            labels=dict(zip(LANGS,labels)) if labels else {}))
    for key in at.AT_KEYS:
        res=key.resolution.value
        params=geo.parse_parameters(meta[key])
        fixed=res in ("10min","hourly")
        specs=geo.supported_parameter_mapping(meta[key],resource_id=key.collection) if fixed else {}
        v={c:SimpleNamespace(canonical_id=specs[c].canonical_name if c in specs else None,
                            statistic=SimpleNamespace(value="provider_defined"))
            for c in params if not c.endswith("_flag")}
        for r in at_rows(key,v,params):record("geosphere",key.collection,res,r)
    for network,n in ch.NETWORKS.items():
        bundle=store.read_details(seed,n.dataset_key)["ch_bundles"][n.dataset_key]
        audit={k:v for k,v in bundle["audit"].items() if v["status"] in ("matched","native_matched")}
        for r in swiss_rows(network,audit):record("meteoswiss",network,audit[r.code]["resolution"],r)
    for item in dwd_rows():
        if item["status"]!="physical" and item["status"]!="source_native":
            raise ValueError(f"Unqualified DWD row: {item}")
        r=Row(item["source_code"],item["unit"],item["quantity"],item["statistic"],
              item["source_code"],provider="dwd",collection=item["collection"])
        record("dwd",item["collection"],item["source_resolution"],r)
    ids=[(r["provider"],r["collection"],r["resolution"],r["code"]) for r in rows]
    if len(set(ids))!=len(ids):raise ValueError("Duplicate localization source identity")
    missing=[r for r in rows if not r["localized"]]
    summary={p:dict(total=sum(r["provider"]==p for r in rows),
                    localized=sum(r["provider"]==p and r["localized"] for r in rows),
                    missing=sum(r["provider"]==p for r in missing)) for p in ("geosphere","dwd","meteoswiss")}
    report=dict(status="PASS" if not missing else "FAIL",seed_generation=seed["id"],summary=summary,
                locales=LANGS,missing=missing,rows=rows)
    (out/"localization.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(json.dumps(summary,ensure_ascii=False))
    for r in missing:print("UNTRANSLATED:",r["provider"],r["collection"],r["code"],r["source"],r["quantity"])
    return not missing

if __name__=="__main__":
    raise SystemExit(0 if run(Path("artifacts/r243a-localization")) else 1)

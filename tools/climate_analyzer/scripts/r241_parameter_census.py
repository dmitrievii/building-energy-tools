"""R2.41 official parameter census; metadata only, no production admission.

Seed audit is exact and repeatable. Live audit records every current GeoSphere
parameter and every dictionary row of each supported Swiss network. DWD
discovers all official product directories, retains description links and
bounded sample archive headers. A sample header is not a full historical
schema census. Unresolved fields/products remain explicit.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin,urlparse,unquote
from zipfile import ZipFile
import argparse,json,re
import requests
from epw_climate_analyzer import geosphere as geo,geosphere_monthly as gm
from epw_climate_analyzer.geosphere_calendar import GeoSphereCalendarAdapter
from epw_climate_analyzer import measured_integration as at, measured_startup as store
from epw_climate_analyzer import dwd,dwd_calendar as kl
from epw_climate_analyzer.dwd_provider import COLLECTIONS,FIXED
from epw_climate_analyzer import meteoswiss_ui as ch
from epw_climate_analyzer.meteoswiss_networks import collection_metadata
from epw_climate_analyzer.meteoswiss_registry import reconcile_dictionary
from epw_climate_analyzer.meteoswiss_network_science import dictionary_audit

def write(path,obj):
    data=json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True,default=str).encode()
    path.write_bytes(data)
    return sha256(data).hexdigest()

def at_census(key,meta):
    params=geo.parse_parameters(meta)
    if key.resolution.value in ("10min","hourly"):
        mapping=geo.supported_parameter_mapping(meta,resource_id=key.collection)
    elif key.resolution.value=="monthly":mapping=gm.monthly_parameter_mapping(meta)
    else:mapping={k:None for k in params if not k.endswith("_flag")}
    return [{"code":p.name,"unit":p.unit,"long_name":p.long_name,"description":p.description,
             "state":"qc" if p.name.endswith("_flag") else "integrated" if p.name in mapping else "not_integrated",
             "canonical_id":getattr(mapping.get(p.name),"canonical_name",None)} for p in params.values()]

def de_registry(key):
    if key.resolution in FIXED:
        return {product:[{"code":code,"canonical_id":spec[0],"scale":spec[1]} for code,spec in p[2].items()]
                for product,p in dwd.products_for(FIXED[key.resolution]).items()}
    out={"kl":[{"code":code,"unit":f.unit,"statistic":f.statistic,"description":f.description}
                  for code,f in kl.FIELDS[key.resolution.value].items()]}
    if key.resolution.value=="daily":
        from epw_climate_analyzer.dwd_daily import FIELDS
        out.update({p:[{"code":c,"unit":f.unit,"statistic":f.statistic,"description":f.names[0]} for c,f in fs.items()] for p,fs in FIELDS.items()})
    if key.resolution.value in ("monthly","annual"):
        from epw_climate_analyzer.dwd_calendar_products import FIELDS,PATHS
        out.update({PATHS[p]:[{"code":c,"unit":f.unit,"statistic":f.statistic,"description":f.names[0]} for c,f in fs.items()]
                    for p,fs in FIELDS[key.resolution.value].items()})
    return out

class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href","")
            if href and href not in ("../","./") and not href.startswith(("?","#")):self.links.append(href)

def get(url,limit):
    if urlparse(url).hostname!="opendata.dwd.de" or not url.startswith(kl.BASE):raise ValueError("Nonofficial DWD URL")
    with requests.get(url,timeout=(10,45),stream=True,allow_redirects=False) as r:
        r.raise_for_status()
        if r.status_code!=200:raise ValueError("Non-200 DWD source")
        data=bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>limit:raise ValueError("Bounded census download limit exceeded")
        return bytes(data)
def links(url):
    data=get(url,8*1024*1024);parser=Links();parser.feed(data.decode("utf-8",errors="replace"))
    return parser.links,sha256(data).hexdigest()

def product_census(base,product,registry):
    url=base+product+"/";out={"product":product,"integrated":product in registry,"url":url,"errors":[]}
    try:
        children,digest=links(url);out["listing_sha256"]=digest
        out["descriptions"]=[urljoin(url,h) for h in children if re.search(r"description|beschreibung",h,re.I)]
        out["sample_headers"]=[]
        # Prefer recent archives; historical archives are sampled only if a
        # recent directory is absent. Never infer all archive versions.
        folders=[h for h in children if h in ("recent/","historical/")]
        folders=sorted(folders,key=lambda h:h!="recent/")
        candidates=[]
        for folder in folders[:1]:
            fs,_=links(urljoin(url,folder))
            candidates.extend(urljoin(urljoin(url,folder),h) for h in fs if h.lower().endswith(".zip"))
        candidates.extend(urljoin(url,h) for h in children if h.lower().endswith(".zip"))
        for candidate in candidates[:3]:
            try:
                payload=get(candidate,12*1024*1024)
                with ZipFile(BytesIO(payload)) as z:
                    members=[n for n in z.namelist() if Path(n).name.lower().startswith("produkt") and n.lower().endswith(".txt")]
                    for member in members:
                        with z.open(member) as f:header=f.readline(65536).decode("latin-1").strip()
                        cols=[v.strip() for v in header.split(";")]
                        if len(cols)<2:continue
                        registered={r["code"] for r in registry.get(product,[])}
                        out["sample_headers"].append({"url":candidate,"sha256":sha256(payload).hexdigest(),"member":member,
                            "columns":cols,"integrated_columns":sorted(registered.intersection(cols)),
                            "other_columns":sorted(set(cols)-registered)})
                if out["sample_headers"]:break
            except Exception as exc:out["errors"].append(str(exc))
        if not out["sample_headers"]:out["status"]="header_unresolved"
        else:out["status"]="representative_header"
    except Exception as exc:out["errors"].append(str(exc));out["status"]="directory_unresolved"
    return out

def run(out,live):
    out.mkdir(parents=True,exist_ok=True)
    summary={"mode":"live" if live else "committed_official_seed","retrieved_utc":datetime.now(timezone.utc).isoformat(),"at":{},"de":{},"ch":{},"errors":[]}
    seed=store.read_index(store.seed_path())
    summary["seed_generation"]=seed["id"]
    at_meta=store.read_details(seed,"geosphere")["at_meta"]
    adapter=GeoSphereCalendarAdapter()
    for key in at.AT_KEYS:
        try:
            meta=adapter.metadata(key) if live else at_meta[key]
            rows=at_census(key,meta)
            summary["at"][key.collection]={"rows":len(rows),"integrated":sum(r["state"]=="integrated" for r in rows),
                "not_integrated":sum(r["state"]=="not_integrated" for r in rows),"sha256":write(out/("at-"+key.collection+".json"),rows)}
        except Exception as exc:summary["errors"].append({"at":key.collection,"error":str(exc)})
    for network,n in ch.NETWORKS.items():
        try:
            if live:
                frames,evidence=collection_metadata(n)
                audit=reconcile_dictionary(frames["parameters"]) if network=="smn" else dictionary_audit(network,frames["parameters"])
                hashes={r:v["sha256"] for r,v in evidence.items()}
            else:
                bundle=store.read_details(seed,n.dataset_key)["ch_bundles"][n.dataset_key]
                audit=bundle["audit"];hashes=bundle["metadata_sha256"]
            summary["ch"][network]={"fields":len(audit),"status_counts":{s:sum(r["status"]==s for r in audit.values()) for s in sorted({r["status"] for r in audit.values()})},
                "metadata_sha256":hashes,"sha256":write(out/("ch-"+network+".json"),audit)}
        except Exception as exc:summary["errors"].append({"ch":network,"error":str(exc)})
    for key in COLLECTIONS:
        resolution=key.resolution.value;registry=de_registry(key)
        info={"registered_products":list(registry),"registered_fields":sum(map(len,registry.values()))}
        write(out/("de-"+resolution+"-registry.json"),registry)
        if live:
            try:
                base=kl.BASE+("10_minutes" if resolution=="10min" else resolution)+"/"
                listing,digest=links(base);products=sorted({x.rstrip("/") for x in listing if re.fullmatch(r"[a-z0-9_]+/",x)})
                if resolution in ("monthly","annual") and "climate_indices" in products:
                    children,_=links(base+"climate_indices/")
                    products.remove("climate_indices")
                    products.extend("climate_indices/"+h.rstrip("/") for h in children if re.fullmatch(r"[a-z0-9_]+/",h))
                    products.sort()
                if not products:raise ValueError("No official DWD products")
                with ThreadPoolExecutor(max_workers=4) as pool:
                    evidence=list(pool.map(lambda p:product_census(base,p,registry),products))
                info.update(official_products=products,not_integrated=sorted(set(products)-set(registry)),listing_sha256=digest,
                    representative_headers=sum(e["status"]=="representative_header" for e in evidence),
                    unresolved_headers=[e["product"] for e in evidence if e["status"]!="representative_header"],
                    evidence_sha256=write(out/("de-"+resolution+"-official.json"),evidence))
            except Exception as exc:summary["errors"].append({"de":resolution,"error":str(exc)})
        summary["de"][resolution]=info
    write(out/"summary.json",summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return not summary["errors"]

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--live",action="store_true")
    p.add_argument("--out",type=Path,default=Path("artifacts/r241-census"))
    args=p.parse_args()
    raise SystemExit(0 if run(args.out,args.live) else 1)

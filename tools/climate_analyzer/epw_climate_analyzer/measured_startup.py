"""R2.36 persistent public catalogue candidate.

Only server-owned official metadata is stored. No observations, user state,
arbitrary pickle or class imports. Map catalogue and provider details have
separate bounded records; remote acquisition never runs on a UI thread.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from threading import RLock
from time import time, perf_counter
import json
import math
import os
import sqlite3
import tempfile
import zlib

import numpy as np
import pandas as pd
from . import measured_public_cache as old
from . import measured_integration as at
from . import dwd_universal_ui as de
from . import meteoswiss_ui as ch
from .dwd import Archive as FixedArchive
from .dwd_calendar import Archive as CalendarArchive
from .meteoswiss_networks import NetworkAsset
from .measured_catalogue import build_measured_catalogue
from .byte_cache import pool, MISS, MIB

SCHEMA=1
MAX_RECORD=96*MIB
MAX_DISK=128*MIB
TTL=old.TTL
RETRY=old.PARTIAL_RETRY
CLASSES={"fixed":FixedArchive,"calendar":CalendarArchive,"swiss":NetworkAsset}
TAGS={v:k for k,v in CLASSES.items()}
COLS=("station_id","name","latitude","longitude","elevation_m","state","region",
      "valid_from","valid_to","station_type","is_active","has_global_radiation",
      "has_sunshine","available_resolutions","native_resolutions","network",
      "source_provider","series_kind","calendar")
_lock=RLock()
_executor=None
_future=None
_last_attempt=0.
_last_error=""
_last_seconds=0.
_last_providers={}

def enabled():
    return os.environ.get("IGE_R236_STARTUP")=="1"

def path():
    return Path(os.environ.get("IGE_R236_CATALOGUE",str(Path.home()/".ige"/"climate"/"measured-v1.sqlite")))

def seed_path():
    return Path(__file__).parent/"data"/"measured-v1.sqlite"

def _encode(v):
    if v is None or v is pd.NA or v is pd.NaT:return None
    if isinstance(v,np.generic):return _encode(v.item())
    if isinstance(v,float):return v if math.isfinite(v) else None
    if isinstance(v,(str,int,bool)):return v
    if isinstance(v,(pd.Timestamp,datetime)):return {"@":"timestamp","v":v.isoformat()}
    if isinstance(v,date):return {"@":"date","v":v.isoformat()}
    if type(v) in TAGS:return {"@":TAGS[type(v)],"v":_encode(asdict(v))}
    if isinstance(v,pd.DataFrame):
        if not v.columns.is_unique or not all(isinstance(c,str) for c in v.columns):
            raise ValueError("Unsupported metadata frame schema")
        return {"@":"frame","columns":list(v.columns),"dtypes":[str(d) for d in v.dtypes],
                "rows":[[_encode(x) for x in r] for r in v.itertuples(index=False,name=None)],
                "index":_encode(tuple(v.index)),"index_name":_encode(v.index.name),"attrs":_encode(v.attrs)}
    if isinstance(v,tuple):return {"@":"tuple","v":[_encode(x) for x in v]}
    if isinstance(v,list):return [_encode(x) for x in v]
    if isinstance(v,dict):
        if not all(isinstance(k,str) for k in v):raise ValueError("Unexpected metadata key type")
        return {"@":"dict","v":{k:_encode(x) for k,x in v.items()}}
    raise ValueError("Unsupported public metadata type: "+type(v).__name__)

def _decode(v):
    if isinstance(v,list):return [_decode(x) for x in v]
    if not isinstance(v,dict):return v
    tag=v.get("@")
    if tag=="dict":return {k:_decode(x) for k,x in v["v"].items()}
    if tag=="tuple":return tuple(_decode(x) for x in v["v"])
    if tag=="date":return date.fromisoformat(v["v"])
    if tag=="timestamp":return pd.Timestamp(v["v"])
    if tag in CLASSES:return CLASSES[tag](**_decode(v["v"]))
    if tag=="frame":
        frame=pd.DataFrame([[_decode(x) for x in r] for r in v["rows"]],columns=v["columns"])
        for c,d in zip(v["columns"],v["dtypes"],strict=True):
            # Preserve native string IDs, date ordering and numeric semantics.
            if d!="object":frame[c]=frame[c].astype(d)
        frame.index=pd.Index(_decode(v["index"]),name=_decode(v["index_name"]))
        frame.attrs.update(_decode(v["attrs"]))
        return frame
    raise ValueError("Unknown metadata record tag")

def _pack(value):
    raw=json.dumps(_encode(value),ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
    if len(raw)>MAX_RECORD:raise ValueError("Public metadata record exceeds budget")
    return sha256(raw).hexdigest(),zlib.compress(raw,6)

def _unpack(digest,blob):
    obj=zlib.decompressobj()
    raw=obj.decompress(blob,MAX_RECORD+1)
    if len(raw)>MAX_RECORD or not obj.eof or obj.unused_data or obj.unconsumed_tail:
        raise ValueError("Invalid or oversized catalogue record")
    if sha256(raw).hexdigest()!=digest:raise ValueError("Catalogue record checksum mismatch")
    return _decode(json.loads(raw))

def _metadata(snapshot,provider):
    if provider=="geosphere":
        return {k.collection:v for k,v in snapshot["at_meta"].items()}
    if provider=="dwd":
        return {k.collection:v for k,v in snapshot["de_meta"].items()}
    return snapshot["ch_bundles"][provider]

def write_snapshot(target,snapshot,*,require_complete=True):
    """Atomic replacement; a failed refresh never damages the last good seed."""
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    providers=at.provider_specs()
    if not snapshot["catalogues"] or (require_complete and (snapshot["errors"] or set(snapshot["catalogues"])!=set(providers))):
        raise ValueError("Incomplete official catalogue; last good generation retained")
    if set(snapshot["catalogues"])-set(providers):raise ValueError("Unknown provider")
    compact={k:f.loc[:,[c for c in COLS if c in f]].copy() for k,f in snapshot["catalogues"].items()}
    # Run the existing identity/geometry admission before writing.
    measured=build_measured_catalogue(compact,providers=providers)
    if measured.empty:raise ValueError("Empty admitted catalogue")
    records={"catalogue":_pack(compact)}
    for provider in compact:records[provider]=_pack(_metadata(snapshot,provider))
    generation=sha256(json.dumps({k:v[0] for k,v in records.items()},sort_keys=True).encode()).hexdigest()
    daily_products=sorted({a.product for k,(_,archives) in snapshot.get("de_meta",{}).items()
                            if k.resolution.value=="daily" for a in archives})
    calendar_products={res:sorted({a.product for k,(_,archives) in snapshot.get("de_meta",{}).items()
                            if k.resolution.value==res for a in archives}) for res in ("monthly","annual")}
    hourly_products=sorted({a.product for k,(_,archives) in snapshot.get("de_meta",{}).items()
                            if k.resolution.value=="hourly" for a in archives})
    ten_products=sorted({a.product for k,(_,archives) in snapshot.get("de_meta",{}).items()
                         if k.resolution.value=="10min" for a in archives})
    receipt={"schema":SCHEMA,"id":generation,"fetched_at":time(),"errors":snapshot["errors"],
             "dwd_calendar_products":calendar_products,
             "dwd_daily_products":daily_products,
             "dwd_hourly_products":hourly_products,
             "dwd_10min_products":ten_products,
             "build_seconds":snapshot["build_seconds"],"counts":{k:len(v) for k,v in compact.items()},
             "record_hashes":{k:v[0] for k,v in records.items()}}
    fd,tmp=tempfile.mkstemp(prefix=".measured-",suffix=".sqlite",dir=target.parent);os.close(fd)
    try:
        with sqlite3.connect(tmp) as db:
            db.execute("CREATE TABLE manifest (value TEXT NOT NULL)")
            db.execute("CREATE TABLE records (name TEXT PRIMARY KEY, digest TEXT NOT NULL, payload BLOB NOT NULL)")
            db.execute("INSERT INTO manifest VALUES (?)",(json.dumps(receipt,sort_keys=True),))
            db.executemany("INSERT INTO records VALUES (?,?,?)",[(k,*v) for k,v in records.items()])
        if Path(tmp).stat().st_size>MAX_DISK:raise ValueError("Catalogue disk budget exceeded")
        with open(tmp,"rb") as f:os.fsync(f.fileno())
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return receipt

def _connect(target):
    target=Path(target)
    if not target.is_file() or target.stat().st_size>MAX_DISK:raise ValueError("Missing or oversized local catalogue")
    db=sqlite3.connect(target.resolve().as_uri()+"?mode=ro",uri=True)
    db.execute("PRAGMA query_only=ON")
    return db

def _manifest(db):
    value=json.loads(db.execute("SELECT value FROM manifest").fetchone()[0])
    if value["schema"]!=SCHEMA:raise ValueError("Incompatible catalogue schema")
    hashes=value["record_hashes"]
    if value["id"]!=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest():
        raise ValueError("Catalogue generation mismatch")
    return value

def _record(db,manifest,name):
    digest,blob=db.execute("SELECT digest,payload FROM records WHERE name=?",(name,)).fetchone()
    if digest!=manifest["record_hashes"][name]:raise ValueError("Manifest record mismatch")
    return _unpack(digest,blob)

def read_index(target):
    with _connect(target) as db:
        m=_manifest(db);catalogues=_record(db,m,"catalogue")
    providers=at.provider_specs()
    if set(catalogues)!=set(m["counts"]) or set(catalogues)-set(providers):
        raise ValueError("Catalogue provider manifest mismatch")
    if any(len(f)!=m["counts"][k] for k,f in catalogues.items()):
        raise ValueError("Catalogue count mismatch")
    measured=build_measured_catalogue(catalogues,providers=providers)
    return dict(id=m["id"],created=m["fetched_at"],build_seconds=m["build_seconds"],
                catalogues=catalogues,providers=providers,measured=measured,
                at_meta={},de_meta={},ch_bundles={k:None for k in catalogues if k.startswith("meteoswiss:")},
                errors=m["errors"],disk_path=str(target),manifest=m)

def read_details(snapshot,provider):
    if provider not in snapshot["catalogues"]:raise ValueError("Provider absent from catalogue")
    with _connect(snapshot["disk_path"]) as db:
        m=_manifest(db)
        if m["id"]!=snapshot["id"]:raise ValueError("Catalogue updated; reopen to adopt current generation")
        detail=_record(db,m,provider)
    # Reconstitute only the selected provider's exact existing adapter inputs.
    bound=dict(snapshot,at_meta={},de_meta={},ch_bundles={})
    if provider=="geosphere":
        keys={k.collection:k for k in at.AT_KEYS}
        bound["at_meta"]={keys[k]:v for k,v in detail.items()}
    elif provider=="dwd":
        keys={k.collection:k for k in de.COLLECTIONS}
        bound["de_meta"]={keys[k]:v for k,v in detail.items()}
    else:
        if ch.NETWORKS[detail["network"]].dataset_key!=provider:raise ValueError("Swiss bundle identity mismatch")
        bound["ch_bundles"]={provider:detail}
    return bound

def _index(target,*,with_receipt=False):
    cache=pool("r236_public_catalogue_index",16*MIB,1)
    stat=target.stat();key=(str(target),stat.st_mtime_ns,stat.st_size)
    with cache.build_lock:
        result=cache.get(key);hit=result is not MISS
        if hit:retained=True
        else:
            began=perf_counter()
            result=read_index(target)
            cache.record_build(perf_counter()-began)
            retained=cache.put(key,result)
        if with_receipt:return result,dict(hit=hit,retained=retained,**cache.info())
        return result

def _details(snapshot,provider):
    cache=pool("r236_public_catalogue_details",80*MIB,3)
    key=(snapshot["id"],provider)
    with cache.build_lock:
        hit=cache.get(key)
        if hit is not MISS:return hit
        result=read_details(snapshot,provider)
        # Cache just the provider detail; avoid retaining another full index.
        detail={k:result[k] for k in ("at_meta","de_meta","ch_bundles")}
        cache.put(key,detail);return detail

def restore_selected(snapshot,provider):
    if "disk_path" not in snapshot:return old.restore(snapshot)
    return old.restore(dict(snapshot,**_details(snapshot,provider)))

def _parallel(keys,loader):
    # Bound concurrency per provider; original admission/aggregation still
    # runs in canonical order and receives the original exception per resource.
    values={};errors={}
    with ThreadPoolExecutor(max_workers=2) as workers:
        futures={k:workers.submit(loader,k) for k in keys}
        for k,f in futures.items():
            try:values[k]=f.result()
            except Exception as exc:errors[k]=exc
    def read(k):
        if k in errors:raise errors[k]
        return values[k]
    return read

def build_snapshot():
    timings={}
    def timed(name,fn):
        t=perf_counter()
        try:return fn()
        finally:timings[name]=perf_counter()-t
    snapshot=old.build_snapshot(
        at_loader=lambda:timed("GeoSphere",lambda:at.at_catalogue(loader=_parallel(at.AT_KEYS,lambda k:old.GeoSphereCalendarAdapter().metadata(k)))),
        de_loader=lambda:timed("DWD",lambda:de.browser_catalogue(loader=_parallel(de.COLLECTIONS,lambda k:old.DWDProviderAdapter().bundle(k)))),
        swiss_loader=lambda:timed("MeteoSwiss",lambda:ch.browser_catalogues(loader=_parallel(tuple(ch.NETWORKS),ch.build_bundle))))
    global _last_providers
    _last_providers=timings
    return snapshot

def _refresh(target,builder):
    global _last_error,_last_seconds
    t=perf_counter()
    try:
        snapshot=builder()
        # A partial response may be used only when there is no verified prior
        # catalogue. It is labelled incomplete and retried after cooldown.
        have_prior=False
        for p in (target,seed_path()):
            try:read_index(p);have_prior=True;break
            except Exception:pass
        write_snapshot(target,snapshot,require_complete=have_prior)
        with _lock:_last_error=""
    except Exception as exc:
        with _lock:_last_error=type(exc).__name__+": "+str(exc)
    finally:
        with _lock:_last_seconds=perf_counter()-t

def request_refresh(target=None,builder=None,*,now=None):
    global _executor,_future,_last_attempt
    target=Path(target or path());builder=builder or build_snapshot
    with _lock:
        moment=time() if now is None else now
        if _future is not None and not _future.done():return False
        if _last_attempt and moment-_last_attempt<RETRY:return False
        if _executor is None:_executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="ige-r236-public")
        _last_attempt=moment;_future=_executor.submit(_refresh,target,builder)
        return True

def get_browser_index():
    began=perf_counter();snapshot=None;source="none";local_errors=[];index_cache={}
    for p,label in ((path(),"persistent"),(seed_path(),"bundled")):
        try:snapshot,index_cache=_index(p,with_receipt=True);source=label;break
        except Exception as exc:
            if p.exists():local_errors.append(type(exc).__name__+": "+str(exc))
    age=None if snapshot is None else max(0,time()-snapshot["created"])
    stale=snapshot is None or age>=TTL or bool(snapshot["errors"])
    if snapshot is not None and "dwd" in snapshot["catalogues"]:
        catalog=snapshot["catalogues"]["dwd"]
        if any("daily" in x for x in catalog.get("available_resolutions",()) if isinstance(x,(tuple,list))):
            from .dwd_daily import PRODUCTS
            stale=stale or not set(PRODUCTS)<=set(snapshot["manifest"].get("dwd_daily_products",()))
    if snapshot is not None and "dwd" in snapshot["catalogues"]:
        from .dwd_calendar_products import PRODUCTS as CALENDAR_PRODUCTS
        for res in ("monthly","annual"):
            if any(res in x for x in snapshot["catalogues"]["dwd"].get("available_resolutions",()) if isinstance(x,(tuple,list))):
                stale=stale or not set(CALENDAR_PRODUCTS)<=set(snapshot["manifest"].get("dwd_calendar_products",{}).get(res,()))
    if snapshot is not None and "dwd" in snapshot["catalogues"]:
        catalog=snapshot["catalogues"]["dwd"]
        if any("hourly" in x for x in catalog.get("available_resolutions",()) if isinstance(x,(tuple,list))):
            from .dwd import products_for
            stale=stale or not set(products_for(60))<=set(snapshot["manifest"].get("dwd_hourly_products",()))
    # Old compatible seed stays visible while newly admitted products are
    # acquired by the existing nonblocking refresh. No provider work on typing.
    if snapshot is not None and "dwd" in snapshot["catalogues"]:
        catalog=snapshot["catalogues"]["dwd"]
        has_ten=any("10min" in x for x in catalog.get("available_resolutions",()) if isinstance(x,(tuple,list)))
        if has_ten:
            from .dwd import products_for
            stale=stale or not set(products_for(10))<=set(snapshot["manifest"].get("dwd_10min_products",()))
    if stale:request_refresh()
    with _lock:running=_future is not None and not _future.done();error=_last_error
    return snapshot,dict(source=source,snapshot_id=None if snapshot is None else snapshot["id"],
        age_seconds=age,stale=stale,refresh_running=running,refresh_error=error,
        local_errors=local_errors,elapsed_seconds=perf_counter()-began,
        refresh_seconds=_last_seconds,provider_seconds=dict(_last_providers),
        index_cache=index_cache)

def browser_snapshot(st):
    if not enabled():return old.get_snapshot()
    snapshot,receipt=get_browser_index()
    from .i18n import get_locale
    lang=get_locale(st.session_state)
    messages={
        "en":("Preparing official station catalogue…","Catalogue age","Refresh running","Refresh incomplete; previous catalogue retained","No local catalogue yet; provider acquisition is in progress."),
        "de":("Offizieller Stationskatalog wird vorbereitet…","Katalogalter","Aktualisierung läuft","Aktualisierung unvollständig; vorheriger Katalog bleibt erhalten","Noch kein lokaler Katalog; Anbieter werden abgefragt."),
        "es":("Preparando el catálogo oficial…","Antigüedad del catálogo","Actualización en curso","Actualización incompleta; se conserva el catálogo anterior","Todavía no hay catálogo local; consultando proveedores."),
        "ru":("Подготовка официального каталога станций…","Возраст каталога","Обновление выполняется","Обновление не завершено; предыдущий каталог сохранён","Локального каталога пока нет; выполняются запросы к поставщикам.")}
    l=messages.get(lang,messages["en"])
    if snapshot is None:
        @st.fragment(run_every=1)
        def waiting():
            current,info=get_browser_index()
            if current is not None:st.rerun()
            st.info(l[4] if info["refresh_running"] else l[0])
            if info["refresh_error"]:st.warning(info["refresh_error"])
        waiting()
    else:
        st.caption(f"{l[1]}: {receipt['age_seconds']/3600:.1f} h"+(" · "+l[2] if receipt["refresh_running"] else ""))
        if receipt["refresh_error"]:st.warning(l[3]+": "+receipt["refresh_error"])
    if os.environ.get("IGE_R236_BROWSER")=="1":
        with st.container(key="_r236_startup_receipt"):st.text(json.dumps(receipt,sort_keys=True))
    return snapshot,receipt

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--seed",type=Path,required=True)
    args=parser.parse_args()
    snapshot=build_snapshot()
    result=write_snapshot(args.seed,snapshot)
    print(json.dumps({**result,"provider_seconds":_last_providers,"disk_bytes":args.seed.stat().st_size},sort_keys=True))

if __name__=="__main__":main()

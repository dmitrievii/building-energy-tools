"""R2.35A: single-flight public metadata snapshot, no observations or user state.

Provider acquisition is independent and parallel at country granularity.
A snapshot owns only official metadata/archives and the compact catalogue.
Adapters are reconstructed per script; no mutable adapter is cached.
"""
from concurrent.futures import ThreadPoolExecutor
from time import monotonic,perf_counter
from uuid import uuid4
from .byte_cache import pool,MISS,MIB
from .measured_catalogue import build_measured_catalogue
from . import measured_integration as integration
from . import dwd_universal_ui as dwd
from . import meteoswiss_ui as swiss
from .geosphere_calendar import GeoSphereCalendarAdapter
from .dwd_provider import DWDProviderAdapter

BUDGET=96*MIB
TTL=18*60*60
PARTIAL_RETRY=60
KEY="official-at-de-ch-v1"

def _at():
    # Deliberately bypass the old per-resource session cache. This snapshot
    # owns the metadata, so loading a climate cannot evict/re-fetch it.
    return integration.at_catalogue(loader=lambda key:GeoSphereCalendarAdapter().metadata(key))

def _de():
    return dwd.browser_catalogue(loader=lambda key:DWDProviderAdapter().bundle(key))

def _ch():
    return swiss.browser_catalogues(loader=swiss.build_bundle)

def build_snapshot(at_loader=_at,de_loader=_de,swiss_loader=_ch):
    began=perf_counter();sources={};errors={};catalogues={}
    with ThreadPoolExecutor(max_workers=3,thread_name_prefix="measured-catalogue") as workers:
        futures={name:workers.submit(loader) for name,loader in
                 (("GeoSphere",at_loader),("DWD",de_loader),("MeteoSwiss",swiss_loader))}
        for name,future in futures.items():
            try:sources[name]=future.result()
            except Exception as exc:errors[name]=str(exc)
    at_meta={};de_meta={};ch_bundles={}
    for name in ("GeoSphere","DWD"):
        if name not in sources:continue
        rows,adapter,err=sources[name]
        errors.update({name+" "+key:value for key,value in err.items()})
        if rows is None or rows.empty or adapter is None:continue
        if name=="GeoSphere":
            catalogues["geosphere"]=rows;at_meta=dict(adapter._metadata)
        else:
            catalogues["dwd"]=rows;de_meta=dict(adapter._catalogues)
    if "MeteoSwiss" in sources:
        rows,ch_bundles,err=sources["MeteoSwiss"]
        catalogues.update(rows)
        errors.update({"MeteoSwiss "+key:value for key,value in err.items()})
    providers=integration.provider_specs()
    # An empty/partial provider must not be silently represented as complete.
    for key in providers:
        if key not in catalogues:errors.setdefault(key,"No admitted catalogue")
    measured=build_measured_catalogue(catalogues,providers=providers)
    return dict(id=uuid4().hex,created=monotonic(),build_seconds=perf_counter()-began,
                catalogues=catalogues,providers=providers,measured=measured,at_meta=at_meta,
                de_meta=de_meta,ch_bundles=ch_bundles,errors=errors)

def get_snapshot(cache=None,builder=build_snapshot):
    if cache is None:cache=pool("r235a_public_measured_catalogue",BUDGET,1,TTL)
    started=perf_counter()
    with cache.build_lock:
        # Retry partial source failures after a short cooldown; do not cache
        # failures for the normal 18-hour successful-metadata TTL.
        cache.pop_if(KEY,lambda x:bool(x["errors"]) and monotonic()-x["created"]>=PARTIAL_RETRY)
        with cache.lock:
            snapshot=cache.get(KEY);generation=cache.generation
        hit=snapshot is not MISS
        if not hit:
            t=perf_counter()
            snapshot=builder()
            cache.record_build(perf_counter()-t)
            retained=cache.put(KEY,snapshot,generation=generation)
        else:retained=True
        info=cache.info()
    return snapshot,dict(snapshot_id=snapshot["id"],hit=hit,retained=retained,
        elapsed_seconds=perf_counter()-started,build_seconds=snapshot["build_seconds"],
        builds=info["builds"],estimated_bytes=info["estimated_bytes"],budget_bytes=info["budget_bytes"],
        errors=len(snapshot["errors"]),entries=info["entries"])

def restore(snapshot):
    def at_loader(*,resource_id,timeout_s):
        key=next((k for k in snapshot["at_meta"] if k.collection==resource_id),None)
        if key is None:raise ValueError("GeoSphere resource not admitted")
        return snapshot["at_meta"][key]
    at=GeoSphereCalendarAdapter(metadata_loader=at_loader,calendar_metadata_loader=at_loader)
    at._metadata=dict(snapshot["at_meta"])
    de=DWDProviderAdapter(catalogue_loader=snapshot["de_meta"].__getitem__)
    de._catalogues=dict(snapshot["de_meta"])
    # Compact per-station index is derived once on snapshot construction by
    # existing catalogue builders; avoid scanning every resource on a rerun.
    for key,adapter in (("geosphere",at),("dwd",de)):
        frame=snapshot["catalogues"].get(key)
        if frame is not None:
            adapter._r235a_station_resolutions=dict(zip(frame.station_id.astype(str),frame.available_resolutions))
    return snapshot["catalogues"],snapshot["providers"],at,de,snapshot["ch_bundles"],snapshot["errors"]

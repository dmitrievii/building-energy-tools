"""Q real snapshot qualification: exact distribution, full EPW group round-trip, resources."""
import json,os,resource,statistics,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from epw_climate_analyzer.geographic_distribution import installed_index,digest
from epw_climate_analyzer.geographic_search import search_places
from epw_climate_analyzer.geographic_presentation import localize_places
from epw_climate_analyzer.geographic_targets import rank_stations,climates_for_ranked_groups,DISTANCE
from epw_climate_analyzer.station_group_snapshot import load_station_group_snapshot,load_station_group_snapshot_manifest
from epw_climate_analyzer.catalog_runtime import load_production_station_catalog

def main():
    out=Path("/tmp/r224-q")
    bundle=Path(sys.argv[1])
    start=time.perf_counter()
    before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    path=installed_index(bundle)
    install_s=time.perf_counter()-start
    meta=json.loads((bundle/"manifest.json").read_text())
    assert digest(path)==meta["database_sha256"]
    queries=[("Москва","RU",524901),("Moscow","RU",524901),("Moskau","RU",524901),
             ("Wien","AT",2761369),("Вена","AT",2761369),("München","DE",2867714),
             ("Munchen","DE",2867714),("北京","CN",1816670),("Грац","AT",2778067),
             ("Варшава","PL",756135),("Roma","IT",3169070)]
    samples=[]
    for _ in range(5):
        for q,cc,gid in queries:
            t=time.perf_counter()
            hits=search_places(q,path=path,country_code=cc)
            assert any(x.geonameid==gid for x in hits)
            for loc in ("en","de","es","ru"):
                labels=localize_places(hits,locale=loc,path=path)
                assert [x.place.geonameid for x in labels]==[x.geonameid for x in hits]
            samples.append((time.perf_counter()-t)*1000)
    # Include broad, unfiltered autocomplete prefixes separately.
    broad=[]
    for q in ("Ma","Mo","Sa","Ne","Lo","Мо","北京"):
        t=time.perf_counter();search_places(q,path=path,limit=12)
        broad.append(dict(query=q,ms=(time.perf_counter()-t)*1000))
    rss_delta_mib=(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss-before)/1024
    m=load_station_group_snapshot_manifest()
    groups=load_station_group_snapshot(m.catalog_version,m.catalog_sha256)
    catalog=load_production_station_catalog()
    cases=[]
    for q,cc,gid in queries:
        hit=next(x for x in search_places(q,path=path,country_code=cc) if x.geonameid==gid)
        ranked=rank_stations(groups,hit.latitude,hit.longitude,id_column="station_group_id")
        variants=climates_for_ranked_groups(catalog,ranked)
        assert ranked[DISTANCE].is_monotonic_increasing and ranked.station_group_id.is_unique
        assert len(variants)==int(ranked.climate_count.sum()),(q,len(variants),ranked.climate_count.sum())
        assert variants[DISTANCE].is_monotonic_increasing
        cases.append(dict(query=q,groups=len(ranked),variants=len(variants),nearest_km=float(ranked.iloc[0][DISTANCE])))
    p95=sorted(samples)[int(.95*(len(samples)-1))]
    result=dict(database_sha256=meta["database_sha256"],places=meta["places"],aliases=meta["aliases"],
        raw_bytes=path.stat().st_size,compressed_bytes=sum(p["bytes"] for p in meta["parts"]),
        install_seconds=install_s,search_p95_ms=p95,broad_prefix=broad,peak_rss_delta_mib=rss_delta_mib,
        cases=cases,thresholds=dict(search_p95_ms=500,broad_max_ms=1500,peak_rss_delta_mib=96,install_seconds=90))
    (out/"qualification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    assert p95<=500 and max(x["ms"] for x in broad)<=1500
    assert rss_delta_mib<=96 and install_s<=90
if __name__=="__main__":main()

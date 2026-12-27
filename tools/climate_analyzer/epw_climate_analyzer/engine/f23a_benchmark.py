"""Opt-in live benchmark; never runs during application startup."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from time import perf_counter
import numpy as np
from .f1_sources import SignalRequest, catalog_url, catalog_path, subset_url, download, pooled_download, decode_point

def run(latitude, longitude, workers=(1, 4, 8), years=(2002, 2050), variables=("huss", "tasmin", "rsds")):
    import urllib3
    request = SignalRequest(latitude, longitude)
    jobs = []
    for year in years:
        scenario = "historical" if year <= 2014 else request.scenario
        for variable in variables:
            raw = download(catalog_url(request, scenario, variable))
            path = catalog_path(raw, request, scenario, year, variable)
            jobs.append((year, variable, subset_url(request, path, year, variable)))
    baseline = {}
    reports = []
    for method, counts in (("urllib", (1, 4)), ("pooled", workers)):
        for count in counts:
            pool = urllib3.PoolManager(num_pools=1, maxsize=count, block=True)
            def fetch(job):
                year, variable, url = job
                start = perf_counter()
                try:
                    raw = download(url) if method == "urllib" else pooled_download(pool, url)
                    values, months, metadata = decode_point(raw, variable, year, request)
                    return {"job": [year, variable], "seconds": perf_counter()-start,
                            "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                            "grid": metadata["grid"], "values": values, "months": months}
                except Exception as exc:
                    return {"job": [year, variable], "error": str(exc), "seconds": perf_counter()-start}
            start = perf_counter()
            try:
                with ThreadPoolExecutor(max_workers=count) as executor:
                    rows = list(executor.map(fetch, jobs))
            finally:
                pool.clear()
            elapsed = perf_counter()-start
            for row in rows:
                if "error" in row:
                    continue
                key = tuple(row["job"])
                values, months = row.pop("values"), row.pop("months")
                if method == "urllib" and count == 1:
                    baseline[key] = (values, months, row["grid"])
                ref = baseline.get(key)
                row["equivalent"] = bool(ref is not None and np.array_equal(values, ref[0])
                    and np.array_equal(months, ref[1]) and row["grid"] == ref[2])
            reports.append({"method": method, "workers": count, "seconds": elapsed,
                            "qualified": all(row.get("equivalent", False) for row in rows), "rows": rows})
    return {"request": request.to_dict(), "runs": reports}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.latitude, args.longitude), indent=2))

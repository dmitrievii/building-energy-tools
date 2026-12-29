"""IGE F2.5A: live, fail-closed qualification of advertised multi-year NCSS.

No guessed aggregation endpoint, no version substitution, no production routing.
The benchmark compares the same provider's yearly point subsets with a single
multi-year subset per contiguous scenario/variable span.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from epw_climate_analyzer.engine.f1_sources import (
    ROOT, SPECS, SignalRequest, catalog_url, catalog_path, decode_point,
    decode_point_window, subset_url,
)
from epw_climate_analyzer.engine.model_sources import monthly_nex_signals

CITIES = {"Graz": (47.0707, 15.4395), "Dubai": (25.2048, 55.2708),
          "Singapore": (1.3521, 103.8198), "Helsinki": (60.1699, 24.9384),
          "Cape Town": (-33.9249, 18.4241)}
MAX_BODY = 2 * 1024**2


def spans(request):
    groups = {}
    for scenario, year, var in request.jobs:
        years = groups.setdefault((scenario, var), [])
        if not years or year != years[-1][-1] + 1:
            years.append([year])
        else:
            years[-1].append(year)
    return [(s, v, ys[0], ys[-1]) for (s, v), runs in groups.items() for ys in runs]


def advertised_aggregate(raw, request, scenario, var):
    """Only explicitly versioned aggregate datasets in the same source family.

    Unversioned aggregation is not assumed to be a v2-only concatenation.
    The actual selected values must subsequently match *every* annual sample.
    """
    prefix = f"AMES/NEX/GDDP-CMIP6/{request.model}/{scenario}/{request.member}/{var}/"
    root = ET.fromstring(raw)
    candidates = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] != "dataset":
            continue
        path = node.get("urlPath", "")
        name = node.get("name", "")
        if not path.startswith(prefix) or not re.fullmatch(r"[A-Za-z0-9_./-]+", path):
            continue
        if ".." in path.split("/") or "/" in path[len(prefix):]:
            continue
        if not re.search(r"(?<![\d.])v2\.0(?![\d]|\.\d)", path + " " + name, re.I):
            continue
        if re.search(r"_\d{4}_v2\.0\.nc$", path):
            continue
        candidates.append(path)
    return sorted(set(candidates))


def aggregate_url(request, path, first, last, var):
    return f"{ROOT}/ncss/grid/{path}?" + urlencode({
        "var": var, "latitude": f"{request.latitude:.6f}",
        "longitude": f"{request.longitude:.6f}",
        "time_start": f"{first}-01-01T00:00:00Z",
        "time_end": f"{last}-12-31T23:59:59Z",
        "accept": "netcdf3", "addLatLon": "true"})


class Recorder:
    """Cold, uncached application-level HTTP attempts; retain bytes and timing."""
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.receipts = []

    def fetch(self, url, phase):
        start = time.monotonic()
        row = {"phase": phase, "url": url}
        try:
            with urlopen(Request(url, headers={"User-Agent": "IGE-F2.5A-qualification"}), timeout=45) as response:
                raw = response.read(MAX_BODY + 1)
                row["http_status"] = response.status
                row["final_url"] = response.geturl()
                if response.status != 200 or not raw or len(raw) > MAX_BODY:
                    raise ValueError("RESPONSE_SIZE_OR_STATUS")
            digest = sha256(raw).hexdigest()
            (self.directory / digest).write_bytes(raw)
            row.update(bytes=len(raw), sha256=digest)
            return raw
        except Exception as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            row["seconds"] = time.monotonic() - start
            self.receipts.append(row)


def signals(request, arrays):
    frames = []
    grids = {tuple(proof["grid"]) for _, _, proof in arrays.values()}
    if len(grids) != 1 or set(arrays) != set(request.jobs):
        raise ValueError("MIXED_GRID_OR_INCOMPLETE_JOB_CENSUS")
    for s, y in sorted({(s, y) for s, y, v in request.jobs}):
        f = pd.DataFrame({v: arrays[s, y, v][0] for v in SPECS})
        f["month"] = arrays[s, y, "tas"][1]
        f["year"] = y
        if (f.tasmin > f.tasmax).any() or np.max(np.abs(f.tas-(f.tasmin+f.tasmax)/2)) > 5e-5:
            raise ValueError("MIDRANGE_CONTRACT_FAILED")
        f["c"] = f.tas - 273.15
        f["dtr"] = f.tasmax - f.tasmin
        frames.append(f)
    all_rows = pd.concat(frames)
    return monthly_nex_signals(
        all_rows[all_rows.year.between(*request.reference_window)],
        all_rows[all_rows.year.between(*request.future_window)])


def compare(request, annual, aggregate):
    if set(annual) != set(request.jobs) or set(aggregate) != set(annual):
        raise ValueError("INCOMPLETE_JOB_CENSUS")
    errors = {}
    for key in annual:
        a, am, ap = annual[key]
        b, bm, bp = aggregate[key]
        if ap != bp or not np.array_equal(am, bm) or a.shape != b.shape:
            raise ValueError(f"SOURCE_IDENTITY_CHANGED_{key}")
        errors[key[2]] = max(errors.get(key[2], 0.), float(np.max(np.abs(a-b))))
    if any(errors.values()):
        raise ValueError(f"DAILY_VALUE_DIFFERENCE_{errors}")
    if signals(request, annual) != signals(request, aggregate):
        raise ValueError("MONTHLY_SIGNAL_OR_SORTED_DISTRIBUTION_CHANGED")
    return {"annual_variable_series": len(annual), "daily_values": len(annual)*365,
            "daily_max_abs_by_variable": errors, "monthly_signals_exact": True}


def qualify(request, recorder):
    report = {"request": request.to_dict(), "status": "NOT_QUALIFIED",
              "planned_annual_requests": len(request.jobs),
              "planned_aggregate_requests": len(spans(request)),
              "timing_protocol": "4 workers per lane, uncached client, no retry; shared catalog phase excluded from lane wall time; upstream cache state unknown"}
    try:
        catalogs, paths = {}, {}
        missing = []
        for s, v in sorted({(s, v) for s, _, v in request.jobs}):
            raw = recorder.fetch(catalog_url(request, s, v), "catalog")
            for bs, y, bv in request.jobs:
                if (bs, bv) == (s, v):
                    catalog_path(raw, request, s, y, v)
            catalogs[s, v] = raw
            options = advertised_aggregate(raw, request, s, v)
            if len(options) != 1:
                missing.append({"scenario": s, "variable": v, "candidates": options})
            else:
                paths[s, v] = options[0]
        if missing:
            report.update(status="NO_UNAMBIGUOUS_VERSIONED_AGGREGATION", missing=missing)
            return report
        annual, aggregate = {}, {}
        started = time.monotonic()
        def annual_job(job):
            s, y, v = job
            path = catalog_path(catalogs[s, v], request, s, y, v)
            return job, decode_point(recorder.fetch(subset_url(request, path, y, v),
                                                   "annual"), v, y, request)
        with ThreadPoolExecutor(max_workers=4) as pool:
            annual.update(pool.map(annual_job, request.jobs))
        report["annual_seconds"] = time.monotonic()-started
        started = time.monotonic()
        def aggregate_job(span):
            s, v, first, last = span
            raw = recorder.fetch(aggregate_url(request, paths[s, v], first, last, v), "aggregate")
            values, months, proof = decode_point_window(raw, v, first, last, request)
            return {(s, y, v): (values[(y-first)*365:(y-first+1)*365],
                                 months[(y-first)*365:(y-first+1)*365], proof)
                    for y in range(first, last+1)}
        with ThreadPoolExecutor(max_workers=4) as pool:
            for series in pool.map(aggregate_job, spans(request)):
                aggregate.update(series)
        report["aggregate_seconds"] = time.monotonic()-started
        report["equivalence"] = compare(request, annual, aggregate)
        report["status"] = ("QUALIFIED_FOR_TESTED_REQUEST" if report["aggregate_seconds"] < report["annual_seconds"]
                            and len(spans(request)) < len(request.jobs) else "EQUIVALENT_NO_SPEED_GAIN")
    except Exception as exc:
        report.update(status="BLOCKED_OR_REJECTED", error=f"{type(exc).__name__}: {exc}")
    finally:
        report["receipts"] = recorder.receipts
        report["attempt_counts"] = {p: sum(r["phase"] == p for r in recorder.receipts)
                                    for p in ("catalog", "annual", "aggregate")}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city", choices=CITIES, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--require-qualified", action="store_true")
    args = parser.parse_args()
    recorder = Recorder(args.output / "responses")
    report = qualify(SignalRequest(*CITIES[args.city]), recorder)
    report["city"] = args.city
    (args.output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(json.dumps({k: v for k, v in report.items() if k != "receipts"}, indent=2))
    if args.require_qualified and report["status"] != "QUALIFIED_FOR_TESTED_REQUEST":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

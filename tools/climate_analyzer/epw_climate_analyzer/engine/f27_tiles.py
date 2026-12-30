"""Local, SHA-pinned Atlas monthly tas difference tiles. No network path."""
from __future__ import annotations

import io
import json
import os
import re
from hashlib import sha256
from pathlib import Path
import numpy as np

SCHEMA = "IGE_F27_ATLAS_MONTHLY_TAS_v1"
DOI = "10.24381/cds.h35hb680"
SOURCE = "https://cds.climate.copernicus.eu/datasets/multi-origin-c3s-atlas"
SCENARIOS = ("ssp126", "ssp245", "ssp370", "ssp585")
PERIODS = {"2030": (2021, 2040), "2050": (2041, 2060), "2080": (2081, 2100)}
REFERENCE = (1995, 2014)
SIDE = 30


class CoverageMissing(ValueError):
    pass


def digest(body):
    return sha256(body).hexdigest()


def json_bytes(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def grid(lat, lon):
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    if (lat.ndim != 1 or lon.ndim != 1 or len(lat) not in (180,181) or len(lon) != 360
            or not np.isfinite(lat).all() or not np.isfinite(lon).all()
            or not np.allclose(np.diff(lat), 1, atol=1e-8, rtol=0)
            or not np.allclose(np.diff(lon), 1, atol=1e-8, rtol=0)
            or lat[0] < -90 or lat[-1] > 90 or lat[0] > -89.5 or lat[-1] < 89.5
            or lon[0] < -180 or lon[0] > -179 or lon[-1] >= 180):
        raise ValueError("F27_EXPECTED_COMPLETE_ORDERED_ONE_DEGREE_GRID")
    return lat, lon


def publish(directory, lat, lon, delta, *, scenario, period, provenance):
    """Publish a complete combination atomically (manifest last). NaN = absent."""
    lat, lon = grid(lat, lon)
    delta = np.asarray(delta, dtype="<f8")
    if scenario not in SCENARIOS or period not in PERIODS:
        raise ValueError("F27_UNSUPPORTED_SCENARIO_OR_PERIOD")
    if delta.shape != (12, len(lat), len(lon)) or np.isinf(delta).any():
        raise ValueError("F27_TILE_MONTH_OR_GRID_CENSUS")
    if not provenance.get("original_sha256") or not provenance.get("model"):
        raise ValueError("F27_SOURCE_RECEIPTS_REQUIRED")
    root = Path(directory) / scenario / period
    root.mkdir(parents=True, exist_ok=True)
    entries = {}
    for i in range(0,len(lat),SIDE):
        for j in range(0,len(lon),SIDE):
            values = np.ascontiguousarray(delta[:,i:i+SIDE,j:j+SIDE])
            buf = io.BytesIO()
            np.save(buf, values, allow_pickle=False)
            body = buf.getvalue()
            name = digest(body)+".npy"
            tmp = root/(name+".tmp")
            tmp.write_bytes(body); os.replace(tmp,root/name)
            entries[f"{i}:{j}"] = {"name": name, "bytes": len(body), "sha256": digest(body),
                                    "complete_cells": int(np.isfinite(values).all(axis=0).sum())}
    manifest = {"schema": SCHEMA, "source": SOURCE, "doi": DOI, "scenario": scenario,
        "reference_window": list(REFERENCE), "future_window": list(PERIODS[period]),
        "lat": lat.tolist(), "lon": lon.tolist(), "tiles": entries, "provenance": provenance,
        "complete_cells": sum(v["complete_cells"] for v in entries.values()), "grid_cells": len(lat)*len(lon)}
    body = json_bytes(manifest)
    tmp = root/"manifest.tmp"; tmp.write_bytes(body); os.replace(tmp,root/"manifest.json")
    return digest(body), manifest


def point(site, scenario, period, directory=None, expected_manifest_sha256=None):
    if scenario not in SCENARIOS or period not in PERIODS:
        raise ValueError("F27_UNSUPPORTED_SCENARIO_OR_PERIOD")
    configured = directory or os.environ.get("IGE_F27_ATLAS_DIR")
    if not configured:
        raise CoverageMissing("F27_ATLAS_DATABASE_NOT_INSTALLED")
    root = Path(configured)/scenario/period
    try:
        body = (root/"manifest.json").read_bytes()
    except FileNotFoundError as exc:
        raise CoverageMissing("F27_NO_COVERAGE_FOR_SCENARIO_PERIOD") from exc
    if len(body) > 1024*1024:
        raise ValueError("F27_MANIFEST_SIZE")
    if directory is None:
        pins = json.loads(os.environ.get("IGE_F27_ATLAS_MANIFESTS","{}"))
        expected_manifest_sha256 = pins.get(scenario+"/"+period)
        if not expected_manifest_sha256:
            raise CoverageMissing("F27_ATLAS_MANIFEST_NOT_PINNED")
    if expected_manifest_sha256 is not None and digest(body)!=expected_manifest_sha256:
        raise ValueError("F27_MANIFEST_HASH_MISMATCH")
    m = json.loads(body)
    if (m["schema"],m["doi"],m["scenario"],m["reference_window"],m["future_window"]) != (
            SCHEMA,DOI,scenario,list(REFERENCE),list(PERIODS[period])):
        raise ValueError("F27_MANIFEST_CONTRACT")
    if directory is None:
        proof=m["provenance"]
        originals=proof.get("original_sha256",{})
        if (proof.get("license")!="CC-BY-4.0" or not proof.get("dataset_version")
                or not proof.get("model") or not proof.get("member")
                or set(originals)!={"historical",scenario}
                or any(not re.fullmatch(r"[a-f0-9]{64}",str(v)) for v in originals.values())):
            raise ValueError("F27_PRODUCTION_ORIGINAL_SOURCE_RECEIPTS_REQUIRED")
    lat, lon = grid(m["lat"],m["lon"])
    expected_keys={f"{i}:{j}" for i in range(0,len(lat),SIDE) for j in range(0,len(lon),SIDE)}
    if (set(m["tiles"])!=expected_keys or m["grid_cells"]!=len(lat)*len(lon)
            or m["complete_cells"]!=sum(e["complete_cells"] for e in m["tiles"].values())
            or not 0<=m["complete_cells"]<=m["grid_cells"]):
        raise ValueError("F27_MANIFEST_TILE_CENSUS")
    y,x = map(float,site)
    if not np.isfinite([y,x]).all() or not -90 <= y <= 90 or not -180 <= x <= 180:
        raise ValueError("F27_SITE_DOMAIN")
    i = int(np.argmin(abs(lat-y))); j = int(np.argmin(abs((lon-x+180)%360-180)))
    a,b = i//SIDE*SIDE,j//SIDE*SIDE
    entry = m["tiles"][f"{a}:{b}"]
    if entry["name"] != entry["sha256"]+".npy" or len(entry["sha256"]) != 64:
        raise ValueError("F27_UNSAFE_TILE_NAME")
    raw = (root/entry["name"]).read_bytes()
    if len(raw) != entry["bytes"] or len(raw)>100000 or digest(raw)!=entry["sha256"]:
        raise ValueError("F27_TILE_HASH_OR_SIZE")
    values = np.load(io.BytesIO(raw),allow_pickle=False)
    if values.dtype != np.dtype("<f8") or values.shape != (12,min(SIDE,len(lat)-a),min(SIDE,len(lon)-b)):
        raise ValueError("F27_TILE_SHAPE_OR_DTYPE")
    if int(np.isfinite(values).all(axis=0).sum()) != entry["complete_cells"]:
        raise ValueError("F27_TILE_COVERAGE_CENSUS")
    delta = values[:,i-a,j-b]
    if not np.isfinite(delta).all():
        raise CoverageMissing("F27_INCOMPLETE_NEAREST_GRID_CELL")
    return {"schema": SCHEMA, "site": list(site), "grid_cell": [float(lat[i]),float(lon[j])],
        "scenario": scenario, "reference_window": m["reference_window"], "future_window": m["future_window"],
        "delta_K": delta.tolist(), "manifest_sha256": digest(body), "tile_sha256": digest(raw),
        "source": SOURCE, "doi": DOI, "provenance": m["provenance"],
        "complete_cells": m["complete_cells"], "grid_cells": m["grid_cells"]}

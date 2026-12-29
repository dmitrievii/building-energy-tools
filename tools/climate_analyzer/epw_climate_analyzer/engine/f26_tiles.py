"""Experimental offline tile operators; not an admitted production source.

Keep daily temperature midranges and monthly sums for other variables.
No quantisation, interpolation or substitution of source models.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .f1_sources import SPECS
from .model_sources import monthly_nex_signals

MONTH = np.repeat(np.arange(1, 13), (31,28,31,30,31,30,31,31,30,31,30,31))
FIELDS = ("dtr", "huss", "pr", "rsds", "rlds", "sfcWind", "hurs")


def build_annual_tile(values):
    """Input admitted daily arrays (365, latitude, longitude), float64."""
    if set(values) != set(SPECS):
        raise ValueError("F26_VARIABLE_CENSUS")
    a = {k: np.asarray(v, dtype=np.float64) for k,v in values.items()}
    shape = a["tas"].shape
    if len(shape) != 3 or shape[0] != 365 or any(v.shape != shape for v in a.values()):
        raise ValueError("F26_TILE_SHAPE")
    for k,v in a.items():
        _, lo, hi = SPECS[k]
        if not np.isfinite(v).all() or np.any(v < lo) or np.any(v > hi):
            raise ValueError("F26_DOMAIN_"+k)
    if np.any(a["huss"] >= 1) or np.any(a["tasmin"] > a["tasmax"]) or np.max(
            np.abs(a["tas"]-(a["tasmin"]+a["tasmax"])/2)) > 5e-5:
        raise ValueError("F26_PHYSICAL_ADMISSION")
    a["dtr"] = a["tasmax"]-a["tasmin"]
    # Preserve the exact daily operands to reproduce the original reduction order.
    return {"c": a["tas"]-273.15, **{k:a[k] for k in FIELDS}}


def point_frame(tile, i, j):
    if set(tile) != {"c", *FIELDS}:
        raise ValueError("F26_TILE_FIELDS")
    return pd.DataFrame({"month": MONTH, **{k:v[:,i,j] for k,v in tile.items()}})


def period_signals(reference_tiles, future_tiles, i, j):
    """Caller must verify source identity, calendar, grid and year census."""
    if not 10 <= len(reference_tiles) <= 30 or not 10 <= len(future_tiles) <= 30:
        raise ValueError("F26_PERIOD_CENSUS")
    h = pd.concat([point_frame(t,i,j) for t in reference_tiles], ignore_index=True)
    f = pd.concat([point_frame(t,i,j) for t in future_tiles], ignore_index=True)
    return monthly_nex_signals(h,f)

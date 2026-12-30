"""F2.7 temperature-only scenario transfer. No NASA acquisition or F1 morph."""
from __future__ import annotations

import csv
import io
import numpy as np
from .f1_base import SURFACE, water_es, water_dew
from .f1 import check_state
from .future import T, TD, RH, Q, P
from .epw import EPW_BOUNDS, EPW_FIELDS
from .thermodynamics import e_from_q, q_from_e, state_from_vapour

CONTRACT = "IGE_F27_QUICK_TEMPERATURE_DELTA_v1"


def morph(base, signal):
    """Transfer monthly mean tas differences, not daily extremes or new events."""
    if list(base.identity["signal_site"]) != signal["site"]:
        raise ValueError("F27_SIGNAL_SITE_MISMATCH")
    delta = np.asarray(signal["delta_K"], dtype=float)
    if delta.shape != (12,) or not np.isfinite(delta).all():
        raise ValueError("F27_INCOMPLETE_MONTHLY_SIGNAL")
    f = base.data.copy(deep=True)
    months = base.request.local_starts.month.to_numpy()
    t0 = f[T].to_numpy()
    q0, p0 = base.vapour_state()
    rh = (f[RH].to_numpy().copy() if base.vapour_authority == "RH"
          else 100 * e_from_q(q0, p0) / water_es(t0, base.water_curve))
    # Only floating point rounding (not physical supersaturation) is admitted.
    if np.any(rh > 100 + 1e-10) or np.any(rh <= 0):
        raise ValueError("F27_UNADMITTED_BASE_WATER_STATE")
    rh = np.minimum(rh, 100.)
    t = t0 + delta[months - 1]
    e = rh/100 * water_es(t, base.water_curve)
    if base.pressure_contract == SURFACE:
        q, p = state_from_vapour(t, e, f[P].to_numpy())
    else:
        p = f[P].to_numpy().copy()
        q = q_from_e(e, p)
    f[T], f[TD], f[RH], f[P], f[Q] = t, water_dew(e, base.water_curve), rh, p, q
    f["humidity_ratio_g_kg"] = 1000*q/(1-q)
    for k, (lo, hi) in EPW_BOUNDS.items():
        v = f[k].to_numpy()
        if not np.isfinite(v).all() or np.any((v < lo) | (v > hi)):
            raise ValueError("F27_PHYSICAL_DOMAIN_" + k)
    if np.any(f[TD] > f[T]+1e-8):
        raise ValueError("F27_DEWPOINT_ABOVE_T")
    diagnostics = check_state(f, base.water_curve)
    diagnostics["monthly"] = [
        {"month": m, "delta_K": float(delta[m-1]),
         "actual_delta_K": float((t-t0)[months == m].mean())}
        for m in range(1, 13)]
    if any(abs(x["delta_K"]-x["actual_delta_K"]) > 1e-10 for x in diagnostics["monthly"]):
        raise ValueError("F27_MONTHLY_DELTA_LOST")
    # Retain all original non-morphed EPW columns including missing-value
    # flags, rain depths and accumulation duration. No reconstruction.
    rows = list(csv.reader(io.StringIO(base.epw.decode("utf-8-sig"))))
    rows[0][1] = base.request.label + " REPRESENTATIVE FUTURE QUICK"
    rows[0][4] = "IGE_F27_QUICK"
    # Historical design conditions and typical/extreme periods are not future.
    rows[1] = ["DESIGN CONDITIONS", "0"]
    rows[2] = ["TYPICAL/EXTREME PERIODS", "0"]
    rows[3] = ["GROUND TEMPERATURES", "0"]
    rows[5] = ["COMMENTS 1", f"IGE F2.7 Quick; {signal['scenario']}; model windows {signal['reference_window']} to {signal['future_window']}. Historical hourly pattern, NOT a forecast."]
    rows[6] = ["COMMENTS 2", "Temperature delta only; constant admitted water RH, recalculated dew point; other weather variables inherited. Original EPW retained in source packet."]
    for i, row in enumerate(rows[8:]):
        # Preserve source clock, including validated uniform minute 0.
        for key in (T, TD, RH, P):
            if key == P and base.pressure_contract != SURFACE:
                continue
            row[EPW_FIELDS[key][0]] = format(float(f[key].iloc[i]), ".15g")
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    epw = stream.getvalue().encode()
    records = list(csv.reader(io.StringIO(epw.decode())))[8:]
    original = list(csv.reader(io.StringIO(base.epw.decode("utf-8-sig"))))[8:]
    changed = {6, 7, 8} | ({9} if base.pressure_contract == SURFACE else set())
    if len(records) != len(f) or any(
        len(a) != 35 or any(a[c] != b[c] for c in range(35) if c not in changed)
        for a,b in zip(records, original)):
        raise ValueError("F27_NONMORPHED_EPW_FIELD_OR_CLOCK_CHANGED")
    for key, (col, _, _) in EPW_FIELDS.items():
        if not np.allclose([float(r[col]) for r in records], f[key], rtol=1e-13, atol=1e-10):
            raise ValueError("F27_EPW_READBACK_" + key)
    read = f.copy()
    for key in (T, TD, RH, P):
        read[key] = [float(r[EPW_FIELDS[key][0]]) for r in records]
    read[Q] = q_from_e(read[RH]/100*water_es(read[T], base.water_curve), read[P])
    diagnostics["EPW_readback"] = check_state(read, base.water_curve)
    diagnostics["unchanged_epw_columns"] = sorted(set(range(35))-changed)
    return f, epw, diagnostics

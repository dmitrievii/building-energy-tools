"""R2.28: data-aware legends independent of scientific colour domains.

The original rendering scale, values, and colour classes are never mutated.
Only its showscale flag is temporarily suppressed. A two-point, invisible
presentation-only marker supplies a cropped native Plotly colourbar.
"""
from __future__ import annotations

import math
import base64
import binascii
from hashlib import sha256 as _legend_source_sha256
from pathlib import Path as _LegendSourcePath
_RUNTIME_SOURCE_SHA256 = _legend_source_sha256(_LegendSourcePath(__file__).read_bytes()).hexdigest()
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING
import re
import numpy as np
import plotly.graph_objects as go
from PIL import ImageColor

LAYER = "ige_dynamic_heatmap_legend"
STATE = "ige_dynamic_heatmap_legend_state"


def _meta(obj):
    m = getattr(obj, "meta", None)
    return m if isinstance(m, dict) else {}


def _nice(span):
    if not math.isfinite(span) or span <= 0:
        return 1.
    target = span / 5.
    base = 10. ** math.floor(math.log10(target))
    return next(base * m for m in (1, 2, 5, 10) if base * m >= target)


def rounding_step(quantity, unit, lo, hi):
    """Fixed physical increments for temperature/moisture; nice fallback
    for other quantities and accumulation scales."""
    q = str(quantity or "").lower()
    u = str(unit or "").lower().replace(" ", "").replace("²", "2").replace("³", "3")
    span = hi - lo
    if ("°c" in u or "g/kg" in u or ("g/m3" in u and "kg/m3" not in u) or
            q.endswith("_temperature_c") or q in ("humidity_ratio_g_kg", "relative_humidity_pct", "absolute_humidity_g_m3", "utci_c")):
        return 5.
    if "%" in u:
        return 5.
    if "kj/kg" in u:
        return max(10., _nice(span)) if span > 200 else 10.
    if "kg/m3" in u or "m3/kg" in u:
        return max(.01, _nice(span)) if span > .2 else .01
    if "kpa" in u:
        return max(.1, _nice(span)) if span > 2 else .1
    if u == "pa" or u.endswith("[pa]"):
        return max(100., _nice(span)) if span > 2000 else 100.
    if "m/s" in u:
        return max(1., _nice(span)) if span > 20 else 1.
    if "wh/m2" in u or "w/m2" in u:
        return max(100., _nice(span)) if "wh/m2" in u and span > 2000 else 100.
    if "lux" in u or u == "lx" or u.endswith("[lx]"):
        return 1000.
    if "snow_depth" in q or ("cm" in u and "snow" in q):
        return max(5., _nice(span)) if span > 100 else 5.
    return _nice(span)


def rounded_bounds(lo, hi, step, *, percent=False):
    """Outward rounding, with one interval for an exact constant field."""
    d = Decimal(str(step))
    a = d * (Decimal(str(lo)) / d).to_integral_value(rounding=ROUND_FLOOR)
    b = d * (Decimal(str(hi)) / d).to_integral_value(rounding=ROUND_CEILING)
    if a == b:
        if percent and b >= 100: a -= d
        else: b += d
    return float(a), float(b)


def _rgba(css):
    text = str(css).strip()
    match = re.fullmatch(r"rgba?\(\s*([^)]*)\)", text, re.I)
    if match:
        parts = [float(x.strip()) for x in match.group(1).split(",")]
        if len(parts) == 3: parts.append(1.)
        if len(parts) != 4: raise ValueError("Invalid RGB colour")
        return tuple(parts)
    parts = ImageColor.getcolor(text, "RGBA")
    return (*parts[:3], parts[3] / 255.)


def _css(v):
    return "rgba(" + ",".join(format(x, ".12g") for x in v) + ")"


def crop_palette(palette, domain_lo, domain_hi, lo, hi, reverse=False):
    """Restrict the original piecewise-linear function in physical space.
    Repeated stops survive; out-of-domain extensions saturate at the ends."""
    if not palette or not domain_hi > domain_lo or not hi > lo:
        raise ValueError("Invalid colour domain")
    stops = [(float(p), str(c)) for p, c in palette]
    if reverse:
        stops = [(1-p, c) for p,c in reversed(stops)]
    def at(x):
        if x < stops[0][0]: return stops[0][1]
        if x >= stops[-1][0]: return stops[-1][1]
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= x < b:
                if x == a: return ca
                f = (x-a)/(b-a)
                return _css(tuple(v + f*(w-v) for v,w in zip(_rgba(ca), _rgba(cb))))
        return stops[-1][1]
    a, b = ((x-domain_lo)/(domain_hi-domain_lo) for x in (lo, hi))
    result = [[0., at(a)]]
    result.extend([(p-a)/(b-a),c] for p,c in stops if a < p < b)
    # Retain both sides of a discontinuity at the upper endpoint.
    end = [c for p,c in stops if p == b]
    result.extend([1.,c] for c in end[:-1])
    result.append([1., at(b)])
    return result


def _array(raw):
    """Read Plotly 6 typed arrays without changing the scientific trace.

    A JSON/figure round trip may retain the bdata mapping rather than
    materializing a NumPy array. The serialized numeric values are exact.
    """
    if isinstance(raw, dict):
        dtype = raw.get("dtype")
        if dtype not in ("f4", "f8", "i1", "i2", "i4", "u1", "u2", "u4"):
            raise ValueError("Unsupported Plotly numeric dtype")
        payload = base64.b64decode(raw["bdata"], validate=True)
        a = np.frombuffer(payload, dtype=np.dtype(dtype).newbyteorder("<"))
        shape = raw.get("shape")
        if shape is not None:
            dims = tuple(int(d.strip()) for d in str(shape).split(","))
            if not dims or any(d < 0 for d in dims) or math.prod(dims) != a.size:
                raise ValueError("Invalid Plotly numeric shape")
            a = a.reshape(dims)
        return a
    return np.asarray(raw)


def _finite(raw):
    try:
        v = np.asarray(_array(raw), dtype=float)
        return v[np.isfinite(v)]
    except (TypeError, ValueError, KeyError, binascii.Error, OverflowError):
        return np.array([], dtype=float)


def _first_coordinate(raw):
    if raw is None:
        return 0
    a = _array(raw)
    if a.size == 0:
        return 0
    v = a.flat[0]
    return v.item() if isinstance(v, np.generic) else v


def _equal_cells(a, b):
    try:
        return np.array_equal(_array(a), _array(b), equal_nan=True)
    except (TypeError, ValueError, KeyError, binascii.Error, OverflowError):
        return False


def _admitted(fig, t, unit, values):
    m = _meta(t)
    if m.get("heatmap_semantics") in ("categorical", "binary", "mask", "circular"):
        return False
    lm = _meta(fig.layout)
    if lm.get("utci_stress_palette") or lm.get("heatmap_semantics") in ("categorical", "binary", "mask", "circular"):
        return False
    from .i18n.chart_identity import identity_metadata
    title = str(identity_metadata(fig).get("title", fig.layout.title.text or ""))
    q = str(m.get("heatmap_quantity", ""))
    text = " ".join((q, unit, title)).lower()
    if any(w in text for w in ("wind direction", "wind_direction", "gust_direction", "direction [", "stress class", "correlation", "snow cover", "snow_cover", "suitab", "eligibility", "availability", "binary", "0/1", "class", "occurrence", "probability", "frequency", "count", "number of", "hours per")):
        return False
    if m.get("heatmap_semantics") != "continuous" and not any(w in unit.lower() for w in ("°c","g/kg","g/m³","g/m3","%","kj/kg","m/s","w/m","wh/m","lx","lux","pa","kg/m","m³/kg","m3/kg","mm","cm","kwh/m","h/m","°c·h")):
        return False
    if not values.size: return False
    if m.get("heatmap_semantics") != "continuous" and np.all((values == 0) | (values == 1)):
        return False
    return True


def restore(fig):
    old = _meta(fig.layout).get(STATE)
    if old is None: return fig
    fig.data = tuple(t for t in fig.data if not _meta(t).get(LAYER))
    for ref, flag in old["axes"]:
        getattr(fig.layout, ref).showscale = flag
    for index, marker, flag in old["traces"]:
        if index < len(fig.data):
            owner = fig.data[index].marker if marker else fig.data[index]
            owner.showscale = flag
    m = dict(_meta(fig.layout))
    m.pop(STATE, None)
    fig.layout.meta = m
    return fig


def _unit(fig, index, t, owner):
    from .i18n.chart_identity import identity_metadata, indexed_label
    return str(_meta(t).get("canonical_heatmap_colorbar") or indexed_label(
        identity_metadata(fig), "colorbar_titles", index, "") or owner.colorbar.title.text or "")


def _carrier(t, scale, bar, lo, hi):
    marker = dict(color=[lo, hi], size=1, opacity=0, showscale=True,
                  cmin=lo, cmax=hi, cauto=False, colorscale=scale, colorbar=bar)
    # Nonzero marker size keeps the native colourbar rendering path active;
    # zero marker opacity suppresses the points, not the colourbar.
    opts = dict(mode="markers", marker=marker, showlegend=False, hoverinfo="skip",
                meta={LAYER: True, "presentation_only_trace": True})
    if t.type in ("barpolar", "scatterpolar"):
        return go.Scatterpolar(theta=[0,0], r=[0,0], subplot=t.subplot, **opts)
    # Existing cell coordinates: no axis expansion and no extra visible marks.
    x = _first_coordinate(t.x)
    y = _first_coordinate(t.y)
    return go.Scatter(x=[x,x], y=[y,y], xaxis=t.xaxis, yaxis=t.yaxis, **opts)


def apply(fig):
    """Apply after geometry generation. A shared axis uses the union of its
    displayed canonical matrices, never the source EPW hourly extrema."""
    restore(fig)
    sources = [(i,t) for i,t in enumerate(fig.data)
               if t.type == "heatmap" and not _meta(t).get("presentation_only_trace")]
    if not sources: return fig
    if fig.layout.meta is not None and not isinstance(fig.layout.meta, dict): return fig
    state = {"axes": [], "traces": []}
    groups = {}
    for i,t in sources:
        groups.setdefault(t.coloraxis or ("local",i), []).append((i,t))
    from .circular_heatmap import LAYER as CIRCULAR_LAYER
    from .heatmap_presentation import LAYER as CONTOUR_LAYER
    for ref, entries in groups.items():
        shared = isinstance(ref, str)
        source_i, source = entries[0]
        if shared:
            owner = getattr(fig.layout, ref)
            if owner.showscale is False: continue
            # A shared axis also used by a non-heatmap must stay untouched.
            users = []
            unrelated = False
            for i,t in enumerate(fig.data):
                marker = getattr(t, "marker", None)
                if getattr(t, "coloraxis", None) != ref and getattr(marker, "coloraxis", None) != ref: continue
                m = _meta(t)
                if t.type not in ("heatmap","contour") and not m.get(CIRCULAR_LAYER):
                    unrelated = True
                    break
                if t.visible not in (False,"legendonly") and getattr(t,"opacity",None) != 0:
                    users.append(t)
            if unrelated or not users: continue
            anchor = users[0]
            domain_lo, domain_hi = owner.cmin, owner.cmax
        else:
            anchor = source
            if source.visible in (False,"legendonly") or source.opacity == 0:
                # A circular chart admits exactly one canonical source.
                candidates = [t for t in fig.data if _meta(t).get(CIRCULAR_LAYER) and
                              (t.type == "barpolar" or _meta(t).get("circular_contour_scale"))]
                if not candidates:
                    candidates = [t for t in fig.data if _meta(t).get(CONTOUR_LAYER) and
                                  t.type == "contour" and t.showscale is not False and
                                  t.xaxis == source.xaxis and t.yaxis == source.yaxis and
                                  _equal_cells(t.z,source.z)]
                if len(candidates) != 1: continue
                anchor = candidates[0]
            owner = anchor.marker if anchor.type in ("barpolar","scatterpolar") else anchor
            if owner.showscale is False: continue
            domain_lo, domain_hi = (owner.cmin,owner.cmax) if anchor.type in ("barpolar","scatterpolar") else (owner.zmin,owner.zmax)
        unit = _unit(fig, source_i, source, owner)
        values = []
        for i,t in entries:
            if t.visible in (False,"legendonly") and not _meta(t).get("ige_circular_heatmap_original"): continue
            v = _finite(t.z)
            if not _admitted(fig,t,_unit(fig,i,t,owner),v): break
            values.append(v)
        else:
            if not values or not owner.colorscale: continue
            ticks = owner.colorbar.ticktext
            if ticks and any(not re.fullmatch(r"[-+]?\d+(?:[.,]\d+)?(?:\s*%)?",str(v).strip().replace("−","-")) for v in ticks):
                continue
            lo,hi = min(float(v.min()) for v in values),max(float(v.max()) for v in values)
            if domain_lo is None or domain_hi is None: continue
            if not all(math.isfinite(x) for x in (domain_lo,domain_hi,lo,hi)): continue
            step = rounding_step(_meta(source).get("heatmap_quantity"),unit,lo,hi)
            a,b = rounded_bounds(lo,hi,step,percent="%" in unit)
            try:
                scale = crop_palette(owner.colorscale,domain_lo,domain_hi,a,b,bool(owner.reversescale))
                bar = owner.colorbar.to_plotly_json()
                bar.pop("ticktext",None)
                bar.pop("tickvals",None)
                bar.pop("tickformat",None)
                stride = step * max(1,math.ceil((b-a)/step/8))
                tickvals = [a + i*stride for i in range(math.floor((b-a)/stride)+1)]
                if not math.isclose(tickvals[-1],b,rel_tol=0,abs_tol=step*1e-8): tickvals.append(b)
                else: tickvals[-1]=b
                bar.update(tickmode="array",tickvals=tickvals)
                carrier = _carrier(anchor,scale,bar,a,b)
            except (ValueError,TypeError,OverflowError,KeyError,binascii.Error): continue
            if shared: state["axes"].append([ref,owner.showscale])
            else: state["traces"].append([next(i for i,t in enumerate(fig.data) if t is anchor),owner is not anchor,owner.showscale])
            owner.showscale = False
            fig.add_trace(carrier)
    if state["axes"] or state["traces"]:
        fig.layout.meta = {**_meta(fig.layout),STATE:state}
    return fig

def ensure_temporal_legend(fig):
    """Recover a missing legend on a canonical explorer/report snapshot.

    Preserve an existing carrier and its print styling. Never reinterpret
    categorical, angular or unrelated figures. No geometry or data changes.
    """
    if not any(_meta(t).get(LAYER) for t in fig.data) and any(
        t.type == "heatmap" and _meta(t).get("heatmap_quantity") and
        _meta(t).get("heatmap_semantics") == "continuous" for t in fig.data
    ):
        apply(fig)
    return fig

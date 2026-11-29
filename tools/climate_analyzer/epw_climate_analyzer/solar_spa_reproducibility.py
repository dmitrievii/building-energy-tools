"""Scoped reproducibility adapter for pvlib 0.15.2 NREL SPA.

E3C-Q HF2 traces isolated vector arctan2, arcsin and tan as divergent
primitives with identical binary64 operands. Scope inverse trigonometry and
tangent to the corresponding position-call-graph functions. Preserve all
upstream astronomical equations and unrelated NumPy operations;
sunrise/transit is outside this position-only adapter.

No global NumPy/pvlib mutation, CPU-feature environment override, output
rounding, new solar-position approximation, or duplicated astronomical
coefficients. The pinned upstream private call graph is explicitly guarded.
"""
from __future__ import annotations

import math
from types import FunctionType, SimpleNamespace
import numpy as np
import pandas as pd

PVLIB_VERSION = "0.15.2"
ATAN2_FUNCTIONS = (
    "geocentric_sun_right_ascension",
    "parallax_sun_right_ascension",
    "topocentric_sun_declination",
    "topocentric_astronomers_azimuth",
)

ASIN_FUNCTIONS=("geocentric_sun_declination","topocentric_elevation_angle_without_atmosphere")
ATAN_FUNCTIONS=("uterm",)
TAN_FUNCTIONS=("geocentric_sun_right_ascension","uterm",
               "atmospheric_refraction_correction","topocentric_astronomers_azimuth")
POSITION_FUNCTIONS=tuple(dict.fromkeys(ATAN2_FUNCTIONS+ASIN_FUNCTIONS+ATAN_FUNCTIONS+TAN_FUNCTIONS))


def _scalar_atan2(y, x):
    """Broadcast binary64 operands and retain IEEE quadrants/signed zeros."""
    a,b=np.broadcast_arrays(np.asarray(y,dtype=np.float64),
                            np.asarray(x,dtype=np.float64))
    result=np.fromiter((math.atan2(float(v),float(w)) for v,w in zip(a.flat,b.flat,strict=True)),
                       dtype=np.float64,count=a.size).reshape(a.shape)
    return result[()] if result.ndim==0 else result


def _scalar_asin(values):
    """Match NumPy's real domain; no clipping or invented angle."""
    a=np.asarray(values,dtype=np.float64)
    result=np.fromiter((math.asin(float(v)) if -1.<=v<=1. else math.nan for v in a.flat),
                       dtype=np.float64,count=a.size).reshape(a.shape)
    return result[()] if result.ndim==0 else result


def _scalar_atan(values):
    a=np.asarray(values,dtype=np.float64)
    result=np.fromiter((math.atan(float(v)) for v in a.flat),dtype=np.float64,count=a.size).reshape(a.shape)
    return result[()] if result.ndim==0 else result


def _scalar_tan(values):
    a=np.asarray(values,dtype=np.float64)
    result=np.fromiter((math.tan(float(v)) if math.isfinite(float(v)) else math.nan for v in a.flat),
                       dtype=np.float64,count=a.size).reshape(a.shape)
    return result[()] if result.ndim==0 else result


def _scalar_acos(values):
    """Preserve the labelled irradiance time series and real arccos domain."""
    a=np.asarray(values,dtype=np.float64)
    result=np.fromiter((math.acos(float(v)) if -1.<=v<=1. else math.nan for v in a.flat),
                       dtype=np.float64,count=a.size).reshape(a.shape)
    if isinstance(values,pd.Series):
        return pd.Series(result,index=values.index,name=values.name)
    return result[()] if result.ndim==0 else result


class _ScopedNumpy:
    def __init__(self,delegate):
        self._delegate=delegate

    arctan2=staticmethod(_scalar_atan2)
    arcsin=staticmethod(_scalar_asin)
    arccos=staticmethod(_scalar_acos)
    arctan=staticmethod(_scalar_atan)
    tan=staticmethod(_scalar_tan)

    def __getattr__(self,name):
        return getattr(self._delegate,name)


def _clone(function,namespace):
    if not isinstance(function,FunctionType):
        raise RuntimeError("Pinned pvlib NumPy SPA function contract changed; requalification required.")
    copied=FunctionType(function.__code__,namespace,function.__name__,
                        function.__defaults__,function.__closure__)
    copied.__kwdefaults__=function.__kwdefaults__
    return copied


def _private_spa_position():
    import pvlib
    from pvlib import spa,solarposition
    if pvlib.__version__!=PVLIB_VERSION or spa.USE_NUMBA:
        raise RuntimeError("Deterministic solar geometry requires the qualified pvlib 0.15.2 NumPy SPA runtime.")
    # Verify all upstream uses, including the explicitly unmodified
    # transit_sunrise_sunset routine outside the position call graph.
    expected={"arctan2":set(ATAN2_FUNCTIONS),
              "arcsin":set(ASIN_FUNCTIONS)|{"transit_sunrise_sunset"},
              "arctan":set(ATAN_FUNCTIONS),
              "arccos":{"transit_sunrise_sunset"},
              "tan":set(TAN_FUNCTIONS)}
    for operation,names in expected.items():
        actual={name for name,value in vars(spa).items()
                if isinstance(value,FunctionType) and value.__globals__ is vars(spa)
                and operation in value.__code__.co_names}
        if actual!=names:
            raise RuntimeError(f"pvlib SPA {operation} call graph changed; requalification required.")
    for function,required in (
        (spa.solar_position_numpy,set(POSITION_FUNCTIONS)),
        (spa.solar_position,{"solar_position_numpy"}),
        (solarposition.spa_python,{"_spa_python_import"}),
        (solarposition.get_solarposition,{"spa_python"}),
    ):
        if not required.issubset(function.__code__.co_names):
            raise RuntimeError("pvlib SPA dispatch contract changed; requalification required.")
    # Per-call namespaces: no cached reference to a temporary diagnostic
    # proxy and no sharing of modified globals across Streamlit sessions.
    local=dict(vars(spa))
    local["np"]=_ScopedNumpy(spa.np)
    for name in POSITION_FUNCTIONS:
        local[name]=_clone(getattr(spa,name),local)
    for name in ("solar_position_numpy","solar_position"):
        local[name]=_clone(getattr(spa,name),local)
    private_spa=SimpleNamespace(solar_position=local["solar_position"],
                                calculate_deltat=spa.calculate_deltat)
    def import_private(how):
        if how!="numpy":
            raise ValueError("Only the qualified NumPy NREL SPA backend is admitted.")
        return private_spa
    wrapper=dict(vars(solarposition))
    wrapper["_spa_python_import"]=import_private
    wrapper["spa_python"]=_clone(solarposition.spa_python,wrapper)
    return _clone(solarposition.get_solarposition,wrapper)


def solar_position(time,latitude,longitude,altitude):
    """Same pvlib position interface and standard-atmosphere defaults."""
    calculate=_private_spa_position()
    return calculate(time=time,latitude=latitude,longitude=longitude,
                     altitude=altitude,method="nrel_numpy")


def isotropic_total_irradiance(**kwargs):
    """Original pvlib isotropic transposition with a private AOI arccos.

    HF2C trace established identical input projection values but divergent
    vector arccos outputs. Keep the upstream aoi_projection, diffuse models,
    beam and component assembly unchanged; preserve labelled pandas rows.
    """
    import pvlib
    from pvlib import irradiance
    if pvlib.__version__!=PVLIB_VERSION:
        raise RuntimeError("Deterministic POA requires the qualified pvlib 0.15.2 runtime.")
    if kwargs.get("model","isotropic")!="isotropic":
        raise ValueError("Only isotropic POA transposition is qualified by this adapter.")
    for function,required in (
        (irradiance.aoi,{"aoi_projection","arccos"}),
        (irradiance.get_total_irradiance,{"aoi","poa_components","get_sky_diffuse","get_ground_diffuse"}),
    ):
        if not required.issubset(function.__code__.co_names):
            raise RuntimeError("pvlib POA call graph changed; requalification required.")
    local=dict(vars(irradiance))
    local["np"]=_ScopedNumpy(irradiance.np)
    local["aoi"]=_clone(irradiance.aoi,local)
    calculate=_clone(irradiance.get_total_irradiance,local)
    return calculate(**kwargs)

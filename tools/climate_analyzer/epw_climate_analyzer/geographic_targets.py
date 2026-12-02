"""Geographic target / weather-source boundary and distance ordering.

Coordinates and provider IDs are never rewritten. Distance means spherical
great-circle surface distance (mean Earth radius), not terrain or route length.
"""
from __future__ import annotations

import math
import numpy as np
import pandas as pd

EARTH_RADIUS_KM = 6371.0088
NEAREST_LIMIT = 7
NEAREST_RADIUS_KM = 30.0
DISTANCE = "geographic_distance_km"


def rank_stations(catalog: pd.DataFrame, latitude: float, longitude: float, *,
                  id_column: str, limit: int = NEAREST_LIMIT,
                  radius_km: float | None = None) -> pd.DataFrame:
    """Rank distinct provider identities; preserve original columns and rows."""
    if not (math.isfinite(latitude) and math.isfinite(longitude)
            and -90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Invalid geographic target")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid nearest-station limit")
    if radius_km is not None and (not math.isfinite(radius_km) or radius_km <= 0):
        raise ValueError("Invalid nearest-station radius")
    if catalog.empty:
        return catalog.assign(**{DISTANCE: pd.Series(dtype=float)})
    lat = pd.to_numeric(catalog["latitude"],errors="coerce").to_numpy(dtype=float)
    lon = pd.to_numeric(catalog["longitude"],errors="coerce").to_numpy(dtype=float)
    ids = catalog[id_column].astype("string")
    valid = (np.isfinite(lat) & np.isfinite(lon) & (np.abs(lat)<=90)
             & (np.abs(lon)<=180) & ids.notna().to_numpy() & ids.fillna("").str.strip().ne("").to_numpy())
    idx = np.flatnonzero(valid)
    phi, phi0 = np.radians(lat[idx]), math.radians(latitude)
    dphi = phi-phi0
    dlon = np.radians((lon[idx]-longitude+180)%360-180)
    h = np.sin(dphi/2)**2 + np.cos(phi)*math.cos(phi0)*np.sin(dlon/2)**2
    distance = 2*EARTH_RADIUS_KM*np.arcsin(np.sqrt(np.clip(h,0,1)))
    order = pd.DataFrame({"position":idx,"distance":distance,"identity":ids.iloc[idx].astype(str).to_numpy()})
    if radius_km is not None:
        # Compare unrounded great-circle distances, not display strings.
        order = order.loc[order["distance"] <= radius_km + 1e-9]
    order = order.sort_values(["distance","identity","position"],kind="stable").drop_duplicates("identity").head(limit)
    result = catalog.iloc[order["position"].to_numpy(dtype=int)].copy()
    result[DISTANCE] = order["distance"].to_numpy()
    return result.reset_index(drop=True)


def climates_for_ranked_groups(catalog: pd.DataFrame, ranked: pd.DataFrame) -> pd.DataFrame:
    """Keep every climate of selected physical groups, in distance order.

    Keys exactly match the existing app grouped_station_catalog contract.
    Do not identify stations by name alone, nor modify the catalog snapshot.
    """
    if catalog.empty or ranked.empty:
        return catalog.iloc[:0].copy().assign(**{DISTANCE:pd.Series(dtype=float)})
    keys = pd.DataFrame({
        "_country_key":catalog["country"].astype("string").fillna("").str.strip().str.lower(),
        "_name_key":catalog["name"].astype("string").fillna("").str.strip().str.lower(),
        "_lat_key":pd.to_numeric(catalog["latitude"],errors="coerce").round(4),
        "_lon_key":pd.to_numeric(catalog["longitude"],errors="coerce").round(4),
    }).reset_index(drop=True)
    columns=list(keys.columns)
    keys["_position"]=np.arange(len(keys))
    # The reviewed production snapshot deliberately omits helper columns.
    # Derive the same group keys from its original source fields.
    if all(column in ranked for column in columns):
        lookup=ranked[columns+[DISTANCE]].copy()
    else:
        lookup=pd.DataFrame({
            "_country_key":ranked["country"].astype("string").fillna("").str.strip().str.lower(),
            "_name_key":ranked["name"].astype("string").fillna("").str.strip().str.lower(),
            "_lat_key":pd.to_numeric(ranked["latitude"],errors="coerce").round(4),
            "_lon_key":pd.to_numeric(ranked["longitude"],errors="coerce").round(4),
            DISTANCE:ranked[DISTANCE],
        })
    lookup["_rank"]=np.arange(len(lookup))
    matched=keys.merge(lookup,on=columns,how="inner",validate="many_to_one")
    matched=matched.sort_values(["_rank","_position"],kind="stable")
    result=catalog.iloc[matched["_position"].to_numpy(dtype=int)].copy()
    result[DISTANCE]=matched[DISTANCE].to_numpy()
    return result.reset_index(drop=True)


def target_identity(place):
    return None if place is None else (place.geonameid,place.latitude,place.longitude)


def refresh_target_view(state, namespace, place, *, epoch_key, selection_key):
    """Invalidate stale map/selection only on actual target identity changes."""
    key=f"_ige_geographic_target_view_{namespace}"
    identity=target_identity(place)
    if state.get(key)==identity:
        return
    state[key]=identity
    state[epoch_key]=int(state.get(epoch_key,0))+1
    state.pop(selection_key,None)
    state.pop("_ige_nearest_station_view_"+namespace,None)


def distance_label(value, locale):
    from .i18n.formatting import format_number
    return format_number(float(value),locale=locale,decimals=1)+" km"

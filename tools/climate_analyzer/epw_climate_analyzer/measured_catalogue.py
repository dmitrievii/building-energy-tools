"""R2.33A shared measured station catalogue and explicit provider routing.

Only qualified providers are admitted; no synthetic station records or
observations are generated here. Native station IDs are provider-local.
"""
from dataclasses import dataclass
import pandas as pd
import numpy as np
from .unified_climate_search import catalog_filter

MEASURED_SELECTION_KEY="_r233_measured_station_key"
GEOSPHERE_ADMISSION_KEY="_r233_geosphere_admitted_ids"

@dataclass(frozen=True)
class MeasuredProvider:
    key: str
    label: str
    country: str
    loader_route: str

# Later adapters must add an approved registration and actual loader route.
MEASURED_PROVIDERS={"geosphere":MeasuredProvider("geosphere","GeoSphere Austria","AUT","geosphere")}

def build_measured_catalogue(catalogues, *, providers=None):
    """Normalize official station metadata and retain native provider columns."""
    providers=MEASURED_PROVIDERS if providers is None else providers
    frames=[]
    for key,source in catalogues.items():
        spec=providers.get(key)
        if spec is None or spec.key!=key or not spec.loader_route:
            raise ValueError("Unregistered measured provider: "+str(key))
        required={"station_id","name","latitude","longitude"}
        if not required.issubset(source.columns):
            raise ValueError("Measured station catalogue missing required metadata")
        frame=source.copy()
        frame["station_id"]=frame["station_id"].astype("string").fillna("").str.strip()
        frame["latitude"]=pd.to_numeric(frame["latitude"],errors="coerce")
        frame["longitude"]=pd.to_numeric(frame["longitude"],errors="coerce")
        valid=frame["station_id"].ne("") & frame["latitude"].between(-90,90) & frame["longitude"].between(-180,180)
        frame=frame.loc[valid].copy()
        frame["provider"]=key
        frame["country"]=spec.country
        frame["dataset"]=spec.label
        if "region" not in frame:
            frame["region"]=frame["state"] if "state" in frame else ""
        frame["station_group_id"]=key+":"+frame["station_id"]
        if frame["station_group_id"].duplicated().any():
            raise ValueError("Duplicate measured station identity for "+key)
        frames.append(frame)
    if not frames:
        return pd.DataFrame(columns=["station_id","name","latitude","longitude","provider","country","dataset","region","station_group_id"])
    return pd.concat(frames,ignore_index=True,sort=False)

def filter_measured_catalogue(catalog,choice,countries=(),datasets=()):
    filtered=catalog
    if countries:
        filtered=filtered.loc[filtered["country"].isin(countries)]
    if datasets:
        filtered=filtered.loc[filtered["dataset"].isin(datasets)]
    return catalog_filter(filtered,choice)

def resolve_measured_station(admitted,station_key,*,providers=None):
    """Resolve only an admitted canonical key, never a guess from name/ID."""
    providers=MEASURED_PROVIDERS if providers is None else providers
    rows=admitted.loc[admitted["station_group_id"].eq(station_key)]
    if len(rows)!=1:
        raise ValueError("Selected measured station is not uniquely admitted")
    row=rows.iloc[0]
    key=str(row["provider"])
    spec=providers.get(key)
    native=str(row["station_id"])
    if spec is None or spec.key!=key or not spec.loader_route or station_key!=key+":"+native:
        raise ValueError("Measured station provider identity mismatch")
    return spec.loader_route,native

def publish_geosphere_admission(state,ids):
    state[GEOSPHERE_ADMISSION_KEY]=tuple(str(v) for v in ids)

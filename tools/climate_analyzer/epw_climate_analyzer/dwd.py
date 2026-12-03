"""DWD CDC historical ten-minute and native hourly observations (R2.33B candidate).

Only official historical ZIPs; no recent/now, interpolation or EPW conversion.
Normalize pre-2000 fixed MEZ and later UTC timestamps. Metadata periods are archive
coverage, not a guarantee of observations or unchanged station location.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
import re
from zipfile import ZipFile

import pandas as pd
import requests

from .climate_model import (
    CANONICAL_VARIABLES, CanonicalClimateDataset, ClimateLocation,
    ClimateTemporalMetadata, ClimateProvenance,
)

CDC_BASE = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/"
BASE = CDC_BASE + "10_minutes/"
HOURLY_BASE = CDC_BASE + "hourly/"
# Conservative candidate window; older hourly station/parameter time regimes
# require independent metadata qualification (MEZ, UTC, WOZ).
HOURLY_MIN_UTC = pd.Timestamp("2010-01-01", tz="UTC")
MIN_UTC = pd.Timestamp("2000-01-01", tz="UTC")
MAX_DOWNLOAD = 32 * 1024 * 1024
MAX_PRODUCT = 128 * 1024 * 1024

# Physical conversion factors from official DWD product descriptions.
# Radiation is interval energy: J/cm² * 10000 / 3600 = Wh/m².
PRODUCTS = {
    "air_temperature": ("TU", "tu", {
        "TT_10": ("dry_bulb_temperature_c", 1.0),
        "RF_10": ("relative_humidity_pct", 1.0),
        "PP_10": ("atmospheric_station_pressure_pa", 100.0),
        # TD_10 is provider-derived from temperature and humidity; not admitted
        # as an independently measured dew point.
    }),
    "wind": ("wind", "ff", {
        "FF_10": ("wind_speed_m_s", 1.0),
        "DD_10": ("wind_direction_deg", 1.0),
    }),
    "solar": ("SOLAR", "sd", {
        "GS_10": ("global_horizontal_radiation_wh_m2", 10000.0 / 3600.0),
        "DS_10": ("diffuse_horizontal_radiation_wh_m2", 10000.0 / 3600.0),
        "LS_10": ("horizontal_infrared_radiation_intensity_wh_m2", 10000.0 / 3600.0),
        "SD_10": ("sunshine_duration_s", 3600.0),
    }),
    "precipitation": ("nieder", "rr", {
        "RWS_10": ("total_precipitation_depth_mm", 1.0),
        "RWS_DAU_10": ("precipitation_duration_min", 1.0),
    }),
}

# Native hourly DWD products. Do not mix with 10-minute products or
# use sea-level pressure P as measured station pressure P0.
HOURLY_PRODUCTS = {
    "air_temperature": ("TU", "TU", {
        "TT_TU": ("dry_bulb_temperature_c", 1.0),
        "RF_TU": ("relative_humidity_pct", 1.0),
    }),
    "pressure": ("P0", "P0", {
        "P0": ("atmospheric_station_pressure_pa", 100.0),
    }),
    "wind": ("FF", "FF", {
        "F": ("wind_speed_m_s", 1.0),
        "D": ("wind_direction_deg", 1.0),
    }),
    "precipitation": ("RR", "RR", {
        "R1": ("total_precipitation_depth_mm", 1.0),
    }),
    "sun": ("SD", "SD", {
        "SD_SO": ("sunshine_duration_s", 60.0),
    }),
    "extreme_wind": ("FX", "FX", {
        "FX_911": ("wind_gust_speed_m_s", 1.0),
    }),
}
def products_for(minutes):
    if minutes == 10:
        return PRODUCTS
    if minutes == 60:
        return HOURLY_PRODUCTS
    raise ValueError("Unsupported DWD resolution")

@dataclass(frozen=True)
class Archive:
    product: str
    station_id: str
    start: pd.Timestamp
    end: pd.Timestamp
    url: str
    minutes: int = 10

class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

def parse_archive_index(product, html, minutes=10):
    code = products_for(minutes)[product][0]
    base = BASE if minutes == 10 else HOURLY_BASE
    parser = _Links()
    parser.feed(html)
    pattern = re.compile(("10minutenwerte_" if minutes == 10 else "stundenwerte_") + re.escape(code) + r"_(\d{5})_(\d{8})_(\d{8})_hist\.zip")
    out = {}
    for href in parser.links:
        match = pattern.fullmatch(href)
        if not match:
            continue
        station, begin, end = match.groups()
        start = pd.to_datetime(begin, format="%Y%m%d", utc=True)
        finish = pd.to_datetime(end, format="%Y%m%d", utc=True)
        if finish < start:
            continue
        # Dates in file names are provider dates. Normalize pre-2000 bounds
        # and retain a conservative inclusive day envelope for selection.
        if minutes == 10:
            if start < MIN_UTC:
                start -= pd.Timedelta(hours=1)
            if finish < MIN_UTC:
                finish -= pd.Timedelta(hours=1)
        else:
            if finish < HOURLY_MIN_UTC:
                continue
            start = max(start, HOURLY_MIN_UTC)
        item = Archive(product, station, start, finish, base + product + "/historical/" + href, minutes)
        out[item.url] = item
    if not out:
        raise ValueError("No supported DWD historical archives: " + product)
    return tuple(sorted(out.values(), key=lambda a: (a.station_id, a.start, a.end)))

def _get(url):
    if not url.startswith((BASE, HOURLY_BASE)):
        raise ValueError("Invalid DWD URL")
    with requests.get(url, timeout=(10, 90), stream=True, allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError("DWD HTTP status " + str(response.status_code))
        data = bytearray()
        for chunk in response.iter_content(chunk_size=65536):
            data.extend(chunk)
            if len(data) > MAX_DOWNLOAD:
                raise ValueError("DWD response exceeds bounded download size")
        return bytes(data)

def parse_station_metadata(payload):
    """DWD fixed-width station list, retaining leading zeros and native names."""
    lines = payload.decode("latin-1").splitlines()
    rows = []
    for line in lines:
        match = re.match(r"^\s*(\d{1,5})\s+(\d{8})\s+(\d{8})\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(.+)$", line)
        if not match:
            continue
        native, start, end, elevation, lat, lon, tail = match.groups()
        parts = re.split(r"\s{2,}", tail.strip(), maxsplit=1)
        if len(parts) != 2:
            raise ValueError("DWD station metadata lacks name/state boundary")
        name, region = parts
        rows.append(dict(station_id=native.zfill(5),name=name,state=region,
                         latitude=float(lat),longitude=float(lon),elevation_m=float(elevation),
                         metadata_start=start,metadata_end=end))
    if not rows:
        raise ValueError("Empty DWD station metadata")
    frame = pd.DataFrame(rows)
    return frame.sort_values("metadata_end").drop_duplicates("station_id", keep="last")

def fetch_catalogue(get=_get, minutes=10):
    """Return real station metadata joined to the actual downloadable archives."""
    frames, archives = [], []
    for product, (_, suffix, _) in products_for(minutes).items():
        directory = (BASE if minutes == 10 else HOURLY_BASE) + product + "/historical/"
        files = parse_archive_index(product, get(directory).decode("utf-8"), minutes)
        name = "zehn_min_" + suffix + "_Beschreibung_Stationen.txt" if minutes == 10 else suffix + "_Stundenwerte_Beschreibung_Stationen.txt"
        metadata = parse_station_metadata(get(directory + name))
        ids = {a.station_id for a in files}
        frames.append(metadata.loc[metadata.station_id.isin(ids)])
        archives.extend(files)
    rows = pd.concat(frames, ignore_index=True).sort_values("metadata_end").drop_duplicates("station_id", keep="last").copy()
    by_id = {}
    for archive in archives:
        by_id.setdefault(archive.station_id, []).append(archive)
    rows["valid_from"] = rows.station_id.map(lambda k: min(a.start for a in by_id[k]).date().isoformat())
    rows["valid_to"] = rows.station_id.map(lambda k: max(a.end for a in by_id[k]).date().isoformat())
    rows["has_global_radiation"] = rows.station_id.map(lambda k: any(a.product=="solar" for a in by_id[k]))
    rows["has_sunshine"] = rows.station_id.map(lambda k: any(a.product in ("solar","sun") for a in by_id[k]))
    rows["station_type"] = "DWD CDC historical"
    rows["is_active"] = None
    return rows.reset_index(drop=True), tuple(archives)

def available_products(archives, station_id, minutes=10):
    by_product = {}
    for a in archives:
        if a.station_id == station_id and a.minutes == minutes:
            by_product.setdefault(a.product, []).append(a)
    return {p: tuple(by_product[p]) for p in products_for(minutes) if p in by_product}

def available_resolutions(archives, station_id):
    return tuple(sorted({a.minutes for a in archives if a.station_id == station_id}))

def fetch_combined_catalogue(get=_get):
    """Union by native ID, not one map marker per resolution."""
    sub, a10 = fetch_catalogue(get, 10)
    hourly, a60 = fetch_catalogue(get, 60)
    archives = a10 + a60
    rows = pd.concat([sub,hourly],ignore_index=True).sort_values("metadata_end").drop_duplicates("station_id",keep="last").copy()
    by_id = {}
    for a in archives:
        by_id.setdefault(a.station_id,[]).append(a)
    rows["valid_from"] = rows.station_id.map(lambda k:min(a.start for a in by_id[k]).date().isoformat())
    rows["valid_to"] = rows.station_id.map(lambda k:max(a.end for a in by_id[k]).date().isoformat())
    rows["has_global_radiation"] = rows.station_id.map(lambda k:any(a.product=="solar" for a in by_id[k]))
    rows["has_sunshine"] = rows.station_id.map(lambda k:any(a.product in ("solar","sun") for a in by_id[k]))
    rows["available_resolutions"] = rows.station_id.map(lambda k:tuple(sorted({a.minutes for a in by_id[k]})))
    return rows.reset_index(drop=True), archives

def _utc(value):
    stamp = pd.Timestamp(value)
    return stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")

def parse_product_zip(archive, payload, selected, start, end):
    mapping = products_for(archive.minutes)[archive.product][2]
    selected = set(selected)
    with ZipFile(BytesIO(payload)) as z:
        members = [m for m in z.infolist() if m.filename.lower().startswith("produkt_") and m.filename.lower().endswith(".txt")]
        if len(members) != 1 or members[0].file_size > MAX_PRODUCT:
            raise ValueError("Unexpected or oversized DWD product file")
        with z.open(members[0]) as source:
            raw = pd.read_csv(source, sep=";", dtype=str, encoding="latin-1")
    raw.columns = raw.columns.str.strip()
    if not {"STATIONS_ID", "MESS_DATUM"}.issubset(raw.columns):
        raise ValueError("DWD station/time columns missing")
    ids = raw["STATIONS_ID"].str.strip().str.zfill(5)
    if not ids.eq(archive.station_id).all():
        raise ValueError("DWD archive station identity mismatch")
    fmt = "%Y%m%d%H%M" if archive.minutes == 10 else "%Y%m%d%H"
    stamps = pd.to_datetime(raw["MESS_DATUM"].str.strip(), format=fmt, utc=True, errors="raise")
    if (stamps.dt.minute % archive.minutes != 0).any():
        raise ValueError("Unsupported DWD timestamp convention")
    if archive.minutes == 10:
        # DWD MEZ is fixed UTC+1, including summer; never Europe/Berlin DST.
        stamps = stamps.where(stamps >= MIN_UTC, stamps - pd.Timedelta(hours=1))
    else:
        # Historic hourly products require station-specific time-zone metadata.
        # Do not silently interpret unqualified old records as UTC.
        keep = stamps >= HOURLY_MIN_UTC
        raw = raw.loc[keep].copy()
        stamps = stamps.loc[keep]
    raw.index = pd.DatetimeIndex(stamps)
    raw = raw.loc[(raw.index >= _utc(start)) & (raw.index <= _utc(end))]
    if raw.index.has_duplicates:
        raise ValueError("Duplicate timestamps in DWD archive")
    frame = pd.DataFrame(index=raw.index)
    for field,(canonical,factor) in mapping.items():
        if canonical not in selected:
            continue
        if field not in raw:
            raise ValueError("DWD field missing: " + field)
        values = pd.to_numeric(raw[field].str.strip(), errors="raise")
        frame[canonical] = values.mask(values.eq(-999)) * factor
    indicator_field = "RWS_IND_10" if archive.minutes == 10 else "RS_IND"
    if archive.product == "precipitation" and indicator_field in raw:
        indicator = pd.to_numeric(raw[indicator_field].str.strip(), errors="raise")
        frame["dwd_precipitation_indicator"] = indicator.mask(indicator.eq(-999))
    for field in raw.columns:
        if re.fullmatch(r"QN(?:_\d+)?", field):
            values = pd.to_numeric(raw[field].str.strip(), errors="raise")
            frame["quality_flag__dwd_" + archive.product + "_" + field] = values.mask(values.eq(-999))
    return frame.sort_index()

def fetch_station_dataset(station, archives, start, end, canonical_variables, get=_get, minutes=10):
    start, end = _utc(start), _utc(end)
    if end < start:
        raise ValueError("DWD end date precedes start date")
    if minutes == 60 and start < HOURLY_MIN_UTC:
        raise ValueError("DWD hourly candidate requires dates from 2010 onward")
    specs = products_for(minutes)
    station_id = str(station["station_id"])
    requested = set(canonical_variables)
    products = available_products(archives, station_id, minutes)
    supported = {v[0] for p in products for v in specs[p][2].values()}
    if not requested or not requested <= supported:
        raise ValueError("DWD requested variables are unavailable for station")
    frames, references = [], []
    for product, files in products.items():
        fields = requested & {v[0] for v in specs[product][2].values()}
        if not fields:
            continue
        parts = []
        for a in files:
            if a.start > end or a.end + pd.Timedelta(days=1) <= start:
                continue
            parts.append(parse_product_zip(a, get(a.url), fields, start, end))
            references.append(a.url)
        if parts:
            merged = pd.concat(parts).sort_index()
            if merged.index.has_duplicates:
                # Duplicate identical archive values are harmless; conflicts
                # must never be resolved using arbitrary retrieval order.
                for _, group in merged.loc[merged.index.duplicated(False)].groupby(level=0):
                    if len(group.drop_duplicates()) != 1:
                        raise ValueError("Conflicting overlapping DWD archives")
                merged = merged.loc[~merged.index.duplicated()]
            frames.append(merged)
    if not frames:
        raise ValueError("No DWD observations for selected interval")
    data = pd.concat(frames, axis=1).sort_index()
    if any(c not in data or not data[c].notna().any() for c in requested):
        raise ValueError("No numeric DWD observations for one or more requested variables")
    data.attrs.update(canonical_analysis_timezone_name="Europe/Berlin",
                      canonical_standard_utc_offset_hours=1.0,
                      canonical_requested_start=start.isoformat(),canonical_requested_end=end.isoformat(),
                      dwd_interval_semantics="Provider reference timestamps retained; exact measurement windows not inferred",
                      dwd_native_minutes=minutes)
    return CanonicalClimateDataset(
        climate_id=f"dwd:{minutes}min:historical:"+station_id,
        display_name=str(station["name"])+f" — DWD {minutes} min",
        data=data,
        location=ClimateLocation(float(station["latitude"]),float(station["longitude"]),
            float(station["elevation_m"]),str(station["name"]),str(station["state"]),"Germany",station_id),
        temporal=ClimateTemporalMetadata(minutes,"historical","UTC","unknown",
            tuple(sorted(set(data.index.year)))),
        provenance=ClimateProvenance("Deutscher Wetterdienst (DWD)",f"CDC historical {minutes}-minute observations",
            "DWD CDC ZIP / semicolon text","DWD station "+station_id,"\n".join(references),station_id,
            datetime.now(timezone.utc).isoformat(),
            ("Official historical archives only; raw quality levels preserved. CC BY 4.0; Deutscher Wetterdienst.",
             ("10-minute historical timestamp conversion: pre-2000 fixed MEZ; subsequent UTC." if minutes == 10 else "Hourly candidate restricted to 2010 onward; earlier product-specific time regimes not admitted."),
             "Precipitation is total water-equivalent depth, not liquid-only; instrument-dependent delay retained.",
             ("Solar interval energy converted from J/cm² to Wh/m²." if minutes == 10 else "Native hourly products; no 10-minute resampling or substitution."),
             "Missing values remain missing; station coordinates reflect catalogue metadata, not historic relocation history.")),
    )

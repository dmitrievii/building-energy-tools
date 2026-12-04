"""R2.33C1 isolated SwissMetNet source adapter; not registered in production.

Native observations are preserved. No interpolation, EPW conversion, synthetic
data, monthly-to-hourly expansion or implicit physical-variable mapping.
"""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import json
import csv
from io import StringIO
import re
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, build_opener, Request
from urllib.error import HTTPError

import pandas as pd

PROVIDER = "meteoswiss"
COUNTRY = "CHE"
COLLECTION = "ch.meteoschweiz.ogd-smn"
ROOT = "https://data.geo.admin.ch"
STAC = f"{ROOT}/api/stac/v1/collections/{COLLECTION}"
DATA = f"{ROOT}/{COLLECTION}"
ATTRIBUTION = "Source: MeteoSwiss"
MAX_BYTES = 64 * 1024 * 1024
RESOLUTIONS = ("t", "h", "d", "m", "y")
LIFECYCLES = {"t": {"historical", "recent", "now"}, "h": {"historical", "recent", "now"},
              "d": {"historical", "recent"}, "m": {"historical", "recent"}, "y": {"single"}}
META = {k: f"{DATA}/ogd-smn_meta_{k}.csv" for k in ("stations", "parameters", "datainventory")}


def _station_id(value):
    value = str(value).strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{3}", value):
        raise ValueError(f"Invalid SwissMetNet station identifier: {value!r}")
    return value


def _official(url):
    p = urlparse(url)
    if p.scheme != "https" or p.netloc != "data.geo.admin.ch" or p.fragment:
        raise ValueError("Untrusted MeteoSwiss asset URL")
    if not (p.path.startswith(f"/{COLLECTION}/") or
            p.path == f"/api/stac/v1/collections/{COLLECTION}" or
            p.path.startswith(f"/api/stac/v1/collections/{COLLECTION}/")):
        raise ValueError("URL outside SwissMetNet collection")
    return url


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Unexpected redirect from official data endpoint")


def fetch_bytes(url, *, timeout=45, max_bytes=MAX_BYTES):
    req = Request(_official(url), headers={"User-Agent": "BuildingEnergyTools/SwissMetNet-Candidate"})
    with build_opener(_NoRedirect()).open(req, timeout=timeout) as response:
        length = response.headers.get("Content-Length")
        if length and int(length) > max_bytes:
            raise ValueError("MeteoSwiss response exceeds byte budget")
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("MeteoSwiss response exceeds byte budget")
    return data


def read_csv(data):
    reader = csv.reader(StringIO(data.decode("cp1252"), newline=""), delimiter=";", strict=True)
    header = next(reader, [])
    if not header or any(not x.strip() for x in header) or len(set(header)) != len(header):
        raise ValueError("Missing or duplicate CSV headers")
    for number, row in enumerate(reader, 2):
        if row and len(row) != len(header):
            raise ValueError(f"CSV row {number} has {len(row)} fields, expected {len(header)}")
    # MeteoSwiss's official example documents single quotes in headers and
    # historical REFERENCE_TS vs recent reference_timestamp. Only normalize
    # these documented variants; reject any collision instead of guessing.
    normalized = normalize_csv_headers(header)
    frame = pd.read_csv(BytesIO(data), sep=";", encoding="cp1252",
                        dtype="string", keep_default_na=False, na_values=[""],
                        header=0, names=normalized)
    frame.attrs["source_csv_headers"] = tuple(header)
    return frame


def normalize_csv_headers(header):
    cleaned = []
    for value in header:
        name = value.strip().replace("'", "")
        if name == "REFERENCE_TS":
            name = "reference_timestamp"
        if not name or not name.strip():
            raise ValueError("Empty normalized CSV header")
        cleaned.append(name)
    if len(set(cleaned)) != len(cleaned):
        raise ValueError("Ambiguous CSV headers after documented normalization")
    return cleaned


def parse_stations(data,*,station_id_parser=_station_id):
    raw = read_csv(data)
    names = {"station_abbr": "station_id", "station_name": "name",
             "station_canton": "region", "station_height_masl": "elevation_m",
             "station_coordinates_wgs84_lat": "latitude",
             "station_coordinates_wgs84_lon": "longitude"}
    if not set(names).issubset(raw.columns):
        raise ValueError("SwissMetNet station metadata schema changed")
    frame = raw.rename(columns=names).copy()
    frame["station_id"] = frame["station_id"].map(station_id_parser)
    for col in ("latitude", "longitude", "elevation_m"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    valid = (frame["latitude"].between(-90, 90) &
             frame["longitude"].between(-180, 180) &
             frame["name"].notna() & frame["name"].str.strip().ne(""))
    if not valid.fillna(False).all() or frame["station_id"].duplicated().any() or frame.empty:
        raise ValueError("Invalid or duplicate official station metadata")
    frame["country"] = COUNTRY
    frame["provider"] = PROVIDER
    frame["station_group_id"] = PROVIDER + ":" + frame["station_id"]
    return frame


def load_metadata(fetch=fetch_bytes):
    """Return official station catalogue, parameter dictionary and inventory."""
    return (parse_stations(fetch(META["stations"])),
            read_csv(fetch(META["parameters"])),
            read_csv(fetch(META["datainventory"])))


@dataclass(frozen=True)
class ArchiveAsset:
    station_id: str
    resolution: str
    name: str
    href: str
    lifecycle: str = "single"


def assets_from_item(item, station_id, *, include_now=False):
    station = _station_id(station_id)
    if str(item.get("id", "")).upper() != station:
        raise ValueError("STAC station identity mismatch")
    if item.get("collection", COLLECTION) != COLLECTION:
        raise ValueError("STAC collection mismatch")
    pattern = re.compile(r"ogd-smn_" + station.lower() +
                         r"_(t|h|d|m|y)(?:_(historical(?:_[0-9]{4}-[0-9]{4})?|recent|now))?\.csv")
    found = []
    for key, asset in item.get("assets", {}).items():
        name = str(key)
        match = pattern.fullmatch(name)
        if not match:
            continue
        lifecycle = (match.group(2) or "single").split("_")[0]
        if lifecycle not in LIFECYCLES[match.group(1)] and not (match.group(1) == "m" and lifecycle == "single"):
            continue
        if lifecycle == "now" and not include_now:
            continue
        href = _official(asset["href"])
        if urlparse(href).path.rsplit("/", 1)[-1] != name:
            raise ValueError("STAC asset name mismatch")
        if urlparse(href).path.split("/")[-2].lower() != station.lower():
            raise ValueError("STAC asset station path mismatch")
        found.append(ArchiveAsset(station, match.group(1), name, href, lifecycle))
    return tuple(sorted(found, key=lambda a: a.name))


def discover_assets(station_id, fetch=fetch_bytes, *, include_now=False):
    """Try station item, then bounded STAC catalogue pagination if absent."""
    station = _station_id(station_id)
    try:
        item = json.loads(fetch(f"{STAC}/items/{station.lower()}"))
    except HTTPError as exc:
        if exc.code != 404:
            raise
    else:
        return assets_from_item(item, station, include_now=include_now)
    url = f"{STAC}/items"
    seen = set()
    for _ in range(100):
        if url in seen:
            raise ValueError("STAC pagination cycle")
        seen.add(url)
        page = json.loads(fetch(_official(url)))
        for item in page.get("features", []):
            if str(item.get("id", "")).upper() == station:
                return assets_from_item(item, station, include_now=include_now)
        next_urls = [x["href"] for x in page.get("links", []) if x.get("rel") == "next"]
        if not next_urls:
            raise ValueError("Station not found in official STAC catalogue")
        if len(next_urls) != 1:
            raise ValueError("Ambiguous STAC pagination")
        url = next_urls[0]
    raise ValueError("STAC page budget exhausted")


def parse_observations(data, station_id, resolution, *, station_id_parser=_station_id):
    """Read native values and preserve UTC reference timestamps and missingness."""
    station = station_id_parser(station_id)
    if resolution not in RESOLUTIONS:
        raise ValueError("Unsupported native observation resolution")
    raw = read_csv(data)
    if not {"station_abbr", "reference_timestamp"}.issubset(raw.columns) or raw.empty:
        raise ValueError("Missing or empty observation schema")
    if not raw["station_abbr"].eq(station).fillna(False).all():
        raise ValueError("Observation station identity mismatch")
    idx = pd.DatetimeIndex(pd.to_datetime(raw.pop("reference_timestamp"),
                         format="%d.%m.%Y %H:%M", utc=True, errors="raise"))
    if idx.hasnans or idx.has_duplicates:
        raise ValueError("Missing or duplicate reference timestamps")
    if resolution == "t" and ((idx.minute % 10 != 0) | (idx.second != 0)).any():
        raise ValueError("Not native ten-minute timestamps")
    if resolution == "h" and ((idx.minute != 0) | (idx.second != 0)).any():
        raise ValueError("Not native hourly timestamps")
    if resolution in ("d", "m", "y") and ((idx.hour != 0) | (idx.minute != 0)).any():
        raise ValueError("Not native calendar timestamps")
    if resolution == "y" and ((idx.month != 1) | (idx.day != 1)).any():
        raise ValueError("Not native annual timestamps")
    if resolution == "m" and ((idx.day != 1) | (idx.hour != 0) | (idx.minute != 0)).any():
        raise ValueError("Not native monthly timestamps")
    frame = raw.drop(columns=["station_abbr"]).copy()
    # Keep any categorical or provider quality values as original strings.
    # Numeric-looking quality flags remain strings, preserving leading zeros.
    for col in frame:
        if col=="wcc006s0" or re.search(r"flag|quality|status|qualit|(?:^|_)qn(?:_|$)", col, re.I):
            continue
        numeric = pd.to_numeric(frame[col], errors="coerce")
        if (numeric.notna() | frame[col].isna()).all():
            frame[col] = numeric
    frame.index = idx.rename("reference_timestamp_utc")
    frame = frame.sort_index()
    frame.attrs.update(provider=PROVIDER, station_id=station, resolution=resolution,
                       source_csv_headers=raw.attrs.get("source_csv_headers", ()),
                       attribution=ATTRIBUTION, timezone="UTC",
                       interval_semantics={"t":"interval_end", "h":"source_reference_pre2018_synop_or_interval_end",
                       "d":"parameter_specific_day_start", "m":"interval_start", "y":"interval_start"}[resolution])
    return frame


def hourly_semantics(index):
    """Provider documents a change in hourly aggregation beginning in 2018.

    Do not silently align pre-2018 SYNOP bins to ordinary hourly intervals.
    """
    idx = pd.DatetimeIndex(index)
    if idx.tz is None:
        raise ValueError("UTC timestamps required")
    return pd.Series(["synop_reference" if x.year < 2018 else "interval_end"
                      for x in idx.tz_convert("UTC")], index=idx)


def load_asset(asset, fetch=fetch_bytes):
    frame = parse_observations(fetch(_official(asset.href)), asset.station_id, asset.resolution)
    frame.attrs["source_reference"] = asset.href
    frame.attrs["archive_lifecycle"] = asset.lifecycle
    return frame

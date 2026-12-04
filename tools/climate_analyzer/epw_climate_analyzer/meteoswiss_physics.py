"""R2.33C2 source-specific physical normalization; candidate only.

Official parameter/inventory metadata is required. No shared registry mutation.
Monthly records keep calendar-month semantics and are not hourly datasets.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import pandas as pd
import numpy as np

from .meteoswiss import PROVIDER, COUNTRY, ATTRIBUTION, discover_assets, load_asset, fetch_bytes
from .climate_model import (ClimateLocation, ClimateTemporalMetadata,
                            ClimateProvenance, build_canonical_dataset,
                            CANONICAL_VARIABLES)


@dataclass(frozen=True)
class Field:
    target: str
    unit: str
    statistic: str
    low: float | None = None
    high: float | None = None


def _fields(res):
    r = res
    out = {
        f"tre200{r}0": Field("dry_bulb_temperature_c", "c", "mean"),
        f"tre200{r}n": Field("dry_bulb_temperature_min_c", "c", "min"),
        f"tre200{r}x": Field("dry_bulb_temperature_max_c", "c", "max"),
        f"ure200{r}0": Field("relative_humidity_pct", "%", "mean", 0, 100),
        f"presta{r}0": Field("atmospheric_station_pressure_pa", "hpa", "mean", 0),
        f"fkl010{r}0": Field("wind_speed_m_s", "m/s", "mean", 0),
        f"fkl010{r}1": Field("wind_gust_speed_m_s", "m/s", "max", 0),
        f"gre000{r}0": Field("global_horizontal_radiation_wh_m2", "w/m2", "mean"),
        f"oli000{r}0": Field("horizontal_infrared_radiation_intensity_wh_m2", "w/m2", "mean", 0),
        f"sre000{r}0": Field("sunshine_duration_s", "min", "sum", 0),
        # Total precipitation is not liquid-only; retain separate provider field
        # until shared canonical total precipitation contract is admitted.
        f"rre150{r}0": Field("meteoswiss_total_precipitation_mm", "mm", "sum", 0),
    }
    if r == "h":
        out.update({
            "tde200h0": Field("dew_point_temperature_c", "c", "mean"),
            "dkl010h0": Field("wind_direction_deg", "deg", "mean", 0, 360),
            "ods000h0": Field("diffuse_horizontal_radiation_wh_m2", "w/m2", "mean"),
            "htoauths": Field("snow_depth_cm", "cm", "current", 0),
            "tso010hs": Field("ground_temperature_0_10m_c", "c", "current"),
            "tso020hs": Field("ground_temperature_0_20m_c", "c", "current"),
        })
    else:
        out.update({
            "tso010m0": Field("ground_temperature_0_10m_c", "c", "mean"),
            "tso020m0": Field("ground_temperature_0_20m_c", "c", "mean"),
        })
    return out


FIELDS = {r: _fields(r) for r in ("h", "m")}


def _unit(value):
    v = str(value).strip().lower().replace(" ", "").replace("²", "2").replace("°", "")
    return {"celsius": "c", "degree_celsius": "c", "degc": "c", "percent": "%",
            "hectopascal": "hpa", "mbar": "hpa", "meter_per_second": "m/s",
            "watt_per_square_meter": "w/m2", "w/m^2": "w/m2", "minute": "min",
            "minutes": "min", "millimeter": "mm", "centimeter": "cm",
            "degree": "deg", "degrees": "deg"}.get(v, v)


def _column(frame, candidates, explicit=None):
    if explicit is not None:
        if explicit not in frame.columns:
            raise ValueError(f"Unknown metadata column: {explicit}")
        return explicit
    found = [x for x in candidates if x in frame.columns]
    if len(found) != 1:
        raise ValueError(f"Metadata schema requires explicit reconciliation: {found}; {list(frame.columns)}")
    return found[0]


def parameter_dictionary(raw, *, code=None, unit=None, description=None):
    code = _column(raw, ("parameter_shortname", "parameter_id", "parameter", "parameter_code", "parameter_abbr"), code)
    unit = _column(raw, ("parameter_unit", "unit", "unit_of_measurement"), unit)
    description = _column(raw, ("parameter_description_en", "parameter_name_en", "parameter_longname_en", "description_en", "description"), description)
    result = {}
    for _, row in raw.iterrows():
        if pd.isna(row[code]) or pd.isna(row[unit]) or pd.isna(row[description]):
            continue
        key = str(row[code]).strip()
        if key in result:
            raise ValueError(f"Duplicate parameter metadata: {key}")
        raw_unit = str(row[unit]).strip()
        if not raw_unit:
            continue
        result[key] = {"unit": "deg" if raw_unit == "°" else _unit(raw_unit),
                       "description": str(row[description]).strip().lower()}
    return result


def _timestamp(value):
    if pd.isna(value) or not str(value).strip():
        return None
    if isinstance(value, pd.Timestamp):
        return value.tz_localize("UTC") if value.tz is None else value.tz_convert("UTC")
    s = str(value).strip()
    if re.fullmatch(r"\d{2}\.\d{2}\.\d{4}(?: \d{2}:\d{2})?", s):
        return pd.to_datetime(s, dayfirst=True, utc=True, errors="raise")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[ T].*)?", s):
        return pd.to_datetime(s, utc=True, errors="raise")
    raise ValueError("Unrecognized inventory date: " + s)


def inventory_windows(raw, station, *, station_col=None, code=None, start=None, end=None):
    station_col = _column(raw, ("station_abbr", "station_id", "station"), station_col)
    code = _column(raw, ("parameter_shortname", "parameter_id", "parameter", "parameter_code", "parameter_abbr"), code)
    start = _column(raw, ("data_since", "date_from", "start_date", "parameter_data_since", "data_start", "reference_timestamp_from"), start)
    end = _column(raw, ("data_till", "data_until", "date_to", "end_date", "parameter_data_until", "data_end", "reference_timestamp_to"), end)
    result = {}
    for _, row in raw.loc[raw[station_col].astype("string").str.upper().eq(station.upper()).fillna(False)].iterrows():
        if pd.isna(row[code]):
            raise ValueError("Missing inventory parameter")
        lo, hi = _timestamp(row[start]), _timestamp(row[end])
        if lo is None or (hi is not None and hi < lo):
            raise ValueError("Invalid inventory date window")
        result.setdefault(str(row[code]).strip(), []).append((lo, hi))
    return result


def interval_bounds(index, resolution):
    idx = pd.DatetimeIndex(index)
    if idx.tz is None or idx.has_duplicates or idx.hasnans:
        raise ValueError("Unique UTC-aware timestamps required")
    idx = idx.tz_convert("UTC")
    if resolution == "h":
        if ((idx.minute != 0) | (idx.second != 0) | (idx.microsecond != 0)).any():
            raise ValueError("Hourly reference not aligned")
        # Six 10-minute END timestamps: pre-2018 15:50..16:40 implies
        # physical interval (15:40,16:40]; from 2018 15:10..16:00 -> (15:00,16:00].
        offset = pd.to_timedelta(np.where(idx.year < 2018, 40, 0), unit="min")
        end = idx + offset
        start = end - pd.Timedelta(hours=1)
    elif resolution == "m":
        if ((idx.day != 1) | (idx.hour != 0) | (idx.minute != 0) | (idx.second != 0)).any():
            raise ValueError("Monthly reference not aligned")
        start = idx
        end = idx + pd.offsets.MonthBegin(1)
    else:
        raise ValueError("Unsupported resolution")
    return pd.DataFrame({"start": start, "end": end,
                         "hours": (end - start) / pd.Timedelta(hours=1)}, index=idx)


def _stat_matches(desc, stat):
    patterns = {"mean": r"\b(mean|average)\b", "min": r"\b(minimum|min)\b",
                "max": r"\b(maximum|max)\b", "sum": r"\b(sum|total)\b",
                "current": r"\b(current|instantaneous)\b"}
    return bool(re.search(patterns[stat], desc))


def normalize_observations(raw, metadata, windows, *, resolution):
    if raw.empty or resolution not in FIELDS or raw.attrs.get("resolution") != resolution:
        raise ValueError("Empty frame or inconsistent source resolution")
    bounds = interval_bounds(raw.index, resolution)
    out = pd.DataFrame(index=bounds.index)
    audit = {}
    for code, spec in FIELDS[resolution].items():
        if code not in raw or not raw[code].notna().any():
            audit[code] = {"status": "no_observations"}
            continue
        info = metadata.get(code)
        if not info or info["unit"] != spec.unit or not _stat_matches(info["description"], spec.statistic):
            audit[code] = {"status": "metadata_mismatch", "metadata": info}
            continue
        periods = windows.get(code, [])
        if not periods:
            audit[code] = {"status": "inventory_missing"}
            continue
        allowed = np.zeros(len(out), dtype=bool)
        for lo, hi in periods:
            # Date-only inventory limits describe whole days. Preserve a whole
            # terminal date instead of excluding hourly observations after midnight.
            end = hi + pd.Timedelta(days=1) if hi is not None and hi == hi.normalize() else hi
            allowed |= np.asarray((out.index >= lo) & ((out.index < end) if end is not None else True))
        v = pd.to_numeric(raw[code], errors="raise").astype(float)
        v.index = out.index
        valid = np.isfinite(v) & allowed
        if spec.low is not None:
            valid &= v >= spec.low
        if spec.target == "atmospheric_station_pressure_pa":
            valid &= v > 0
        if spec.high is not None:
            valid &= v <= spec.high
        if spec.target == "sunshine_duration_s":
            valid &= v <= bounds.hours * 60
        # Retain negative published shortwave readings in native archive; do not
        # pass negative energy to engineering calculations.
        if spec.unit == "w/m2":
            valid &= v >= 0
        clean = v.where(valid)
        if not clean.notna().any():
            audit[code] = {"status": "no_admitted_values", "rejected": int(v.notna().sum())}
            continue
        if spec.unit == "hpa":
            clean *= 100
        elif spec.unit == "min":
            clean *= 60
        elif spec.unit == "w/m2":
            clean *= bounds.hours
        out[spec.target] = clean
        audit[code] = {"status": "mapped", "target": spec.target,
                       "valid": int(clean.count()), "rejected": int(v.notna().sum()-clean.count()),
                       "source_unit": spec.unit, "source_statistic": spec.statistic}
    if not any(k in CANONICAL_VARIABLES for k in out):
        raise ValueError(f"No canonical observations admitted: {audit}")
    out.attrs.update(raw.attrs)
    out.attrs.update(resolution=resolution, canonical_calendar_mode="historical",
                     canonical_timezone_name="UTC", canonical_time_granularity="calendar_month" if resolution == "m" else "hour",
                     source_parameter_audit=audit, source_interval_hours=tuple(float(x) for x in bounds.hours))
    return out, audit


def merge_native(frames):
    """Deduplicate identical boundary rows only; conflicting revisions fail closed."""
    if not frames:
        raise ValueError("No matching official archives")
    attrs = frames[0].attrs.copy()
    columns = list(frames[0].columns)
    if len(set(columns)) != len(columns):
        raise ValueError("Duplicate archive columns")
    for f in frames:
        if set(f.columns) != set(columns) or f.columns.has_duplicates:
            raise ValueError("Mixed native archive schemas")
        for key in ("provider", "station_id", "resolution", "network", "series_kind", "calendar"):
            if f.attrs.get(key) != attrs.get(key):
                raise ValueError("Mixed native station or resolution")
    joined = pd.concat([f[columns] for f in frames]).sort_index(kind="stable")
    dup = joined.loc[joined.index.duplicated(keep=False)]
    for _, group in dup.groupby(level=0):
        if not (group.eq(group.iloc[0]).fillna(False) | (group.isna() & group.iloc[0].isna())).all().all():
            raise ValueError("Conflicting overlapping source revisions")
    joined = joined.loc[~joined.index.duplicated()].copy()
    joined.attrs = attrs
    joined.attrs["source_references"] = tuple(f.attrs.get("source_reference", "") for f in frames)
    return joined


def load_native_period(station, resolution, start, end, *, fetch=fetch_bytes):
    lo, hi = _timestamp(start), _timestamp(end)
    if lo is None or hi is None or hi < lo or resolution not in FIELDS:
        raise ValueError("Invalid native period")
    assets = []
    for a in discover_assets(station, fetch):
        if a.resolution != resolution:
            continue
        match = re.search(r"historical_(\d{4})-(\d{4})", a.name)
        if match and (int(match[2]) < lo.year or int(match[1]) > hi.year):
            continue
        if "_recent" in a.name and hi.year < pd.Timestamp.now(tz="UTC").year:
            continue
        assets.append(a)
    if len(assets) > 24:
        raise ValueError("Archive request exceeds bounded asset budget")
    raw = merge_native([load_asset(a, fetch) for a in assets])
    selected = raw.loc[(raw.index >= lo) & (raw.index <= hi)].copy()
    if selected.empty:
        raise ValueError("No native data within requested reference interval")
    selected.attrs.update(raw.attrs)
    selected.attrs.update(canonical_requested_start=str(lo), canonical_requested_end=str(hi))
    return selected


def make_hourly_dataset(frame, station):
    """Only post-2018 hourly data may enter the ordinary shared hourly route."""
    if frame.attrs.get("resolution") != "h" or (frame.index.year < 2018).any() or not frame.attrs.get("source_parameter_audit"):
        raise ValueError("Native monthly or pre-2018 SYNOP series require separate analysis route")
    if str(station["station_id"]) != frame.attrs.get("station_id"):
        raise ValueError("Canonical location identity mismatch")
    location = ClimateLocation(latitude=float(station["latitude"]), longitude=float(station["longitude"]),
        elevation_m=float(station["elevation_m"]) if pd.notna(station["elevation_m"]) else None,
        city=str(station["name"]), state=str(station["region"]), country=COUNTRY,
        station_id=str(station["station_id"]))
    return build_canonical_dataset(climate_id=f"meteoswiss:{location.station_id}:h",
        display_name=f"MeteoSwiss — {location.city}", data=frame, location=location,
        temporal=ClimateTemporalMetadata(60, "historical", "UTC", "interval_end",
                                        tuple(sorted(set(frame.index.year)))),
        provenance=ClimateProvenance(PROVIDER, "SwissMetNet", "CSV", ATTRIBUTION,
            source_reference="; ".join(frame.attrs.get("source_references", ())) or frame.attrs.get("source_reference", ""),
            provider_station_id=location.station_id))

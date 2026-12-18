"""Automatic interpretation text for climate charts.

The functions in this module create short, calculation-based comments that are
shown below interactive charts. They are intentionally concise and deterministic
so that the site can be used in reports and design discussions.
"""

from __future__ import annotations

import math

import pandas as pd

from .aggregations import native_interval_hours
from .temporal_filtering import CHRONOLOGICAL, time_basis


def _fmt(value: float, digits: int = 1) -> str:
    """Format a numeric value for compact chart interpretation."""
    if pd.isna(value):
        return "n/a"
    from .i18n.formatting import format_number
    return format_number(float(value),locale="en",decimals=digits)


def _duration_hours_from_count(df: pd.DataFrame, count: float | int) -> float:
    """Convert a number of present source records to observed physical hours."""
    return float(count) * native_interval_hours(df)


def _fmt_hours(value: float) -> str:
    """Format duration without inventing integer hours for sub-hourly data."""
    numeric = float(value)
    if math.isclose(numeric, round(numeric), abs_tol=1e-9):
        return f"{int(round(numeric)):,}"
    return f"{numeric:,.2f}".rstrip("0").rstrip(".")


def _valid_record_sentence(df: pd.DataFrame, count: int) -> str:
    """Preserve legacy hourly wording while describing sub-hourly data correctly."""
    interval_h = native_interval_hours(df)
    if math.isclose(interval_h, 1.0, abs_tol=1e-9):
        return f"The selected period contains {count:,} valid hourly values. "
    observed_h = _duration_hours_from_count(df, count)
    return (
        f"The selected period contains {count:,} valid source records representing "
        f"{_fmt_hours(observed_h)} observed hours. "
    )


def _interannual_mean_sentence(df: pd.DataFrame, column: str, label: str, unit: str) -> str:
    """Summarize real-year mean evolution for chronological multi-year data."""
    if not isinstance(df.index, pd.DatetimeIndex) or time_basis(df) != CHRONOLOGICAL:
        return ""
    numeric = pd.to_numeric(df.get(column), errors="coerce")
    if numeric is None:
        return ""
    annual = numeric.groupby(pd.DatetimeIndex(df.index).year).mean().dropna()
    if len(annual) < 2:
        return ""
    first_year, last_year = int(annual.index[0]), int(annual.index[-1])
    low_year, high_year = int(annual.idxmin()), int(annual.idxmax())
    return (
        f" Across real years, annual mean {label} changes from {_fmt(annual.iloc[0])} {unit} in {first_year} "
        f"to {_fmt(annual.iloc[-1])} {unit} in {last_year}; the lowest annual mean is {_fmt(annual.min())} {unit} "
        f"({low_year}) and the highest is {_fmt(annual.max())} {unit} ({high_year})."
    )


def variable_interpretation(
    df: pd.DataFrame,
    column: str,
    label: str,
    unit: str,
    high_threshold: float | None = None,
    low_threshold: float | None = None,
) -> str:
    """Return a short statistical interpretation for one climate variable."""
    values = df[column].dropna()
    if values.empty:
        return f"No valid {label} data are available for the selected filter."

    mean = values.mean()
    minimum = values.min()
    maximum = values.max()
    p05 = values.quantile(0.05)
    p95 = values.quantile(0.95)
    text = (
        _valid_record_sentence(df, len(values))
        + f"Mean {label} is {_fmt(mean)} {unit}; the range is {_fmt(minimum)}...{_fmt(maximum)} {unit}. "
        f"The middle 90% of observations lies between {_fmt(p05)} and {_fmt(p95)} {unit}; only about 5% are lower and about 5% are higher."
        + _interannual_mean_sentence(df, column, label, unit)
    )
    if high_threshold is not None:
        high_hours = _duration_hours_from_count(df, int((values > high_threshold).sum()))
        text += f" {_fmt_hours(high_hours)} hours exceed {high_threshold:g} {unit}."
    if low_threshold is not None:
        low_hours = _duration_hours_from_count(df, int((values < low_threshold).sum()))
        text += f" {_fmt_hours(low_hours)} hours are below {low_threshold:g} {unit}."
    return text


def temperature_interpretation(df: pd.DataFrame, heat_threshold: float, cool_threshold: float) -> str:
    """Interpret outdoor dry-bulb temperature for HVAC and passive design."""
    t = df["dry_bulb_temperature_c"].dropna()
    if t.empty:
        return "No valid dry-bulb temperature data are available."
    cold_hours = _duration_hours_from_count(df, int((t < heat_threshold).sum()))
    hot_hours = _duration_hours_from_count(df, int((t > cool_threshold).sum()))
    # Group 20:00–06:59 as *one overnight period*, anchored on its start day.
    # Exclude truncated nights rather than classifying missing values as warm.
    night_mask = (df.index.hour >= 20) | (df.index.hour <= 6)
    night = pd.to_numeric(df.loc[night_mask,"dry_bulb_temperature_c"],errors="coerce")
    night_start = night.index.normalize() - pd.to_timedelta((night.index.hour <= 6).astype(int),unit="D")
    by_night = night.groupby(night_start)
    expected_night_records = int(math.ceil(11.0 / native_interval_hours(df) - 1e-9))
    tropical_nights = int(((by_night.count() >= expected_night_records) & (by_night.min() >= 20.)).sum())
    amplitude = df["dry_bulb_temperature_c"].resample("D").agg(lambda x: x.max() - x.min()).mean()
    return (
        f"Mean outdoor temperature is {_fmt(t.mean())} °C. "
        f"There are {_fmt_hours(cold_hours)} hours below {heat_threshold:g} °C and {_fmt_hours(hot_hours)} hours above {cool_threshold:g} °C. "
        f"The average daily temperature amplitude is {_fmt(amplitude)} K. "
        f"Complete 20:00–06:59 overnight periods with sampled night minimum ≥20 °C: {tropical_nights:,}. "
        "The overnight duration indicates how frequently prolonged warm nights occur."
        + _interannual_mean_sentence(df, "dry_bulb_temperature_c", "outdoor temperature", "°C")
    )


def degree_day_interpretation(df: pd.DataFrame) -> str:
    """Interpret heating and cooling degree-hour proxies."""
    hdh = df.get("heating_degree_hours_kh", pd.Series(dtype=float)).sum()
    cdh = df.get("cooling_degree_hours_kh", pd.Series(dtype=float)).sum()
    hdd = hdh / 24.0
    cdd = cdh / 24.0
    dominant = "heating-dominated" if hdd > cdd else "cooling-dominated"
    return (
        f"The selected thresholds produce {hdd:,.0f} K·d of heating and {cdd:,.0f} K·d of cooling "
        "as hourly-derived degree-day equivalents (degree-hours / 24). "
        "The hourly-derived degree-day equivalents integrate the temperature difference for each observed hour. "
        f"On this simplified hourly-derived basis the climate is {dominant}."
    )


def natural_ventilation_interpretation(
    df: pd.DataFrame, mask: pd.Series,
    t_min_c: float = 16.0, t_max_c: float = 26.0, d_max_g_kg: float = 9.0,
) -> str:
    """Interpret the selected outdoor-air screening result and its limiting variables."""
    aligned = mask.reindex(df.index).fillna(False).astype(bool)
    suitable_records = int(aligned.sum())
    hours = _duration_hours_from_count(df, suitable_records)
    share = suitable_records / max(len(df), 1) * 100.0
    month = df["month_index"] if "month_index" in df else pd.Series(df.index.month, index=df.index)
    monthly_hours = aligned.astype(int).groupby(month).sum() * native_interval_hours(df)
    summary = (
        f"Natural ventilation is suitable for {_fmt_hours(hours)} hours ({share:.1f}% of the selected period) "
        f"under the active outdoor-air criteria. "
    )
    if suitable_records > 0 and not monthly_hours.empty:
        best_month = int(monthly_hours.idxmax())
        summary += (
            f"The strongest month is {best_month} with "
            f"{_fmt_hours(float(monthly_hours.max()))} suitable hours. "
            "The seasonal distribution informs operable-opening and hybrid-mode schedules."
        )
    else:
        t = pd.to_numeric(
            df.get("dry_bulb_temperature_c", pd.Series(index=df.index, dtype=float)),
            errors="coerce",
        )
        w = pd.to_numeric(
            df.get("humidity_ratio_g_kg", pd.Series(index=df.index, dtype=float)),
            errors="coerce",
        )
        thermal_hours = _duration_hours_from_count(
            df, int(t.between(t_min_c, t_max_c).sum())
        )
        combined_hours = _duration_hours_from_count(
            df, int((t.between(t_min_c, t_max_c) & w.le(d_max_g_kg)).sum())
        )
        summary += (
            f"The temperature window {t_min_c:g}–{t_max_c:g} °C admits "
            f"{_fmt_hours(thermal_hours)} hours, and the {d_max_g_kg:g} g/kg "
            f"moisture screen retains {_fmt_hours(combined_hours)} hours. "
            "Review air-movement and adaptive-comfort strategies for alternative "
            "ventilation operating conditions."
        )
    return summary

def solar_interpretation(df: pd.DataFrame) -> str:
    """Interpret solar radiation availability and cooling-risk coincidence."""
    ghi = df["global_horizontal_radiation_wh_m2"].dropna().clip(lower=0)
    if ghi.empty:
        return "No valid global horizontal radiation data are available."
    annual = ghi.sum() / 1000.0
    sunny_hot = _duration_hours_from_count(
        df,
        int(((df["global_horizontal_radiation_wh_m2"] > 300) & (df["dry_bulb_temperature_c"] > 24)).sum()),
    )
    diffuse_share = df["diffuse_horizontal_radiation_wh_m2"].sum() / max(df["global_horizontal_radiation_wh_m2"].sum(), 1)
    return (
        f"Selected-period horizontal irradiation is approximately {annual:,.0f} kWh/m². "
        f"The diffuse fraction is about {diffuse_share * 100:.1f}% of GHI. "
        f"There are {_fmt_hours(sunny_hot)} hours with GHI above 300 Wh/m² and outdoor temperature above 24 °C; these hours are relevant for solar shading and cooling-risk assessment."
    )


def wind_interpretation(df: pd.DataFrame) -> str:
    """Interpret wind-speed and wind-direction data."""
    speed = df["wind_speed_m_s"].dropna()
    if speed.empty:
        return "No valid wind data are available."
    calm = _duration_hours_from_count(df, int((speed < 1.0).sum()))
    strong = _duration_hours_from_count(df, int((speed > 8.0).sum()))
    mean = speed.mean()
    return (
        f"Mean wind speed is {_fmt(mean)} m/s. "
        f"There are {_fmt_hours(calm)} calm hours below 1 m/s and {_fmt_hours(strong)} strong-wind hours above 8 m/s. "
        f"Combining the wind rose with outdoor temperature and humidity identifies promising seasonal cross-ventilation periods."
    )


def sky_interpretation(df: pd.DataFrame) -> str:
    """Interpret sky cover and daylight availability."""
    cover = df["total_sky_cover_tenths"].dropna()
    illum = df.get("global_horizontal_illuminance_lux", pd.Series(dtype=float)).dropna()
    if cover.empty and illum.empty:
        return "No valid sky cover or illuminance data are available."
    text = ""
    if not cover.empty:
        clear = _duration_hours_from_count(df, int((cover <= 2).sum()))
        overcast = _duration_hours_from_count(df, int((cover >= 8).sum()))
        text += f"The file contains {_fmt_hours(clear)} clear-sky hours and {_fmt_hours(overcast)} overcast hours based on total sky cover. "
    if not illum.empty:
        daylight = _duration_hours_from_count(df, int((illum > 10000).sum()))
        text += f"Global horizontal illuminance exceeds 10,000 lux for {_fmt_hours(daylight)} hours, indicating useful daylight availability for façade and daylighting studies."
    return text


def psychrometric_interpretation(df: pd.DataFrame) -> str:
    """Interpret psychrometric conditions and preserve real-year change."""
    d = df["humidity_ratio_g_kg"].dropna()
    h = df["moist_air_enthalpy_kj_kg"].dropna()
    if d.empty or h.empty:
        return "No valid psychrometric data are available."
    dry = _duration_hours_from_count(df, int((d < 3).sum()))
    humid = _duration_hours_from_count(df, int((d > 10).sum()))
    high_enthalpy = _duration_hours_from_count(df, int((h > 55).sum()))
    text = (
        f"The humidity-ratio range is {_fmt(d.min())}...{_fmt(d.max())} g/kg. "
        f"There are {_fmt_hours(dry)} very dry hours below 3 g/kg and {_fmt_hours(humid)} humid hours above 10 g/kg. "
        f"{_fmt_hours(high_enthalpy)} hours exceed 55 kJ/kg moist-air enthalpy, which is relevant for economizer and cooling/dehumidification decisions."
    )
    if isinstance(df.index, pd.DatetimeIndex) and time_basis(df) == CHRONOLOGICAL:
        years = pd.DatetimeIndex(df.index).year
        unique_years = sorted({int(value) for value in years})
        if len(unique_years) >= 2:
            annual_rows = []
            interval_h = native_interval_hours(df)
            for year in unique_years:
                mask = years == year
                d_year = pd.to_numeric(df.loc[mask, "humidity_ratio_g_kg"], errors="coerce").dropna()
                h_year = pd.to_numeric(df.loc[mask, "moist_air_enthalpy_kj_kg"], errors="coerce").dropna()
                if d_year.empty or h_year.empty:
                    continue
                annual_rows.append(
                    {
                        "year": year,
                        "mean_d": float(d_year.mean()),
                        "p95_d": float(d_year.quantile(0.95)),
                        "high_enthalpy_h": float((h_year > 55.0).sum()) * interval_h,
                    }
                )
            if len(annual_rows) >= 2:
                first = annual_rows[0]
                last = annual_rows[-1]
                wettest = max(annual_rows, key=lambda row: row["p95_d"])
                text += (
                    f" Across real years, mean humidity ratio changes from {first['mean_d']:.1f} g/kg in {first['year']} "
                    f"to {last['mean_d']:.1f} g/kg in {last['year']}; the highest annual P95 is {wettest['p95_d']:.1f} g/kg "
                    f"in {wettest['year']}. High-enthalpy duration changes from {_fmt_hours(first['high_enthalpy_h'])} to "
                    f"{_fmt_hours(last['high_enthalpy_h'])} hours between the first and last represented years."
                )
    return text


def hvac_interpretation(df: pd.DataFrame) -> str:
    """Interpret HVAC-oriented climate indicators."""
    heat_hours = _duration_hours_from_count(df, int((df["dry_bulb_temperature_c"] < 18).sum()))
    cool_hours = _duration_hours_from_count(df, int((df["dry_bulb_temperature_c"] > 26).sum()))
    dehum_hours = _duration_hours_from_count(df, int((df["humidity_ratio_g_kg"] > 10).sum()))
    humid_hours = _duration_hours_from_count(df, int((df["humidity_ratio_g_kg"] < 3).sum()))
    return (
        f"Using simple outdoor-air thresholds, heating is indicated for {_fmt_hours(heat_hours)} hours and cooling for {_fmt_hours(cool_hours)} hours. "
        f"Latent treatment is also relevant: {_fmt_hours(dehum_hours)} hours exceed 10 g/kg and {_fmt_hours(humid_hours)} hours are below 3 g/kg. "
        f"The frequency of these outdoor conditions informs ventilation heat-recovery, moisture-treatment and solar-control strategies; plant sizing incorporates building heat balances, schedules and design airflow."
    )


def data_quality_interpretation(issue_count: int, error_count: int) -> str:
    """Interpret the EPW data-quality diagnostics table."""
    if issue_count == 0:
        return "No common EPW data-quality issues were detected by the built-in checks."
    return (
        f"The diagnostics found {issue_count} issue categories, including {error_count} error-level categories. "
        f"Review these items before using the file for design decisions, especially if solar radiation, humidity or wind fields are critical."
    )

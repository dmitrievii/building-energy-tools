"""Decision-support indicators for climate-responsive design."""

from __future__ import annotations

import pandas as pd

from .aggregations import native_interval_hours, threshold_count_by_period


def add_degree_metrics(
    df: pd.DataFrame,
    heating_base_c: float = 18.0,
    cooling_base_c: float = 26.0,
) -> pd.DataFrame:
    """Add hourly heating and cooling degree-hour proxy columns."""
    data = df.copy()
    t = data["dry_bulb_temperature_c"]
    data["heating_degree_hours_kh"] = (heating_base_c - t).clip(lower=0)
    data["cooling_degree_hours_kh"] = (t - cooling_base_c).clip(lower=0)
    return data


def natural_ventilation_condition(
    df: pd.DataFrame,
    t_min_c: float = 16.0,
    t_max_c: float = 26.0,
    d_max_g_kg: float = 9.0,
    rh_max_pct: float | None = None,
    wind_min_m_s: float | None = None,
    wind_max_m_s: float | None = None,
    occupied_only: bool = False,
    occupied_start_hour: int = 8,
    occupied_end_hour: int = 18,
    weekdays_only: bool = False,
) -> pd.Series:
    """Return a Boolean mask for outdoor-air natural ventilation suitability.

    When ``occupied_only`` is true, the mask is additionally restricted to the
    user-defined occupied-hour interval. Intervals may cross midnight, for
    example 22...6. ``weekdays_only`` keeps Monday through Friday only.
    """
    condition = df["dry_bulb_temperature_c"].between(t_min_c, t_max_c)
    if "humidity_ratio_g_kg" in df.columns:
        moisture = pd.to_numeric(df["humidity_ratio_g_kg"], errors="coerce")
        condition &= moisture.between(0.0, d_max_g_kg)
    else:
        condition &= False  # A moisture-qualified screen requires moisture observations.
    if rh_max_pct is not None:
        condition &= df["relative_humidity_pct"] <= rh_max_pct
    if wind_min_m_s is not None:
        condition &= df["wind_speed_m_s"] >= wind_min_m_s
    if wind_max_m_s is not None:
        condition &= df["wind_speed_m_s"] <= wind_max_m_s
    if occupied_only:
        start = int(max(0, min(23, occupied_start_hour)))
        end = int(max(0, min(23, occupied_end_hour)))
        if start <= end:
            occupied_mask = df["hour_of_day"].between(start, end)
        else:
            occupied_mask = (df["hour_of_day"] >= start) | (df["hour_of_day"] <= end)
        if weekdays_only:
            occupied_mask &= pd.Series(df.index.weekday < 5, index=df.index)
        condition &= occupied_mask
    return condition.fillna(False)


def night_flushing_reference(df, night_start_hour=22, night_end_hour=6):
    """Return night-clock mask and complete reference-day maximum, shared by screens."""
    start = int(max(0, min(23, night_start_hour)))
    end = int(max(0, min(23, night_end_hour)))
    # Analysis-frame timestamps already encode the selected analysis clock.
    hour = df["hour_of_day"] if "hour_of_day" in df else pd.Series(df.index.hour,index=df.index)

    crosses_midnight = start > end
    if crosses_midnight:
        is_night = (hour >= start) | (hour <= end)
    else:
        is_night = hour.between(start, end)

    # A preceding hot day must be completely observed. A partial day with
    # one hot reading must not qualify the following night.
    observed_t = pd.to_numeric(df["dry_bulb_temperature_c"], errors="coerce")
    daily_max = observed_t.resample("D").max()
    daily_observed_hours = observed_t.resample("D").count() * native_interval_hours(df)
    expected_hours = pd.Series(
        [(day + pd.DateOffset(days=1) - day).total_seconds() / 3600
         for day in daily_max.index],
        index=daily_max.index, dtype=float,
    )
    daily_max = daily_max.where(
        (daily_observed_hours - expected_hours).abs() <= 1e-7
    )
    normalized_days = pd.DatetimeIndex(df.index).normalize()

    current_day_max = pd.Series(
        daily_max.reindex(normalized_days).to_numpy(),
        index=df.index,
        dtype=float,
    )
    previous_day_max = pd.Series(
        daily_max.shift(1).reindex(normalized_days).to_numpy(),
        index=df.index,
        dtype=float,
    )

    if crosses_midnight:
        hot_day_reference = current_day_max.copy()
        early_morning = hour <= end
        hot_day_reference.loc[early_morning] = previous_day_max.loc[early_morning]
    else:
        if end <= 12:
            hot_day_reference = previous_day_max
        else:
            hot_day_reference = current_day_max

    return is_night, hot_day_reference


def night_flushing_condition(
    df: pd.DataFrame,
    day_hot_threshold_c: float = 26.0,
    night_max_c: float = 20.0,
    night_start_hour: int = 22,
    night_end_hour: int = 6,
) -> pd.Series:
    """Screen cool night hours against the same complete reference day."""
    is_night, hot_day_reference = night_flushing_reference(df, night_start_hour, night_end_hour)
    return (is_night & df["dry_bulb_temperature_c"].le(night_max_c)
            & hot_day_reference.ge(day_hot_threshold_c)).fillna(False)


def economizer_condition(
    df: pd.DataFrame,
    return_air_enthalpy_kj_kg: float = 50.0,
    t_min_c: float = 5.0,
    t_max_c: float = 24.0,
) -> pd.Series:
    """Return a Boolean mask for simple air-side economizer availability."""
    condition = df["moist_air_enthalpy_kj_kg"] < return_air_enthalpy_kj_kg
    condition &= df["dry_bulb_temperature_c"].between(t_min_c, t_max_c)
    return condition.fillna(False)


def dehumidification_condition(df: pd.DataFrame, d_target_g_kg: float = 10.0) -> pd.Series:
    """Return a Boolean mask for hours exceeding a target outdoor humidity ratio."""
    return (df["humidity_ratio_g_kg"] > d_target_g_kg).fillna(False)


def humidification_condition(df: pd.DataFrame, d_target_g_kg: float = 3.0) -> pd.Series:
    """Return a Boolean mask for hours below a target outdoor humidity ratio."""
    return (df["humidity_ratio_g_kg"] < d_target_g_kg).fillna(False)


def shading_condition(
    df: pd.DataFrame,
    t_threshold_c: float = 24.0,
    ghi_threshold_wh_m2: float = 250.0,
) -> pd.Series:
    """Return a Boolean mask for hours where solar shading is likely useful."""
    condition = df["dry_bulb_temperature_c"] >= t_threshold_c
    condition &= df["global_horizontal_radiation_wh_m2"] >= ghi_threshold_wh_m2
    return condition.fillna(False)


def comfort_condition(
    df: pd.DataFrame,
    t_min_c: float = 20.0,
    t_max_c: float = 26.0,
    d_min_g_kg: float | None = None,
    d_max_g_kg: float | None = 12.0,
) -> pd.Series:
    """Return a Boolean mask for a simple outdoor-air comfort zone."""
    condition = df["dry_bulb_temperature_c"].between(t_min_c, t_max_c)
    if d_min_g_kg is not None:
        condition &= df["humidity_ratio_g_kg"] >= d_min_g_kg
    if d_max_g_kg is not None:
        condition &= df["humidity_ratio_g_kg"] <= d_max_g_kg
    return condition.fillna(False)


def _has_numeric(df: pd.DataFrame, column: str) -> bool:
    if column not in df.columns:
        return False
    return bool(pd.to_numeric(df[column], errors="coerce").notna().any())


PASSIVE_LABELS = {
    "Comfort without conditioning": "Comfort",
    "Natural ventilation": "Natural ventilation",
    "Night flushing": "Night flushing",
    "Air-side economizer": "Economizer",
    "Dehumidification likely useful": "Dehumidification",
    "Humidification likely useful": "Humidification",
    "Heating likely required": "Heating",
    "Cooling likely required": "Cooling",
    "Solar shading likely useful": "Shading",
}


def _passive_strategy_masks(df: pd.DataFrame) -> dict[str, pd.Series]:
    """Nullable independent screens: True eligible, False known rejected, NA unknown.

    Required source fields are admitted per strategy, not globally. A missing
    field disables its strategy; a present but missing/invalid observation
    remains unknown. Preserve the established hourly thresholds. Irradiation
    is interval energy: 250 Wh/m² in one hour means 250 W/m² mean intensity.
    """
    import numpy as np
    T="dry_bulb_temperature_c";W="humidity_ratio_g_kg"
    H="moist_air_enthalpy_kj_kg";G="global_horizontal_radiation_wh_m2"
    def numeric(c):
        return pd.to_numeric(df[c],errors="coerce").replace([np.inf,-np.inf],np.nan) if c in df else pd.Series(np.nan,index=df.index,dtype=float)
    t=numeric(T);w=numeric(W).where(lambda v:v>=0);h=numeric(H);g=numeric(G).where(lambda v:v>=0)
    masks={}
    def add(name,fields,eligible,valid):
        if all(c in df for c in fields):
            masks[name]=eligible.astype("boolean").where(valid,pd.NA)
    tw=t.notna()&w.notna()
    add("Comfort without conditioning",(T,W),t.between(20.,26.)&w.le(12.),tw)
    add("Natural ventilation",(T,W),t.between(16.,26.)&w.le(9.),tw)
    if T in df and len(df):
        # Reuse the canonical complete-day and night-clock authority; evaluate
        # on the selected chronology before any annual partition.
        clock=pd.DataFrame({T:t},index=df.index)
        clock.attrs.update(df.attrs)
        if "hour_of_day" in df:clock["hour_of_day"]=df["hour_of_day"]
        night,reference=night_flushing_reference(clock)
        # Daytime is known ineligible by clock alone; nighttime requires both
        # current temperature and a complete governing hot-day observation.
        add("Night flushing",(T,),night&t.le(20.)&reference.ge(26.),(~night)|(t.notna()&reference.notna()))
    add("Air-side economizer",(T,H),t.between(5.,24.)&h.lt(50.),t.notna()&h.notna())
    add("Dehumidification likely useful",(W,),w.gt(10.),w.notna())
    add("Humidification likely useful",(W,),w.lt(3.),w.notna())
    add("Heating likely required",(T,),t.lt(18.),t.notna())
    add("Cooling likely required",(T,),t.gt(26.),t.notna())
    if G in df and len(df):
        add("Solar shading likely useful",(T,G),t.ge(24.)&g.ge(250.*native_interval_hours(df)),t.notna()&g.notna())
    return masks


def passive_strategy_table(df: pd.DataFrame, *, masks=None) -> pd.DataFrame:
    """Physical hours and strategy-specific coverage of selected source records.

    An all-unknown strategy has NaN opportunity and share, not a zero result.
    The denominator excludes unknown states; the selected-record coverage is
    reported independently. No duration is invented for absent timestamps.
    """
    import numpy as np
    masks=_passive_strategy_masks(df) if masks is None else masks
    dt=native_interval_hours(df); selected=len(df)*dt
    rows=[]
    for strategy,mask in masks.items():
        valid=float(mask.notna().sum())*dt
        eligible=float(mask.sum(skipna=True))*dt if valid else np.nan
        rows.append(dict(strategy=strategy,hours=eligible,valid_hours=valid,
            unsuitable_hours=valid-eligible if valid else 0.,unknown_hours=selected-valid,
            selected_hours=selected,share_pct=100.*eligible/valid if valid else np.nan,
            coverage_pct=100.*valid/selected if selected else np.nan))
    return pd.DataFrame(rows,columns=("strategy","hours","valid_hours","unsuitable_hours","unknown_hours","selected_hours","share_pct","coverage_pct")).sort_values("hours",ascending=False,kind="stable",na_position="last")


def passive_strategy_annual(df: pd.DataFrame, *, by_year=False, masks=None) -> pd.DataFrame:
    """Partition after classification, retaining cross-year night references."""
    masks=_passive_strategy_masks(df) if masks is None else masks
    if not by_year:return passive_strategy_table(df,masks=masks)
    from .temporal_filtering import available_years
    rows=[]
    for year in available_years(df):
        selected=df.index.year==int(year)
        part=df.loc[selected]
        part.attrs.update(df.attrs)
        row=passive_strategy_table(part,masks={c:v.loc[selected] for c,v in masks.items()})
        row.insert(0,"year",str(int(year)));rows.append(row)
    return pd.concat(rows,ignore_index=True) if rows else pd.DataFrame()


def passive_strategy_monthly_ledger(df: pd.DataFrame, *, masks=None) -> dict[str,pd.DataFrame]:
    """Same denominator for all ledger components within each calendar slot.

    Calendar-profile means are observed duration contributions per selected
    source year-month, including zero evidence from unknown-only months.
    Coverage remains explicit; an entirely unknown slot is displayed as NaN.
    """
    from .aggregations import period_total_series
    import numpy as np
    masks=_passive_strategy_masks(df) if masks is None else masks
    dt=native_interval_hours(df)
    total=period_total_series(pd.Series(dt,index=df.index,dtype=float),df,"Monthly")
    fields={name:{} for name in ("hours","valid_hours","unsuitable_hours","unknown_hours","selected_hours","share_pct","coverage_pct")}
    for strategy,mask in masks.items():
        label=PASSIVE_LABELS[strategy]
        # Unknown is a separate count. Zero in the additive numerator is zero
        # *evidence*, not a claim that the strategy is unsuitable.
        valid=period_total_series(mask.notna().astype(float)*dt,df,"Monthly").reindex(total.index)
        eligible=period_total_series(mask.fillna(False).astype(float)*dt,df,"Monthly").reindex(total.index)
        fields["hours"][label]=eligible.where(valid>0)
        fields["valid_hours"][label]=valid
        fields["unsuitable_hours"][label]=(valid-eligible).clip(lower=0)
        fields["unknown_hours"][label]=(total-valid).clip(lower=0)
        fields["selected_hours"][label]=total
        fields["share_pct"][label]=100.*eligible/valid.where(valid>0)
        fields["coverage_pct"][label]=100.*valid/total.where(total>0)
    out={}
    for name,columns in fields.items():
        frame=pd.DataFrame(columns,index=total.index)
        frame.attrs.update(df.attrs)
        frame.attrs["aggregation"]="Monthly"
        out[name]=frame
    return out


def passive_strategy_monthly(df: pd.DataFrame) -> pd.DataFrame:
    """Compatibility view: the eligible-hours matrix with unknown slots blank."""
    return passive_strategy_monthly_ledger(df)["hours"]


def rejection_reasons_for_nv(
    df: pd.DataFrame,
    t_min_c: float,
    t_max_c: float,
    d_max_g_kg: float,
    wind_min_m_s: float | None = None,
    wind_max_m_s: float | None = None,
) -> pd.DataFrame:
    """Return a table explaining why hours are rejected for natural ventilation.

    Missing-data diagnostics are handled by the Data Quality page, so this chart
    only reports active design-limit reasons. Wind-speed reasons are included
    only when the corresponding wind limits are enabled by the user.
    """
    reasons = {
        "Too cold": df["dry_bulb_temperature_c"] < t_min_c,
        "Too hot": df["dry_bulb_temperature_c"] > t_max_c,
        "Too humid": pd.to_numeric(
            df.get("humidity_ratio_g_kg", pd.Series(index=df.index, dtype=float)),
            errors="coerce",
        ) > d_max_g_kg,
    }
    if wind_min_m_s is not None:
        reasons["Wind too weak"] = df["wind_speed_m_s"] < wind_min_m_s
    if wind_max_m_s is not None:
        reasons["Wind too strong"] = df["wind_speed_m_s"] > wind_max_m_s

    rows = []
    for reason, mask in reasons.items():
        count = int(mask.fillna(False).sum())
        hours = count * native_interval_hours(df)
        rows.append({"reason": reason, "hours": hours, "share_pct": count / max(len(df), 1) * 100.0})
    return pd.DataFrame(rows).sort_values("hours", ascending=False)

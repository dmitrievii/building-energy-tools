"""R2.8 outdoor-air and passive-design screening diagnostics.

The diagnostic stages preserve the selected weather screen while making the
roles of temperature, moisture, wind and occupancy explicit. A weather screen
is an evidence layer for architecture, not an airflow network calculation.
"""
from __future__ import annotations

import pandas as pd

from .aggregations import native_interval_hours


T = "dry_bulb_temperature_c"
W = "humidity_ratio_g_kg"
V = "wind_speed_m_s"

# Sequential green-teal availability scale, shared by website and Atlas.
PASSIVE_STRATEGY_HOURS_COLORSCALE = (
    (0., "#FFFFFF"), (.25, "#D6EEE4"), (.50, "#8AC9AD"),
    (.75, "#378E76"), (1., "#07584E"),
)


def _numeric(df: pd.DataFrame, name: str) -> pd.Series:
    if name not in df:
        return pd.Series(float("nan"), index=df.index)
    return pd.to_numeric(df[name], errors="coerce")


def ventilation_screen_stages(
    df: pd.DataFrame,
    *,
    t_min_c: float = 16.0,
    t_max_c: float = 26.0,
    d_max_g_kg: float = 9.0,
    wind_min_m_s: float | None = None,
    wind_max_m_s: float | None = None,
    occupied_only: bool = False,
    occupied_start_hour: int = 8,
    occupied_end_hour: int = 18,
    weekdays_only: bool = False,
) -> pd.DataFrame:
    """Monotone screening stages, counted in physical observed hours.

    The temperature-only stage is useful for showing which active condition
    removes potential periods; it is not a separate comfort definition.
    Missing moisture or optionally required wind values never qualify.
    """
    t = _numeric(df, T)
    w = _numeric(df, W)
    stages = [("Temperature range", t.between(t_min_c, t_max_c))]
    eligible = stages[-1][1] & w.ge(0) & w.le(d_max_g_kg)
    stages.append(("Temperature + moisture", eligible.copy()))
    if wind_min_m_s is not None or wind_max_m_s is not None:
        v = _numeric(df, V)
        eligible = eligible & v.ge(0)
        if wind_min_m_s is not None:
            eligible = eligible & v.ge(wind_min_m_s)
        if wind_max_m_s is not None:
            eligible = eligible & v.le(wind_max_m_s)
        stages.append(("With wind-speed limits", eligible.copy()))
    if occupied_only:
        clock = pd.DatetimeIndex(df.index)
        hours = clock.hour
        if occupied_start_hour <= occupied_end_hour:
            schedule = (hours >= occupied_start_hour) & (hours <= occupied_end_hour)
        else:
            schedule = (hours >= occupied_start_hour) | (hours <= occupied_end_hour)
        if weekdays_only:
            schedule = schedule & (clock.weekday < 5)
        eligible = eligible & pd.Series(schedule, index=df.index)
        stages.append(("During selected occupancy", eligible.copy()))
    dt = native_interval_hours(df)
    total = len(df) * dt
    return pd.DataFrame(
        {
            "screen": [name for name, _ in stages],
            "hours": [float(mask.fillna(False).sum()) * dt for _, mask in stages],
            "share_pct": [
                100.0 * float(mask.fillna(False).sum()) * dt / total if total else 0.0
                for _, mask in stages
            ],
        }
    )


def ventilation_screen_interpretation(
    df: pd.DataFrame,
    stages: pd.DataFrame,
    *,
    t_min_c: float,
    t_max_c: float,
    d_max_g_kg: float,
) -> str:
    """Affirmative, metric-specific architectural finding."""
    first = float(stages["hours"].iloc[0]) if not stages.empty else 0.0
    thermal_moisture = float(stages["hours"].iloc[1]) if len(stages) > 1 else 0.0
    final = float(stages["hours"].iloc[-1]) if not stages.empty else 0.0
    removed = first - thermal_moisture
    text = (
        f"Outdoor temperature is within {t_min_c:g}–{t_max_c:g} °C for "
        f"{first:,.1f} observed hours. The {d_max_g_kg:g} g/kg moisture limit "
        f"retains {thermal_moisture:,.1f} hours and removes {removed:,.1f} "
        f"temperature-qualified hours. The complete selected screen admits "
        f"{final:,.1f} hours ({float(stages['share_pct'].iloc[-1]):.1f}% "
        "of the selected observation period)."
    )
    if first > 0 and thermal_moisture == 0:
        text += (
            " Moisture is the controlling condition for this screening result. "
            "Air-movement and adaptive-comfort assessments should be examined "
            "as distinct design strategies."
        )
    elif first > 0 and thermal_moisture / first < 0.5:
        text += (
            " Moisture removes more than half the temperature-qualified "
            "hours; controlled or hybrid ventilation merits separate assessment."
        )
    else:
        text += (
            " The retained hours indicate when outdoor air aligns with the "
            "selected supply-air criteria. Review their timing and persistence "
            "for window and control scheduling."
        )
    return text


def night_flushing_interpretation(
    df: pd.DataFrame,
    mask: pd.Series,
    *,
    hot_day_c: float,
    night_max_c: float,
    night_end_hour: int = 6,
) -> str:
    """Report eligible physical hours and qualifying overnight periods."""
    aligned = mask.reindex(df.index).fillna(False).astype(bool)
    dt = native_interval_hours(df)
    hours = float(aligned.sum()) * dt
    if aligned.any():
        idx = pd.DatetimeIndex(df.index[aligned])
        anchor = idx.normalize() - pd.to_timedelta((idx.hour <= night_end_hour).astype(int), unit="D")
        night_count = int(pd.Index(anchor).nunique())
        peak_month = int(
            pd.Series(dt, index=idx).groupby(idx.month).sum().idxmax()
        )
        month_text = f" The largest eligible duration occurs in month {peak_month}."
    else:
        night_count = 0
        month_text = ""
    return (
        f"The night-cooling screen identifies {hours:,.1f} eligible hours "
        f"across {night_count:,} overnight periods, following days reaching "
        f"{hot_day_c:g} °C with nighttime outdoor air at or below "
        f"{night_max_c:g} °C."
        + month_text
        + " These periods inform operable-opening schedules and the potential "
        "for precooling exposed thermal mass."
    )


def monthly_strategy_matrix(table: pd.DataFrame, title: str, *, ledger=None):
    """Plot independent strategy-hour totals by period without stacking them."""
    import plotly.graph_objects as go

    if table.empty:
        raise ValueError("The selected period contains no strategy observations.")
    import numpy as np

    labels = [str(period) for period in table.index]
    values = table.to_numpy(dtype=float).T
    finite = values[np.isfinite(values)]
    # One shared duration scale for every strategy; zero is always white.
    upper = max(1., float(finite.max())) if finite.size else 1.
    fig = go.Figure(go.Heatmap(
        x=labels,
        y=[str(name) for name in table.columns],
        z=values,
        zmin=0., zmax=upper,
        colorscale=PASSIVE_STRATEGY_HOURS_COLORSCALE,
        colorbar={"title": "Hours"},
        hovertemplate="%{y}<br>Period: %{x}<br>Screen hours: %{z:,.1f} h<extra></extra>",
    ))
    if ledger is not None:
        fig.data[0].customdata=np.stack([ledger[k].to_numpy(dtype=float).T for k in ("valid_hours","selected_hours","coverage_pct")],axis=-1)
        fig.data[0].hoverongaps=False
        missing=~np.isfinite(values)
        if missing.any():
            fig.add_heatmap(x=labels,y=[str(name) for name in table.columns],z=np.where(missing,1.,np.nan),
                            zmin=0.,zmax=1.,colorscale=[[0.,"#B9BEC6"],[1.,"#B9BEC6"]],showscale=False,
                            customdata=ledger["unknown_hours"].to_numpy(dtype=float).T,hoverongaps=False,
                            meta={"presentation_only_trace":True})
    fig.update_layout(
        title=title, template="plotly_white", xaxis_title="Month",
        yaxis_title="Strategy screening criterion",
        height=max(390, 38 * len(table.columns) + 150),
        margin={"l": 125, "r": 24, "t": 55, "b": 60},
    )
    return fig

def passive_annual_figure(table, *, by_year=False):
    """Independent bars, not a stacked allocation of annual time."""
    import numpy as np
    import plotly.graph_objects as go
    from .chart_theme import PASSIVE_STRATEGY_COLORS,climate_color_map
    if table.empty:raise ValueError("No supported passive strategies.")
    fig=go.Figure()
    if by_year:
        colors=climate_color_map(sorted(table.year.unique()))
        groups=table.groupby("year",sort=True)
    else:groups=[("",table)]
    for year,part in groups:
        color=colors[year] if by_year else [PASSIVE_STRATEGY_COLORS[c] for c in part.strategy]
        fig.add_bar(x=part.hours,y=part.strategy,orientation="h",name=str(year),marker_color=color,
                    customdata=part[["valid_hours","unknown_hours","share_pct","coverage_pct"]].to_numpy(dtype=float),
                    showlegend=by_year)
    fig.update_layout(template="plotly_white",barmode="group",
        title="Passive and HVAC strategy hours by year" if by_year else "Passive and HVAC strategy hours — selected period",
        xaxis_title="Hours",yaxis_title="Strategy",legend_title="Year" if by_year else None,
        yaxis={"categoryorder":"array","categoryarray":list(dict.fromkeys(table.strategy)),"autorange":"reversed"})
    return fig

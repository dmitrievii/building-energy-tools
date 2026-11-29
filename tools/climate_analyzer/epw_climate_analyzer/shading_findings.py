"""R2.7 quantified solar-shading findings for the website and atlas.

The physical solver remains solar_shading._shading_components and shading_ledger.
Interpretations use coincident available direct irradiation and actual source
solar positions. Architectural recommendations distinguish winter admission,
warm-period solar control, and the chosen aperture geometry.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .solar_shading import shaded_fraction, shading_ledger, DEVICES
from .aggregations import native_interval_hours

TEMPERATURE="dry_bulb_temperature_c"


def _valid(frame,column):
    if column not in frame:
        return pd.Series(np.nan,index=frame.index,dtype=float)
    return pd.to_numeric(frame[column],errors="coerce").replace([np.inf,-np.inf],np.nan)


def _f(value,decimals=1):
    return f"{float(value):,.{decimals}f}" if pd.notna(value) and np.isfinite(float(value)) else "unavailable"


def shading_ledger_interpretation(ledger,df,*,geometry=None,cold_c=18.,hot_c=26.,locale="en"):
    """Shared structured finding; same quantities and missing-data authority."""
    from .i18n.shading_performance import ledger_note
    return ledger_note(ledger,df,geometry,locale,cold_c,hot_c)


def monthly_shading_result(df,*,geometry,albedo=None,cold_c=18.,hot_c=26.,locale="en"):
    from .aggregations import period_total_series
    from .temporal_filtering import time_basis,display_period_labels
    from .solar_shading import monthly_shading_figure
    from .figure_interpretation_contract import bind_figure_interpretation
    ledger=shading_ledger(df,albedo=albedo,**geometry)
    cols=["Unshaded total","Shaded total (direct-only)","Intercepted direct"]
    known=ledger[cols+["Unshaded direct"]].notna().all(axis=1)
    if not known.any():raise ValueError("No complete coincident façade irradiation observations.")
    table=pd.DataFrame({c:period_total_series(ledger[c].where(known),df,"Monthly")/1000 for c in cols})
    fig=monthly_shading_figure(table,display_period_labels(table.index,"Monthly",time_basis(df)),locale=locale)
    note=shading_ledger_interpretation(ledger,df,geometry=geometry,cold_c=cold_c,hot_c=hot_c,locale=locale)
    bind_figure_interpretation(fig,note)
    return fig,note,table


def shading_mask_interpretation(geometry,*,locale="en"):
    """Accessible reference fractions at three known sun elevations."""
    az=float(geometry.get("facade",180.))
    fractions=np.asarray(shaded_fraction(
        np.full(3,az,dtype=float),np.array([20.,45.,70.]),**geometry),dtype=float)
    devices=[]
    if geometry.get("overhang",0.)>0:devices.append("overhang")
    if geometry.get("left_fin",0.)>0:devices.append("left fin")
    if geometry.get("right_fin",0.)>0:devices.append("right fin")
    if locale!="en":
        from .i18n.shading_geometry import msg,n
        keys={"overhang":"overhang","left fin":"left","right fin":"right"}
        features=", ".join(msg(keys[k],locale) for k in devices) if devices else msg("open",locale)
        return msg("mask_note",locale,az=n(az,locale),devices=features,low=n(100*fractions[0],locale),mid=n(100*fractions[1],locale),high=n(100*fractions[2],locale))
    features=", ".join(devices) if devices else "open aperture"
    return (f"Analytical geometric shading for the {az:g}° façade with {features}: "
            f"when the sun is directly opposite the façade, shaded aperture area "
            f"is {_f(100*fractions[0])}% at 20° solar elevation, "
            f"{_f(100*fractions[1])}% at 45° and "
            f"{_f(100*fractions[2])}% at 70°. "
            "The sun-path mask adds oblique solar directions, showing the "
            "contributions of side fins at morning and afternoon incidence.")


def shading_temporal_interpretation(frame,metric,*,device="All devices",threshold=80.):
    from .shading_calendar import VALUE,EVENT,ENERGY_COLUMN,DENOM
    from .shading_temporal import AREA,ENERGY,REDUCTION
    if frame is None or frame.empty:return "No shading observations are selected."
    if metric in (AREA,"Mean shaded aperture"):
        v=_valid(frame,VALUE).dropna()
        if v.empty:return "No front-facing solar positions occur in the selected period."
        return (f"At {len(v):,} front-facing solar observations, {device.lower()} "
                f"shades {_f(v.mean())}% of the aperture on average "
                f"(maximum {_f(v.max())}%). "
                "The month–hour distribution identifies the solar positions "
                "where device dimensions produce the greatest coverage.")
    if metric=="Shading occurrence":
        v=_valid(frame,EVENT).dropna()
        if v.empty:return "No eligible front-facing solar positions occur in the selection."
        hits=int(v.ge(100.).sum())
        return (f"{device} shades at least {threshold:g}% of the opening "
                f"at {hits:,} of {len(v):,} front-facing solar observations "
                f"({_f(100*hits/len(v))}% of eligible duration). "
                "The calendar identifies the periods when this coverage level is most consistent.")
    energy=_valid(frame,ENERGY_COLUMN)
    if metric==ENERGY:
        valid=energy.dropna()
        if valid.empty:return "No complete intercepted direct-beam irradiation observations occur."
        return (f"{device} intercepts {_f(valid.sum())} kWh/m² of direct irradiation "
                f"over {len(valid):,} valid source intervals. "
                "The calendar highlights the month–hour periods of strongest intercepted solar energy.")
    if metric==REDUCTION:
        denom=_valid(frame,DENOM)
        paired=energy.notna()&denom.gt(0)
        if not paired.any():return "The selected intervals contain zero available incident direct irradiation."
        reduction=100*energy[paired].sum()/denom[paired].sum()
        return (f"Across intervals with incident direct irradiation, "
                f"{device.lower()} achieves {_f(reduction)}% energy-weighted "
                "direct-beam interception. The month–hour cells compare "
                "intercepted and incident direct-beam irradiation for each period.")
    return "The selected shading metric summarizes the active solar and geometry observations."


def shading_monthly_interpretation(monthly,metric,*,year=None):
    from .shading_temporal import TOTAL_DEVICE, AREA,ENERGY,REDUCTION,UNITS
    s=pd.to_numeric(monthly[TOTAL_DEVICE],errors="coerce").dropna()
    if s.empty:return "No valid monthly shading observations are available."
    high=s.idxmax()
    def name(x):
        try:return pd.Timestamp(2026,int(x),1).strftime("%B")
        except (TypeError,ValueError):return str(x)
    yy=f" in {year}" if year is not None else ""
    note=(f"Monthly {metric.lower()}{yy} peaks in {name(high)} "
          f"({_f(s.max())} {UNITS.get(metric,'%')}); "
          f"the minimum observed monthly value is {_f(s.min())} "
          f"{UNITS.get(metric,'%')}. ")
    if metric==ENERGY:
        note+=f"Annual sum of monthly intercepted beam is {_f(s.sum())} kWh/m². "
    if metric==REDUCTION:
        note+="Month-level percentages are ratios of summed intercepted to incident direct energy."
    if metric==AREA:
        note+="Monthly area percentages average the front-facing solar geometry."
    return note+"Overhang and fin segments show their disjoint contributions to the chosen metric."


def orientation_shading_table(df,*,geometry,albedo=None,cold_c=18.,hot_c=26.):
    """Compare a configured device geometry across eight vertical facades."""
    from .facade_orientation import ORIENTATIONS
    if not np.isfinite([cold_c,hot_c]).all() or cold_c>hot_c:
        raise ValueError("Cold temperature threshold must not exceed hot threshold.")
    temp=_valid(df,TEMPERATURE)
    rows=[]
    for label,abbrev,az in ORIENTATIONS:
        g={**geometry,"facade":float(az)}
        ledger=shading_ledger(df,albedo=albedo,**g)
        total=_valid(ledger,"Unshaded total")
        direct=_valid(ledger,"Unshaded direct")
        intercepted=_valid(ledger,"Intercepted direct")
        known=total.notna()&direct.notna()&intercepted.notna()
        if not known.any():continue
        incident=float(direct[known].sum()/1000.)
        blocked=float(intercepted[known].sum()/1000.)
        temperature=temp.reindex(ledger.index)
        paired=known&temperature.notna()
        hot=paired&temperature.gt(hot_c)
        cold=paired&temperature.lt(cold_c)
        middle=paired&temperature.ge(cold_c)&temperature.le(hot_c)
        unknown=known&temperature.isna()
        row={"orientation":label,"direction":abbrev,"azimuth_deg":float(az),
             "unshaded_total_kwh_m2":float(total[known].sum()/1000.),
             "incident_direct_kwh_m2":incident,
             "intercepted_direct_kwh_m2":blocked,
             "direct_reduction_pct":100*blocked/incident if incident>0 else np.nan,
             "cold_intercepted_kwh_m2":float(intercepted[cold].sum()/1000.),
             "intermediate_intercepted_kwh_m2":float(intercepted[middle].sum()/1000.),
             "hot_intercepted_kwh_m2":float(intercepted[hot].sum()/1000.),
             "unknown_temperature_intercepted_kwh_m2":float(intercepted[unknown].sum()/1000.),
             "valid_intervals":int(known.sum())}
        rows.append(row)
    return pd.DataFrame(rows)


def orientation_shading_figure(table,*,cold_c=18.,hot_c=26.,locale="en"):
    fig=go.Figure()
    if table.empty:return fig
    classes=[
        ("cold_intercepted_kwh_m2",f"T <{cold_c:g} °C","#527CB0"),
        ("intermediate_intercepted_kwh_m2",f"T {cold_c:g}–{hot_c:g} °C","#91A7A9"),
        ("hot_intercepted_kwh_m2",f"T >{hot_c:g} °C","#D98C39"),
        ("unknown_temperature_intercepted_kwh_m2","Temperature unavailable","#BBBBBB"),
    ]
    for column,label,color in classes:
        if column.startswith("unknown") and not table[column].gt(0).any():continue
        fig.add_bar(x=table["direction"],y=table[column],name=label,
                    marker_color=color)
    fig.update_layout(template="plotly_white",barmode="stack",
        title="Device-intercepted direct irradiation by façade orientation and outdoor temperature",
        xaxis_title="Façade outward normal [compass orientation]",
        yaxis_title="Intercepted direct irradiation [kWh/m²]",
        legend=dict(orientation="h",y=-.22),height=540)
    from .i18n.shading_performance import orientation_display
    return orientation_display(fig,table,cold_c,hot_c,locale)


def orientation_shading_interpretation(table,*,cold_c=18.,hot_c=26.,locale="en"):
    from .i18n.shading_performance import orientation_note
    return orientation_note(table,cold_c,hot_c,locale)


def orientation_shading_result(df,*,geometry,albedo=None,cold_c=18.,hot_c=26.,locale="en"):
    from .figure_interpretation_contract import bind_figure_interpretation
    table=orientation_shading_table(df,geometry=geometry,albedo=albedo,cold_c=cold_c,hot_c=hot_c)
    if table.empty:raise ValueError("No complete coincident façade irradiation observations.")
    fig=orientation_shading_figure(table,cold_c=cold_c,hot_c=hot_c,locale=locale)
    note=orientation_shading_interpretation(table,cold_c=cold_c,hot_c=hot_c,locale=locale)
    bind_figure_interpretation(fig,note)
    return fig,note,table


def shading_cells_interpretation(cells,metric,*,device="All devices",year=None):
    from .shading_temporal import UNITS
    if cells is None or cells.empty or device not in cells:
        return "No month–hour shading observations are present."
    v=pd.to_numeric(cells[device],errors="coerce").dropna()
    if v.empty:return "No month–hour shading observations meet the selected criterion."
    cell=v.idxmax()
    month,hour=int(cell[0]),int(cell[1])
    from calendar import month_name
    prefix=f"{year} " if year is not None else ""
    return (f"Peak {device.lower()} {metric.lower()} occurs in "
            f"{prefix}{month_name[month]} at {hour:02d}:00 "
            f"({_f(v.max())} {UNITS.get(metric,'%')}). "
            f"The average across occupied month–hour cells is {_f(v.mean())} "
            f"{UNITS.get(metric,'%')}. "
            "The calendar distinguishes the strongest shading periods from "
            "times of low incident direct radiation.")

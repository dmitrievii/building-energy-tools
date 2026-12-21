"""R2.21 C: bounded exact two-parameter climate screening maps.

A two-dimensional cumulative count replaces an observation x scenario cube.
Each observation is assigned to the first qualifying threshold index on each
axis; prefix sums recover every inclusive/strict comparison exactly.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .aggregations import native_interval_hours
from .p3_comfort import numeric, T, W, V
from .decisions import natural_ventilation_condition, night_flushing_reference
from .chart_theme import NV_SUITABILITY_COLORSCALE

G="global_horizontal_radiation_wh_m2"
H="moist_air_enthalpy_kj_kg"
VP="vapor_pressure_pa"
MAX_AXIS=81

@dataclass(frozen=True)
class Spec:
    title: str
    x_label: str
    y_label: str
    x_range: tuple
    y_range: tuple
    reference: tuple
    result: str
    fields: tuple

SPECS={
    "nv_temperature_moisture":Spec("Natural ventilation · temperature and moisture limits","Maximum outdoor temperature [°C]","Maximum humidity ratio [g/kg dry air]",(20.,34.),(5.,20.),(26.,9.),"Suitable",(T,W)),
    "nv_temperature_range":Spec("Natural ventilation · temperature range","Minimum outdoor temperature [°C]","Maximum outdoor temperature [°C]",(8.,26.),(20.,36.),(16.,26.),"Suitable",(T,W)),
    "nv_wind_range":Spec("Natural ventilation · wind-speed range","Minimum wind speed [m/s]","Maximum wind speed [m/s]",(0.,3.),(2.,12.),(.5,6.),"Suitable",(T,W,V)),
    "night":Spec("Night flushing · hot-day and night limits","Preceding hot-day threshold [°C]","Maximum night temperature [°C]",(20.,36.),(12.,28.),(26.,20.),"Suitable night",(T,)),
    "night_delta":Spec("Night flushing · day–night temperature difference","Minimum reference-day to night temperature difference [K]","Maximum night temperature [°C]",(0.,18.),(12.,28.),(6.,20.),"Suitable night",(T,)),
    "solar":Spec("Solar protection · climatic thresholds","Minimum outdoor temperature [°C]","Minimum GHI intensity [W/m²]",(16.,34.),(0.,800.),(24.,250.),"Solar-protection",(T,G)),
    "neutral":Spec("Passive design · neutral-temperature window","Heating threshold [°C]","Cooling threshold [°C]",(12.,24.),(20.,34.),(18.,26.),"Neutral-temperature",(T,)),
    "economizer":Spec("Economizer · temperature and enthalpy limits","Maximum outdoor temperature [°C]","Return-air enthalpy reference [kJ/kg dry air]",(16.,32.),(25.,80.),(24.,50.),"Eligible",(T,H)),
    "surface":Spec("Surface moisture · temperature and RH limits","Surface temperature [°C]","Surface RH threshold [%]",(0.,25.),(60.,100.),(12.,80.),"Surface moisture-risk",(VP,)),
}

def _axis(values):
    a=np.asarray(values,dtype=float)
    if a.ndim!=1 or not 1<=len(a)<=MAX_AXIS or not np.isfinite(a).all() or np.any(np.diff(a)<=0):
        raise ValueError("Threshold axes must be finite, strictly increasing and contain at most 81 values.")
    return a

def _admit(df):
    if not isinstance(df.index,pd.DatetimeIndex) or df.index.has_duplicates or df.empty:
        raise ValueError("Sensitivity requires nonempty, uniquely dated source observations.")
    if str(df.attrs.get("canonical_native_resolution","")).lower()=="monthly":
        raise ValueError("Sensitivity requires hourly or finer climate records.")
    dt=native_interval_hours(df)
    if not np.isfinite(dt) or not 0<dt<=1:raise ValueError("Sensitivity requires hourly or finer source cadence.")
    return dt

def _first(values, thresholds, comparison):
    # Transform decreasing eligibility axes into increasing eligibility axes.
    reverse=comparison in (">=",">")
    if comparison not in ("<=","<",">=",">"):raise ValueError("Unsupported threshold comparison.")
    thresholds=-thresholds[::-1] if reverse else thresholds
    values=-values if reverse else values
    return np.searchsorted(thresholds,values,side="right" if comparison in ("<",">") else "left"),reverse

def joint_counts(a,b,x,y,*,x_op="<=",y_op="<="):
    """Exact counts for every x/y threshold pair; finite paired inputs only."""
    x,y=_axis(x),_axis(y)
    a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
    if a.shape!=b.shape or a.ndim!=1:raise ValueError("Paired one-dimensional observations are required.")
    valid=np.isfinite(a)&np.isfinite(b)
    ix,rx=_first(a[valid],x,x_op);iy,ry=_first(b[valid],y,y_op)
    keep=(ix<len(x))&(iy<len(y))
    counts=np.bincount(iy[keep]*len(x)+ix[keep],minlength=len(x)*len(y)).reshape(len(y),len(x))
    z=counts.cumsum(axis=0).cumsum(axis=1)
    if rx:z=z[:,::-1]
    if ry:z=z[::-1,:]
    return z.astype(float)

def _valid(*series):
    out=np.ones(len(series[0]),dtype=bool)
    for s in series:out &= np.isfinite(np.asarray(s,dtype=float))
    return out

def _schedule(df,p):
    if not p.get("occupied_only",False):return np.ones(len(df),dtype=bool)
    h=df["hour_of_day"].to_numpy()
    a,b=p.get("occupied_start_hour",8),p.get("occupied_end_hour",18)
    keep=(h>=a)&(h<=b) if a<=b else (h>=a)|(h<=b)
    if p.get("weekdays_only",False):keep &= df.index.weekday<5
    return keep

def calculate(df,kind,x,y,*,fixed=None,basis="hours"):
    """Return exact hours grid and valid denominator in physical hours."""
    dt=_admit(df);x,y=_axis(x),_axis(y)
    p=dict(fixed or {});spec=SPECS[kind]
    if basis not in ("hours","nights") or (basis=="nights" and not kind.startswith("night")):
        raise ValueError("Night counts are available only for night-flushing sensitivity.")
    if any(c not in df for c in spec.fields):raise ValueError("Required source quantities are unavailable.")
    t=numeric(df,T);w=numeric(df,W);v=numeric(df,V)
    invalid=None
    if kind.startswith("nv_"):
        varying={"nv_temperature_moisture":("t_max_c","d_max_g_kg"),"nv_temperature_range":("t_min_c","t_max_c"),"nv_wind_range":("wind_min_m_s","wind_max_m_s")}[kind]
        args={"t_min_c":16.,"t_max_c":26.,"d_max_g_kg":9.,"wind_min_m_s":None,"wind_max_m_s":None,
              "occupied_only":False,"occupied_start_hour":8,"occupied_end_hour":18,"weekdays_only":False}
        args.update(p)
        valid=_valid(t,w)&(w.to_numpy()>=0)&_schedule(df,args)
        if kind=="nv_wind_range" or args["wind_min_m_s"] is not None or args["wind_max_m_s"] is not None:
            valid &= _valid(v)&(v.to_numpy()>=0)
        relax={"t_min_c":-np.inf,"t_max_c":np.inf,"d_max_g_kg":np.inf,"wind_min_m_s":None,"wind_max_m_s":None}
        for name in varying:args[name]=relax[name]
        keep=valid&natural_ventilation_condition(df,**args).to_numpy(dtype=bool)
        if kind=="nv_temperature_moisture":
            a,b,ops=t,w,("<=","<=")
            invalid=(x[None,:]<args["t_min_c"]) | (y[:,None]<0)
        elif kind=="nv_temperature_range":
            a,b,ops=t,t,(">=","<=");invalid=x[None,:]>y[:,None]
        else:
            a,b,ops=v,v,(">=","<=");invalid=(x[None,:]>y[:,None])|(x[None,:]<0)|(y[:,None]<0)
    elif kind in ("night","night_delta"):
        is_night,hot=night_flushing_reference(df)
        valid=_valid(t,hot)&is_night.to_numpy(dtype=bool)
        if basis=="nights":
            # Both comparisons are monotone in decreasing night temperature;
            # the observed minimum is the exact witness for at least one
            # qualifying interval. Reference-day maximum is constant per anchor.
            if not valid.any():raise ValueError("No valid night observations with complete reference days.")
            idx=pd.DatetimeIndex(df.index)
            days=idx.normalize()
            anchors=days.where(idx.hour>6,days-pd.DateOffset(days=1))
            table=pd.DataFrame({"night_temperature":t.to_numpy()[valid],
                                "reference_max":hot.to_numpy()[valid]},index=anchors[valid])
            grouped=table.groupby(level=0).agg({"night_temperature":"min","reference_max":"first"})
            a=grouped.reference_max if kind=="night" else grouped.reference_max-grouped.night_temperature
            return joint_counts(a,grouped.night_temperature,x,y,x_op=">=",y_op="<="),float(len(grouped))
        keep=valid;a,b,ops=(hot if kind=="night" else hot-t),t,(">=","<=")
    elif kind=="solar":
        ghi=numeric(df,G)/dt
        valid=_valid(t,ghi)&(ghi.to_numpy()>=0)
        keep=valid;a,b,ops=t,ghi,(">=",">=")
        invalid=np.broadcast_to(y[:,None]<0,(len(y),len(x)))
    elif kind=="neutral":
        valid=_valid(t);keep=valid;a,b,ops=t,t,(">=","<=")
        invalid=x[None,:]>y[:,None]
    elif kind=="economizer":
        h=numeric(df,H);valid=_valid(t,h)
        low=float(p.get("t_min_c",5.))
        keep=valid&(t.to_numpy()>=low);a,b,ops=t,h,("<=","<")
        invalid=np.broadcast_to(x[None,:]<low,(len(y),len(x)))
    elif kind=="surface":
        from .psychrometrics import psychrolib
        pv=numeric(df,VP).to_numpy(dtype=float)
        valid=np.isfinite(pv)&(pv>=0)
        if np.any((x<-80)|(x>80)) or np.any((y<=0)|(y>100)):
            raise ValueError("Surface temperature range: −80 to 80 °C; RH threshold: >0 to 100%.")
        # RH_surface = p_v / p_sat(T_surface); no clipping at saturation.
        # ASHRAE saturation pressure is the existing PsychroLib convention.
        sat=np.asarray([float(psychrolib.GetSatVapPres(float(q))) for q in x])
        sorted_p=np.sort(pv[valid])
        threshold=y[:,None]*sat[None,:]/100
        z=(len(sorted_p)-np.searchsorted(sorted_p,threshold,side="left")).astype(float)*dt
        if not valid.any():raise ValueError("No valid coincident source observations.")
        return z,float(valid.sum()*dt)
    else:raise ValueError("Unknown sensitivity analysis.")
    if not valid.any():raise ValueError("No valid coincident source observations in the screening scope.")
    z=joint_counts(np.asarray(a)[keep],np.asarray(b)[keep],x,y,x_op=ops[0],y_op=ops[1])*dt
    if invalid is not None:z=np.where(invalid,np.nan,z)
    return z,float(valid.sum()*dt)

def figure(df,kind,x,y,*,fixed=None,reference=None,percentage=False,basis="hours",relative=False,locale="en"):
    spec=SPECS[kind];x,y=_axis(x),_axis(y)
    hours,denom=calculate(df,kind,x,y,fixed=fixed,basis=basis)
    ref=tuple(reference or spec.reference)
    ref_hours=float(calculate(df,kind,[ref[0]],[ref[1]],fixed=fixed,basis=basis)[0][0,0])
    if relative and not np.isfinite(ref_hours):
        raise ValueError("Select an admissible reference configuration for relative results.")
    values=hours-ref_hours if relative else hours/denom*100 if percentage else hours
    amount_unit="nights" if basis=="nights" else "h"
    unit="%" if percentage and not relative else amount_unit
    scale=max(float(np.nanmax(np.abs(values))) if np.isfinite(values).any() else 0.,1.) if relative else None
    canonical_colorbar=f"Change from reference [{unit}]" if relative else f"{spec.result} [{unit}]"
    f=go.Figure(go.Heatmap(x=x,y=y,z=values,customdata=hours,hoverongaps=False,
        colorscale="RdBu" if relative else "Oranges" if kind=="surface" else NV_SUITABILITY_COLORSCALE,
        zmin=-scale if relative else 0,zmax=scale if relative else 100 if percentage else denom,
        colorbar=dict(title=canonical_colorbar),
        hovertemplate=spec.x_label+": %{x:.2f}<br>"+spec.y_label+": %{y:.2f}<br>"+("Change from reference" if relative else spec.result)+": %{z:,.2f} "+unit+"<br>Total qualifying: %{customdata:,.1f} "+amount_unit+"<extra></extra>",
        meta={"heatmap_semantics":"continuous","heatmap_quantity":"threshold sensitivity",
              "canonical_heatmap_colorbar":canonical_colorbar}))
    if np.isfinite(ref_hours) and x[0]<=ref[0]<=x[-1] and y[0]<=ref[1]<=y[-1]:
        f.add_scatter(x=[ref[0]],y=[ref[1]],mode="markers",name="Active reference",
            marker=dict(symbol="circle-open",size=13,color="#202020",line=dict(width=2)),
            hovertemplate="Active reference<extra></extra>")
    f.update_layout(title=spec.title,xaxis_title=spec.x_label,yaxis_title=spec.y_label,
        template="plotly_white",height=520,plot_bgcolor="#E5E7EB",
        meta={"layout_kind":"threshold_sensitivity","sensitivity_kind":kind})
    finite=hours[np.isfinite(hours)]
    scope_unit="observed nights" if basis=="nights" else "valid observation hours"
    result_label="nights with at least one eligible interval" if basis=="nights" else spec.result.lower()+" hours"
    note=(f"Each cell evaluates {result_label} at its exact threshold pair. "
          f"The common denominator is {denom:,.1f} {scope_unit} within the active screening scope. ")
    if finite.size:note+=f"Across admissible pairs the result ranges from {finite.min():,.1f} to {finite.max():,.1f} {amount_unit}. "
    if np.isfinite(ref_hours):note+=f"The active reference ({ref[0]:g}, {ref[1]:g}) yields {ref_hours:,.1f} {amount_unit} ({100*ref_hours/denom:.1f}%). "
    if kind.startswith("nv_"):
        note+="The other ventilation limits and occupancy schedule remain fixed. "
        if kind=="nv_wind_range" and (fixed or {}).get("wind_min_m_s") is None and (fixed or {}).get("wind_max_m_s") is None:
            note+="The reference wind limits are the default candidate limits; the active ventilation screen has no wind-speed restriction. "
    if kind.startswith("night"):note+="Only night observations with a completely observed reference day enter the denominator. "
    if kind=="night_delta":note+="The temperature difference is the complete reference-day maximum minus each night observation temperature. "
    if basis=="nights":note+="A night qualifies if at least one observed interval meets both limits; continuous-duration requirements remain in Nightly persistence. "
    if kind=="surface":note+="Surface relative humidity follows outdoor vapour pressure and the specified surface saturation pressure; RH at or above the threshold is counted. "
    if kind=="solar":note+="GHI interval energy is converted to mean intensity using the declared source cadence. "
    if kind=="economizer":note+="The fixed minimum outdoor temperature and strict enthalpy comparison are retained. "
    if kind=="neutral":note+="The neutral interval includes both temperature boundaries and describes the temperature-only band between heating and cooling thresholds. "
    if np.isnan(hours).any():note+="Grey cells indicate inadmissible threshold combinations. "
    if relative:note+="Positive values indicate more qualifying duration or nights than the reference; negative values indicate fewer. "
    note+="Results quantify climatic opportunities or exposure under the stated screening assumptions."
    if locale!="en" and (kind.startswith("nv_") or kind.startswith("night")):
        from .i18n.nv import sensitivity_display
        return sensitivity_display(f,kind,hours,denom,ref,ref_hours,relative,percentage,basis,locale,fixed)
    if kind=="surface":
        from .i18n.humidity import surface_display
        from .i18n.screening import display_heatmap
        f,note=surface_display(f,hours,denom,ref,ref_hours,relative,locale,percentage=percentage)
        return display_heatmap(f,kind,locale,relative,percentage),note
    if kind in ("neutral","economizer","solar") and locale!="en":
        from .i18n.screening import sensitivity_display
        return sensitivity_display(f,kind,hours,denom,ref,ref_hours,relative,percentage,locale,fixed)
    return f,note


def shading_geometry_figure(df,x,y,*,geometry,albedo=None,percentage=False,quantity=None,candidate=None,locale="en"):
    """Sweep overhang and symmetric fin depths, holding aperture/orientation fixed.

    Reuse one direct-beam plane-of-array field. The analytical aperture-area
    kernel remains identical to the existing shading ledger. No spatial
    sampling, per-candidate irradiance reconstruction or scenario cube.
    """
    dt=_admit(df);x,y=_axis(x),_axis(y)
    if len(x)>31 or len(y)>31 or np.any(x<0) or np.any(y<0):
        raise ValueError("Geometry sweep requires nonnegative depths and at most 31 values per axis.")
    from .solar_shading import shading_ledger, shaded_fraction
    az=numeric(df,"solar_azimuth_deg").to_numpy(dtype=float)
    el=90-numeric(df,"solar_apparent_zenith_deg").to_numpy(dtype=float)
    base=dict(geometry)
    ledger=shading_ledger(df,albedo=albedo,**base)
    direct=ledger["Unshaded direct"].to_numpy(dtype=float)
    global_total=ledger["Unshaded total"].to_numpy(dtype=float)
    valid=np.isfinite(direct)&(direct>=0)&np.isfinite(global_total)&(global_total>=0)&np.isfinite(az)&np.isfinite(el)&(el>=-90)&(el<=90)
    if not valid.any():raise ValueError("No complete coincident direct-beam and solar-position observations.")
    observed_hours=float(valid.sum()*dt)
    az,el,direct=az[valid],el[valid],direct[valid]
    total=float(direct.sum()/1000.)
    incident_total=float(global_total[valid].sum()/1000.)
    quantity=quantity or ("direct_percent" if percentage else "intercepted")
    if quantity not in ("remaining","intercepted","direct_percent","total_percent"):
        raise ValueError("Unknown shading result quantity.")
    # Bound total evaluations; multi-year archives can reduce grid resolution.
    if len(direct)*len(x)*len(y)>30_000_000:
        raise ValueError("Reduce geometry grid resolution or select a shorter observation period.")
    if quantity=="direct_percent" and total<=0:raise ValueError("No incident direct irradiation for percentage reduction.")
    if quantity=="total_percent" and incident_total<=0:raise ValueError("No incident total irradiation for percentage reduction.")
    matrix=np.empty((len(y),len(x)))
    for i,fin in enumerate(y):
        for j,overhang in enumerate(x):
            cell_geometry={**base,"overhang":float(overhang),"left_fin":float(fin),"right_fin":float(fin)}
            matrix[i,j]=np.dot(direct,shaded_fraction(az,el,**cell_geometry))/1000.
    remaining=incident_total-matrix
    z,label,upper={
        "remaining":(remaining,"Remaining total irradiation",incident_total),
        "intercepted":(matrix,"Intercepted direct irradiation",total),
        "direct_percent":(100*matrix/total if total>0 else matrix,"Direct irradiation reduction",100),
        "total_percent":(100*matrix/incident_total if incident_total>0 else matrix,"Total irradiation reduction",100)
    }[quantity]
    unit="%" if quantity.endswith("percent") else "kWh/m²"
    f=go.Figure(go.Heatmap(x=x,y=y,z=z,customdata=np.stack([matrix,remaining],axis=-1),colorscale="YlOrBr",zmin=0,
        zmax=max(upper,1e-12),hoverongaps=False,
        colorbar=dict(title=f"{label} [{unit}]"),
        hovertemplate="Overhang %{x:.2f} m · each fin %{y:.2f} m<br>"+label+": %{z:,.2f} "+unit+"<br>Intercepted: %{customdata[0]:,.2f} kWh/m²<br>Remaining: %{customdata[1]:,.2f} kWh/m²<extra></extra>",
        meta={"heatmap_semantics":"continuous","heatmap_quantity":label}))
    ref=base.get("overhang",0.),base.get("left_fin",0.)
    symmetric=np.isclose(ref[1],base.get("right_fin",0.))
    if symmetric and x[0]<=ref[0]<=x[-1] and y[0]<=ref[1]<=y[-1]:
        f.add_scatter(x=[ref[0]],y=[ref[1]],mode="markers",name="Active reference",
            marker=dict(symbol="circle-open",size=13,color="#202020",line=dict(width=2)))
    if candidate is not None:
        cx,cy=map(float,candidate)
        if x[0]<=cx<=x[-1] and y[0]<=cy<=y[-1]:
            f.add_scatter(x=[cx],y=[cy],mode="markers",name="Selected candidate",
                marker=dict(symbol="diamond-open",size=15,color="#2563EB",line=dict(width=2)))
    f.update_layout(title=label+" · overhang and symmetric fins",
        xaxis_title="Overhang depth [m]",yaxis_title="Depth of each side fin [m]",
        template="plotly_white",height=520,meta={"layout_kind":"threshold_sensitivity"})
    actual=float(ledger["Intercepted direct"].to_numpy(dtype=float)[valid].sum()/1000.)
    note=(f"The unshaded aperture receives {incident_total:,.2f} kWh/m² total, including {total:,.2f} kWh/m² direct irradiation across "
          f"{observed_hours:,.1f} valid observation hours. The parameter grid intercepts "
          f"{matrix.min():,.2f}–{matrix.max():,.2f} kWh/m². "
          f"Remaining irradiation ranges from {remaining.min():,.2f} to {remaining.max():,.2f} kWh/m². "
          f"The active geometry intercepts {actual:,.2f} kWh/m² and retains {incident_total-actual:,.2f} kWh/m². "
          "Each cell uses equal left and right fin depths and the specified overhang; aperture dimensions and façade azimuth remain fixed. "
          "Total reduction uses incident total irradiation; direct reduction uses incident direct irradiation. "
          "Diffuse and ground-reflected components remain unchanged in the direct-beam shading model.")
    if not symmetric:note+=" The active geometry has unequal fin depths and is outside this symmetric-fin parameter family."
    from .i18n.shading_geometry import msg,n,mark
    if locale!="en":
        display=msg(quantity,locale)
        f.layout.title.text=msg("sweep_title",locale,quantity=display)
        f.layout.xaxis.title.text=msg("overhang_depth",locale)
        f.layout.yaxis.title.text=msg("each_fin",locale)
        f.data[0].colorbar.title.text=f"{display} [{unit}]"
        f.data[0].hovertemplate=msg("overhang",locale)+" %{x:.2f} m · "+msg("each_fin",locale)+" %{y:.2f} m<br>"+display+": %{z:,.2f} "+unit+"<br>"+msg("intercepted",locale)+": %{customdata[0]:,.2f} kWh/m²<br>"+msg("remaining",locale)+": %{customdata[1]:,.2f} kWh/m²<extra></extra>"
        for trace in f.data[1:]:
            trace.name=msg("active" if trace.name=="Active reference" else "candidate",locale)
        vals=dict(total=incident_total,direct=total,hours=observed_hours,imin=matrix.min(),imax=matrix.max(),rmin=remaining.min(),rmax=remaining.max(),actual=actual,rest=incident_total-actual)
        note=msg("sweep_note",locale,**{k:n(v,locale,1 if k=="hours" else 2,True) for k,v in vals.items()})
        if not symmetric:note+=" "+msg("asymmetric",locale)
    if candidate is not None and x[0]<=candidate[0]<=x[-1] and y[0]<=candidate[1]<=y[-1]:
        note+=" "+msg("diamond",locale)
    mark(f,locale)
    return f,note

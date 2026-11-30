"""E9C shared solar and wind comparison results.

All energies are observed interval energies. Only the comparison aggregation
and presentation layer is changed; qualified source and POA kernels are reused.
"""
from __future__ import annotations
from dataclasses import replace
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from .comparison import overlay_monthly_chart,small_multiple_monthly_chart,ORIENTATION_ORDER
from .comparison_summary import finite,summary_ledger,ranking_result
from .comparison_profiles import finish,series_note,coverage_note
from .aggregations import native_interval_hours
from .chart_theme import climate_color_map,SOLAR_COLORSCALE
from .solar import surface_irradiance_series,orientation_tilt_matrix
from .directional_climate import directional_class_table,ANGLES,COMPASS
from .i18n import tr
from .i18n.comparison import msg,number
from .i18n.solar import label as solar_label
from .i18n.wind import compass_label
from .i18n.explorer import calendar_label
G="global_horizontal_radiation_wh_m2";D="direct_normal_radiation_wh_m2";F="diffuse_horizontal_radiation_wh_m2"
V="wind_speed_m_s";A="wind_direction_deg"
Q={G:"GHI",D:"DNI",F:"DHI"}
METRICS={G:"Annual GHI [kWh/m²]",D:"Annual DNI [kWh/m²]",F:"Annual DHI [kWh/m²]"}
REQUIRED=("solar_apparent_zenith_deg","solar_azimuth_deg",G,D,F)

def valid_note(c,valid,locale):
    selected=len(c.data)*native_interval_hours(c.data)
    return msg("coverage_note",locale,climate=c.display_name,valid=number(valid,locale),selected=number(selected,locale),share=number(valid*100/selected,locale) if selected else msg("unavailable",locale))

def energy_table(climates,column):
    table=pd.DataFrame(index=range(1,13))
    for c in climates:
        s=finite(c.data,column,True)
        table[c.display_name]=s.groupby(s.index.month).sum(min_count=1)/1000.
    table.index.name="Month"
    return table

def energy_result(climates,column,mode,reference,*,locale="en"):
    if mode=="Ranked summary":
        tab,cov=summary_ledger(climates);return ranking_result(tab,METRICS[column],reference,coverage=cov,locale=locale)[:2]
    table=energy_table(climates,column)
    title=msg("monthly_energy",locale,quantity=Q[column])
    y=tr("solar.irradiation_axis",locale=locale)
    if mode=="Difference to reference":
        table=table.subtract(table[reference],axis=0).drop(columns=[reference])
        title=msg("diff_title",locale,title=title,reference=reference);y="Δ "+y
    fig=(small_multiple_monthly_chart if mode=="Small multiples" else overlay_monthly_chart)(table,title,y)
    fig.update_xaxes(title_text=tr("explorer.month",locale=locale))
    for axis in fig.select_xaxes():
        if axis.ticktext:axis.ticktext=[calendar_label(v,locale) for v in axis.ticktext]
    note=" ".join([msg("energy_note",locale),msg("selected_scope",locale),*[series_note(k,table[k],locale) for k in table],*[valid_note(c,finite(c.data,column,True).notna().sum()*native_interval_hours(c.data),locale) for c in climates]])
    return finish(fig,note,locale)

def irradiance_duration_result(climates,column,*,locale="en"):
    fig=go.Figure();notes=[msg("irradiance_note",locale)];colors=climate_color_map([c.display_name for c in climates])
    for c in climates:
        dt=native_interval_hours(c.data);v=(finite(c.data,column,True)/dt).dropna().sort_values(ascending=False)
        fig.add_scatter(x=np.arange(1,len(v)+1)*dt,y=v.to_numpy(),mode="lines",name=c.display_name,line=dict(color=colors[c.display_name]))
        notes.extend([series_note(c.display_name,v,locale),valid_note(c,len(v)*dt,locale)])
    fig.update_layout(template="plotly_white",title=msg("radiation_duration_title",locale,quantity=Q[column]),xaxis_title=msg("duration_axis",locale),yaxis_title=msg("irradiance_axis",locale),hovermode="x unified")
    return finish(fig," ".join(notes),locale)

def sun_result(climates,mode,dates,*,locale="en"):
    overlay=mode=="Overlay" and len(climates)<=4
    fig=go.Figure() if overlay else make_subplots(rows=len(climates),cols=1,subplot_titles=[c.display_name for c in climates],vertical_spacing=min(.04,.5/max(1,len(climates)-1)))
    colors=climate_color_map([c.display_name for c in climates]);notes=[msg("sun_note",locale)]
    for i,c in enumerate(climates,1):
        df=c.data;az=finite(df,"solar_azimuth_deg");el=finite(df,"solar_elevation_deg")
        if "solar_elevation_deg" not in df:el=90.-finite(df,"solar_apparent_zenith_deg")
        admitted=pd.DataFrame({"az":az,"el":el},index=df.index)
        admitted=admitted.loc[df.index.strftime("%m-%d").isin(dates)&az.between(0,360)&el.gt(0)&el.le(90)].sort_index()
        seen=False
        for day,g in admitted.groupby(admitted.index.normalize(),sort=True):
            # Insert explicit breaks at missing intervals and the north wrap.
            breaks=g.index.to_series().diff().dt.total_seconds().gt(native_interval_hours(df)*3600.+1e-6)|g.az.diff().abs().gt(180)
            x=[];y=[]
            for j,(aa,ee) in enumerate(zip(g.az,g.el)):
                if bool(breaks.iloc[j]):x.append(None);y.append(None)
                x.append(float(aa));y.append(float(ee))
            trace=go.Scatter(x=x,y=y,mode="lines+markers",name=c.display_name,legendgroup=c.climate_id,showlegend=overlay and not seen,line=dict(color=colors[c.display_name]),marker=dict(size=4,color=colors[c.display_name]),connectgaps=False,hovertemplate=day.strftime("%Y-%m-%d")+"<br>"+tr("solar.sunpath.az_short",locale=locale)+": %{x:.2f}°<br>"+tr("solar.sunpath.el_short",locale=locale)+": %{y:.2f}°<extra>%{fullData.name}</extra>")
            if overlay:fig.add_trace(trace)
            else:fig.add_trace(trace,row=i,col=1)
            seen=True
        if not seen:fig.add_trace(go.Scatter(x=[],y=[],name=c.display_name,showlegend=False),**({} if overlay else {"row":i,"col":1}))
        notes.append(msg("sun_range",locale,name=c.display_name,days=number(admitted.index.normalize().nunique(),locale,0),elevation=number(admitted.el.max(),locale,2)) if seen else msg("series_empty",locale,name=c.display_name))
    fig.update_layout(template="plotly_white",title=msg("sun_title",locale),height=480 if overlay else max(360,250*len(climates)))
    fig.update_xaxes(title_text=tr("solar.sunpath.azimuth",locale=locale),range=[0,360])
    fig.update_yaxes(title_text=tr("solar.sunpath.elevation",locale=locale),range=[0,90])
    return finish(fig," ".join(notes),locale)

def poa_frame(c):
    df=c.data.copy()
    for col in REQUIRED:
        s=finite(df,col,col in (G,D,F))
        if col=="solar_apparent_zenith_deg":s=s.where(s.between(0,180))
        if col=="solar_azimuth_deg":s=s.where(s.between(0,360))
        df[col]=s
    return df,df[list(REQUIRED)].notna().all(axis=1)

def poa_values(c,tilts,azimuths):
    df,valid=poa_frame(c)
    if not valid.any():return pd.DataFrame(np.nan,index=tilts,columns=azimuths),0.
    # Same qualified isotropic kernel and explicit 0.20 albedo as E3.
    table=orientation_tilt_matrix(df,tilt_values=list(tilts),azimuth_values=list(azimuths),albedo=.2)
    return table.reindex(index=tilts,columns=azimuths),valid.sum()*native_interval_hours(df)

def peak_note(c,table,locale):
    a=table.to_numpy(dtype=float)
    if not np.isfinite(a).any():return msg("series_empty",locale,name=c.display_name)
    peak=np.nanmax(a);positions=np.argwhere(a==peak)
    if len(positions)>8:
        labels=msg("poa_ties",locale,count=number(len(positions),locale,0))
    else:
        labels="; ".join(msg("poa_position",locale,azimuth=number(table.columns[j],locale,0),tilt=number(table.index[i],locale,0)) for i,j in positions)
    return msg("poa_peak",locale,name=c.display_name,value=number(peak,locale,2),positions=labels)

def poa_result(climates,view,*,tilt=90.,azimuth=180.,tilts=None,azimuths=None,locale="en"):
    if view=="facade":tilts=[float(tilt)];azimuths=list(range(0,360,45))
    elif view=="tilt":tilts=list(range(0,91,5));azimuths=[float(azimuth)]
    elif view=="matrix":
        tilts=list(range(0,91,10)) if tilts is None else list(tilts)
        azimuths=list(range(0,360,15)) if azimuths is None else list(azimuths)
    else:raise ValueError("Unknown POA comparison")
    tables=[];notes=[msg("poa_note",locale),msg("selected_scope",locale)]
    for c in climates:
        tab,valid=poa_values(c,tilts,azimuths);tables.append(tab);notes.extend([peak_note(c,tab,locale),valid_note(c,valid,locale)])
    colors=climate_color_map([c.display_name for c in climates]);y=tr("solar.irradiation_axis",locale=locale)
    if view=="matrix":
        fig=make_subplots(rows=len(climates),cols=1,subplot_titles=[c.display_name for c in climates],vertical_spacing=min(.04,.5/max(1,len(climates)-1)))
        values=np.concatenate([t.to_numpy().ravel() for t in tables]);valid=values[np.isfinite(values)];upper=max(1.,float(valid.max())) if len(valid) else 1.
        for i,t in enumerate(tables,1):
            fig.add_trace(go.Heatmap(x=t.columns.tolist(),y=t.index.tolist(),z=t.to_numpy(),coloraxis="coloraxis",hovertemplate=tr("solar.sunpath.az_short",locale=locale)+": %{x}°<br>"+tr("solar.tilt",locale=locale)+": %{y}°<br>"+y+": %{z:.2f}<extra></extra>"),row=i,col=1)
        fig.update_layout(title=msg("matrix_title",locale),height=max(360,300*len(climates)),coloraxis=dict(colorscale=SOLAR_COLORSCALE,cmin=0,cmax=upper,colorbar=dict(title=y)))
        fig.update_xaxes(title_text=tr("solar.azimuth_axis",locale=locale));fig.update_yaxes(title_text=tr("solar.tilt_axis",locale=locale))
    else:
        fig=go.Figure()
        for c,t in zip(climates,tables):
            x=azimuths if view=="facade" else tilts;v=t.iloc[0] if view=="facade" else t.iloc[:,0]
            fig.add_scatter(x=x,y=v.to_numpy(),name=c.display_name,mode="lines+markers",line=dict(color=colors[c.display_name]))
        if view=="facade":
            fig.update_layout(title=msg("facade_title",locale,tilt=number(tilt,locale,0)),xaxis_title=tr("solar.orientation",locale=locale))
            fig.update_xaxes(tickmode="array",tickvals=azimuths,ticktext=[solar_label(v,locale) for v in ORIENTATION_ORDER])
        else:fig.update_layout(title=msg("tilt_title",locale,azimuth=number(azimuth,locale,0)),xaxis_title=tr("solar.tilt_axis",locale=locale))
        fig.update_yaxes(title_text=y,rangemode="tozero")
    fig.update_layout(template="plotly_white")
    return finish(fig," ".join(notes),locale)

def wind_rose_result(climates,radial="Hours",*,locale="en"):
    rows=int(np.ceil(len(climates)/2));cols=min(2,len(climates))
    fig=make_subplots(rows=rows,cols=cols,specs=[[{"type":"polar"} for _ in range(cols)] for _ in range(rows)],vertical_spacing=min(.08,.5/max(1,rows-1)))
    tables=[directional_class_table(c.data,radial=radial) for c in climates]
    upper=max(1.,max(float(t.sum(axis=1).max()) for t in tables))*1.05
    notes=[msg("rose_note",locale),tr("wind.rose.from_note",locale=locale)]
    unit="h" if radial=="Hours" else "%"
    for i,(c,t) in enumerate(zip(climates,tables)):
        row=i//cols+1;col=i%cols+1;polar=fig.get_subplot(row,col)
        x0,x1=polar.domain.x;y0,y1=polar.domain.y;span=y1-y0
        polar.domain.y=[y0+.09*span,y1-.21*span]
        polar.update(barmode="stack",angularaxis=dict(rotation=90,direction="clockwise",tickmode="array",tickvals=ANGLES[::2],ticktext=[compass_label(v,locale) for v in COMPASS[::2]]),radialaxis=dict(range=[0,upper],ticksuffix=" "+unit))
        from html import escape
        fig.add_annotation(x=(x0+x1)/2,y=y1,xref="paper",yref="paper",xanchor="center",yanchor="top",showarrow=False,text=escape(c.display_name))
        for label in t.columns:
            fig.add_trace(go.Barpolar(r=t[label].to_numpy(),theta=ANGLES,width=21.,name=label+" m/s",marker_color=t.attrs["class_colours"][label],showlegend=i==0,hovertemplate="%{theta:.1f}°<br>%{r:.2f} "+unit+"<extra>"+label+" m/s</extra>"),row=row,col=col)
        df=c.data;dt=native_interval_hours(df);v=finite(df,V,True);a=finite(df,A)
        classified=float(t.attrs["valid_hours"])
        calm=v.eq(0).sum()*dt;missing=(v.gt(0)&~a.between(0,360)).sum()*dt;unknown=v.isna().sum()*dt
        notes.append(msg("rose_coverage",locale,name=c.display_name,directional=number(classified,locale),calm=number(calm,locale),missing=number(missing,locale),unknown=number(unknown,locale),selected=number(len(df)*dt,locale)))
        if classified:
            sectors=t.sum(axis=1);top=sectors.max();leaders=[compass_label(COMPASS[int(angle/22.5)],locale) for angle in sectors.index[sectors.eq(top)]]
            notes.append(msg("rose_peak",locale,name=c.display_name,sectors=", ".join(leaders),share=number(100*top/sectors.sum(),locale)))
        else:notes.append(msg("rose_empty",locale,name=c.display_name))
    fig.update_layout(template="plotly_white",title=msg("rose_title",locale),height=max(540,520*rows),barmode="stack",meta={"compass_polar":True},legend_title_text=tr("quantity.wind_speed",locale=locale))
    return finish(fig," ".join(notes),locale)

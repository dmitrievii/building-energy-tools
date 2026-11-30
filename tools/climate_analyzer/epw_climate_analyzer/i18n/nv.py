"""Natural ventilation presentation; canonical masks and numerical figures are retained."""
from .translator import tr
from .scientific import hours, number, threshold
from .temperature_specific import mark_specific
from .explorer import label as explorer_label, calendar_label


def msg(key,locale,**values):
    return tr("nv.core."+key,locale=locale,**values)


def display(value,locale):
    from .wind import label
    keys={"Nightly persistence":"night_persistence"}
    return msg(keys[value],locale) if value in keys else explorer_label(label(value,locale),locale)


def month(m,locale):
    return tr(f"calendar.month_{int(m)}_long",locale=locale)


def eligibility_note(df,mask,locale,*,lo,hi,w):
    from ..aggregations import native_interval_hours
    import pandas as pd
    aligned=mask.reindex(df.index).fillna(False).astype(bool)
    dt=native_interval_hours(df)
    total=int(aligned.sum())
    note=msg("summary",locale,hours=hours(total*dt,locale),share=number(100*total/max(1,len(df)),locale))
    note+=" "+msg("limits",locale,lo=threshold(lo,locale),hi=threshold(hi,locale),w=threshold(w,locale))
    if total:
        months=df["month_index"] if "month_index" in df else pd.Series(df.index.month,index=df.index)
        monthly=aligned.astype(int).groupby(months).sum()*dt
        note+=" "+msg("best_month",locale,month=month(monthly.idxmax(),locale),hours=hours(monthly.max(),locale))
    return note+" "+msg("schedule",locale)


def finish(fig,locale,key,note,*,values=None,labels=None,names=None):
    if locale!="en":
        mark_specific(fig,locale=locale,title_key=key,title_values=values,labels=labels,names=names)
        meta=dict(fig.layout.meta or {})
        meta["ige_i18n_capture_locale"]=locale
        fig.update_layout(meta=meta)
    return fig,note


STAGES={"Temperature range":"stage_temperature","Temperature + moisture":"stage_moisture",
        "With wind-speed limits":"stage_wind","During selected occupancy":"stage_occupancy"}
REASONS={"Too cold":"cold","Too hot":"hot","Too humid":"humid","Wind too weak":"weak","Wind too strong":"strong"}


def categories(fig,locale,mapping):
    if locale!="en":
        x=list(fig.data[0].x)
        shown=[msg(mapping[v],locale) if v in mapping else v for v in x]
        fig.update_xaxes(tickmode="array",tickvals=x,ticktext=shown)
        fig.data[0].hovertext=shown
        fig.data[0].hovertemplate="%{hovertext}<br>%{y:.1f} h<extra></extra>"


def stages_display(fig,table,locale,*,lo,hi,w):
    first,combined,final=(float(table.hours.iloc[i]) for i in (0,1,-1))
    note=msg("limits",locale,lo=threshold(lo,locale),hi=threshold(hi,locale),w=threshold(w,locale))
    note+=" "+msg("stage_note",locale,first=hours(first,locale),combined=hours(combined,locale),removed=hours(first-combined,locale),final=hours(final,locale),share=number(table.share_pct.iloc[-1],locale))
    note+=" "+msg("moisture_control" if first>0 and combined==0 else "moisture_half" if first>0 and combined/first<.5 else "schedule",locale)
    categories(fig,locale,STAGES)
    return finish(fig,locale,"nv.core.stages_title",note,labels={"Active screening criterion":msg("stage_axis",locale),"Observed hours":tr("explorer.observed_hours",locale=locale)})


def stages_table(table,locale):
    if locale=="en":return table
    copy=table.copy()
    copy["screen"]=copy.screen.map(lambda v:msg(STAGES[v],locale))
    return copy.rename(columns={"screen":msg("stage_axis",locale),"hours":tr("explorer.observed_hours",locale=locale),"share_pct":tr("explorer.percentage",locale=locale)})


def eligibility_display(fig,df,mask,locale,*,lo,hi,w,view,period=None,comparison=None,statistic=None):
    note=eligibility_note(df,mask,locale,lo=lo,hi=hi,w=w)
    labels={"hours":tr("explorer.hours",locale=locale),"Hours":tr("explorer.hours",locale=locale)}
    names={"suitable_hours":msg("hours_title",locale),"Suitable hours":msg("hours_title",locale)}
    values=None
    key="nv.core.hours_title"
    if view=="heatmap":
        key="nv.core.heat_title"
        values=dict(period=display(period,locale),comparison=display(comparison,locale),statistic=display(statistic,locale))
    elif view=="psych":
        key="nv.core.psych_title"
        from .humidity import psych_display
        psych_display(fig,locale,"T-d","Points")
        # Preserve the shared psychrometric trace labels while applying the NV title.
        from .explorer import PENDING
        shared=(fig.layout.meta or {}).get(PENDING,{})
        names.update(shared.get("explicit_names",{}))
        labels.update(shared.get("explicit_labels",{}))
        note+=" "+msg("psych_note",locale)
        labels.update({"Dry-bulb temperature [°C]":tr("psych.axis_t",locale=locale),"Moisture content d [g/kg dry air]":tr("psych.axis_d",locale=locale)})
        names["Climate data"]=tr("psych.climate_data",locale=locale)
    return finish(fig,locale,key,note,values=values,labels=labels,names=names)


def special_display(fig,locale,style):
    import numpy as np
    y=np.asarray(fig.data[0].y,dtype=float)
    if style=="Daily duration":
        note=msg("daily_note",locale,days=hours(len(y),locale),low=number(y.min(),locale),high=number(y.max(),locale))
        return finish(fig,locale,"nv.core.daily_title",note,labels={"Ranked observed days":msg("ranked_days",locale),"Suitable hours/day":msg("hours_day",locale)},names={"Suitable hours":msg("hours_title",locale)})
    x=list(fig.data[0].x)
    i=int(np.argmax(y))
    note=msg("rejected_note",locale,reason=msg(REASONS[x[i]],locale),hours=hours(y[i],locale))
    categories(fig,locale,REASONS)
    return finish(fig,locale,"nv.core.rejected_title",note,labels={"Reason":msg("reason",locale),"Hours":tr("explorer.hours",locale=locale)})


def cumulative_display(fig,df,mask,locale,*,lo,hi,w):
    import numpy as np
    totals=[]
    names={}
    for trace in fig.data:
        y=np.asarray(trace.y,dtype=float)
        finite=y[np.isfinite(y)]
        if len(finite):totals.append(float(finite[-1]))
        old=str(trace.name or "")
        suffix=old.partition(" · ")[2]
        names[old]=msg("hours_title",locale)+(" · "+suffix if suffix else "")
        if locale!="en" and trace.hovertemplate:
            for src,key in (("Accumulated","hover_accumulated"),("Monthly contribution","hover_month"),("Calendar coverage","hover_coverage")):
                trace.hovertemplate=trace.hovertemplate.replace("<br>"+src+":","<br>"+tr("temperature.cumulative."+key,locale=locale)+":")
    note=eligibility_note(df,mask,locale,lo=lo,hi=hi,w=w)
    if totals:note+=" "+msg("cumulative_note",locale,low=number(min(totals),locale),high=number(max(totals),locale))
    return finish(fig,locale,"nv.core.cumulative_title",note,names=names,labels={"End of calendar month":tr("temperature.cumulative.axis_month",locale=locale),"Cumulative observed contribution [h]":msg("cumulative_axis",locale)})


def night_display(fig,df,mask,locale,*,hot,cool):
    import pandas as pd
    from ..aggregations import native_interval_hours
    aligned=mask.reindex(df.index).fillna(False).astype(bool)
    idx=pd.DatetimeIndex(df.index[aligned])
    anchor=idx.normalize()-pd.to_timedelta((idx.hour<=6).astype(int),unit="D")
    note=msg("night_note",locale,hours=hours(len(idx)*native_interval_hours(df),locale),nights=hours(anchor.nunique(),locale),hot=threshold(hot,locale),cool=threshold(cool,locale))
    if len(idx):
        monthly=pd.Series(1,index=idx).groupby(idx.month).sum()
        note+=" "+msg("best_month",locale,month=month(monthly.idxmax(),locale),hours=hours(monthly.max()*native_interval_hours(df),locale))
    return finish(fig,locale,"nv.analysis.night",note)


def persistence_display(fig,counts,limit,night,locale):
    valid=float(counts["Observed days"].sum())
    meets=float(counts["Meets minimum"].sum())
    args=dict(meets=hours(meets,locale),valid=hours(valid,locale),share=number(100*meets/max(1,valid),locale),limit=threshold(limit,locale))
    note=msg("persist_night_note" if night else "persist_day_note",locale,**args)+" "+msg("persist_method",locale)
    names={"Meets minimum":msg("meets",locale),"Below minimum":msg("below",locale),"Observed days":msg("observed_days",locale),"Observed nights":msg("observed_nights",locale)}
    labels={"Month":tr("explorer.month",locale=locale),"Days":tr("explorer.days",locale=locale),"Nights":msg("nights",locale)}
    if locale!="en":
        for trace in fig.data:
            name=str(trace.name or "")
            trace.hovertemplate="%{x|%b %Y}<br>"+names.get(name,name)+": %{y:.0f}<extra></extra>"
    return finish(fig,locale,"nv.core.persist_night_title" if night else "nv.core.persist_day_title",note,values={"limit":args["limit"]},names=names,labels=labels)


# Shared E2F presentation for interactive screens and Atlas reference routes.
def ext(key,locale,**values):
    return tr("nv.ext."+key,locale=locale,**values)


EXT_LABELS={
    "Suitability distribution":"direction_distribution","Wind during suitable hours":"direction_wind",
    "Directional suitability mean":"direction_mean","Strict-screen eligible hours":"direction_eligible",
    "Eligible hours":"eligible_hours","Suitable":"suitable","Not suitable":"unsuitable",
    "Natural ventilation":"natural_ventilation","Night flushing":"night_flushing",
    "Screen":"screen","Eligible hours by period":"reference_total","Eligibility heat map":"reference_map",
    "Outdoor temperature [°C]":"grid_temp","No coincident observations":"grid_no_data"
}


def extended_label(value,locale):
    if value in EXT_LABELS:return ext(EXT_LABELS[value],locale)
    return display(value,locale)


def directional_display(fig,table,locale,*,radial,quantity,view,period,classes):
    from .wind import rose_display,compass_label
    if locale=="en":
        from ..directional_climate import class_interpretation,directional_interpretation
        return fig,(class_interpretation(table) if classes else directional_interpretation(table,radial,quantity))+" "+ext("direction_method",locale)
    fig,note=rose_display(fig,locale=locale,dataset="Mean wind",radial=radial,colour=quantity,
                          period=period,classes=classes,table=table)
    from .explorer import PENDING
    meta=dict(fig.layout.meta or {})
    spec=dict(meta.get(PENDING,{}))
    spec["title"]=extended_label(view,locale)+" · "+period
    meta[PENDING]=spec
    fig.update_layout(meta=meta)
    if classes and quantity=="Natural ventilation suitability":
        totals=table.sum(axis=0)
        if totals.sum()>0:
            note+=" "+ext("class_note",locale,share=number(100*totals.get("Suitable",0)/totals.sum(),locale))
    if radial=="Eligible hours":
        valid=table.loc[table.valid_hours>0].dropna(subset=["radius"])
        total=float(valid.radius.sum())
        if total>0:
            row=valid.loc[valid.radius.idxmax()]
            note=ext("direction_note",locale,hours=hours(total,locale),sector=compass_label(row.direction,locale),peak=hours(row.radius,locale))
        else:note=ext("direction_zero",locale)
    return fig,note+" "+ext("direction_method",locale)


def reference_display(fig,df,v,locale,*,name,period,view,t_min,t_max,w_max,hot,cool):
    import numpy as np
    from ..aggregations import native_interval_hours
    dt=native_interval_hours(df)
    valid=float(v.notna().sum()*dt)
    eligible=float(v.sum())
    screen=ext("natural_ventilation" if name=="nv" else "night_flushing",locale)
    note=ext("reference_note",locale,screen=screen,eligible=hours(eligible,locale),valid=hours(valid,locale),share=number(100*eligible/valid,locale))
    if name=="nv":
        note+=" "+msg("limits",locale,lo=threshold(t_min,locale),hi=threshold(t_max,locale),w=threshold(w_max,locale))
    else:
        _,night_note=night_display(fig,df,v.gt(0),locale,hot=hot,cool=cool)
        note+=" "+night_note
    if view=="map":
        note+=" "+ext("reference_map_note",locale)
        by_hour=v.groupby(df.index.hour).agg(["sum","count"])
        shares=(100*by_hour["sum"]/(by_hour["count"].replace(0,np.nan)*dt)).dropna()
        if not shares.empty and shares.max()>0:
            note+=" "+ext("reference_peak",locale,time=f"{int(shares.idxmax()):02d}:00",share=number(shares.max(),locale))
    else:
        y=np.asarray(fig.data[0].y,dtype=float); y=y[np.isfinite(y)]
        if len(y):note+=" "+ext("reference_range",locale,low=number(y.min(),locale),high=number(y.max(),locale))
    return finish(fig,locale,"nv.ext.reference_title",note+" "+msg("schedule",locale),
        values={"screen":screen,"period":extended_label(period.capitalize(),locale) if view=="total" else ext("reference_map",locale)},
        names={"Natural ventilation":screen,"Night flushing":screen},
        labels={"Hours":tr("explorer.hours",locale=locale)})


def temperature_wind_display(fig,locale):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    import numpy as np
    trace=fig.data[0]
    z=np.asarray(trace.z,dtype=float); h=np.asarray(trace.customdata,dtype=float)
    observed=np.nan_to_num(np.where(np.isfinite(z),h,0.),nan=0.)
    eligible=np.nan_to_num(z,nan=0.)*observed/100
    valid=float(observed.sum()); total=float(eligible.sum())
    note=ext("grid_note",locale,valid=hours(valid,locale),eligible=hours(total,locale),share=number(100*total/valid if valid else 0.,locale))
    if total>0:
        i,j=np.unravel_index(eligible.argmax(),eligible.shape)
        note+=" "+ext("grid_peak",locale,temp=threshold(trace.x[j],locale),wind=threshold(trace.y[i],locale),hours=hours(eligible[i,j],locale))
    note+=" "+ext("grid_method",locale)
    if locale!="en":
        trace.colorbar.title.text=ext("suitable",locale)+" [%]"
        trace.hovertemplate=(ext("grid_temp",locale)+": %{x:.1f}<br>"+explorer_label("Wind speed [m/s]",locale)+
            ": %{y:.2f}<br>"+ext("suitable",locale)+": %{z:.1f}%<br>"+ext("grid_observed",locale)+": %{customdata:.1f} h<extra></extra>")
        fig.data[1].hovertemplate=ext("grid_no_data",locale)+"<extra></extra>"
    return finish(fig,locale,"nv.ext.grid_title",note,labels={"Outdoor temperature [°C]":ext("grid_temp",locale),"Wind speed [m/s]":explorer_label("Wind speed [m/s]",locale)})


EXT_LABELS.update({
    "Count basis":"count_basis","Nights with eligible intervals":"eligible_nights",
    "Share of observed nights [%]":"share_nights","Change from reference [nights]":"change_nights",
    "Maximum night temperature [°C]":"night_max","Minimum reference-day to night temperature difference [K]":"delta"
})


def sensitivity_label(value,locale):
    from .humidity import surface_label
    if value in EXT_LABELS:return ext(EXT_LABELS[value],locale)
    if value=="Maximum humidity ratio [g/kg dry air]":return ext("max_humidity_dry_air",locale)
    if value=="Preceding hot-day threshold [°C]":return msg("night_hot",locale)
    if value=="Nights":return msg("nights",locale)
    if value=="First occupied hour":return display("Occupied start hour",locale)
    if value=="Last occupied hour":return display("Occupied end hour",locale)
    return surface_label(display(value,locale),locale)


def sensitivity_display(fig,kind,grid,denom,ref,ref_hours,relative,percentage,basis,locale,fixed):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    import numpy as np
    from ..threshold_sensitivity import SPECS
    spec=SPECS[kind]
    unit=ext("unit_nights" if basis=="nights" else "unit_hours",locale)
    note=ext("sensitivity_note",locale,denom=hours(denom,locale),unit=ext("observed_nights" if basis=="nights" else "observed_valid",locale))
    finite=grid[np.isfinite(grid)]
    if finite.size:note+=" "+ext("sensitivity_range",locale,low=number(finite.min(),locale),high=number(finite.max(),locale),unit=unit)
    if np.isfinite(ref_hours) and denom>0:
        note+=" "+ext("sensitivity_ref",locale,x=threshold(ref[0],locale),y=threshold(ref[1],locale),amount=number(ref_hours,locale),unit=unit,share=number(100*ref_hours/denom,locale))
    if kind.startswith("nv_"):
        note+=" "+ext("sensitivity_fixed",locale)
        if kind=="nv_wind_range" and (fixed or {}).get("wind_min_m_s") is None and (fixed or {}).get("wind_max_m_s") is None:
            note+=" "+ext("candidate_wind",locale)
    else:
        note+=" "+ext("sensitivity_night",locale)
        if kind=="night_delta":note+=" "+ext("sensitivity_delta",locale)
        if basis=="nights":note+=" "+ext("sensitivity_nights",locale)
    if np.isnan(grid).any():note+=" "+ext("sensitivity_invalid",locale)
    if relative:note+=" "+ext("sensitivity_relative",locale)
    x,y=sensitivity_label(spec.x_label,locale),sensitivity_label(spec.y_label,locale)
    result=(sensitivity_label("Change from reference [nights]" if basis=="nights" else "Change from reference [h]",locale) if relative
            else ext("suitable",locale)+" ["+("%" if percentage else unit)+"]")
    trace=fig.data[0]
    trace.colorbar.title.text=result
    trace.hovertemplate=x+": %{x:.2f}<br>"+y+": %{y:.2f}<br>"+result+": %{z:,.2f}<br>"+ext("total_qualifying",locale)+": %{customdata:,.1f} "+unit+"<extra></extra>"
    for t in fig.data[1:]:
        if t.name=="Active reference":t.hovertemplate=sensitivity_label("Active reference",locale)+"<extra></extra>"
    return finish(fig,locale,"nv.ext."+kind,note,labels={spec.x_label:x,spec.y_label:y},names={"Active reference":sensitivity_label("Active reference",locale)})


def persistence_table(table,locale):
    """Localized display copy; CSV and canonical calculation columns stay stable."""
    if locale=="en":return table
    keys={"Longest run [h]":"longest_run","Suitable hours [h]":"suitable_hours","Valid hours [h]":"valid_hours"}
    return table.rename(columns={k:tr("nv.audit."+v,locale=locale) for k,v in keys.items()})

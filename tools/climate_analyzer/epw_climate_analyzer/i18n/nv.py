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

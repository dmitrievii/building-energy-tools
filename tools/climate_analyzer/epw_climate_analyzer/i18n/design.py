"""E7D: locale-only empirical design and sequence presentation."""
import pandas as pd
from .translator import tr
from .explorer import option_label
from .formatting import format_number,format_date,format_datetime
from .temperature_specific import mark_specific
from .. import p4_extremes as p
LABELS={
  "View": "view",
  "Daily ranking": "daily",
  "Statistical design conditions and sequences": "stat_sequences",
  "Design-day ranking": "ranking",
  "Coldest days": "cold",
  "Hottest days": "hot",
  "Highest enthalpy days": "enthalpy",
  "Most humid days": "humid",
  "Air temperature": "t",
  "Humidity ratio": "w",
  "Moist-air enthalpy": "h",
  "Relative humidity": "rh",
  "Wind speed": "v",
  "Governing quantity": "governing",
  "Tail": "tail",
  "Upper (cooling / moisture)": "upper",
  "Lower (heating)": "lower",
  "Analysis type": "analysis",
  "Statistical design conditions": "stat",
  "Critical multiday sequences": "sequence",
  "Continuous window [days]": "window",
  "Source-specific empirical weather statistics support preliminary engineering design. Normative station design conditions, design loads and plant sizing require independent verification.": "scope",
  "Quantiles use linear sample interpolation. The nearest observed timestamp identifies one actual weather state; ties select the first chronological timestamp. Inclusive-tail means and paired-hour counts are calculated separately for each accompanying variable.": "method",
  "No design-condition variables available.": "no_variables",
  "No valid source observations for the selected empirical tail.": "no_valid",
  "No complete daily observations available for ranking.": "no_days",
  "No complete consecutive windows.": "no_windows",
  "The selected source chronology or cadence cannot support this analysis.": "invalid",
  "Nominal tail [%]": "nominal",
  "Quantile": "quantile",
  "Closest timestamp": "closest",
  "Observed value": "observed_value",
  "Valid hours": "valid_hours",
  "Actual inclusive tail [%]": "inclusive",
  "Coincident value": "coincident",
  "Inclusive-tail mean": "tail_mean",
  "Paired hours": "paired",
  "Daily minimum": "min",
  "Daily mean": "mean",
  "Daily maximum": "max",
  "Source records": "records",
  "Daily sum": "sum",
  "Start": "start",
  "End": "end",
  "Mean": "window_mean",
  "Calendar day": "calendar_day",
  "Nominal tail fraction [%]": "nominal_axis",
  "Empirical weather quantile": "trace_quantile",
  "Observed quantity": "trace_observed",
  "Selected windows": "trace_windows",
  "Last sample": "last_sample",
  "Nominal tail": "nominal_hover",
  "Actual inclusive tail": "inclusive_hover",
  "Valid source duration": "valid_hover",
  "upper": "upper_word",
  "lower": "lower_word",
  "Shaded intervals identify selected complete windows, diamonds mark their last observed samples and the dotted line marks the least extreme selected mean. Greedy ranking selects the strongest remaining window and excludes overlapping windows. Gaps and missing samples break rolling means.": "window_method"
}
QUANTITIES={p.T:("t","°C"),p.W:("w","g/kg"),p.H:("h","kJ/kg dry air"),p.RH:("rh","%"),p.V:("v","m/s")}
def msg(key,locale,**values):return tr("design."+key,locale=locale,**values)
def shown(value,locale):
    if not isinstance(value,str):return value
    if value in LABELS:return msg(LABELS[value],locale)
    from ..relationship_findings import VARS
    if value in VARS and VARS[value] in QUANTITIES:
        c=VARS[value];return quantity(c,locale)+" ["+QUANTITIES[c][1]+"]"
    return option_label(value,locale)
def quantity(c,locale):
    return msg(QUANTITIES[c][0],locale)
def n(v,locale,d=2):return format_number(float(v),locale=locale,decimals=d,grouping=True)
def unit_label(c,locale):
    unit=QUANTITIES[c][1]
    return {"de":"kJ/kg trockene Luft","es":"kJ/kg de aire seco","ru":"кДж/кг сухого воздуха","en":unit}[locale] if c==p.H else unit
def table_display(table,locale):
    def column(c):
        if " · " in str(c):
            q,kind=c.split(" · ",1)
            if q in QUANTITIES and kind in ("coincident","tail mean","paired hours"):
                return quantity(q,locale)+" · "+msg({"coincident":"coincident","tail mean":"tail_mean","paired hours":"paired"}[kind],locale)+(" [h]" if kind=="paired hours" else " ["+unit_label(q,locale)+"]")
        return shown(c,locale)
    out=table.copy()
    for c in ("Closest timestamp","Start","End"):
        if c in out:out[c]=out[c].map(lambda v:format_datetime(pd.Timestamp(v),locale=locale,include_year=True) if pd.notna(v) else "")
    if isinstance(out.index,pd.DatetimeIndex):out.index=[format_date(v,locale=locale,include_year=True) for v in out.index]
    return out.rename(columns=column)
def tail_display(fig,table,column,upper,locale):
    from ..hvac_findings import design_quantile_interpretation
    q=quantity(column,locale);u=unit_label(column,locale);a=table.iloc[(table["Nominal tail [%]"]-1.).abs().argmin()]
    if locale=="en":note=design_quantile_interpretation(table,quantity=q,unit=u,upper=upper)
    else:
        valid=float(a["Valid hours"]);pct=float(a["Nominal tail [%]"]);actual=float(a["Actual inclusive tail [%]"])
        note=msg("tail_note",locale,tail=msg("upper_word" if upper else "lower_word",locale),pct=n(pct,locale,1),quantity=q,value=n(a["Quantile"],locale),unit=u,nominal_hours=n(valid*pct/100,locale,2),valid=n(valid,locale,2),actual=n(actual,locale),actual_hours=n(valid*actual/100,locale,2),stamp=format_datetime(pd.Timestamp(a["Closest timestamp"]),locale=locale,include_year=True),observed=n(a["Observed value"],locale))
        t=fig.data[0]
        t.hovertemplate=("%{x:g}% · "+msg("nominal_hover",locale)+"<br>"+msg("quantile",locale)+": %{y:.2f} "+u+"<br>"+msg("inclusive_hover",locale)+": %{customdata[0]:.2f}%<br>"+msg("valid_hover",locale)+": %{customdata[1]:,.2f} h<extra></extra>")
        fig=mark_specific(fig,locale=locale,title_key="design."+("upper_title" if upper else "lower_title"),title_values={"quantity":q},names={"Empirical weather quantile":msg("trace_quantile",locale)},labels={"Nominal tail fraction [%]":msg("nominal_axis",locale),fig.layout.yaxis.title.text:q+" ["+u+"]"})
    return fig,note+" "+msg("method",locale)+" "+msg("scope",locale)
def day_display(fig,table,column,ranking,locale):
    from ..hvac_findings import candidate_day_interpretation
    q=quantity(column,locale);u=unit_label(column,locale)
    stat="Daily minimum" if ranking=="Coldest days" else "Daily maximum"
    if locale=="en":note=candidate_day_interpretation(table,quantity=q,unit=u,ranking=ranking)
    else:
        note=msg("day_note",locale,date=format_date(table.index[0],locale=locale,include_year=True),quantity=q,value=n(table[stat].iloc[0],locale),unit=u,count=str(len(table)),stat=shown(stat,locale))
        x=list(fig.data[0].x)
        fig.update_xaxes(tickmode="array",tickvals=x,ticktext=[format_date(d,locale=locale,include_year=True) for d in table.index])
        fig.data[0].text=[format_date(d,locale=locale,include_year=True) for d in table.index]
        fig.data[0].textposition="none"
        fig.data[0].hovertemplate="%{text}<br>"+q+": %{y:.2f} "+u+"<extra></extra>"
        fig=mark_specific(fig,locale=locale,title_key="design.day_title",title_values={"ranking":shown(ranking,locale)},labels={"Calendar day":msg("calendar_day",locale),fig.layout.yaxis.title.text:q+" ["+u+"]"})
    return fig,note+" "+msg("scope",locale)
def window_display(fig,table,column,upper,hours,details,locale):
    from ..hvac_findings import critical_window_interpretation
    q=quantity(column,locale);u=unit_label(column,locale)
    if locale=="en":note=critical_window_interpretation(table,quantity=q,unit=u,upper=upper,hours=hours)+" "+details
    else:
        note=msg("window_note",locale,tail=msg("upper_word" if upper else "lower_word",locale),hours=n(hours,locale,0),quantity=q,start=format_datetime(pd.Timestamp(table.Start.iloc[0]),locale=locale,include_year=True),strongest=n(table.Mean.iloc[0],locale),cutoff=n(table.Mean.iloc[-1],locale),unit=u,count=str(len(table)))+" "+msg("window_method",locale)
        names={fig.data[0].name:msg("trace_observed",locale),fig.data[1].name:msg("trace_trailing",locale,hours=n(hours,locale,0)),fig.data[2].name:msg("trace_cutoff",locale,value=n(table.Mean.iloc[-1],locale),unit=u),fig.data[3].name:msg("trace_windows",locale)}
        # Multi-year charts retain actual date coordinates but must not retain
        # English month abbreviations from the scientific builder.
        axis = fig.layout.xaxis
        if axis.title.text == "Date" and axis.tickvals is not None:
            fig.update_xaxes(ticktext=[format_date(pd.Timestamp(v),locale=locale,include_year=True) for v in axis.tickvals])
        t=fig.data[3]
        t.text=[format_datetime(pd.Timestamp(a),locale=locale,include_year=True)+" · "+format_datetime(pd.Timestamp(b),locale=locale,include_year=True) for a,b in zip(table.Start,table.End)]
        t.hovertemplate=msg("start",locale)+" / "+msg("last_sample",locale)+": %{text}<br>"+msg("window_mean",locale)+": %{y:.2f} "+u+"<extra></extra>"
        fig=mark_specific(fig,locale=locale,title_key="design.window_title_"+("upper" if upper else "lower"),title_values={"quantity":q,"days":n(hours/24,locale,0)},names=names,labels={fig.layout.yaxis.title.text:q+" ["+u+"]","Date":option_label("Date",locale),"Day of year":option_label("Day of year",locale)})
    return fig,note+" "+msg("scope",locale)

"""E5C1 localized annual and snow-season indices, directional rain and native records."""
from .precipitation import msg,n,rainfall_note
from .scientific import hours,threshold
from .explorer import option_label
from .temperature_specific import mark_specific
from .wind import compass_label
from .solar_final import hover
from ..precipitation_findings import _valid,P

ANNUAL={"precipitation_total_mm":"annual_mm","wet_days_ge_1mm":"wet_days","heavy_days_ge_10mm":"heavy_days",
        "very_heavy_days_ge_20mm":"very_heavy_days","max_daily_precipitation_mm":"max_daily",
        "longest_dry_spell_days":"dry_spell","valid_daily_totals":"valid_days","incomplete_or_missing_days":"missing_days",
        "max_native_interval_mm":"max_native","max_native_interval_timestamp":"native_time","measured_precipitation_duration_h":"duration_total"}
SEASON={"season":"season","season_start_year":"season_year","snow_cover_days":"snow_days","days_gt_5cm":"snow_gt5",
        "max_snow_depth_cm":"snow_max","snow_season_span_days":"snow_span","first_snow_date":"first_snow",
        "last_snow_date":"last_snow","valid_snow_days":"valid_snow"}
def table_labels(table,locale,*,snow=False,minutes=60):
    mapping=SEASON if snow else ANNUAL
    result={}
    for c in table.columns:
        if c=="year":result[c]=option_label("Year",locale)
        elif c in mapping:
            key=mapping[c];result[c]=msg(key,locale,**({"minutes":threshold(minutes,locale)} if key=="max_native" else {}))
    return result

def trend_display(fig,table,metric,locale,*,snow=False,minutes=60):
    labs=table_labels(table,locale,snow=snow,minutes=minutes);q=labs[metric]
    x="season_start_year" if snow else "year";v=table[metric].dropna()
    note=msg("empty",locale) if v.empty else msg("trend_note",locale,metric=q,low=n(v.min(),locale,2),high=n(v.max(),locale,2),
        low_at=str(int(table.loc[v.idxmin(),x])),high_at=str(int(table.loc[v.idxmax(),x])),count=hours(len(v),locale))
    mark_specific(fig,locale=locale,title_key="precip.trend_title",title_values={"metric":q},
        labels={str(fig.layout.xaxis.title.text):labs[x],str(fig.layout.yaxis.title.text):q})
    for t in fig.data:
        if t.hovertemplate:t.hovertemplate=t.hovertemplate.replace(x+"=",labs[x]+"=").replace(metric+"=",q+"=")
    return fig,note+" "+msg("snow_rule" if snow else "annual_rule",locale)

def directional_display(fig,table,locale):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    valid=table.loc[table.valid_hours>0].dropna(subset=["radius"])
    if valid.empty:note=msg("empty",locale)
    else:
        row=valid.loc[valid.radius.idxmax()]
        note=msg("direction_note",locale,sector=compass_label(row.direction,locale),peak=n(row.radius,locale,2),hours=hours(valid.valid_hours.sum(),locale))
    axis=fig.layout.polar.angularaxis
    axis.ticktext=[compass_label(v,locale) for v in axis.ticktext]
    for t in fig.data:
        t.hovertext=[compass_label(v,locale) for v in table.direction]
        t.hovertemplate=t.hovertemplate.replace("%{customdata[0]}","%{hovertext}")
        t.marker.colorbar.title.text=msg("rain_index",locale)+" [mm·m/s]"
    hover(fig,{"Radius":msg("radius",locale),"Wind-driven rain exposure":msg("rain_index",locale),"Valid hours":msg("valid_hours",locale)})
    mark_specific(fig,locale=locale,title_key="precip.rain_direction_title")
    return fig,note

def record_display(fig,df,limit,minutes,locale):
    v=_valid(df,P).dropna()
    mark_specific(fig,locale=locale,title_key="precip.record_title",title_values={"limit":threshold(limit,locale)},
        labels={"Period":msg("period",locale),"Source records meeting threshold":msg("record_axis",locale)})
    return fig,msg("record_note",locale,count=hours(v.ge(limit).sum(),locale),limit=threshold(limit,locale),minutes=threshold(minutes,locale))+" "+rainfall_note(df,locale)

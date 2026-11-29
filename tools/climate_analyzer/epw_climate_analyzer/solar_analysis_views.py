"""Shared residual Solar view contracts for website, Atlas and standard report."""
import pandas as pd
from .i18n.solar_final import sky_display,msg
from .i18n.solar import facade_temperature_display,screen_display,tilt_display
from .solar_findings import facade_temperature_table,facade_temperature_figure,facade_temperature_interpretation,solar_temperature_interpretation,solar_figure_interpretation

def sky_analysis(table,quantity,style,model,*,show_compass=True,locale="en"):
    from .sky_distribution import sky_figure
    return sky_display(sky_figure(table,quantity,style,show_compass=show_compass),table,quantity,model,locale)

def facade_temperature_analysis(df,*,cold=18.,hot=26.,albedo=None,locale="en"):
    table=facade_temperature_table(df,cold_c=cold,hot_c=hot,albedo=albedo)
    fig=facade_temperature_figure(table,cold_c=cold,hot_c=hot)
    note=facade_temperature_interpretation(table,cold_c=cold,hot_c=hot,locale=locale)
    return facade_temperature_display(fig,locale,cold,hot),note,table

def tilt_analysis(df,matrix,style,locale="en"):
    from .charts import matrix_heatmap
    from .surface_radiation_views import orientation_curves
    fig=orientation_curves(matrix) if style=="Orientation sensitivity curves" else matrix_heatmap(matrix,"Selected-period irradiation by orientation and tilt","Surface azimuth [deg]","Surface tilt [deg]","kWh/m²")
    note=solar_figure_interpretation(df,fig,"tilt",title="Orientation–tilt sensitivity",locale=locale)
    return tilt_display(fig,locale),note

def cooling_analysis(df,period="Monthly",*,temperature=24.,irradiance=300.,locale="en"):
    from .aggregations import native_interval_hours,threshold_count_by_period
    from .charts import threshold_bar_chart
    cadence=native_interval_hours(df)
    condition=(df["dry_bulb_temperature_c"]>temperature)&(pd.to_numeric(df["global_horizontal_radiation_wh_m2"],errors="coerce")/cadence>irradiance)
    counts=threshold_count_by_period(df,condition,period,label="hours")
    fig=threshold_bar_chart(counts,"Outdoor warm-weather × horizontal irradiance screening hours")
    return screen_display(fig,locale),solar_temperature_interpretation(df,threshold_w_m2=irradiance,hot_temperature_c=temperature,locale=locale)

def scatter_analysis(df,locale="en"):
    from .charts import scatter_chart
    from .i18n.scientific import hours
    x,y="dry_bulb_temperature_c","global_horizontal_radiation_wh_m2"
    fig=scatter_chart(df,x,y,"month_index","Outdoor temperature vs global horizontal radiation","Dry-bulb temperature [°C]","GHI [Wh/m²]")
    note=msg("scatter_note",locale,count=hours(len(df[[x,y,"month_index"]].dropna()),locale))
    return screen_display(fig,locale,scatter=True),note

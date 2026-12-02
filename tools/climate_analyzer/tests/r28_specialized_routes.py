"""Independent reproductions of existing website routes for R2.8B.

Every admitted branch names its actual interactive chart controls. No call to
make_figure or standard_figure is permitted here. Unmatched representations
remain explicitly unqualified, even if they share an interpretation kernel.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from epw_climate_analyzer import p66_catalogue as cat
from epw_climate_analyzer import charts as ch, extended_visualization as ex
from epw_climate_analyzer import p4_extremes as p4, p3_comfort as p3
from epw_climate_analyzer.aggregations import native_interval_hours, period_total_series
from epw_climate_analyzer.chart_theme import metric_color,semantic_color_from_text,event_color
from epw_climate_analyzer.temporal_filtering import display_period_labels,time_basis


class UnmatchedRoute(ValueError):
    """A corresponding independently reproduced live configuration is absent."""


def atlas_live(d,df,context):
    k,c,a=d.kind,d.column,d.args
    if k in ("sunpath_view","monthly_radiation","degree","day_indicators","cumulative",
             "freeze_cycles","snow_calendar","correlation","joint","utci","condensation","moisture","illumination",
             "total","eligibility_map","eligibility_total","temp_threshold","passive","nv_special") or k.startswith("utci_"):
        from r28_live_route_capture import capture_atlas
        return capture_atlas(d,df,context)
    # Independently reproduce the new website controls at the Atlas reference settings.
    if k in ("passive_annual","design_tail","design_day","shading_sunpath"):
        from r28_live_route_capture import capture_atlas
        return capture_atlas(d,df,context)
    # Use the same public chart adapters as the website, with independently
    # specified, matching control values (no Atlas or report renderer).
    if k in ("facade_temperature","solar_cooling","solar_scatter"):
        from epw_climate_analyzer.solar_analysis_views import facade_temperature_analysis,cooling_analysis,scatter_analysis
        if k=="facade_temperature":
            f,note,_=facade_temperature_analysis(df,cold=a[0],hot=a[1],locale="en")
            return f,note
        if k=="solar_cooling":
            return cooling_analysis(df,a[0],temperature=24.,irradiance=300.,locale="en")
        return scatter_analysis(df,"en")
    if k in ("relative_sunshine","sky_joint","sky_scatter","sky_threshold"):
        from epw_climate_analyzer.sky_analysis_views import relative_analysis,joint_analysis,scatter_analysis,threshold_analysis
        if k=="relative_sunshine":
            return relative_analysis(df,float(context["latitude"]),"en")
        if k=="sky_joint":
            return joint_analysis(df,float(a[0]),"en")
        if k=="sky_scatter":
            return scatter_analysis(df,"en")
        return threshold_analysis(df,a[0],a[1],"en")
    if k=="shading_orientation":
        from epw_climate_analyzer.shading_findings import orientation_shading_result
        from epw_climate_analyzer.p6_report_structure import temperature_thresholds
        lo,hi=temperature_thresholds(context)
        f,note,_=orientation_shading_result(df,geometry=cat.GEOMETRY,cold_c=lo,hot_c=hi,locale="en")
        return f,note
    if k=="ridgeline":
        from epw_climate_analyzer.ridgeline import ridgeline_figure
        return ridgeline_figure(df,c,d.unit,cat.LABELS[c],grouping=a[0],bins=40,quantiles=True,wet_only=a[1]=="wet")
    if k=="threshold_sensitivity":
        from epw_climate_analyzer.threshold_sensitivity import SPECS,figure
        spec=SPECS[a[0]]
        return figure(df,a[0],np.linspace(*spec.x_range,21),np.linspace(*spec.y_range,21),percentage=False)
    if k=="shading_geometry_sensitivity":
        from epw_climate_analyzer.threshold_sensitivity import shading_geometry_figure
        return shading_geometry_figure(df,np.linspace(0,2,11),np.linspace(0,2,11),geometry=cat.GEOMETRY,quantity="remaining")
    if k=="cumulative_resource":
        from epw_climate_analyzer.cumulative_resources import extensive_profile
        return extensive_profile(df,c)
    if k=="cumulative_degree":
        from epw_climate_analyzer.cumulative_resources import degree_profile
        return degree_profile(df,heating_indoor_c=20.,heating_limit_c=12.,cooling_indoor_c=26.,cooling_limit_c=26.)
    if k=="cumulative_nv":
        from epw_climate_analyzer.cumulative_resources import ventilation_profile
        return ventilation_profile(df)
    if k=="climate_anomaly":
        from epw_climate_analyzer.climate_anomalies import figure
        f,note,_=figure(df,df,c,a[0],a[1],a[2],year=a[3])
        return f,note
    from epw_climate_analyzer import directional_climate as wind
    if k in ("wind_mean","wind_classes","wind_panel","wind_rain"):
        if k=="wind_panel":
            from epw_climate_analyzer.wind_findings import wind_figure_interpretation
            direction,radial,colour=a
            f,_=wind.monthly_wind_rose_panel(df,speed=c,direction=direction,
                colour=colour,radial=radial,style="Class distribution")
            return f,wind_figure_interpretation(df,f,"wind_panel",column=c)+"\n\n"+wind.MONTHLY_WIND_ROSE_NOTE
        if k=="wind_rain":
            table=wind.directional_table(df,radial="Wind-driven rain exposure",colour="Wind-driven rain exposure")
            return wind.directional_figure(table,"Wind-driven rain exposure","Wind-driven rain exposure","Website"),wind.directional_interpretation(table,"Wind-driven rain exposure","Wind-driven rain exposure")
        direction,month,radial,colour=a
        from epw_climate_analyzer.wind_rose_selection import select_wind_rose_period
        data=select_wind_rose_period(df,month=month or None)
        if k=="wind_classes":
            table=wind.directional_class_table(data,speed=c,direction=direction,quantity=colour,radial=radial)
            return wind.directional_class_figure(table,"Website"),wind.class_interpretation(table)
        table=wind.directional_table(data,speed=c,direction=direction,radial=radial,colour=colour)
        return wind.directional_figure(table,radial,colour,"Website"),wind.directional_interpretation(table,radial,colour)
    if k=="psychrometric":
        from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
        chart,mode=a
        p=float(context.get("guide pressure Pa",df["atmospheric_station_pressure_pa"].median()))
        f=ch.psychrometric_chart(df,chart_type=chart,pressure_pa=p,data_mode=mode)
        return f,humidity_figure_interpretation(df,f,k,title=f"Psychrometric · {chart} · {mode}")
    if k in ("facade","tilt","sky_patches","sunpath_view","monthly_radiation"):
        from epw_climate_analyzer.solar_findings import solar_figure_interpretation,facade_figure_interpretation
        if k=="facade":
            from epw_climate_analyzer.facade_orientation import orientation_period_components,orientation_components_chart
            table,flat=orientation_period_components(df,tilt_deg=90.)
            f=orientation_components_chart(table,flat,tilt_deg=90.,style=a[0],selected=())
            return f,facade_figure_interpretation(f,tilt_deg=90.)
        if k=="tilt":
            from epw_climate_analyzer.solar import orientation_tilt_matrix
            from epw_climate_analyzer.surface_radiation_views import orientation_curves
            matrix=orientation_tilt_matrix(df)
            f=ch.matrix_heatmap(matrix,"Website","Azimuth [deg]","Tilt [deg]","kWh/m²") if a[0]=="Heat map" else orientation_curves(matrix)
        elif k=="sky_patches":
            from epw_climate_analyzer.sky_distribution import cumulative_sky
            from epw_climate_analyzer.solar_analysis_views import sky_analysis
            quantity,mf,style,model=a
            table=cumulative_sky(df,mf=mf,quantity=quantity,model=model)
            return sky_analysis(table,quantity,style,model,locale="en")
        elif k=="sunpath_view":
            from epw_climate_analyzer.sun_path_views import classic_sun_path,technical_sun_path,sun_path_3d
            from epw_climate_analyzer.solar_shading import thermal_overlay
            style,colour=a
            thermal=colour in ("Outdoor temperature","Solar benefit / risk")
            if style=="2D":f=classic_sun_path(df,radiation_field=None if thermal or colour=="None" else colour)
            elif style=="Technical":f=technical_sun_path(df)
            else:f=sun_path_3d(df)
            if thermal:thermal_overlay(f,df,colour,cold=18.,warm=26.,technical=style=="Technical")
        else:
            from epw_climate_analyzer.monthly_radiation import available_source_quantities,monthly_source_irradiation,monthly_radiation_chart,monthly_rose_years,monthly_rose_table
            table=monthly_source_irradiation(df,available_source_quantities(df))
            if a[0]=="Monthly rose":
                years=monthly_rose_years(table)
                table=monthly_rose_table(table,year=years[-1] if years else None)
            f=monthly_radiation_chart(table,style=a[0])
        return f,solar_figure_interpretation(df,f,k,column=c,args=a)
    if k in ("daylight","sunshine","sky_conditions"):
        from epw_climate_analyzer.sky_findings import sky_figure_interpretation
        if k=="daylight":
            from epw_climate_analyzer.sky_analysis_views import daylight_analysis
            return daylight_analysis(df,float(context["latitude"]),a[0] if a else "Sunrise–sunset envelope","en")
        elif k=="sunshine":f=ex.sunshine_hour_heatmap(df);mode="sunshine_heatmap"
        else:
            table=ex.sky_distribution(df,c)
            table.columns=["Clear","Intermediate","Overcast"]
            f=ex.occurrence_figure(table,"","Hours");mode=k
        return f,sky_figure_interpretation(df,f,mode,column=c,latitude=context.get("latitude"))
    if k=="shading_mask":
        from epw_climate_analyzer.shading_sketch import window_shading_sketch
        from epw_climate_analyzer.shading_findings import shading_mask_interpretation
        return window_shading_sketch(**cat.GEOMETRY),shading_mask_interpretation(cat.GEOMETRY)
    if k in ("shading_calendar","shading_profiles","shading_temporal","shading_irradiation"):
        from epw_climate_analyzer.shading_findings import (
            shading_temporal_interpretation,shading_monthly_interpretation,shading_ledger_interpretation)
        from epw_climate_analyzer.solar_shading import TOTAL_DEVICE,shading_ledger,monthly_shading_figure
        from epw_climate_analyzer.shading_calendar import shading_frame,shading_calendar,monthly_shading_profiles,DEFAULT_THRESHOLD
        from epw_climate_analyzer.shading_temporal import temporal_shading_tables,shading_monthly_rose
        if k=="shading_irradiation":
            ledger=shading_ledger(df,**cat.GEOMETRY)
            cols=["Unshaded total","Shaded total (direct-only)","Intercepted direct"]
            table=pd.DataFrame({key:period_total_series(ledger[key],df,"Monthly")/1000 for key in cols})
            f=monthly_shading_figure(table,display_period_labels(table.index,"Monthly",time_basis(df)))
            return f,shading_ledger_interpretation(ledger,df,geometry=cat.GEOMETRY)
        metric=a[0]
        if k=="shading_temporal":
            _,style,year,device=a
            if style!="Monthly rose":raise UnmatchedRoute("Different shading heatmap representation")
            selected=df.loc[df.index.year==year]
            monthly,_=temporal_shading_tables(selected,geometry=cat.GEOMETRY,metric=metric)
            return shading_monthly_rose(monthly,metric),shading_monthly_interpretation(monthly,metric,year=year)
        device=a[4] if k=="shading_calendar" else TOTAL_DEVICE
        frame=shading_frame(df,geometry=cat.GEOMETRY,metric=metric,device=device,threshold=DEFAULT_THRESHOLD)
        if k=="shading_calendar":
            f=shading_calendar(frame,metric,a[1],a[2],a[3],title="Website",threshold=DEFAULT_THRESHOLD)
        else:
            from epw_climate_analyzer.shading_calendar import profiles_result
            f,note,_=profiles_result(frame,metric,sorted(set(df.index.month)),device=device,threshold=DEFAULT_THRESHOLD,locale="en")
            return f,note
        return f,shading_temporal_interpretation(frame,metric,device=device,threshold=DEFAULT_THRESHOLD)
    if k in ("temp_events","persistence","wetdry"):
        from epw_climate_analyzer.p4_ui import event_interpretation,event_timeline_figure
        extra=""
        if k=="temp_events":
            statistic,above,style=a
            threshold=30. if above else 0.
            daily,events=p4.temperature_events(df,threshold=threshold,above=above,minimum=3,stat=statistic)
            series=daily[statistic];unit="days";step=None
        elif k=="persistence":
            threshold,above,style=a
            series=p4.valid_values(df,c,True);step=p4.cadence(df);unit="hours"
            events=p4.events(series,threshold=threshold,above=above,minimum=3.,step=step)
            if d.chapter==cat.HUM:
                from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
                extra=humidity_figure_interpretation(df,None,"persistence",column=c,args=(threshold,above,""))
            else:
                from epw_climate_analyzer.wind_findings import wind_figure_interpretation
                extra=wind_figure_interpretation(df,None,"persistence",column=c,args=(threshold,above))
        else:
            wet,style=a
            threshold=1.;above=wet;unit="days";step=None
            daily,w,dry=p4.wet_dry_events(df,threshold=threshold,minimum=1)
            series=daily["sum"];events=w if wet else dry
            from epw_climate_analyzer.precipitation_findings import wet_dry_interpretation
            extra=wet_dry_interpretation(df,wet=wet,threshold=threshold,minimum=1)
        from epw_climate_analyzer.relationship_findings import LABELS as RELATIONSHIP_LABELS
        quantity=f"Daily { {'max':'maximum','mean':'mean','min':'minimum'}[statistic]} temperature [°C]" if k=="temp_events" else "Daily precipitation [mm]" if k=="wetdry" else RELATIONSHIP_LABELS.get(c,f"{cat.LABELS.get(c,c)} [{d.unit}]")
        if style=="timeline":
            f=event_timeline_figure(events,series,unit=unit,threshold=threshold,above=above,quantity=quantity,step=step)
        elif style=="intensity":
            from epw_climate_analyzer.event_severity import bubble_figure,bubble_note
            f=bubble_figure(events,unit=unit,threshold=threshold,above=above,quantity=quantity)
            extra=(extra+" "+bubble_note(events,unit=unit,above=above,quantity=quantity)).strip()
        else:
            counts=events.duration.value_counts().sort_index()
            f=go.Figure(go.Bar(x=counts.index,y=counts,name="Number of events",marker_color=event_color(quantity,above)))
        return f,event_interpretation(events,unit=unit,extra_note=extra)
    if k=="climate_summary":
        table=ex.climate_summary_table(df)
        if table.empty:raise UnmatchedRoute("No complete paired month")
        return ex.climate_summary_figure(table,a[0]),ex.climate_summary_interpretation(table,a[0])
    if k=="rolling":
        from epw_climate_analyzer.precipitation_findings import rolling_interpretation
        s=p4.rolling_windows(df,c,a[0],total=True,nonnegative=True)
        return go.Figure(go.Scatter(x=s.index,y=s,mode="lines",connectgaps=False,line_color=metric_color(c))),rolling_interpretation(df,a[0])
    if k=="freeze_days":
        from epw_climate_analyzer.precipitation_findings import freeze_interpretation
        table=p4.freeze_thaw_days(df,1.).resample("MS").sum(min_count=1)
        f=go.Figure()
        for key in table:f.add_bar(x=table.index,y=table[key],name=key,marker_color=semantic_color_from_text(key))
        return f,freeze_interpretation(df,wet_threshold=1.)
    if k=="moisture":
        from epw_climate_analyzer.humidity_findings import humidity_figure_interpretation
        table=p3.monthly_totals(df,p3.moisture_loads(df,airflow=1000.,target=9.))
        f=go.Figure()
        for key in table:f.add_bar(x=table.index,y=table[key],name=key,marker_color=semantic_color_from_text(key))
        return f,humidity_figure_interpretation(df,None,"moisture",airflow_m3_h=1000.,target_g_kg=9.)
    if k=="vent_load":
        from epw_climate_analyzer.hvac_findings import conditioning_monthly_figure
        from epw_climate_analyzer.i18n.hvac import conditioning_display
        params=dict(airflow=1000.,heat=20.,cool=26.,w_low=4.,w_high=9.)
        q=p3.ventilation_loads(df,**params)
        return conditioning_display(conditioning_monthly_figure(df,q,grouped=True),df,q,"en",**params)
    if k=="economizer_stages":
        from epw_climate_analyzer.hvac_findings import economizer_stages,economizer_stages_figure,economizer_interpretation
        return economizer_stages_figure(economizer_stages(df,h_return=50.)),economizer_interpretation(df,h_return=50.)
    if k=="critical_windows":
        from epw_climate_analyzer.hvac_findings import design_window_result
        f,note,table=design_window_result(df,c,hours=a[1] if len(a)>1 else 72,upper=a[0],locale="en")
        if f is None:raise UnmatchedRoute(note)
        return f,note
    raise UnmatchedRoute("No independently reproduced matching website controls for "+k)


def standard_live(entry,df,context):
    ident,chapter,title,c,u,k=entry
    if k in ("sunpath","shading_sunpath","degree","utci","utci_shading","illumination","nv","night","shade","snow_hours","hvac_design_hot","hvac_design_cold","total"):
        from r28_live_route_capture import capture_standard
        return capture_standard(entry,df,context)
    if k=="climograph":
        table=ex.climate_summary_table(df)
        if table.empty:raise UnmatchedRoute("No complete paired month")
        return ex.climate_summary_figure(table,"Walter–Lieth diagram"),ex.climate_summary_interpretation(table,"Walter–Lieth diagram")
    if k in ("rain_days","wind_orientation","shading_orientation","facade_temperature","relative_sunshine"):
        if k=="rain_days":
            from epw_climate_analyzer.precipitation_findings import rain_day_classes,rain_day_classes_figure,rainfall_summary
            return rain_day_classes_figure(rain_day_classes(df)),rainfall_summary(df)
        if k=="wind_orientation":
            from epw_climate_analyzer.wind_findings import wind_opportunity,wind_opportunity_figure,wind_design_interpretation
            table,sectors=wind_opportunity(df,min_speed_m_s=.5)
            return wind_opportunity_figure(table,sectors),wind_design_interpretation(df,min_speed_m_s=.5)
        from epw_climate_analyzer.p6_report_structure import temperature_thresholds
        args=temperature_thresholds(context) if k=="facade_temperature" else ()
        return atlas_live(cat.Diagram(ident,chapter,title,k,c,u,args),df,context)
    mappings={
        "psychrometric":("psychrometric",("T-d","Climate zone")),
        "facade":("facade",("Bar chart",)),
        "windrose":("wind_classes",(cat.WD,0,"Percentage","Wind speed")),
        "wind_panel":("wind_panel",(cat.WD,"Percentage","Wind speed")),
        "wind_rain":("wind_rain",()),
        "daylight":("daylight",()),
        "sky_conditions":("sky_conditions",()),
        "shading_ledger":("shading_irradiation",()),
        "hvac_energy":("vent_load",()),
        "hvac_economizer":("economizer_stages",()),
        "hvac_critical":("critical_windows",(True,)),
    }
    if k in mappings:
        kind,args=mappings[k]
        return atlas_live(cat.Diagram(ident,chapter,title,kind,c,u,args),df,context)
    raise UnmatchedRoute("No independently reproduced matching website controls for "+k)

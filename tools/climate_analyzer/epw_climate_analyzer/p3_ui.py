"""P3 panels using the existing render_plot presentation/export boundary."""
from __future__ import annotations
from time import perf_counter
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from . import p3_comfort as p
from .aggregations import native_interval_hours
from .temporal_filtering import available_years,filter_year
from .chart_theme import semantic_color_from_text

def _monthly(df,ledger,title,unit,render,note,*,display_columns=None):
    table=p.monthly_totals(df,ledger)
    fig=go.Figure()
    for c in table:fig.add_bar(x=table.index,y=table[c],name=c,marker_color=semantic_color_from_text(c))
    fig.update_layout(template="plotly_white",title=title,barmode="stack",yaxis_title=unit)
    render(fig,note)
    st.dataframe(table if display_columns is None else table.rename(columns=display_columns),use_container_width=True)

def duration_ledger_figure(df,series,title,unit):
    fig=go.Figure();dt=native_interval_hours(df)
    for c in series:
        y=np.sort(series[c].dropna().to_numpy())[::-1]
        if len(y):fig.add_scatter(x=np.arange(1,len(y)+1)*dt,y=y,mode="lines",name=c,line_color=semantic_color_from_text(c))
    fig.update_layout(template="plotly_white",title=title,xaxis_title="Ranked duration [h]",yaxis_title=unit)
    return fig


def _duration(df,series,title,unit,render,note):
    render(duration_ledger_figure(df,series,title,unit),note)

def _utci_performance_diagnostics(timing,visualization_s,csv_s=0.,setup_s=0.):
    from .i18n import get_locale
    from .i18n.utci import msg
    locale=get_locale(st.session_state)
    with st.expander(msg("diagnostics",locale),expanded=False):
        st.caption(msg("cache_hit",locale) if timing["cache_hit"] else msg("calculated",locale))
        st.write({
            msg("setup",locale):round(setup_s,4),
            msg("fingerprint",locale):round(timing["fingerprint_s"],4),
            msg("import",locale):round(timing["import_s"],4),
            msg("calculation",locale):round(timing["calculation_s"],4),
            msg("rendering",locale):round(visualization_s,4),
            msg("csv_time",locale):round(csv_s,4),
            msg("retained",locale):round(timing["retained_bytes"]/1024**2,3),
        })
        st.caption(msg("diag_note",locale))

def outdoor_comfort(df,render):
    from . import utci_perf as perf
    from .i18n import get_locale
    from .i18n.utci import msg,shown,display,sensitivity_display,coverage_caption
    locale=get_locale(st.session_state)
    def show(v):return shown(v,locale)
    def emit(fig,view,exposure=None):render(*display(fig,df,values,view,locale,exposure=exposure))
    started=perf_counter()
    st.header(msg("heading",locale))
    if df.empty:
        st.info(msg("required",locale));return
    years=available_years(df)
    if len(years)>1:
        choices=[*years,"All selected years"]
        year=st.selectbox(show("Analysis year"),choices,index=len(years)-1,key="p3_otc_year",format_func=show)
        if year!="All selected years":df=filter_year(df,year)
    if not p.complete(df,p.T,p.RH,p.V):
        st.info(msg("required",locale));return
    options=["Uniform radiant offset"]
    if p.complete(df,p.T,p.RH,p.V,p.GHI,p.DHI,p.DNI,p.LW,p.ZEN):options.append("Open-sky screening")
    if st.session_state.get("p3_otc_model") not in options:
        st.session_state["p3_otc_model"]=options[-1]
    mode=st.selectbox(show("Radiation model"),options,key="p3_otc_model",format_func=show)
    st.caption(
        msg("definition",locale)
    )
    wind=st.number_input(show("Wind conversion factor to 10 m"),.1,10.,1.,.1,key="p3_otc_wind")
    st.caption(msg("wind_note",locale))
    kw={}
    if mode==options[0]:
        kw["offset"]=st.number_input(show("Mean radiant temperature minus air temperature [K]"),-30.,70.,0.,1.,key="p3_otc_offset")
        st.caption(msg("offset_note",locale))
    else:
        cols=st.columns(3)
        kw["albedo"]=cols[0].number_input(show("Ground reflectance"),0.,1.,.2,.05,key="p3_otc_albedo")
        kw["projected_factor"]=cols[1].number_input(show("Beam projected-area factor"),0.,1.,.25,.01,key="p3_otc_fp")
        kw["ground_delta"]=cols[2].number_input(show("Ground minus air temperature [K]"),-50.,70.,0.,1.,key="p3_otc_ground")
        st.caption(
            msg("radiation_note",locale)
        )
    choices=["UTCI heat map","Monthly thermal-stress distribution","UTCI duration curve"]+(["Sun versus shade"] if mode=="Open-sky screening" else [])+["Sensitivity analysis"]
    if st.session_state.get("p3_otc_chart") not in choices:
        st.session_state["p3_otc_chart"]=choices[0]
    chart=st.selectbox(show("Analysis type"),choices,key="p3_otc_chart",format_func=show)
    from .utci_presentation import stress_heatmap,add_stress_bands,duration_figure,STRESS_NOTE
    from .utci_findings import (
        utci_view_interpretation,utci_sensitivity_inputs,utci_sensitivity_interpretation,
        paired_monthly_figure,paired_delta_figure,paired_threshold_figure,mrt_monthly_figure,
    )
    note="UTCI equivalent temperature evaluated for the selected weather and radiation scenario. Duration uses physical observation hours."
    if chart=="Sensitivity analysis":
        c=st.columns(3)
        t=c[0].number_input(show("Reference air temperature [°C]"),-50.,50.,30.,key="p3_sens_t")
        rh=c[1].number_input(show("Reference relative humidity [%]"),0.,100.,50.,key="p3_sens_rh")
        v=c[2].number_input(show("Reference 10 m wind [m/s]"),.5,17.,1.,key="p3_sens_v")
        axis=st.selectbox(show("Sensitivity axes"),["Air temperature × radiant offset","Wind speed × radiant offset","Air temperature × wind speed"],key="p3_sens_axis",format_func=show)
        delta=0.
        if axis=="Air temperature × wind speed":
            delta=st.number_input(show("Reference radiant offset [K]"),-30.,70.,0.,key="p3_sens_delta")
        x,y,args,xl,yl=utci_sensitivity_inputs(axis,temperature=t,rh=rh,wind=v,offset=delta)
        setup_s=perf_counter()-started
        try:z,timing=perf.cached_sensitivity(st.session_state,*args)
        except ImportError as exc:st.error(msg("dependency",locale)+" "+str(exc));return
        draw=perf_counter()
        fig=stress_heatmap(x,y,z,title="Controlled UTCI sensitivity",x_label=xl,y_label=yl)
        render(*sensitivity_display(fig,axis,locale,temperature=t,rh=rh,wind=v,offset=delta))
        _utci_performance_diagnostics(timing,perf_counter()-draw,setup_s=setup_s)
        return
    setup_s=perf_counter()-started
    try:values,tr,physical_key,timing=perf.cached_physical(st.session_state,df,model=mode,wind_factor=wind,**kw)
    except ImportError as exc:st.error(msg("dependency",locale)+" "+str(exc));return
    draw=perf_counter()
    st.caption(coverage_caption(df,values,locale))
    if not values.notna().any().any():
        st.info(msg("empty",locale))
        _utci_performance_diagnostics(timing,perf_counter()-draw,setup_s=setup_s)
        return
    if chart=="UTCI duration curve":
        scenarios=list(values)
        if len(scenarios)>1:
            selection=st.selectbox(show("Exposure"),["All exposures",*scenarios],key="p3_otc_duration_exposure",format_func=show)
            if selection!="All exposures":scenarios=[selection]
        render(*display(duration_figure(values[scenarios],native_interval_hours(df),"UTCI duration curve"),df,values[scenarios],"duration",locale))
    elif chart=="Sun versus shade":
        common=values.dropna(subset=["Open sun","Direct-beam shade"])
        if common.empty:
            st.info(msg("no_pair",locale))
            return
        comparison=st.selectbox(
            show("Comparison view"),
            ["Monthly mean UTCI","Monthly UTCI reduction","Heat-stress exposure",
             "Duration curves","Mean radiant temperature"],
            key="p3_otc_pair_view",format_func=show,
        )
        if comparison=="Monthly mean UTCI":
            fig=paired_monthly_figure(df,common)
            emit(add_stress_bands(fig,common.resample("MS").mean()),"utci_pair")
        elif comparison=="Monthly UTCI reduction":
            emit(paired_delta_figure(df,common),"utci_pair_delta")
        elif comparison=="Heat-stress exposure":
            emit(paired_threshold_figure(df,common),"utci_pair_stress")
        elif comparison=="Duration curves":
            emit(duration_figure(common,native_interval_hours(df),"Paired exposure duration curves"),"utci_pair_duration")
        else:
            emit(mrt_monthly_figure(tr.where(values[["Open sun","Direct-beam shade"]].notna().all(axis=1))),"utci_pair_mrt")
    else:
        if st.session_state.get("p3_otc_exposure") not in values.columns:
            st.session_state["p3_otc_exposure"]=values.columns[0]
        scenario=st.selectbox(show("Exposure"),list(values),key="p3_otc_exposure",format_func=show)
        if chart=="UTCI heat map":
            grid=p.annual_hour_grid(df,values[scenario])
            fig=stress_heatmap(grid.columns,grid.index,grid,title="UTCI · "+scenario,x_label="Date",y_label="Hour of day")
            emit(fig,"heatmap",scenario)
        else:
            tab=p.utci_class_hours(df,values[scenario]);fig=go.Figure()
            for c,color in zip(p.CLASSES,p.COLORS):fig.add_bar(x=tab.index,y=tab[c],name=c,marker_color=color)
            fig.update_layout(template="plotly_white",title="Monthly thermal-stress duration",barmode="stack",yaxis_title="Hours")
            emit(fig,"stress",scenario)
    visualization_s=perf_counter()-draw
    data,csv_s=perf.cached_csv(st.session_state,physical_key,values,tr)
    if data is None and st.button(msg("prepare_csv",locale),key="p3_otc_prepare_csv"):
        data,csv_s=perf.cached_csv(st.session_state,physical_key,values,tr,prepare=True)
    if data is not None:
        st.download_button(msg("csv",locale),data,"outdoor_comfort.csv","text/csv",
                           key="p3_otc_csv",on_click="ignore")
        # Release only the export bytes, not the physical calculations.
        if st.session_state.get(perf.CSV_KEY) is not None:
            def release_csv():
                st.session_state.pop(perf.CSV_KEY,None)
            st.button(msg("release_csv",locale),key="p3_otc_release_csv",on_click=release_csv)
    _utci_performance_diagnostics(timing,visualization_s,csv_s,setup_s)

from .chart_theme import NV_SUITABILITY_COLORSCALE as NV_SUITABILITY_SCALE, NV_MISSING_COLOR

def nv_sensitivity_figure(df,mask,*,temperature_limits=None,wind_limits=None):
    z,h=p.suitability_grid(df,mask,axis=p.V)
    if z.empty:raise ValueError("No coincident observations for temperature and wind.")
    fig=go.Figure(go.Heatmap(x=z.columns,y=z.index,z=z,customdata=h,zmin=0,zmax=100,
        colorscale=NV_SUITABILITY_SCALE,colorbar=dict(title="Suitable [%]",tickvals=[0,25,50,75,100]),
        xgap=1,ygap=1,hoverongaps=False,
        hovertemplate="Temperature bin center: %{x:.1f} °C<br>Wind-speed bin center: %{y:.2f} m/s<br>Suitable: %{z:.1f}%<br>Observed: %{customdata:.1f} h<extra></extra>"))
    # Missing cells are visibly different from measured 0% suitability.
    fig.add_heatmap(x=z.columns,y=z.index,z=np.where(np.isfinite(z),np.nan,1.),
        colorscale=[[0,NV_MISSING_COLOR],[1,NV_MISSING_COLOR]],zmin=0,zmax=1,showscale=False,
        xgap=1,ygap=1,hoverongaps=False,hovertemplate="No coincident observations<extra></extra>")
    if temperature_limits is not None:
        for value in temperature_limits:
            fig.add_vline(x=value,line_dash="dash",line_color="#444444",line_width=1)
    if wind_limits is not None:
        for value in wind_limits:
            fig.add_hline(y=value,line_dash="dash",line_color="#444444",line_width=1)
    fig.update_layout(template="plotly_white",title="Temperature–wind ventilation suitability",
        xaxis_title="Outdoor temperature [°C]",yaxis_title="Wind speed [m/s]",height=520)
    observed=h.where(z.notna()).fillna(0.)
    valid=float(observed.to_numpy().sum())
    eligible=float((z.fillna(0.)*observed/100.).to_numpy().sum())
    note=f"Across {valid:,.1f} coincident temperature–wind observation hours, {eligible:,.1f} h ({100*eligible/valid:.1f}%) satisfy the active outdoor-air screen. "
    if eligible>0:
        suitable=(z.fillna(0.)*observed/100.).stack()
        wind,temp=suitable.idxmax()
        note+=f"The largest concentration of eligible time is at the {temp:g} °C and {wind:g} m/s bin centres ({suitable.max():,.1f} h). "
    note+="White = 0% suitability, dark green = 100%, gray = no coincident observations. Each 2 K × 0.5 m/s cell reports the share of observed valid hours satisfying the configured conditions. Dashed boundaries mark active limits. The distribution informs opening operation and façade ventilation design."
    return fig,note

def nv_sensitivity(df,mask,wind_available,render,*,temperature_limits=None,wind_limits=None):
    from .i18n import get_locale,tr
    from .i18n.nv import temperature_wind_display
    locale=get_locale(st.session_state)
    if not wind_available:
        st.info(tr("nv.audit.wind_unavailable",locale=locale));return
    try:
        fig,note=nv_sensitivity_figure(df,mask,temperature_limits=temperature_limits,wind_limits=wind_limits)
        render(fig,note) if locale=="en" else render(*temperature_wind_display(fig,locale))
    except ValueError as exc:st.warning(str(exc))


def persistence_panel(df,mask,render,*,night=False):
    from .i18n import get_locale
    from .i18n.nv import msg, persistence_display, persistence_table
    locale=get_locale(st.session_state)
    table=p.persistence(df,mask,night=night)
    unit="nights" if night else "days"
    label="Night" if night else "Day"
    threshold=st.number_input(msg("persist_threshold",locale),min_value=.5,
        max_value=9. if night else 24.,value=2.,step=.5,key="p3_persistence_threshold_"+unit)
    counts=p.persistence_monthly(table,threshold)
    valid=int(counts["Observed days"].sum())
    meets=int(counts["Meets minimum"].sum())
    if not valid:
        st.info(msg("persist_empty",locale));return
    if locale=="en":st.caption(f"{meets} of {valid} observed {unit} ({100*meets/valid:.1f}%) provide at least {threshold:g} consecutive suitable hours.")
    from .p3_persistence_chart import persistence_figure
    fig=persistence_figure(counts,f"{label} availability · at least {threshold:g} uninterrupted hours",night=night)
    if locale=="en":render(fig,persistence_interpretation(threshold,night=night,counts=counts))
    else:render(*persistence_display(fig,counts,threshold,night,locale))

    with st.expander(msg("persist_details",locale)):
        st.dataframe(persistence_table(table,locale),use_container_width=True)
        st.download_button(msg("persist_csv",locale),table.to_csv().encode("utf-8"),
                           "continuous_ventilation_"+unit+".csv","text/csv",key="p3_persistence_csv_"+unit)

def ventilation_load_panel(df,render):
    from .i18n import get_locale
    from .i18n.hvac import msg,shown,conditioning_display,table_display
    locale=get_locale(st.session_state)
    def show(v):return shown(v,locale)
    from .hvac_findings import (
        conditioning_interpretation,conditioning_summary,conditioning_monthly_figure,
    )
    if not p.complete(df,p.T,p.W,p.SV):
        st.info(msg("required",locale))
        return
    c=st.columns(3)
    flow=c[0].number_input(show("Outdoor airflow [m³/h]"),0.,1000000.,1000.,100.,key="p3_hvac_flow")
    heat=c[1].number_input(show("Heating target [°C]"),value=20.,step=.5,key="p3_hvac_heat")
    cool=c[2].number_input(show("Cooling target [°C]"),value=26.,step=.5,key="p3_hvac_cool")
    c=st.columns(2)
    # Shared documented reference inputs for the archived complete atlas.
    lo=c[0].number_input(show("Minimum humidity ratio [g/kg]"),min_value=0.,value=4.,step=.5,key="p3_hvac_lo")
    hi=c[1].number_input(show("Maximum humidity ratio [g/kg]"),min_value=0.,value=9.,step=.5,key="p3_hvac_hi")
    try:
        q=p.ventilation_loads(df,airflow=flow,heat=heat,cool=cool,w_low=lo,w_high=hi)
    except ValueError as exc:
        st.warning(msg("invalid",locale))
        return
    params=dict(airflow=flow,heat=heat,cool=cool,w_low=lo,w_high=hi)
    st.caption(msg("method",locale))
    st.caption(msg("boundary",locale))
    chart=st.selectbox(
        show("Chart type"),["Monthly grouped energies","Monthly stacked contributions",
                      "Load duration curves"],key="p3_hvac_chart",format_func=show,
    )
    if chart=="Load duration curves":
        f=duration_ledger_figure(df,q/native_interval_hours(df),"Outdoor-air load duration","kW")
        render(*conditioning_display(f,df,q,locale,duration=True,**params))
    else:
        grouped=chart=="Monthly grouped energies"
        fig=conditioning_monthly_figure(
            df,q,grouped=grouped,title="Monthly outdoor-air sensible and latent energy",
        )
        render(*conditioning_display(fig,df,q,locale,**params))
        st.dataframe(table_display(p.monthly_totals(df,q),locale),use_container_width=True)
    with st.expander(msg("summary",locale),expanded=False):
        st.dataframe(
            table_display(conditioning_summary(df,q).rename("Value").to_frame(),locale),
            use_container_width=True,
        )


def adaptive_panel(df,render):
    from .p3_adaptive_chart import adaptive_source_table,adaptive_result,ADAPTIVE_MODES,RESEARCH_MODE
    from .i18n import get_locale
    from .i18n.adaptive import msg,shown
    locale=get_locale(st.session_state)
    model=st.selectbox(msg("model",locale),ADAPTIVE_MODES,key="p3_adaptive_model",format_func=lambda v:shown(v,locale))
    st.caption(msg("method",locale))
    st.caption(msg("scope",locale))
    table=adaptive_source_table(df)
    fig,note=adaptive_result(table,extrapolate=model==RESEARCH_MODE,locale=locale)
    if fig is None:st.info(note);return
    render(fig,note)


def condensation_panel(df,render):
    from .i18n import get_locale,tr
    from .i18n.humidity import humidity_option,moisture_display,append_title_details
    locale=get_locale(st.session_state)
    def msg(key):return tr(key,locale=locale)
    surface=st.number_input(msg("humidity.cond.surface"),value=12.,step=.5,key="p3_cond_surface")
    margin=p.condensation_margin(df,surface)
    if not margin.notna().any():st.info(msg("humidity.cond.empty"));return
    chart=st.selectbox(msg("explorer.chart_type"),["Monthly exposure hours","Dew-point margin duration"],key="p3_cond_chart",format_func=lambda v:humidity_option(v,locale))
    from .humidity_findings import humidity_figure_interpretation
    note=humidity_figure_interpretation(df,None,"condensation",surface_c=surface,locale=locale)
    def capture(fig,text):
        f=moisture_display(fig,locale,"humidity.analysis.condensation" if chart=="Monthly exposure hours" else "humidity.cond.margin_title")
        append_title_details(f,f" · {surface:g} °C")
        if chart!="Monthly exposure hours":
            f.update_yaxes(title_text=msg("humidity.cond.margin")+" [K]")
            f.add_hline(y=0,line_dash="dash",line_color="#555555")
        render(f,text)
    if chart=="Monthly exposure hours":_monthly(df,pd.DataFrame({"At or below dew point":margin.le(0).astype(float).where(margin.notna())*native_interval_hours(df)}),"Condensation potential","Hours",capture,note,display_columns={"At or below dew point":msg("humidity.cond.at_dew")+" [h]"})
    else:_duration(df,pd.DataFrame({"Surface minus dew point":margin}),"Surface-temperature margin","K",capture,note)
    # Persistence is only meaningful on native daily or finer coordinates.
    if native_interval_hours(df)<=24:
        from .p4_extremes import surface_saturation_events
        from .p4_ui import _show_table
        labels={
            "en":("Surface saturation events","Start","End","Duration [h]","Samples","Minimum [°C]","Maximum [°C]","Mean [°C]","Peak [°C]","Severity [K·h]"),
            "de":("Oberflächensättigungsereignisse","Beginn","Ende","Dauer [h]","Messwerte","Minimum [°C]","Maximum [°C]","Mittelwert [°C]","Spitzenwert [°C]","Schweregrad [K·h]"),
            "es":("Eventos de saturación superficial","Inicio","Fin","Duración [h]","Muestras","Mínimo [°C]","Máximo [°C]","Media [°C]","Pico [°C]","Severidad [K·h]"),
            "ru":("События насыщения у поверхности","Начало","Конец","Длительность [ч]","Отсчёты","Минимум [°C]","Максимум [°C]","Среднее [°C]","Пик [°C]","Интегральное превышение [К·ч]"),
        }[locale]
        try:
            events=surface_saturation_events(df,surface,minimum=native_interval_hours(df))
        except ValueError:
            return
        st.caption(labels[0])
        _show_table(events,"surface_saturation",locale=locale,display=events.rename(columns=dict(zip(events.columns,labels[1:]))))


def moisture_panel(df,render):
    from .i18n import get_locale,tr
    from .i18n.humidity import humidity_option,moisture_display,append_title_details
    locale=get_locale(st.session_state)
    def msg(key):return tr(key,locale=locale)
    flow=st.number_input(msg("humidity.load.flow"),0.,1000000.,1000.,100.,key="p3_moist_flow")
    target=st.number_input(msg("humidity.load.target"),0.,40.,9.,.5,key="p3_moist_target")
    q=p.moisture_loads(df,airflow=flow,target=target)
    if not q.notna().any().any():st.info(msg("humidity.load.empty"));return
    from .humidity_findings import humidity_figure_interpretation
    note=humidity_figure_interpretation(
        df,None,"moisture",airflow_m3_h=flow,target_g_kg=target,locale=locale)
    chart=st.selectbox(tr("common.representation",locale=locale),["Monthly water mass","Moisture-load duration"],key="p3_moist_chart",format_func=lambda v:humidity_option(v,locale))
    def capture(fig,text):
        f=moisture_display(fig,locale,"humidity.load.title" if chart=="Monthly water mass" else "humidity.load.duration_title")
        append_title_details(f,f" · {flow:g} m³/h · {target:g} g/kg dry air")
        render(f,text+(" "+msg("humidity.load.independent_duration") if chart=="Moisture-load duration" else ""))
    if chart=="Monthly water mass":
        _monthly(df,q,"Outdoor-air moisture load","kg water",capture,note,display_columns={c:msg("humidity.load."+("humidify" if c=="Humidification" else "dehumidify"))+" ["+msg("humidity.load.kg")+"]" for c in q})
    else:_duration(df,q/native_interval_hours(df),"Outdoor-air moisture-load duration","kg water/h",capture,note)

def illuminance_panel(df,render):
    columns={label:c for label,c in (("Global horizontal","global_horizontal_illuminance_lux"),("Diffuse horizontal","diffuse_horizontal_illuminance_lux"),("Direct normal","direct_normal_illuminance_lux")) if p.numeric(df,c).notna().any()}
    from .i18n import get_locale
    from .i18n.sky import label as sky_label,msg
    locale=get_locale(st.session_state)
    def shown(value):return sky_label(value,locale)
    if not columns:st.info(msg("empty",locale));return
    label=st.selectbox(shown("Illuminance quantity"),list(columns),key="p3_lux_quantity",format_func=shown)
    threshold=st.number_input(shown("Availability threshold [lux]"),0.,200000.,10000.,1000.,key="p3_lux_threshold")
    aggregation=st.selectbox(shown("Aggregation"),["Monthly","Weekly","Daily","Seasonal","Annual"],key="p3_lux_period",format_func=shown)
    view=st.selectbox(shown("Chart type"),["Availability hours","Availability percentage"],key="p3_lux_view",format_func=shown)
    from .sky_findings import illuminance_availability_figure
    render(*illuminance_availability_figure(df,columns[label],threshold_lux=threshold,
                aggregation=aggregation,percentage=view.endswith("percentage"),locale=locale))


def extensive_total_panel(df,render,*,columns):
    from .residual_findings import TOTAL_FIELDS,PERIODS,extensive_total_figure
    options={TOTAL_FIELDS[c][0]:c for c in columns if p.numeric(df,c).notna().any()}
    from .i18n import get_locale
    from .i18n.solar_final import label as solar_label,msg as solar_msg,error
    solar=set(columns)<= {"global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2"}
    from .i18n.sky import label as sky_label,msg as sky_msg
    sunshine=set(columns)=={"sunshine_duration_s"}
    from .i18n.precipitation import label as rain_label,msg as rain_msg
    rain=bool(columns) and set(columns)<={"liquid_precipitation_depth_mm","precipitation_duration_min"}
    locale=get_locale(st.session_state)
    def shown(value):
        # Shared controls use one locale; mixed quantity choices dispatch by field.
        from .i18n.explorer import option_label
        column=options.get(value)
        if column in ("global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2"):return solar_label(value,locale)
        if column=="sunshine_duration_s":return sky_label(value,locale)
        if column in ("liquid_precipitation_depth_mm","precipitation_duration_min"):return rain_label(value,locale)
        if value in ("Period totals","Cumulative annual profile"):return solar_label(value,locale)
        return option_label(value,locale)
    if not options:
        from .i18n.solar_explorer import ui_text
        st.info(ui_text("no_quantities",locale,"No valid observations for the selected accumulation."));return
    label=next(iter(options)) if len(options)==1 else st.selectbox(shown("Quantity"),list(options),key="extensive_total_quantity",format_func=shown)
    representation=st.radio(shown("Representation"),["Period totals","Cumulative annual profile"],horizontal=True,key="r221_extensive_representation",format_func=shown)
    try:
        if representation=="Cumulative annual profile":
            from .cumulative_resources import extensive_profile
            render(*extensive_profile(df,options[label],locale=locale))
        else:
            period=st.selectbox(shown("Aggregation"),list(PERIODS),key="extensive_total_period",format_func=shown)
            render(*extensive_total_figure(df,options[label],period,locale=locale))
    except ValueError as exc:
        from .i18n.solar_explorer import ui_text
        st.info(error(exc,locale) if solar else sky_msg("empty",locale) if sunshine and locale!="en" else rain_msg("empty",locale) if rain and locale!="en" else ui_text("unavailable",locale,str(exc)))


def reference_eligibility_panel(df,render,*,reference_df=None,names=("nv","night","shade")):
    from .residual_findings import eligibility_figure,PERIODS
    from .p6_dashboard import design_ledgers
    from .i18n import get_locale
    from .i18n.nv import ext,extended_label
    from .i18n.solar_final import msg as solar_msg
    locale=get_locale(st.session_state)
    def display(value):return solar_msg("protection",locale) if value=="Solar protection screening" else extended_label(value,locale)
    ledger,_=design_ledgers(df,reference_df=reference_df)
    labels={"nv":"Natural ventilation","night":"Night flushing","shade":"Solar protection screening"}
    options={labels[k]:k for k in names if labels[k] in ledger and ledger[labels[k]].notna().any()}
    if not options:st.info(ext("reference_empty",locale));return
    name=options[st.selectbox(display("Screen"),list(options),key="reference_screen_name",format_func=display)]
    view=st.selectbox(display("Chart type"),["Eligible hours by period","Eligibility heat map"],key="reference_screen_view",format_func=display)
    mode="total" if view=="Eligible hours by period" else "map"
    period=st.selectbox(display("Aggregation"),list(PERIODS) if mode=="total" else ["Day","Week","Month"],key="reference_screen_period",format_func=display)
    render(*eligibility_figure(df,name,period if mode=="total" else period.lower(),view=mode,ledger=ledger,locale=locale))


def temperature_threshold_panel(df,render):
    from .residual_findings import temperature_threshold_figure
    from .i18n import get_locale,tr
    from .i18n.temperature_specific import THRESHOLD_MODES,option
    from .i18n.temperature import period_label
    locale=get_locale(st.session_state)
    period=st.selectbox(tr("common.aggregation",locale=locale),["Monthly","Weekly","Daily","Seasonal"],key="temperature_threshold_period",format_func=lambda v:period_label(v,locale))
    mode=st.radio(tr("temperature.threshold.condition",locale=locale),list(THRESHOLD_MODES),key="temperature_threshold_mode",format_func=lambda v:option(v,THRESHOLD_MODES,locale))
    low=st.slider(tr("temperature.threshold.heat_input",locale=locale),-5.,25.,18.,.5,key="temperature_condition_heating") if mode in ("Below heating threshold","Heating and cooling thresholds") else 18.
    high=st.slider(tr("temperature.threshold.cool_input",locale=locale),15.,40.,26.,.5,key="temperature_condition_cooling") if mode in ("Above cooling threshold","Heating and cooling thresholds") else 26.
    try:render(*temperature_threshold_figure(df,period,low=low,high=high,mode=mode,locale=locale))
    except ValueError as exc:st.info(str(exc))


def snow_hours_panel(df,render):
    from .residual_findings import snow_hours_figure,PERIODS
    from .i18n import get_locale
    from .i18n.precipitation import label,msg
    locale=get_locale(st.session_state)
    period=st.selectbox(label("Aggregation",locale),list(PERIODS),key="snow_hours_period",format_func=lambda value:label(value,locale))
    try:render(*snow_hours_figure(df,period,locale=locale))
    except ValueError as exc:st.info(msg("empty",locale) if locale!="en" else str(exc))


def persistence_interpretation(threshold,*,night=False,counts=None):
    unit="nights" if night else "days"
    label="Night" if night else "Day"
    prefix=""
    if counts is not None:
        valid=float(counts["Observed days"].sum())
        meets=float(counts["Meets minimum"].sum())
        if valid:
            prefix=f"{meets:,.0f} of {valid:,.0f} observed {unit} ({100*meets/valid:.1f}%) provide at least {threshold:g} consecutive suitable hours. "
            monthly=counts["Meets minimum"].dropna()
            if not monthly.empty and monthly.max()>0:
                prefix+=f"The highest number of qualifying {unit} occurs in {pd.Timestamp(monthly.idxmax()):%B %Y} ({monthly.max():,.0f}). "
            prefix+="These durations guide the scheduling of sustained ventilation opportunities. "
    return prefix+f"A {label.lower()} qualifies when at least one continuous suitable period reaches {threshold:g} h. For example, suitable periods 08:00–10:00 and 14:00–16:00 provide four total hours but only two consecutive hours. Unknown, rejected or missing intervals break a run. Partial observed {unit} are counted from available records only; entirely unknown {unit} are excluded. The line reports the total observed day count, while the stacked bars resolve the qualifying and shorter-duration days."

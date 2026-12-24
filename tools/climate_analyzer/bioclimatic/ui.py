"""Production view of canonical hourly strategy fields."""
import math
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from .applicability import Hour
from .geometry import Parameters
from .registry import STRATEGIES, PARAMETERS
from .field_integration import ClassifiedClimate, field_matrix
from .probability_fields import contour_segments
from epw_climate_analyzer.i18n import tr

COLUMNS=("dry_bulb_temperature_c","humidity_ratio_g_kg","global_horizontal_radiation_wh_m2","direct_normal_radiation_wh_m2","wind_speed_m_s")

@st.cache_data(show_spinner=False)
def classify(rows,params,pressure,cyclic,selected):
    hours=tuple(Hour(t,w/1000,g,d,v) for t,w,g,d,v in rows)
    return ClassifiedClimate.build(hours,Parameters(**dict(params)),pressure,cyclic,selected=selected)

STRATEGY_COLORS = ("#0072B2","#E69F00","#009E73","#CC79A7","#D55E00","#56B4E9","#882255","#44AA99","#999933","#332288","#AA4499","#117733","#DDCC77","#661100","#4477AA","#EE6677")

def _add_strategy_layer(fig, strategy, name, representation, points, cells, xe, ye, metric, level, label, axes="T-d", pressure=101325., appearance="Outline + fill"):
    """Piecewise constant empirical superlevel regions; no unobserved cells."""
    from epw_climate_analyzer.charts import _sat_humidity_ratio_g_kg
    color=STRATEGY_COLORS[strategy-1]
    group=f"strategy_{strategy}"
    xx=[]; yy=[]; centers=[]; edges=set()
    def physical(x,y):
        t=x if axes=="T-d" else (x-2.501*y)/(1.006+.00186*y)
        return y>=0 and y<=_sat_humidity_ratio_g_kg(float(t),pressure)
    def xy(x,y):
        return (x,y) if axes=="T-d" else (y,x)
    for (i,j),cell in cells.items():
        if cell.probability is None or cell.probability<level:continue
        l,r=xe[i:i+2]; lo,hi=ye[j:j+2]
        # Conservative admission: subdivide boundary cells without extending support.
        for a,(u,v) in enumerate(zip(np.linspace(l,r,5)[:-1],np.linspace(l,r,5)[1:])):
            for b,(w,z) in enumerate(zip(np.linspace(lo,hi,5)[:-1],np.linspace(lo,hi,5)[1:])):
                corners=[(u,w),(v,w),(v,z),(u,z)]
                if not all(physical(x,y) for x,y in corners):continue
                # Cancel shared edges on the integer subdivision lattice.
                q=[(4*i+a,4*j+b),(4*i+a+1,4*j+b),(4*i+a+1,4*j+b+1),(4*i+a,4*j+b+1)]
                for p0,p1 in zip(q,q[1:]+q[:1]):
                    edge=tuple(sorted((p0,p1)))
                    if edge in edges:edges.remove(edge)
                    else:edges.add(edge)
                polygon=[xy(x,y) for x,y in corners+[corners[0]]]
                xx.extend([p[0] for p in polygon]+[None]); yy.extend([p[1] for p in polygon]+[None])
                cx,cy=xy((u+v)/2,(w+z)/2)
                centers.append((cell.applicable,cx,cy))
    rgb=tuple(int(color[i:i+2],16) for i in (1,3,5))
    marker_tooltip=name+"<extra></extra>"
    opacity={"Outline + fill":.08,"Outline only":0.,"Filled regions":.22}[appearance]
    fig.add_scatter(x=xx or [None],y=yy or [None],mode="lines",fill="toself",
        fillcolor=f"rgba({rgb[0]},{rgb[1]},{rgb[2]},{opacity})",line={"color":color,"width":0},
        name=name,legendgroup=group,showlegend=True,cliponaxis=True,
        hoveron="fills",hovertemplate=marker_tooltip,hoverlabel={"namelength":0})
    if edges and appearance!="Filled regions":
        bx=[];by=[]
        def lattice_point(p):
            return xy(float(np.interp(p[0],np.arange(len(xe))*4,xe)),float(np.interp(p[1],np.arange(len(ye))*4,ye)))
        for p0,p1 in sorted(edges):
            a,b=lattice_point(p0),lattice_point(p1)
            bx.extend([a[0],b[0],None]);by.extend([a[1],b[1],None])
        fig.add_scatter(x=bx,y=by,mode="lines",line={"color":color,"width":1.5},name=name,legendgroup=group,showlegend=False,hoverinfo="skip",meta="strategy_boundary")
    if centers:
        _,x,y=max(centers)
        fig.add_scatter(x=[x],y=[y],mode="markers+text",text=[str(strategy)],textposition="middle center",
            textfont={"color":color},marker={"size":22,"color":"white","line":{"color":color,"width":1}},
            name=name,legendgroup=group,showlegend=False,meta="strategy_marker",hovertemplate=marker_tooltip,hoverlabel={"namelength":0})

def _finish_field_view(fig, xe, ye, axes, pressure, overlay, msg):
    """Keep the viewport owned by the field, not by reference polygons."""
    fig.update_xaxes(range=[float(xe[0]), float(xe[-1])], autorange=False)
    fig.update_yaxes(range=[float(ye[0]), float(ye[-1])], autorange=False)
    if overlay:
        from epw_climate_analyzer.charts import _zone_path_for_chart
        for z in range(1,15):
            zx,zy=_zone_path_for_chart(z,axes,pressure)
            # Legacy i-d uses humidity on x and enthalpy on y;
            # strategy fields retain enthalpy on x and humidity on y.
            if axes=="i-d":
                zx,zy=zy,zx
            fig.add_scatter(x=zx,y=zy,mode="lines",name=f"{z}. "+msg(f"psych.zone.z{z}"),line={"width":1,"dash":"dash"},hoverinfo="skip",cliponaxis=True,legendgroup=f"reference_{z}",legend="legend2")

def _reference_display(p):
    value=float(p["reference_si"])
    unit=p["unit"]
    conversions={"°C":(lambda v:v*1.8+32,"°F"),"K":(lambda v:v*1.8,"°F Δ"),
        "W/m²":(lambda v:v/3.154590745,"Btu/(h·ft²)"),
        "m/s":(lambda v:v/0.44704,"mph"),"m":(lambda v:v/0.3048,"ft")}
    result=f"{value:.1f} {unit}"
    if unit in conversions:
        convert,imperial=conversions[unit]
        result+=f" ({convert(value):.1f} {imperial})"
    return result


# Presentation metadata only: equations describe selected kernel boundaries,
# not a complete independent reconstruction of the applicability model.
PARAMETER_GROUPS = (
    ((1,), ("low","high","rh","dew","wet"),
     r"T_{\min}\le T_{\rm db}\le T_{\max},\quad \varphi\le\varphi_{\max},\quad T_{\rm dp}\ge T_{\rm dp,min},\quad T_{\rm wb}\le T_{\rm wb,eff}", ""),
    ((2,), ("shade_radiation",), r"T_{\rm db}\ge T_{\min},\quad I_{\rm GHI}\ge I_{\rm shade}", ""),
    ((3,4), ("mass","flush","mass_reduction"),
     r"T_{\max,3}=T_{\max}+\Delta T_{\rm mass},\quad T_{\max,4}=T_{\max}+\Delta T_{\rm flush}",
     r"T_{\rm history}\le T_{\max}-\Delta T_{\rm red},\quad \underbrace{B>U}_{3},\quad \underbrace{2B>U}_{4}"),
    ((5,6), ("evap_eff",), r"T_{\max,6}=T_{\rm ref}+(T_{\rm ref}-T_{\max})\eta_{\rm evap}", ""),
    ((7,8), ("vent_rh","vent_wet","natural_extension","fan_extension","station_height","building_height","wind_cap","wind_base","wind_gain"),
     r"T_{\max,7}=T_{\max}+\Delta T_7,\quad T_{\max,8}=T_{\max}+\Delta T_8",
     r"v_{\rm eff}=\min(v_{\rm cap},v(H_s/h_s)^{\alpha_s}(h_b/H_b)^{\alpha_b}),\quad T_{\rm db}-k_v\ln(v_{\rm eff}/v_0)\le T_{\max}"),
    ((9,), ("balance",), r"T_{\rm bal}\le T_{\rm db}<T_{\min}", ""),
    ((10,11), ("solar_low","solar_high","solar_low_lag","solar_high_lag","solar_increment"),
     r"T_{\rm db}<T_{\min},\quad I_{\rm DNI}(t-\tau_s)\ge I_s",
     r"T_{\rm db}+\left\lfloor I_{\rm DNI}(t-\tau_s)/I_s\right\rfloor\Delta T_{\rm solar}\ge T_{\min}"),
    ((12,), ("wind_delta","wind_min"),
     r"\left(T_{\rm db}\le T_{\min}-\Delta T_w\ \lor\ T_{\rm db}\ge T_{\max}+\Delta T_w\right),\quad v\ge v_{\min}", ""),
)
PARAMETER_SYMBOLS = dict(zip(
    ("low","high","rh","dew","wet","mass","flush","mass_reduction","shade_radiation","evap_eff","vent_rh","vent_wet","natural_extension","fan_extension","station_height","building_height","wind_cap","wind_base","wind_gain","balance","solar_low","solar_high","solar_low_lag","solar_high_lag","solar_increment","wind_delta","wind_min"),
    (r"T_{\min}",r"T_{\max}",r"\varphi_{\max}",r"T_{\rm dp,min}",r"T_{\rm wb,max}",r"\Delta T_{\rm mass}",r"\Delta T_{\rm flush}",r"\Delta T_{\rm red}",r"I_{\rm shade}",r"\eta_{\rm evap}",r"\varphi_7",r"T_{\rm wb,7}",r"\Delta T_7",r"\Delta T_8",r"h_s",r"h_b",r"v_{\rm cap}",r"v_0",r"k_v",r"T_{\rm bal}",r"I_{10}",r"I_{11}",r"\tau_{10}",r"\tau_{11}",r"\Delta T_{\rm solar}",r"\Delta T_w",r"v_{\min}")))

def render_fields(full,filtered,pressure,locale,cyclic=False):
    def msg(k):return tr(k,locale=locale)
    def label(k):return msg("bioclimatic.ui."+k)
    st.caption(label("scope"))
    if not isinstance(full.index,pd.DatetimeIndex) or not full.index.is_unique or full.empty:
        st.info(label("unsupported"));return
    full=full.sort_index()
    if not (full.index.to_series().diff().dropna()==pd.Timedelta(hours=1)).all():
        st.info(label("unsupported"));return
    if cyclic and len(full)!=8760:
        st.info(label("unsupported"));return
    overlay=st.checkbox(msg("psych.givoni"),key="r251_overlay")
    axes=st.radio(msg("psych.axes"),["T-d","i-d"],horizontal=True,key="r251_axes")
    coordinate="td" if axes=="T-d" else "id"
    representation=st.radio(msg("common.representation"),["points","grid","contour"],index=2,format_func=lambda v:msg("psych."+v),horizontal=True,key="r251_view")
    appearance=st.radio({"de":"Strategiedarstellung","ru":"Отображение стратегий"}.get(locale,"Strategy appearance"),["Outline + fill","Outline only","Filled regions"],horizontal=True,key="r252_strategy_appearance",format_func=lambda v: {"de":{"Outline + fill":"Kontur + Füllung","Outline only":"Nur Kontur","Filled regions":"Gefüllte Bereiche"},"ru":{"Outline + fill":"Контур и заливка","Outline only":"Только контур","Filled regions":"Заливка"}}.get(locale,{}).get(v,v))
    coverage=.90
    interior="Density gradient"
    additional=[]
    if representation=="contour":
        a,b,c=st.columns(3)
        pct=a.slider(msg("psych.coverage"),50,99,90,1,key="r252_field_coverage")
        coverage=pct/100.
        interior=b.selectbox(msg("psych.interior"),["Density gradient","Sparse points","Solid fill","Contour only"],key="r252_field_interior")
        additional=[v/100. for v in c.multiselect(msg("psych.additional"),list(range(1,pct)),key="r252_field_levels",help=msg("psych.additional_help"))]
    metric="probability"
    with st.expander(label("parameters")):
        if st.button(label("reset"),key="r251_reset"):
            for p in PARAMETERS:st.session_state.pop("r251_param_"+p["id"],None)
            st.session_state.pop("r251_param_evap_eff_percent",None)
            st.session_state.pop("r251_level",None)
            st.session_state.pop("r251_mode",None)
        mode=st.radio(label("mode"),["independent","residual"],index=1,format_func=label,horizontal=True,key="r251_mode")
        level=st.slider(label("probability"),0.05,0.95,.5,.05,key="r251_level",format="%.2f")
        show_equations=st.checkbox({"de":"Gleichungen anzeigen","ru":"Показать уравнения","es":"Mostrar ecuaciones"}.get(locale,"Show equations"),value=True,key="r254_equations")
        metadata={p["id"]:p for p in PARAMETERS}
        values={}
        for zones,ids,eq1,eq2 in PARAMETER_GROUPS:
            st.divider()
            heading=" / ".join(f"{z}. "+msg(dict(STRATEGIES)[z]) for z in zones)
            if zones==(1,):
                heading={"de":"Gemeinsame Komfortgrenzen","ru":"Общие границы комфорта","es":"Límites de confort compartidos"}.get(locale,"Shared comfort boundaries")
            st.markdown("**"+heading+"**")
            if show_equations:
                st.latex(eq1)
                if eq2:st.latex(eq2)
                if zones==(5,6):
                    st.caption({
                        "de":"Tref = 60 °C: übernommener geometrischer Referenzwert, keine physikalisch erreichbare Komforttemperatur. ηevap wird intern als Verhältnis (Prozentwert / 100) verwendet.",
                        "ru":"Tref = 60 °C: унаследованная геометрическая константа, а не физически достижимая комфортная температура. ηevap используется как доля (проценты / 100).",
                        "es":"Tref = 60 °C: constante geométrica heredada, no temperatura de confort físicamente alcanzable. ηevap se utiliza como fracción (porcentaje / 100)."
                    }.get(locale,"Tref = 60 °C: inherited geometric reference, not a physically achievable comfort temperature. ηevap is used as a ratio (percentage / 100)."))
                if zones==(7,8):
                    st.caption({
                        "de":"Hs = 274.32 m (900 ft), Hb = 365.76 m (1200 ft): Referenzhöhen; αs = 0.14, αb = 0.22: empirische Windprofilexponenten. v: Stationswindgeschwindigkeit. Übernommene Koeffizienten; ursprüngliche Geländeklassifikation nicht unabhängig bestätigt. Bei veff = 0 wird keine Temperaturkorrektur angewandt.",
                        "ru":"Hs = 274.32 м (900 ft), Hb = 365.76 м (1200 ft): опорные высоты; αs = 0.14, αb = 0.22: эмпирические показатели ветрового профиля. v — скорость ветра на станции. Исходная классификация местности независимо не подтверждена. При veff = 0 температурная поправка равна нулю.",
                        "es":"Hs = 274.32 m (900 ft), Hb = 365.76 m (1200 ft): alturas de referencia; αs = 0.14, αb = 0.22: exponentes empíricos del perfil de viento. v: velocidad en la estación. Clasificación original del terreno no verificada independientemente. Si veff = 0, no se aplica corrección térmica."
                    }.get(locale,"Hs = 274.32 m (900 ft), Hb = 365.76 m (1200 ft): reference heights; αs = 0.14, αb = 0.22: empirical wind-profile exponents. v: station wind speed. Inherited coefficients; original terrain classification not independently verified. At veff = 0, no temperature correction is applied."))
                if zones==(3,4):
                    st.caption({
                        "en": "B: beneficial hours in the preceding 24 h (below the lower comfort temperature or within the comfort zone, and at least ΔTred below the upper comfort temperature). U: non-beneficial hours outside the comfort zone, counted from the first beneficial hour. Factor 2: empirical night-ventilation weighting, not a doubling of cooling capacity. Missing climate states make the history indeterminate.",
                        "de": "B: günstige Stunden der letzten 24 h (unter der unteren Komforttemperatur oder innerhalb der Komfortzone und mindestens ΔTred unter der oberen Komforttemperatur). U: ungünstige Stunden außerhalb der Komfortzone ab der ersten günstigen Stunde. Faktor 2: empirische Gewichtung der Nachtlüftung, keine Verdopplung der Kühlleistung. Fehlende Klimazustände machen die Bewertung unbestimmt.",
                        "ru": "B: благоприятные часы за предыдущие 24 ч (ниже нижней границы температуры комфорта или в зоне комфорта и не менее чем на ΔTred ниже верхней границы). U: неблагоприятные часы вне зоны комфорта, начиная с первого благоприятного часа. Коэффициент 2 — эмпирический вес ночного проветривания, а не удвоение мощности охлаждения. При пропусках климатических данных оценка неопределённа.",
                        "es": "B: horas favorables en las 24 h anteriores (por debajo de la temperatura mínima de confort o dentro de la zona de confort, y al menos ΔTred por debajo de la temperatura máxima). U: horas desfavorables fuera de la zona de confort desde la primera hora favorable. Factor 2: ponderación empírica de la ventilación nocturna, no duplicación de la capacidad de refrigeración. Los datos climáticos ausentes impiden determinar el resultado."
                    }.get(locale, "B: beneficial hours in the preceding 24 h; U: non-beneficial hours outside comfort from the first beneficial hour. Factor 2: empirical night-ventilation weighting."))
            for pid in ids:
                p=metadata[pid]
                scale=100. if pid=="evap_eff" else 1.
                if pid=="evap_eff":
                    p=dict(p,unit="%",default=p["default"]*scale,reference_si=p["reference_si"]*scale)
                c,d,e=st.columns([4,2,4],vertical_alignment="center")
                name=msg(p["message"])+" ["+p["unit"]+"]"
                c.markdown(msg(p["message"])+", $"+PARAMETER_SYMBOLS[pid]+"$ ["+p["unit"]+"]")
                values[pid]=d.number_input(name,value=float(p["default"]),format="%.1f",key="r251_param_"+pid+("_percent" if pid=="evap_eff" else ""),label_visibility="collapsed")/scale
                e.write(label("reference")+": "+_reference_display(p))
        params=[(p["id"],values[p["id"]]) for p in PARAMETERS]
    rows=tuple(map(tuple,full.reindex(columns=COLUMNS).apply(pd.to_numeric,errors="coerce").to_numpy(dtype=float)))
    try:
        selected=tuple(i for i,k in STRATEGIES)
        classified=classify(rows,tuple(params),float(pressure),cyclic,selected)
    except (ValueError,ArithmeticError):
        st.error(label("invalid"));return
    mask=full.index.isin(filtered.index)
    points=classified.points(selected[0],coordinate,mode,mask=mask)
    valid=[p for p in points if math.isfinite(p[1]) and math.isfinite(p[2])]
    if not valid:
        st.info(label("unsupported"));return
    x=[p[1] for p in valid];y=[p[2] for p in valid]
    def edges(values,step):
        lo=math.floor(min(values)/step)*step
        hi=math.ceil(max(values)/step)*step
        return np.arange(lo,max(lo+step,hi)+step/2,step)
    xe=edges(x,1. if coordinate=="td" else 2.)
    ye=edges(y,.5)
    from epw_climate_analyzer.charts import psychrometric_chart, _add_givoni_milne_overlay
    climate=full.loc[mask].copy()
    t=pd.to_numeric(climate[COLUMNS[0]],errors="coerce")
    d=pd.to_numeric(climate[COLUMNS[1]],errors="coerce")
    climate["moist_air_enthalpy_kj_kg"]=1.006*t+d/1000*(2501+1.86*t)
    # Canonical distribution grid requires RH even for minimal T-d inputs.
    # Derive from the same pressure and moisture state, without changing classification.
    import psychrolib
    def relative_humidity(temp, moisture):
        if not (math.isfinite(temp) and math.isfinite(moisture) and moisture>=0):
            return math.nan
        try:
            pv=pressure*(moisture/1000)/(.621945+moisture/1000)
            return 100*pv/psychrolib.GetSatVapPres(float(temp))
        except (ValueError, ArithmeticError):
            return math.nan
    if "relative_humidity_pct" not in climate:
        climate["relative_humidity_pct"]=[relative_humidity(a,b) for a,b in zip(t,d)]
    climate["month_index"]=climate.index.month
    climate["_neutral"]=0.
    fig=psychrometric_chart(climate,chart_type=axes,pressure_pa=pressure,show_comfort_zone=False,
        data_mode={"points":"Points","grid":"Distribution grid","contour":"Climate zone"}[representation],
        color_mode="Frequency" if representation=="grid" else "Climate data",
        color_metric_column="_neutral",color_metric_label=label("scope"),
        zone_coverage=coverage,zone_interior_style=interior,additional_contour_coverages=additional)
    if representation=="points":
        for trace in fig.data:
            if trace.type=="scattergl":
                trace.marker.update(color="#64748b",showscale=False)
    for trace in fig.data:
        trace.showlegend=False
        trace.legend="legend3"  # Climate background is outside strategy isolation.
        trace.hoverinfo="skip"
        trace.hovertemplate=None
    totals=[]
    report=[]
    for strategy,key in STRATEGIES:
        name=f"{strategy}. "+msg(key)
        points=classified.points(strategy,coordinate,mode,mask=mask)
        cells,account=classified.field(strategy,xe,ye,coordinate,mode,mask=mask)
        _add_strategy_layer(fig,strategy,name,representation,points,cells,xe,ye,metric,level,label,axes,pressure,appearance)
        row={label("strategy"):name}
        row.update({label(k):sum(getattr(c,k) for c in cells.values()) for k in ("applicable","rejected","indeterminate")})
        row[label("excluded")]=account["excluded_hours"]
        totals.append(row)
        applicable=row[label("applicable")]
        duration=sum(mask)*classified.interval_hours
        report.append((strategy,name,applicable,100*applicable/duration if duration else 0.))
    if overlay:
        before=len(fig.data)
        _add_givoni_milne_overlay(fig,axes,pressure,None)
        for trace in fig.data[before:]:
            trace.legend="legend2"
            trace.hoverinfo="skip"
            trace.hovertemplate=None
    # All strategy boundaries and markers must sit above every filled region.
    fig.data=tuple(sorted(fig.data,key=lambda t: 2 if t.meta=="strategy_marker" else 1 if t.meta=="strategy_boundary" else 0))
    title={"de":"Klimabedingte Strategiefelder","ru":"Климатически обусловленные поля стратегий"}.get(locale,"Climate-conditioned strategy fields")
    fig.update_layout(title=f"{title} ({axes})",height=750,hovermode="closest",hoverlabel={"namelength":0},
        xaxis_title=msg("psych.axis_t" if axes=="T-d" else "psych.axis_d"),
        yaxis_title=msg("psych.axis_d" if axes=="T-d" else "psych.axis_i"),
        legend={"orientation":"v","x":1.02,"xanchor":"left","y":1,"yanchor":"top","groupclick":"togglegroup","itemclick":"toggle","itemdoubleclick":"toggleothers","title":{"text":label("strategy")}},
        legend2={"groupclick":"togglegroup","itemclick":"toggle","itemdoubleclick":"toggleothers","x":1.02,"xanchor":"left","y":.45,"yanchor":"top","title":{"text":"Givoni–Milne"}},margin={"b":80,"r":390})
    fig.update_xaxes(domain=[0,1])
    st.plotly_chart(fig,use_container_width=True)
    # Presentation only: keep the original classification accounting intact.
    responses={
        "en":("Maintain comfort with minimal conditioning.","Limit solar gains through window shading.","Use thermal mass to moderate temperature swings.","Combine thermal mass with night flushing.","Assess direct evaporative cooling.","Assess two-stage evaporative cooling.","Use natural ventilation for cooling.","Use fan-assisted ventilation for cooling.","Utilize internal heat gains.","Assess direct solar gains with low thermal mass.","Assess direct solar gains with high thermal mass.","Assess outdoor wind protection.","Assess humidification needs.","Assess dehumidification needs.","Assess cooling and latent control.","Assess heating and humidification needs."),
        "de":("Komfort mit geringer Konditionierung erhalten.","Solare Gewinne durch Fensterverschattung begrenzen.","Temperaturschwankungen durch Speichermasse dämpfen.","Speichermasse mit Nachtlüftung kombinieren.","Direkte Verdunstungskühlung prüfen.","Zweistufige Verdunstungskühlung prüfen.","Natürliche Lüftung zur Kühlung nutzen.","Ventilatorgestützte Lüftung zur Kühlung nutzen.","Interne Wärmegewinne nutzen.","Direkte Solargewinne bei geringer Speichermasse prüfen.","Direkte Solargewinne bei hoher Speichermasse prüfen.","Windschutz im Außenbereich prüfen.","Befeuchtungsbedarf prüfen.","Entfeuchtungsbedarf prüfen.","Kühlung und Feuchteregelung prüfen.","Heizung und Befeuchtung prüfen."),
        "ru":("Поддерживать комфорт с минимальным кондиционированием.","Ограничивать солнечные теплопоступления затенением окон.","Сглаживать колебания температуры тепловой массой.","Сочетать тепловую массу с ночным проветриванием.","Оценить прямое испарительное охлаждение.","Оценить двухступенчатое испарительное охлаждение.","Использовать естественную вентиляцию для охлаждения.","Использовать механическую вентиляцию для охлаждения.","Использовать внутренние теплопоступления.","Оценить прямые солнечные теплопоступления при малой теплоёмкости.","Оценить прямые солнечные теплопоступления при высокой теплоёмкости.","Оценить защиту от ветра снаружи.","Оценить потребность в увлажнении.","Оценить потребность в осушении.","Оценить охлаждение и регулирование влажности.","Оценить отопление и увлажнение.")
    }
    headings={
        "en":("Climate-conditioned strategy report","Share [%]","Design response","Classification diagnostics","Greatest applicable duration:","Share refers to the selected climate duration. Strategies may overlap; applicability is design potential, not verified comfort or energy savings."),
        "de":("Bericht zu klimabedingten Strategien","Anteil [%]","Entwurfsmaßnahme","Klassifikationsdiagnostik","Größte anwendbare Dauer:","Der Anteil bezieht sich auf den gewählten Klimazeitraum. Strategien können sich überlagern; die Anwendbarkeit beschreibt Entwurfspotenzial, keinen Komfort- oder Energieeinsparnachweis."),
        "ru":("Отчёт по климатически обусловленным стратегиям","Доля [%]","Проектное решение","Диагностика классификации","Наибольшая продолжительность применимости:","Доля рассчитана относительно выбранного климатического периода. Стратегии могут пересекаться; применимость отражает проектный потенциал, а не подтверждённый комфорт или экономию энергии.")
    }
    heading,share,response,diagnostics,leading,note=headings.get(locale,headings["en"])
    report.sort(key=lambda item:(-item[2],item[0]))
    st.subheader(heading)
    if report:
        _,name,hours,pct=report[0]
        st.info(f"{leading} **{name}** — {hours:,.0f} h ({pct:.1f}%). {note}")
    st.dataframe(pd.DataFrame([{label("strategy"):name,label("applicable"):hours,share:round(pct,1),response:responses.get(locale,responses["en"])[strategy-1]} for strategy,name,hours,pct in report]),hide_index=True)
    with st.expander(diagnostics):
        st.dataframe(pd.DataFrame(totals),hide_index=True)

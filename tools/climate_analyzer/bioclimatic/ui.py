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
            fig.add_scatter(x=zx,y=zy,mode="lines",name=f"{z}. "+msg(f"psych.zone.z{z}"),line={"width":1,"dash":"dash"},hoverinfo="name",cliponaxis=True)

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
    strategy=st.selectbox(label("strategy"),[i for i,k in STRATEGIES],format_func=lambda i:msg(dict(STRATEGIES)[i]),key="r251_strategy")
    mode=st.radio(label("mode"),["independent","residual"],format_func=label,horizontal=True,key="r251_mode")
    overlay=st.checkbox(msg("psych.givoni"),key="r251_overlay")
    axes=st.radio(msg("psych.axes"),["T-d","i-d"],horizontal=True,key="r251_axes")
    coordinate="td" if axes=="T-d" else "id"
    representation=st.radio(msg("common.representation"),["points","grid","contour"],format_func=lambda v:msg("psych."+v),horizontal=True,key="r251_view")
    metric=st.selectbox(label("metric"),["probability","applicable","rejected"],format_func=label,key="r251_metric") if representation=="grid" else "probability"
    with st.expander(label("parameters")):
        if st.button(label("reset"),key="r251_reset"):
            for p in PARAMETERS:st.session_state.pop("r251_param_"+p["id"],None)
        params=[]
        for p in PARAMETERS:
            c,d=st.columns([3,1])
            v=c.number_input(msg(p["message"])+" ["+p["unit"]+"]",value=float(p["default"]),format="%.6f",key="r251_param_"+p["id"])
            d.caption(label("reference")+": "+format(p["reference_si"],".6g"))
            params.append((p["id"],v))
    rows=tuple(map(tuple,full.reindex(columns=COLUMNS).apply(pd.to_numeric,errors="coerce").to_numpy(dtype=float)))
    try:
        selected=tuple(range(1,17)) if strategy in (15,16) else (strategy,)
        classified=classify(rows,tuple(params),float(pressure),cyclic,selected)
    except (ValueError,ArithmeticError):
        st.error(label("invalid"));return
    mask=full.index.isin(filtered.index)
    points=classified.points(strategy,coordinate,mode,mask=mask)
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
    cells,account=classified.field(strategy,xe,ye,coordinate,mode,mask=mask)
    fig=go.Figure()
    if representation=="points":
        for flag,key in ((True,"applicable"),(False,"rejected"),(None,"indeterminate")):
            pts=[p for p in valid if p[3] is flag]
            fig.add_scattergl(x=[p[1] for p in pts],y=[p[2] for p in pts],mode="markers",name=label(key),marker={"size":4})
    else:
        xs=(xe[:-1]+xe[1:])/2;ys=(ye[:-1]+ye[1:])/2
        fig.add_heatmap(x=xs,y=ys,z=field_matrix(cells,len(xs),len(ys),metric),zmin=0,zmax=1 if metric=="probability" else None,colorbar={"title":label(metric)},hoverongaps=False)
        if representation=="contour":
            level=st.slider(label("probability"),0.05,0.95,.5,.05,key="r251_level")
            xx=[];yy=[]
            for a,b in contour_segments(cells,xe,ye,level):
                xx.extend((a[0],b[0],None));yy.extend((a[1],b[1],None))
            fig.add_scatter(x=xx,y=yy,mode="lines",name=str(level),line={"color":"black"})
    _finish_field_view(fig,xe,ye,axes,pressure,overlay,msg)
    fig.update_layout(xaxis_title=msg("psych.axis_t" if coordinate=="td" else "psych.axis_i"),yaxis_title=msg("psych.axis_d"))
    st.plotly_chart(fig,use_container_width=True)
    totals={key:sum(getattr(c,key) for c in cells.values()) for key in ("applicable","rejected","indeterminate")}
    totals["excluded"]=account["excluded_hours"]
    st.dataframe(pd.DataFrame([{label(k):v for k,v in totals.items()}]),hide_index=True)

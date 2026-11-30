"""Independent, bounded per-chart heatmap presentation preferences.

The canonical chart figure and source data never enter the preference store.
Semantic chart keys are independent of data values and filter selections.
"""
from __future__ import annotations
from .i18n.settings import setting_text, setting_message
from .i18n.chart_identity import identity_metadata, canonical_axis_title, indexed_label
from .i18n.widgets import localized_selectbox
from hashlib import sha256
import json
from .heatmap_presentation import (
    CONTOURS, TILES, MODES, _eligible, _meta,
    CONTOUR_MIN_WIDTH, CONTOUR_DEFAULT_WIDTH, CONTOUR_MAX_WIDTH,
)

from .circular_heatmap import CARTESIAN, CIRCULAR, ARRANGEMENTS, CALENDAR_ANGLE, eligible as circular_eligible, contour_eligible as circular_contour_eligible

STORE="_r219_heatmap_settings"
COUNTERS="_r219_heatmap_occurrences"
MAX_PREFERENCES=128
DEFAULT={"mode":CONTOURS,"interval":0.,"labels":True,"width":CONTOUR_DEFAULT_WIDTH,"contrast":"Auto","geometry":CARTESIAN,"arrangement":CALENDAR_ANGLE}

def semantic_key(fig,page):
    # Include chart family, physical quantity and axes, not variable dates,
    # source values, font sizes or global styles. Distinguish duplicate slots.
    canonical=identity_metadata(fig)
    traces=[]
    for i,t in enumerate(fig.data):
        if t.type!="heatmap":continue
        meta=_meta(t)
        if meta.get("presentation_only_trace"):continue
        ref=t.coloraxis
        color=getattr(fig.layout,ref,None) if ref else t
        traces.append((str(indexed_label(canonical,"trace_names",i,t.name or "")),str(meta.get("heatmap_quantity","")),
                       str(meta.get("heatmap_semantics","")),str(indexed_label(canonical,"colorbar_titles",i,color.colorbar.title.text or "")),
                       str(t.xaxis or "x"),str(t.yaxis or "y")))
    axes=[(str(k),canonical_axis_title(fig,k))
          for k in fig.layout if str(k).startswith(("xaxis","yaxis"))]
    identity=(str(page),str(canonical.get("title",fig.layout.title.text or "")),traces,axes)
    return sha256(json.dumps(identity,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:20]

def chart_key(fig,state):
    base=semantic_key(fig,state.get("climate_analyzer_navigation","source"))
    counts=state.setdefault(COUNTERS,{})
    ordinal=counts.get(base,0)
    counts[base]=ordinal+1
    return base+"_"+str(ordinal)

def get_preferences(state,key):
    return {**DEFAULT,**state.get(STORE,{}).get(key,{})}

def save_preferences(state,key,values):
    store=dict(state.get(STORE,{}))
    store.pop(key,None)
    store[key]={k:values[k] for k in DEFAULT}
    while len(store)>MAX_PREFERENCES:store.pop(next(iter(store)))
    state[STORE]=store

def local_heatmap_settings(st,fig):
    if fig is None or not hasattr(fig,"data"):return {**DEFAULT,"mode":TILES}
    if not any(t.type=="heatmap" for t in fig.data):return {**DEFAULT,"mode":TILES}
    # Eligibility remains owned by the scientific presentation guard. Invalid,
    # categorical, circular and incomplete grids retain their original tiles.
    contour_ok=any(_eligible(fig,t) is not None for t in fig.data if t.type=="heatmap")
    circular_ok=circular_eligible(fig) is not None
    if not contour_ok and not circular_ok:
        return {**DEFAULT,"mode":TILES}
    state=st.session_state
    key=chart_key(fig,state)
    saved=get_preferences(state,key)
    prefix="_r219_hm_"+key+"_"
    state.setdefault(prefix+"mode",saved["mode"])
    with st.container():
        geometry=CARTESIAN
        arrangement=saved["arrangement"]
        if circular_ok:
            state.setdefault(prefix+"geometry",saved["geometry"])
            geometry=st.radio(setting_text(st.session_state,"Heat-map geometry"),[CARTESIAN,CIRCULAR],key=prefix+"geometry",horizontal=True,format_func=lambda value:setting_text(state,value))
        if geometry==CIRCULAR:
            state.setdefault(prefix+"arrangement",arrangement)
            arrangement=st.radio(setting_text(st.session_state,"Circular arrangement"),ARRANGEMENTS,key=prefix+"arrangement",horizontal=True,format_func=lambda value:setting_text(state,value))
            contour_ok=circular_contour_eligible(fig,arrangement) is not None
            st.caption(setting_text(st.session_state,"Circular rendering preserves the original calendar coordinates; contours stop at missing cells."))
        if not contour_ok:
            values={**saved,"geometry":geometry,"arrangement":arrangement}
            save_preferences(state,key,values)
            return {**values,"mode":TILES}
        columns=st.columns([2,1])
        mode=columns[0].radio(setting_text(st.session_state,"Heat-map visualization"),MODES,key=prefix+"mode",horizontal=True,format_func=lambda value:setting_text(state,value),
                              help=setting_text(st.session_state,"This setting applies only to this diagram."))
        labels=saved["labels"]
        if mode!=TILES:
            state.setdefault(prefix+"labels",saved["labels"])
            labels=columns[1].checkbox(setting_text(st.session_state,"Contour labels"),key=prefix+"labels")
        values={**saved,"mode":mode,"labels":labels,"geometry":geometry,"arrangement":arrangement}
        if mode!=TILES:
            for field in ("interval","width","contrast"):state.setdefault(prefix+field,saved[field])
            with st.expander(setting_text(st.session_state,"Contour settings"),expanded=False):
                values["interval"]=st.number_input(setting_text(st.session_state,"Contour interval (0 = automatic)"),min_value=0.,step=.5,key=prefix+"interval")
                values["width"]=st.slider(setting_text(st.session_state,"Contour line thickness [px]"), min_value=CONTOUR_MIN_WIDTH,
                                          max_value=CONTOUR_MAX_WIDTH, step=.25, key=prefix+"width")
                values["contrast"]=localized_selectbox(st,state,setting_text(st.session_state,"Contour line contrast"),["Auto","Dark","Light"],key=prefix+"contrast",format_func=lambda value:setting_text(state,value))
    save_preferences(state,key,values)
    return values

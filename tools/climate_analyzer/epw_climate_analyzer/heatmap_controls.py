"""Independent, bounded per-chart heatmap presentation preferences.

The canonical chart figure and source data never enter the preference store.
Semantic chart keys are independent of data values and filter selections.
"""
from __future__ import annotations
from .i18n.settings import setting_text, setting_message
from .i18n.chart_identity import identity_metadata, canonical_axis_title, indexed_label
from .i18n.widgets import localized_key, frozen_formatter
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
DEFAULT={"mode":CONTOURS,"interval":0.,"labels":True,"width":CONTOUR_DEFAULT_WIDTH,"contrast":"Auto","geometry":CARTESIAN,"arrangement":CALENDAR_ANGLE,"boundary_guides":True}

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
    # Separate explicit user mode choices from adaptive defaults. Older saved
    # preferences are conservatively regarded as explicit (no provenance).
    if "_mode_explicit" in values:store[key]["_mode_explicit"]=bool(values["_mode_explicit"])
    while len(store)>MAX_PREFERENCES:store.pop(next(iter(store)))
    state[STORE]=store

def _commit_field(state,key,field,view):
    # Callbacks run before the next render. Commit only the changed preference,
    # leaving other chart slots and hidden controls untouched.
    values=get_preferences(state,key)
    values[field]=state[view]
    if field=="mode":values["_mode_explicit"]=True
    save_preferences(state,key,values)

def _preference_widget(area,state,key,field,kind,label,*,options=None,format_func=str,**kwargs):
    """Bounded preference store owns canonical values; widgets own only views."""
    current=get_preferences(state,key)[field]
    view=localized_key(state,"_r219_hm_"+key+"_"+field)
    if options is not None:
        choices=list(options)
        if current not in choices:
            current=DEFAULT[field] if DEFAULT[field] in choices else choices[0]
    if view not in state or state[view]!=current:
        state[view]=current
    callback={"key":view,"on_change":_commit_field,"args":(state,key,field,view)}
    widget=getattr(area,kind)
    if options is not None:
        # Match the HF5F canonical radio/selectbox contract. A new locale's
        # implicit frontend default must not replace the stored choice.
        widget(label,choices,index=choices.index(current),
               format_func=frozen_formatter(choices,format_func),**callback,**kwargs)
    else:
        widget(label,value=current,**callback,**kwargs)
    return current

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
    from .longterm_heatmap_transport import large_temporal_grid
    existing=state.get(STORE,{}).get(key)
    if existing is None or existing.get("_mode_explicit") is False:
        # Keep the contour option available, but make the cost of default
        # rendering linear in grid size instead of creating contour paths.
        saved["mode"]=TILES if large_temporal_grid(fig) else CONTOURS
        saved["_mode_explicit"]=False
        save_preferences(state,key,saved)
    def control(area,field,kind,label,**kwargs):
        return _preference_widget(area,state,key,field,kind,setting_text(state,label),**kwargs)
    display=lambda value:setting_text(state,value)
    with st.container():
        geometry=CARTESIAN
        arrangement=saved["arrangement"]
        if circular_ok:
            geometry=control(st,"geometry","radio","Heat-map geometry",options=[CARTESIAN,CIRCULAR],horizontal=True,format_func=display)
        if geometry==CIRCULAR:
            arrangement=control(st,"arrangement","radio","Circular arrangement",options=ARRANGEMENTS,horizontal=True,format_func=display)
            contour_ok=circular_contour_eligible(fig,arrangement) is not None
            st.caption(setting_text(st.session_state,"Circular rendering preserves the original calendar coordinates; contours stop at missing cells."))
        if not contour_ok:
            values={**saved,"geometry":geometry,"arrangement":arrangement}
            save_preferences(state,key,values)
            return {k:v for k,v in {**values,"mode":TILES}.items() if k in DEFAULT}
        columns=st.columns([2,1])
        mode=control(columns[0],"mode","radio","Heat-map visualization",options=MODES,horizontal=True,format_func=display,
                              help=setting_text(st.session_state,"This setting applies only to this diagram."))
        labels=saved["labels"]
        if mode!=TILES:
            labels=control(columns[1],"labels","checkbox","Contour labels")
        values={**saved,"mode":mode,"labels":labels,"geometry":geometry,"arrangement":arrangement}
        if mode!=TILES:
            with st.expander(setting_text(st.session_state,"Contour settings"),expanded=False):
                if geometry==CIRCULAR and arrangement==CALENDAR_ANGLE:
                    values["boundary_guides"]=control(st,"boundary_guides","checkbox","Calendar boundary guides")
                values["interval"]=control(st,"interval","number_input","Contour interval (0 = automatic)",min_value=0.,step=.5)
                values["width"]=control(st,"width","slider","Contour line thickness [px]",min_value=CONTOUR_MIN_WIDTH,
                                          max_value=CONTOUR_MAX_WIDTH,step=.25)
                values["contrast"]=control(st,"contrast","selectbox","Contour line contrast",options=["Auto","Dark","Light"],format_func=display)
    save_preferences(state,key,values)
    return {k:v for k,v in values.items() if k in DEFAULT}

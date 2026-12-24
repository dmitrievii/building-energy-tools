"""R2.19 source-neutral navigation and compact sidebar layout.

Internal page IDs remain canonical and all widgets have session-local state.
No scientific frames, figures, or Streamlit containers are retained in state.
"""
from __future__ import annotations
from .i18n.settings import setting_text, setting_message
from .i18n.widgets import localized_selectbox
from .ui_contract import NAVIGATION_KEY, NAVIGATION_LABELS

GROUPS=(
    ("Climate source",("Climate File Source",)),
    ("Overview",("Overview",)),
    ("Climate",("Temperature","Humidity and Psychrometrics","Psychrometrics","Solar and Radiation","Wind and Ventilation","Sky and Daylight","Precipitation and Snow")),
    ("Explore",("Time Series and Overlay","Climate Anomalies","Compare Climates","Data Quality")),
    ("Design",("Natural Ventilation","Shading analysis","HVAC and Passive Design","Outdoor Thermal Comfort")),
    ("Report",("Report",)),
)
SERVICE_KEY="_r219_service_open"
PRESSURE_STATE="_r219_pressure_preferences"
OPEN_GROUPS="_r219_open_navigation_groups"
LAST_PAGE="_r219_last_navigation_page"
CLIMATE_EXPAND_PENDING="_r247_climate_expand_pending"
CLIMATE_EXPAND_EPOCH="_r247_climate_expand_epoch"
EXPANDABLE=("Climate","Design","Explore")

def grouped_pages(pages):
    available=set(pages)
    return tuple((label,tuple(p for p in members if p in available))
                 for label,members in GROUPS if available.intersection(members))

# Native Material Symbols, not platform-dependent coloured emoji.
ICONS={
    "Climate source":"location_on","Overview":"dashboard","Climate":"partly_cloudy_day",
    "Explore":"explore","Design":"architecture","Report":"description",
    "Temperature":"thermostat","Humidity and Psychrometrics":"humidity_percentage","Psychrometrics":"scatter_plot",
    "Solar and Radiation":"wb_sunny","Wind and Ventilation":"air",
    "Sky and Daylight":"partly_cloudy_day","Precipitation and Snow":"rainy",
    "Time Series and Overlay":"show_chart","Climate Anomalies":"monitoring","Compare Climates":"compare_arrows",
    "Data Quality":"database","Natural Ventilation":"window","Shading analysis":"wb_twilight",
    "HVAC and Passive Design":"home","Outdoor Thermal Comfort":"device_thermostat",
}
LABELS={"Humidity and Psychrometrics":"Humidity and Moisture","Psychrometrics":"Psychrometrics",
        "Compare Climates":"Compare climates","Data Quality":"Data quality",
        "Shading analysis":"Shading","HVAC and Passive Design":"Passive design & HVAC"}

def short_label(page):
    return LABELS.get(page,NAVIGATION_LABELS.get(page,page).split(" — ",1)[-1])

def page_button_key(page):
    return "_r220_page_"+page.replace(" ","_")

NAV_CSS="""<style>
/* R2.23 FINAL HF2: Streamlit columns retain a mobile min-width unless
   overridden on the column itself. Reserve the native popover's track and
   allow the heading to wrap instead of pushing the control out of the sidebar. */
section[data-testid="stSidebar"] .st-key-_ige_language_header {
    container-type:inline-size; min-width:0; max-width:100%;
}
section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stHorizontalBlock"] {
    display:grid!important; grid-template-columns:minmax(0,1fr) 4.65rem!important;
    gap:.35rem!important; align-items:center!important; width:100%!important;
    min-width:0!important; max-width:100%!important;
}
section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    min-width:0!important; width:100%!important; max-width:100%!important; flex:none!important;
}
section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stColumn"] :is([data-testid="stVerticalBlock"],[data-testid="stElementContainer"],[data-testid="stPopover"]) {
    min-width:0!important; max-width:100%!important;
}
section[data-testid="stSidebar"] .st-key-_ige_language_header h3 {
    font-size:clamp(.9rem, 6.7cqi, 1.13rem)!important;
    line-height:1.2!important; padding:0!important; margin:0!important;
    white-space:normal!important; overflow-wrap:anywhere!important;
}
section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stPopoverButton"] {
    width:100%!important; min-width:0!important; max-width:100%!important;
    font-size:.8rem!important; min-height:1.9rem!important;
    padding:.2rem .25rem!important; gap:.1rem!important; white-space:nowrap!important;
    justify-content:center!important;
}
section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stPopoverButton"] p {
    margin:0!important; font-size:inherit!important; white-space:nowrap!important;
}
section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stPopoverButton"] svg {
    flex-shrink:0; width:1rem; height:1rem;
}
/* Only at exceptionally narrow user-resized/mobile sidebar widths: keep
   a full-size, right-aligned control rather than clipping or shrinking it. */
@container (max-width: 9.5rem) {
    section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stHorizontalBlock"] {
        grid-template-columns:minmax(0,1fr)!important; gap:.25rem!important;
    }
    section[data-testid="stSidebar"] .st-key-_ige_language_header [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {
        width:min(4.65rem,100%)!important; justify-self:end!important;
    }
}

section[data-testid="stSidebar"] .st-key-_r220_navigation_tree,
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree [data-testid="stVerticalBlock"] {
    gap:.15rem!important;
}
section[data-testid="stSidebar"] [class*="st-key-_r219_group_"] button,
section[data-testid="stSidebar"] [class*="st-key-_r219_nav_"] button,
section[data-testid="stSidebar"] [class*="st-key-_r220_page_"] button,
section[data-testid="stSidebar"] .st-key-_r219_service_button button {
    display:flex!important; align-items:center!important;
    justify-content:flex-start!important; text-align:left!important; min-height:2rem!important;
    padding:.3rem .55rem!important; border:0!important; box-shadow:none!important;
    color:inherit!important; border-radius:.35rem; background:transparent!important;
    font-weight:400;
}
/* Streamlit 1.63 DynamicButtonLabel has TWO independently centered flex
   wrappers (div > span), even when the button itself is left aligned.
   Stretch the outer label and explicitly left-align both wrappers. */
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree button > div,
section[data-testid="stSidebar"] .st-key-_r219_service_button button > div {
    display:flex!important; width:100%!important; min-width:0!important;
    justify-content:flex-start!important; align-items:center!important;
}
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree button > div > span,
section[data-testid="stSidebar"] .st-key-_r219_service_button button > div > span {
    display:flex!important; width:100%!important; min-width:0!important;
    justify-content:flex-start!important; align-items:center!important;
    gap:.5rem!important;
}
/* Compact the sidebar's outer vertical stack, not the content inside open
   settings panels. Previously each settings expander inherited the default
   Streamlit block gap while navigation used a compact local gap. */
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"]:not([data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] [data-testid="stVerticalBlock"]) {
    gap:.15rem!important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary > span {
    align-items:center!important; justify-content:flex-start!important;
    gap:.5rem!important;
}
/* Streamlit renders button labels in nested markdown containers. Align
   the label itself, not only the outer flex row. */
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree button [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] .st-key-_r219_service_button button [data-testid="stMarkdownContainer"] {
    flex:1 1 auto; min-width:0; text-align:left!important;
}
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree button p,
section[data-testid="stSidebar"] .st-key-_r219_service_button button p {
    text-align:left!important; margin:0;
}
section[data-testid="stSidebar"] [class*="st-key-_r220_page_"] button {
    padding-left:1.25rem!important; font-size:.92rem;
}
/* Use the same flat row language for native settings expanders while
   retaining their mounted controls and native keyboard accessibility. */
section[data-testid="stSidebar"] [data-testid="stExpander"] details {
    border:0!important; box-shadow:none!important; border-radius:.35rem;
    background:transparent!important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
    min-height:2rem!important; padding:.3rem .55rem!important;
    justify-content:flex-start!important; text-align:left!important;
    border-radius:.35rem; background:transparent!important;
    color:inherit!important; font-weight:400;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] [data-testid="stExpander"] summary p {
    text-align:left!important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {
    background:color-mix(in srgb,currentColor 6%,transparent)!important;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary:focus-visible {
    outline:2px solid currentColor!important; outline-offset:1px;
}
section[data-testid="stSidebar"] [data-testid="stExpander"] details[open] > summary {
    background:color-mix(in srgb,currentColor 9%,transparent)!important;
}
section[data-testid="stSidebar"] [data-testid="stExpanderDetails"] {
    border-top:0!important;
}
section[data-testid="stSidebar"] [class*="st-key-_r219_group_"] button {
    font-weight:550;
}
/* Client-native navigation: same flat header, avoid nested row indentation
   and do not inherit group font weight on destination buttons. */
.st-key-_r246b_fast_toggle_script {position:absolute!important;width:1px!important;height:1px!important;overflow:hidden!important;pointer-events:none!important}
/* CI receipts are not navigation rows. Keep them DOM-readable without
   changing the group's native measured height when the active row moves. */
.st-key-_r246b_active_row_receipt {position:absolute!important;width:1px!important;height:1px!important;overflow:hidden!important;pointer-events:none!important}
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree [class*="st-key-_r246b_client_group_"] summary {
    transition:none!important;
}
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree [class*="st-key-_r246b_client_group_"] summary {
    font-weight:550; min-height:2rem;
}
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree [class*="st-key-_r246b_client_group_"] [data-testid="stExpanderDetails"] {
    padding:0!important;
}
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree [class*="st-key-_r246b_client_group_"] [class*="st-key-_r220_page_"] button {
    font-weight:400;
}
section[data-testid="stSidebar"] .st-key-_r220_navigation_tree [class*="st-key-_r246b_client_group_"] [class*="st-key-_r220_page_"] button[data-testid="stBaseButton-primary"] {
    font-weight:600;
}
section[data-testid="stSidebar"] .st-key-_r220_page_Temperature [data-testid="stIconMaterial"],
section[data-testid="stSidebar"] .st-key-_r220_page_Solar_and_Radiation [data-testid="stIconMaterial"] {color:#D97706}
section[data-testid="stSidebar"] .st-key-_r220_page_Humidity_and_Psychrometrics [data-testid="stIconMaterial"] {color:#0891B2}
section[data-testid="stSidebar"] .st-key-_r220_page_Precipitation_and_Snow [data-testid="stIconMaterial"] {color:#2563EB}
section[data-testid="stSidebar"] .st-key-_r220_page_Wind_and_Ventilation [data-testid="stIconMaterial"],
section[data-testid="stSidebar"] .st-key-_r220_page_Natural_Ventilation [data-testid="stIconMaterial"] {color:#059669}
/* R2.53 HF2.3: semantic destination colours; group icons remain neutral. */
section[data-testid="stSidebar"] .st-key-_r220_page_Psychrometrics [data-testid="stIconMaterial"] {color:#0891B2}
section[data-testid="stSidebar"] .st-key-_r220_page_Time_Series_and_Overlay [data-testid="stIconMaterial"] {color:#2563EB}
section[data-testid="stSidebar"] .st-key-_r220_page_Climate_Anomalies [data-testid="stIconMaterial"] {color:#DC2626}
section[data-testid="stSidebar"] .st-key-_r220_page_Compare_Climates [data-testid="stIconMaterial"] {color:#7C3AED}
section[data-testid="stSidebar"] .st-key-_r220_page_Data_Quality [data-testid="stIconMaterial"] {color:#64748B}
section[data-testid="stSidebar"] .st-key-_r220_page_Shading_analysis [data-testid="stIconMaterial"] {color:#D97706}
section[data-testid="stSidebar"] .st-key-_r220_page_HVAC_and_Passive_Design [data-testid="stIconMaterial"] {color:#0D9488}
section[data-testid="stSidebar"] .st-key-_r220_page_Outdoor_Thermal_Comfort [data-testid="stIconMaterial"] {color:#EA580C}
/* Sky and Daylight: two-tone sun/cloud, scoped to the destination only. */
section[data-testid="stSidebar"] .st-key-_r220_page_Sky_and_Daylight [data-testid="stIconMaterial"] {
    color:#D97706;
}
@supports (background-image: url("")) {
    section[data-testid="stSidebar"] .st-key-_r220_page_Sky_and_Daylight [data-testid="stIconMaterial"] {
        color:transparent!important;
        flex:0 0 1.25rem; width:1.25rem; height:1.25rem;
        background:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2048%2048%22%3E%3Cg%20fill%3D%22%23D97706%22%3E%3Ccircle%20cx%3D%2218%22%20cy%3D%2217%22%20r%3D%228%22%2F%3E%3Cpath%20d%3D%22M16%202h4v5h-4z%20M3%2015h5v4H3z%20M28%2015h5v4h-5z%20M6%205l4-2%204%205-3%203z%20M26%203l4%203-5%205-3-3z%22%2F%3E%3C%2Fg%3E%3Cpath%20fill%3D%22%23769AB8%22%20d%3D%22M14%2039a9%209%200%200%201-1-18%2012%2012%200%200%201%2023%203%208%208%200%200%201-1%2016H14z%22%2F%3E%3C%2Fsvg%3E") center / contain no-repeat;
    }
}
/* Custom casement-window glyph. Retain the native Material window icon
   as a fallback and replace its visual shape only in mask-capable browsers.
   The native button, label, focus and click callback remain unchanged. */
@supports (mask-image: url("")) {
    section[data-testid="stSidebar"] .st-key-_r220_page_Natural_Ventilation [data-testid="stIconMaterial"] {
        color:transparent!important; background-color:#059669;
        flex:0 0 1.25rem; width:1.25rem; height:1.25rem;
        mask:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2048%2048%22%3E%3Cpath%20d%3D%22M5%204H43V44H5Z%20M24%204L36%2012V36L24%2044Z%20M24%204V44%20M5%2024H24%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%222.8%22%20stroke-linejoin%3D%22round%22%20stroke-linecap%3D%22round%22%2F%3E%3C%2Fsvg%3E") center / contain no-repeat;
    }
}
section[data-testid="stSidebar"] [class*="st-key-_r219_group_"] button[data-testid="stBaseButton-primary"],
section[data-testid="stSidebar"] [class*="st-key-_r219_nav_"] button[data-testid="stBaseButton-primary"],
section[data-testid="stSidebar"] [class*="st-key-_r220_page_"] button[data-testid="stBaseButton-primary"] {
    background:color-mix(in srgb,currentColor 9%,transparent)!important;
    font-weight:600;
}
section[data-testid="stSidebar"] [class*="st-key-_r219_group_"] button:hover,
section[data-testid="stSidebar"] [class*="st-key-_r219_nav_"] button:hover,
section[data-testid="stSidebar"] [class*="st-key-_r220_page_"] button:hover,
section[data-testid="stSidebar"] .st-key-_r219_service_button button:hover {
    background:color-mix(in srgb,currentColor 6%,transparent)!important;
}
section[data-testid="stSidebar"] [class*="st-key-_r219_group_"] button:focus-visible,
section[data-testid="stSidebar"] [class*="st-key-_r219_nav_"] button:focus-visible,
section[data-testid="stSidebar"] [class*="st-key-_r220_page_"] button:focus-visible,
section[data-testid="stSidebar"] .st-key-_r219_service_button button:focus-visible {
    outline:2px solid currentColor!important; outline-offset:1px;
}
</style>"""

# R2.46B HF3: Streamlit 1.63.0 keeps details.open true during its 500 ms
# WAAPI close animation. Finish only the clicked navigation group's native
# height animation; the framework's own finish handler commits the state.
# HF5: use the supported trusted component JS interface, not sanitized
# st.html. No widget callbacks, external scripts, input or data payloads.
NAV_FAST_TOGGLE_JS = """
export default function(component) {
  const selector=':is(.st-key-_r219_group_Climate,.st-key-_r219_group_Explore,.st-key-_r219_group_Design) details';
  const installed=Symbol.for('ige.r246b.navHeightFinish.v3');
  const previous=document[installed];
  if(previous?.installed)return;
  const state=previous||{clicks:0,scheduled:0,finished:0,errors:0,mounts:0};
  state.installed=true;
  state.mounts++;
  document[installed]=state;
  const pending=new WeakSet();
  let active=true;
  const admitted=details=>details?.matches?.(selector)&&!!details.closest('[data-testid="stSidebar"]');
  function schedule(details){
    if(!active||!admitted(details)||pending.has(details)||typeof details.getAnimations!=='function')return;
    pending.add(details);
    state.scheduled++;
    let frames=0;
    const finishHeight=()=>{
      if(!active||!details.isConnected||!admitted(details)){pending.delete(details);return;}
      for(const animation of details.getAnimations()){
        const effect=animation.effect;
        if(effect?.target!==details||!effect.getKeyframes?.().some(frame=>'height' in frame))continue;
        if(animation.playState==='running'||animation.pending){
          try{animation.finish();state.finished++;}catch{state.errors++;}
        }
      }
      if(++frames<4)requestAnimationFrame(finishHeight);
      else pending.delete(details);
    };
    requestAnimationFrame(finishHeight);
  }
  function handleClick(event){
    const summary=event.target?.closest?.('summary');
    const details=summary?.closest?.('details');
    if(!admitted(details))return;
    state.clicks++;
    schedule(details);
  }
  document.addEventListener('click',handleClick,true);
  let sidebarObserver=null,mountObserver=null;
  function observeSidebar(){
    const sidebar=document.querySelector('[data-testid="stSidebar"]');
    if(!sidebar)return false;
    sidebarObserver=new MutationObserver(records=>{
      for(const record of records){
        const details=record.target;
        if(admitted(details)&&details.style?.height&&details.style?.overflow==='hidden')schedule(details);
      }
    });
    sidebarObserver.observe(sidebar,{subtree:true,attributes:true,attributeFilter:['style']});
    return true;
  }
  if(!observeSidebar()){
    mountObserver=new MutationObserver(()=>{
      if(observeSidebar())mountObserver.disconnect();
    });
    mountObserver.observe(document,{subtree:true,childList:true});
  }
  return ()=>{
    active=false;
    document.removeEventListener('click',handleClick,true);
    sidebarObserver?.disconnect();
    mountObserver?.disconnect();
    state.installed=false;
  };
}
"""

# Registration belongs to the current Streamlit runtime registry, not the
# lifetime of this imported Python module. AppTest and restarted runtimes
# can replace the registry while retaining imported modules. Register the
# same stable component definition in the active runtime before mounting.
def _fast_toggle_component():
    from streamlit.components.v2 import component
    return component("ige_r246b_nav_fast_toggle",
        html='<span data-ige-nav-fast-toggle="v3" hidden></span>',
        js=NAV_FAST_TOGGLE_JS,isolate_styles=False)

def render_nav_style(st):
    st.html(NAV_CSS)
    if navigation_mode(st)=="client":
        with st.sidebar.container(key="_r246b_fast_toggle_script"):
            _fast_toggle_component()(key="_r246b_fast_toggle_component",width=1,height=1)

def _nav_row(area,label,key,icon,selected,on_click,args):
    return area.button(label,key=key,icon=f":material/{icon}:",use_container_width=True,
                       type="primary" if selected else "tertiary",on_click=on_click,args=args)

def select_page(state,page):
    state[NAVIGATION_KEY]=page
    state[SERVICE_KEY]=False

def request_climate_expansion(state):
    """One-shot hint for a successfully activated climate source."""
    state[CLIMATE_EXPAND_PENDING]=True

def climate_expander_key(state,group):
    # Remount only Climate on activation; a stable key on ordinary reruns
    # preserves manual collapse, even when the previous hint was open.
    key="_r246b_client_group_"+group
    epoch=state.get(CLIMATE_EXPAND_EPOCH,0)
    return f"{key}_activation_{epoch}" if group=="Climate" and epoch else key

def sync_open_groups(state,active,groups):
    """Own expansion on the server, not in a transient frontend details node.

    A route transition opens its containing group exactly once. An explicit
    user collapse stays collapsed on all ordinary analysis/widget reruns.
    """
    eligible=tuple(group for group,_ in groups if group in EXPANDABLE)
    opened=set(state.get(OPEN_GROUPS,())).intersection(eligible)
    if state.get(LAST_PAGE)!=active:
        opened.update(group for group,members in groups if group in EXPANDABLE and active in members)
    if "Climate" in eligible and state.pop(CLIMATE_EXPAND_PENDING,False):
        opened.add("Climate")
        state[CLIMATE_EXPAND_EPOCH]=int(state.get(CLIMATE_EXPAND_EPOCH,0))+1
    state[OPEN_GROUPS]=tuple(group for group in eligible if group in opened)
    state[LAST_PAGE]=active

def toggle_group(state,group):
    opened=set(state.get(OPEN_GROUPS,()))
    if group in opened:opened.remove(group)
    else:opened.add(group)
    state[OPEN_GROUPS]=tuple(g for g in EXPANDABLE if g in opened)

# Only the small native navigation tree is isolated. Never run climate source
# selection, scientific analysis, global presentation or report ownership
# inside this fragment. The legacy route is an explicit rollback option.
def navigation_mode(st):
    """0 legacy direct callbacks, 1 fragment escalation, 2 client groups.

    R2.46B FINAL: qualified client groups are the production default.
    Explicit mode 0 retains the legacy direct route for rollback.
    """
    import os,inspect
    mode=os.environ.get("IGE_R246B_NAVIGATION_FRAGMENT","2")
    if mode=="1" and callable(getattr(st,"fragment",None)):return "fragment"
    if mode=="2" and callable(getattr(st,"expander",None)):
        try:
            if "on_change" in inspect.signature(st.expander).parameters:return "client"
        except (TypeError,ValueError):pass
    return "legacy"

def navigation_fragment_enabled(st):
    return navigation_mode(st)=="fragment"

def _census_enabled():
    import os
    return os.environ.get("IGE_R246A_CENSUS")=="1"

def _note_navigation_fragment(state,kind,started):
    if not _census_enabled():return
    from time import perf_counter
    state["_r246b_fragment_invocations"]=int(state.get("_r246b_fragment_invocations",0))+1
    state["_r246b_fragment_last"]={"kind":kind,"seconds":perf_counter()-started}

def _direct_route(state,page):
    # Reject stale/unavailable buttons and maintain the canonical service exit.
    if navigation_requires_full_run(state,page):select_page(state,page)

def navigation_requires_full_run(state,page):
    available=state.get("_r219_available_pages",())
    return page in available and (state.get(NAVIGATION_KEY)!=page or bool(state.get(SERVICE_KEY)))

def _route_button(st,tree,label,key,icon,selected,page,incremental):
    state=st.session_state
    if not incremental:
        _nav_row(tree,label,key,icon,selected,select_page,(state,page))
        return
    # In a fragment, native widget callbacks execute before its body. The
    # returned button trigger lets us explicitly escalate a genuine route
    # change to an app rerun; selecting the already active route is local.
    if _nav_row(tree,label,key,icon,selected,None,()):
        if navigation_requires_full_run(state,page):
            if _census_enabled():
                state["_r246b_escalations"]=int(state.get("_r246b_escalations",0))+1
            select_page(state,page)
            st.rerun(scope="app")

def _render_navigation_tree(st,area,groups,*,incremental):
    state=st.session_state
    from .i18n import get_locale
    from .i18n.ui import group_label,page_label
    locale=get_locale(state)
    active=state[NAVIGATION_KEY]
    sync_open_groups(state,active,groups)
    tree=area.container(key="_r220_navigation_tree")
    for group,members in groups:
        key="_r219_nav_"+group.replace(" ","_")
        display_group=group_label(group,locale)
        selected=active in members and not state.get(SERVICE_KEY)
        if group in EXPANDABLE:
            opened=group in state[OPEN_GROUPS]
            _nav_row(tree,display_group+(" ▾" if opened else " ▸"),"_r219_group_"+group,
                     ICONS[group],selected and not opened,toggle_group,(state,group))
            if opened:
                for page in members:
                    _route_button(st,tree,page_label(page,locale),page_button_key(page),ICONS[page],
                                  active==page and not state.get(SERVICE_KEY),page,incremental)
        else:
            _route_button(st,tree,display_group,key+"_button",ICONS[group],selected,members[0],incremental)
    _navigation_receipt(st,tree,"fragment" if incremental else "legacy")

def _navigation_receipt(st,tree,mode):
    if not _census_enabled():return
    import json
    state=st.session_state
    revision=int(state.get("_r246b_nav_revision",0))+1
    state["_r246b_nav_revision"]=revision
    payload={"revision":revision,"app_runs":state.get("_r246b_app_runs",0),
             "page":state[NAVIGATION_KEY],"open_groups":list(state[OPEN_GROUPS]),
             "open_groups_authority":"initial-hints" if mode=="client" else "server",
             "available_pages":list(state["_r219_available_pages"]),
             "service":bool(state.get(SERVICE_KEY)),"incremental":mode!="legacy",
             "mode":mode,"fragment_invocations":state.get("_r246b_fragment_invocations",0),
             "fragment_last":state.get("_r246b_fragment_last"),
             "escalations":state.get("_r246b_escalations",0)}
    with tree.container(key="_r246b_navigation_receipt"):
        st.text(json.dumps(payload,sort_keys=True))

def _client_page_button(st,area,label,key,icon,selected,page):
    state=st.session_state
    if selected and callable(getattr(st,"fragment",None)):
        # Only the already active row is a no-op fragment; all actionable
        # destination buttons remain outside any fragment.
        @st.fragment
        def current_row():
            from time import perf_counter
            started=perf_counter()
            _nav_row(st,label,key,icon,True,None,())
            _note_navigation_fragment(st.session_state,"active-page-noop",started)
            if _census_enabled():
                import json
                state=st.session_state
                with st.container(key="_r246b_active_row_receipt"):
                    st.text(json.dumps({"page":page,"app_runs":state.get("_r246b_app_runs",0),
                        "fragment_invocations":state.get("_r246b_fragment_invocations",0),
                        "fragment_last":state.get("_r246b_fragment_last")},sort_keys=True))
        with area:current_row()
    else:
        _nav_row(area,label,key,icon,selected,_direct_route,(state,page))

def _render_client_navigation(st,area,groups):
    """Native no-event expanders; all admitted destination buttons mounted.

    Group visibility belongs to the browser. The server stores only initial
    expansion hints; route authority and scientific data never depend on them.
    """
    from .i18n import get_locale
    from .i18n.ui import group_label,page_label
    state=st.session_state
    locale=get_locale(state)
    active=state[NAVIGATION_KEY]
    service=bool(state.get(SERVICE_KEY))
    tree=area.container(key="_r220_navigation_tree")
    for group,members in groups:
        label=group_label(group,locale)
        selected=active in members and not service
        if group in EXPANDABLE:
            # The outer identity preserves the existing group test and CSS
            # contract; inner stable key is independent of locale/selection.
            shell=tree.container(key="_r219_group_"+group)
            body=shell.expander(label,expanded=group in state[OPEN_GROUPS],
                               key=climate_expander_key(state,group),
                               icon=f":material/{ICONS[group]}:",on_change="ignore")
            for page in members:
                _client_page_button(st,body,page_label(page,locale),page_button_key(page),
                                    ICONS[page],page==active and not service,page)
        else:
            _client_page_button(st,tree,label,"_r219_nav_"+group.replace(" ","_")+"_button",
                                ICONS[group],selected,members[0])
    _navigation_receipt(st,tree,"client")

def render_navigation(st,pages,area=None):
    """Full-run source admission; session-local, incrementally rendered tree."""
    area=area if area is not None else st.sidebar
    state=st.session_state
    pages=tuple(pages)

    # Native providers expose only admitted scientific pages; comparison is
    # a workspace, available once a real source or retained basket exists.
    from .measured_comparison import enabled as comparison_enabled
    if comparison_enabled():
        from .universal_comparison import navigation_available
        admitted=navigation_available(state,state.get("active_climate_file"),state.get("active_canonical_climate"))
        if admitted and "Compare Climates" not in pages:pages=(*pages,"Compare Climates")
        elif not admitted:pages=tuple(p for p in pages if p!="Compare Climates")
    if not pages:return None
    if state.get(NAVIGATION_KEY) not in pages:
        state[NAVIGATION_KEY]="Overview" if "Overview" in pages else pages[0]
    active=state[NAVIGATION_KEY]
    state["_r219_available_pages"]=pages
    groups=grouped_pages(pages)
    sync_open_groups(state,active,groups)
    mode=navigation_mode(st)
    if mode=="fragment":
        @st.fragment
        def navigation_draft():
            from time import perf_counter
            started=perf_counter()
            state=st.session_state
            admitted=tuple(state.get("_r219_available_pages",()))
            try:
                _render_navigation_tree(st,st,grouped_pages(admitted),incremental=True)
            finally:
                _note_navigation_fragment(state,"navigation-tree",started)
            if _census_enabled():
                import json
                with st.container(key="_r246b_fragment_timing"):
                    st.text(json.dumps({"invocations":state.get("_r246b_fragment_invocations",0),
                        "last":state.get("_r246b_fragment_last")},sort_keys=True))
        with area:navigation_draft()
    elif mode=="client":
        _render_client_navigation(st,area,groups)
    else:
        _render_navigation_tree(st,area,groups,incremental=False)
    return state[NAVIGATION_KEY]


def render_service(st,area,render_memory):
    """A deliberate route, not a collapsed diagnostics tree rendered on every run."""
    state=st.session_state
    def toggle():
        state[SERVICE_KEY]=not state.get(SERVICE_KEY,False)
    from .i18n.ui import ui_text
    label=ui_text(state,"nav.service")
    area.button(label,key="_r219_service_button",icon=":material/build:",on_click=toggle,
                use_container_width=True,type="tertiary")
    if not state.get(SERVICE_KEY,False):return False
    st.header(label)
    st.button(ui_text(state,"common.back_to_analysis"),key="_r219_service_back",on_click=toggle)
    from .runtime_identity import RUNTIME_BUILD_ID
    from .ui_contract import APP_RELEASE_LABEL
    from .i18n import get_locale, tr
    locale = get_locale(state)
    service_tab, about_tab = st.tabs([label, tr("about.label", locale=locale)])
    with service_tab:
        st.caption(f"{APP_RELEASE_LABEL} · runtime {RUNTIME_BUILD_ID[:12]}")
        from .measured_service import render as render_measured_service
        render_measured_service(st)
        render_memory(st)
    with about_tab:
        st.markdown(tr("about.content", locale=locale))
        st.subheader(tr("about.legal", locale=locale))
        st.write(tr("about.engineering", locale=locale))
        st.write(tr("about.independence", locale=locale))
    return True

FILTER_STORE="_r219_filter_preferences"
FILTER_KEYS=("global_data_range_mode","global_data_range_year","global_data_range_start_date",
             "global_data_range_end_date","global_data_range_start_time","global_data_range_end_time",
             "global_time_basis","global_months_hourly_source","global_hours_hourly_source",
             "global_months_monthly_source","historical_analysis_clock","historical_quality_policy",
             "historical_timeseries_resolution","historical_native_derived")

def reset_filters(state):
    for key in FILTER_KEYS:state.pop(key,None)
    state.pop(FILTER_STORE,None)

def restore_filters(state,source_start=None,source_end=None,years=()):
    # Historical clock/quality controls are read before the canonical frame is
    # built. Date-dependent controls are restored only once its bounds exist.
    for key in FILTER_KEYS:
        if source_start is None and not key.startswith("historical_"):continue
        value=state.get(key,state.get(FILTER_STORE,{}).get(key))
        if value is None:continue
        invalid=(key=="global_data_range_year" and bool(years) and value not in years)
        if key.endswith("_date") and source_start is not None:
            invalid=not source_start.date()<=value<=source_end.date()
        if invalid:state.pop(key,None)
        elif key not in state:state[key]=value

def remember_filters(state):
    saved=dict(state.get(FILTER_STORE,{}))
    saved.update({key:state[key] for key in FILTER_KEYS if key in state})
    state[FILTER_STORE]=saved

def filter_panel(st,area=None):
    area=area if area is not None else st.sidebar
    from .i18n.ui import ui_text
    panel=area.expander(ui_text(st.session_state,"common.data_filters"),expanded=False,icon=":material/calendar_month:")
    panel.button(ui_text(st.session_state,"common.reset_filters"),key="_r219_reset_filters",on_click=reset_filters,args=(st.session_state,))
    return panel

def filter_summary(panel,spec,state=None):
    if not isinstance(spec,dict):return
    from .i18n.filters import filter_summary_text
    panel.caption(filter_summary_text(state if state is not None else {},spec))

def pressure_selection(st,page,modes,*,source,default=0,mode_key=None,custom_key=None,help=None):
    """Keep the physical pressure preference persistent across page changes."""
    state=st.session_state
    store=dict(state.get(PRESSURE_STATE,{}))
    mode_key=mode_key or "_r219_"+source+"_pressure_mode"
    custom_key=custom_key or "_r219_"+source+"_custom_pressure"
    mode,custom=store.get(source,(state.get(mode_key,modes[default]),state.get(custom_key,101325.)))
    if mode not in modes:mode=modes[default]
    if page in {"Humidity and Psychrometrics","Psychrometrics"}:
        with st.expander(setting_text(st.session_state,"Psychrometric pressure"),expanded=False):
            if mode_key not in state or state[mode_key] not in modes:state[mode_key]=mode
            mode=localized_selectbox(st,state,setting_text(st.session_state,"Psychrometric pressure mode"),modes,key=mode_key,help=help,format_func=lambda value:setting_text(state,value))
            if mode=="Custom constant pressure":
                if custom_key not in state:state[custom_key]=float(custom)
                custom=st.number_input(setting_text(st.session_state,"Custom pressure [Pa]"),min_value=30000.,max_value=120000.,
                                       step=100.,key=custom_key)
            st.caption(setting_text(st.session_state,"Applies to psychrometric derivation for this climate source, including dependent design analyses."))
    store[source]=(mode,custom)
    state[PRESSURE_STATE]=store
    return mode,custom if mode=="Custom constant pressure" else None

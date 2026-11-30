"""Report-tab Atlas mode; interactive source-specific coverage and exports."""
from __future__ import annotations
from collections import Counter
from dataclasses import asdict
import hashlib
import json
import pandas as pd
import streamlit as st
from .p66_catalogue import prepare_frame,catalogue,LEVELS
from .p66_export import generate_atlas,manifest_csv,PDF_MODES,catalogue_batches
from .p66_memory import container_memory
from .p6_report_structure import CHAPTERS,concise_context

def atlas_duration_context(context,state):
    """Inherit the last valid explorer preference without creating widgets."""
    from .p4_design_charts import DESIGN_PERCENTAGES,DURATION_QUANTILE_STATE,parse_duration_percentages
    try:
        percentages=parse_duration_percentages(state.get(DURATION_QUANTILE_STATE,DESIGN_PERCENTAGES))
    except ValueError:
        percentages=DESIGN_PERCENTAGES
    return {**context,"duration quantile percentages":list(percentages)}

ATLAS_OPTIONS={"Representative":"representative","All types and aggregations":"all_types","All types, aggregations and statistics":"all_statistics","Chapter PDFs (ZIP)":"pdf_zip","Single PDF":"single_pdf","Interactive HTML by chapter (ZIP)":"html_zip","Landscape":"landscape","Portrait":"portrait","All selected diagrams":"all_selected","Selected batch":"selected_batch"}
CHAPTER_KEYS={"Overview":"nav.group.overview","Temperature":"nav.temperature","Humidity and Psychrometrics":"nav.humidity","Solar and Radiation":"nav.solar","Wind and Ventilation":"nav.wind","Sky and Daylight":"nav.sky","Precipitation and Snow":"nav.precipitation","Natural Ventilation":"nav.ventilation","Shading analysis":"nav.shading","HVAC and Passive Design":"nav.hvac","Outdoor Thermal Comfort":"nav.comfort","Time Series and Overlay":"nav.time_series","Climate Anomalies":"nav.anomalies","Compare Climates":"nav.compare","Data Quality":"nav.quality"}

def render_atlas(df,context,reference_df=None):
    from .i18n import get_locale,tr
    locale=get_locale(st.session_state)
    def msg(key,**values):return tr("atlas."+key,locale=locale,**values)
    def opt(value):return msg(ATLAS_OPTIONS[value]) if value in ATLAS_OPTIONS else value
    from .i18n.shading_integration import atlas_title,msg as shading_msg
    from .i18n.report_statistics import m as stats_msg
    def s(key):return stats_msg(key,locale)
    def chapter_name(c):return tr(CHAPTER_KEYS[c],locale=locale) if c in CHAPTER_KEYS else CHAPTERS.get(c,c)
    st.subheader(msg("title"))
    st.caption(msg("scope_note"))
    if df is None or df.empty:
        st.info(msg("empty"));return
    st.caption(concise_context(context,locale))
    from .i18n import get_locale
    context=atlas_duration_context(context,st.session_state)
    context={**context,"ige_locale":get_locale(st.session_state)}
    from .heatmap_presentation import context_from_state
    context={**context,"heatmap presentation":context_from_state(st.session_state)}
    st.caption(msg("heatmaps_note"))
    from .climate_anomalies import available as anomaly_available, MIN_REFERENCE_YEARS
    if reference_df is not None and anomaly_available(reference_df):
        years=sorted(set(reference_df.index.year))
        if len(years)>=MIN_REFERENCE_YEARS and st.checkbox(msg("anomalies"),value=False,key="r221_atlas_anomaly_enabled"):
            default=(1991,2020) if years[0]<=1991 and years[-1]>=2020 else (years[0],years[-1])
            lo,hi=st.slider(msg("anomaly_years"),int(years[0]),int(years[-1]),default,key=f"r221_atlas_anomaly_reference_{years[0]}_{years[-1]}")
            if hi-lo+1>=MIN_REFERENCE_YEARS:
                context={**context,"anomaly reference years":[int(lo),int(hi)],"anomaly quantities":anomaly_available(reference_df)}
            else:st.info(msg("anomaly_min"))
    coverage=st.radio(msg("coverage"),LEVELS,index=2,key="p66_coverage",format_func=opt)
    try:
        prepared=prepare_frame(df)
        entries=catalogue(prepared,context,coverage)
    except Exception as exc:
        st.error(msg("catalogue_error",reason=str(exc)));return
    chapters=list(dict.fromkeys(d.chapter for d in entries))
    a,b=st.columns(2)
    key="p66_chapters"
    current=st.session_state.get(key,chapters)
    st.session_state[key]=[c for c in current if c in chapters]
    if a.button(msg("select_all"),key="p66_all_chapters"):st.session_state[key]=chapters
    if b.button(msg("select_none"),key="p66_no_chapters"):st.session_state[key]=[]
    chosen=st.multiselect(msg("chapters"),chapters,key=key,format_func=chapter_name)
    selected=[d for d in entries if d.chapter in chosen]
    counts=Counter(d.status for d in selected)
    ready=counts["available"]
    a,b,c=st.columns(3)
    a.metric(msg("entries"),len(selected))
    b.metric(msg("admitted"),ready)
    c.metric(msg("unavailable"),len(selected)-ready)
    summary=[]
    for chapter in chosen:
        rows=[d for d in selected if d.chapter==chapter]
        summary.append({s("chapter"):chapter_name(chapter),s("available"):sum(d.status=="available" for d in rows),s("unavailable"):sum(d.status!="available" for d in rows)})
    st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
    with st.expander(msg("catalogue"),expanded=False):
        st.dataframe(pd.DataFrame([{s("chapter"):chapter_name(d.chapter),s("diagram"):atlas_title(d,locale),s("status"):s(d.status) if d.status in ("available","unsupported") else d.status,s("reason"):s("source_unavailable") if d.reason=="Required source quantities or temporal resolution unavailable." else d.reason} for d in selected]),hide_index=True,use_container_width=True)
    st.download_button(msg("download_catalogue"),data=manifest_csv([asdict(d) for d in selected]),file_name="atlas_catalogue.csv",mime="text/csv",key="p66_catalogue_csv")
    title=st.text_input(msg("atlas_title"),value="",placeholder=msg("title"),key="p66_title",max_chars=160) or msg("title")
    mode=st.radio(msg("organization"),PDF_MODES,index=0,key="p66_output",format_func=opt)
    a,b,c=st.columns(3)
    paper=a.radio(msg("paper"),["A4","A3"],index=1,horizontal=True,key="p66_paper")
    orientation=b.radio(msg("orientation"),["Landscape","Portrait"],horizontal=True,key="p66_orientation",format_func=opt)
    per_page=c.radio(msg("per_page"),[1,2,4],index=1,horizontal=True,key="p66_panels")
    st.caption(msg("typography_note"))
    is_html=mode==PDF_MODES[2]
    all_html=is_html and st.radio(msg("html_scope"),["All selected diagrams","Selected batch"],horizontal=True,key="p67_html_scope",format_func=opt)=="All selected diagrams"
    if not ready:return
    if all_html:
        # Include non-admitted entries in the final manifest, not in rendering.
        batch=selected;batch_number=1;batch_count=1;batch_size=ready
        st.caption(msg("full_html_note",ready=f"{ready:,}"))
    else:
        batch_size=st.selectbox(msg("batch_size"),[5,10,20,30,50],index=2,key="p66_batch_size")
        batches=catalogue_batches(selected,batch_size)
        batch_count=len(batches)
        numbers=list(range(1,batch_count+1))
        if st.session_state.get("p66_batch_number") not in numbers:st.session_state["p66_batch_number"]=1
        batch_number=st.selectbox(msg("batch"),numbers,key="p66_batch_number",
                  format_func=lambda n:msg("batch_label",n=str(n),total=str(batch_count),first=str((n-1)*batch_size+1),last=str(min(n*batch_size,ready))))
        batch=batches[batch_number-1]
        st.caption(msg("full_batch_note",ready=f"{ready:,}",batches=str(batch_count),count=str(len(batch))))
    mem=container_memory()
    if mem:st.caption(msg("memory",used=f"{mem[0]/1024**2:.0f}",limit=f"{mem[1]/1024**2:.0f}"))
    st.caption(msg("budget"))
    signature=hashlib.sha256(json.dumps([context,coverage,chosen,[d.id for d in batch],batch_number,batch_size,title,mode,paper,orientation,per_page,"mem-r3-profile",all_html],sort_keys=True,default=str).encode()).hexdigest()
    if st.session_state.get("_p66_atlas_result") and st.session_state["_p66_atlas_result"][0]!=signature:
        st.session_state.pop("_p66_atlas_result",None)
    from .memory_lifecycle import prepare_export,finish_export,cleanup,cache_pressure,memory_snapshot
    if st.button(msg("generate_html") if all_html else msg("generate_batch"),key="p66_generate",
                 on_click=prepare_export,args=(st.session_state,)):
        progress=st.progress(0,text=msg("preparing"))
        try:
            def update(i,n,label):
                progress.progress(min(100,int(100*i/max(n,1))),text=f"{i:,}/{n:,} · {label}")
            config=dict(reference_df=reference_df,title=title,paper=paper,orientation=orientation,
                        mode=mode,per_page=per_page,progress=update,coverage=coverage)
            # The click callback runs before the script reruns; loading the
            # source and catalogue may repopulate caches. Evict again at the
            # actual export boundary, preserving the live frame references.
            if cache_pressure(memory_snapshot()):
                st.session_state["_mem_perf_r4_launch_cleanup"]=cleanup(
                    st.session_state,"Immediately before Atlas launch",shared_caches=True,disk=True)
            if is_html:
                from .atlas_isolation import isolated_html_atlas
                data,manifest,metadata=isolated_html_atlas(batch,prepared,{**context,"_report_osm":True},**config)
            else:
                from .p6_static_render import session_cache_dir
                data,manifest,metadata=generate_atlas(batch,prepared,{**context,"_report_osm":True},
                                  **config,render_cache_dir=session_cache_dir(st.session_state))
            metadata["batch_number"]=batch_number
            metadata["batch_count"]=batch_count
            metadata["export_scope"]="all selected" if all_html else "selected batch"
            metadata["batch_size"]=batch_size
            st.session_state["_p66_atlas_result"]=(signature,data,manifest,metadata)
        except Exception as exc:st.error(msg("generation_error",reason=str(exc)))
        finally:
            progress.empty()
            finish_export(st.session_state)
    result=st.session_state.get("_p66_atlas_result")
    if not result or result[0]!=signature:return
    _,data,manifest,metadata=result
    n=Counter(d["status"] for d in manifest)
    if n["failed"]:st.warning(msg("failed",generated=f"{n['generated']:,}",failed=f"{n['failed']:,}"))
    elif n["generated"]:st.success(msg("generated",generated=f"{n['generated']:,}",inapplicable=f"{n['not applicable']:,}",unsupported=f"{n['unsupported']:,}"))
    else:st.warning(msg("none_generated"))
    ext="pdf" if mode=="Single PDF" else "zip"
    suffix="complete" if all_html else f"batch_{batch_number:03d}"
    if n["generated"]:
        st.download_button(msg("download"),data=data,file_name=f"climate_diagram_atlas_{suffix}.{ext}",mime="application/pdf" if ext=="pdf" else "application/zip",key="p66_download",on_click="ignore")
    st.download_button(msg("download_coverage"),data=manifest_csv(manifest),file_name=f"atlas_coverage_{suffix}.csv",mime="text/csv",key="p66_coverage_csv",on_click="ignore")
    st.download_button(msg("download_metadata"),data=json.dumps(metadata,ensure_ascii=False,indent=2,default=str).encode(),file_name="atlas_metadata.json",mime="application/json",key="p66_meta")
    diagnostic=metadata.get("execution_diagnostics")
    if diagnostic:
        with st.expander(msg("diagnostics"),expanded=False):
            st.caption(msg("sampled_memory"))
            for key,label in (("baseline_container_mib","Container before worker"),
                              ("sampled_container_peak_mib","Container sampled peak"),
                              ("sampled_worker_rss_peak_mib","Worker sampled RSS peak"),
                              ("container_after_worker_exit_mib","Container after worker exit"),
                              ("parent_rss_before_mib","Parent RSS before worker"),
                              ("parent_rss_after_transfer_mib","Parent RSS after download transfer")):
                value=diagnostic.get(key)
                if value is not None:st.caption(msg("diag_memory",label=msg(key),value=f"{value:,.0f}"))
            st.caption(msg("elapsed",seconds=f"{diagnostic['wall_seconds']:.1f}"))
            for key,label in (("worker_import_seconds","Worker import/setup"),("worker_request_load_seconds","Request deserialization"),
                              ("worker_generation_seconds","Worker generation"),("outer_residual_seconds","Other worker lifecycle / transfer time")):
                value=diagnostic.get(key)
                if value is not None:st.caption(msg("diag_seconds",label=msg(key),value=f"{value:.3f}"))
    profile=metadata.get("atlas_profile")
    if profile:
        with st.expander(msg("profiling"),expanded=False):
            st.caption(msg("profile_note"))
            st.caption(msg("profile_scope",wall=f"{profile['wall_seconds']:.3f}",residual=f"{profile['unattributed_seconds']:.3f}"))
            phases=pd.DataFrame([{"Phase":key,"Seconds":value,"Calls":profile["phase_calls"].get(key,0)}
                                 for key,value in profile["exclusive_phase_seconds"].items()]).sort_values("Seconds",ascending=False)
            st.dataframe(phases,hide_index=True,use_container_width=True)
            rows=[{**{key:row[key] for key in ("id","title","chapter","kind","status","wall_seconds","unattributed_seconds")},
                   **{"phase."+key:value for key,value in row["phase_seconds"].items()}} for row in profile["diagrams"]]
            if rows:
                detail=pd.DataFrame(rows).sort_values("wall_seconds",ascending=False)
                st.caption(msg("slowest"))
                st.dataframe(detail[["title","kind","status","wall_seconds"]].head(20),hide_index=True,use_container_width=True)
                st.download_button(msg("timings_csv"),data=detail.to_csv(index=False).encode("utf-8-sig"),
                                   file_name="atlas_phase_timings.csv",mime="text/csv",key="p66_timing_csv",on_click="ignore")
            st.caption(msg("reuse"))
            st.json(profile["cache"],expanded=False)
            st.caption(msg("utci_reuse"))
            st.json(profile["utci"],expanded=False)
            st.caption(msg("payload_peaks"))
            st.json(profile["estimated_cache_peak_bytes"],expanded=False)
    with st.expander(msg("outcomes"),expanded=bool(n["failed"])):
        st.dataframe(pd.DataFrame([{"Diagram":d["title"],"Status":d["status"],"Reason":d["reason"]} for d in manifest]),hide_index=True,use_container_width=True)
    def release_atlas():
        st.session_state.pop("_p66_atlas_result",None)
        cleanup(st.session_state,"Atlas download released")
    st.button(msg("release"),key="p66_release",on_click=release_atlas)

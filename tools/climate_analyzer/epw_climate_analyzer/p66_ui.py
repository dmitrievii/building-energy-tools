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

def render_atlas(df,context,reference_df=None):
    st.subheader("Comprehensive Diagram Atlas")
    st.caption("Independent of the curated report basket. Enumerate supported diagrams, their discrete aggregations and statistics. Reference values are fixed for continuous settings; no unlimited parameter sweep.")
    if df is None or df.empty:
        st.info("Load climate data and select a nonempty Data filter.");return
    st.caption(concise_context(context))
    from .i18n import get_locale
    context=atlas_duration_context(context,st.session_state)
    context={**context,"ige_locale":get_locale(st.session_state)}
    from .heatmap_presentation import context_from_state
    context={**context,"heatmap presentation":context_from_state(st.session_state)}
    st.caption("Heat maps: labelled contours for eligible continuous grids; discrete grids retain tiles.")
    from .climate_anomalies import available as anomaly_available, MIN_REFERENCE_YEARS
    if reference_df is not None and anomaly_available(reference_df):
        years=sorted(set(reference_df.index.year))
        if len(years)>=MIN_REFERENCE_YEARS and st.checkbox("Include historical climate anomalies",value=False,key="r221_atlas_anomaly_enabled"):
            default=(1991,2020) if years[0]<=1991 and years[-1]>=2020 else (years[0],years[-1])
            lo,hi=st.slider("Atlas anomaly reference years",int(years[0]),int(years[-1]),default,key=f"r221_atlas_anomaly_reference_{years[0]}_{years[-1]}")
            if hi-lo+1>=MIN_REFERENCE_YEARS:
                context={**context,"anomaly reference years":[int(lo),int(hi)],"anomaly quantities":anomaly_available(reference_df)}
            else:st.info("Select at least three reference years to include anomaly diagrams.")
    coverage=st.radio("Coverage",LEVELS,index=2,key="p66_coverage")
    try:
        prepared=prepare_frame(df)
        entries=catalogue(prepared,context,coverage)
    except Exception as exc:
        st.error(f"Cannot build atlas catalogue: {exc}");return
    chapters=list(dict.fromkeys(d.chapter for d in entries))
    a,b=st.columns(2)
    key="p66_chapters"
    current=st.session_state.get(key,chapters)
    st.session_state[key]=[c for c in current if c in chapters]
    if a.button("Select all chapters",key="p66_all_chapters"):st.session_state[key]=chapters
    if b.button("Deselect all chapters",key="p66_no_chapters"):st.session_state[key]=[]
    chosen=st.multiselect("Chapters",chapters,key=key,format_func=lambda c:CHAPTERS.get(c,c))
    selected=[d for d in entries if d.chapter in chosen]
    counts=Counter(d.status for d in selected)
    ready=counts["available"]
    a,b,c=st.columns(3)
    a.metric("Catalogue entries",len(selected))
    b.metric("Admitted diagrams",ready)
    c.metric("Unavailable / not registered",len(selected)-ready)
    summary=[]
    for chapter in chosen:
        rows=[d for d in selected if d.chapter==chapter]
        summary.append({"Chapter":CHAPTERS.get(chapter,chapter),"Available":sum(d.status=="available" for d in rows),"Unavailable":sum(d.status!="available" for d in rows)})
    st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
    with st.expander("Full visualization catalogue and availability",expanded=False):
        st.dataframe(pd.DataFrame([{"Chapter":CHAPTERS.get(d.chapter,d.chapter),"Diagram":d.title,"Status":d.status,"Reason":d.reason} for d in selected]),hide_index=True,use_container_width=True)
    st.download_button("Download catalogue CSV",data=manifest_csv([asdict(d) for d in selected]),file_name="atlas_catalogue.csv",mime="text/csv",key="p66_catalogue_csv")
    title=st.text_input("Atlas title",value="Comprehensive Diagram Atlas",key="p66_title",max_chars=160)
    mode=st.radio("Output organization",PDF_MODES,index=0,key="p66_output")
    a,b,c=st.columns(3)
    paper=a.radio("Paper",["A4","A3"],index=1,horizontal=True,key="p66_paper")
    orientation=b.radio("Orientation",["Landscape","Portrait"],horizontal=True,key="p66_orientation")
    per_page=c.radio("Diagrams per PDF page",[1,2,4],index=1,horizontal=True,key="p66_panels")
    st.caption("Full 11 pt graph and body typography. Complex diagrams and long interpretations automatically receive a full page or continuation page; the requested panel count is a maximum.")
    is_html=mode==PDF_MODES[2]
    all_html=is_html and st.radio("HTML export scope",["All selected diagrams","Selected batch"],horizontal=True,key="p67_html_scope")=="All selected diagrams"
    if not ready:return
    if all_html:
        # Include non-admitted entries in the final manifest, not in rendering.
        batch=selected;batch_number=1;batch_count=1;batch_size=ready
        st.caption(f"Full selection: {ready:,} admitted diagrams. One ZIP contains all generated chapter HTML files and the complete coverage manifest. Extract the ZIP before opening index.html.")
    else:
        batch_size=st.selectbox("Diagrams per export batch",[5,10,20,30,50],index=2,key="p66_batch_size")
        batches=catalogue_batches(selected,batch_size)
        batch_count=len(batches)
        numbers=list(range(1,batch_count+1))
        if st.session_state.get("p66_batch_number") not in numbers:st.session_state["p66_batch_number"]=1
        batch_number=st.selectbox("Export batch",numbers,key="p66_batch_number",
                  format_func=lambda n:f"Batch {n} / {batch_count} · diagrams {(n-1)*batch_size+1}–{min(n*batch_size,ready)}")
        batch=batches[batch_number-1]
        st.caption(f"Full selection: {ready:,} admitted diagrams in {batch_count} batches. This request generates {len(batch)} diagrams only. Download each batch before generating the next; all catalogue entries remain selectable. The catalogue CSV describes the entire selection; generation outcomes describe this batch only.")
    mem=container_memory()
    if mem:st.caption(f"Container memory: {mem[0]/1024**2:.0f} / {mem[1]/1024**2:.0f} MiB.")
    st.caption("32 MiB output budget per download. HTML runs in a disposable, memory-monitored process without Chromium. If worker launch admission fails, clean unused caches; smaller batches do not bypass the fixed launch reserve. Smaller batches can help with memory or size failures during generation.")
    signature=hashlib.sha256(json.dumps([context,coverage,chosen,[d.id for d in batch],batch_number,batch_size,title,mode,paper,orientation,per_page,"mem-r3-profile",all_html],sort_keys=True,default=str).encode()).hexdigest()
    if st.session_state.get("_p66_atlas_result") and st.session_state["_p66_atlas_result"][0]!=signature:
        st.session_state.pop("_p66_atlas_result",None)
    from .memory_lifecycle import prepare_export,finish_export,cleanup,cache_pressure,memory_snapshot
    if st.button("Generate complete HTML atlas" if all_html else "Generate selected batch",key="p66_generate",
                 on_click=prepare_export,args=(st.session_state,)):
        progress=st.progress(0,text="Preparing diagrams")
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
        except Exception as exc:st.error("Atlas generation not completed: "+str(exc))
        finally:
            progress.empty()
            finish_export(st.session_state)
    result=st.session_state.get("_p66_atlas_result")
    if not result or result[0]!=signature:return
    _,data,manifest,metadata=result
    n=Counter(d["status"] for d in manifest)
    if n["failed"]:st.warning(f"{n['generated']:,} diagrams generated; {n['failed']:,} failed. See coverage manifest.")
    elif n["generated"]:st.success(f"{n['generated']:,} diagrams generated; {n['not applicable']:,} have no qualifying observations; {n['unsupported']:,} unsupported/not registered.")
    else:st.warning("No diagrams were generated; see coverage manifest.")
    ext="pdf" if mode=="Single PDF" else "zip"
    suffix="complete" if all_html else f"batch_{batch_number:03d}"
    if n["generated"]:
        st.download_button("Download atlas",data=data,file_name=f"climate_diagram_atlas_{suffix}.{ext}",mime="application/pdf" if ext=="pdf" else "application/zip",key="p66_download",on_click="ignore")
    st.download_button("Download final coverage CSV",data=manifest_csv(manifest),file_name=f"atlas_coverage_{suffix}.csv",mime="text/csv",key="p66_coverage_csv",on_click="ignore")
    st.download_button("Download atlas metadata",data=json.dumps(metadata,ensure_ascii=False,indent=2,default=str).encode(),file_name="atlas_metadata.json",mime="application/json",key="p66_meta")
    diagnostic=metadata.get("execution_diagnostics")
    if diagnostic:
        with st.expander("Export execution diagnostics",expanded=False):
            st.caption("Sampled memory; short-lived peaks between samples may be missed. Container memory is shared.")
            for key,label in (("baseline_container_mib","Container before worker"),
                              ("sampled_container_peak_mib","Container sampled peak"),
                              ("sampled_worker_rss_peak_mib","Worker sampled RSS peak"),
                              ("container_after_worker_exit_mib","Container after worker exit"),
                              ("parent_rss_before_mib","Parent RSS before worker"),
                              ("parent_rss_after_transfer_mib","Parent RSS after download transfer")):
                value=diagnostic.get(key)
                if value is not None:st.caption(f"{label}: {value:,.0f} MiB")
            st.caption(f"Elapsed time: {diagnostic['wall_seconds']:.1f} s")
            for key,label in (("worker_import_seconds","Worker import/setup"),("worker_request_load_seconds","Request deserialization"),
                              ("worker_generation_seconds","Worker generation"),("outer_residual_seconds","Other worker lifecycle / transfer time")):
                value=diagnostic.get(key)
                if value is not None:st.caption(f"{label}: {value:.3f} s")
    profile=metadata.get("atlas_profile")
    if profile:
        with st.expander("Atlas phase profiling",expanded=False):
            st.caption("Exclusive wall time: nested stages are subtracted from their parents. Figure/analysis residual includes uninstrumented analytical and plotting operations.")
            st.caption(f"Profiled generation scope: {profile['wall_seconds']:.3f} s; unattributed: {profile['unattributed_seconds']:.3f} s.")
            phases=pd.DataFrame([{"Phase":key,"Seconds":value,"Calls":profile["phase_calls"].get(key,0)}
                                 for key,value in profile["exclusive_phase_seconds"].items()]).sort_values("Seconds",ascending=False)
            st.dataframe(phases,hide_index=True,use_container_width=True)
            rows=[{**{key:row[key] for key in ("id","title","chapter","kind","status","wall_seconds","unattributed_seconds")},
                   **{"phase."+key:value for key,value in row["phase_seconds"].items()}} for row in profile["diagrams"]]
            if rows:
                detail=pd.DataFrame(rows).sort_values("wall_seconds",ascending=False)
                st.caption("Slowest diagrams (full table available as CSV)")
                st.dataframe(detail[["title","kind","status","wall_seconds"]].head(20),hide_index=True,use_container_width=True)
                st.download_button("Download Atlas phase timings CSV",data=detail.to_csv(index=False).encode("utf-8-sig"),
                                   file_name="atlas_phase_timings.csv",mime="text/csv",key="p66_timing_csv",on_click="ignore")
            st.caption("Shared calculation reuse (counts)")
            st.json(profile["cache"],expanded=False)
            st.caption("UTCI work and exact-state reuse")
            st.json(profile["utci"],expanded=False)
            st.caption("Estimated retained payload peaks (bytes)")
            st.json(profile["estimated_cache_peak_bytes"],expanded=False)
    with st.expander("Generation outcomes",expanded=bool(n["failed"])):
        st.dataframe(pd.DataFrame([{"Diagram":d["title"],"Status":d["status"],"Reason":d["reason"]} for d in manifest]),hide_index=True,use_container_width=True)
    def release_atlas():
        st.session_state.pop("_p66_atlas_result",None)
        cleanup(st.session_state,"Atlas download released")
    st.button("Release generated atlas",key="p66_release",on_click=release_atlas)

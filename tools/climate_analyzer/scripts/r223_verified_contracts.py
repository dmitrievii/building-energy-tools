"""Narrow reviewed contracts; exact source binding, not blanket exemptions.

Dynamic callback wiring and figure presentation are separate from overall
linguistic/runtime admission. Unknown provider content remains a review item.
"""
import hashlib

# Exact reviewed F-Q8 source and regression test blobs; any change invalidates
# these contracts pending explicit re-review. Git blob hashes include all bytes.
PROGRESS={
    "epw_climate_analyzer/i18n/provider.py":"9ff6b227853635622b4b036b9bf1f307df4a16e8",
    "tests/test_i18n_fq8.py":"8e87bda77a8eceba65adb2a8ee7735a6c5818499",
    "epw_climate_analyzer/point_interpolation.py":"de6f7225666a09ba8da90b25491785e75fcecd76",
    "epw_climate_analyzer/future_selected.py":"0637401098af10787350a9fa94d44cbbc6614041",
    "epw_climate_analyzer/future_point_reference.py":"9dfc067bda48fc14a0232d965e13d2f3f844588e",
    "epw_climate_analyzer/engine/f1_sources.py":"0fd165ed4877e418dd9254506820723f870efafe",
    "epw_climate_analyzer/engine_application.py":"cdabdb1d59622e6113d6780890de29f4a56a22de",
}
CALLBACKS={
    "epw_climate_analyzer/future_selected_ui.py":("e61b07df487ec505c356e5f3643dbb8f4c1bba79","display"),
    "epw_climate_analyzer/point_interpolation_ui.py":("71005e844c03c435995b5614339a72ef27b0c009","display"),
    "epw_climate_analyzer/engine_ui.py":("80d561a3694b02b3514267faf8d5830997ad93d4","display_message"),
}
FIGURE={
    "epw_climate_analyzer/i18n/design.py":"a77e58d97d2895b39f4a96c43d8d9523db3af29a",
    "epw_climate_analyzer/i18n/formatting.py":"ccebaea58b8b9d19d6a29423b564d35ab937521d",
    "tests/test_i18n_design.py":"265b350ac0008575d3bc28c65cf8b67573902801",
}
FIGURE_EXPRESSION="fig.update_xaxes(ticktext=[format_date(pd.Timestamp(v), locale=locale, include_year=True) for v in axis.tickvals])"

def blob(path):
    try:data=path.read_bytes()
    except OSError:return None
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()

def exact(root,expected):
    return all(blob(root/path)==sha for path,sha in expected.items())

def verified_contract_sites(root,inventory,catalogs,schema):
    ui=[];figures=[]
    # Only the exact callback sink is reviewed. This does not claim that
    # every arbitrary callback value is translated; the fallback remains open
    # as a separate residual dynamic-provider review.
    keys=["provider.progress_"+v for v in ("donor","station_batch","batch_start","batch_complete",
        "retry","split","admitted","reference_check","reference_resume","station_reference","nasa_catalogue","nasa_point")]
    catalog_ok=all(k in schema and all(isinstance(c.get(k),str) and c[k].strip() for c in catalogs.values()) for k in keys)
    if catalog_ok and exact(root,PROGRESS):
        for path,(sha,expression) in CALLBACKS.items():
            if not exact(root,{path:sha}):continue
            hits=[site for site in inventory["ui_sites"] if site["file"]==path and site["function"]=="progress"
                  and site["call"]=="write" and site["expression"]==expression]
            if len(hits)==1:
                ui.append({"site":hits[0],"disposition":"localized_verified",
                    "evidence":"Exact reviewed F-Q8 callback wiring and producer/test blob identities; known progress grammar and canonical field preservation verified by test_i18n_fq8. Opaque external fallback remains independently unreviewed; no general linguistic/runtime approval."})
    if exact(root,FIGURE):
        hits=[site for site in inventory["figure_label_sites"] if site["file"]=="epw_climate_analyzer/i18n/design.py"
              and site["function"]=="window_display" and site["expression"]==FIGURE_EXPRESSION]
        if len(hits)==1:
            figures.append({"site":hits[0],"disposition":"localized_verified",
                "evidence":"Exact F-Q8 window_display and locale formatter/test blobs; test_multiyear_window_tick_labels verifies all four locale tick labels and physical array parity. Only this ticktext expression is admitted."})
    return ui,figures

def route_scope(site):
    # This is worklist prioritization only. No disposition is granted by
    # function/file name; all candidates stay in the denominator.
    if site.get("file")=="epw_climate_analyzer/engine_ui.py" and site.get("function") in {
            "render_engine_research_examples","render_engine_analysis"}:
        return "legacy_research_route_review"
    if site.get("file","").startswith("epw_climate_analyzer/source_parity_"):
        return "canonical_runtime_or_wrapper_review"
    if site.get("file","").startswith("epw_climate_analyzer/i18n/"):
        return "presentation_adapter_review"
    return "public_or_unclassified_review"


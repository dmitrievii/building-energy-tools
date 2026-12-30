"""Quick UI; no network, automatic bounded local coverage lookup."""
from .i18n.provider import provider_text, provider_message
from .engine.f1_base import admit_uploaded_epw
from .engine.f27_tiles import point, SCENARIOS, PERIODS, CoverageMissing, json_bytes
from .future_quick import run_quick
from hashlib import sha256


def render_quick(st, activate, bases):
    def tr(value):
        return provider_text(st.session_state,value)
    st.subheader(tr("Quick future climate"))
    st.caption(tr("Temperature-only scenario; relative humidity is retained and dew point recalculated. Other weather fields are inherited."))
    active=st.session_state.get("active_climate_file")
    choices=(["ACTIVE"] if active is not None else [])+list(bases)+["UPLOAD"]
    if st.session_state.get("ige_f27_base") not in choices:
        st.session_state.pop("ige_f27_base",None)
    def label(value):
        if value=="ACTIVE": return tr("Currently loaded / found EPW")
        if value=="UPLOAD": return tr("Upload a base EPW")
        return bases[value][0].request.label
    choice=st.selectbox(tr("Selected annual base"),choices,format_func=label,key="ige_f27_base")
    base=None
    try:
        if choice in bases:
            base=bases[choice][0]
        else:
            body=None
            if choice=="UPLOAD":
                upload=st.file_uploader(tr("Base EPW"),type=["epw"],key="ige_f27_upload")
                if upload is not None: body=upload.getvalue()
            else:
                body=active.payload
            if body is not None:
                # A representative weather pattern is deliberately not
                # asserted to be a normal of the model's reference years.
                base=admit_uploaded_epw(body,calendar_kind="REPRESENTATIVE_YEAR")
    except (ValueError,TypeError,UnicodeError) as exc:
        st.error(str(exc))
    columns=st.columns(2)
    scenario=columns[0].selectbox(tr("SSP scenario"),SCENARIOS,index=1,key="ige_f27_ssp")
    period=columns[1].selectbox(tr("Target year"),list(PERIODS),index=1,key="ige_f27_period")
    st.caption(tr("Model baseline: 1995–2014. The selected EPW is a weather pattern, not assumed to be a climate normal of that period."))
    signal=None
    if base is not None:
        from .climate_maps import render_source_map
        lat,lon=base.identity["signal_site"]
        render_source_map(st,lat,lon,base.location.elevation_m,[],key="f27_quick_"+base.sha256[:12])
        try:
            signal=point(base.identity["signal_site"],scenario,period)
        except (CoverageMissing,ValueError,OSError,KeyError) as exc:
            st.warning(tr("No verified Quick tile for this request. Select Advanced to use the original NASA workflow."))
            with st.expander(tr("Source diagnostic")):
                st.code(str(exc))
        else:
            st.caption(provider_message(st.session_state,"f27_coverage",complete=signal["complete_cells"],total=signal["grid_cells"]))
            st.caption(str(signal["grid_cell"]))
    else:
        st.info(tr("Choose an admitted annual base to display its location and sources on the map."))
    identity=(base.sha256,sha256(json_bytes(signal)).hexdigest()) if base is not None and signal is not None else None
    if st.button(tr("Build future climate from this base"),disabled=identity is None,key="ige_f27_build",type="primary"):
        try:
            product=run_quick(base,signal)
            st.session_state["ige_f27_completed"]=(identity,product)
            st.session_state.pop("ige_f27_error",None)
        except (ValueError,TypeError,KeyError,RuntimeError) as exc:
            st.session_state["ige_f27_error"]=str(exc)
    if st.session_state.get("ige_f27_error"):
        st.error(st.session_state["ige_f27_error"])
    completed=st.session_state.get("ige_f27_completed")
    if completed:
        previous,product=completed
        if previous!=identity:
            st.warning(tr("The downloads belong to the previous completed base and climate request."))
        st.write(product.dataset.display_name)
        if st.button(tr("Explore this future climate"),key="ige_f27_explore",type="primary"):
            st.session_state["ige_engine_completed_product"]=product
            activate(product.dataset);st.rerun()
        from .engine_ui import _downloads
        _downloads(st,product)
        with st.expander(tr("Data Quality")):
            st.json(product.report)

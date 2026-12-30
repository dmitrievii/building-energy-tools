"""F1 explicit base choice; no data requests on map edits, uploads or rerenders."""
from __future__ import annotations
from .i18n.provider import provider_text, provider_message, provider_progress
from .i18n import get_locale
from .i18n.formatting import format_number

from hashlib import sha256

from .engine.f26_epw_reference import inspect_reference
from .engine.f1_base import admit_base, admit_uploaded_epw, COLLOCATED, BUCK, epw_reference
from .engine import f26_production as f26b
from .engine.f1_sources import SignalRequest, admit_nex_packet, MAX_PACKET, SCENARIOS, SCENARIO_LABELS
from .engine_application import EngineProduct
from .future_selected import base_from_engine, base_from_point, run_selected_future
from .future_point_reference import POINT_LABEL, POINT_MODE, POINT_GAP_LABEL, POINT_GAP_MODE, point_reference_spec

PRODUCT_KEY = "ige_f1_completed_product"
REQUEST_KEY = "ige_f1_completed_identity"


def _session_bases(st):
    """Keep original bases available after exploring their future product."""
    saved = dict(st.session_state.get("ige_f1_base_candidates", {}))
    def add(label, factory, sources):
        try:
            base = factory(); saved[base.sha256] = (base, sources)
        except (ValueError, KeyError, TypeError) as exc:
            st.warning(provider_message(st.session_state,"f1_not_admitted",label=provider_text(st.session_state,label),reason=exc))
    engine = st.session_state.get("ige_engine_completed_product")
    if isinstance(engine, EngineProduct) and engine.report.get("calendar_mode") == "historical" and not engine.report.get("product_kind"):
        add("Completed background", lambda: base_from_engine(engine), {"selected_base.sources.zip": engine.files["sources.zip"]})
    point = st.session_state.get("ige_s1_point_product")
    if point is not None and "climate.epw" in getattr(point, "files", {}):
        add("Completed point year", lambda: base_from_point(point), {"selected_point.zip": point.archive})
    station = st.session_state.get("ige_h1_station_year_product")
    if station is not None and "climate.epw" in getattr(station, "files", {}):
        add("Completed station year", lambda: admit_base(station.files["climate.epw"], calendar_kind="ACTUAL_YEAR", pressure_contract=COLLOCATED,
            water_curve=BUCK, source_kind="IGE_H1_STATION_YEAR", provenance={"source_admission": station.report}),
            {"selected_station.sources.zip": station.files["sources.zip"]})
    saved = dict(list(saved.items())[-8:])
    st.session_state["ige_f1_base_candidates"] = saved
    return saved


def render_future_source(st, activate):
    from .future_quick_ui import render_quick
    modes = ["Quick", "Advanced"]
    mode = st.radio(provider_text(st.session_state, "Future climate method"), modes, horizontal=True,
                    key="ige_f27_mode", format_func=lambda value: provider_text(st.session_state,value))
    if mode == "Quick":
        render_quick(st, activate, _session_bases(st))
    else:
        render_advanced_future(st, activate)


def render_advanced_future(st, activate):
    locale=get_locale(st.session_state)
    def n(value,decimals=0,grouping=False):return format_number(value,locale=locale,decimals=decimals,grouping=grouping)
    def m(key,**fields):return provider_message(st.session_state,key,**fields)
    st.subheader(provider_text(st.session_state, "Future climate from a selected base"))
    st.write(provider_text(st.session_state, "Choose a complete annual weather pattern and its local climate reference. NASA monthly climate changes are applied to that reference while retaining the selected pattern's event sequence."))
    bases = _session_bases(st)
    active = st.session_state.get("active_climate_file")
    choices = (["ACTIVE_EPW"] if active is not None else []) + list(bases) + ["UPLOAD_EPW"]
    if st.session_state.get("ige_f1_base_choice") not in choices:
        st.session_state.pop("ige_f1_base_choice", None)
    def label(key):
        if key == "ACTIVE_EPW": return provider_text(st.session_state,"Currently loaded / found EPW")
        if key == "UPLOAD_EPW": return provider_text(st.session_state,"Upload a base EPW")
        b = bases[key][0]
        kind = {"IGE_B0_BACKGROUND": "Grid background", "IGE_S1_INTERPOLATED_POINT": "Interpolated point",
                "IGE_H1_STATION_YEAR": "Observed station year"}.get(b.identity["source_kind"], "EPW base")
        return f"{b.request.label} · {b.request.year} · {provider_text(st.session_state,kind)}"
    map_column, selection_column = st.columns([2, 1])
    choice = selection_column.selectbox(provider_text(st.session_state, "Selected annual base"), choices, format_func=label, key="ige_f1_base_choice")
    base, retained, errors = None, {}, []
    body = None
    documented_period = None
    metadata = {}
    manual_evidence = ""
    advanced = st.expander(provider_text(st.session_state, "Advanced settings"), expanded=False)
    if choice in bases:
        base, retained = bases[choice]
        st.caption(provider_text(st.session_state,"The selected completed product supplies its own pressure and water conventions; its original EPW is retained unchanged."))
        if base.identity["source_kind"] == "IGE_H1_STATION_YEAR":
            st.caption(provider_text(st.session_state,"The station method uses Buck liquid-water humidity and the published pressure level as a collocated proxy. Unconfirmed sensor heights remain recorded in the source report."))
    else:
        if choice == "UPLOAD_EPW":
            upload = st.file_uploader(provider_text(st.session_state, "Base EPW"), type=["epw"], key="ige_f1_base_upload")
            if upload is not None: body = upload.getvalue()
        else:
            active = st.session_state.get("active_climate_file")
            if active is not None: body = active.payload
            else: st.info(provider_text(st.session_state,"Load / find an EPW first, upload one here, or complete a historical background / S1 point year."))
        if body is not None:
            try:
                metadata = inspect_reference(body)
                documented_period = metadata.get("reference_window")
            except (ValueError, TypeError, UnicodeError) as exc:
                errors.append(str(exc))
        if metadata.get("representative"):
            kind = "Representative / typical year"
            advanced.caption(provider_text(st.session_state, kind))
        else:
            kind = advanced.selectbox(provider_text(st.session_state, "Base chronology"), ["Representative / typical year", "Actual observed year"], key="ige_f1_calendar", format_func=lambda value: provider_text(st.session_state,value))
        if body is not None:
            sidecar = advanced.file_uploader(provider_text(st.session_state, "Optional hourly RAIN verification (one value in m/h per line)"), type=["rain","txt"], key="ige_f26_hourly_rain_"+sha256(body).hexdigest()[:16], help=provider_text(st.session_state, "Optional verification only; the original EPW remains unchanged."))
            if not errors:
                try:
                    raw = sidecar.getvalue() if sidecar is not None else None
                    base = admit_uploaded_epw(body, calendar_kind="REPRESENTATIVE_YEAR" if kind.startswith("Representative") else "ACTUAL_YEAR", rain_sidecar=raw)
                    if raw is not None:
                        retained["selected_base.hourly.rain"] = raw
                except (ValueError, TypeError, UnicodeError) as exc:
                    errors.append(str(exc))
    from .climate_maps import render_source_map, grid_markers, donor_markers
    if base is not None:
        rounding = base.identity.get("source_rounding_admission")
        if rounding:
            st.warning(m("f1_rounding",hours=rounding["hours"]))
        provenance = base.identity.get("source_provenance", {})
        assumptions = provenance.get("scientific_assumptions")
        if assumptions:
            with st.expander(provider_text(st.session_state, "Data Quality")):
                st.caption(provider_text(st.session_state, "EPW humidity uses RH over liquid water (Murphy–Koop); source dew point is retained."))
                st.caption(provider_text(st.session_state, "EPW pressure is used unchanged as a collocated proxy; sensor height is unconfirmed."))
                st.caption(provider_text(st.session_state, "Positive precipitation depth with zero duration is assumed hourly without changing any source amounts."))
                rain = base.identity.get("rain_period_admission")
                if rain:
                    st.json(rain)
                st.caption(provider_text(st.session_state, "Model total-precipitation changes scale liquid rain only if total precipitation is unavailable; snowfall and total precipitation remain unknown."))
        markers = grid_markers({"source_geometry": provenance.get("geometry", {})})
        markers += donor_markers(provenance.get("donor_admission", []))
        signal_lat, signal_lon = base.identity["signal_site"]
        with map_column:
            render_source_map(st, signal_lat, signal_lon, base.location.elevation_m,
                              markers, key="future_base_"+base.sha256[:12])
        with selection_column:
            st.write(m("f1_lat",value=n(base.location.latitude,5)))
            st.write(m("f1_lon",value=n(base.location.longitude,5)))
            st.write(m("f1_height",value=n(base.location.elevation_m,2)))
            if (signal_lat, signal_lon) != (base.location.latitude, base.location.longitude):
                st.caption(m("f1_signal_point",lat=n(signal_lat,5),lon=n(signal_lon,5)))
            st.caption(provider_text(st.session_state,"The base fixes the location and elevation. Choose or generate another historical base to change them."))
    else:
        with map_column:
            st.info(provider_text(st.session_state,"Choose an admitted annual base to display its location and sources on the map."))
    cols = st.columns(2)
    cols[0].selectbox(provider_text(st.session_state,"GCM / member"), ["CanESM5 / r1i1p1f1"], key="ige_f1_model")
    scenario = cols[1].selectbox(provider_text(st.session_state,"SSP scenario"), SCENARIOS, index=1, format_func=lambda v:provider_text(st.session_state,SCENARIO_LABELS[v]), key="ige_f1_ssp",
        help=provider_text(st.session_state,"SSP describes a socioeconomic and emissions pathway. The final number is approximate radiative forcing in W/m² in 2100, not a temperature increase or a probability."))
    st.caption(provider_text(st.session_state,"All four NASA NEX-GDDP-CMIP6 Tier-1 SSPs can be requested for CanESM5 / r1i1p1f1. Each request must pass the original-source, calendar and variable-definition checks before export. The retained full-year replay covers SSP2-4.5; the other pathways are not independently qualified by that example."))
    with st.expander(provider_text(st.session_state, "What do the SSP scenarios mean?")):
        st.write(provider_text(st.session_state,"SSP1-2.6: sustainability with low emissions. SSP2-4.5: an intermediate pathway. SSP3-7.0: regional rivalry with high emissions. SSP5-8.5: fossil-fuel-intensive development with very high emissions. These are alternative conditional futures; none is assigned a probability here."))
        st.write(provider_text(st.session_state,"The number indicates approximate radiative forcing by 2100 relative to pre-industrial conditions. Local warming depends on model, location and period. SSP1-1.9 and other CMIP6 experiments are not part of the four-scenario NEX product used here."))
        st.caption(provider_text(st.session_state,"NASA source documentation: https://www.nasa.gov/ames/earth-science/nasa-earth-exchange-nex/gddp/downscaled-climate-projections-nex-gddp-cmip6/"))
    target = int(st.number_input(provider_text(st.session_state, "Target year"), 2024, 2091, 2050, key="ige_f22_target_year"))
    if base is not None and base.calendar_kind == "REPRESENTATIVE_YEAR":
        documented_period = base.identity.get("source_provenance", {}).get("reference_window") or documented_period
    if documented_period:
        r0, r1 = documented_period
        st.caption(m("f26_reference_bound",first=r0,last=r1))
    else:
        c = advanced.columns(2)
        r0 = int(c[0].number_input(provider_text(st.session_state, "Reference first year"), 1950, 2025, 2002, key="ige_f1_ref_first"))
        r1 = int(c[1].number_input(provider_text(st.session_state, "Reference last year"), 1950, 2025, 2014, key="ige_f1_ref_last"))
        if body is not None and kind.startswith("Representative") and not metadata.get("reference_window"):
            manual_evidence = advanced.text_input(provider_text(st.session_state,"Evidence for the local reference period (provider, file documentation or source record)"),key="ige_f26_manual_period_evidence").strip()
    f0, f1 = target - 10, target + 9
    st.caption(f"Climate window: {f0}–{f1}")
    st.caption(provider_text(st.session_state,"Both climate windows require 10–30 complete years. If the reference extends beyond 2014, the model reference uses the chosen SSP from 2015 onward."))
    # Public morphing uses only the selected base and automatically admitted
    # source references. An undocumented EPW period is not a climate normal.
    mode = "UNADMITTED"
    reference_base, evidence = None, ""
    if base is not None:
        if base.identity["source_kind"] == "IGE_B0_BACKGROUND":
            mode = "Same-chain multi-year background reference"
        else:
            try:
                point_reference_spec(base, (r0, r1))
            except (ValueError, KeyError, TypeError):
                if base.calendar_kind == "REPRESENTATIVE_YEAR":
                    provenance = base.identity.get("source_provenance", {})
                    if provenance.get("reference_window") == [r0, r1] and provenance.get("period_evidence"):
                        evidence = str(provenance["period_evidence"])
                        mode = "Selected representative base"
                    elif manual_evidence and not documented_period:
                        evidence = manual_evidence
                        mode = "Selected representative base"
            else:
                mode = POINT_LABEL
        if mode == "UNADMITTED":
            errors.append(provider_text(st.session_state,"A compatible local reference EPW is required."))
    # Automatic public workflow; the core still requires explicit policy and uses
    # actual total precipitation whenever both sources provide it.
    liquid_proxy = True
    source_mode = advanced.selectbox(provider_text(st.session_state, "NASA sources"), ["Acquire original data / reuse matching completed request", "Use a saved original NASA source packet"], key="ige_f1_nasa_source_mode", format_func=lambda value: provider_text(st.session_state,value))
    source_upload = st.file_uploader(provider_text(st.session_state, "Original F1 NASA source ZIP"), type=["zip"], key="ige_f1_nasa_upload") if source_mode.startswith("Use") else None
    nex_packet = source_upload.getvalue() if source_upload is not None else None
    nex_sha = sha256(nex_packet).hexdigest() if nex_packet is not None else None
    request, identity = None, None
    if base is not None:
        st.write(m("f1_selected_base",lat=n(base.location.latitude,5),lon=n(base.location.longitude,5),height=n(base.location.elevation_m,2),hours=n(len(base.data),grouping=True)))
        st.caption(m("f1_epw_hash",hash=base.sha256))
        try:
            request = SignalRequest(*base.identity["signal_site"], (r0, r1), (f0, f1), scenario=scenario)
            if mode in (POINT_LABEL, POINT_GAP_LABEL):
                point_reference_spec(base, request.reference_window)
            elif mode != "Same-chain multi-year background reference":
                if reference_base is not None or mode == "Selected representative base":
                    epw_reference(base, base if mode == "Selected representative base" else reference_base,
                        request.reference_window, evidence)
                else:
                    errors.append(provider_text(st.session_state,"A compatible local reference EPW is required."))
            elif not 2002 <= r0 <= r1 <= 2025: errors.append(provider_text(st.session_state,"Background reference source window is 2002–2025."))
            if source_mode.startswith("Use"):
                if nex_packet is None: errors.append(provider_text(st.session_state,"Upload the original NASA packet for this exact point, model, scenario and periods."))
                elif len(nex_packet) > MAX_PACKET: errors.append(provider_text(st.session_state,"NASA packet exceeds the 120 MiB source budget."))
                else:
                    try: admit_nex_packet(nex_packet, nex_sha, request)
                    except Exception as exc: errors.append(m("f1_packet_error",reason=exc))
            if not errors and not source_mode.startswith("Use"):
                try:
                    coverage = f26b.coverage_info(request)
                    st.caption(m("f26b_coverage",years=coverage["annual_tiles"]))
                except f26b.CoverageMissing:
                    st.caption(provider_text(st.session_state, "No complete local NASA coverage for this request; original source acquisition may be slow."))
                except (ValueError, OSError, TypeError, KeyError) as exc:
                    st.warning(m("f26b_database_error",reason=exc))
            identity = {"base": base.identity, "request": request.to_dict(), "reference_mode": mode,
                "reference_sha256": reference_base.sha256 if reference_base is not None else None, "period_evidence": evidence,
                "liquid_proxy": liquid_proxy, "NASA_source_mode": source_mode, "NASA_upload_sha256": nex_sha}
        except (ValueError, TypeError) as exc: errors.append(str(exc))
    st.caption(provider_text(st.session_state,"Build acquires the NASA sources for this exact request. Completed responses are saved for 24 hours on this app instance, so Retry can resume after a timeout. Matching retained original packets can be reused; other points, scenarios and periods require their own sources. NASA acquisition alone can take about 15 minutes; a new station reference requires additional downloads. The ZIP retains all original data for reuse."))
    for error in dict.fromkeys(errors): st.warning(error)
    if not errors and base is None:
        st.info(provider_text(st.session_state,"Load / find an EPW first, upload one here, or complete a historical background / S1 point year."))
    retry_current = st.session_state.get("ige_f1_error", (None,))[0] == identity and identity is not None
    if st.button(provider_text(st.session_state,"Retry future climate from this base" if retry_current else "Build future climate from this base"), type="primary", key="ige_f1_build", disabled=base is None or request is None or bool(errors)):
        st.session_state.pop("ige_f1_error", None)
        try:
            previous = st.session_state.get(PRODUCT_KEY)
            tile_packet = None
            if nex_packet is None and isinstance(previous, EngineProduct) and previous.report["future_request"] == request.to_dict():
                nex_packet = previous.files.get("source_packets/"+f26b.ORIGINAL_SOURCE)
                tile_packet = previous.files.get("source_packets/"+f26b.TILE_SOURCE)
                nex_sha = sha256(nex_packet).hexdigest() if nex_packet is not None else None
            with st.status(provider_text(st.session_state,"Checking the selected base and local reference"), expanded=True) as status:
                def progress(message):
                    display=provider_progress(st.session_state,str(message))
                    status.update(label=display); st.write(display)
                completed = run_selected_future(base, request,
                    reference_mode={"Selected representative base": "REPRESENTATIVE_BASE", "Separate compatible reference EPW": "SEPARATE_REFERENCE_EPW",
                        "Same-chain multi-year background reference": "BACKGROUND_REFERENCE", POINT_LABEL: POINT_MODE, POINT_GAP_LABEL: POINT_GAP_MODE}[mode],
                    period_evidence=evidence, reference_base=reference_base,
                    nex_packet=nex_packet, nex_packet_sha256=nex_sha,
                    tile_packet=tile_packet, tile_packet_sha256=sha256(tile_packet).hexdigest() if tile_packet is not None else None,
                    allow_liquid_precipitation_proxy=liquid_proxy, retained_sources=retained, progress=progress)
                status.update(label=provider_text(st.session_state,"Full future year and exports verified"), state="complete", expanded=False)
            st.session_state[PRODUCT_KEY] = completed; st.session_state[REQUEST_KEY] = identity
        except Exception as exc:
            st.session_state["ige_f1_error"] = (identity, f"{type(exc).__name__}: {exc}")
        st.rerun()
    if st.session_state.get("ige_f1_error"):
        failed, error = st.session_state["ige_f1_error"]
        request_label=provider_text(st.session_state,"Current request" if failed==identity else "Previous request")
        if "VAPOUR_ABOVE_SATURATION" in error or "DEWPOINT_OR_RADIATION_INCONSISTENT" in error:
            st.error(m("f1_saturation_error",request=request_label))
            with st.expander(provider_text(st.session_state, "Source diagnostic")):
                st.code(error)
        elif "F1_POINT_REFERENCE_YEAR_BLOCKED" in error or "F1_POINT_REFERENCE_BACKGROUND_BLOCKED" in error:
            st.error(m("f1_station_error",request=request_label))
            with st.expander(provider_text(st.session_state, "Blocked year and source details"), expanded=True):
                st.code(error)
        elif "F1_SOURCE_UNAVAILABLE" in error:
            st.error(m("f1_nasa_error",request=request_label))
            with st.expander(provider_text(st.session_state, "NASA connection diagnostic")):
                st.code(error)
        else:
            st.error(m("request_failed",request=request_label,reason=error))
    product = st.session_state.get(PRODUCT_KEY)
    if not isinstance(product, EngineProduct): return
    from .engine_ui import _scope, _downloads
    st.divider()
    if st.session_state.get(REQUEST_KEY) != identity: st.warning(provider_text(st.session_state,"The downloads belong to the previous completed base and climate request."))
    st.success(m("f1_hours",hours=n(len(product.dataset.data),grouping=True)))
    st.write(product.dataset.display_name)
    st.caption(provider_text(st.session_state,"Research future climate: independent local accuracy and production readiness are not qualified. NASA hurs is diagnostic; cloud cover, wind direction and event timing are inherited."))
    if st.button(provider_text(st.session_state, "Explore this future climate"), type="primary", key="ige_f1_explore"):
        st.session_state["ige_engine_completed_product"] = product
        activate(product.dataset); st.rerun()
    _downloads(st, product)
    st.download_button(provider_text(st.session_state, "Download all hourly adjustments"), product.files["adjustment_ledger.csv.gz"],
        file_name=product.download_stem+"_adjustments.csv.gz", key="ige_f1_ledger")


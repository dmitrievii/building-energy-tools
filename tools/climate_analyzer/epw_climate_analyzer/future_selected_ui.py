"""F1 explicit base choice; no data requests on map edits, uploads or rerenders."""
from __future__ import annotations
from .i18n.provider import provider_text, provider_message, provider_progress
from .i18n import get_locale
from .i18n.formatting import format_number

from hashlib import sha256
import csv
import io
import math
from .epw_reference_metadata import resolve_reference_metadata

from .engine.f1_base import admit_base, SURFACE, COLLOCATED, MK, BUCK, epw_reference
from .engine.f1_sources import SignalRequest, admit_nex_packet, MAX_PACKET, SCENARIOS, SCENARIO_LABELS
from .engine_application import EngineProduct
from .future_selected import base_from_engine, base_from_point, run_selected_future
from .future_point_reference import POINT_LABEL, POINT_MODE, POINT_GAP_LABEL, POINT_GAP_MODE, point_reference_spec

PRODUCT_KEY = "ige_f1_completed_product"
REQUEST_KEY = "ige_f1_completed_identity"


def _epw_map_location(body):
    """Read geographical metadata only; never admit hourly physical data."""
    row = next(csv.reader(io.StringIO(body.partition(b"\n")[0].decode("utf-8-sig"))), [])
    if len(row) < 10 or row[0] != "LOCATION":
        raise ValueError("Invalid EPW LOCATION header")
    lat, lon, height = (float(row[i]) for i in (6, 7, 9))
    if not all(map(math.isfinite, (lat, lon, height))) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Invalid EPW geographical coordinates")
    return lat, lon, height


def projection_window(target, years):
    """Inclusive projection window, shifted only at the source horizon."""
    if not 2015 <= target <= 2100 or not 10 <= years <= 30:
        raise ValueError("Invalid target year or averaging period")
    first = max(2015, min(2101-years, target-(years-1)//2))
    return first, first+years-1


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
    locale=get_locale(st.session_state)
    def n(value,decimals=0,grouping=False):return format_number(value,locale=locale,decimals=decimals,grouping=grouping)
    def m(key,**fields):return provider_message(st.session_state,key,**fields)
    st.subheader(provider_text(st.session_state, "Future climate generation"))
    bases = _session_bases(st)
    active = st.session_state.get("active_climate_file")
    choices = (["ACTIVE_EPW"] if active is not None else []) + list(bases) + ["UPLOAD_EPW"]
    active_identity = sha256(active.payload).hexdigest() if active is not None else None
    if st.session_state.get("ige_f1_active_identity") != active_identity:
        st.session_state["ige_f1_active_identity"] = active_identity
        st.session_state.pop("ige_f1_base_choice", None)
        st.session_state["ige_f1_exchange"] = False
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
    exchange = selection_column.checkbox(provider_text(st.session_state,"Change EPW"), key="ige_f1_exchange") if active is not None else True
    if exchange:
        choice = selection_column.selectbox(provider_text(st.session_state, "Base climate"), choices, format_func=label, key="ige_f1_base_choice")
    else:
        choice = "ACTIVE_EPW"
        selection_column.write(active.name)
    base, retained, errors = None, {}, []
    body = None
    metadata_period = None
    kind = None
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

        if body is None:
            return
        metadata = resolve_reference_metadata(body)
        typical, metadata_period = metadata.representative, metadata.period
        if metadata.conflict:
            st.warning(provider_text(st.session_state, "Conflicting reference periods in source metadata; enter documented years manually."))
        source_key = (choice, sha256(body).hexdigest() if body is not None else None)
        if st.session_state.get("ige_f1_metadata_source") != source_key:
            st.session_state["ige_f1_metadata_source"] = source_key
            st.session_state.pop("ige_f1_calendar", None)
            st.session_state.pop("ige_f1_period_evidence", None)
            if metadata_period is not None:
                st.session_state["ige_f1_ref_first"], st.session_state["ige_f1_ref_last"] = metadata_period
                st.session_state["ige_f1_period_evidence"] = metadata.evidence
            else:
                st.session_state.pop("ige_f1_ref_first", None)
                st.session_state.pop("ige_f1_ref_last", None)
        if typical:
            st.caption(provider_text(st.session_state, "Representative weather source recognized from EPW metadata."))
        kind = st.selectbox(provider_text(st.session_state, "Base chronology"), ["Representative / typical year", "Actual observed year"], key="ige_f1_calendar", format_func=lambda value: provider_text(st.session_state,value))
        curve = st.selectbox(provider_text(st.session_state, "Declared liquid-water convention"), [MK, BUCK], key="ige_f1_curve",format_func=lambda v:provider_text(st.session_state,v))
        pressure_kind = st.selectbox(provider_text(st.session_state, "Pressure interpretation"), [COLLOCATED, SURFACE], key="ige_f1_pressure",format_func=lambda v:provider_text(st.session_state,v))
        confirmed = st.checkbox(provider_text(st.session_state,"Accept the stated water convention and pressure interpretation as source assumptions; source sensor heights may be unconfirmed"), key="ige_f1_source_assumptions")
        st.caption(provider_text(st.session_state,"For uploaded EPWs, q is derived from the declared water RH, T and pressure. Rounded source dew point is retained in the ledger. A surface proxy receives the conditional 0-to-2m adapter once; collocated pressure receives none."))
        if body is not None and confirmed:
            try:
                base = admit_base(body, calendar_kind="REPRESENTATIVE_YEAR" if kind.startswith("Representative") else "ACTUAL_YEAR",
                    pressure_contract=pressure_kind, water_curve=curve)
            except (ValueError, TypeError, UnicodeError) as exc: errors.append(str(exc))
    from .climate_maps import render_source_map, grid_markers, donor_markers
    if base is not None:
        rounding = base.identity.get("source_rounding_admission")
        if rounding:
            st.warning(m("f1_rounding",hours=rounding["hours"]))
        provenance = base.identity.get("source_provenance", {})
        markers = grid_markers({"source_geometry": provenance.get("geometry", {})})
        markers += donor_markers(provenance.get("donor_admission", []))
        signal_lat, signal_lon = base.identity["signal_site"]
        with map_column:
            st.caption(provider_text(st.session_state,"Same map and source colours as historical climate. The marker follows the selected annual base."))
            render_source_map(st, signal_lat, signal_lon, base.location.elevation_m,
                              markers, key="future_base_"+base.sha256[:12])
        with selection_column:
            st.write(m("f1_lat",value=n(base.location.latitude,5)))
            st.write(m("f1_lon",value=n(base.location.longitude,5)))
            st.write(m("f1_height",value=n(base.location.elevation_m,2)))
            if (signal_lat, signal_lon) != (base.location.latitude, base.location.longitude):
                st.caption(m("f1_signal_point",lat=n(signal_lat,5),lon=n(signal_lon,5)))
            st.caption(provider_text(st.session_state,"The base fixes the location and elevation. Choose or generate another historical base to change them."))
    elif body is not None:
        location = None
        with map_column:
            try:
                location = _epw_map_location(body)
                lat, lon, height = location
            except (ValueError, TypeError, IndexError, UnicodeError, csv.Error) as exc:
                st.warning(str(exc))
            else:
                render_source_map(st, lat, lon, height, [], key="future_base_"+sha256(body).hexdigest()[:12])
        if location is not None:
            with selection_column:
                st.write(m("f1_lat",value=n(lat,5)))
                st.write(m("f1_lon",value=n(lon,5)))
                st.write(m("f1_height",value=n(height,2)))
    else:
        return
    cols = st.columns(2)
    cols[0].selectbox(provider_text(st.session_state,"GCM / member"), ["CanESM5 / r1i1p1f1"], key="ige_f1_model")
    scenario = cols[1].selectbox(provider_text(st.session_state,"SSP scenario"), SCENARIOS, index=1, format_func=lambda v:provider_text(st.session_state,SCENARIO_LABELS[v]), key="ige_f1_ssp",
        help=provider_text(st.session_state,"SSP describes a socioeconomic and emissions pathway. The final number is approximate radiative forcing in W/m² in 2100, not a temperature increase or a probability."))
    st.caption(provider_text(st.session_state,"All four NASA NEX-GDDP-CMIP6 Tier-1 SSPs can be requested for CanESM5 / r1i1p1f1. Each request must pass the original-source, calendar and variable-definition checks before export. The retained full-year replay covers SSP2-4.5; the other pathways are not independently qualified by that example."))
    with st.expander(provider_text(st.session_state, "What do the SSP scenarios mean?")):
        st.write(provider_text(st.session_state,"SSP1-2.6: sustainability with low emissions. SSP2-4.5: an intermediate pathway. SSP3-7.0: regional rivalry with high emissions. SSP5-8.5: fossil-fuel-intensive development with very high emissions. These are alternative conditional futures; none is assigned a probability here."))
        st.write(provider_text(st.session_state,"The number indicates approximate radiative forcing by 2100 relative to pre-industrial conditions. Local warming depends on model, location and period. SSP1-1.9 and other CMIP6 experiments are not part of the four-scenario NEX product used here."))
        st.caption(provider_text(st.session_state,"NASA source documentation: https://www.nasa.gov/ames/earth-science/nasa-earth-exchange-nex/gddp/downscaled-climate-projections-nex-gddp-cmip6/"))
    c = st.columns(2)
    r0 = c[0].number_input(provider_text(st.session_state, "Reference first year"), 1950, 2025, None if choice not in bases else 2002, key="ige_f1_ref_first")
    r1 = c[1].number_input(provider_text(st.session_state, "Reference last year"), 1950, 2025, None if choice not in bases else 2014, key="ige_f1_ref_last")
    custom = st.checkbox(provider_text(st.session_state, "Custom future projection period"), key="ige_f1_custom_future")
    if custom:
        c = st.columns(2)
        f0 = int(c[0].number_input(provider_text(st.session_state, "Future first year"), 2015, 2100, 2041, key="ige_f1_future_first"))
        f1 = int(c[1].number_input(provider_text(st.session_state, "Future last year"), 2015, 2100, 2060, key="ige_f1_future_last"))
    else:
        c = st.columns(2)
        target = int(c[0].number_input(provider_text(st.session_state, "Future target year"), 2015, 2100, 2050, key="ige_f1_target_year"))
        years = c[1].selectbox(provider_text(st.session_state, "Climate averaging period [years]"), [10, 20, 30], index=1, key="ige_f1_window_years")
        f0, f1 = projection_window(target, years)
        st.caption(provider_text(st.session_state, "Future projection period") + f": {f0}–{f1}")
    st.caption(provider_text(st.session_state,"Both climate windows require 10–30 complete years. If the reference extends beyond 2014, the model reference uses the chosen SSP from 2015 onward."))
    modes = ["Separate compatible reference EPW"]
    if (base is not None and base.calendar_kind == "REPRESENTATIVE_YEAR") or (base is None and body is not None and kind == "Representative / typical year"): modes.insert(0, "Selected representative base")
    if base is not None and base.identity["source_kind"] == "IGE_B0_BACKGROUND": modes.insert(0, "Same-chain multi-year background reference")
    if base is not None:
        try:
            point_reference_spec(base, (2002, 2014))
        except (ValueError, KeyError, TypeError):
            pass
        else:
            modes[0:0] = [POINT_GAP_LABEL, POINT_LABEL]
    reference_base_key = (choice, base.sha256 if base is not None else (sha256(body).hexdigest() if body is not None else None), tuple(modes))
    if st.session_state.get("ige_f1_reference_base_key") != reference_base_key:
        st.session_state.pop("ige_f1_reference_mode", None)
        st.session_state["ige_f1_reference_base_key"] = reference_base_key
    if "Selected representative base" in modes:
        mode = "Selected representative base"
    elif body is None and base is None:
        mode = None
    elif "Same-chain multi-year background reference" in modes:
        mode = "Same-chain multi-year background reference"
    else:
        mode = st.selectbox(provider_text(st.session_state, "Local climate reference"), modes, key="ige_f1_reference_mode", format_func=lambda value: provider_text(st.session_state,value))
    reference_base, evidence = None, ""
    if mode == POINT_GAP_LABEL:
        st.caption(provider_text(st.session_state,"Missing episodes of at most two consecutive hours may be reconstructed from the same station network, after accuracy and physical checks. Every estimated value is recorded in the download. Longer gaps, rejected quality flags and unsupported years still block export. Independent accuracy qualification remains incomplete."))
    elif mode == POINT_LABEL:
        st.caption(provider_text(st.session_state,"Builds each requested year with the same four stations and background grid cell. Missing or incompatible years block the result; completed years can be reused on Retry."))
    elif mode is not None and mode != "Same-chain multi-year background reference":
        if r0 is not None and r1 is not None:
            if mode == "Selected representative base" and metadata_period == (r0, r1):
                evidence = st.session_state.get("ige_f1_period_evidence", "")
            if not evidence:
                evidence = f"User-declared local reference period: {r0}–{r1}; not independently verified"
        if mode == "Separate compatible reference EPW":
            uploaded = st.file_uploader(provider_text(st.session_state,"Local reference EPW — same point, elevation and fixed UTC offset"), type=["epw"], key="ige_f1_reference_upload")
            if uploaded is not None and base is not None:
                try:
                    reference_base = admit_base(uploaded.getvalue(), calendar_kind="REPRESENTATIVE_YEAR",
                        pressure_contract=base.pressure_contract, water_curve=base.water_curve)
                except (ValueError, TypeError, UnicodeError) as exc: errors.append(str(exc))
    elif mode == "Same-chain multi-year background reference":
        st.caption(provider_text(st.session_state,"Uses complete source years at this background cell and height. A missing year or a changed source geometry blocks the reference. Other points require fresh source acquisition; the old Graz reference is reused only for an exact matching request."))
    liquid_proxy = st.checkbox(provider_text(st.session_state,"Allow the model total-precipitation change to scale liquid rain if total precipitation is unavailable; do not infer snowfall or total precipitation"), key="ige_f1_liquid_proxy")
    source_mode = st.selectbox(provider_text(st.session_state, "NASA sources"), ["Acquire original data / reuse matching completed request", "Use a saved original NASA source packet"], key="ige_f1_nasa_source_mode", format_func=lambda value: provider_text(st.session_state,value))
    source_upload = st.file_uploader(provider_text(st.session_state, "Original F1 NASA source ZIP"), type=["zip"], key="ige_f1_nasa_upload") if source_mode.startswith("Use") else None
    nex_packet = source_upload.getvalue() if source_upload is not None else None
    nex_sha = sha256(nex_packet).hexdigest() if nex_packet is not None else None
    request, identity = None, None
    if base is not None:
        st.write(m("f1_selected_base",lat=n(base.location.latitude,5),lon=n(base.location.longitude,5),height=n(base.location.elevation_m,2),hours=n(len(base.data),grouping=True)))
        st.caption(m("f1_epw_hash",hash=base.sha256))
        try:
            if r0 is None or r1 is None:
                raise ValueError(provider_text(st.session_state,"Enter the documented reference first and last years."))
            request = SignalRequest(*base.identity["signal_site"], (int(r0), int(r1)), (f0, f1), scenario=scenario)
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
            if not liquid_proxy and ("total_precipitation_depth_mm" not in base.data or mode != "Same-chain multi-year background reference"):
                errors.append(provider_text(st.session_state,"Total precipitation is unavailable for this base/reference pair; explicitly allow the liquid-rain proxy or supply a reference with known total precipitation."))
            identity = {"base": base.identity, "request": request.to_dict(), "reference_mode": mode,
                "reference_sha256": reference_base.sha256 if reference_base is not None else None, "period_evidence": evidence,
                "liquid_proxy": liquid_proxy, "NASA_source_mode": source_mode, "NASA_upload_sha256": nex_sha}
        except (ValueError, TypeError) as exc: errors.append(str(exc))
    for error in errors: st.warning(error)
    st.caption(provider_text(st.session_state,"Build acquires the NASA sources for this exact request. Completed responses are saved for 24 hours on this app instance, so Retry can resume after a timeout. Matching retained original packets can be reused; other points, scenarios and periods require their own sources. NASA acquisition alone can take about 15 minutes; a new station reference requires additional downloads. The ZIP retains all original data for reuse."))
    retry_current = st.session_state.get("ige_f1_error", (None,))[0] == identity and identity is not None
    if st.button(provider_text(st.session_state,"Retry future climate from this base" if retry_current else "Build future climate from this base"), type="primary", key="ige_f1_build", disabled=base is None or request is None or bool(errors)):
        st.session_state.pop("ige_f1_error", None)
        try:
            previous = st.session_state.get(PRODUCT_KEY)
            if nex_packet is None and isinstance(previous, EngineProduct) and previous.report["future_request"] == request.to_dict():
                nex_packet = previous.files["source_packets/NASA_NEX_original.sources.zip"]
                nex_sha = sha256(nex_packet).hexdigest()
            with st.status(provider_text(st.session_state,"Checking the selected base and local reference"), expanded=True) as status:
                def progress(message):
                    display=provider_progress(st.session_state,str(message))
                    status.update(label=display); st.write(display)
                completed = run_selected_future(base, request,
                    reference_mode={"Selected representative base": "REPRESENTATIVE_BASE", "Separate compatible reference EPW": "SEPARATE_REFERENCE_EPW",
                        "Same-chain multi-year background reference": "BACKGROUND_REFERENCE", POINT_LABEL: POINT_MODE, POINT_GAP_LABEL: POINT_GAP_MODE}[mode],
                    period_evidence=evidence, reference_base=reference_base,
                    nex_packet=nex_packet, nex_packet_sha256=nex_sha,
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
    _scope(st, product); _downloads(st, product)
    st.caption(m("f1_zip_hash",hash=sha256(product.archive).hexdigest()))
    st.download_button(provider_text(st.session_state, "Download all hourly adjustments"), product.files["adjustment_ledger.csv.gz"],
        file_name=product.download_stem+"_adjustments.csv.gz", key="ige_f1_ledger")
    with st.expander(provider_text(st.session_state, "Source contracts and qualification")):
        st.json({key: product.report[key] for key in ("quality", "base", "future_request", "limitations")})
    if st.button(provider_text(st.session_state, "Explore this future climate"), type="primary", key="ige_f1_explore"):
        st.session_state["ige_engine_completed_product"] = product
        activate(product.dataset); st.rerun()

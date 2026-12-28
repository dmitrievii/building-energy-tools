"""Map-based S1 request. Edits do not fetch data or relabel previous results."""
from __future__ import annotations
from .i18n.provider import provider_text, provider_message, provider_progress
from .i18n import get_locale
from .i18n.formatting import format_number

import gzip
from hashlib import sha256
import io

import pandas as pd

from .engine.point_interpolation import PointRequest, T, P, RH
from .location_picker import render_point_picker
from .point_interpolation import PointProduct, run_point_product, MAX_EPW_BYTES, MAX_INPUT_BYTES
from .station_coverage import coverage_messages
from .cross_provider_stations import MODE, SOURCE_LABEL

PRODUCT_KEY = "ige_s1_point_product"
REQUEST_KEY = "ige_s1_completed_identity"
ERROR_KEY = "ige_s1_error"
ERROR_REQUEST_KEY = "ige_s1_failed_identity"


def epw_upload_ready(entries, confirmed):
    """Cheap preflight only; full chronology and physical admission stay in the service."""
    return (confirmed is True and 4 <= len(entries) <= 20
            and all(0 < len(body) <= MAX_EPW_BYTES for _, body in entries)
            and sum(len(body) for _, body in entries) <= MAX_INPUT_BYTES
            and len({sha256(body).digest() for _, body in entries}) >= 4)


def render_point_interpolation(st, *, automatic=False, activate=None, shared_inputs=None, source_override=None):
    locale=get_locale(st.session_state)
    def n(value,decimals=0,grouping=False):return format_number(value,locale=locale,decimals=decimals,grouping=grouping)
    def m(key,**fields):return provider_message(st.session_state,key,**fields)
    if shared_inputs is None:
        st.write(provider_text(st.session_state,"Select a point and its elevation. Four nearest complete eligible donor years provide temperature, pressure and moisture, with the frozen P8.2F height equations."))
    source = source_override or ("GeoSphere Austria — real station years" if automatic else None) or st.selectbox(provider_text(st.session_state, "Interpolation inputs"), ["GeoSphere Austria — real station years", "Upload synchronous actual-year EPWs"], key="ige_s1_source", format_func=lambda value: provider_text(st.session_state,value))
    from .climate_maps import donor_markers, epw_markers, station_location_markers
    preview_uploads = st.file_uploader(provider_text(st.session_state, "Donor EPWs — same actual year and fixed UTC offset"), type=["epw"], accept_multiple_files=True, key="ige_s1_epws") if source.startswith("Upload") else []
    entries = [(file.name, file.getvalue()) for file in (preview_uploads or [])]
    if source.startswith("GeoSphere") and shared_inputs is None:
        # Try once on entry. Rerenders and map edits must not repeatedly call a
        # failing provider. Successful metadata are cached across sessions.
        if "ige_s1_map_stations" not in st.session_state:
            try:
                with st.spinner(provider_text(st.session_state,"Loading station locations (metadata only)")):
                    st.session_state["ige_s1_map_stations"] = station_location_markers()
                st.session_state.pop("ige_s1_map_error", None)
            except Exception as exc:
                st.session_state["ige_s1_map_stations"] = []
                st.session_state["ige_s1_map_error"] = str(exc)
        if st.session_state.get("ige_s1_map_error"):
            st.warning(provider_text(st.session_state,"Station locations could not be loaded. You can retry; donor-year checks remain available."))
            st.button(provider_text(st.session_state, "Retry station locations"), key="ige_s1_retry_stations",
                      on_click=lambda: st.session_state.pop("ige_s1_map_stations", None))
    sources = epw_markers(entries) if source.startswith("Upload") else (st.session_state.get("ige_s1_map_stations", []) if source.startswith("GeoSphere") else [])
    prior = st.session_state.get(PRODUCT_KEY)
    if isinstance(prior, PointProduct):
        from .location_picker import LATITUDE, LONGITUDE, HEIGHT, HEIGHT_REFERENCE
        previous_identity = st.session_state.get(REQUEST_KEY, {})
        if ((prior.request.latitude, prior.request.longitude) == (st.session_state.get(LATITUDE), st.session_state.get(LONGITUDE))
                and prior.request.elevation_m == st.session_state.get(HEIGHT)
                and prior.request.elevation_reference == st.session_state.get(HEIGHT_REFERENCE)
                and prior.request.utc_offset_minutes == 60*st.session_state.get("ige_s2_offset", 1)
                and previous_identity.get("source") == source and prior.request.year == st.session_state.get("ige_s2_year", 2023)
                and previous_identity.get("epws", []) == [sha256(body).hexdigest() for _, body in entries]):
            checked = donor_markers(prior.report["donor_admission"])
            checked_points = {(r["latitude"], r["longitude"]) for r in checked}
            sources = checked + [r for r in sources if (r["latitude"], r["longitude"]) not in checked_points]
    if shared_inputs is None:
        lat, lon, height, reference = render_point_picker(st, purpose="historical", sources=sources, interpolation=True)
        cols = st.columns(2)
        year = cols[0].number_input(provider_text(st.session_state, "Historical year"), 2002, 2025, 2023, step=1, key="ige_s2_year")
        offset = cols[1].selectbox(provider_text(st.session_state, "Standard UTC offset [hours]"), list(range(-12, 13)), index=13, key="ige_s2_offset")
        label = st.text_input(provider_text(st.session_state, "Location label"), "Selected point", max_chars=120, key="ige_s2_label")
    else:
        lat, lon, height, reference, year, offset, label = shared_inputs
    uploads, confirmed = [], False
    if source.startswith("Upload"):
        uploads = preview_uploads or []
        confirmed = st.checkbox(provider_text(st.session_state,"These are synchronous actual-year weather files, with known chronology; they are not TMY / TRY files"), key="ige_s1_actual_year")
        st.caption(provider_text(st.session_state,"Up to 20 files; 12 MiB each and 128 MiB in total. The four nearest eligible years are selected after full annual checks. Missing values are not filled."))
    st.caption(provider_text(st.session_state,"Temperature, pressure and moisture are interpolated to your elevation. Wind, radiation, cloud and rain use the gridded background to complete the EPW. All sources and corrections are included in the download."))
    with st.expander(provider_text(st.session_state, "Method and output details")):
        core_only = st.checkbox(provider_text(st.session_state, "Calculate temperature, pressure and moisture only (skip EPW export)"), key="ige_s1_core_only")
        st.write(provider_text(st.session_state,"The interpolation uses the established Buck liquid-water humidity formula at all temperatures. Published station / EPW elevations are used where individual sensor heights are unknown. These are method assumptions, not confirmed sensor metadata."))
        st.write(provider_text(st.session_state,"Height corrections use the existing regional temperature and moisture gradients and pressure transfer. Local inversions and sensor-datum differences remain uncertain. No automatic R1 correction is used."))
        st.write(provider_text(st.session_state,"For a complete mixed-source research EPW, wind, radiation, cloud and liquid rain retain the ERA5-derived / NASA POWER background geometry and hourly pattern; they are not station-interpolated or height-corrected."))
        if source.startswith("GeoSphere"):
            st.write(provider_text(st.session_state,"The map shows station locations by default; completeness is checked on Build. Search checks up to 20 nearest single-site stations within 100 km and 1500 m height difference, stopping after four complete admitted donors. Values and QC use H1. DE/CH station-service adapters remain separate work."))
        if source == SOURCE_LABEL:
            st.write(provider_text(st.session_state, "GeoSphere Austria, DWD and MeteoSwiss are checked automatically, across borders. Only complete synchronized, quality-admitted station years within 100 km and 1500 m are eligible. No EPW upload or automatic grid fallback."))
    background = automatic or not core_only
    request = None
    try:
        request = PointRequest(lat, lon, height, reference, int(year), int(offset)*60, label,
                               assume_buck_water=True, allow_nominal_height_proxy=True)
    except (ValueError, TypeError) as exc:
        if height is None:
            st.caption(provider_text(st.session_state,"A site elevation is required to enable interpolation; automatic lookup or manual entry supplies it."))
        else:
            st.warning(m("point_invalid",reason=exc))
    epws = entries if source.startswith("Upload") else []
    identity = {"request": request.to_dict() if request else None, "source": source,
                "epws": [sha256(body).hexdigest() for name, body in epws], "actual_year_confirmed": confirmed,
                "include_background": background, "automatic": automatic}
    ready = request is not None and (not source.startswith("Upload") or epw_upload_ready(epws, confirmed))
    if source.startswith("Upload") and not ready:
        st.caption(provider_text(st.session_state,"To enable Build, supply a site elevation, at least four donor EPWs and confirmation that they represent the same actual year."))
    st.caption(provider_text(st.session_state,"Build checks station locations, original weather data and annual completeness. Independent local accuracy and production readiness are not qualified." if source == SOURCE_LABEL else "Station locations and terrain height load automatically. Build requests the weather and checks donor-year completeness. Independent local accuracy and production readiness are not qualified."))
    if st.button(provider_text(st.session_state, "Generate climate year"), type="primary", key="ige_s1_build", disabled=not ready):
        st.session_state.pop(ERROR_KEY, None); st.session_state.pop(ERROR_REQUEST_KEY, None)
        try:
            with st.status(provider_text(st.session_state,"Checking donor years and applying height corrections"), expanded=True) as status:
                detail = st.empty()
                def progress(message):
                    display=provider_progress(st.session_state,str(message))
                    status.update(label=display); detail.write(display)
                product = run_point_product(request, mode=MODE if source == SOURCE_LABEL else ("EPW" if source.startswith("Upload") else "GEOSPHERE"),
                    epws=epws, actual_year_confirmed=confirmed, include_background=background, progress=progress)
                fallback = None
                if automatic and product.report.get("EPW_status") == "BLOCKED_INCOMPLETE_THERMODYNAMIC_POINT_YEAR":
                    from .engine_application import run_historical_product
                    fallback = run_historical_product(request.background_request(), use_saved_pilot=False, progress=progress)
                status.update(label=provider_text(st.session_state,"Point-year calculation and source report completed"), state="complete", expanded=False)
            # Publish only after all requested generation steps succeed.
            if fallback is not None:
                st.session_state["ige_s2_grid_fallback"] = (identity, fallback, product)
            else:
                st.session_state.pop("ige_s2_grid_fallback", None)
            st.session_state[PRODUCT_KEY] = product
            st.session_state[REQUEST_KEY] = identity
            st.rerun()
        except Exception as exc:
            st.session_state[ERROR_KEY] = f"{type(exc).__name__}: {exc}"
            st.session_state[ERROR_REQUEST_KEY] = identity
    if st.session_state.get(ERROR_KEY):
        current_error = st.session_state.get(ERROR_REQUEST_KEY) == identity
        st.error(m("request_failed",request=provider_text(st.session_state,"Current request" if current_error else "Previous request"),reason=st.session_state[ERROR_KEY]))
    fallback = st.session_state.get("ige_s2_grid_fallback")
    if automatic and fallback and fallback[0] == identity:
        from .engine_ui import _downloads, PRODUCT_KEY as ENGINE_PRODUCT_KEY, REQUEST_KEY as ENGINE_REQUEST_KEY
        st.warning(provider_text(st.session_state, "Automatic method: insufficient admitted station donors. Grid background used instead."))
        _downloads(st, fallback[1])
        if activate is not None and st.button(provider_text(st.session_state, "Explore this generated climate"), key="ige_s2_fallback_explore"):
            st.session_state[ENGINE_PRODUCT_KEY] = fallback[1]
            st.session_state[ENGINE_REQUEST_KEY] = fallback[2].request.background_request().to_dict()
            activate(fallback[1].dataset)
            st.rerun()
    product = st.session_state.get(PRODUCT_KEY)
    if not isinstance(product, PointProduct): return
    current = st.session_state.get(REQUEST_KEY) == identity
    st.divider()
    st.subheader(provider_text(st.session_state,"Point-year result" if current else "Previous point-year result"))
    if not current: st.warning(provider_text(st.session_state,"The downloads below belong to the previous completed point, year and source selection."))
    r, report = product.request, product.report
    st.write(f"{r.label} · {r.latitude:.5f}°, {r.longitude:.5f}° · {r.elevation_m:g} m · {r.year}")
    if report["status"] == "POINT_YEAR_COMPLETE_RESEARCH":
        st.success(m("point_hours",hours=n(report["hours"],grouping=True)))
        st.caption(m("point_correction",temp=n(report["max_abs_temperature_height_correction_K"],3),pressure=n(report["max_abs_pressure_height_correction_pa"]/100,3)))
        if report["target_height_outside_donor_envelope"]:
            st.warning(provider_text(st.session_state,"The target elevation is outside the selected donors' height range. This is vertical extrapolation within the operational limit; local accuracy is unqualified."))
        if report["target_outside_horizontal_donor_hull"]:
            st.warning(provider_text(st.session_state,"The point lies outside the horizontal donor hull. The result includes spatial extrapolation; local representativeness is unqualified."))
        frame = pd.read_csv(io.BytesIO(gzip.decompress(product.files["hourly.csv.gz"])), index_col=0)
        frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(r.background_request().standard_timezone)
        monthly = frame[[T, P, RH]].resample("MS").mean()
        monthly[P] /= 100
        st.dataframe(monthly.rename(columns={k:provider_text(st.session_state,v) for k,v in {T:"Mean T [°C]",P:"Mean p [hPa]",RH:"Mean RH [%]"}.items()}), width="stretch")
    else:
        admitted = sum(bool(row["eligible"]) for row in report["donor_admission"])
        st.warning(m("point_donor_failure",admitted=admitted,total=len(report["donor_admission"])))
        st.caption(provider_text(st.session_state,"Try another source year. Grid background remains available as a separate method." if source == SOURCE_LABEL else "Try another source year or upload synchronous donor EPWs. Grid background remains available as a separate method."))
        with st.expander(provider_text(st.session_state, "Why this donor set was not admitted")):
            st.write(report["global_blockers"])
    if report.get("source_mode") == MODE:
        with st.expander(provider_text(st.session_state,"Station network discovery")):
            st.caption(provider_text(st.session_state,"GeoSphere Austria · DWD · MeteoSwiss"))
            if report.get("provider_discovery_errors"): st.warning(report["provider_discovery_errors"])
            if report.get("candidate_metadata_exclusions"): st.dataframe(pd.DataFrame(report["candidate_metadata_exclusions"]), hide_index=True, width="stretch")
    rows = report["donor_admission"]
    if rows:
        table = pd.DataFrame(rows)
        st.dataframe(table[["station_id", "distance_km", "temperature_elevation_m", "pressure_elevation_m", "eligible", "selected", "reasons"]].rename(
            columns={k:provider_text(st.session_state,v) for k,v in {"station_id":"Donor","distance_km":"Distance [km]","temperature_elevation_m":"T/RH altitude [m]","pressure_elevation_m":"Pressure altitude [m]","eligible":"Admitted","selected":"Selected","reasons":"Admission failures"}.items()}),
                     hide_index=True, width="stretch")
        st.caption(provider_text(st.session_state,"The report includes complete per-variable hour counts. For station inputs the ZIP also contains the source admission and exact missing-hour ranges for every checked station."))
    coverage = report.get("station_core_coverage", [])
    if coverage:
        st.subheader(provider_text(st.session_state, "Station-year coverage"))
        st.caption(provider_text(st.session_state,"Counts below are hours admitted for temperature, humidity and absolute pressure. A station can supply these three variables even when it cannot supply a complete station-only EPW. Missing observations, rejected QC and incompatible definitions remain separate in the report."))
        columns = {"station_name": "Station", "year": "Year", "expected_hours": "Expected hours",
                   "T_admitted_hours": "Temperature hours", "RH_admitted_hours": "Humidity hours",
                   "p_admitted_hours": "Pressure hours", "donor_admitted": "Donor admitted",
                   "blocker_types": "Coverage blockers"}
        display = [{**row, "blocker_types": coverage_messages(row["blocker_types"])} for row in coverage]
        st.dataframe(pd.DataFrame(display)[list(columns)].rename(columns={k:provider_text(st.session_state,v) for k,v in columns.items()}),
                     hide_index=True, width="stretch")
    stem = f"IGE_point_{r.year}_RESEARCH"
    if "climate.epw" in product.files:
        st.success(provider_text(st.session_state,"Complete mixed-source research EPW passed the existing format and bounds screen."))
        st.download_button(provider_text(st.session_state, "Download interpolated research EPW"), product.files["climate.epw"], file_name=stem+".epw", key="ige_s1_download_epw")
    else:
        st.warning(m("point_epw_missing",reason="; ".join(report["EPW_blockers"])))
    st.download_button(provider_text(st.session_state, "Download point year, sources and correction ledgers"), product.archive, file_name=stem+".zip", mime="application/zip", key="ige_s1_download_zip")
    st.download_button(provider_text(st.session_state, "Download point-year report"), product.files["report.json"], file_name=stem+"_report.json", mime="application/json", key="ige_s1_download_report")
    st.download_button(provider_text(st.session_state, "Download point hourly data (CSV gzip)"), product.files["hourly.csv.gz"], file_name=stem+".csv.gz", mime="application/gzip", key="ige_s1_download_csv")
    with st.expander(provider_text(st.session_state, "Method, source assumptions and quality status")):
        st.json({key: report[key] for key in ("method", "quality", "limitations", "selected_base_sha256", "future_base_status")})

"""Application adapter for the independent Quick scenario transfer."""
from __future__ import annotations
import gzip
from hashlib import sha256
import json
import time
from .climate_model import CanonicalClimateDataset, ClimateProvenance, ClimateTemporalMetadata
from .engine.f27_quick import CONTRACT, morph
from .engine.f27_tiles import json_bytes
from .engine_application import EngineProduct
from .engine_analysis import UI_CONTRACT, prepare_engine_analysis_frame, monthly_engine_summary
from .geosphere_station_year import _zip


def run_quick(base, signal):
    started=time.monotonic()
    f,epw,diagnostics=morph(base,signal)
    f.index=base.request.local_starts
    f.attrs.update({"ige_engine_ui_contract":UI_CONTRACT,"ige_f27_contract":CONTRACT,"ige_RH_phase":base.water_curve,
        "ige_f1_pressure_contract":base.pressure_contract,"ige_UI_humidity_phase_adapter_required":True,
        "ige_state_sample_offset_minutes_from_row_start":60})
    limitations=["Quick changes monthly mean air temperature only; diurnal temperature ranges and event timing are inherited.",
        "Admitted liquid-water RH is held constant; dew point and specific humidity are recalculated, not independently projected.",
        "Radiation, precipitation, wind, cloud, snow and other non-temperature EPW fields are historical, not projected.",
        "The model reference period is fixed at 1995–2014; the EPW is a weather pattern, not assumed to be a climate normal of that period.",
        "Historical design conditions, extreme periods and ground-temperature headers are omitted rather than relabelled as future.",
        "No independent local accuracy or building-simulation qualification."]
    notes=tuple(limitations)
    identity=sha256(json_bytes(signal)).hexdigest()
    dataset=CanonicalClimateDataset("ige-f27-"+base.sha256[:16]+"-"+identity[:16],
        f"{base.request.label} · Quick {signal['scenario']} {signal['future_window'][0]}–{signal['future_window'][1]}",
        f,base.location,ClimateTemporalMetadata(60,"climatology",str(base.request.standard_timezone),
            "interval_start",base.source_years,base.request.year),
        ClimateProvenance("Copernicus C3S Atlas",CONTRACT,"IGE F2.7","Quick temperature scenario",signal["source"],notes=notes))
    analysis=prepare_engine_analysis_frame(dataset)
    report={"schema":CONTRACT,"product_kind":"F27_QUICK_FUTURE","calendar_mode":"climatology",
        "row_clock":"Fixed local-standard interval start; source EPW hour labels unchanged; no DST",
        "rows":len(f),"pattern_year":base.request.year,"base":base.identity,"future_request":signal,
        "original_source_years":list(base.source_years),"source_geometry":{"signal_site":signal["site"],"Atlas_grid":signal["grid_cell"]},
        "diagnostics":diagnostics,"quality":{"execution_correctness":"COMPLETE_YEAR_AND_EPW_READBACK_PASS",
        "physical_admissibility":"CONDITIONAL_FIXED_RH_WATER_CLOSURE_PASS","independent_accuracy":"NOT_INDEPENDENTLY_VALIDATED",
        "temperature_only":"YES","precipitation_assumption":"Existing hourly depths unchanged; source duration assumptions retained",
        "pressure_assumption":base.pressure_contract,"water_curve":base.water_curve},
        "analysis_adapter":analysis.attrs["ige_ui_analysis"],"monthly_summary":json.loads(monthly_engine_summary(analysis).reset_index().to_json(orient="records")),
        "base_not_modified":True,"production_ready":False,"limitations":limitations,"calculation_seconds":time.monotonic()-started}
    files={"climate.epw":epw,"source_packets/selected_base.epw":base.epw,"monthly_signals.json":json_bytes(signal),
           "hourly.csv.gz":gzip.compress(f.to_csv(index_label="interval_start_local_standard",float_format="%.15g").encode(),mtime=0),
           "ui_report.json":json_bytes(report)}
    files["manifest.json"]=json_bytes({"schema":CONTRACT,"files":{k:{"sha256":sha256(v).hexdigest(),"bytes":len(v)} for k,v in files.items()}})
    return EngineProduct(dataset,files,_zip(files),report,"IGE_F27_QUICK_"+base.sha256[:12]+"_"+signal["scenario"]+"_"+str(signal["future_window"][0]))

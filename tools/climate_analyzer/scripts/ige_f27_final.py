"""Verify the exact qualified artifact, install bundled tiles and exercise real EPW offline."""
import csv
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import statistics
import time
from unittest.mock import patch
import numpy as np
from epw_climate_analyzer.engine import f27_tiles as t
from epw_climate_analyzer.engine.f1_base import admit_uploaded_epw
from epw_climate_analyzer.future_quick import run_quick
from epw_climate_analyzer.engine.future import T, RH, P
from epw_climate_analyzer.engine_analysis import prepare_engine_analysis_frame

def main():
    source=Path("../../atlas-candidate")
    assert json.loads((source/"manifest-pins.json").read_text())==t.BUNDLED_PINS
    qualification=json.loads((source/"qualification.json").read_text())
    assert set(qualification)==set(t.BUNDLED_PINS)
    for key,pin in t.BUNDLED_PINS.items():
        folder=source/"tiles"/key
        body=(folder/"manifest.json").read_bytes()
        assert t.digest(body)==pin
        m=json.loads(body)
        assert m["complete_cells"]==m["grid_cells"]==64800
        assert qualification[key]["manifest_sha256"]==pin
        assert all(c["coverage"] for c in qualification[key]["checks"].values())
        for tile in m["tiles"].values():
            raw=(folder/tile["name"]).read_bytes()
            assert len(raw)==tile["bytes"] and t.digest(raw)==tile["sha256"]
            a=np.load(io.BytesIO(raw),allow_pickle=False)
            assert a.shape==(12,30,30) and a.dtype==np.dtype("<f8") and np.isfinite(a).all()
        assert {p.name for p in folder.iterdir()}=={"manifest.json"}|{v["name"] for v in m["tiles"].values()}
    assert not t.BUNDLED.exists(), "BUNDLE_ALREADY_EXISTS"
    shutil.copytree(source/"tiles",t.BUNDLED)
    shutil.copy2(source/"qualification.json",t.BUNDLED/"qualification.json")
    shutil.copy2(source/"manifest-pins.json",t.BUNDLED/"manifest-pins.json")
    (t.BUNDLED/"README.md").write_text("Derived from Copernicus Climate Change Service (C3S) Interactive Climate Atlas v2.0, IFCA and Predictia. DOI: 10.24381/cds.h35hb680. CC BY 4.0: https://creativecommons.org/licenses/by/4.0/. Modified by IGE: paired CMIP6 monthly climatological differences, equal model weights, 1995–2014 baseline. Source receipts and exclusions in manifests. Qualification run 52725441792.\n")
    raw=gzip.decompress(Path("tests/fixtures/f26_hf1/graz_tmyx.epw.gz").read_bytes())
    before=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))[8:]
    report={}
    with patch.dict(os.environ,{},clear=True),patch("socket.socket.connect",side_effect=AssertionError("NETWORK_FORBIDDEN")),patch("socket.create_connection",side_effect=AssertionError("NETWORK_FORBIDDEN")):
        for key in t.BUNDLED_PINS:
            scenario,period=key.split("/")
            q=qualification[key]
            for check in q["checks"].values():
                # Exact grid center lookup against independently qualified point.
                sig=t.point(check["grid_cell"],scenario,period)
                np.testing.assert_array_equal(sig["delta_K"],check["delta_K"])
            started=time.perf_counter()
            base=admit_uploaded_epw(raw,calendar_kind="REPRESENTATIVE_YEAR")
            signal=t.point(base.identity["signal_site"],scenario,period)
            lookup=time.perf_counter()-started
            np.testing.assert_array_equal(signal["delta_K"],q["checks"]["Graz Airport"]["delta_K"])
            product=run_quick(base,signal)
            elapsed=time.perf_counter()-started
            assert len(prepare_engine_analysis_frame(product.dataset))==8760
            assert product.files["source_packets/selected_base.epw"]==raw
            after=list(csv.reader(io.StringIO(product.files["climate.epw"].decode())))[8:]
            assert len(after)==len(before)==8760
            assert all(a[:6]==b[:6] and a[9:]==b[9:] for a,b in zip(before,after))
            np.testing.assert_array_equal(product.dataset.data[RH],base.data[RH])
            np.testing.assert_array_equal(product.dataset.data[P],base.data[P])
            report[key]={"admission_and_lookup_seconds":lookup,"full_product_seconds":elapsed,"rows":8760,"epw_bytes":len(product.files["climate.epw"]),"network_calls":0}
            print("F27_REAL_OFFLINE",key,json.dumps(report[key]),flush=True)
    (Path("../../atlas-candidate")/"production-qualification.json").write_text(json.dumps(report,indent=2,sort_keys=True))
    print("F27_REAL_OFFLINE_PASS",len(report),"median_seconds",statistics.median(v["full_product_seconds"] for v in report.values()))
if __name__=="__main__":
    main()

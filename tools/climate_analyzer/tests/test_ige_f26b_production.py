"""Production catalogue, portable source admission and original Graz equivalence."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import numpy as np

from epw_climate_analyzer.engine import f26_production as p, f26_database as db
from test_ige_f26a_database import PACKET,PIN,REQUEST,spatial_fixture


class F26B(unittest.TestCase):
    def setUp(self):
        for name in ("socket.socket.connect","socket.socket.connect_ex"):
            guard=patch(name,side_effect=AssertionError("F26B_NO_HTTP"));guard.start();self.addCleanup(guard.stop)
        env=patch.dict(os.environ,{},clear=False);env.start();self.addCleanup(env.stop)
        for key in ("IGE_F26_DATABASE_DIR","IGE_F26_DATABASE_SHA256"):os.environ.pop(key,None)

    def test_seed_exact_297_original_arrays_signals_and_portable_replay(self):
        start=time.perf_counter(); packet=p.acquire_local(REQUEST)
        actual,proof=p.admit_point_packet(packet,sha256(packet).hexdigest(),REQUEST)
        elapsed=time.perf_counter()-start
        expected,source=db.admit_nex_packet(PACKET.read_bytes(),PIN,REQUEST)
        self.assertEqual(actual,expected)
        self.assertEqual(proof["grid"],source["grid"])
        self.assertEqual(len(proof["parent_annual_tile_sha256"]),33)
        self.assertEqual(packet,p.acquire_local(REQUEST))
        print(f"F26B seeded point export and admission: {elapsed:.3f}s, {len(packet)} bytes")
        with self.assertRaisesRegex(ValueError,"PACKET_HASH"):
            p.admit_point_packet(packet,"0"*64,REQUEST)
        with self.assertRaisesRegex(ValueError,"PACKET_REQUEST"):
            p.admit_point_packet(packet,sha256(packet).hexdigest(),replace(REQUEST,latitude=47.1))

    def test_seed_coverage_nearest_cell_and_missing_scenarios_periods_boundaries(self):
        with p.configured_database() as (root,pin):
            r=p.select_receipts(root,pin,REQUEST)
            self.assertEqual(len(r),33)
            self.assertEqual(p.coverage_info(REQUEST)["annual_tiles"],33)
            self.assertEqual(p.select_receipts(root,pin,replace(REQUEST,latitude=47.15)),r)
            for req in (replace(REQUEST,latitude=46.9806),replace(REQUEST,latitude=47.0),
                replace(REQUEST,scenario="ssp585"),replace(REQUEST,future_window=(2041,2060))):
                with self.assertRaises(p.CoverageMissing):p.select_receipts(root,pin,req)
            # Duplicate identical annual receipts deduplicate; conflicts fail admission.
            self.assertEqual(p.publish_catalog(root,r+r),pin)
            bad={**r[0],"sha256":"0"*64,"file":"0"*64+".npz"}
            with self.assertRaisesRegex(ValueError,"OVERLAPPING"):
                p.publish_catalog(root,r+[bad])
            os.environ["IGE_F26_DATABASE_DIR"]=str(root);os.environ["IGE_F26_DATABASE_SHA256"]=pin
            self.assertEqual(p.acquire_local(REQUEST),p.point_packet(root,pin,REQUEST))
            path=root/r[0]["file"];path.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError,"HASH_OR_SIZE"):p.acquire_local(REQUEST)

    def test_global_builder_regional_hyperslabs_and_partition_catalog(self):
        files=p.bounded_zip(PACKET.read_bytes(),byte_limit=db.MAX_PACKET,member_limit=640)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);manifest,expected=spatial_fixture(root,files)
            rows=p.build_global_year(root/"tiles",root,manifest,"historical",2002,side=1,
                latitude=[47.125,47.375],longitude=[15.375,15.625])
            self.assertEqual(len(rows),4)
            for row in rows:
                _,values=db.read_tile(root/"tiles",row)
                i=[47.125,47.375].index(row["latitude"][0]);j=[15.375,15.625].index(row["longitude"][0])
                for v in db.SPECS:np.testing.assert_array_equal(values[v][:,0,0],expected[v][:,i,j])
            pin=p.publish_catalog(root/"tiles",rows)
            catalog=json.loads((root/"tiles"/(pin+".json")).read_bytes())
            self.assertEqual(catalog["annual"]["historical_2002"]["cells"],4)
            manifest["tas"]["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"NETCDF_HASH"):
                p.build_global_year(root/"tiles",root,manifest,"historical",2002,side=1,
                    latitude=[47.125],longitude=[15.375])

    def test_uncovered_application_fallback_and_corruption_fail_closed(self):
        from test_ige_f26_hf1 import original
        from test_ige_f1_selected_future import signals
        from epw_climate_analyzer.engine.f1_base import admit_uploaded_epw
        from epw_climate_analyzer.future_selected import run_selected_future
        base=admit_uploaded_epw(original(),calendar_kind="REPRESENTATIVE_YEAR")
        req= db.SignalRequest(*base.identity["signal_site"],(2004,2018),(2040,2059))
        sig=signals(delta=1.,humidity_ratio=1.)
        for row in sig.values():row.update(dtr_ratio=1.,rsds_ratio=1.,rlds_ratio=1.,sfcWind_ratio=1.)
        dummy=b"SYNTHETIC FALLBACK CONTROL"
        ev={"source_packet_sha256":sha256(dummy).hexdigest(),"grid":[46.875,15.375],"kind":"SYNTHETIC_CONTROL"}
        kwargs=dict(reference_mode="REPRESENTATIVE_BASE",period_evidence=base.identity["source_provenance"]["period_evidence"],
                    allow_liquid_precipitation_proxy=True)
        with patch("epw_climate_analyzer.future_selected.acquire_nex",return_value=dummy) as acquire, patch("epw_climate_analyzer.future_selected.admit_nex_packet",return_value=(sig,ev)):
            result=run_selected_future(base,req,**kwargs)
            acquire.assert_called_once()
            self.assertIn("source_packets/"+p.ORIGINAL_SOURCE,result.files)
            self.assertNotIn("source_packets/"+p.TILE_SOURCE,result.files)
            acquire.reset_mock()
            with patch.object(p,"acquire_local",side_effect=ValueError("F26B_CORRUPT_TEST")):
                with self.assertRaisesRegex(ValueError,"F26B_CORRUPT_TEST"):run_selected_future(base,req,**kwargs)
            acquire.assert_not_called()

    def test_real_application_default_route_and_replay(self):
        from epw_climate_analyzer.engine_application import run_historical_product,pilot_historical_request
        from epw_climate_analyzer.future_selected import base_from_engine,run_selected_future,replay_selected_future
        from f1_replay_audit import replay_f1_example
        import pandas as pd
        original,_=replay_f1_example()
        historical=run_historical_product(pilot_historical_request())
        base=base_from_engine(historical)
        t=time.perf_counter()
        product=run_selected_future(base,REQUEST,reference_mode="BACKGROUND_REFERENCE",
                retained_sources={"selected_base.sources.zip":historical.files["sources.zip"]})
        elapsed=time.perf_counter()-t
        self.assertEqual(product.files["climate.epw"],original.files["climate.epw"])
        pd.testing.assert_frame_equal(product.dataset.data,original.dataset.data,check_exact=True)
        self.assertIn("source_packets/"+p.TILE_SOURCE,product.files)
        self.assertNotIn("source_packets/"+p.ORIGINAL_SOURCE,product.files)
        with patch.object(p,"acquire_local",side_effect=AssertionError("REPLAY_MUST_NOT_NEED_DATABASE")):
            again=replay_selected_future(product.archive,sha256(product.archive).hexdigest())
        self.assertEqual(again.files["climate.epw"],original.files["climate.epw"])
        print(f"F26B real retained Graz full application: {elapsed:.3f}s, 0 NASA HTTP, byte-identical EPW")

if __name__=="__main__":unittest.main()

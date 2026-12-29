"""Offline qualification: original Graz bytes, spatial ingestion and F1 morph."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.io import netcdf_file

from epw_climate_analyzer.engine import f26_database as db
from epw_climate_analyzer.engine.f1_sources import decode_point
from epw_climate_analyzer.engine.model_sources import bounded_zip

ROOT = Path(__file__).resolve().parents[3]
PACKET = ROOT/"research/ige_cmip6/f1_nex_graz_original_point_sources_20261029.zip"
PIN = "2df672bc6cb2929ca4f59fb8eed061b46561849c0e716a7419d5c56d938b69bd"
REQUEST = db.SignalRequest(47.0707,15.4395)


def synthetic_base():
    # Identical type of control as the existing F1 mathematical qualification.
    from epw_climate_analyzer.climate_model import ClimateLocation
    from epw_climate_analyzer.engine.contracts import ClimateResult, HistoricalRequest, FieldDefinition, QualityStatus
    from epw_climate_analyzer.engine.epw import EPW_FIELDS, serialize_epw
    from epw_climate_analyzer.engine.future import T, TD, RH, P, GHI, LW, WS
    from epw_climate_analyzer.engine.f1_base import admit_base, water_dew, water_es, BUCK, COLLOCATED
    r = HistoricalRequest(REQUEST.latitude,REQUEST.longitude,2023,60,"F26A SYNTHETIC CONTROL")
    h = np.arange(len(r.utc_starts)); t = 9+9*np.sin(2*np.pi*h/len(h))+3*np.sin(2*np.pi*h/24)
    sun = np.maximum(0,np.sin(2*np.pi*(h%24-6)/24))
    f = pd.DataFrame({T:t,TD:water_dew(.65*water_es(t,BUCK),BUCK),RH:65.,P:98000.,
        GHI:350*sun,LW:300.,"direct_normal_radiation_wh_m2":300*sun,
        "diffuse_horizontal_radiation_wh_m2":200*sun,"wind_direction_deg":h%360,WS:2.,
        "total_sky_cover_tenths":4.,"liquid_precipitation_depth_mm":np.where(h%120==0,1.,0.)},index=r.utc_starts)
    defs = {k:FieldDefinition(u,o,"synthetic","Synthetic collocated","Synthetic water control") for k,(_,u,o) in EPW_FIELDS.items()}
    result = ClimateResult(r,f,ClimateLocation(r.latitude,r.longitude,400.),defs,({"id":"synthetic"},),(),(),
        QualityStatus("SYNTHETIC","SYNTHETIC","UNQUALIFIED","TEST_ONLY"),{})
    return admit_base(serialize_epw(result)[0],calendar_kind="ACTUAL_YEAR",pressure_contract=COLLOCATED,water_curve=BUCK)


def spatial_fixture(directory, files, scenario="historical", year=2002, defect=None, netcdf4=False):
    """Expand actual decoded Graz daily values into four distinguishable cells."""
    out, expected = {},{}
    for var in db.SPECS:
        path = db.source_path(scenario,year,var)
        name = path.rsplit("/",1)[1]
        catalogue = f'<catalog><dataset name="{name}" urlPath="{path}"/></catalog>'.encode()
        (directory/f"catalog_{scenario}_{var}.xml").write_bytes(catalogue)
        a,_,_ = decode_point(files[f"{scenario}_{year}_{var}.nc"],var,year,REQUEST)
        shift = .125 if var in ("tas","tasmin","tasmax") else 0.
        values = np.broadcast_to(a[:,None,None],(365,2,2)).copy()
        values[:,0,1] += shift
        values[:,1,0] += 2*shift
        values[:,1,1] += 3*shift
        expected[var] = values
        # Exercise descending latitude and 0–360 longitude.
        if netcdf4:
            from netCDF4 import Dataset
            ds = Dataset(directory/name,"w",format="NETCDF4")
        else:
            ds = netcdf_file(directory/name,"w")
        with ds:
            for k,n in (("time",365),("lat",2),("lon",2)): ds.createDimension(k,n)
            t = ds.createVariable("time","d",("time",)); t.units=f"days since {year}-01-01"; t.calendar="noleap"
            t[:] = np.arange(365)+.5
            la=ds.createVariable("lat","d",("lat",)); la.units="degrees_north"; la[:]=[47.375,47.125]
            lo=ds.createVariable("lon","d",("lon",)); lo.units="degrees_east"; lo[:]=[15.375,15.625]
            v=ds.createVariable(var,"d",("time","lat","lon")); v.units=db.SPECS[var][0]
            v[:]=values[:,::-1,:]
            if var=="tas":
                if defect=="calendar": t.calendar="gregorian"
                if defect=="time": t[1]=t[0]
                if defect=="grid": la[:]=[47.375,47.375]
                if defect=="units": v.units="C"
                if defect=="physical": v[0,0,0]=999.
        out[var] = {"sha256":db.digest(directory/name),"catalog_sha256":sha256(catalogue).hexdigest()}
    return out,expected


class F26Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet=PACKET.read_bytes()
        cls.files=bounded_zip(cls.packet,byte_limit=db.MAX_PACKET,member_limit=640)
        cls.temp=tempfile.TemporaryDirectory()
        cls.receipts,cls.signals,cls.evidence=db.import_point_packet(cls.temp.name,cls.packet,PIN,REQUEST)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        guard=patch("socket.socket.connect",side_effect=AssertionError("F26_OFFLINE_ONLY"))
        guard.start(); self.addCleanup(guard.stop)

    def test_all_297_daily_arrays_exact_and_monthly_signals_exact(self):
        self.assertEqual(len(self.receipts),33)
        for receipt in self.receipts:
            meta,arrays=db.read_tile(self.temp.name,receipt)
            s,y=meta["identity"]["scenario"],meta["identity"]["year"]
            for var in db.SPECS:
                daily,_,_=decode_point(self.files[f"{s}_{y}_{var}.nc"],var,y,REQUEST)
                np.testing.assert_array_equal(arrays[var][:,0,0],daily)
        actual,evidence=db.query(self.temp.name,self.receipts,REQUEST)
        self.assertEqual(actual,self.signals)
        self.assertEqual(evidence["grid"],[47.125,15.375])
        self.assertEqual(len(evidence["annual_tile_sha256"]),33)

    def test_missing_duplicate_wrong_grid_and_boundary_are_denied(self):
        for receipts,req in ((self.receipts[1:],REQUEST),(self.receipts+self.receipts[:1],REQUEST),
                             (self.receipts,replace(REQUEST,latitude=48.1)),
                             (self.receipts,replace(REQUEST,latitude=47.0))):
            with self.assertRaises(ValueError): db.query(self.temp.name,receipts,req)
        with self.assertRaises(ValueError): db.import_point_packet(self.temp.name,self.packet,"0"*64,REQUEST)

    def test_receipt_identity_and_corruption(self):
        row=self.receipts[0]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/row["file"]; p.write_bytes((Path(self.temp.name)/row["file"]).read_bytes())
            with self.assertRaisesRegex(ValueError,"RECEIPT_IDENTITY"):
                db.read_tile(d,{**row,"latitude":[47.375]})
            b=bytearray(p.read_bytes()); b[-1]^=1; p.write_bytes(b)
            with self.assertRaisesRegex(ValueError,"HASH_OR_SIZE"): db.read_tile(d,row)

    def test_spatial_netcdf3_ingestion(self):
        self.check_spatial(False)

    def test_spatial_netcdf4_ingestion(self):
        try: import netCDF4
        except ImportError:
            import os
            if os.environ.get("F26_REQUIRE_NETCDF4"): self.fail("NetCDF4 required in qualification")
            self.skipTest("Optional NetCDF4 dependency not installed")
        self.check_spatial(True)

    def check_spatial(self, netcdf4):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); sources,expected=spatial_fixture(root,self.files,netcdf4=netcdf4)
            r=db.ingest_netcdf(root/"tiles",root,sources,"historical",2002,[47.125,47.375],[15.375,15.625])
            meta,values=db.read_tile(root/"tiles",r)
            for var in db.SPECS: np.testing.assert_array_equal(values[var],expected[var])
            self.assertEqual(meta["sources"]["tas"]["kind"],"original_netcdf")
            sources["tas"]["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"NETCDF_HASH"):
                db.ingest_netcdf(root/"tiles",root,sources,"historical",2002,[47.125],[15.375])

    def test_spatial_rejects_bad_calendar_time_grid_units_and_physics(self):
        for defect in ("calendar","time","grid","units","physical"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as d:
                root=Path(d); sources,_=spatial_fixture(root,self.files,defect=defect)
                with self.assertRaises(ValueError):
                    db.ingest_netcdf(root/"tiles",root,sources,"historical",2002,[47.125,47.375],[15.375,15.625])
                self.assertFalse((root/"tiles").exists())

    def test_actual_graz_signals_morph_equivalence(self):
        from epw_climate_analyzer.engine.f1 import morph_selected
        from epw_climate_analyzer.engine.f1_base import climatology
        base=synthetic_base(); reference=climatology([base])
        actual,tile_evidence=db.query(self.temp.name,self.receipts,REQUEST)
        kw=dict(reference_evidence={"reference_window":[2002,2014],"kind":"SYNTHETIC_CONTROL"},
                nex_evidence=self.evidence,allow_liquid_precipitation_proxy=True)
        a,epw_a,ledger_a,screen_a=morph_selected(base,reference,self.signals,REQUEST,**kw)
        b,epw_b,ledger_b,screen_b=morph_selected(base,reference,actual,REQUEST,**kw)
        pd.testing.assert_frame_equal(a.data,b.data,check_exact=True)
        pd.testing.assert_frame_equal(ledger_a,ledger_b,check_exact=True)
        self.assertEqual(epw_a,epw_b)
        self.assertEqual(screen_a,screen_b)
        self.assertEqual(len(b.data),8760)
        self.assertEqual(screen_b["hard_failure_count"],0)
        self.assertEqual(len(tile_evidence["annual_tile_sha256"]),33)


if __name__=="__main__":
    unittest.main()

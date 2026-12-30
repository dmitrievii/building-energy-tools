import csv
import gzip
import io
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import numpy as np
from epw_climate_analyzer.engine.f1_base import admit_uploaded_epw
from epw_climate_analyzer.engine.f27_quick import morph
from epw_climate_analyzer.engine.f27_tiles import publish, point, CoverageMissing
from epw_climate_analyzer.engine.future import T, TD, RH, Q, P

FIXTURE=Path(__file__).parent/"fixtures/f26_hf1/graz_tmyx.epw.gz"


class QuickTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=gzip.decompress(FIXTURE.read_bytes())
        cls.base=admit_uploaded_epw(cls.raw,calendar_kind="REPRESENTATIVE_YEAR")
        cls.signal={"site":cls.base.identity["signal_site"],"delta_K":np.linspace(1,3,12).tolist(),
            "scenario":"ssp245","reference_window":[1995,2014],"future_window":[2041,2060]}

    def test_exact_graz_full_export(self):
        started=time.monotonic()
        f,epw,d=morph(self.base,self.signal)
        print("F27 exact Graz morph and EPW seconds",time.monotonic()-started)
        self.assertEqual(len(f),8760)
        self.assertEqual(self.base.epw,self.raw)
        np.testing.assert_array_equal(f[RH],self.base.data[RH])
        np.testing.assert_array_equal(f[P],self.base.data[P])
        self.assertTrue(np.all(f[TD]<=f[T]+1e-8))
        self.assertLess(d["max_dewpoint_vapour_residual_Pa"],1e-5)
        self.assertLess(d["EPW_readback"]["max_RH_closure_residual_pp"],1e-7)
        np.testing.assert_allclose(np.ptp(f[T].to_numpy().reshape(-1,24),axis=1),
            np.ptp(self.base.data[T].to_numpy().reshape(-1,24),axis=1),rtol=0,atol=1e-10)
        before=list(csv.reader(io.StringIO(self.raw.decode("utf-8-sig"))))[8:]
        after=list(csv.reader(io.StringIO(epw.decode())))[8:]
        self.assertTrue(all(a[:6]==b[:6] and a[9:]==b[9:] for a,b in zip(before,after)))
        self.assertAlmostEqual(sum(float(r[33]) for r in after),989.3,places=6)

    def test_murphy_koop_chart_guides_wide_viewport(self):
        import pandas as pd
        import plotly.graph_objects as go
        from epw_climate_analyzer.charts import _add_psychrometric_metric_layers
        from epw_climate_analyzer.humidity_display import source_humidity_chart, humidity_ratio
        frame=pd.DataFrame({"atmospheric_station_pressure_pa":[97000.]})
        frame.attrs["ige_display_water_curve"]="MURPHY_KOOP_WATER"
        @source_humidity_chart
        def draw(df,chart_type):
            fig=go.Figure()
            _add_psychrometric_metric_layers(fig,chart_type,97000.,(-160.,65.),(0.,35.),(-20.,130.),
                ["Relative humidity","Dry-bulb temperature","Humidity ratio","Wet-bulb temperature",
                 "Vapour pressure","Specific volume","Enthalpy"])
            self.assertGreater(len(fig.data),0)
            self.assertFalse(any(str(trace.name).startswith("Twb") for trace in fig.data))
            with self.assertRaisesRegex(ValueError,"DOMAIN"):
                humidity_ratio(60.,1.,97000.)
            if chart_type=="T-d":
                self.assertTrue(all(-150.15<float(x)<58.85 for trace in fig.data for x in trace.x))
        for kind in ("T-d","i-d"):draw(frame,kind)

    def test_missing_and_invalid_signal_refused(self):
        for bad in ([1]*11,[float("nan")]*12,[100]*12):
            with self.assertRaises(ValueError): morph(self.base,{**self.signal,"delta_K":bad})
        with self.assertRaisesRegex(ValueError,"SITE"):
            morph(self.base,{**self.signal,"site":[0,0]})

    def test_global_grid_fixture_missing_and_corruption(self):
        # Synthetic only; this deliberately does not qualify Copernicus coverage.
        lat=np.arange(-89.5,90);lon=np.arange(-179.5,180)
        a=np.broadcast_to(np.arange(12)[:,None,None],(12,180,360)).astype(float).copy()
        a[:,0,0]=np.nan
        with tempfile.TemporaryDirectory() as root:
            with patch.dict(os.environ,{"IGE_F27_ATLAS_DIR":str(Path(root)/"absent")},clear=True):
                with self.assertRaises(CoverageMissing):point([0,0],"ssp245","2050")
            _,m=publish(root,lat,lon,a,scenario="ssp245",period="2050",
                provenance={"model":"SYNTHETIC TEST ONLY","original_sha256":{"test":"synthetic"}})
            self.assertEqual(m["complete_cells"],64799)
            for site in ([47,15],[25,55],[-33,151],[1,179.9],[1,-179.9]):
                s=point(site,"ssp245","2050",root)
                self.assertEqual(s["delta_K"],list(range(12)))
            with self.assertRaises(CoverageMissing):point([-89.5,-179.5],"ssp245","2050",root)
            with self.assertRaises(CoverageMissing):point([0,0],"ssp585","2050",root)
            entry=m["tiles"]["0:0"]
            p=Path(root)/"ssp245/2050"/entry["name"]
            p.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError,"HASH"):point([-89,-178],"ssp245","2050",root)

    def test_public_application_adapter(self):
        # Local lightweight executor lacks Streamlit/application dependencies;
        # dedicated CI executes this integration with full requirements.
        from epw_climate_analyzer.future_quick import run_quick
        from epw_climate_analyzer.engine_analysis import prepare_engine_analysis_frame
        signal={**self.signal,"source":"SYNTHETIC TEST ONLY","grid_cell":[47,15],"provenance":{"model":"SYNTHETIC"}}
        product=run_quick(self.base,signal)
        self.assertEqual(product.report["product_kind"],"F27_QUICK_FUTURE")
        self.assertEqual(len(prepare_engine_analysis_frame(product.dataset)),8760)
        self.assertEqual(product.files["source_packets/selected_base.epw"],self.raw)

    def test_netcdf_monthly_admission(self):
        try:
            from netCDF4 import Dataset, date2num
        except ImportError:
            if os.environ.get("F26_REQUIRE_NETCDF4"): raise
            self.skipTest("NetCDF4 unavailable in lightweight executor")
        from datetime import datetime
        from hashlib import sha256
        from scripts.ige_f27_atlas import read_original
        units="days since 2000-01-01"
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"synthetic.nc"
            with Dataset(p,"w") as ds:
                ds.source_id="SYNTHETIC";ds.variant_label="r1i1p1f1";ds.experiment_id="historical"
                for name,n in (("time",12),("lat",180),("lon",360),("bnds",2)): ds.createDimension(name,n)
                ds.createVariable("lat","f8",("lat",))[:]=np.arange(89.5,-90,-1)
                ds.createVariable("lon","f8",("lon",))[:]=np.arange(.5,360)
                dates=[datetime(2001,m,1) for m in range(1,13)]+[datetime(2002,1,1)]
                nums=date2num(dates,units)
                t=ds.createVariable("time","f8",("time",)); t.units=units;t.bounds="time_bnds"
                t[:]=(nums[:-1]+nums[1:])/2
                ds.createVariable("time_bnds","f8",("time","bnds"))[:]=np.column_stack((nums[:-1],nums[1:]))
                tas=ds.createVariable("tas","f8",("time","lat","lon"),zlib=True)
                tas.units="K";tas.cell_methods="time: mean"
                for m in range(12):tas[m,:,:]=273.15+m
            pinned=sha256(p.read_bytes()).hexdigest()
            a,b,f=read_original(p,pinned,(2001,2001),"historical","SYNTHETIC","r1i1p1f1")
            np.testing.assert_array_equal(a,np.arange(-89.5,90))
            np.testing.assert_allclose(f[:,100,100],np.arange(12),atol=1e-12)
            with self.assertRaisesRegex(ValueError,"MISSING_MONTH"):
                read_original(p,pinned,(2001,2002),"historical","SYNTHETIC","r1i1p1f1")
            with self.assertRaisesRegex(ValueError,"HASH"):
                read_original(p,"0"*64,(2001,2001),"historical","SYNTHETIC","r1i1p1f1")

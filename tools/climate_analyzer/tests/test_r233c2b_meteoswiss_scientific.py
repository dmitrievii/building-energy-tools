"""Independent synthetic reference tests, not live-source evidence."""
import unittest
import numpy as np
import pandas as pd
from epw_climate_analyzer.meteoswiss_registry import (
    REGISTRY, reconcile_dictionary, normalize_parameter, normalize_all, bounds_for,
)
from epw_climate_analyzer.meteoswiss_scientific import (
    convert_physical, irradiation, humidity_ratio, circular_mean,
    quality_semantics, calendar_aggregate, capability, wind_direction_statistics,
)

def dataset(code, resolution, dates, values, unit, desc):
    f=pd.DataFrame({code:values},index=pd.to_datetime(dates,utc=True))
    f.attrs.update(resolution=resolution,station_id="BER",provider="meteoswiss")
    meta=pd.DataFrame([(code,resolution,unit,desc)],columns=["parameter","granularity","unit","description"])
    audit=reconcile_dictionary(meta)
    windows={code:[(pd.Timestamp("1900-01-01",tz="UTC"),None)]}
    return normalize_parameter(f,code,audit,windows)

class ScientificTests(unittest.TestCase):
    def test_exact_registry_coverage(self):
        counts={r:sum(s.resolution==r for s in REGISTRY.values()) for r in "thdmy"}
        self.assertEqual(counts,{"t":24,"h":22,"d":24,"m":19,"y":19})
        self.assertEqual(len(REGISTRY),108)
        self.assertNotIn("tre005hx",REGISTRY)
        self.assertNotIn("ods000m0",REGISTRY)

    def test_dimension_conversions(self):
        self.assertAlmostEqual(irradiation(300,1/6),50)
        self.assertAlmostEqual(convert_physical(18,"J/cm²","Wh/m²"),50)
        self.assertEqual(convert_physical(950,"hPa","Pa"),95000)
        self.assertAlmostEqual(convert_physical(36,"km/h","m/s"),10)
        self.assertEqual(convert_physical(45,"min","s"),2700)
        with self.assertRaises(ValueError):
            convert_physical(1,"W/m²","Wh/m²")
        self.assertAlmostEqual(float(humidity_ratio(1000,100000)),.62198/99)
        self.assertTrue(np.isnan(humidity_ratio(100000,100000)))

    def test_instantaneous_not_interval_mean(self):
        f=dataset("tre200s0","t",["2024-01-01 01:10"],[5],"°C","current value")
        self.assertEqual(f.hours.iloc[0],0)
        self.assertEqual(f.start.iloc[0],f.end.iloc[0])
        with self.assertRaises(ValueError):
            calendar_aggregate(f,"day")
        q=dataset("htoautd0","d",["2024-01-01"],[3],"cm","morning measurement at 6 UTC")
        self.assertEqual(q.start.iloc[0].hour,6)
        self.assertEqual(q.hours.iloc[0],0)

    def test_calendar_energy(self):
        f=dataset("gre000m0","m",["2023-02-01","2024-02-01"],[100,100],"W/m²","monthly mean")
        self.assertEqual(f.value.tolist(),[67200,69600])
        y=dataset("gre000y0","y",["2023-01-01","2024-01-01"],[100,100],"W/m²","annual mean")
        self.assertEqual(y.value.tolist(),[876000,878400])

    def test_calendar_weighting_and_incomplete(self):
        f=dataset("tre200m0","m",["2023-12-01","2024-01-01","2024-02-01"],[0,10,20],"°C","monthly mean")
        a=calendar_aggregate(f,"season")
        self.assertEqual(a.index[0],pd.Timestamp("2023-12-01",tz="UTC"))
        self.assertAlmostEqual(a.value.iloc[0],(31*0+31*10+29*20)/91)
        self.assertEqual(a.coverage.iloc[0],1)
        self.assertTrue(calendar_aggregate(f,"year").value.isna().all())
        with self.assertRaises(ValueError):
            calendar_aggregate(f,"day")

    def test_true_extrema_and_missing_coverage(self):
        f=dataset("tre200mx","m",["2023-12-01","2024-01-01","2024-02-01"],[2,5,4],"°C","absolute monthly maximum")
        self.assertEqual(calendar_aggregate(f,"season").value.iloc[0],5)
        f.loc[f.index[1],"value"]=np.nan
        a=calendar_aggregate(f,"season")
        self.assertTrue(pd.isna(a.value.iloc[0]))
        self.assertAlmostEqual(a.coverage.iloc[0],60/91)

    def test_precipitation_day_and_historical_synop(self):
        f=dataset("rre150d0","d",["2024-01-01"],[3],"mm","daily total")
        self.assertEqual(f.start.iloc[0].hour,6)
        self.assertEqual(f.attrs["quantity"],"total_precipitation_mm")
        with self.assertRaises(ValueError):
            calendar_aggregate(f,"day")
        self.assertEqual(calendar_aggregate(f,"day",day_offset_hours=6).value.iloc[0],3)
        f=dataset("gre000h0","h",["2017-12-31 16:00","2018-01-01 16:00"],[100,100],"W/m2","hourly mean")
        self.assertEqual(f.end.iloc[0],pd.Timestamp("2017-12-31 16:40",tz="UTC"))
        self.assertEqual(f.end.iloc[1],pd.Timestamp("2018-01-01 16:00",tz="UTC"))

    def test_flags_and_direction(self):
        self.assertAlmostEqual(circular_mean([350,10]),0)
        self.assertTrue(np.isnan(circular_mean([0,180])))
        self.assertTrue(np.isnan(circular_mean([0],[0])))
        q=quality_semantics("meteoswiss","01",meanings={"01":"valid"},lifecycle="historical",validation="valid")
        self.assertEqual(q["provider_quality_raw"],"01")
        self.assertEqual(q["provider_quality_meaning"],"unknown")
        self.assertEqual(q["review_status"],"unknown")
        self.assertEqual(q["validation_status"],"valid")

    def test_inventory_and_unknown_codes(self):
        f=pd.DataFrame({"tre200h0":[0],"unknown_x":[5]},index=pd.to_datetime(["2024-01-01 01:00"],utc=True))
        f.attrs.update(resolution="h",station_id="BER")
        raw=pd.DataFrame([("tre200h0","h","°C","hourly mean"),("unknown_x","h","m","hourly mean")],
                         columns=["parameter","granularity","unit","description"])
        audit=reconcile_dictionary(raw)
        self.assertEqual(audit["unknown_x"]["status"],"unmapped")
        accepted,report=normalize_all(f,audit,{})
        self.assertFalse(accepted)
        self.assertEqual(report["unknown_x"]["status"],"unmapped_or_unreconciled")
        self.assertEqual(report["tre200h0"]["status"],"refused")

    def test_capability_resolution_and_coincidence(self):
        t=dataset("tre200h0","h",["2024-01-01 01:00"],[0],"°C","hourly mean")
        r=dataset("ure200h0","h",["2024-01-01 02:00"],[50],"%","hourly mean")
        p=dataset("prestah0","h",["2024-01-01 01:00"],[950],"hPa","hourly mean")
        self.assertFalse(capability("psychrometric_samples",{"t":t,"r":r,"p":p})[0])
        self.assertTrue(capability("hourly_temperature_profile",{"t":t})[0])
        m=dataset("tre200m0","m",["2024-01-01"],[0],"°C","monthly mean")
        self.assertFalse(capability("day_hour_heatmap",{"t":m})[0])
        self.assertTrue(capability("temperature_statistics",{"t":m})[0])
        self.assertFalse(capability("unqualified_hvac_engine",{"t":t})[0])

    def test_paired_wind_excludes_calm(self):
        dates=["2024-01-01 01:00","2024-01-01 02:00","2024-01-01 03:00"]
        d=dataset("dkl010h0","h",dates,[350,10,180],"degree","hourly mean")
        s=dataset("fkl010h0","h",dates,[2,2,0],"m/s","hourly mean")
        result=wind_direction_statistics(d,s)
        self.assertAlmostEqual(result["direction_deg"],0)
        self.assertEqual(result["calm_records"],1)
        self.assertEqual(result["valid_records"],2)

if __name__=="__main__":
    unittest.main()

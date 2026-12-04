"""Synthetic reference checks for independent SwissMetNet physics adapter."""
import unittest
import pandas as pd
import numpy as np
from epw_climate_analyzer.meteoswiss_physics import (
    parameter_dictionary, inventory_windows, interval_bounds,
    normalize_observations, merge_native, make_hourly_dataset,
)

def fixture(res, dates, values):
    f = pd.DataFrame(values, index=pd.to_datetime(dates, utc=True))
    f.attrs.update(provider="meteoswiss", station_id="BER", resolution=res)
    return f

def metadata(rows):
    return parameter_dictionary(pd.DataFrame(rows, columns=["parameter","unit","description"]))

def windows(codes):
    return inventory_windows(pd.DataFrame([("BER", c, "01.01.1900", "") for c in codes],
        columns=["station_abbr","parameter","start_date","end_date"]), "BER")

class PhysicsTests(unittest.TestCase):
    def test_native_hourly_units_and_missing(self):
        raw = fixture("h", ["2024-01-01 01:00","2024-01-01 02:00"], {
            "tre200h0":[-2,0], "ure200h0":[80,101], "prestah0":[950,0],
            "gre000h0":[120,0], "ods000h0":[30,np.nan],
            "sre000h0":[45,61], "rre150h0":[0,3], "pp0qnhh0":[1013,1014]})
        meta = metadata([
            ("tre200h0","°C","hourly mean"),("ure200h0","%","hourly mean"),
            ("prestah0","hPa","hourly mean"),("gre000h0","W/m²","hourly mean"),
            ("ods000h0","W/m²","hourly mean"),("sre000h0","min","hourly total"),
            ("rre150h0","mm","hourly total")])
        f,a = normalize_observations(raw,meta,windows(meta),resolution="h")
        self.assertEqual(f.at[f.index[0],"atmospheric_station_pressure_pa"],95000)
        self.assertEqual(f["global_horizontal_radiation_wh_m2"].tolist(),[120,0])
        self.assertEqual(f["diffuse_horizontal_radiation_wh_m2"].iloc[0],30)
        self.assertEqual(f["sunshine_duration_s"].iloc[0],2700)
        self.assertTrue(pd.isna(f["relative_humidity_pct"].iloc[1]))
        self.assertTrue(pd.isna(f["atmospheric_station_pressure_pa"].iloc[1]))
        self.assertTrue(pd.isna(f["sunshine_duration_s"].iloc[1]))
        self.assertEqual(f["meteoswiss_total_precipitation_mm"].tolist(),[0,3])
        self.assertNotIn("liquid_precipitation_depth_mm",f)
        self.assertNotIn("direct_normal_radiation_wh_m2",f)
        ds=make_hourly_dataset(f,dict(station_id="BER",name="Bern",region="BE",
                  latitude=46.99,longitude=7.46,elevation_m=553))
        self.assertEqual(ds.temporal.interval_semantics,"interval_end")
        self.assertEqual(ds.temporal.native_interval_minutes,60)

    def test_monthly_energy_duration_and_native_minimum(self):
        raw=fixture("m",["2023-02-01","2024-02-01","2024-03-01"],
                    {"gre000m0":[100,100,100],"tre200mn":[-9,-8,-3]})
        meta=metadata([("gre000m0","W/m2","monthly mean"),("tre200mn","°C","absolute monthly minimum")])
        f,a=normalize_observations(raw,meta,windows(meta),resolution="m")
        self.assertEqual(f["global_horizontal_radiation_wh_m2"].tolist(),[67200,69600,74400])
        self.assertEqual(f["dry_bulb_temperature_min_c"].tolist(),[-9,-8,-3])
        self.assertEqual(f.attrs["canonical_time_granularity"],"calendar_month")
        with self.assertRaises(ValueError):
            make_hourly_dataset(f,{})

    def test_synop_boundary(self):
        idx=pd.to_datetime(["2017-12-31 16:00","2018-01-01 16:00"],utc=True)
        b=interval_bounds(idx,"h")
        self.assertEqual(b.start.iloc[0],pd.Timestamp("2017-12-31 15:40",tz="UTC"))
        self.assertEqual(b.end.iloc[0],pd.Timestamp("2017-12-31 16:40",tz="UTC"))
        self.assertEqual(b.start.iloc[1],pd.Timestamp("2018-01-01 15:00",tz="UTC"))
        f=fixture("h",idx,{"tre200h0":[0,1]})
        m=metadata([("tre200h0","°C","hourly mean")])
        f,_=normalize_observations(f,m,windows(m),resolution="h")
        with self.assertRaises(ValueError):
            make_hourly_dataset(f,{})

    def test_metadata_inventory_gate(self):
        f=fixture("h",["2024-01-01 01:00"],{"tre200h0":[4],"gre000h0":[100],"ure200h0":[70]})
        m=metadata([("tre200h0","°C","hourly mean"),("gre000h0","Wh/m2","hourly sum"),
                    ("ure200h0","%","hourly mean")])
        out,a=normalize_observations(f,m,windows(["tre200h0","gre000h0"]),resolution="h")
        self.assertEqual(list(out),["dry_bulb_temperature_c"])
        self.assertEqual(a["gre000h0"]["status"],"metadata_mismatch")
        self.assertEqual(a["ure200h0"]["status"],"inventory_missing")
        with self.assertRaises(ValueError):
            normalize_observations(f,m,{},resolution="h")

    def test_boundary_deduplication(self):
        a=fixture("h",["2024-01-01 01:00"],{"tre200h0":[2]})
        b=a.copy()
        self.assertEqual(len(merge_native([a,b])),1)
        b.iloc[0,0]=3
        with self.assertRaises(ValueError):
            merge_native([a,b])

    def test_parameter_schema_refusal(self):
        with self.assertRaises(ValueError):
            parameter_dictionary(pd.DataFrame({"unrecognized":["tre200h0"]}))

if __name__=="__main__":
    unittest.main()

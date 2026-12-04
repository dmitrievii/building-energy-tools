import unittest
import pandas as pd
from epw_climate_analyzer.meteoswiss import (
    DATA, COLLECTION, assets_from_item, parse_observations, read_csv,
)
from epw_climate_analyzer.meteoswiss_audit import native_bounds, quality_context, probe_payload

class NativeResolutionTests(unittest.TestCase):
    def test_all_native_resolution_lifecycles(self):
        names = ["ogd-smn_ber_t_now.csv","ogd-smn_ber_h_recent.csv",
                 "ogd-smn_ber_d_historical_2020-2029.csv","ogd-smn_ber_m_recent.csv",
                 "ogd-smn_ber_y.csv","ogd-smn_ber_y_now.csv"]
        item={"id":"ber","collection":COLLECTION,"assets":{n:{"href":f"{DATA}/ber/{n}"} for n in names}}
        assets=assets_from_item(item,"BER",include_now=True)
        self.assertEqual({a.resolution for a in assets},set("thdmy"))
        self.assertEqual(len(assets),5)
        self.assertEqual(len(assets_from_item(item,"BER")),4)
        self.assertTrue(quality_context(assets[0],"htoauts0")["automatic_snow_not_official"])

    def test_calendar_boundaries(self):
        for r,date,h in [("t","2024-01-01 01:10",1/6),("h","2024-01-01 01:00",1),
                         ("m","2024-02-01",696),("y","2024-01-01",8784),("y","2023-01-01",8760)]:
            idx=pd.to_datetime([date],utc=True)
            self.assertAlmostEqual(native_bounds(idx,r).hours.iloc[0],h)
        idx=pd.to_datetime(["2024-01-01"],utc=True)
        with self.assertRaises(ValueError):
            native_bounds(idx,"d")
        self.assertEqual(native_bounds(idx,"d",daily_kind="precipitation_snow").start.iloc[0].hour,6)
        self.assertEqual(native_bounds(idx,"d",daily_kind="ordinary").start.iloc[0].hour,0)

    def test_all_resolutions_and_flags(self):
        for r,stamp in [("t","01.01.2024 00:10"),("h","01.01.2024 01:00"),
                         ("d","03.01.2024 00:00"),("m","01.02.2024 00:00"),("y","01.01.2024 00:00")]:
            raw=f"station_abbr;reference_timestamp;value;quality_flag;category\nBER;{stamp};0;01;A\n".encode("cp1252")
            f=parse_observations(raw,"BER",r)
            self.assertEqual(f.iloc[0].value,0)
            self.assertEqual(f.iloc[0].quality_flag,"01")
            self.assertEqual(f.iloc[0].category,"A")
            self.assertEqual(f.attrs["resolution"],r)

    def test_csv_shape(self):
        for bad in [b"a;a\n1;2\n",b"a;b\n1;2;3\n",b"a;b\n1\n"]:
            with self.assertRaises(ValueError):
                read_csv(bad)

    def test_invalid_calendar_alignment(self):
        for r,stamp in [("t","01.01.2024 00:11"),("d","01.01.2024 01:00"),("y","01.02.2024 00:00")]:
            with self.assertRaises(ValueError):
                parse_observations(f"station_abbr;reference_timestamp;value\nBER;{stamp};1\n".encode(),"BER",r)

    def test_quality_not_certified(self):
        from epw_climate_analyzer.meteoswiss import ArchiveAsset
        a=ArchiveAsset("BER","t","x","https://example.org","now")
        c=quality_context(a,"htoauts0")
        self.assertTrue(c["realtime_preliminary"])
        self.assertEqual(c["official_per_value_quality"],"not_established")

if __name__=="__main__":
    unittest.main()

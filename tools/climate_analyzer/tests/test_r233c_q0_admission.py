"""Q0 targeted regressions for independently reproduced admission failures."""
import unittest
import numpy as np
import pandas as pd

from epw_climate_analyzer.meteoswiss import parse_stations
from epw_climate_analyzer.meteoswiss_physics import merge_native
from epw_climate_analyzer.meteoswiss_scientific import capability, wind_direction_statistics

HEADER=("station_abbr;station_name;station_canton;station_height_masl;"
        "station_coordinates_wgs84_lat;station_coordinates_wgs84_lon\n")
INDEX=pd.to_datetime(["2024-01-01 01:00"],utc=True)

def archive(v):
    f=pd.DataFrame({"quality_flag":pd.array([v],dtype="string")},index=INDEX)
    f.attrs.update(provider="meteoswiss",station_id="BER",resolution="h",network="smn")
    return f

def series(q,v,network="smn",stat="mean"):
    f=pd.DataFrame({"start":INDEX-pd.Timedelta(hours=1),"end":INDEX,"value":[v]},index=INDEX)
    f.attrs.update(quantity=q,network=network,series_kind="original" if network=="smn" else "homogenized",
                   station_id="BER",provider="meteoswiss",resolution="h",statistic=stat)
    return f

class Q0AdmissionTests(unittest.TestCase):
    def test_station_coordinate_missing_or_invalid(self):
        for row in ("BER;Bern;BE;553;;7.46\n","BER;Bern;BE;553;bad;7.46\n",
                    "BER;Bern;BE;553;46.99;\n","BER;Bern;BE;553;91;7.46\n",
                    "BER; ;BE;553;46.99;7.46\n"):
            with self.subTest(row=row),self.assertRaises(ValueError):
                parse_stations((HEADER+row).encode("cp1252"))
        self.assertEqual(len(parse_stations((HEADER+"BER;Bern;BE;553;46.99;7.46\n").encode())),1)

    def test_nullable_revision_conflict(self):
        for a,b in [(None,"01"),("01",None),("01","02")]:
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):
                merge_native([archive(a),archive(b)])
        self.assertEqual(len(merge_native([archive(None),archive(None)])),1)
        self.assertEqual(len(merge_native([archive("01"),archive("01")])),1)

    def test_archive_schema_and_network_identity(self):
        a,b=archive("01"),archive("01")
        b.attrs["network"]="nbcn"
        with self.assertRaises(ValueError):
            merge_native([a,b])
        b=archive("01").rename(columns={"quality_flag":"other"})
        with self.assertRaises(ValueError):
            merge_native([a,b])

    def test_psychrometric_collection_identity(self):
        t=series("dry_bulb_temperature_c",0)
        r=series("relative_humidity_pct",50,"nbcn")
        p=series("atmospheric_station_pressure_pa",95000)
        self.assertFalse(capability("psychrometric_samples",dict(t=t,r=r,p=p))[0])
        r=series("relative_humidity_pct",50)
        self.assertTrue(capability("psychrometric_samples",dict(t=t,r=r,p=p))[0])
        r.attrs.pop("station_id")
        self.assertFalse(capability("psychrometric_samples",dict(t=t,r=r,p=p))[0])

    def test_wind_collection_identity(self):
        d=series("wind_direction_deg",350,stat="direction")
        s=series("wind_speed_m_s",2,"nbcn")
        with self.assertRaises(ValueError):
            wind_direction_statistics(d,s)
        s=series("wind_speed_m_s",2)
        self.assertAlmostEqual(wind_direction_statistics(d,s)["direction_deg"],350)

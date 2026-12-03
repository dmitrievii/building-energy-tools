import io
import os
import unittest
from zipfile import ZipFile

import pandas as pd

from epw_climate_analyzer.dwd import (
    BASE, parse_archive_index, parse_station_metadata, parse_product_zip,
    fetch_catalogue, fetch_station_dataset,
)

def archive(product, code, station="00044"):
    return parse_archive_index(product,
        f'<a href="10minutenwerte_{code}_{station}_20200101_20251231_hist.zip">archive</a>')[0]

def zipped(text):
    stream = io.BytesIO()
    with ZipFile(stream,"w") as z:
        z.writestr("produkt_test.txt",text)
    return stream.getvalue()

class DWDContract(unittest.TestCase):
    def test_metadata_and_archive_identity(self):
        rows = parse_station_metadata(
            "Stations_id von_datum bis_datum Stationshoehe geoBreite geoLaenge Stationsname Bundesland\n"
            "00044 20000101 20251231 40 52.1 9.2 Test Stadt   Niedersachsen\n".encode("latin-1"))
        self.assertEqual(rows.iloc[0].station_id,"00044")
        self.assertEqual(rows.iloc[0]["name"],"Test Stadt")
        a=archive("air_temperature","TU")
        self.assertTrue(a.url.startswith(BASE))
        self.assertEqual(a.station_id,"00044")
        with self.assertRaises(ValueError):
            parse_archive_index("air_temperature",'<a href="10minutenwerte_TU_00044_19900101_19991231_hist.zip">old</a>')

    def test_physical_conversions_and_missing_values(self):
        a=archive("air_temperature","TU")
        start,end=pd.Timestamp("2024-01-01",tz="UTC"),pd.Timestamp("2024-01-02",tz="UTC")
        text="STATIONS_ID;MESS_DATUM;QN;PP_10;TT_10;RF_10;eor\n44;202401010000;3;1000;10;50;eor\n44;202401010010;3;-999;-999;60;eor\n"
        fields=["atmospheric_station_pressure_pa","dry_bulb_temperature_c","relative_humidity_pct"]
        f=parse_product_zip(a,zipped(text),fields,start,end)
        self.assertEqual(f.iloc[0][fields[0]],100000)
        self.assertEqual(f.iloc[0][fields[1]],10)
        self.assertTrue(pd.isna(f.iloc[1][fields[0]]))
        self.assertEqual(f.iloc[0]["quality_flag__dwd_air_temperature_QN"],3)
        solar=archive("solar","SOLAR")
        f=parse_product_zip(solar,zipped("STATIONS_ID;MESS_DATUM;QN;GS_10;DS_10;eor\n44;202401010010;3;36;18;eor\n"),
            ["global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2"],start,end)
        self.assertAlmostEqual(f.iloc[0]["global_horizontal_radiation_wh_m2"],100)
        self.assertAlmostEqual(f.iloc[0]["diffuse_horizontal_radiation_wh_m2"],50)

    def test_mismatched_station_refused(self):
        a=archive("wind","wind")
        with self.assertRaisesRegex(ValueError,"identity mismatch"):
            parse_product_zip(a,zipped("STATIONS_ID;MESS_DATUM;FF_10;DD_10\n45;202401010000;3;90\n"),
                ["wind_speed_m_s"],"2024-01-01","2024-01-02")

    def test_canonical_activation_payload(self):
        a=archive("air_temperature","TU")
        station=dict(station_id="00044",name="Test",latitude=52.1,longitude=9.2,elevation_m=40,state="Test")
        payload=zipped("STATIONS_ID;MESS_DATUM;QN;TT_10;eor\n44;202401010000;3;10;eor\n44;202401010010;3;11;eor\n")
        d=fetch_station_dataset(station,[a],"2024-01-01","2024-01-01T00:10:00",
            ["dry_bulb_temperature_c"],get=lambda _:payload)
        self.assertEqual(d.temporal.native_interval_minutes,10)
        self.assertEqual(d.temporal.calendar_mode,"historical")
        self.assertEqual(d.provenance.provider_station_id,"00044")
        self.assertEqual(str(d.data.index.tz),"UTC")
        self.assertEqual(d.data.dry_bulb_temperature_c.tolist(),[10,11])

    @unittest.skipUnless(os.environ.get("IGE_DWD_LIVE_TEST")=="1","Explicit official live archive gate")
    def test_live_catalogue_and_archive(self):
        rows, archives=fetch_catalogue()
        self.assertGreater(len(rows),100)
        candidates=[a for a in archives if a.product=="air_temperature" and a.station_id in set(rows.station_id)
                    and a.start<=pd.Timestamp("2024-06-01",tz="UTC")<=a.end]
        self.assertTrue(candidates)
        a=candidates[0]
        station=rows.loc[rows.station_id.eq(a.station_id)].iloc[0]
        d=fetch_station_dataset(station,archives,"2024-06-01","2024-06-01T23:50:00",
            ["dry_bulb_temperature_c","relative_humidity_pct","atmospheric_station_pressure_pa"])
        self.assertGreater(d.data.dry_bulb_temperature_c.notna().sum(),0)
        self.assertIn("opendata.dwd.de",d.provenance.source_reference)

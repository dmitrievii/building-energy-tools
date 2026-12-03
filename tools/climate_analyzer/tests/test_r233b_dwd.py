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
        old=parse_archive_index("air_temperature",'<a href="10minutenwerte_TU_00044_19900101_19991231_hist.zip">old</a>')[0]
        self.assertEqual(old.start,pd.Timestamp("1989-12-31T23:00:00Z"))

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

    def test_fixed_mez_in_summer_and_transition_gap(self):
        a=parse_archive_index("air_temperature",'<a href="10minutenwerte_TU_00044_19990101_20001231_hist.zip">old</a>')[0]
        data=zipped("STATIONS_ID;MESS_DATUM;TT_10;eor\n44;199907011200;12;eor\n44;199912312350;3;eor\n44;200001010000;4;eor\n")
        f=parse_product_zip(a,data,["dry_bulb_temperature_c"],"1999-01-01","2000-01-02")
        self.assertEqual(list(f.index),list(pd.to_datetime(["1999-07-01T11:00:00Z","1999-12-31T22:50:00Z","2000-01-01T00:00:00Z"],utc=True)))
        self.assertEqual(len(f),3)  # Do not invent records in the transition gap.

    def test_total_precipitation_not_liquid_and_indicator_preserved(self):
        from epw_climate_analyzer.climate_model import aggregation_semantics_for
        a=archive("precipitation","nieder")
        fields=["total_precipitation_depth_mm","precipitation_duration_min"]
        f=parse_product_zip(a,zipped("STATIONS_ID;MESS_DATUM;QN;RWS_10;RWS_DAU_10;RWS_IND_10;eor\n44;202401010010;3;1.2;8;1;eor\n44;202401010020;1;-999;-999;2;eor\n"),fields,"2024-01-01","2024-01-02")
        self.assertEqual(f.iloc[0][fields[0]],1.2)
        self.assertEqual(f.iloc[0][fields[1]],8)
        self.assertTrue(pd.isna(f.iloc[1][fields[0]]))
        self.assertEqual(f.iloc[1]["dwd_precipitation_indicator"],2)
        self.assertNotIn("liquid_precipitation_depth_mm",f.columns)
        self.assertEqual(aggregation_semantics_for(fields[0]),"sum")

    def test_total_precipitation_periods_preserve_missing_and_observed_sums(self):
        from epw_climate_analyzer.dwd_ui import total_precipitation_table
        from epw_climate_analyzer.historical_capabilities import available_historical_pages
        index=pd.to_datetime(["2024-01-01T00:10:00Z","2024-01-01T00:20:00Z","2024-01-03T00:10:00Z"],utc=True)
        frame=pd.DataFrame({"total_precipitation_depth_mm":[0.0,1.2,0.3]},index=index)
        daily=total_precipitation_table(frame,"total_precipitation_depth_mm","daily")
        self.assertAlmostEqual(daily.iloc[0]["observed_sum"],1.2)
        self.assertTrue(pd.isna(daily.iloc[1]["observed_sum"]))
        self.assertEqual(daily["valid_records"].tolist(),[2,0,1])
        monthly=total_precipitation_table(frame,"total_precipitation_depth_mm","monthly")
        self.assertAlmostEqual(monthly.iloc[0]["observed_sum"],1.5)
        self.assertIn("Precipitation and Snow",available_historical_pages(frame))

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
        from epw_climate_analyzer.dwd import PRODUCTS
        stamp=pd.Timestamp("2024-06-01",tz="UTC")
        ids=set(rows.station_id)
        for product,(_,_,mapping) in PRODUCTS.items():
            with self.subTest(product=product):
                candidates=[a for a in archives if a.product==product and a.station_id in ids and a.start<=stamp<=a.end]
                self.assertTrue(candidates)
                # Independent archive gate per product; no need to have all sensors at one station.
                fields=[next(iter(mapping.values()))[0]]
                for a in candidates[:5]:
                    station=rows.loc[rows.station_id.eq(a.station_id)].iloc[0]
                    try:
                        d=fetch_station_dataset(station,archives,stamp,stamp+pd.Timedelta(hours=23,minutes=50),fields)
                    except ValueError as exc:
                        if "No numeric DWD observations" not in str(exc):
                            raise
                        continue
                    self.assertGreater(d.data[fields[0]].notna().sum(),0)
                    self.assertIn("opendata.dwd.de",d.provenance.source_reference)
                    break
                else:
                    self.fail("No valid archive observations in first five candidates")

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

    def test_native_hourly_resolution_and_pressure_identity(self):
        from epw_climate_analyzer.dwd import available_resolutions, available_products
        sub=archive("air_temperature","TU")
        hourly=parse_archive_index("air_temperature",'<a href="stundenwerte_TU_00044_19990101_20251231_hist.zip">hourly</a>',60)[0]
        pressure=parse_archive_index("pressure",'<a href="stundenwerte_P0_00044_20100101_20251231_hist.zip">pressure</a>',60)[0]
        archives=[sub,hourly,pressure]
        self.assertEqual(available_resolutions(archives,"00044"),(10,60))
        self.assertEqual(available_products(archives,"00044",10),{"air_temperature":(sub,)})
        self.assertEqual(hourly.start,pd.Timestamp("1999-01-01",tz="UTC"))
        station=dict(station_id="00044",name="Test",latitude=52.1,longitude=9.2,elevation_m=40,state="Test")
        payloads={
            hourly.url:zipped("STATIONS_ID;MESS_DATUM;QN_9;TT_TU;RF_TU;eor\n44;2024010100;10;12;70;eor\n44;2024010101;10;13;71;eor\n"),
            pressure.url:zipped("STATIONS_ID;MESS_DATUM;QN_8;P;P0;eor\n44;2024010100;10;1012;990;eor\n44;2024010101;10;1013;991;eor\n"),
        }
        d=fetch_station_dataset(station,archives,"2024-01-01","2024-01-01T01:00",
            ["dry_bulb_temperature_c","relative_humidity_pct","atmospheric_station_pressure_pa"],
            get=payloads.__getitem__,minutes=60)
        self.assertEqual(d.temporal.native_interval_minutes,60)
        self.assertEqual(len(d.data),2)
        self.assertEqual(d.data.atmospheric_station_pressure_pa.tolist(),[99000,99100])
        self.assertEqual(d.data.dry_bulb_temperature_c.tolist(),[12,13])
        self.assertNotIn(sub.url,d.provenance.source_reference)
        self.assertTrue(d.climate_id.startswith("dwd:60min:"))
        with self.assertRaisesRegex(ValueError,"No numeric DWD observations"):
            fetch_station_dataset(station,archives,"2009-01-01","2009-01-02",["dry_bulb_temperature_c"],get=payloads.__getitem__,minutes=60)

    def test_hourly_solar_row_archive_and_conservation(self):
        metadata=pd.DataFrame([dict(station_id="00044",metadata_start="19900101",metadata_end="20251231")])
        a=parse_archive_index("solar",'<a href="stundenwerte_ST_00044_row.zip">solar</a>',60,metadata)[0]
        self.assertTrue(a.url.endswith("/solar/stundenwerte_ST_00044_row.zip"))
        fields=["global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","horizontal_infrared_radiation_intensity_wh_m2"]
        body="STATIONS_ID;MESS_DATUM;QN_592;FG_LBERG;FD_LBERG;ATMO_LBERG;SD_LBERG;ZENIT;MESS_DATUM_WOZ;eor\n44;2024010112:00;10;36;18;72;30;55;2024010112:31;eor\n"
        frame=parse_product_zip(a,zipped(body),fields,"2024-01-01","2024-01-02")
        self.assertAlmostEqual(frame.iloc[0][fields[0]],100)
        self.assertAlmostEqual(frame.iloc[0][fields[1]],50)
        self.assertAlmostEqual(frame.iloc[0][fields[2]],200)
        self.assertEqual(frame.iloc[0]["dwd_native__FG_LBERG_MESS_DATUM_WOZ"],"2024010112:31")
        shifted=parse_product_zip(a,zipped(body.replace("2024010112:00","2024010112:10")),fields,"2024-01-01","2024-01-02")
        self.assertEqual(shifted.index[0],pd.Timestamp("2024-01-01T12:00Z"))
        self.assertEqual(shifted.iloc[0]["dwd_reference_offset_min__FG_LBERG"],10.)
        self.assertAlmostEqual(shifted.iloc[0][fields[0]],100)
        conflict=body+body.splitlines()[1].replace("2024010112:00","2024010112:10")+"\n"
        with self.assertRaisesRegex(ValueError,"Conflicting DWD hourly reference labels"):
            parse_product_zip(a,zipped(conflict),fields,"2024-01-01","2024-01-02")
        station=dict(station_id="00044",name="Test",latitude=52.1,longitude=9.2,elevation_m=40,state="Test")
        dataset=fetch_station_dataset(station,[a],"2024-01-01","2024-01-02",fields,
            get=lambda _:zipped(body),minutes=60)
        from epw_climate_analyzer.historical_capabilities import available_historical_pages
        self.assertEqual(dataset.data.attrs["dwd_solar_reference_alignment"],"nearest_hour_approximate")
        self.assertNotIn("Shading analysis",available_historical_pages(dataset.data))
        self.assertIn("Solar and Radiation",available_historical_pages(dataset.data))

    def test_solar_reference_day_boundary_and_half_hour(self):
        from epw_climate_analyzer.dwd_time import align_solar_reference
        stamps=pd.Series(pd.to_datetime(["2024-01-01T23:40Z","2024-01-02T00:30Z","2024-01-02T02:05Z"],utc=True))
        labels,offsets=align_solar_reference(stamps)
        self.assertEqual(list(labels),list(pd.to_datetime(["2024-01-02T00:00Z","2024-01-02T01:00Z","2024-01-02T02:00Z"],utc=True)))
        self.assertEqual(offsets.tolist(),[-20.,-30.,5.])

    def test_native_hourly_solar_engine_identity(self):
        from epw_climate_analyzer.canonical_hourly import canonical_hourly_analysis_frame
        from epw_climate_analyzer.aggregations import native_interval_hours
        idx=pd.to_datetime(["2024-06-01T10:00Z","2024-06-01T11:00Z","2024-06-01T12:00Z"],utc=True)
        frame=pd.DataFrame({"global_horizontal_radiation_wh_m2":[100.,200.,float("nan")],
            "diffuse_horizontal_radiation_wh_m2":[30.,40.,float("nan")],
            "total_precipitation_depth_mm":[0.,1.5,float("nan")]},index=idx)
        hourly=canonical_hourly_analysis_frame(frame,source_interval_minutes=60)
        pd.testing.assert_frame_equal(hourly,frame)
        self.assertEqual(native_interval_hours(hourly),1.0)
        self.assertEqual(hourly.global_horizontal_radiation_wh_m2.sum(),300.)
        self.assertEqual(hourly.total_precipitation_depth_mm.sum(),1.5)
        self.assertTrue(pd.isna(hourly.iloc[-1].global_horizontal_radiation_wh_m2))

    def test_station_parameter_time_regimes(self):
        a=parse_archive_index("air_temperature",'<a href="stundenwerte_TU_00044_19900101_20251231_hist.zip">hourly</a>',60)[0]
        stream=io.BytesIO()
        with ZipFile(stream,"w") as z:
            z.writestr("produkt_test.txt","STATIONS_ID;MESS_DATUM;TT_TU;eor\n44;1999070112;12;eor\n44;2001070112;13;eor\n44;2003070112;14;eor\n44;2005070112;15;eor\n")
            z.writestr("Metadaten_Parameter_tu_stunde_00044.txt","44;19990101;19991231;Test;TT_TU;Temperatur;C;Archive;Stundenwerte in MEZ (MD)\n44;20010101;20011231;Test;TT_TU;Temperatur;C;Archive;Stundenwerte in UTC\n44;20030101;20031231;Test;TT_TU;Temperatur;C;Archive;Stundenwerte in WOZ\n44;20050101;20051231;Test;TT_TU;Temperatur;C;Archive;Stundenwerte in MEZ\n")
        frame=parse_product_zip(a,stream.getvalue(),["dry_bulb_temperature_c"],"1999-01-01","2006-01-01")
        self.assertEqual(list(frame.index),list(pd.to_datetime(["1999-07-01T11:00:00Z","2001-07-01T12:00:00Z"],utc=True)))
        self.assertEqual(frame.dry_bulb_temperature_c.tolist(),[12,13])

    def test_native_hourly_sunshine_and_gust(self):
        sun=parse_archive_index("sun",'<a href="stundenwerte_SD_00044_20100101_20251231_hist.zip">sun</a>',60)[0]
        f=parse_product_zip(sun,zipped("STATIONS_ID;MESS_DATUM;QN_7;SD_SO;eor\n44;2024010100;10;45;eor\n44;2024010101;10;-999;eor\n"),
            ["sunshine_duration_s"],"2024-01-01","2024-01-02")
        self.assertEqual(f.iloc[0].sunshine_duration_s,2700)
        self.assertTrue(pd.isna(f.iloc[1].sunshine_duration_s))
        gust=parse_archive_index("extreme_wind",'<a href="stundenwerte_FX_00044_20100101_20251231_hist.zip">gust</a>',60)[0]
        g=parse_product_zip(gust,zipped("STATIONS_ID;MESS_DATUM;QN_8;FX_911;eor\n44;2024010100;10;15;eor\n"),
            ["wind_gust_speed_m_s"],"2024-01-01","2024-01-02")
        self.assertEqual(g.iloc[0].wind_gust_speed_m_s,15)

    @unittest.skipUnless(os.environ.get("IGE_DWD_LIVE_TEST")=="1","Explicit official live archive gate")
    def test_live_hourly_catalogue_and_archive(self):
        from epw_climate_analyzer.dwd import HOURLY_PRODUCTS
        rows,archives=fetch_catalogue(minutes=60)
        self.assertGreater(len(rows),100)
        ids=set(rows.station_id)
        stamp=pd.Timestamp("2024-06-01",tz="UTC")
        for product,(_,_,mapping) in HOURLY_PRODUCTS.items():
            with self.subTest(product=product):
                candidates=[a for a in archives if a.product==product and a.station_id in ids and a.start<=stamp<=a.end]
                self.assertTrue(candidates)
                for a in candidates[:5]:
                    station=rows.loc[rows.station_id.eq(a.station_id)].iloc[0]
                    try:
                        d=fetch_station_dataset(station,archives,stamp,stamp+pd.Timedelta(hours=23),
                            [v[0] for v in mapping.values()],minutes=60)
                    except ValueError as exc:
                        if "No numeric DWD observations" not in str(exc):
                            raise
                        continue
                    self.assertEqual(d.temporal.native_interval_minutes,60)
                    self.assertLessEqual(len(d.data),24)
                    self.assertTrue(d.data.index.minute.eq(0).all() if hasattr(d.data.index.minute,"eq") else (d.data.index.minute==0).all())
                    self.assertIn("/hourly/",d.provenance.source_reference)
                    break
                else:
                    self.fail("No valid hourly archive observations in first five candidates")

    @unittest.skipUnless(os.environ.get("IGE_DWD_LIVE_TEST")=="1","Explicit official live archive gate")
    def test_live_solar_raw_energy_and_time_receipt(self):
        from epw_climate_analyzer.dwd import _get, HOURLY_BASE
        from epw_climate_analyzer.canonical_hourly import canonical_hourly_analysis_frame
        directory=HOURLY_BASE+"solar/"
        metadata=parse_station_metadata(_get(directory+"ST_Stundenwerte_Beschreibung_Stationen.txt"))
        archives=parse_archive_index("solar",_get(directory).decode("utf-8"),60,metadata)
        # Published station 00183 has both contemporary and historical data.
        a=next(x for x in archives if x.station_id=="00183")
        payload=_get(a.url)
        with ZipFile(io.BytesIO(payload)) as z:
            members=[m for m in z.namelist() if m.lower().startswith("produkt_") and m.lower().endswith(".txt")]
            self.assertEqual(len(members),1)
            raw=pd.read_csv(z.open(members[0]),sep=";",dtype=str,encoding="latin-1")
        raw.columns=raw.columns.str.strip()
        source=pd.to_datetime(raw.MESS_DATUM.str.strip().str.replace(":","",regex=False),format="%Y%m%d%H%M",utc=True)
        start=pd.Timestamp("2024-06-01",tz="UTC")
        end=start+pd.Timedelta(hours=23)
        labels=(source+pd.Timedelta(minutes=30)).dt.floor("h")
        mask=labels.between(start,end)
        expected=pd.to_numeric(raw.loc[mask,"FG_LBERG"],errors="raise").replace(-999,float("nan"))*(25/9)
        frame=parse_product_zip(a,payload,["global_horizontal_radiation_wh_m2"],start,end)
        self.assertGreater(expected.notna().sum(),0)
        self.assertEqual(len(frame),int(mask.sum()))
        self.assertAlmostEqual(frame.global_horizontal_radiation_wh_m2.sum(),expected.sum(),places=8)
        self.assertTrue(frame["dwd_reference_offset_min__FG_LBERG"].abs().le(30).all())
        hourly=canonical_hourly_analysis_frame(frame[["global_horizontal_radiation_wh_m2"]],source_interval_minutes=60)
        pd.testing.assert_series_equal(hourly.global_horizontal_radiation_wh_m2,frame.global_horizontal_radiation_wh_m2)
        print("DWD ST LIVE RECEIPT",a.station_id,len(frame),float(expected.sum()),frame["dwd_reference_offset_min__FG_LBERG"].min(),frame["dwd_reference_offset_min__FG_LBERG"].max())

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

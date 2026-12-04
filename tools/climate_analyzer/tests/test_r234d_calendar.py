"""Deterministic native KL archive contracts; no claim of live DWD observations."""
from datetime import date
from io import BytesIO
from zipfile import ZipFile
import unittest

from epw_climate_analyzer import dwd_calendar as kl


def archive(resolution,station="00044",a="20200101",b="20251231"):
    name=kl.NAMES[resolution][0]
    return kl.parse_index(resolution,f'<a href="{name}_KL_{station}_{a}_{b}_hist.zip">archive</a>')[0]


def zipped(text):
    stream=BytesIO()
    with ZipFile(stream,"w") as z:
        z.writestr("produkt_klima_fixture.txt",text)
        z.writestr("Metadaten_Parameter_fixture.txt","fixture")
    return stream.getvalue()


class KLCalendarTests(unittest.TestCase):
    def test_native_archives_and_leading_zero_identity(self):
        for r in kl.NAMES:
            item=archive(r)
            self.assertEqual(item.station_id,"00044")
            self.assertTrue(item.url.startswith(kl.directory(r)))
            self.assertTrue(kl.station_list_url(r).endswith("_Beschreibung_Stationen.txt"))
        with self.assertRaises(ValueError):
            kl.parse_index("daily",'<a href="tageswerte_KL_00044_akt.zip">recent</a>')

    def test_calendar_counts(self):
        self.assertEqual(kl.period_count("daily",date(2024,2,1),date(2024,3,1)),29)
        self.assertEqual(kl.period_count("daily",date(1900,2,1),date(1900,3,1)),28)
        self.assertEqual(kl.period_count("monthly",date(2020,1,1),date(2025,1,1)),60)
        self.assertEqual(kl.period_count("annual",date(1719,1,1),date(2026,1,1)),307)
        with self.assertRaises(ValueError):
            kl.period_count("annual",date(2024,2,1),date(2025,1,1))

    def test_daily_native_missing_values_and_quality(self):
        raw=zipped("STATIONS_ID;MESS_DATUM;QN_4;TMK;RSK;RSKF;eor\n"
                   "44;20240227;10;3.5;0;1;eor\n"
                   "44;20240229;5;-999;4.2;2;eor\n")
        rows,receipt=kl.read_archive(archive("daily"),raw,("TMK","RSK","RSKF"),
                                     date(2024,2,27),date(2024,3,1))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[date(2024,2,27)]["RSK"],0.)
        self.assertIsNone(rows[date(2024,2,29)]["TMK"])
        self.assertEqual(rows[date(2024,2,29)]["QN_4"],5.)
        self.assertEqual(rows[date(2024,2,29)]["MESS_DATUM"],"20240229")
        self.assertEqual(len(receipt["sha256"]),64)
        self.assertIn("Metadaten_Parameter_fixture.txt",receipt["metadata_members"])

    def test_monthly_distinct_extrema_and_partial_span(self):
        raw=zipped("STATIONS_ID;MESS_DATUM_BEGINN;MESS_DATUM_ENDE;QN_4;MO_TX;MX_TX;eor\n"
                   "44;20240201;20240229;10;8;15;eor\n"
                   "44;20240302;20240331;10;9;16;eor\n")
        rows,_=kl.read_archive(archive("monthly"),raw,("MO_TX","MX_TX"),
                               date(2024,2,1),date(2024,4,1))
        self.assertEqual(rows[date(2024,2,1)]["MO_TX"],8.)
        self.assertEqual(rows[date(2024,2,1)]["MX_TX"],15.)
        self.assertTrue(rows[date(2024,2,1)]["_declared_complete_label_period"])
        self.assertFalse(rows[date(2024,3,1)]["_declared_complete_label_period"])
        self.assertEqual(kl.MONTHLY["MO_TX"].statistic,"mean")
        self.assertEqual(kl.MONTHLY["MX_TX"].statistic,"max")

    def test_annual_native_and_documented_units(self):
        raw=zipped("STATIONS_ID;MESS_DATUM_BEGINN;MESS_DATUM_ENDE;QN_4;JA_TT;JA_RR;eor\n"
                   "44;20240101;20241231;10;10.5;820.7;eor\n")
        rows,_=kl.read_archive(archive("annual"),raw,("JA_TT","JA_RR"),
                               date(2024,1,1),date(2025,1,1))
        self.assertEqual(rows[date(2024,1,1)]["JA_TT"],10.5)
        self.assertEqual(rows[date(2024,1,1)]["JA_RR"],820.7)
        self.assertTrue(rows[date(2024,1,1)]["_declared_complete_label_period"])
        self.assertEqual(kl.ANNUAL["JA_RR"].unit,"mm")
        self.assertEqual(kl.ANNUAL["JA_RR"].quality_group,"QN_6")

    def test_wrong_station_duplicate_and_invalid_date_refused(self):
        header="STATIONS_ID;MESS_DATUM;TMK;eor\n"
        for text in ("45;20240229;3;eor\n",
                     "44;20240229;3;eor\n44;20240229;4;eor\n",
                     "44;20240230;3;eor\n","44;20240229;inf;eor\n",
                     "44;20240229;3\n"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    kl.read_archive(archive("daily"),zipped(header+text),("TMK",),
                                    date(2024,2,1),date(2024,3,1))

    def test_unknown_field_or_cross_period_bounds_refused(self):
        raw=zipped("STATIONS_ID;MESS_DATUM_BEGINN;MESS_DATUM_ENDE;MO_TT;eor\n"
                   "44;20240201;20240301;3;eor\n")
        for variables in (("MO_TT",),("unknown",),("MO_TT","MO_TT")):
            with self.assertRaises(ValueError):
                kl.read_archive(archive("monthly"),raw,variables,date(2024,2,1),date(2024,4,1))


if __name__=="__main__":
    unittest.main()

"""F2 canonical records, multilingual display and legacy snapshot protection."""
import unittest
from copy import deepcopy
import pandas as pd
from epw_climate_analyzer.p6_report_structure import capture_statistics,statistics_for,contexts
from epw_climate_analyzer.report_synthesis import cross_chapter_synthesis,synthesis_rows,synthesis_interpretation
from epw_climate_analyzer.i18n.report_statistics import m

class TestStructuredReport(unittest.TestCase):
    def test_records_and_legacy(self):
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,20.,30.,float("nan")],"humidity_ratio_g_kg":[5.,8.,12.,float("nan")],"global_horizontal_radiation_wh_m2":[100.,200.,300.,float("nan")]},index=pd.date_range("2024-01-01",periods=4,freq="15min"))
        df.attrs["canonical_native_interval_minutes"]=15.
        c={"page":"Temperature","source":"Graz","statistics":capture_statistics(df,"Temperature"),"cross-chapter synthesis":cross_chapter_synthesis(df)}
        frozen=deepcopy(c)
        r=c["statistics"]["records"]["chapter"][0]
        self.assertEqual(r["fields"]["mean"][0],20.)
        self.assertEqual((r["valid"],r["selected"]),(3,4))
        s={r["label"]:r for r in c["cross-chapter synthesis"]["records"]}
        self.assertEqual(s["temperature_screen"]["fields"]["cold"][0],.25)
        self.assertEqual(s["nv_screen"]["fields"]["value"][0],.25)
        for loc in ("en","de","es","ru"):
            self.assertEqual(statistics_for(c,"chapter",loc)[0][0],m("temperature",loc))
            self.assertEqual(statistics_for(c,"chapter",loc)[0][2],"3 / 4")
            self.assertTrue(synthesis_rows(c,loc))
            self.assertTrue(synthesis_interpretation(c,loc))
            self.assertEqual(c,frozen)
        self.assertEqual(statistics_for(contexts([{"context":c}])[0],"chapter","de"),statistics_for(c,"chapter","de"))
        old={"statistics":{"chapter":[["Air temperature","Mean 20 °C","3 / 4"]]},"cross-chapter synthesis":{"interpretation":"Frozen old text"}}
        self.assertEqual(statistics_for(old,"chapter","ru"),old["statistics"]["chapter"])
        self.assertEqual(synthesis_interpretation(old,"ru"),"Frozen old text")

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

    def test_all_standard_titles(self):
        from epw_climate_analyzer.p6_report_structure import CATALOG
        from epw_climate_analyzer.i18n.report_statistics import standard_title
        for e in CATALOG:
            for loc in ("en","de","es","ru"):
                self.assertTrue(standard_title(e,loc))
            if e[1]!="Shading analysis":
                self.assertEqual(standard_title(e,"en"),e[2])

    def test_actual_report_and_atlas_statistics_export(self):
        import tempfile,subprocess
        from pathlib import Path
        from html import escape
        from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
        from epw_climate_analyzer.p66_export import _html_header,PdfWriter
        from epw_climate_analyzer.comparison_design import difference_matrix_result
        from test_i18n_comparison_solar_wind import climate
        df=pd.DataFrame({"dry_bulb_temperature_c":[10.,20.,30.],"humidity_ratio_g_kg":[5.,8.,12.]},index=pd.date_range("2024-01-01",periods=3,freq="h"))
        c={"page":"Temperature","source":"Graz","statistics":capture_statistics(df,"Temperature"),"cross-chapter synthesis":cross_chapter_synthesis(df)}
        f,n=difference_matrix_result([climate("Graz",60),climate("Madrid",15)],"Graz",locale="en")
        items=[snapshot(f,c,n)]
        frozen=deepcopy(items)
        with tempfile.TemporaryDirectory() as tmp:
            for loc in ("en","de","es","ru"):
                html=printable_html(items,"Report","A4","Landscape",locale=loc).decode()
                label=m("temperature",loc)
                self.assertIn(escape(label),html)
                self.assertIn(escape(synthesis_interpretation(c,loc)),html)
                ah=_html_header("Atlas",{"ige_locale":loc},"Temperature",df)
                self.assertIn(escape(label),ah)
                path=Path(tmp)/"report.pdf";path.write_bytes(pdf_report(items,"Report","A4","Landscape",locale=loc))
                body=" ".join(subprocess.check_output(["pdftotext","-raw",str(path),"-"],text=True).split())
                self.assertIn(label,body)
                self.assertIn(" ".join(synthesis_interpretation(c,loc).split()),body)
                writer=PdfWriter(title="Atlas",paper="A4",orientation="Landscape",per_page=1,context={"ige_locale":loc},df=df)
                writer.begin_chapter("Temperature")
                path.write_bytes(writer.finish())
                body=" ".join(subprocess.check_output(["pdftotext","-raw",str(path),"-"],text=True).split())
                self.assertIn(label,body)
                self.assertEqual(items,frozen)

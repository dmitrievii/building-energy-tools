"""F report chrome and frozen capture language contract."""
import unittest
from copy import deepcopy
from html import escape
from pathlib import Path
import tempfile,subprocess
from epw_climate_analyzer.i18n.report_global import msg,chapter_label,preset_label
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.comparison_design import difference_matrix_result
from test_i18n_comparison_solar_wind import climate
from epw_climate_analyzer.p6_report_structure import CHAPTERS
class GlobalReport(unittest.TestCase):
    def test_labels(self):
        for loc in ("en","de","es","ru"):
            for name in CHAPTERS.values():self.assertTrue(chapter_label(name,loc))
            self.assertEqual(preset_label("User custom",loc),"User custom")
    def test_mixed_capture_export_chrome(self):
        c=[climate("Graz",60),climate("München",15)]
        f,n=difference_matrix_result(c,"Graz",locale="en")
        items=[snapshot(f,{"page":"Compare Climates","source":"Graz; München","capture locale":"en","compared sources":"controlled"},n)]
        frozen=deepcopy(items)
        for loc in ("en","de","es","ru"):
            html=printable_html(items,"User title", "A4","Landscape",locale=loc).decode()
            self.assertIn("lang='"+loc+"'",html)
            self.assertIn(escape(msg("station_overview",loc)),html)
            self.assertIn(escape(msg("print",loc)),html)
            self.assertIn(escape(n),html)
            self.assertEqual(items,frozen)
    def test_actual_pdf_localized_chrome(self):
        c=[climate("Graz",60),climate("München",15)]
        f,n=difference_matrix_result(c,"Graz",locale="en")
        items=[snapshot(f,{"page":"Compare Climates","source":"Graz; München","capture locale":"en","compared sources":"controlled"},n)]
        frozen=deepcopy(items)
        with tempfile.TemporaryDirectory() as tmp:
            for loc in ("en","de","es","ru"):
                pdf=Path(tmp)/"report.pdf";pdf.write_bytes(pdf_report(items,"User title","A4","Landscape",locale=loc))
                body=" ".join(subprocess.check_output(["pdftotext","-raw",str(pdf),"-"],text=True).split())
                self.assertIn(msg("station_overview",loc),body)
                self.assertIn(chapter_label("Climate comparison",loc),body)
                self.assertIn(" ".join(n.split()),body)
                self.assertEqual(items,frozen)

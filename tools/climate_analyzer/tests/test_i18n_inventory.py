"""Stage A inventory contract: candidates are classified, never translated."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / "scripts" / "i18n_inventory.py"
spec = importlib.util.spec_from_file_location("i18n_inventory", PATH)
scanner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scanner)


class InventoryTests(unittest.TestCase):
    def test_widget_label_and_key_and_semantic_values(self):
        rows = scanner.scan_text(
            'choice = st.selectbox("Analysis type", ["Degree days", "Extreme days"], key="temperature_analysis_type")\n'
            'if choice == "Degree days":\n    st.header("Heating degree days")\n', "app.py")
        categories = {(r["source"], r["category"]) for r in rows}
        self.assertIn(("Analysis type", "ui-candidate"), categories)
        self.assertIn(("Degree days", "ui-candidate"), categories)
        self.assertIn(("temperature_analysis_type", "internal-argument-review"), categories)
        self.assertIn(("Degree days", "semantic-or-mapping-key"), categories)

    def test_fstring_keeps_expressions_once(self):
        rows = scanner.scan_text('st.caption(f"Mean temperature: {value:.1f} °C")', "app.py")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "f-string")
        self.assertIn("{value:.1f}", rows[0]["source"])

    def test_docstrings_and_unicode(self):
        rows = scanner.scan_text('"""Module docs."""\nst.header("Feuchtigkeit – влажность")', "app.py")
        self.assertEqual(rows[0]["category"], "documentation")
        self.assertEqual(rows[1]["source"], "Feuchtigkeit – влажность")

    def test_deterministic_inventory_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "app.py").write_text('st.title("Climate")', encoding="utf-8")
            (root / "epw_climate_analyzer").mkdir()
            (root / "epw_climate_analyzer" / "example.py").write_text('x = "internal_id"', encoding="utf-8")
            (root / "ignored.py").write_text('x = "ignored"', encoding="utf-8")
            result = scanner.inventory(root)
            self.assertEqual(result, scanner.inventory(root))
            self.assertEqual(result["source_files"], 2)
            self.assertEqual(result["candidate_count"], 2)

    def test_invalid_source_fails_closed(self):
        with self.assertRaises(SyntaxError):
            scanner.scan_text('st.header(', "broken.py")


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

from pathlib import Path
import unittest
from localized_legacy_contract import assert_catalog_label


ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[1]
APP = ROOT / "app.py"
CHARTS = ROOT / "epw_climate_analyzer" / "charts.py"
COMPARISON = ROOT / "epw_climate_analyzer" / "comparison.py"
DISTRIBUTION = ROOT / "epw_climate_analyzer" / "psychrometric_distribution.py"


class PsychrometricIntegration0741Tests(unittest.TestCase):
    def test_release_tree_contains_no_old_temporary_transport(self) -> None:
        for workflow in (
            "v0741-full-test-diagnostic.yml",
            "v0741-ci-diagnose.yml",
            "v0741-psychrometric-patch.yml",
            "v0741-pressure-fallback-patch.yml",
        ):
            self.assertFalse((REPO_ROOT / ".github" / "workflows" / workflow).exists(), workflow)
        for script in (
            "apply_v0741_psychrometric.py",
            "apply_v0741_pressure_fallback.py",
        ):
            self.assertFalse((ROOT / "scripts" / script).exists(), script)

    def test_runtime_has_no_old_selected_cell_envelope_api(self) -> None:
        runtime = "\n".join(path.read_text(encoding="utf-8") for path in (CHARTS, COMPARISON, DISTRIBUTION))
        self.assertNotIn("PsychrometricOccupancyEnvelope", runtime)
        self.assertNotIn("psychrometric_occupancy_envelope", runtime)
        self.assertNotIn("envelope_polygon_coordinates", runtime)
        self.assertNotIn("selected_tiles", runtime)

    def test_single_climate_ui_exposes_all_three_peer_representations(self) -> None:
        source = APP.read_text(encoding="utf-8")
        self.assertIn('["Points", "Distribution grid", "Climate contour"]', source)
        assert_catalog_label(self, source, "psych.coverage", "Outer contour coverage [%]")
        assert_catalog_label(self, source, "psych.additional", "Additional contour levels [%]")
        self.assertNotIn('"Show 50% core contour"', source)
        self.assertIn('"All years combined"', source)
        self.assertIn('"Single year"', source)
        self.assertIn('"Compare selected years"', source)

    def test_comparison_ui_uses_one_common_reference_pressure(self) -> None:
        source = APP.read_text(encoding="utf-8")
        self.assertIn('"Psychrometric climate zones"', source)
        self.assertIn('["Climate contour", "Distribution grid", "Points"]', source)
        assert_catalog_label(self, source, "compare.pressure_mode", "Reference psychrometric pressure", source_key="pressure_mode")
        assert_catalog_label(self, source, "compare.pressure_standard", "Standard atmosphere — 101325 Pa", source_key="pressure_standard")
        assert_catalog_label(self, source, "compare.pressure_reference", "Reference climate — {name}", source_key="pressure_reference")
        self.assertIn('["reference","standard","custom"]', source)
        self.assertIn("reference_pressure_pa=float(reference_grid_pressure)", source)
        assert_catalog_label(self, source, "compare.pressure_note", "All representations and reference overlays use a common display pressure of {pressure} Pa. Source station-pressure states remain unchanged.", source_key="pressure_note")

    def test_missing_pressure_fallbacks_are_location_specific(self) -> None:
        source = APP.read_text(encoding="utf-8")
        self.assertGreaterEqual(source.count("pressure_from_altitude_m(float(epw.location.elevation_m or 0.0))"), 2)
        self.assertIn("else pressure_from_altitude_m(float(dataset.location.elevation_m or 0.0))", source)


if __name__ == "__main__":
    unittest.main()

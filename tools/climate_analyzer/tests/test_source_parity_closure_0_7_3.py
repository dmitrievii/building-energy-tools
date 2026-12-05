from __future__ import annotations

from pathlib import Path
import unittest

import pandas as pd

from epw_climate_analyzer.geosphere import FIELD_SPEC_BY_PROVIDER
from epw_climate_analyzer.historical_capabilities import available_historical_pages


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app.py"
DOC = ROOT / "CLIMATE_CORE_0_7_3.md"

EXPECTED_MAPPED = {
    "cglo", "chim", "dd", "ddx", "ffam", "ffx", "p", "rf", "rr", "rrm", "sh", "so", "tb10", "tb20", "tb50", "tl", "tlmax", "tlmin"
}
HISTORICALLY_DEFERRED = {"ff", "pred", "ts", "tsmax", "tsmin", "zeitx"}


from localized_legacy_contract import assert_catalog_label


class SourceParityClosure073Tests(unittest.TestCase):
    def test_priority_a_boundary_and_explicit_r242a_extensions(self) -> None:
        from epw_climate_analyzer.geosphere_extra_fields import EXTRA
        from epw_climate_analyzer.geosphere import resource_spec
        self.assertEqual(set(FIELD_SPEC_BY_PROVIDER), EXPECTED_MAPPED | HISTORICALLY_DEFERRED)
        self.assertEqual(set(EXTRA["klima-v2-10min"]),HISTORICALLY_DEFERRED)
        # Historical documents still accurately describe the old release.
        doc = DOC.read_text(encoding="utf-8")
        for provider_name in sorted(HISTORICALLY_DEFERRED):
            self.assertIn(f"`{provider_name}`", doc)
        fixed=resource_spec("klima-v2-10min").field_by_provider
        for code,extra in EXTRA["klima-v2-10min"].items():
            self.assertEqual(fixed[code].canonical_name,extra.output)
            self.assertEqual(fixed[code].scale,extra.factor)
        self.assertNotEqual(fixed["pred"].canonical_name,fixed["p"].canonical_name)
        self.assertNotEqual(fixed["ff"].canonical_name,fixed["ffam"].canonical_name)
        self.assertTrue(EXTRA["klima-v2-10min"]["zeitx"].native_only)

    def test_remaining_page_gaps_are_source_contract_decisions_not_silent_failures(self) -> None:
        index = pd.date_range("2026-01-01", periods=24, freq="h", tz="UTC")
        frame = pd.DataFrame(
            {spec.canonical_name: [1.0] * len(index) for spec in FIELD_SPEC_BY_PROVIDER.values()},
            index=index,
        )
        pages = set(available_historical_pages(frame))
        self.assertIn("Sky and Daylight", pages)
        self.assertIn("Temperature", pages)
        self.assertNotIn("Ground Temperature", pages)
        self.assertNotIn("Compare Climates", pages)
        self.assertIn("Natural Ventilation", pages)
        self.assertIn("HVAC and Passive Design", pages)

    def test_compare_climates_remains_explicitly_epw_only_in_0_7_3(self) -> None:
        source = APP.read_text(encoding="utf-8")
        assert_catalog_label(self,source,"compare.add_intro","Add two or more EPW climates. Metrics use the selected source observations and derived quantities.",source_key="add_intro")
        self.assertIn('st.caption(m("add_intro"))',source)
        loader=source.split("def load_comparison_datasets(",1)[1].split("def render_r223_epw_comparison_basket(",1)[0]
        self.assertIn("load_epw_from_bytes(",loader)
        self.assertIn('bytes(item["payload"])',loader)
        assert_catalog_label(self,source,"compare.intro","Compare several EPW climates using ranked metrics, overlays, small multiples and differences to a reference climate.",source_key="intro")
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("explicitly EPW-only", doc)

    def test_sky_daylight_gap_does_not_trigger_fabricated_provider_fields(self) -> None:
        mapped_canonical = {spec.canonical_name for spec in FIELD_SPEC_BY_PROVIDER.values()}
        forbidden_fabrication = {
            "direct_normal_radiation_wh_m2",
            "global_horizontal_illuminance_lux",
            "direct_normal_illuminance_lux",
            "diffuse_horizontal_illuminance_lux",
            "total_sky_cover_tenths",
            "opaque_sky_cover_tenths",
        }
        self.assertTrue(forbidden_fabrication.isdisjoint(mapped_canonical))


if __name__ == "__main__":
    unittest.main()

"""R2.23 E2A display-only localization contract."""
import unittest
from epw_climate_analyzer.i18n.wind import LABELS, label
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES, tr

class WindNavigationTests(unittest.TestCase):
    def test_explicit_catalog_labels(self):
        for locale in SUPPORTED_LOCALES:
            for canonical, key in LABELS.items():
                self.assertEqual(label(canonical, locale), tr(key, locale=locale))
                self.assertTrue(label(canonical, locale))

    def test_navigation_canonical_values(self):
        options = ["Wind rose", "Wind persistence and calm periods", "Climate-responsive ventilation orientation", "Climate screening stages", "Directional analysis"]
        for locale in SUPPORTED_LOCALES:
            displayed = [label(value, locale) for value in options]
            self.assertEqual(len(set(displayed)), len(options))
            if locale != "en":
                self.assertTrue(all(a != b for a,b in zip(options, displayed)))
        self.assertEqual(label("user dataset XYZ", "ru"), "user dataset XYZ")

if __name__ == "__main__":
    unittest.main()

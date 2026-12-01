"""R2.25 HF1: local SVG assets and scoped native control decoration."""
import unittest
from urllib.parse import unquote
from xml.etree import ElementTree
from epw_climate_analyzer.i18n.flag_icons import flag_uri, language_flag_css, option_selector, TRIGGER
from epw_climate_analyzer.i18n.locale import SUPPORTED_LOCALES


class FlagIconTests(unittest.TestCase):
    def test_assets_are_self_contained_vectors(self):
        for code in SUPPORTED_LOCALES:
            uri = flag_uri(code)
            self.assertTrue(uri.startswith("data:image/svg+xml,"))
            text = unquote(uri.split(",", 1)[1])
            root = ElementTree.fromstring(text)
            self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
            self.assertEqual(root.attrib["viewBox"], "0 0 60 40")
            self.assertNotIn("<script", text)
            self.assertNotIn("href=", text)
        self.assertEqual(len({flag_uri(c) for c in SUPPORTED_LOCALES}), 4)

    def test_trigger_follows_effective_locale_and_options_are_fixed(self):
        for code in SUPPORTED_LOCALES:
            css = language_flag_css(code)
            self.assertIn(f'{TRIGGER}::before {{ background-image: url("{flag_uri(code)}"); }}', css)
            for option in SUPPORTED_LOCALES:
                self.assertIn(f'{option_selector(option)}::before {{ background-image: url("{flag_uri(option)}"); }}', css)
            self.assertEqual(css.count("background-image:"), 5)
            self.assertNotIn("https://", css)

    def test_unsupported_locale_cannot_create_path_or_css(self):
        with self.assertRaises(ValueError):
            flag_uri("../x")


if __name__ == "__main__":
    unittest.main()

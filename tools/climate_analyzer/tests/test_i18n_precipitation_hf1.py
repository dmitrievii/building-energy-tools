import unittest
from epw_climate_analyzer.i18n.precipitation_final import idf_error
from epw_climate_analyzer.i18n.precipitation import msg
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
class HF1(unittest.TestCase):
    def test_idf_kernel_errors(self):
        for loc in SUPPORTED_LOCALES:
            self.assertEqual(idf_error(ValueError("Only 3 complete calendar years; at least 10 required."),loc),msg("idf_years",loc,years="3"))
            for text in ("IDF requires provider-native measured historical precipitation (not EPW or generated climate).","IDF requires a declared native cadence of 60 minutes or finer."):
                self.assertEqual(idf_error(ValueError(text),loc),msg("idf_source",loc))
    def test_unknown_diagnostic(self):
        self.assertEqual(idf_error(ValueError("Unexpected diagnostic"),"en"),"Unexpected diagnostic")
        for loc in ("de","es","ru"):
            self.assertEqual(idf_error(ValueError("Unexpected diagnostic"),loc),msg("event_error",loc))

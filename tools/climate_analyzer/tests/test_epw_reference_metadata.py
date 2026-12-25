import unittest
from epw_climate_analyzer.epw_reference_metadata import resolve_reference_metadata

class ReferenceMetadataTests(unittest.TestCase):
    def test_explicit_period(self):
        result = resolve_reference_metadata(b"LOCATION,Test,,,TMYx\nCOMMENTS 1,Reference period: 1991-2020")
        self.assertEqual(result.period, (1991, 2020))
        self.assertTrue(result.representative)
        self.assertIn("EPW header", result.evidence)

    def test_unknown_period(self):
        self.assertIsNone(resolve_reference_metadata(b"LOCATION,Test,,,IWEC").period)

    def test_conflict(self):
        result = resolve_reference_metadata(b"LOCATION,Test,,,TMY\nCOMMENTS 1,Reference period: 1991-2020\nCOMMENTS 2,Baseline period: 1981-2010")
        self.assertTrue(result.conflict)
        self.assertIsNone(result.period)

    def test_provider_evidence(self):
        result = resolve_reference_metadata(b"LOCATION,Test,,,TMY", provider_period=(1991,2020), provider_evidence="Documented provider period")
        self.assertEqual(result.period, (1991,2020))
        self.assertEqual(result.evidence, "Documented provider period")

    def test_actual_year_not_normal(self):
        self.assertIsNone(resolve_reference_metadata(b"LOCATION,Test,,,observed\nCOMMENTS 1,Reference period: 1991-2020").period)

if __name__ == "__main__":
    unittest.main()

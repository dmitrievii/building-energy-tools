"""Metadata census fixtures, with no implicit semantic admission."""
import unittest
from epw_climate_analyzer.calendar_parameter_census import parameter_census,candidate_correspondences

class ParameterCensusTests(unittest.TestCase):
    def test_exact_identity_flags_and_unreviewed_state(self):
        raw={"parameters":[{"name":"rr","unit":"mm","description":"Example sum"},
                           {"name":"rr_flag","unit":"code"},
                           {"name":"tl","unit":"°C"}]}
        rows=parameter_census("daily",raw)
        rr=next(r for r in rows if r["native_id"]=="rr")
        self.assertEqual(rr["raw_parameter"],raw["parameters"][0])
        self.assertTrue(rr["matching_flag_is_code"])
        self.assertEqual(len(rr["metadata_sha256"]),64)
        self.assertTrue(all(not r["aggregation_admitted"] for r in rows))
        self.assertEqual(rr["statistic"],"unreviewed")

    def test_same_id_and_unit_do_not_prove_same_statistic(self):
        rows=[parameter_census(resource,{"parameters":[
            {"name":"tl","unit":"°C","description":desc}]})
              for resource,desc in [("daily","instant"),("annual","mean")]]
        pairs=candidate_correspondences(rows)
        self.assertEqual(len(pairs),1)
        self.assertFalse(pairs[0]["aggregation_admitted"])
        self.assertNotEqual(pairs[0]["members"][0]["metadata_sha256"],
                            pairs[0]["members"][1]["metadata_sha256"])

    def test_duplicate_ids_and_empty_catalogue_rejected(self):
        for raw in ({"parameters":[]},{"parameters":[{"name":"x"},{"name":"x"}]}):
            with self.assertRaises(ValueError):parameter_census("daily",raw)

if __name__=="__main__":
    unittest.main()

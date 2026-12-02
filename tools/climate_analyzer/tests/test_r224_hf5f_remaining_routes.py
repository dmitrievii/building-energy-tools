"""Focused HF5F regression: real UI capture for the three previously open routes."""
import unittest

from r28_interpretation_audit import fixture, source_exclusion
from r28_specialized_routes import atlas_live, standard_live
from r218_palette_audit import compare
from epw_climate_analyzer import p66_catalogue as cat
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import CATALOG, standard_figure, available_catalog


class RemainingRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df=fixture()
        cls.context={"latitude":47.07}

    def test_passive_annual_actual_routes(self):
        rows=[d for d in cat.catalogue(self.df,self.context,cat.FULL)
              if d.kind=="passive_annual" and d.status=="available"]
        self.assertEqual({d.args for d in rows},{(),("by_year",)})
        for d in rows:
            with self.subTest(args=d.args):
                report,note=make_figure(d,self.df,self.context,reference_df=self.df)
                live,expected=atlas_live(d,self.df,self.context)
                self.assertEqual(note,expected)
                self.assertEqual(compare(report,live)["palette_status"],"MATCH")

    def test_standard_shading_mask_actual_route(self):
        e=next(e for e in CATALOG if e[0]=="shading_sunpath")
        self.assertIn(e,available_catalog(self.df,self.context))
        report,note=standard_figure(e,self.df,self.context,reference_df=self.df)
        live,expected=standard_live(e,self.df,self.context)
        self.assertEqual(note,expected)
        self.assertEqual(compare(report,live)["palette_status"],"MATCH")

    def test_exclusion_ledger_retains_unavailable_rows(self):
        rows=cat.catalogue(self.df,self.context,cat.FULL)
        excluded=[d for d in rows if d.status!="available"]
        self.assertTrue(excluded)
        for d in excluded:
            category,detail=source_exclusion(d,self.df)
            self.assertTrue(category)
            self.assertTrue(detail)
        self.assertEqual(sum(d.kind=="not_registered" for d in excluded),5)
        for d in rows:
            if d.status=="available":
                with self.assertRaises(ValueError):
                    source_exclusion(d,self.df)
                break


if __name__=="__main__":
    unittest.main()

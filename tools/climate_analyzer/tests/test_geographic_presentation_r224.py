"""R2.24 B fixture qualification for display, state and search identity."""
from pathlib import Path
import unittest
from zipfile import ZipFile

from test_geographic_search_r224 import GeographicSearchTest as Fixture
from epw_climate_analyzer.geographic_search import search_places
from epw_climate_analyzer.geographic_presentation import localize_places
from epw_climate_analyzer.geographic_ui import apply_event
from epw_climate_analyzer.i18n.translator import tr


class GeographicPresentationTest(unittest.TestCase):
    def setUp(self):
        fixture=Fixture()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture=fixture
        self.db=fixture.db
        root=fixture.root
        # GeoNames country record with authoritative region ID in field 16.
        fields=["RU","RUS","643","RS","Russia","","","","","","","","","","","","100"]
        (root/"countryInfo.txt").write_text("\t".join(fields)+"\n",encoding="utf-8")
        with ZipFile(root/"alternateNamesV2.zip") as archive:
            old=archive.read("alternateNamesV2.txt").decode()
        with ZipFile(root/"alternateNamesV2.zip","w") as archive:
            archive.writestr("alternateNamesV2.txt",old+
                "900\t100\tru\tРоссия\t1\t\t\t\t\t\n"+
                "901\t10\tru\tМосква\t1\t\t\t\t\t\n"+
                "902\t20\tru\tРайон\t1\t\t\t\t\t\n")
        from test_geographic_search_r224 import builder
        builder.build_index(root,self.db)

    def test_localization_identity(self):
        hits=search_places("Moscow",path=self.db)
        ru=localize_places(hits,locale="ru",path=self.db)
        en=localize_places(hits,locale="en",path=self.db)
        self.assertEqual([x.place.geonameid for x in ru],[x.place.geonameid for x in en])
        self.assertIn("Москва",ru[0].title)
        self.assertIn("Россия",ru[0].detail)
        self.assertIn("Район",ru[0].detail)
        self.assertIn("Russia",en[0].detail)
        self.assertIn("55,7500",ru[0].coordinates)
        self.assertIn("55.7500",en[0].coordinates)

    def test_fallback_and_all_locale_keys(self):
        hits=search_places("北京",path=self.db)
        for locale in ("en","de","es","ru"):
            self.assertEqual(localize_places(hits,locale=locale,path=self.db)[0].place.geonameid,4)
            for k in ("heading","placeholder","empty","unavailable","selected","note","clear","loading","attribution","choose"):
                self.assertTrue(tr("geographic."+k,locale=locale))

    def test_selection_reducer(self):
        state={"query":"Москва","selected":1}
        self.assertEqual(apply_event(state,{"query":"Wien","selected":1},{1}),{"query":"Wien","selected":None})
        self.assertEqual(apply_event(state,{"query":"Москва","selected":999},{1}),state)
        self.assertEqual(apply_event(state,{"query":"Москва","selected":None},{1}),{"query":"Москва","selected":None})
        self.assertEqual(apply_event({"query":"Москва","selected":None},{"query":"Москва","selected":1},{1}),state)
        self.assertEqual(apply_event(state,{"query":"x"*257,"selected":None},{1}),state)

if __name__=="__main__":
    unittest.main()

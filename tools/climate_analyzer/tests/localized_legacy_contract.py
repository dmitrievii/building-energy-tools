"""Assert both the live adapter binding and complete translated label contract."""
import json
from pathlib import Path

def assert_catalog_label(test, source, key, english, *, source_key=None):
    test.assertIn('"'+(source_key or key)+'"', source)
    root=Path(__file__).resolve().parents[1]/"epw_climate_analyzer"/"i18n"/"catalogs"
    for locale in ("en","de","es","ru"):
        value=json.loads((root/(locale+".json")).read_text(encoding="utf-8"))[key]
        test.assertIsInstance(value,str)
        test.assertTrue(value.strip(),(locale,key))
        if locale=="en":
            test.assertEqual(value,english)

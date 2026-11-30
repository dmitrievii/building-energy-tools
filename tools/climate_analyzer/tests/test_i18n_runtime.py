"""F5B runtime presentation and canonical data boundaries."""
import unittest
from copy import deepcopy
import pandas as pd
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.runtime import historical_text,historical_message,diagnostics_text,historical_table,diagnostic_value,_LABELS

class RuntimeLocale(unittest.TestCase):
    def test_quality_display_does_not_mutate_source(self):
        frame=pd.DataFrame({"Field":["Station","Provider"],"Value":["Graz","GeoSphere Austria"],"coverage_pct":[100.,95.]})
        original=frame.copy(deep=True)
        for loc in ("en","de","es","ru","en"):
            state={};set_locale(state,loc)
            for value in _LABELS:self.assertTrue(historical_text(state,value))
            view=historical_table(state,frame,label_columns=("Field",))
            self.assertEqual(list(view.iloc[:,1]),["Graz","GeoSphere Austria"])
            self.assertEqual(list(view.iloc[:,2]),[100.,95.])
            pd.testing.assert_frame_equal(frame,original)
    def test_dynamic_diagnostics_preserve_identifiers(self):
        record={"pid":42,"role":"worker_123","rss":"256 MiB"}
        original=deepcopy(record)
        for loc in ("en","de","es","ru"):
            state={};set_locale(state,loc)
            msg=diagnostics_text(state,"pid",**record)
            for item in ("42","worker_123","256 MiB"):self.assertIn(item,msg)
            self.assertEqual(record,original)
            self.assertEqual(diagnostic_value(state,"worker_123"),"worker_123")
            self.assertIn("101325",historical_message(state,"pressure_calc",value=101325))

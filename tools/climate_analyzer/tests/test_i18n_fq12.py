"""F-Q12 source-state and mixed-source presentation contracts."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pandas as pd
from epw_climate_analyzer.i18n import tr,set_locale,get_translator
from epw_climate_analyzer.i18n.journey import LABELS,shown,message,historical_summary
from epw_climate_analyzer.i18n.comparison import table_display
from epw_climate_analyzer.comparison_engine import comparison_interpretation

LOCALES=("en","de","es","ru")
class Journey(unittest.TestCase):
    def test_catalogue_and_aliases(self):
        for loc in LOCALES:
            t=get_translator(loc)
            self.assertEqual(len([k for k in t.catalog if k.startswith("journey.")]),58)
            for key in LABELS.values():self.assertIn(key,t.catalog)
            s={};set_locale(s,loc)
            self.assertEqual(shown(s,"AT_Station_2020.epw"),"AT_Station_2020.epw")
            self.assertEqual(message(s,"clock_offset",offset="+1"),tr("journey.clock_offset",locale=loc,offset="+1"))

    def test_historical_clock_and_quality_state(self):
        from epw_climate_analyzer import source_parity_ui as ui
        from epw_climate_analyzer.analysis_clock import UTC_TIME,LOCAL_STANDARD_TIME
        from epw_climate_analyzer.quality_policy import QUALITY_POLICY_MANUAL
        data=pd.DataFrame({"quality_flag__tl":[1,2]})
        data.attrs.update(canonical_analysis_timezone_name="Europe/Vienna",canonical_standard_utc_offset_hours=1.)
        dataset=SimpleNamespace(data=data)
        state={"historical_analysis_clock":UTC_TIME,"historical_quality_policy":QUALITY_POLICY_MANUAL}
        seen=[]
        class Area:
            session_state=state
            def selectbox(self,label,options,**kw):
                seen.append(kw);return state[kw["key"]]
        area=Area();area.sidebar=area
        for loc in LOCALES:
            set_locale(state,loc)
            with patch.object(ui,"st",area):
                self.assertEqual(ui._analysis_clock_contract(dataset,area),(UTC_TIME,"Europe/Vienna",1.))
                self.assertEqual(ui._quality_policy_control(dataset,area),QUALITY_POLICY_MANUAL)
            self.assertEqual(state["historical_analysis_clock"],UTC_TIME)
            self.assertEqual(state["historical_quality_policy"],QUALITY_POLICY_MANUAL)
            self.assertEqual(seen[-2]["format_func"](LOCAL_STANDARD_TIME),tr("journey.clock_offset",locale=loc,offset="+1"))
            self.assertEqual(seen[-1]["format_func"](QUALITY_POLICY_MANUAL),tr("journey.quality_manual",locale=loc))
        self.assertEqual(seen[2]["format_func"](LOCAL_STANDARD_TIME),tr("journey.clock_offset",locale="de",offset="+1"))

    def test_mixed_source_summary_preserves_metrics_and_names(self):
        df=pd.DataFrame({"Climate":["Graz EPW","Wien station"],"Annual mean T [°C]":[12.,10.],
                         "Annual GHI [kWh/m²]":[1100.,1250.]})
        before=df.copy(deep=True)
        for loc in LOCALES:
            note=historical_summary(df,"Graz EPW",loc)
            self.assertIn("Graz EPW",note);self.assertIn("Wien station",note)
            self.assertIn("-2",note)
            if loc=="en":self.assertEqual(note,comparison_interpretation(df,"Graz EPW"))
            else:self.assertNotEqual(note,comparison_interpretation(df,"Graz EPW"))
            view=table_display(df,loc)
            pd.testing.assert_frame_equal(view.set_axis(df.columns,axis=1),df)
        pd.testing.assert_frame_equal(df,before)

if __name__=="__main__":unittest.main()

"""F-Q16: source-bound actual dictionary rendering and monthly overview."""
import unittest
from pathlib import Path
from unittest.mock import Mock
from types import SimpleNamespace
import pandas as pd
from epw_climate_analyzer.i18n import get_translator,set_locale
from epw_climate_analyzer.i18n.public_surface import message
from epw_climate_analyzer.source_parity_monthly_cleanup import _render_monthly_overview
from scripts.r223_adapter_review import Contracts
from importlib import import_module
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
P="epw_climate_analyzer.i18n"
LOCALES=("en","de","es","ru")
class FQ16(unittest.TestCase):
    def test_scientific_map_contracts(self):
        c=Contracts(ROOT)
        for mod,name in (("temperature","analysis_label"),("temperature","metric_label"),("temperature","representation_label"),("humidity","analysis_label"),("humidity","psych_option"),("wind","label"),("precipitation","label"),("design","shown"),("hvac","shown"),("passive","shown"),("shading_geometry","shown"),("solar_final","label"),("explorer","option_label")):
            contract=c.contract(P+"."+mod,name)
            self.assertIsNotNone(contract,(mod,name))
            typ,values=contract
            self.assertTrue(values,(mod,name))
            fn=getattr(import_module(P+"."+mod),name)
            for canonical,key in values.items():
                for loc in LOCALES:
                    self.assertEqual(fn(canonical,loc),get_translator(loc).render(key))
            self.assertNotIn("Unknown provider XYZ 123",values)
    def test_monthly_overview_actual_render(self):
        df=pd.DataFrame({"value":[1.,2.]},index=pd.date_range("2020-01-01",periods=2,freq="MS"))
        table=pd.DataFrame({"Provider":["tl_mittel"],"Coverage [%]":[100.]})
        for loc in LOCALES:
            state={};set_locale(state,loc);st=Mock(session_state=state);st.columns.return_value=[Mock() for _ in range(4)]
            dataset=SimpleNamespace(data=df)
            with patch("epw_climate_analyzer.source_parity_monthly_cleanup.monthly_coverage_table",return_value=table):
                _render_monthly_overview(SimpleNamespace(st=st),dataset,df)
            st.header.assert_called_once_with(message(state,"overview"))
            st.columns.return_value[0].metric.assert_called_once_with(message(state,"first_month"),"2020-01")
            st.caption.assert_called_once_with(get_translator(loc).render("fq16.coverage_note"))
            displayed=st.dataframe.call_args.args[0]
            self.assertEqual(displayed.iloc[0,0],"tl_mittel")
            self.assertEqual(displayed.iloc[0,1],100.)
    def test_monthly_dynamic_text(self):
        for loc in LOCALES:
            t=get_translator(loc)
            self.assertIn("SEMANTIC",t.render("fq16.resolution_help",semantics="SEMANTIC"))
            self.assertTrue(t.render("fq16.overlay_note"))

if __name__=="__main__":unittest.main()

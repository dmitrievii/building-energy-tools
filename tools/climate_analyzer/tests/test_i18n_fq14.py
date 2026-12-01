"""F-Q14: verified exact adapters and monthly public presentation."""
import ast
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from scripts.r223_adapter_review import Contracts,verified_adapter_sites
from scripts.r223_coverage_inventory import inspect_tree
from epw_climate_analyzer.i18n import get_translator,set_locale
from epw_climate_analyzer.i18n import explorer,filters,ui
from epw_climate_analyzer.source_parity_contract_closure import _monthly_analysis_choice,_MONTHLY_ANALYSIS_LABELS,MONTHLY_REPRESENTATIVE_STATE_NOTE

ROOT=Path(__file__).resolve().parents[1]
P="epw_climate_analyzer.i18n"
LOCALES=("en","de","es","ru")
class FQ14(unittest.TestCase):
    def test_exact_reviewed_adapters(self):
        c=Contracts(ROOT)
        for module,name in (("ui","ui_text"),("ui","page_label"),("ui","source_label"),("ui","group_label"),
                            ("filters","filter_option"),("explorer","label"),("runtime","historical_message"),
                            ("runtime","diagnostics_text"),("settings","setting_message"),("provider","provider_message")):
            self.assertIsNotNone(c.contract(P+"."+module,name),(module,name))
        for loc in LOCALES:
            state={};set_locale(state,loc);t=get_translator(loc)
            for mapping,fn in ((ui.PAGE_MESSAGES,ui.page_label),(ui.GROUP_MESSAGES,ui.group_label),(ui.SOURCE_MESSAGES,ui.source_label),(explorer.LABELS,explorer.label)):
                for value,key in mapping.items():
                    if not t.schema[key]["fields"]:self.assertEqual(fn(value,loc),t.render(key))
            for value,key in filters._OPTIONS.items():self.assertEqual(filters.filter_option(state,value),t.render("filters."+key))
            self.assertEqual(ui.ui_text(state,"common.analysis_type"),t.render("common.analysis_type"))
    def test_literal_and_unverified_binding(self):
        source="""
from epw_climate_analyzer.i18n import get_locale
from epw_climate_analyzer.i18n.ui import ui_text
from epw_climate_analyzer.i18n.explorer import label
from epw_climate_analyzer.i18n.filters import filter_option
def f(st,raw):
    state=st.session_state
    locale=get_locale(state)
    st.caption(ui_text(state,'common.analysis_type'))
    st.caption(filter_option(state,'All available'))
    st.caption(label('Chart type',locale))
    st.caption(label(raw,locale))
    st.caption(ui_text({},'common.analysis_type'))
    st.caption(label('Chart type','en'))
"""
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"app.py";p.write_text(source)
            folder=root/"epw_climate_analyzer/i18n";folder.mkdir(parents=True)
            for name in ("ui","explorer","filters"):
                (folder/(name+".py")).write_bytes((ROOT/"epw_climate_analyzer/i18n"/(name+".py")).read_bytes())
            rows,_,_,_=inspect_tree(ast.parse(source),p,root)
            ts={l:get_translator(l) for l in LOCALES}
            def proof():return verified_adapter_sites(root,{"ui_sites":rows},{l:t.catalog for l,t in ts.items()},ts["en"].schema)[0]
            self.assertEqual({v["key"] for v in proof()},{"common.analysis_type","filters.all","explorer.chart_type"})
            with (folder/"ui.py").open("a") as stream:stream.write("\n# source changed\n")
            self.assertEqual({v["key"] for v in proof()},{"filters.all","explorer.chart_type"})
    def test_monthly_choices_canonical_and_guidance(self):
        state={};seen=[]
        class Area:
            session_state=state
            def selectbox(self,label,options,**kw):
                seen.append((label,[kw["format_func"](v) for v in options]))
                return state[kw["key"]]
        area=Area()
        options=["Temperature variable explorer","Ground temperature","Threshold conditions"]
        state["choice"]="Threshold conditions"
        for loc in LOCALES:
            set_locale(state,loc);t=get_translator(loc)
            self.assertEqual(_monthly_analysis_choice(area,options,"choice"),"Threshold conditions")
            self.assertEqual(seen[-1],(t.render("common.analysis_type"),[t.render(_MONTHLY_ANALYSIS_LABELS[v]) for v in options]))
            note=t.render("fq14.monthly_representative")
            self.assertTrue(note)
            msg=t.render("fq14.monthly_psych_pressure",pressure="101325",origin=t.render("fq14.pressure_standard"),note=note)
            self.assertIn("101325",msg);self.assertIn(note,msg)
        self.assertEqual(get_translator("en").render("fq14.monthly_representative"),MONTHLY_REPRESENTATIVE_STATE_NOTE)
    def test_data_quality_templates(self):
        for loc in LOCALES:
            t=get_translator(loc)
            self.assertIn("Graz_ÄñЯ.epw",t.render("fq14.source_file",name="Graz_ÄñЯ.epw"))
            msg=t.render("fq14.rows_view",selected="12",total="8760")
            self.assertIn("12",msg);self.assertIn("8760",msg)
            self.assertIn("101325",t.render("fq14.epw_pressure",value="101325"))

if __name__=="__main__":unittest.main()

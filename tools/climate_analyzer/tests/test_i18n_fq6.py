"""F-Q6 exact typed templates, finite widget verification and public grid localization."""
import ast
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from types import SimpleNamespace
from epw_climate_analyzer.i18n import get_translator,set_locale
from epw_climate_analyzer.i18n.provider import provider_text,provider_message
from scripts.r223_dynamic_review import render_dynamic_templates
from scripts.r223_widget_review import verified_widget_sites
from scripts.r223_coverage_inventory import inspect_tree

class FQ6(unittest.TestCase):
    def test_dynamic_rendering_all_locales_and_plural_forms(self):
        evidence=render_dynamic_templates()
        self.assertGreater(evidence["distinct_keys"],0)
        self.assertEqual({r["locale"] for r in evidence["results"]},{"en","de","es","ru"})
        self.assertTrue(all(r["rendered"] for r in evidence["results"]))

    def test_finite_widget_options_and_negative_cases(self):
        source="""
from epw_climate_analyzer.i18n.provider import provider_text
def render(st,raw):
    st.radio(provider_text(st.session_state,'Task'),['Historical','Future'],key='valid',format_func=lambda v:provider_text(st.session_state,v))
    st.radio('Other',['Historical','Untranslated'],key='bad',format_func=lambda v:provider_text(st.session_state,v))
    st.selectbox('Number',[1,2,3],key='numeric')
    st.selectbox('Number',range(-2,3),key='range')
    st.selectbox('Offset',list(range(-12,13)),key='offset')
    st.radio('Raw',['Historical','Future'],key='raw')
    st.radio('Dynamic',raw,key='dynamic',format_func=lambda v:provider_text(st.session_state,v))
def shadow(st,provider_text):
    st.radio('Shadow',['Historical'],key='shadow',format_func=lambda v:provider_text(st.session_state,v))
def fake_range(st,range):
    st.selectbox('Number',range(3),key='fake_range')
"""
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"app.py";p.write_text(source)
            folder=root/"epw_climate_analyzer/i18n";folder.mkdir(parents=True)
            (folder/"provider.py").write_text("from .translator import tr\nfrom .locale import get_locale\n_MESSAGES={'Task':'provider.task','Historical':'provider.historical','Future':'provider.future'}\ndef provider_text(state,canonical):\n key=_MESSAGES.get(canonical)\n return tr(key,locale=get_locale(state)) if key is not None else canonical\n")
            _,rows,_,_=inspect_tree(ast.parse(source),p,root)
            schema={k:{"fields":{}} for k in ("provider.task","provider.historical","provider.future")}
            cats={l:{k:l+":"+k for k in schema} for l in ("en","de","es","ru")}
            verified,remaining=verified_widget_sites(root,{"widget_sites":rows},cats,schema)
            self.assertEqual({ast.literal_eval(r["site"]["key"]) for r in verified},{"valid","numeric","range","offset"})
            self.assertEqual(sum(remaining.values()),5)
            self.assertEqual(next(r for r in verified if ast.literal_eval(r["site"]["key"])=="valid")["options"][0]["canonical"],"Historical")

    def test_grid_progress_and_historical_scope_actual_renderer(self):
        from epw_climate_analyzer.engine_ui import _scope
        product=SimpleNamespace(report={"calendar_mode":"historical","source_geometry":{
            "requested_point":[47.0,15.0],"background_cell":[47.25,15.25],
            "requested_to_background_distance_km":12.5,"elevation_m_provider_response_proxy":300.}})
        for loc in ("en","de","es","ru"):
            state={};set_locale(state,loc);st=Mock(session_state=state)
            _scope(st,product)
            t=get_translator(loc)
            self.assertEqual(st.caption.call_args_list[0].args[0],t.render("provider.grid_research_scope"))
            self.assertEqual(st.info.call_args.args[0],t.render("provider.grid_historical_scope"))
            msg=st.caption.call_args.args[0]
            self.assertIn("[47.0, 15.0]",msg);self.assertIn("[47.25, 15.25]",msg)
            self.assertEqual(provider_text(state,"Validating the annual request and original sources"),t.render("provider.grid_progress_validate"))
            self.assertEqual(provider_message(state,"grid_current_error",reason="ERR42"),t.render("provider.grid_current_error",reason="ERR42"))
            self.assertIn("ERR42",provider_message(state,"grid_previous_error",reason="ERR42"))

    def test_temperature_palette_catalogue_and_actual_ui_wiring(self):
        source=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
        for suffix in ("heading","lower","upper","order","help","note"):
            key="temperature.palette."+suffix
            self.assertIn('tr("'+key+'",locale=locale)',source)
            values=[get_translator(l).render(key) for l in ("en","de","es","ru")]
            self.assertEqual(len(set(values)),4)

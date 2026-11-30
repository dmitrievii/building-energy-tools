"""F-Q5 proof must follow actual imports and session locale, not matching names."""
import ast
import tempfile
import unittest
from pathlib import Path
from scripts.r223_adapter_review import verified_adapter_sites
from scripts.r223_coverage_inventory import inspect_tree

class AdapterWiring(unittest.TestCase):
    def test_scoped_bindings_and_dynamic_fields(self):
        source="""
from epw_climate_analyzer.i18n import get_locale,tr
from epw_climate_analyzer.i18n.comparison import msg
def valid(st):
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    st.caption(tr('plain',locale=locale))
    st.info(m('ok'))
    st.caption(tr('dynamic',locale=locale,name='value'))
def shadow(st):
    locale=get_locale(st.session_state)
    def m(k):return k
    st.caption(m('ok'))
def forced(st):
    st.caption(tr('plain',locale='en'))
def ambiguous(st):
    locale=get_locale(st.session_state)
    tr=lambda key,**kwargs:key
    st.caption(tr('plain',locale=locale))
"""
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"app.py";p.write_text(source)
            folder=root/"epw_climate_analyzer/i18n";folder.mkdir(parents=True)
            (folder/"comparison.py").write_text("from .translator import tr\ndef msg(key,locale,**values):return tr('compare.'+key,locale=locale,**values)\n")
            rows,_,_,_=inspect_tree(ast.parse(source),p,root)
            schema={"plain":{"fields":{}},"compare.ok":{"fields":{}},"dynamic":{"fields":{"name":"text"}}}
            catalogs={l:{k:l+":"+k for k in schema} for l in ("en","de","es","ru")}
            verified,remaining=verified_adapter_sites(root,{"ui_sites":rows},catalogs,schema)
            self.assertEqual({v["key"] for v in verified},{"plain","compare.ok"})
            self.assertEqual(len(verified),2)
            self.assertEqual(sum(remaining.values()),4)
            self.assertTrue(all("Static wiring only" in v["evidence"] for v in verified))


    def test_literal_prefix_wrappers_and_repeated_locale_binding(self):
        source="""
from epw_climate_analyzer.i18n import get_locale,tr
def atlas(st):
    locale=get_locale(st.session_state)
    def msg(key,**values):return tr('atlas.'+key,locale=locale,**values)
    st.caption(msg('title'))
    locale=get_locale(st.session_state)
    st.info(msg('empty'))
    st.caption(msg('dynamic',reason='x'))
def forced(st):
    locale=get_locale(st.session_state)
    def msg(key):return tr('atlas.'+key,locale=locale)
    locale='en'
    st.caption(msg('title'))
def shadow(st):
    locale=get_locale(st.session_state)
    def msg(key):return tr('atlas.'+key,locale=locale)
    msg=lambda key:key
    st.caption(msg('title'))
"""
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"app.py";p.write_text(source)
            rows,_,_,_=inspect_tree(ast.parse(source),p,root)
            schema={"atlas.title":{"fields":{}},"atlas.empty":{"fields":{}},"atlas.dynamic":{"fields":{"reason":"text"}}}
            catalogs={l:{k:l+":"+k for k in schema} for l in ("en","de","es","ru")}
            verified,remaining=verified_adapter_sites(root,{"ui_sites":rows},catalogs,schema)
            self.assertEqual({v["key"] for v in verified},{"atlas.title","atlas.empty"})
            self.assertEqual(len(verified),2)
            self.assertEqual(sum(remaining.values()),3)


    def test_composed_labels_require_all_text_and_branches_proven(self):
        source="""
from epw_climate_analyzer.i18n import get_locale,tr
def render(st,flag,raw):
    locale=get_locale(st.session_state)
    st.markdown('#### '+tr('a',locale=locale))
    st.markdown(f"**{tr('a',locale=locale)}**")
    st.caption(tr('a',locale=locale)+' · '+tr('b',locale=locale))
    st.caption(tr('a' if flag else 'b',locale=locale))
    st.caption(tr('a',locale=locale) if flag else tr('b',locale=locale))
    st.caption(tr('a',locale=locale)+' English')
    st.caption(tr('a',locale=locale) if flag else raw)
    st.caption(tr('a' if flag else 'unknown',locale=locale))
    st.caption(tr('a',locale=locale)+tr('dynamic',locale=locale,name=raw))
    st.caption(f"{tr('a',locale=locale)} {raw}")
    st.caption(f"{tr('a',locale=locale)!r}")
    st.caption('**')
    st.caption(tr('a',locale='en')+' · '+tr('b',locale=locale))
"""
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"app.py";p.write_text(source)
            rows,_,_,_=inspect_tree(ast.parse(source),p,root)
            schema={"a":{"fields":{}},"b":{"fields":{}},"dynamic":{"fields":{"name":"text"}}}
            catalogs={l:{k:l+":"+k for k in schema} for l in ("en","de","es","ru")}
            verified,remaining=verified_adapter_sites(root,{"ui_sites":rows},catalogs,schema)
            self.assertEqual(len(verified),5)
            self.assertEqual([v["keys"] for v in verified],[["a"],["a"],["a","b"],["a","b"],["a","b"]])
            self.assertTrue(all("all text branches proven" in v["evidence"] for v in verified))
            self.assertEqual(sum(remaining.values()),7) # structural-only literal not a candidate in this pass


class ChartPresentationOrdering(unittest.TestCase):
    def test_global_renderer_and_capture_own_the_same_user_override(self):
        from copy import deepcopy
        from types import SimpleNamespace
        from unittest.mock import patch
        import plotly.graph_objects as go
        from epw_climate_analyzer.chart_presentation import install_global_chart_presentation
        from epw_climate_analyzer.chart_overrides import bind_chart_overrides,chart_identity,COUNTERS
        from epw_climate_analyzer.heatmap_controls import DEFAULT
        from epw_climate_analyzer.i18n.explorer import mark_explorer
        from epw_climate_analyzer.i18n.chart_identity import identity_metadata
        title="F-Q5 chart title · Ö · ñ · Т"
        keys=[]
        for locale in ("en","de","es","ru"):
            rendered=[];captured=[]
            st=SimpleNamespace(session_state={"climate_analyzer_navigation":"Temperature","_p6_report_context":{"page":"Temperature"}},
                               plotly_chart=lambda fig,*args,**kwargs:rendered.append(deepcopy(fig)))
            fig=go.Figure(go.Scatter(x=[1,2],y=[3,4],name="Temperature"),
                          layout={"title":"Temperature","xaxis_title":"Month","yaxis_title":"Temperature"})
            mark_explorer(fig,locale=locale,quantity="Dry-bulb temperature",chart_type="Time series / Profile",
                          period="Month",representation="Mean")
            def editor(st,f,key):
                keys.append(key)
                return bind_chart_overrides(f,{"title":title,"axes":{"yaxis":{"title":"User axis"}}})
            with patch("epw_climate_analyzer.chart_presentation.render_presentation_sidebar"), \
                 patch("epw_climate_analyzer.heatmap_controls.local_heatmap_settings",return_value=dict(DEFAULT)), \
                 patch("epw_climate_analyzer.chart_overrides.render_chart_editor",side_effect=editor), \
                 patch("epw_climate_analyzer.p6_report.capture_control",side_effect=lambda st,f,i:captured.append(deepcopy(f))):
                install_global_chart_presentation(st)
                st.plotly_chart(fig)
            self.assertEqual(len(rendered),1)
            self.assertEqual(len(captured),1)
            for f in (*rendered,*captured):
                self.assertEqual(f.layout.title.text,title)
                self.assertEqual(f.layout.yaxis.title.text,"User axis")
                self.assertEqual(tuple(f.data[0].x),(1,2))
                self.assertEqual(tuple(f.data[0].y),(3,4))
                self.assertEqual(identity_metadata(f)["title"],"Temperature")
                self.assertEqual(f.layout.meta["r220_chart_overrides"]["title"],title)
        self.assertEqual(len(set(keys)),1)

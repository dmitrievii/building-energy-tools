"""F-Q15: residual figure and named widget proof, scientific preservation."""
import ast
import tempfile
import unittest
from pathlib import Path
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from epw_climate_analyzer.i18n import get_translator,set_locale
from epw_climate_analyzer.i18n.extended_surface import overview_statistic_display,table_display
from scripts.r223_coverage_inventory import inspect_tree
from scripts.r223_widget_review import verified_widget_sites
from scripts.r223_figure_review import verified_figure_wiring
LOCALES=("en","de","es","ru")
class FQ15(unittest.TestCase):
    def test_namespace_reconciliation(self):
        for loc in LOCALES:
            t=get_translator(loc)
            self.assertEqual(len([k for k in t.catalog if k.startswith("extended.")]),138)
            self.assertIn("fq14.hourly_request_extent",t.catalog)
    def test_named_formatter_shared_radio_and_figure_negative_cases(self):
        source="""
from epw_climate_analyzer.i18n import tr,get_locale
from epw_climate_analyzer.i18n.widgets import localized_radio
def render(st,fig,raw):
    state=st.session_state
    locale=get_locale(state)
    def label(v):return tr("stat."+v,locale=locale)
    st.radio("Native",["mean","minimum"],format_func=label,key="good")
    localized_radio(st,state,tr("common.analysis_type",locale=locale),["mean","maximum"],format_func=label,key="shared")
    st.radio("Native",["mean","unknown"],format_func=label,key="bad")
    st.radio("Native",["mean"],format_func=lambda tr:tr("stat.mean",locale=locale),key="shadow")
    fig.update_layout(xaxis_title=tr("explorer.month",locale=locale),yaxis_title=tr("stat.mean",locale=locale))
    fig.update_layout(xaxis_title=tr("explorer.month",locale=locale),yaxis_title=raw)
    fig.update_layout(xaxis_title=tr("explorer.month",locale="en"))
    fig.update_layout(xaxis_title=tr("explorer.month",locale=locale),**raw)
"""
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"app.py";p.write_text(source)
            _,widgets,figures,_=inspect_tree(ast.parse(source),p,root)
            ts={l:get_translator(l) for l in LOCALES};cats={l:t.catalog for l,t in ts.items()};schema=ts["en"].schema
            verified,_=verified_widget_sites(root,{"widget_sites":widgets},cats,schema)
            self.assertEqual({ast.literal_eval(r["site"]["key"]) for r in verified},{"good","shared"})
            proof=verified_figure_wiring(root,{"figure_label_sites":figures},cats,schema)
            self.assertEqual(len(proof),1)
            self.assertEqual(set(proof[0]["keys"]),{"explorer.month","stat.mean"})
    def test_overview_presentation_keeps_physical_arrays(self):
        df=pd.DataFrame({"mean":[1.,2.],"min":[0.,1.],"max":[2.,3.]})
        for loc in LOCALES:
            state={};set_locale(state,loc);t=get_translator(loc)
            fig=go.Figure(go.Bar(x=[1,2],y=[1.25,2.5]));fig.update_layout(title="Monthly Dry-bulb temperature",xaxis_title="Month",yaxis_title="°C")
            if loc!="en":
                shown,note=overview_statistic_display(fig,state,"dry_bulb_temperature_c","mean")
                np.testing.assert_array_equal(shown.data[0].x,[1,2]);np.testing.assert_array_equal(shown.data[0].y,[1.25,2.5])
                self.assertIn(t.render("stat.mean"),note)
            displayed=table_display(state,df)
            np.testing.assert_array_equal(displayed.to_numpy(),df.to_numpy())
            self.assertEqual(list(df.columns),["mean","min","max"])
            if loc!="en":self.assertEqual(list(displayed.columns),[t.render("stat.mean"),t.render("stat.minimum"),t.render("stat.maximum")])

if __name__=="__main__":unittest.main()

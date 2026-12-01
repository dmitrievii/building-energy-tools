"""F-Q9 scoped review, fail-closed admission and canonical UI boundaries."""
import ast
import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from scripts.r223_verified_contracts import verified_contract_sites,route_scope,blob,exact
from scripts.r223_coverage_inventory import coverage_inventory,inspect_tree
from scripts.r223_adapter_review import verified_adapter_sites
from scripts.r223_final_admission import evaluate,GROUPS

ROOT=Path(__file__).resolve().parents[1]
LOCALES=("en","de","es","ru")

class FQ9(unittest.TestCase):
    def test_exact_repository_contracts_and_no_blanket_approval(self):
        from epw_climate_analyzer.i18n import get_translator
        t={loc:get_translator(loc) for loc in LOCALES}
        schema=t["en"].schema
        inv=coverage_inventory(ROOT,schema)
        cats={loc:v.catalog for loc,v in t.items()}
        ui,fig=verified_contract_sites(ROOT,inv,cats,schema)
        self.assertEqual(len(ui),3)
        self.assertEqual(len(fig),1)
        self.assertTrue(all(v["site"]["function"]=="progress" for v in ui))
        self.assertEqual(fig[0]["site"]["function"],"window_display")
        # No admission when exact source evidence is stale or unavailable.
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(verified_contract_sites(Path(temp),inv,cats,schema),([],[]))
        changed=copy.deepcopy(inv)
        for site in changed["ui_sites"]:
            if site["function"]=="progress" and site["expression"] in ("display","display_message"):
                site["expression"]+=" + raw"
        self.assertEqual(verified_contract_sites(ROOT,changed,cats,schema)[0],[])
        self.assertEqual(route_scope({"file":"epw_climate_analyzer/engine_ui.py","function":"render_engine_analysis"}),"legacy_research_route_review")
        self.assertEqual(route_scope({"file":"epw_climate_analyzer/engine_ui.py","function":"render_engine_source"}),"public_or_unclassified_review")

    def test_assignment_proof_rejects_mixed_and_shadowed_text(self):
        source="""
from epw_climate_analyzer.i18n import get_locale,tr
def good(st):
    locale=get_locale(st.session_state)
    label=tr('a',locale=locale)
    st.caption(label)
def bad(st,raw):
    locale=get_locale(st.session_state)
    label=tr('a',locale=locale)+raw
    st.caption(label)
def shadow(st,raw):
    locale=get_locale(st.session_state)
    label=tr('a',locale=locale)
    label=raw
    st.caption(label)
"""
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"app.py";p.write_text(source)
            rows,_,_,_=inspect_tree(ast.parse(source),p,root)
            schema={"a":{"fields":{}}}
            cats={loc:{"a":loc} for loc in LOCALES}
            verified,_=verified_adapter_sites(root,{"ui_sites":rows},cats,schema)
            self.assertEqual(len(verified),1)
            self.assertEqual(verified[0]["site"]["function"],"good")
            h=blob(p);self.assertTrue(exact(root,{"app.py":h}))
            p.write_text(source+"\n")
            self.assertFalse(exact(root,{"app.py":h}))

    def test_figure_ledger_does_not_close_runtime_or_technical_gate(self):
        site={"file":"chart.py","line":2,"expression":"ticktext"}
        audit={"coverage_inventory":{"ui_sites":[],"widget_sites":[],"figure_label_sites":[site],"unknown_literal_message_keys":[]},
               "identical_to_english_review":{},"verified_figure_sites":[{"site":site,"disposition":"localized_verified","evidence":"fixture"}]}
        result=evaluate(audit,{},dict.fromkeys(GROUPS,"success"),"fixture","fixture")
        self.assertEqual(result["reviewed"],1)
        self.assertFalse(result["production_admitted"])
        self.assertFalse(result["runtime_review_complete"])
        audit["coverage_inventory"]["figure_label_sites"]=[dict(site,line=3)]
        self.assertEqual(evaluate(audit,{},dict.fromkeys(GROUPS,"success"),"fixture","fixture")["reviewed"],0)

    def test_quality_table_preserves_codes_counts_and_raw_meanings(self):
        import pandas as pd
        from epw_climate_analyzer.i18n import set_locale,tr
        from epw_climate_analyzer import source_parity_ui as module
        dataset=SimpleNamespace(data=pd.DataFrame())
        dataset.data.attrs["geosphere_quality_codebooks"]={"T":{"1":"unused",1:"Provider original Ö"}}
        frame=pd.DataFrame({"quality_flag__T":[1,1,7,float("nan")]})
        before=frame.copy(deep=True)
        for loc in LOCALES:
            state={};set_locale(state,loc);st=Mock(session_state=state);original=Mock()
            with patch.object(module,"st",st):
                module._render_quality_decoded(None,original,dataset,frame)
            original.assert_called_once_with(dataset,frame)
            table=st.dataframe.call_args.args[0]
            self.assertEqual(list(table.columns),[tr("source_parity."+k,locale=loc) for k in ("parameter","code","meaning","records")])
            self.assertEqual(table.iloc[:,0].tolist(),["T","T"])
            self.assertEqual(table.iloc[:,1].tolist(),[1,7])
            self.assertEqual(table.iloc[:,3].tolist(),[2,1])
            self.assertEqual(table.iloc[0,2],"Provider original Ö")
            self.assertEqual(table.iloc[1,2],tr("source_parity.unknown_code",locale=loc))
            pd.testing.assert_frame_equal(frame,before)

"""F-Q13 exact shared map proof and real four-locale presentation contracts."""
import ast
import tempfile
import unittest
from pathlib import Path
from scripts.r223_adapter_review import verified_adapter_sites,Contracts
from scripts.r223_coverage_inventory import inspect_tree
from epw_climate_analyzer.i18n import get_translator,set_locale
from epw_climate_analyzer.i18n import journey,extended_surface,public_surface,comparison

ROOT=Path(__file__).resolve().parents[1]
PACKAGE="epw_climate_analyzer.i18n"
LOCALES=("en","de","es","ru")

class FQ13(unittest.TestCase):
    def test_actual_shared_map_contracts(self):
        contracts=Contracts(ROOT)
        for mod,labels,prefix in ((journey,journey.LABELS,""),
                                  (extended_surface,extended_surface.LABELS,""),
                                  (public_surface,public_surface._LABELS,"public."),
                                  (comparison,comparison.LABELS,"compare.")):
            contract=contracts.contract(mod.__name__,"shown")
            self.assertIsNotNone(contract,mod.__name__)
            self.assertEqual(contract[1],{k:prefix+v for k,v in labels.items()})
            for loc in LOCALES:
                state={};set_locale(state,loc);t=get_translator(loc)
                for label,key in labels.items():
                    key=prefix+key
                    if t.schema[key]["fields"]:continue
                    actual=mod.shown(label,loc) if mod is comparison else mod.shown(state,label)
                    expected=label if loc=="en" and mod is not comparison else t.render(key)
                    self.assertEqual(actual,expected,(mod.__name__,loc,label,key))
                opaque="Unmapped user file ÄñЯ 2026.epw"
                self.assertEqual(mod.shown(opaque,loc) if mod is comparison else mod.shown(state,opaque),opaque)
    def test_exact_known_map_only_and_session_locale(self):
        source="""
from epw_climate_analyzer.i18n import get_locale
from epw_climate_analyzer.i18n.journey import shown
from epw_climate_analyzer.i18n.comparison import shown as cmp
def render(st,raw):
    state=st.session_state
    locale=get_locale(state)
    st.caption(shown(state,"Comparison basket"))
    st.info(cmp("Summary",locale))
    st.caption(shown(state,raw))
    st.caption(shown(state,"unmapped custom file"))
    st.caption(cmp("Summary","en"))
    st.caption(shown({}, "Comparison basket"))
"""
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"app.py";p.write_text(source)
            folder=root/"epw_climate_analyzer/i18n";folder.mkdir(parents=True)
            for mod in (journey,comparison):
                name=mod.__name__.rsplit(".",1)[-1]+".py"
                (folder/name).write_bytes((ROOT/"epw_climate_analyzer/i18n"/name).read_bytes())
            rows,_,_,_=inspect_tree(ast.parse(source),p,root)
            translators={loc:get_translator(loc) for loc in LOCALES}
            verified,_=verified_adapter_sites(root,{"ui_sites":rows},
                {loc:t.catalog for loc,t in translators.items()},translators["en"].schema)
            self.assertEqual([x["key"] for x in verified],["journey.basket","compare.summary"])
            path=folder/"journey.py"
            path.write_text(path.read_text().replace("if value in LABELS:return tr(LABELS[value],locale=locale)","if value in LABELS:return value"))
            verified,_=verified_adapter_sites(root,{"ui_sites":rows},
                {loc:t.catalog for loc,t in translators.items()},translators["en"].schema)
            self.assertEqual([x["key"] for x in verified],["compare.summary"])
    def test_reset_message(self):
        key="settings.native_reset_unavailable"
        values=[get_translator(loc).render(key) for loc in LOCALES]
        self.assertEqual(len(set(values)),4)
        self.assertTrue(all(values))

if __name__=="__main__":unittest.main()

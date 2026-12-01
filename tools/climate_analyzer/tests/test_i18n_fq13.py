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

    def test_native_monthly_filter_preserves_canonical_state_and_rows(self):
        import calendar
        from types import SimpleNamespace
        import pandas as pd
        from epw_climate_analyzer.source_parity_monthly_canonical import _monthly_sidebar_filters
        from epw_climate_analyzer.i18n.filters import filter_text,filter_option,filter_month,filter_summary_text
        from epw_climate_analyzer.temporal_filtering import CHRONOLOGICAL,CALENDAR_PROFILE,INTERANNUAL_OVERLAY
        state={"global_data_range_mode":"All available","global_months_monthly_source":["Jan","Mar"],
               "global_time_basis":CHRONOLOGICAL}
        class Area:
            def __init__(self):self.labels=[];self.choices={};self.captions=[]
            def caption(self,value):self.captions.append(value)
            def selectbox(self,label,options,**kw):
                self.labels.append(label)
                self.choices[label]=[kw["format_func"](v) for v in options]
                return state[kw["key"]]
            def multiselect(self,label,options,**kw):
                self.labels.append(label)
                self.choices[label]=[kw["format_func"](v) for v in options]
                return state[kw["key"]]
        area=Area();st=SimpleNamespace(session_state=state,sidebar=area)
        legacy=SimpleNamespace(st=st,_r219_filter_panel=area,
            MONTHS={calendar.month_abbr[i]:i for i in range(1,13)},
            CHRONOLOGICAL=CHRONOLOGICAL,CALENDAR_PROFILE=CALENDAR_PROFILE,
            INTERANNUAL_OVERLAY=INTERANNUAL_OVERLAY,
            available_years=lambda df:sorted(set(df.index.year)),
            with_time_basis=lambda df,basis:df)
        data=pd.DataFrame({"value":range(24)},index=pd.date_range("2020-01-01",periods=24,freq="MS"))
        previous=None
        for loc in LOCALES:
            set_locale(state,loc)
            result=_monthly_sidebar_filters(legacy,data)
            pd.testing.assert_frame_equal(result,data.loc[data.index.month.isin((1,3))])
            self.assertEqual(state["global_data_range_mode"],"All available")
            self.assertEqual(state["global_months_monthly_source"],["Jan","Mar"])
            self.assertEqual(state["global_time_basis"],CHRONOLOGICAL)
            self.assertEqual(area.choices[filter_text(state,"range")],
                             [filter_option(state,v) for v in ("All available","Year","Custom")])
            self.assertEqual(area.choices[filter_text(state,"months")],
                             [filter_month(state,v) for v in range(1,13)])
            summary=filter_summary_text(state,state["_active_global_filter_spec"])
            self.assertEqual(area.captions[-1],summary)
            self.assertIn(filter_text(state,"monthly_native_note"),area.captions)
            if previous is not None:self.assertNotEqual(summary,previous)
            previous=summary

if __name__=="__main__":unittest.main()

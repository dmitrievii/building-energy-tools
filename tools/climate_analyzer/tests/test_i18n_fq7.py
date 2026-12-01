"""F-Q7 public source module presentation boundaries and legacy operator parity."""
import ast
import unittest
from pathlib import Path
from unittest.mock import Mock
from types import SimpleNamespace
from epw_climate_analyzer.i18n import get_translator,set_locale
from epw_climate_analyzer.i18n.provider import provider_text,provider_message,_MESSAGES

ROOT=Path(__file__).resolve().parents[1]/"epw_climate_analyzer"

class FQ7(unittest.TestCase):
    def test_module_direct_literal_labels(self):
        # Direct literal-bearing calls must use an adapter. Raw provider
        # details, computed values, widgets and frame columns have separate checks.
        targets={"caption","warning","info","error","success","subheader","write","spinner","status","checkbox","selectbox","text_input","file_uploader","expander"}
        for file in ("point_interpolation_ui.py","future_selected_ui.py"):
            tree=ast.parse((ROOT/file).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute) or node.func.attr not in targets or not node.args:continue
                first=node.args[0]
                self.assertFalse(isinstance(first,ast.Constant) and isinstance(first.value,str),(file,node.lineno,ast.unparse(first)))

    def test_canonical_options_and_map_values(self):
        from epw_climate_analyzer.engine.f1_base import MK,BUCK,COLLOCATED,SURFACE
        from epw_climate_analyzer.engine.f1_sources import SCENARIO_LABELS
        for loc in ("en","de","es","ru"):
            state={};set_locale(state,loc);t=get_translator(loc)
            for raw in (MK,BUCK,COLLOCATED,SURFACE,*SCENARIO_LABELS.values(),"Completed background","Interpolated point","Observed station year","Mean T [°C]","Coverage blockers"):
                self.assertIn(raw,_MESSAGES)
                self.assertEqual(provider_text(state,raw),t.render(_MESSAGES[raw]))
            for raw in ("ssp126","ssp245","ssp370","ssp585","ACTIVE_EPW","UPLOAD_EPW","IGE_S1_INTERPOLATED_POINT"):
                self.assertEqual(provider_text(state,raw),raw)

    def test_selected_future_scope_actual_renderer(self):
        from epw_climate_analyzer.engine_ui import _scope
        report={"product_kind":"F1_SELECTED_BASE_FUTURE","future_request":{"model":"CanESM5","member":"r1i1p1f1","scenario":"ssp245","future_window":[2040,2059],"reference_window":[2002,2014]},
          "pattern_year":2023,"base":{"EPW_sha256":"sha-fixture","source_rounding_admission":{"hours":2}},
          "diagnostics":{"water_curve":"BUCK_WATER","pressure_contract":"PRESSURE_AT_TRH_OR_DECLARED_COLLOCATED_PROXY","reference":{"years":[{"source_rounding_admission":{"hours":3}}]},"total_precipitation_available":False},"source_geometry":{"cell":[47,15]}}
        for loc in ("en","de","es","ru"):
            state={};set_locale(state,loc);st=Mock(session_state=state)
            _scope(st,SimpleNamespace(report=report))
            self.assertEqual(st.info.call_args.args[0],provider_message(state,"f1_scope_period",model="CanESM5",member="r1i1p1f1",scenario="ssp245",future="2040–2059",reference="2002–2014",pattern=2023))
            self.assertIn("sha-fixture",st.caption.call_args_list[0].args[0])
            self.assertEqual(st.warning.call_args.args[0],provider_message(state,"f1_scope_rounding",base=2,reference=3))
            self.assertEqual(st.caption.call_args.args[0],get_translator(loc).render("provider.f1_scope_rain"))

    def test_calendar_wrapper_preserves_physical_arrays_and_matrix(self):
        import pandas as pd
        from test_shading_r27 import observations,GEOMETRY
        from test_i18n_shading_temporal import physical
        from epw_climate_analyzer.shading_calendar import shading_frame,shading_calendar,calendar_result,shading_matrix,shading_statistics
        from epw_climate_analyzer.shading_temporal import AREA
        frame=shading_frame(observations(),geometry=GEOMETRY,metric=AREA)
        stat=shading_statistics(frame,AREA,"day","Hour of day")[0]
        matrix,_=shading_matrix(frame,AREA,"day","Hour of day",stat)
        for loc in ("en","de","es","ru"):
            raw=shading_calendar(frame,AREA,"day","Hour of day",stat,locale=loc)
            wrapped,note,table=calendar_result(frame,AREA,"day","Hour of day",stat,locale=loc)
            self.assertEqual(physical(raw),physical(wrapped))
            pd.testing.assert_frame_equal(matrix,table)
            self.assertTrue(note)

"""Protect the actual EPW E9 runtime route from legacy compatibility rebinding."""
import ast
import unittest
from pathlib import Path
APP=Path(__file__).resolve().parents[1]/"app.py"
class E9RuntimeContract(unittest.TestCase):
    def test_explicit_epw_routes(self):
        tree=ast.parse(APP.read_text(encoding="utf-8"))
        defs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
        def calls(name):
            return {n.func.id for n in ast.walk(defs[name]) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)}
        self.assertIn("render_r223_epw_comparison",calls("main"))
        self.assertNotIn("render_compare_climates",calls("main"))
        self.assertIn("render_r223_epw_comparison_basket",calls("render_r223_epw_comparison"))
        self.assertNotIn("render_comparison_basket_manager",calls("render_r223_epw_comparison"))
    def test_catalogue_is_opt_in(self):
        tree=ast.parse(APP.read_text(encoding="utf-8"))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="render_r223_epw_comparison_basket")
        gates=[n for n in ast.walk(node) if isinstance(n,ast.If) and "comparison_enable_station_browser" in ast.unparse(n.test)]
        self.assertEqual(len(gates),1)
        self.assertTrue(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="cached_station_catalog" for n in ast.walk(gates[0])))

    def test_real_humidity_route_with_only_admitted_globals(self):
        # Execute the actual application function, not just its pure builder.
        # The production app imports dependencies lazily and has no global np.
        from unittest.mock import MagicMock
        from types import SimpleNamespace
        import pandas as pd
        from epw_climate_analyzer.i18n import LOCALE_STATE_KEY
        from epw_climate_analyzer.psychrometrics import DEFAULT_PRESSURE_PA,pressure_from_altitude_m
        from test_i18n_comparison_profiles import climate
        from epw_climate_analyzer.figure_interpretation_contract import validate_figure_interpretation
        tree=ast.parse(APP.read_text(encoding="utf-8"))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="render_compare_humidity")
        future=ast.parse("from __future__ import annotations").body[0]
        code=compile(ast.fix_missing_locations(ast.Module(body=[future,node],type_ignores=[])),str(APP),"exec")
        for mode,expected in [("reference",95000.),("standard",DEFAULT_PRESSURE_PA),("custom",97000.),("missing",pressure_from_altitude_m(300.))]:
            with self.subTest(mode=mode):
                climates=[climate("A",60),climate("B",15,2)]
                if mode!="missing":climates[0].data["atmospheric_station_pressure_pa"]=95000.
                st=MagicMock()
                st.session_state={LOCALE_STATE_KEY:"de"}
                st.columns.side_effect=lambda *a,**kw:[st,st]
                st.selectbox.side_effect=lambda label,options,**kw:{"compare_moist_chart":"Psychrometric climate zones","compare_psych_grid_pressure_mode":"reference" if mode=="missing" else mode}.get(kw.get("key"),options[0])
                st.radio.side_effect=lambda label,options,**kw:options[0]
                st.slider.return_value=90
                st.multiselect.return_value=[]
                st.checkbox.side_effect=lambda *a,**kw:kw.get("value",False)
                st.number_input.return_value=97000.
                captured=[]
                namespace={"st":st,"pd":pd,"DEFAULT_PRESSURE_PA":DEFAULT_PRESSURE_PA,"pressure_from_altitude_m":pressure_from_altitude_m,"choose_display_mode":lambda chart,display,n:display,"render_plot":lambda fig,note:captured.append((fig,note))}
                exec(code,namespace)
                self.assertNotIn("np",namespace)
                namespace["render_compare_humidity"](climates,"A","Overlay")
                self.assertEqual(len(captured),1)
                fig,note=captured[0]
                from epw_climate_analyzer.i18n.comparison import msg,number
                self.assertIn(msg("pressure_note","de",pressure=number(expected,"de",0)),note)
                self.assertTrue(any(t.type=="contour" for t in fig.data))
                self.assertTrue(any(str(t.legendgroup or "").startswith("givoni_zone_") for t in fig.data))
                validate_figure_interpretation(fig,note)

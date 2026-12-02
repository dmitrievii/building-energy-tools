from __future__ import annotations

import ast
import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
APP_PATH = TOOL_ROOT / "app.py"


class StartupDependencyContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = APP_PATH.read_text(encoding="utf-8")
        self.tree = ast.parse(self.source)

    def test_heavy_dependencies_are_not_imported_at_module_scope(self) -> None:
        imported: set[str] = set()
        for node in self.tree.body:
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)

        forbidden = {
            "folium",
            "pandas",
            "plotly.express",
            "streamlit_folium",
            "epw_climate_analyzer.aggregations",
            "epw_climate_analyzer.catalog_runtime",
            "epw_climate_analyzer.charts",
            "epw_climate_analyzer.climate_sources",
            "epw_climate_analyzer.comparison",
            "epw_climate_analyzer.decisions",
            "epw_climate_analyzer.epw_parser",
            "epw_climate_analyzer.interpretations",
            "epw_climate_analyzer.psychrometrics",
            "epw_climate_analyzer.solar",
            "epw_climate_analyzer.statistics",
        }
        self.assertFalse(forbidden & imported, sorted(forbidden & imported))
        self.assertIn("streamlit", imported)
        self.assertIn("epw_climate_analyzer.ui_contract", imported)

    def test_map_dependencies_are_loaded_only_after_upload_path_returns(self) -> None:
        functions={n.name:n for n in self.tree.body if isinstance(n,ast.FunctionDef)}
        def calls(node,name):
            return [n for n in ast.walk(node) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id==name]
        source=functions["render_climate_file_source"]
        shared=functions["render_climate_catalogue_browser"]
        comparison=functions["render_r223_epw_comparison_basket"]
        upload=[n for n in source.body if isinstance(n,ast.If) and ast.unparse(n.test)=="source_mode == 'Upload EPW'"]
        self.assertEqual(len(upload),1)
        self.assertIsInstance(upload[0].body[-1],ast.Return)
        self.assertFalse(calls(upload[0],"_ensure_map_dependencies"))
        self.assertFalse(calls(upload[0],"render_climate_catalogue_browser"))
        find=calls(source,"render_climate_catalogue_browser")
        self.assertEqual(len(find),1)
        self.assertGreater(find[0].lineno,upload[0].end_lineno)
        self.assertFalse(calls(source,"_ensure_map_dependencies"))
        gates=calls(shared,"_ensure_map_dependencies")
        maps=calls(shared,"station_catalog_persistent_map_layers")
        self.assertEqual(len(gates),1)
        self.assertEqual(len(maps),1)
        self.assertLess(gates[0].lineno,maps[0].lineno)
        opt_in=[n for n in ast.walk(comparison) if isinstance(n,ast.If) and "comparison_enable_station_browser" in ast.unparse(n.test)]
        self.assertEqual(len(opt_in),1)
        self.assertEqual(calls(comparison,"render_climate_catalogue_browser"),calls(opt_in[0],"render_climate_catalogue_browser"))
        self.assertEqual(len(calls(opt_in[0],"render_climate_catalogue_browser")),1)

    def test_startup_library_initialization_precedes_navigation(self) -> None:
        main=self.source.index("def main() -> None:")
        self.assertLess(self.source.index("stages=ensure_initialized()",main),
                        self.source.index("apply_queued_navigation(st.session_state)",main))

    def test_navigation_keeps_direct_app_caller_for_compatibility_installation(self) -> None:
        main=next(n for n in self.tree.body if isinstance(n,ast.FunctionDef) and n.name=="main")
        calls=[n for n in ast.walk(main) if isinstance(n,ast.Call) and
               isinstance(n.func,ast.Name) and n.func.id=="apply_queued_navigation"]
        self.assertEqual(len(calls),1)
        self.assertEqual(ast.unparse(calls[0]),"apply_queued_navigation(st.session_state)")

    def test_analysis_dependencies_are_loaded_before_epw_derivation(self) -> None:
        main_start = self.source.index("def main() -> None:")
        source_return = self.source.index('    if page == "Climate File Source":', main_start)
        analysis_gate = self.source.index("    _ensure_analysis_dependencies(", source_return)
        load_call = self.source.index("    epw, full_df, issues = load_epw_from_bytes(", analysis_gate)
        self.assertLess(source_return, analysis_gate)
        self.assertLess(analysis_gate, load_call)

    def test_solar_and_comparison_are_explicit_optional_dependency_layers(self) -> None:
        self.assertIn("if include_solar and not _SOLAR_DEPENDENCIES_LOADED:", self.source)
        self.assertIn("if include_comparison and not _COMPARISON_DEPENDENCIES_LOADED:", self.source)
        self.assertIn('include_comparison=(page == "Compare Climates")', self.source)

    def test_lazy_dependency_gates_resolve_and_derive_epw_at_runtime(self) -> None:
        code = textwrap.dedent(
            f"""
            import importlib.util
            from pathlib import Path
            from epw_climate_analyzer.epw_parser import EPW_COLUMNS

            app_path = Path({str(APP_PATH)!r})
            spec = importlib.util.spec_from_file_location("climate_analyzer_lazy_gate_test", app_path)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)

            module._ensure_map_dependencies()
            assert module._MAP_DEPENDENCIES_LOADED
            for name in (
                "pd", "folium", "FastMarkerCluster", "MarkerCluster", "st_folium",
                "download_station_epw", "filter_station_catalog", "load_production_station_catalog",
            ):
                assert hasattr(module, name), name

            module._ensure_analysis_dependencies(include_solar=True, include_comparison=True)
            assert module._ANALYSIS_DEPENDENCIES_LOADED
            assert module._SOLAR_DEPENDENCIES_LOADED
            assert module._COMPARISON_DEPENDENCIES_LOADED
            for name in (
                "parse_epw", "add_degree_metrics", "add_psychrometric_properties",
                "heatmap_chart", "wind_rose_chart", "add_solar_position",
                "ClimateDataset", "psychrometric_comparison_chart", "px",
            ):
                assert hasattr(module, name), name

            headers = [
                "LOCATION,Test City,Test State,AUT,TEST,123456,47.07,15.44,1.0,350.0",
                "DESIGN CONDITIONS,0",
                "TYPICAL/EXTREME PERIODS,0",
                "GROUND TEMPERATURES,0",
                "HOLIDAYS/DAYLIGHT SAVINGS,No,0,0,0",
                "COMMENTS 1,WEB-0.9 lazy dependency runtime fixture",
                "COMMENTS 2,WEB-0.9 lazy dependency runtime fixture",
                "DATA PERIODS,1,1,Data,Sunday,1/1,12/31",
            ]
            rows = []
            for index in range(24):
                values = ["0"] * len(EPW_COLUMNS)
                values[0] = "2020"
                values[1] = "1"
                values[2] = "1"
                values[3] = str(index + 1)
                values[4] = "60"
                values[5] = "?9?9?9?9E0?9?9?9*9*9*9*9*9*9*9*9*9*9*9*9*9*9*9"
                values[6] = "5.0"
                values[7] = "2.0"
                values[8] = "80"
                values[9] = "101325"
                values[13] = "100"
                values[14] = "50"
                values[15] = "50"
                values[20] = "180"
                values[21] = "2.0"
                rows.append(",".join(values))
            payload = ("\\n".join(headers + rows) + "\\n").encode("utf-8")

            epw, frame, issues = module.load_epw_from_bytes(
                "runtime-fixture.epw",
                payload,
                "Normal pressure: 101325 Pa",
                None,
                include_psychrometrics=True,
                include_solar=True,
            )
            assert epw.location.country == "AUT"
            assert len(frame) == 24
            assert "humidity_ratio_g_kg" in frame.columns
            assert len(issues) >= 0
            print("LAZY_DEPENDENCY_RUNTIME_GATE=PASS")
            """
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(TOOL_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=TOOL_ROOT,
            env=env,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + "\n" + result.stdout)
        self.assertIn("LAZY_DEPENDENCY_RUNTIME_GATE=PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()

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

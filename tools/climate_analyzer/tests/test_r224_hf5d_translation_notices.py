"""Retired translation-development notices must not reappear in public application UI."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED = {"app.partial_notice", "explorer.partial", "explorer.extended_partial",
           "humidity.partial", "temperature.degree.pilot_notice",
           "ground.pending_animation", "solar.analysis_partial"}

class RetiredTranslationNotices(unittest.TestCase):
    def test_application_does_not_render_retired_notices(self):
        tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
        keys = {node.value for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        self.assertEqual(keys & RETIRED, set())

if __name__ == "__main__":
    unittest.main()

"""F5D static inventory must distinguish candidates, not declare false closure."""
import ast
import unittest
from pathlib import Path
from scripts.r223_coverage_inventory import inspect_tree

class CoverageInventoryTests(unittest.TestCase):
    def test_candidate_classification(self):
        tree=ast.parse('''
def example():
    st.caption("EPW")
    st.caption("Source coverage")
    st.caption(f"Records: {n}")
    st.caption(tr("common.data_filters",locale=loc))
    st.write(provider_name)
    st.tabs(["Temperature","Humidity"])
    st.selectbox("Mode",choices,format_func=label,key="mode")
    localized_selectbox(st,state,"Mode",choices,key="mode")
    fig.update_layout(title="Example")
    trace.name=translated
''')
        rows,widgets,figures,messages=inspect_tree(tree,Path("/repo/app.py"),Path("/repo"))
        self.assertEqual([r["classification"] for r in rows[:6]],
            ["exact_technical_or_product_token","literal_review","dynamic_template_review","localization_adapter_candidate","computed_or_user_content_review","structured_content_review"])
        self.assertEqual({r["classification"] for r in widgets},{"formatted_native_widget_review","shared_adapter_site"})
        self.assertEqual(len(figures),2)
        self.assertEqual(messages[0]["key"],"common.data_filters")
        self.assertTrue(all(r["function"]=="example" for r in rows))

"""F-Q5 proof must follow actual imports and session locale, not matching names."""
import ast
import tempfile
import unittest
from pathlib import Path
from scripts.r223_adapter_review import verified_adapter_sites
from scripts.r223_coverage_inventory import inspect_tree

class AdapterWiring(unittest.TestCase):
    def test_scoped_bindings_and_dynamic_fields(self):
        source="""
from epw_climate_analyzer.i18n import get_locale,tr
from epw_climate_analyzer.i18n.comparison import msg
def valid(st):
    locale=get_locale(st.session_state)
    def m(key,**values):return msg(key,locale,**values)
    st.caption(tr('plain',locale=locale))
    st.info(m('ok'))
    st.caption(tr('dynamic',locale=locale,name='value'))
def shadow(st):
    locale=get_locale(st.session_state)
    def m(k):return k
    st.caption(m('ok'))
def forced(st):
    st.caption(tr('plain',locale='en'))
def ambiguous(st):
    locale=get_locale(st.session_state)
    tr=lambda key,**kwargs:key
    st.caption(tr('plain',locale=locale))
"""
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/"app.py";p.write_text(source)
            folder=root/"epw_climate_analyzer/i18n";folder.mkdir(parents=True)
            (folder/"comparison.py").write_text("from .translator import tr\ndef msg(key,locale,**values):return tr('compare.'+key,locale=locale,**values)\n")
            rows,_,_,_=inspect_tree(ast.parse(source),p,root)
            schema={"plain":{"fields":{}},"compare.ok":{"fields":{}},"dynamic":{"fields":{"name":"text"}}}
            catalogs={l:{k:l+":"+k for k in schema} for l in ("en","de","es","ru")}
            verified,remaining=verified_adapter_sites(root,{"ui_sites":rows},catalogs,schema)
            self.assertEqual({v["key"] for v in verified},{"plain","compare.ok"})
            self.assertEqual(len(verified),2)
            self.assertEqual(sum(remaining.values()),4)
            self.assertTrue(all("Static wiring only" in v["evidence"] for v in verified))

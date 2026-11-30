"""Admission must fail closed on missing evidence or stale review."""
import unittest
from scripts.r223_final_admission import evaluate,queue,digest,GROUPS

class AdmissionContract(unittest.TestCase):
    def fixture(self):
        audit={"coverage_inventory":{"ui_sites":[{"file":"app.py","line":1,"expression":"caption"}],
               "widget_sites":[],"figure_label_sites":[],"unknown_literal_message_keys":[]},
               "identical_to_english_review":{}}
        items=queue(audit)
        review={"inventory_sha256":digest(items),"decisions":{k:{"disposition":"localized_verified","evidence":"fixture"} for k in items},
                "runtime_review":{"source_sha256":"source","dynamic_messages":"fixture","direct_figure_builders":"fixture",
                   "chart_local_state":"fixture","domain_browser":"fixture","linguistic_review":"fixture"}}
        return audit,review,{k:"success" for k in GROUPS}
    def test_requires_exact_review_and_all_technical_gates(self):
        a,r,t=self.fixture()
        self.assertTrue(evaluate(a,r,t,"fixture","source")["production_admitted"])
        self.assertFalse(evaluate(a,{},t,"fixture","source")["production_admitted"])
        self.assertFalse(evaluate(a,r,t,"fixture","other")["production_admitted"])
        self.assertFalse(evaluate(a,r,{**t,"browser":"failure"},"fixture","source")["production_admitted"])
        self.assertFalse(evaluate(a,{**r,"inventory_sha256":"stale"},t,"fixture","source")["production_admitted"])
        self.assertFalse(evaluate(a,{**r,"runtime_review":{}},t,"fixture","source")["production_admitted"])
    def test_unknown_key_not_approved_as_localized(self):
        a,r,t=self.fixture()
        a["coverage_inventory"]["unknown_literal_message_keys"]=[{"key":"missing.key"}]
        r["inventory_sha256"]=digest(queue(a))
        r["decisions"]={k:{"disposition":"localized_verified","evidence":"fixture"} for k in queue(a)}
        self.assertFalse(evaluate(a,r,t,"fixture","source")["production_admitted"])

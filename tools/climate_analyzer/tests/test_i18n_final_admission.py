"""Admission must fail closed on missing evidence or stale review."""
import unittest
from scripts.r223_final_admission import evaluate,queue,digest,GROUPS,qualification_status,enforce_gate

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

    def test_static_review_matches_exact_candidate(self):
        a,r,t=self.fixture()
        site=a["coverage_inventory"]["ui_sites"][0]
        a["verified_settings_sites"]=[{"site":site,"disposition":"localized_verified","evidence":"verified fixture"}]
        result=evaluate(a,{},t,"fixture","source")
        self.assertEqual(result["reviewed"],1)
        self.assertFalse(result["production_admitted"])
        a["coverage_inventory"]["ui_sites"][0]={**site,"line":2}
        self.assertEqual(evaluate(a,{},t,"fixture","source")["reviewed"],0)

    def test_candidate_pass_does_not_imply_release_admission(self):
        a,r,t=self.fixture()
        result=evaluate(a,{},t,"fixture","source")
        candidate=qualification_status(result,"candidate")
        self.assertTrue(candidate["gate_pass"])
        self.assertTrue(candidate["candidate_qualified"])
        self.assertFalse(candidate["release_admitted"])
        self.assertFalse(result["production_admitted"])
        self.assertEqual(candidate["qualification_status"],"TECHNICALLY_QUALIFIED_REVIEW_OPEN")
        self.assertFalse(qualification_status(result)["gate_pass"])
        enforce_gate({**result,**candidate})
        with self.assertRaises(SystemExit):
            enforce_gate({**result,**qualification_status(result,"release")})

    def test_candidate_requires_technical_success_and_known_keys(self):
        a,r,t=self.fixture()
        for group in GROUPS:
            result=evaluate(a,r,{**t,group:"failure"},"fixture","source")
            self.assertFalse(qualification_status(result,"candidate")["gate_pass"])
        self.assertFalse(qualification_status({"error":"missing artifact"},"candidate")["gate_pass"])
        a["coverage_inventory"]["unknown_literal_message_keys"]=[{"key":"missing"}]
        result=evaluate(a,{},t,"fixture","source")
        self.assertFalse(qualification_status(result,"candidate")["gate_pass"])
        r["inventory_sha256"]=digest(queue(a))
        r["decisions"]={k:{"disposition":"localized_verified","evidence":"fixture"} for k in queue(a)}
        result=evaluate(a,r,t,"fixture","source")
        self.assertFalse(qualification_status(result,"candidate")["gate_pass"])

    def test_candidate_does_not_override_strict_release(self):
        a,r,t=self.fixture()
        result=evaluate(a,r,t,"fixture","source")
        self.assertTrue(qualification_status(result,"release")["gate_pass"])
        self.assertEqual(qualification_status(result,"release")["qualification_status"],"RELEASE_ADMITTED")
        stale=evaluate(a,r,t,"fixture","changed")
        self.assertTrue(qualification_status(stale,"candidate")["gate_pass"])
        self.assertFalse(qualification_status(stale,"release")["gate_pass"])
        with self.assertRaises(ValueError):
            qualification_status(result,"invalid")

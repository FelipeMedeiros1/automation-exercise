import json
import unittest
from pathlib import Path
from quality_raci import validate_raci, assess_governance
from quality_executive_report import build_report, html_report


def config():
    return json.loads((Path(__file__).resolve().parents[1] / "quality/raci.json").read_text(encoding="utf-8"))


class RaciTests(unittest.TestCase):
    def test_reference_assignments(self):
        r = validate_raci(config())
        self.assertEqual(r["roles"], ["Dev", "QA", "Gerente", "DevOps", "Stakeholders"])
        self.assertEqual(["".join(a["assignments"][k] for k in r["roles"]) for a in r["activities"]],
                         ["RACII", "RCAII", "CRIAI", "IRAIC", "RCAII", "CARII", "RCAII"])
        self.assertEqual(r["status"], "proposed")

    def test_invalid_multiple_accountable(self):
        r = config()
        r["activities"][0]["assignments"]["DevOps"] = "A"
        with self.assertRaises(ValueError):
            validate_raci(r)

    def test_invalid_no_responsible(self):
        r = config()
        r["activities"][0]["assignments"]["Dev"] = "I"
        with self.assertRaises(ValueError):
            validate_raci(r)

    def test_approval_requires_evidence(self):
        r = config()
        r["status"] = "approved"
        with self.assertRaises(ValueError):
            validate_raci(r)

    def test_report_inclusion(self):
        audit = {"head": "abc", "base": "def", "changes": [], "changed_file_count": 0,
                 "maintenance_plan": {"failure_reviews": None},
                 "risk_assessment": {"registered_risks": [], "common_risk_checks": []},
                 "metrics": {}, "warnings": []}
        report = build_report(None, audit, raci=config())
        self.assertEqual(len(report["raci"]["activities"]), 7)
        html = html_report(report)
        self.assertIn("Matriz RACI", html)
        self.assertIn("Stakeholders", html)
        self.assertIn("Planejamento de testes automatizados", html)
        self.assertIsNone(build_report(None, audit)["raci"])

    def test_routes_and_approval_concentration(self):
        r = assess_governance(config())
        self.assertEqual(r["validation_status"], "valid")
        route = r["activities"][0]
        self.assertEqual(route["execute"], ["Dev"])
        self.assertEqual(route["approve"], "QA")
        self.assertEqual(route["consult_before_decision"], ["Gerente"])
        self.assertEqual(route["inform_after_decision"], ["DevOps", "Stakeholders"])
        concentration = [s for s in r["review_signals"] if s["signal"] == "approval_concentration"]
        self.assertEqual(concentration[0]["role"], "Gerente")
        self.assertEqual(concentration[0]["approvals"], 4)
        self.assertEqual(concentration[0]["activities"], 7)

    def test_missing_executor_and_approver_reported(self):
        c = config()
        c["activities"][0]["assignments"].update({"Dev": "I", "QA": "I"})
        r = assess_governance(c)
        self.assertEqual(r["validation_status"], "invalid")
        issues = {x["issue"] for x in r["issues"]}
        self.assertTrue({"responsibility_gap_no_executor", "accountability_gap_no_approver"} <= issues)
        self.assertIsNone(r["activities"][0]["approve"])
        self.assertIsNone(r["role_counts"])

    def test_ambiguous_approval_and_multiple_r(self):
        c = config()
        c["activities"][0]["assignments"].update({"Gerente": "A", "DevOps": "R"})
        r = assess_governance(c)
        self.assertIn("ambiguous_final_approval", [x["issue"] for x in r["issues"]])
        self.assertIn("multiple_responsible_roles", [x["signal"] for x in r["review_signals"]])

    def test_absent_raci_no_assumed_routes(self):
        r = assess_governance(None)
        self.assertIsNone(r["activities"])
        self.assertEqual(r["validation_status"], "not_assessed")

    def test_genai_reference_preserves_two_missing_approvers(self):
        p = Path(__file__).resolve().parents[1] / "quality/raci-genai-reference.json"
        reference = json.loads(p.read_text(encoding="utf-8"))
        r = assess_governance(reference)
        self.assertEqual(r["validation_status"], "invalid")
        gaps = [x["activity_id"] for x in r["issues"] if x["issue"] == "accountability_gap_no_approver"]
        self.assertEqual(gaps, ["genai_script_authoring", "false_positive_analysis"])
        self.assertEqual(r["activities"][0]["approve"], "Gerente de QA")
        self.assertIsNone(r["activities"][1]["approve"])
        self.assertEqual(r["activities"][2]["execute"], ["Arquiteto de Software"])
        self.assertIsNone(r["activities"][3]["approve"])

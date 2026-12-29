import json
import unittest
from pathlib import Path
from quality_raci import validate_raci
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

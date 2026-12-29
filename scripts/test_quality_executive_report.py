import unittest
from quality_executive_report import build_report, html_report, job_summary


def run(run_id="current", environment="demo", status="failed"):
    return {"schema": "qa-run/v1", "run_id": run_id, "commit": "abc", "suite": "web",
            "environment": environment, "occurred_at": "2026-12-28T12:00:00+00:00",
            "tests": [{"id": "spec.js::<script>alert(1)</script>", "status": status}]}


def audit(failures=None, changes=None, risks=()):
    return {"head": "abc", "base": "def", "changes": changes,
            "changed_file_count": None if changes is None else len(changes),
            "maintenance_plan": {"failure_reviews": failures},
            "risk_assessment": {"registered_risks": list(risks), "common_risk_checks": []},
            "metrics": {"automatable_tests": None}, "warnings": []}


class ExecutiveReportTests(unittest.TestCase):
    def test_missing_evidence_is_not_zero(self):
        r = build_report(None, audit(), "skipped")
        self.assertIsNone(r["observed_run"])
        self.assertIsNone(r["paths_requiring_coverage_review"])
        self.assertIsNone(r["failure_reviews"])
        self.assertIn("N/A", html_report(r))
        self.assertIn("N/A", job_summary(r))

    def test_five_sections_and_safe_html(self):
        failure = {"test_id": "spec.js::<script>alert(1)</script>", "spec": "spec.js",
                   "classification": "unknown", "next_action": "Investigate"}
        r = build_report(run(), audit([failure], []), "failure")
        text = html_report(r)
        for index in range(1, 6):
            self.assertIn(f"<h2>{index}.", text)
        self.assertIn("&lt;script&gt;", text)
        self.assertNotIn("<script>", text)
        self.assertNotIn("alert(1)", job_summary(r))
        self.assertEqual(r["failure_reviews"][0]["severity"], "not_assessed")

    def test_critical_link_is_not_confirmed_severity(self):
        failure = {"test_id": "spec.js::case", "spec": "spec.js", "classification": "unknown", "next_action": "Investigate"}
        critical = {"id": "R1", "priority": "critical", "review_due": False, "score": 20,
                    "mitigation_status": "failed", "mitigation_tests": [{"spec": "spec.js", "status": "failed"}]}
        r = build_report(run(), audit([failure], [], [critical]), "failure")
        self.assertEqual(r["failure_reviews"][0]["critical_risk_links"], ["R1"])
        self.assertEqual(r["failure_reviews"][0]["severity"], "critical_risk_link_review")

    def test_compatible_history_only(self):
        r = build_report(run(), audit([], []), "failure", [run("previous", status="passed"), run("other", environment="other")])
        self.assertEqual(len(r["trends"][0]["trend"]), 2)
        self.assertEqual(len(r["trends"][0]["flaky_candidates"]), 1)
        self.assertNotIn("other", [x["run_id"] for x in r["trends"][0]["trend"]])

    def test_one_run_not_trend(self):
        r = build_report(run(status="passed"), audit([], []), "success")
        self.assertIn("tendência não calculada", html_report(r))
        self.assertIn("não representa aprovação de release", html_report(r))

    def test_duplicate_history_rejected(self):
        with self.assertRaises(ValueError):
            build_report(run(), audit([], []), "unknown", [run()])

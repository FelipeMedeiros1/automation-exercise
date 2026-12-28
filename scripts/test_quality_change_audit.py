import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quality_change_audit import audit, changes, metrics


class ChangeAuditTests(unittest.TestCase):
    def test_nul_paths_and_renames(self):
        with patch("quality_change_audit.git", side_effect=[b"", b"", b"M\0src/a b.js\0R100\0old\nname\0new\0D\0removed\0"]):
            rows = changes("abc", "def")
        self.assertEqual([x["path"] for x in rows], ["src/a b.js", "new", "removed"])
        self.assertEqual(rows[1]["previous_path"], "old\nname")

    def test_cli_real_git_diff_and_missing_run(self):
        script = Path(__file__).with_name("quality_change_audit.py").resolve()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.DEVNULL).decode().strip()
            git("init")
            git("config", "user.email", "fixture@example.invalid")
            git("config", "user.name", "Fixture")
            (root / "a.txt").write_text("before")
            git("add", ".")
            git("commit", "-m", "base")
            base = git("rev-parse", "HEAD")
            (root / "a.txt").write_text("after")
            (root / "new file.txt").write_text("new")
            git("add", ".")
            git("commit", "-m", "change")
            head = git("rev-parse", "HEAD")
            proc = subprocess.run([sys.executable, str(script), "--base", base, "--head", head,
                                   "--output", "reports"], cwd=root, capture_output=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads((root / "reports/change-audit.json").read_text())
            self.assertEqual(report["changed_file_count"], 2)
            self.assertTrue(all(x["assessment"] == "unmapped_review_required" for x in report["changes"]))
            self.assertTrue(report["warnings"])
            proc = subprocess.run([sys.executable, str(script), "--base", "0000", "--head", head,
                                   "--output", "reports"], cwd=root, capture_output=True)
            self.assertEqual(proc.returncode, 1)
            self.assertIsNone(json.loads((root / "reports/change-audit.json").read_text())["changed_file_count"])

    def test_baseline_missing(self):
        with self.assertRaises(ValueError):
            changes("0000", "abc")

    def test_all_paths_accounted_for(self):
        rows = [{"path": p, "previous_path": None, "status": "M"} for p in ("a", "b", "c")]
        mapped = {"a": ["one"], "b": ["two"]}
        run = {"tests": [{"id": "one::test", "status": "passed"}]}
        self.assertEqual([r["assessment"] for r in audit(rows, run, mapped)],
                         ["mapped_tests_passed_not_coverage_proof", "mapped_evidence_missing", "unmapped_review_required"])

    def test_failed_and_skipped(self):
        rows = [{"path": "a", "previous_path": None, "status": "M"}]
        for status, expected in [("failed", "mapped_tests_failed"), ("skipped", "mapped_tests_incomplete")]:
            self.assertEqual(audit(rows, {"tests": [{"id": "one::x", "status": status}]},
                                   {"a": ["one"]})[0]["assessment"], expected)

    def test_missing_metrics_not_zero(self):
        self.assertTrue(all(x is None for x in metrics(None, None).values()))

    def test_formulas_and_attribution(self):
        section = {"owner": "QA", "source": "fixture", "period": "example"}
        data = {"schema": "qa-metrics-evidence/v1",
                "test_inventory": {**section, "records": [{"id": "a", "automatable": True}, {"id": "b", "automatable": False}]},
                "defects": {**section, "records": [{"id": "a", "detected_by": "automation"}, {"id": "b", "detected_by": "other"}]},
                "builds": {**section, "records": [{"id": "a", "outcome": "failed_automation"}, {"id": "b", "outcome": "success"}, {"id": "c", "outcome": "failed_other"}]}}
        m = metrics(data, {"stats": {"duration": 120}})
        self.assertEqual(m["automatable_tests"]["percent"], 50)
        self.assertEqual(m["script_effectiveness"]["percent"], 50)
        self.assertEqual(m["build_failure_rate_due_to_test_automation"]["percent"], 33.33)
        self.assertEqual(m["build_success_rate"]["percent"], 33.33)
        self.assertEqual(m["suite_execution_ms"]["value"], 120)

    def test_duplicate_and_unclassified(self):
        base = {"source": "fixture", "period": "example", "owner": "QA"}
        evidence = {"schema": "qa-metrics-evidence/v1", "builds": {**base, "records": [{"id": "a", "outcome": "unknown"}]}}
        self.assertIsNone(metrics(evidence, None)["build_success_rate"])
        evidence["builds"]["records"].append({"id": "a", "outcome": "success"})
        with self.assertRaises(ValueError):
            metrics(evidence, None)


if __name__ == "__main__":
    unittest.main()

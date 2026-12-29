import json
import os
import subprocess
import tempfile
from pathlib import Path
import unittest
from quality_mock_management import demo_mock, assess_mocks, classify_response, discover_dependency_refs


class MockManagementTests(unittest.TestCase):
    def test_loopback_scenarios(self):
        evidence = demo_mock("fixture", "run")
        self.assertEqual(evidence["status"], "passed")
        self.assertEqual(len(evidence["checks"]), 4)
        self.assertTrue(all(v == "passed" for v in evidence["checks"].values()))

    def test_classifier_distinguishes_failure_modes(self):
        self.assertEqual(classify_response(503, {"status": "available"}), "dependency_unavailable")
        self.assertEqual(classify_response(200, {}), "contract_mismatch")
        self.assertEqual(classify_response(404, {}), "unexpected_status")

    def test_mock_evidence_does_not_prove_real_integration(self):
        catalog = json.loads((Path(__file__).resolve().parents[1] / "quality/mock-catalog.json").read_text())
        r = assess_mocks(catalog, demo_mock("fixture", "run"), "fixture", "run")
        self.assertFalse(r["real_integration_verified_by_mock"])
        self.assertEqual(len(r["dependencies"]), 7)
        self.assertTrue(all(x["status"] == "not_configured" for x in r["dependencies"]))

    def test_stale_or_inconsistent_evidence_rejected(self):
        evidence = demo_mock("fixture", "run")
        with self.assertRaises(ValueError):
            assess_mocks(None, evidence, "different", "run")
        evidence["checks"]["success"] = "failed"
        with self.assertRaises(ValueError):
            assess_mocks(None, evidence, "fixture", "run")

    def test_no_demo_evidence(self):
        r = assess_mocks(None, None, "fixture", "run")
        self.assertIsNone(r["isolated_mock_demo"])
        self.assertFalse(r["real_integration_verified_by_mock"])

    def test_candidates_without_mapping(self):
        catalog = json.loads((Path(__file__).resolve().parents[1] / "quality/mock-catalog.json").read_text())
        r = assess_mocks(catalog, None, "fixture", "run",
                         ["cypress/requests/accounts.js", "cypress/requests/new.js"],
                         [{"path": "cypress/requests/accounts.js", "previous_path": None}])
        self.assertEqual(r["unmapped_dependency_candidates"], ["cypress/requests/new.js"])
        self.assertEqual(r["dependencies"][0]["affected_paths"], ["cypress/requests/accounts.js"])
        db = next(d for d in r["dependencies"] if d["dependency_type"] == "database")
        self.assertEqual(db["mock_need"], "not_assessed")

    def test_git_discovery_returns_only_paths(self):
        previous = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            try:
                os.chdir(d)
                subprocess.run(["git", "init", "-q"], check=True)
                subprocess.run(["git", "config", "user.email", "fixture@example.invalid"], check=True)
                subprocess.run(["git", "config", "user.name", "Fixture"], check=True)
                Path("cypress").mkdir()
                Path("cypress/dependency.js").write_text("cy.request('/synthetic');")
                Path("cypress/other.js").write_text("const a = 1;")
                subprocess.run(["git", "add", "."], check=True)
                subprocess.run(["git", "commit", "-qm", "fixture"], check=True)
                sha = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
                self.assertEqual(discover_dependency_refs(sha), ["cypress/dependency.js"])
            finally:
                os.chdir(previous)

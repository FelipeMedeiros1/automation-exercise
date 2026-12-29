import json
import unittest
from datetime import date
from pathlib import Path
from quality_test_data import assess_test_data, validate_catalog


def catalog():
    return json.loads((Path(__file__).resolve().parents[1] / "quality/test-data-catalog.json").read_text())


class TestDataTests(unittest.TestCase):
    def test_reference_catalog(self):
        c = validate_catalog(catalog())
        self.assertEqual(len(c["datasets"]), 6)
        self.assertEqual(len({r["spec"] for d in c["datasets"] for r in d["requirements"]}), 10)
        self.assertEqual({a for d in c["datasets"] for a in d["creation_approaches"]},
                         {"constant", "fabricated", "time_sensitive", "pre_existing"})

    def test_metadata_rejects_extra_payload_fields(self):
        c = catalog()
        c["datasets"][0]["actual_password"] = "fixture"
        with self.assertRaises(ValueError):
            validate_catalog(c)

    def test_missing_creation_approach(self):
        c = catalog()
        c["datasets"][0]["creation_approaches"] = {"constant": ["name"]}
        with self.assertRaises(ValueError):
            validate_catalog(c)

    def test_missing_sources_and_unmapped_specs(self):
        report = assess_test_data(catalog(), ["cypress/e2e/new.js"], [], None)
        self.assertEqual(report["unmapped_specs"], ["cypress/e2e/new.js"])
        self.assertIn("catalog_paths_missing_from_snapshot", report["datasets"][0]["alerts"])
        self.assertEqual(report["datasets"][0]["runtime_readiness"], "not_verified")

    def test_changed_source_and_unmapped_data(self):
        changes = [{"path": "cypress/utils/user.js", "previous_path": None},
                   {"path": "cypress/fixtures/new.json", "previous_path": None}]
        report = assess_test_data(catalog(), [], changes, None)
        self.assertIn("source_or_scenario_changed", report["datasets"][0]["alerts"])
        self.assertEqual(report["unmapped_changed_data_paths"], ["cypress/fixtures/new.json"])

    def test_expiry_and_missing_snapshot(self):
        c = catalog()
        c["datasets"][0]["expires_on"] = "2026-12-01"
        report = assess_test_data(c, None, None, None, date(2026, 12, 29))
        self.assertIsNone(report["unmapped_specs"])
        self.assertIn("declared_expiry_reached", report["datasets"][0]["alerts"])
        self.assertIn("snapshot_unavailable", report["datasets"][0]["alerts"])

    def test_path_traversal_rejected(self):
        c = catalog()
        c["datasets"][0]["source_paths"] = ["../secrets"]
        with self.assertRaises(ValueError):
            validate_catalog(c)

    def test_concurrency_candidate_pairs_not_observed_collisions(self):
        c = catalog()
        report = assess_test_data(c, [], [], None)
        r = report["datasets"][0]["concurrency_review"]
        self.assertEqual(len(r["candidate_spec_pairs"]), 15)
        self.assertFalse(r["runtime_parallelism_verified"])
        self.assertEqual(r["checks"][0]["status"], "not_assessed")
        self.assertIn("concurrency_risk_review_required", report["datasets"][0]["alerts"])

    def test_one_time_and_temporary_require_review(self):
        c = catalog()
        c["datasets"][0]["concurrency"]["reuse"] = "one_time"
        r = assess_test_data(c, [], [], None)["datasets"][0]["concurrency_review"]
        self.assertEqual([x["status"] for x in r["checks"]], ["review_required"] * 3)

    def test_declared_reusable_does_not_clear_assertion_risk(self):
        r = assess_test_data(catalog(), [], [], None)["datasets"][4]["concurrency_review"]
        self.assertEqual(r["checks"][0]["status"], "declared_control_review")
        self.assertEqual(r["checks"][2]["status"], "review_required")

    def test_old_catalog_without_concurrency_is_not_assessed(self):
        c = catalog()
        del c["datasets"][0]["concurrency"]
        r = assess_test_data(c, [], [], None)["datasets"][0]["concurrency_review"]
        self.assertFalse(r["metadata_available"])
        self.assertTrue(all(x["status"] == "not_assessed" for x in r["checks"]))

    def test_invalid_concurrency_declaration(self):
        c = catalog()
        c["datasets"][0]["concurrency"]["assertion_dependency"] = "false"
        with self.assertRaises(ValueError):
            validate_catalog(c)

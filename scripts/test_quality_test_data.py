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

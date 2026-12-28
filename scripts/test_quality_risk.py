import unittest
from datetime import date
from quality_risk import assess_risks, level, validate_register


def risk(**overrides):
    return {"id": "R1", "description": "fixture", "owner": "QA", "category": "software",
            "scope": "paths", "paths": ["old.js"], "impact": 5, "probability": 4,
            "reviewed_on": "2026-12-01", "mitigation_specs": ["test.js"], **overrides}


def register(*rows):
    return {"schema": "qa-risk-register/v1", "risks": list(rows)}


class RiskTests(unittest.TestCase):
    def test_thresholds_and_unknown(self):
        self.assertEqual(level(5, 4), (20, "critical"))
        self.assertEqual(level(5, 3), (15, "high"))
        self.assertEqual(level(3, 2), (6, "medium"))
        self.assertEqual(level(1, 5), (5, "low"))
        self.assertEqual(level(None, 5), (None, "unassessed"))

    def test_renamed_path_and_mitigation(self):
        result = assess_risks([{"path": "new.js", "previous_path": "old.js",
                                "assessment": "mapped_tests_passed_not_coverage_proof"}],
                              {"tests": [{"id": "test.js::test", "status": "passed"}]},
                              register(risk()), date(2026, 12, 28))
        row = result["registered_risks"][0]
        self.assertEqual(row["matched_changed_paths"], ["new.js"])
        self.assertEqual(row["mitigation_status"], "observed_pass_not_resolution")
        self.assertEqual(result["review_signals"], [])

    def test_missing_mapping_and_evidence(self):
        result = assess_risks([{"path": ".github/workflows/test.yml", "previous_path": None,
                                "assessment": "unmapped_review_required"}], None, None)
        self.assertFalse(result["risk_register_available"])
        self.assertEqual(len(result["review_signals"]), 4)
        self.assertEqual(result["registered_risks"], [])

    def test_no_baseline_and_review_due(self):
        result = assess_risks(None, None, register(risk()), date(2027, 1, 1))
        self.assertIsNone(result["registered_risks"][0]["matched_changed_paths"])
        self.assertTrue(result["registered_risks"][0]["review_due"])
        self.assertEqual(result["registered_risks"][0]["mitigation_status"], "evidence_incomplete")

    def test_unassessed_and_failed(self):
        result = assess_risks([], {"tests": [{"id": "test.js::a", "status": "failed"}]},
                              register(risk(), risk(id="R2", impact=None)), date(2026, 12, 28))
        self.assertEqual(result["registered_risks"][0]["id"], "R2")
        self.assertIsNone(result["registered_risks"][0]["score"])
        self.assertEqual(result["registered_risks"][0]["mitigation_status"], "failed")

    def test_invalid_register(self):
        for row in (risk(impact=True), risk(probability=6), risk(scope="global"), risk(category="other")):
            with self.assertRaises(ValueError):
                validate_register(register(row))
        with self.assertRaises(ValueError):
            validate_register(register(risk(), risk()))

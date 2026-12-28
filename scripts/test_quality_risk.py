import unittest
from datetime import date
from quality_risk import assess_risks, common_risk_checks, level, validate_register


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

    def test_common_risk_catalogue_is_always_present(self):
        result = common_risk_checks([], {"tests": []})
        self.assertEqual(len(result), 5)
        self.assertTrue(all(x["score"] is None for x in result))
        self.assertEqual(result[0]["status"], "not_assessed")

    def test_common_risk_signals_are_not_root_cause(self):
        paths = ["cypress/e2e/a.js", "package-lock.json", ".github/workflows/cypress.yml"]
        changes = [{"path": path, "previous_path": None, "assessment": "unmapped_review_required"} for path in paths]
        result = {x["id"]: x for x in common_risk_checks(changes, {"tests": [{"status": "passed"}]})}
        self.assertTrue(all(x["status"] == "review_required" for x in result.values()))
        self.assertIn("all_observed_tests_passed_not_coverage_proof", result["FALSE_SENSE_OF_SECURITY"]["observed_signals"])
        self.assertIn("dependency_or_fixture_configuration_changed", result["EXTERNAL_DEPENDENCY_MANAGEMENT"]["observed_signals"])
        self.assertNotIn("failed_test_cases_observed", result["TEST_SCRIPT_QUALITY"]["observed_signals"])

    def test_failed_test_does_not_attribute_dependency_or_infra(self):
        checks = {x["id"]: x for x in common_risk_checks([], {"tests": [{"status": "failed"}]})}
        self.assertEqual(checks["EXTERNAL_DEPENDENCY_MANAGEMENT"]["status"], "not_assessed")
        self.assertEqual(checks["TEST_EXECUTION_INFRASTRUCTURE"]["status"], "not_assessed")
        self.assertIn("failed_test_cases_observed", checks["TEST_SCRIPT_QUALITY"]["observed_signals"])

    def test_missing_baseline_and_execution_are_not_clean(self):
        checks = {x["id"]: x for x in common_risk_checks(None, None)}
        self.assertIsNone(checks["TEST_MAINTENANCE_OVERHEAD"]["changed_paths"])
        self.assertIn("comparison_unavailable", checks["FALSE_SENSE_OF_SECURITY"]["observed_signals"])
        self.assertIn("test_evidence_unavailable", checks["TEST_EXECUTION_INFRASTRUCTURE"]["observed_signals"])

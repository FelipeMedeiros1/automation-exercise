import json
import unittest
from quality_data_driven_mock import DEFAULT_CONTRACT, demo, assess, provider_response, validate_contract


def contract():
    return json.loads(DEFAULT_CONTRACT.read_text())


class DataDrivenMockTests(unittest.TestCase):
    def test_real_loopback_data_variations(self):
        r = demo("fixture", "run", contract())
        self.assertEqual(r["status"], "passed")
        self.assertEqual(r["results"]["vip"]["synthetic_response"]["service"], "priority")
        self.assertEqual(r["results"]["standard"]["synthetic_response"]["service"], "standard")
        self.assertEqual(r["results"]["unsupported"]["http_status"], 400)
        self.assertEqual(r["results"]["missing"]["http_status"], 400)

    def test_unexpected_input_rejected(self):
        self.assertEqual(provider_response({"segment": "vip", "extra": "unapproved"}), (400, {"error": "invalid_segment"}))

    def test_contract_drift_observed_against_synthetic_provider(self):
        c = contract()
        c["scenarios"]["vip"]["expected_response"] = {"tier": "standard", "service": "standard"}
        r = demo("fixture", "run", c)
        self.assertEqual(r["status"], "failed")
        self.assertIn("response_contract_mismatch", r["results"]["vip"]["differences"])

    def test_stale_contract_evidence_rejected(self):
        c = contract()
        r = demo("fixture", "run", c)
        c["version"] = "2.0.0"
        with self.assertRaises(ValueError):
            assess(c, r, None, [], "fixture", "run")

    def test_source_change_is_review_not_verified_drift(self):
        mock = {"dependencies": [{"id": "api", "affected_paths": ["cypress/requests/accounts.js"]}],
                "unmapped_dependency_candidates": []}
        r = assess(contract(), None, mock, [{"path": "quality/mock-contracts.json", "previous_path": None}], "fixture", "run")
        self.assertEqual(r["dependency_reviews"][0]["status"], "review_required")
        self.assertFalse(r["dependency_reviews"][0]["real_contract_verified"])
        self.assertEqual(r["fixture_changes"], ["quality/mock-contracts.json"])
        self.assertIsNone(r["synthetic_contract_evidence"])

    def test_no_real_provider_claim(self):
        c = contract()
        r = assess(c, demo("fixture", "run", c), None, [], "fixture", "run")
        self.assertEqual(r["real_provider_contract"], "not_verified")
        self.assertFalse(r["synthetic_contract_evidence"]["real_provider_verified"])

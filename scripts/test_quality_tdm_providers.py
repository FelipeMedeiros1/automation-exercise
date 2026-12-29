import json
import unittest
from pathlib import Path
from quality_tdm_providers import assess_providers, validate_registry, CRITERIA


def config():
    return json.loads((Path(__file__).resolve().parents[1] / "quality/test-data-providers.json").read_text())


class ProviderTests(unittest.TestCase):
    def test_five_candidates_not_assessed(self):
        r = assess_providers(config())
        self.assertEqual(len(r["providers"]), 5)
        self.assertTrue(all(p["review_pending"] for p in r["providers"]))
        self.assertTrue(all(len(p["criteria"]) == len(CRITERIA) for p in r["providers"]))
        self.assertTrue(all(v["status"] == "not_assessed" for p in r["providers"] for v in p["criteria"].values()))

    def test_evaluation_requires_attribution(self):
        c = config()
        c["providers"][0]["evaluations"] = {"masking_privacy": {"status": "observed_support", "source_ref": "", "reviewer": "QA"}}
        with self.assertRaises(ValueError):
            validate_registry(c)

    def test_approval_not_activation(self):
        c = config()
        c["providers"][0].update(review_status="approved_for_evaluation", approval_ref="approved POC fixture")
        r = assess_providers(c)["providers"][0]
        self.assertEqual(r["integration_status"], "not_configured_or_verified")

    def test_reject_no_approval_ref(self):
        c = config()
        c["providers"][0]["review_status"] = "approved_for_evaluation"
        with self.assertRaises(ValueError):
            validate_registry(c)

    def test_native_demo_without_external_claim(self):
        r = assess_providers(None, {"isolated_demo": {"status": "passed"}}, {"catalog_available": True})
        self.assertEqual(r["native_reference"]["isolated_restore_demo"], "passed")
        self.assertEqual(r["native_reference"]["masking"], "not_implemented")
        self.assertEqual(r["native_reference"]["external_provisioning"], "not_implemented")

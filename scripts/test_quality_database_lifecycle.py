import json
from pathlib import Path
import unittest
from quality_database_lifecycle import demo_restore, assess_lifecycle, STEPS


class DatabaseLifecycleTests(unittest.TestCase):
    def test_disposable_restore(self):
        result = demo_restore("fixture", "run1")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(set(result["checks"]), set(STEPS))
        self.assertTrue(all(v == "passed" for v in result["checks"].values()))

    def test_isolated_demo_never_proves_application_restore(self):
        policy = json.loads((Path(__file__).resolve().parents[1] / "quality/database-lifecycle.json").read_text())
        result = assess_lifecycle(policy, demo_restore("fixture", "run1"), "fixture", "run1")
        self.assertFalse(result["application_restoration_verified"])
        self.assertEqual(result["isolated_demo"]["status"], "passed")
        self.assertEqual(result["application_database"], "no_direct_database_access")

    def test_wrong_run_is_rejected(self):
        with self.assertRaises(ValueError):
            assess_lifecycle(None, demo_restore("fixture", "run1"), "fixture", "run2")

    def test_no_evidence_never_passes(self):
        result = assess_lifecycle(None, None, "fixture", "run1")
        self.assertIsNone(result["isolated_demo"])
        self.assertFalse(result["application_restoration_verified"])

    def test_false_pass_rejected(self):
        demo = demo_restore("fixture", "run1")
        demo["checks"]["initial_backup"] = "failed"
        with self.assertRaises(ValueError):
            assess_lifecycle(None, demo, "fixture", "run1")

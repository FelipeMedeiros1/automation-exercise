import unittest
from quality_maintenance import maintenance_plan


def row(path, status="M", specs=(), old=None):
    return {"path": path, "previous_path": old, "status": status,
            "candidate_specs": list(specs), "assessment": "unmapped_review_required"}


def run():
    return {"run_id": "r1", "commit": "abc", "suite": "fixture", "environment": "demo",
            "tests": [{"id": "spec.js::failed case", "status": "failed"},
                      {"id": "other.js::passing case", "status": "passed"}]}


class MaintenanceTests(unittest.TestCase):
    def test_all_paths_and_actions(self):
        result = maintenance_plan([row("cypress/e2e/a.js", "A"), row("old.js", "D"),
                                   row("new.js", "R100", ["spec.js"], "old2.js"),
                                   row("cypress/e2e/deleted.js", "D")], run())
        self.assertEqual([x["recommendation"] for x in result["file_reviews"]],
                         ["review_new_test", "review_obsolete_or_replacement_tests", "review_mapped_test_updates",
                          "review_removed_test_coverage"])
        self.assertTrue(all(x["change_approval"] == "pending_human_review" for x in result["file_reviews"]))
        self.assertEqual(result["failure_reviews"][0]["candidate_changed_paths"], ["new.js"])
        self.assertEqual(result["failure_reviews"][0]["classification"], "unknown")

    def test_unmapped_failure_included(self):
        result = maintenance_plan([], run())
        self.assertEqual(len(result["failure_reviews"]), 1)
        self.assertEqual(result["failure_reviews"][0]["candidate_changed_paths"], [])

    def test_missing_comparison_and_run(self):
        result = maintenance_plan(None, None)
        self.assertIsNone(result["file_reviews"])
        self.assertIsNone(result["failure_reviews"])

    def test_reviewed_classification(self):
        execution = run()
        triage = {"schema": "qa-failure-triage/v1", **{k: execution[k] for k in ("run_id", "commit", "suite", "environment")},
                  "records": [{"test_id": "spec.js::failed case", "classification": "approved_behavior_change",
                               "reviewer": "fixture owner", "evidence_ref": "approved requirement reference"}]}
        item = maintenance_plan([], execution, triage)["failure_reviews"][0]
        self.assertEqual(item["classification_source"], "reviewer_supplied")
        self.assertIn("only after review", item["next_action"])
        triage["run_id"] = "stale"
        with self.assertRaises(ValueError):
            maintenance_plan([], execution, triage)

    def test_unapproved_failure_is_not_evolution(self):
        item = maintenance_plan([], run())["failure_reviews"][0]
        self.assertIn("do not change expected results", item["next_action"])

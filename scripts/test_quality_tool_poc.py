import json
import unittest
from pathlib import Path
from quality_tool_poc import assess_poc, CRITERIA


def config():
    return json.loads((Path(__file__).resolve().parents[1] / "quality/tool-poc.json").read_text())


class ToolPocTests(unittest.TestCase):
    def test_initial_candidates_are_not_assessed(self):
        r = assess_poc(config())
        self.assertEqual(len(r["candidates"]), 2)
        self.assertEqual(r["recommendation"], "human_decision_required")
        self.assertTrue(all(d["review_pending"] for d in r["candidates"]))
        self.assertTrue(all(len(d["criteria"]) == len(CRITERIA) for d in r["candidates"]))

    def test_evaluation_requires_execution_evidence(self):
        c = config()
        c["candidates"][0]["evaluations"]["application_fit"] = {"status": "met", "source_ref": "", "reviewer": "QA", "execution_id": "fixture"}
        with self.assertRaises(ValueError):
            assess_poc(c)

    def test_attributed_review_is_not_tool_selection(self):
        c = config()
        c["candidates"][0]["evaluations"]["application_fit"] = {"status": "met", "source_ref": "fixture", "reviewer": "QA", "execution_id": "fixture"}
        r = assess_poc(c)
        self.assertEqual(r["candidates"][0]["criteria"]["application_fit"]["status"], "met")
        self.assertEqual(r["recommendation"], "human_decision_required")

    def test_invalid_protocol(self):
        c = config()
        del c["protocol"]["scenario"]
        with self.assertRaises(ValueError):
            assess_poc(c)

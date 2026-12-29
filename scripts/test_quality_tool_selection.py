import unittest
from quality_tool_selection import recommend, recomendar_ferramenta_qa


def context(**kwargs):
    return {"context_id": "fixture", "application_type": "web", "test_scope": "e2e",
            "why": "compare", "goal": "reliable coverage", "success_criteria": "equivalent cases",
            "prerequisites": "approved data", "weights": {"application_fit": 2, "team_experience": 1},
            "mandatory": ["application_fit"], "existing_tool": None, **kwargs}


def record(state, ctx="fixture"):
    return {"status": state, "context_id": ctx, "source_ref": "fixture evidence", "reviewer": "QA", "execution_id": "run"}


def tool(id, fit=None, team=None):
    e = {}
    if fit is not None:
        e["application_fit"] = record(fit)
    if team is not None:
        e["team_experience"] = record(team)
    return {"id": id, "name": id, "evaluations": e}


class SelectionTests(unittest.TestCase):
    def test_context_changes_recommendation(self):
        a = dict(tool("a", "met", "not_met"))
        b = dict(tool("b", "not_met", "met"))
        self.assertEqual(recommend(context(), [a,b])["recommended_candidate_ids"], ["a"])
        self.assertEqual(recommend(context(mandatory=[], weights={"application_fit":1,"team_experience":3}), [a,b])["recommended_candidate_ids"], ["b"])

    def test_missing_evidence_never_ranked_as_zero(self):
        r = recommend(context(existing_tool="a"), [tool("a"), tool("b")])
        self.assertEqual(r["decision"], "retain_existing_provisionally_pending_poc")
        self.assertIsNone(r["candidates"][0]["policy_score_percent"])

    def test_mandatory_failure_never_preferred(self):
        r = recommend(context(existing_tool="a"), [tool("a", "not_met", "met"),tool("b")])
        self.assertEqual(r["decision"], "poc_required_no_evidenced_winner")
        self.assertEqual(r["candidates"][0]["mandatory_failures"], ["application_fit"])

    def test_out_of_context_evidence_not_used(self):
        a = tool("a","met","met")
        a["evaluations"]["application_fit"]["context_id"] = "other"
        r = recommend(context(), [a])
        self.assertEqual(r["candidates"][0]["missing_criteria"], ["application_fit"])

    def test_tie_no_arbitrary_winner(self):
        r = recommend(context(), [tool("a","met","met"),tool("b","met","met")])
        self.assertEqual(r["decision"], "tie_requires_human_tradeoff")

    def test_missing_context_requests_information(self):
        self.assertEqual(recomendar_ferramenta_qa("{}", "[]")["status"], "invalid_or_missing_context")

    def test_lifecycle_has_seven_planned_stages_and_no_invented_dates(self):
        r = recommend(context(), [tool("a")])["poc_lifecycle"]
        self.assertEqual(len(r["stages"]), 7)
        self.assertTrue(all(s["status"] == "planned" and s["due_on"] is None for s in r["stages"]))
        self.assertEqual(r["tests_to_plan"][0]["criteria"], ["application_fit", "team_experience"])

    def test_completed_stage_requires_evidence(self):
        with self.assertRaises(ValueError):
            recommend(context(poc_progress={"define_idea": {"status": "completed"}}), [tool("a")])

    def test_reviewed_progress_is_not_auto_completed(self):
        r = recommend(context(poc_progress={"define_success": {"status": "completed", "owner": "QA", "reviewer": "Lead", "evidence_ref": "approved plan"}}), [tool("a")])["poc_lifecycle"]
        self.assertEqual(r["stages"][0]["status"], "planned")
        self.assertIn("earlier_stage_not_completed_review_sequence", r["stages"][1]["alerts"])

    def test_confirmed_resource_requires_owner(self):
        with self.assertRaises(ValueError):
            recommend(context(poc_resources=[{"resource": "test env", "availability": "confirmed", "owner": None}]), [tool("a")])

    def test_invalid_schedule_date(self):
        with self.assertRaises(ValueError):
            recommend(context(poc_progress={"create_schedule": {"due_on": "tomorrow"}}), [tool("a")])

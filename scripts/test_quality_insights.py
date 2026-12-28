import unittest
from quality_insights import analyze_runs, analisar_execucoes_qa

def run(id, status, commit="a", suite="checkout", env="sandbox", time="2026-01-01T10:00:00Z"):
    return {"schema":"qa-run/v1","run_id":id,"commit":commit,"suite":suite,
            "environment":env,"occurred_at":time,"tests":[{"id":"test::login","status":status}]}

class MetricsTest(unittest.TestCase):
    def test_flaky_same_commit_and_scope(self):
        result = analyze_runs([run("2","failed",time="2026-01-02T10:00:00Z"), run("1","passed")])
        group = result["groups"][0]
        self.assertEqual([r["run_id"] for r in group["trend"]], ["1","2"])
        self.assertEqual(group["flaky_candidates"][0]["passed_run_ids"], ["1"])
        self.assertEqual(group["flaky_candidates"][0]["failed_run_ids"], ["2"])

    def test_not_flaky_across_commit_or_environment(self):
        result = analyze_runs([run("1","passed"),run("2","failed",commit="b"),
                               run("3","failed",env="other"),run("4","failed",suite="api")])
        self.assertTrue(all(not g["flaky_candidates"] for g in result["groups"]))

    def test_denominator_and_missing_case(self):
        a=run("1","passed")
        a["tests"] += [{"id":"fail","status":"failed"},{"id":"skip","status":"skipped"},
                       {"id":"unknown","status":"unknown"}]
        b=run("2","skipped"); b["tests"]=[]
        trend=analyze_runs([a,b])["groups"][0]["trend"]
        self.assertEqual(trend[0]["total_observed"],4)
        self.assertEqual(trend[0]["pass_rate_percent"],50.0)
        self.assertEqual(trend[0]["pass_rate_denominator"],2)
        self.assertIsNone(trend[1]["pass_rate_percent"])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError): analyze_runs([run("1","passed"),run("1","failed")])
        a=run("1","passed"); a["tests"].append(a["tests"][0])
        with self.assertRaises(ValueError): analyze_runs([a])
        self.assertIn("error",analisar_execucoes_qa("not json"))
        with self.assertRaises(ValueError): analyze_runs([run("1","maybe")])
        with self.assertRaises(ValueError): analyze_runs([run("1","passed",time="2026-01-01")])

if __name__ == "__main__": unittest.main()

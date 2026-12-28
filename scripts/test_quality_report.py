import unittest
from quality_report import make_run, html_report, state_of
from quality_insights import analyze_runs

class ReporterTest(unittest.TestCase):
    def test_mochawesome_nested_suites_and_counts(self):
        fixture = {"results":[{"file":"/home/runner/work/r/cypress/e2e/login.js",
          "suites":[{"title":"login","tests":[{"fullTitle":"login <test>","state":"passed"},
          {"fullTitle":"login failure","state":"failed"},{"fullTitle":"login pending","pending":True},
          {"fullTitle":"login unknown"}]}]}]}
        run=make_run(fixture,"1","sha","checkout","sandbox","2026-01-01T00:00:00Z")
        self.assertEqual(run["tests"][0]["id"],"cypress/e2e/login.js::login <test>")
        insights=analyze_runs([run]);summary=insights["groups"][0]["trend"][0]
        self.assertEqual((summary["total_observed"],summary["passed"],summary["failed"],summary["skipped"],summary["unknown"]), (4,1,1,1,1))
        self.assertEqual(summary["pass_rate_percent"],50.0)
        self.assertIn("50.00%",html_report(insights))
        self.assertNotIn("<test>",html_report(insights))

    def test_report_without_results_is_rejected(self):
        with self.assertRaises(ValueError):
            make_run({"stats":{"passes":5}}, "1","sha","checkout","sandbox","2026-01-01T00:00:00Z")

    def test_conflicting_flags_are_unknown(self):
        self.assertEqual(state_of({"state":"passed","fail":True}),"unknown")

    def test_empty_run_shows_na(self):
        run=make_run({"results":[]},"1","sha","checkout","sandbox","2026-01-01T00:00:00Z")
        self.assertIn("N/A",html_report(analyze_runs([run])))

if __name__ == "__main__": unittest.main()

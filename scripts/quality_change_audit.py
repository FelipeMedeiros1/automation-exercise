"""Audit every path in a Git comparison; never equate a changed test with coverage."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from quality_risk import assess_risks
from quality_maintenance import maintenance_plan
from quality_insights import validate_run
from quality_executive_report import build_report, html_report, job_summary
from quality_raci import validate_raci, assess_governance
from quality_test_data import assess_test_data
from quality_database_lifecycle import assess_lifecycle
from quality_tdm_providers import assess_providers
from quality_mock_management import assess_mocks, discover_dependency_refs
from quality_data_driven_mock import assess as assess_mock_drift
from quality_tool_poc import assess_poc


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.PIPE)


def changes(base, head):
    # Explicit snapshots only: no silent fallback to HEAD~1 for a multi-commit push.
    if not base or not head or set(base) == {"0"}:
        raise ValueError("comparison baseline unavailable")
    for revision in (base, head):
        if not revision.isalnum():
            raise ValueError("expected commit SHAs")
    git("cat-file", "-e", base + "^{commit}")
    git("cat-file", "-e", head + "^{commit}")
    raw = git("diff", "--name-status", "-z", "--find-renames", "--find-copies", base, head, "--")
    fields = raw.decode("utf-8", errors="surrogateescape").split("\0")
    items = []
    i = 0
    while i < len(fields) - 1:
        status, path = fields[i:i+2]
        i += 2
        if status.startswith(("R", "C")):
            old_path, path = path, fields[i]
            i += 1
        else:
            old_path = None
        items.append({"status": status, "path": path, "previous_path": old_path})
    return items


def audit(items, run, mapping):
    # Match exact file paths only. A human-maintained mapping is a declaration,
    # not proof of assertion completeness or line coverage.
    observed = {}
    for case in (run or {}).get("tests", []):
        spec = case["id"].split("::", 1)[0]
        observed.setdefault(spec, []).append(case["status"])
    result = []
    for item in items:
        paths = [item["path"], item["previous_path"]]
        specs = sorted({spec for path in paths if path for spec in mapping.get(path, [])}
                       | {path for path in paths if path and (path in observed or (path.startswith("cypress/e2e/") and path.endswith(".js")))})
        if not specs:
            verdict = "unmapped_review_required"
        elif not all(s in observed for s in specs):
            verdict = "mapped_evidence_missing"
        elif any("failed" in observed[s] for s in specs):
            verdict = "mapped_tests_failed"
        elif not all(all(state == "passed" for state in observed[s]) for s in specs):
            verdict = "mapped_tests_incomplete"
        else:
            verdict = "mapped_tests_passed_not_coverage_proof"
        result.append({**item, "candidate_specs": specs, "assessment": verdict})
    return result


def rate(numerator, denominator, source):
    return {"numerator": numerator, "denominator": denominator,
            "percent": round(100 * numerator / denominator, 2) if denominator else None,
            "source": source}


def metrics(evidence, report):
    """Use only explicit period-scoped, attributable source records; unknown is null."""
    out = {name: None for name in ("automatable_tests", "script_effectiveness",
                                  "build_failure_rate_due_to_test_automation",
                                  "build_success_rate", "suite_execution_ms")}
    if report is not None:
        duration = report.get("stats", {}).get("duration")
        if type(duration) in (int, float) and 0 <= duration < float("inf"):
            out["suite_execution_ms"] = {"value": duration, "source": "Mochawesome stats.duration",
                                         "scope": "reported suite duration; may be partial, not ROI"}
    if not evidence:
        return out
    if evidence.get("schema") != "qa-metrics-evidence/v1":
        raise ValueError("unsupported metrics evidence schema")
    for key, field, accepted, metric, positive in (
        ("test_inventory", "automatable", {True, False}, "automatable_tests", True),
        ("defects", "detected_by", {"automation", "other"}, "script_effectiveness", "automation"),
        ("builds", "outcome", {"success", "failed_automation", "failed_other"},
         "build_failure_rate_due_to_test_automation", "failed_automation"),
    ):
        section = evidence.get(key)
        if section is None:
            continue
        source = {k: section.get(k) for k in ("source", "period", "owner")}
        if not all(isinstance(v, str) and v.strip() for v in source.values()):
            raise ValueError(f"{key} requires source, period and owner")
        records = section.get("records")
        if not isinstance(records, list):
            raise ValueError(f"{key} requires a records list")
        ids = [r.get("id") for r in records]
        if any(not isinstance(i, str) or not i.strip() for i in ids) or len(ids) != len(set(ids)):
            raise ValueError(f"{key} requires unique nonempty IDs")
        values = [r.get(field) for r in records]
        if key == "test_inventory":
            valid = all(type(v) is bool for v in values)
        else:
            valid = all(isinstance(v, str) and v in accepted for v in values)
        if not valid:
            # Partial/unknown attribution cannot be treated as zero.
            continue
        out[metric] = rate(sum(v == positive for v in values), len(values), source)
        if key == "builds":
            out["build_success_rate"] = rate(values.count("success"), len(values), source)
    return out


def read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="")
    parser.add_argument("--head", required=True)
    parser.add_argument("--run", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--mapping", type=Path)
    parser.add_argument("--metrics-evidence", type=Path)
    parser.add_argument("--risk-register", type=Path)
    parser.add_argument("--raci", type=Path)
    parser.add_argument("--genai-raci-reference", type=Path)
    parser.add_argument("--test-data-catalog", type=Path)
    parser.add_argument("--database-lifecycle", type=Path)
    parser.add_argument("--tdm-providers", type=Path)
    parser.add_argument("--mock-catalog", type=Path)
    parser.add_argument("--mock-demo", type=Path)
    parser.add_argument("--data-mock-contract", type=Path)
    parser.add_argument("--data-mock-demo", type=Path)
    parser.add_argument("--tool-poc", type=Path)
    parser.add_argument("--db-restore-demo", type=Path)
    parser.add_argument("--execution-id")
    parser.add_argument("--failure-triage", type=Path)
    parser.add_argument("--suite-outcome", choices=("success", "failure", "cancelled", "skipped", "unknown"), default="unknown")
    parser.add_argument("--history", nargs="*", type=Path, default=[])
    parser.add_argument("--job-summary", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    errors = []
    try:
        items = changes(args.base, args.head)
    except (ValueError, subprocess.CalledProcessError):
        items = None
        errors.append("Git comparison unavailable; no claim of unchanged files or coverage.")
    def safe_read(path, label):
        try:
            value = read(path)
            if value is not None and not isinstance(value, dict):
                raise ValueError("expected JSON object")
            return value
        except (OSError, ValueError):
            errors.append(f"{label}: invalid or unreadable evidence")
            return None
    run = safe_read(args.run, "test run")
    if run is None or run.get("commit") != args.head:
        errors.append("No matching test run for this commit.")
        run = None
    if run is not None:
        try:
            validate_run(run)
        except (ValueError, TypeError):
            errors.append("Invalid qa-run/v1 evidence; no test outcomes used.")
            run = None
    report = safe_read(args.report, "Mochawesome")
    mapping = safe_read(args.mapping, "mapping") or {}
    if any(not isinstance(v, list) or not all(isinstance(s, str) for s in v) for v in mapping.values()):
        errors.append("Invalid mapping, no mapping used.")
        mapping = {}
    try:
        assessed = audit(items, run, mapping) if items is not None else None
    except (KeyError, TypeError, AttributeError):
        errors.append("Invalid run data; no execution evidence used.")
        run = None
        assessed = audit(items, None, mapping) if items is not None else None
    try:
        measured = metrics(safe_read(args.metrics_evidence, "metrics"), report if run else None)
    except (ValueError, TypeError, AttributeError, KeyError):
        errors.append("Metrics evidence invalid; percentages unavailable.")
        measured = metrics(None, report if run else None)
    try:
        risk_assessment = assess_risks(assessed, run, safe_read(args.risk_register, "risk register"))
    except (ValueError, KeyError, TypeError, AttributeError):
        errors.append("Risk register or execution evidence invalid; risk assessment requires review.")
        risk_assessment = assess_risks(assessed, None, None)
    try:
        maintenance = maintenance_plan(assessed, run, safe_read(args.failure_triage, "failure triage"))
    except (ValueError, KeyError, TypeError, AttributeError):
        errors.append("Failure triage invalid or stale; failures remain unassessed.")
        maintenance = maintenance_plan(assessed, run)
    try:
        if not args.head.isalnum():
            raise ValueError("expected commit SHA")
        tracked = git("ls-tree", "-r", "--name-only", "-z", args.head, "--").decode("utf-8", errors="surrogateescape").split("\0")
        tracked = [path for path in tracked if path]
    except (subprocess.CalledProcessError, ValueError):
        tracked = None
        errors.append("Test-data snapshot unavailable.")
    try:
        test_data = assess_test_data(safe_read(args.test_data_catalog, "test data catalog"), tracked, assessed, run)
    except (ValueError, TypeError, KeyError, AttributeError):
        errors.append("Test-data catalog invalid; data requirements require review.")
        test_data = assess_test_data(None, tracked, assessed, run)
    policy = safe_read(args.database_lifecycle, "database lifecycle")
    try:
        db_lifecycle = assess_lifecycle(policy, safe_read(args.db_restore_demo, "isolated restore demo"),
                                        args.head, args.execution_id or (run.get("run_id") if run else None))
    except (ValueError, TypeError, KeyError):
        errors.append("Database lifecycle policy or isolated demo evidence invalid or stale.")
        db_lifecycle = assess_lifecycle(None, None, args.head, None)
    try:
        providers = assess_providers(safe_read(args.tdm_providers, "TDM providers"), db_lifecycle, test_data)
    except (ValueError, TypeError, KeyError):
        errors.append("TDM provider registry invalid; no provider evaluation assumed.")
        providers = assess_providers(None, db_lifecycle, test_data)
    try:
        mocks = assess_mocks(safe_read(args.mock_catalog, "mock catalog"), safe_read(args.mock_demo, "mock demo"),
                             args.head, args.execution_id or (run.get("run_id") if run else None),
                             discover_dependency_refs(args.head), assessed)
    except (ValueError, TypeError, KeyError):
        errors.append("Mock catalog or demo evidence invalid or stale; no mock success assumed.")
        mocks = assess_mocks(None, None, args.head, None)
    try:
        mock_drift = assess_mock_drift(safe_read(args.data_mock_contract, "data mock contract"),
                                       safe_read(args.data_mock_demo, "data mock demo"), mocks, assessed,
                                       args.head, args.execution_id or (run.get("run_id") if run else None))
    except (ValueError, TypeError, KeyError):
        errors.append("Data-driven mock contract or evidence invalid or stale.")
        mock_drift = assess_mock_drift(None, None, mocks, assessed, args.head, None)
    try:
        poc = assess_poc(safe_read(args.tool_poc, "tool POC registry"))
    except (ValueError, TypeError, KeyError):
        errors.append("Tool POC registry invalid; no tool decision assumed.")
        poc = assess_poc(None)
    payload = {"schema": "qa-change-audit/v1", "base": args.base, "head": args.head,
               "comparison_available": items is not None,
               "changed_file_count": len(items) if items is not None else None,
               "changes": assessed, "metrics": measured, "risk_assessment": risk_assessment, "maintenance_plan": maintenance, "test_data": test_data, "database_lifecycle": db_lifecycle, "tdm_providers": providers, "mock_management": mocks, "mock_contract_drift": mock_drift, "tool_poc": poc, "warnings": errors,
               "limitations": ["Path mapping does not prove coverage. Review all changes.",
                               "No claim of defect detection, perfect coverage, or ROI without evidence."]}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "risk-assessment.json").write_text(json.dumps(risk_assessment, indent=2) + "\n")
    (args.output / "maintenance-plan.json").write_text(json.dumps(maintenance, indent=2) + "\n")
    (args.output / "test-data-assessment.json").write_text(json.dumps(test_data, indent=2) + "\n")
    (args.output / "database-lifecycle-assessment.json").write_text(json.dumps(db_lifecycle, indent=2) + "\n")
    (args.output / "tdm-provider-assessment.json").write_text(json.dumps(providers, indent=2) + "\n")
    (args.output / "mock-assessment.json").write_text(json.dumps(mocks, indent=2) + "\n")
    (args.output / "mock-contract-drift-assessment.json").write_text(json.dumps(mock_drift, indent=2) + "\n")
    (args.output / "tool-poc-assessment.json").write_text(json.dumps(poc, indent=2) + "\n")
    genai_reference = safe_read(args.genai_raci_reference, "GenAI RACI reference")
    genai_governance = assess_governance(genai_reference)
    payload["genai_raci_governance"] = genai_governance
    (args.output / "genai-raci-governance.json").write_text(json.dumps(genai_governance, indent=2) + "\n")
    if genai_governance["validation_status"] == "invalid":
        errors.append("GenAI RACI reference requires approval-role clarification; not an operational matrix.")
    raci = safe_read(args.raci, "RACI")
    governance = assess_governance(raci)
    payload["raci_governance"] = governance
    (args.output / "raci-governance.json").write_text(json.dumps(governance, indent=2) + "\n")
    try:
        validate_raci(raci)
    except (ValueError, TypeError, KeyError):
        errors.append("Invalid RACI matrix; responsibilities require review.")
        raci = None
    try:
        historical = [validate_run(json.loads(path.read_text(encoding="utf-8"))) for path in args.history]
        executive = build_report(run, payload, args.suite_outcome, historical, raci=raci)
    except (ValueError, OSError, TypeError, KeyError):
        errors.append("Historical evidence invalid or duplicated; trend uses current execution only.")
        executive = build_report(run, payload, args.suite_outcome, raci=raci)
    (args.output / "change-audit.json").write_text(json.dumps(payload, indent=2) + "\n")
    (args.output / "executive-report.json").write_text(json.dumps(executive, indent=2) + "\n")
    (args.output / "executive-report.html").write_text(html_report(executive), encoding="utf-8")
    if args.job_summary:
        with args.job_summary.open("a", encoding="utf-8") as file:
            file.write(job_summary(executive))
    # JSON-escaped path names in a plain-text report; no untrusted HTML or Markdown.
    lines = ["QA Change Audit", f"Base: {args.base or 'N/A'}", f"Head: {args.head}",
             f"Changed files: {payload['changed_file_count'] if items is not None else 'N/A'}"]
    for row in assessed or []:
        lines.append(f"{row['status']} {json.dumps(row['path'])} | {row['assessment']} | {json.dumps(row['candidate_specs'])}"
                     + (f" | from {json.dumps(row['previous_path'])}" if row["previous_path"] else ""))
    lines += ["", "Metrics (null = unavailable):", json.dumps(measured, indent=2),
              "", "Risk assessment:", json.dumps(risk_assessment, indent=2),
              "", "Test maintenance plan:", json.dumps(maintenance, indent=2),
              "", *errors, *payload["limitations"]]
    summary = "\n".join(lines) + "\n"
    (args.output / "change-audit.txt").write_text(summary, encoding="utf-8")
    print(summary)
    # Missing baseline is a failed audit, not a clean change report. Artifacts still upload.
    return 1 if items is None else 0


if __name__ == "__main__":
    sys.exit(main())

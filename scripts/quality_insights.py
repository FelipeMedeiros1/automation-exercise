"""Deterministic QA metrics; no network, secrets, or model calls."""
from collections import Counter, defaultdict
from datetime import datetime
import json

STATUSES = ("passed", "failed", "skipped", "unknown")


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("occurred_at must be an ISO-8601 timestamp with offset")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as ex:
        raise ValueError("invalid occurred_at") from ex
    if parsed.tzinfo is None:
        raise ValueError("occurred_at must include UTC offset")
    return parsed


def required_text(obj, key):
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"invalid or missing {key}")
    return val


def validate_run(run):
    if not isinstance(run, dict) or run.get("schema") != "qa-run/v1":
        raise ValueError("expected qa-run/v1")
    for key in ("run_id", "commit", "suite", "environment"):
        required_text(run, key)
    timestamp(run.get("occurred_at"))
    if not isinstance(run.get("tests"), list):
        raise ValueError("tests must be a list")
    ids = set()
    for test in run["tests"]:
        if not isinstance(test, dict):
            raise ValueError("test must be an object")
        ident = required_text(test, "id")
        if ident in ids:
            raise ValueError(f"duplicate test id in run: {ident}")
        ids.add(ident)
        if test.get("status") not in STATUSES:
            raise ValueError("unrecognized test status")
    return run


def summarize(run):
    counts = Counter(test["status"] for test in run["tests"])
    denominator = counts["passed"] + counts["failed"]
    return {
        **{key: run[key] for key in ("run_id", "commit", "suite", "environment", "occurred_at")},
        "total_observed": len(run["tests"]),
        **{key: counts[key] for key in STATUSES},
        "pass_rate_denominator": denominator,
        "pass_rate_percent": round(100 * counts["passed"] / denominator, 2) if denominator else None,
    }


def analyze_runs(runs):
    if not isinstance(runs, list) or not runs:
        raise ValueError("at least one run is required")
    checked = [validate_run(run) for run in runs]
    if len({run["run_id"] for run in checked}) != len(checked):
        raise ValueError("duplicate run_id")
    grouped = defaultdict(list)
    for run in checked:
        grouped[(run["suite"], run["environment"])].append(run)
    groups = []
    for (suite, environment), members in sorted(grouped.items()):
        members.sort(key=lambda run: (timestamp(run["occurred_at"]), run["run_id"]))
        observations = defaultdict(lambda: defaultdict(list))
        for run in members:
            for item in run["tests"]:
                if item["status"] in ("passed", "failed"):
                    observations[(run["commit"], item["id"])][item["status"]].append(run["run_id"])
        candidates = [
            {"commit": commit, "test_id": test_id,
             "passed_run_ids": statuses["passed"], "failed_run_ids": statuses["failed"],
             "classification": "candidate_flaky"}
            for (commit, test_id), statuses in sorted(observations.items())
            if statuses.get("passed") and statuses.get("failed")
        ]
        groups.append({
            "suite": suite, "environment": environment,
            "trend": [summarize(run) for run in members],
            "flaky_candidates": candidates,
        })
    return {
        "schema": "qa-insights/v1",
        "groups": groups,
        "limitations": [
            "Counts cover observed tests only; missing cases are not passes.",
            "A flaky candidate is not a verified root cause.",
            "Retry recovery is not calculated without explicit attempt history.",
            "Pipeline execution status is separate from observed test status.",
        ],
    }


def analisar_execucoes_qa(execucoes_json: str) -> dict:
    """Analisa uma lista JSON de execucoes sanitizadas qa-run/v1, sem acessar sistemas."""
    try:
        return analyze_runs(json.loads(execucoes_json))
    except (ValueError, TypeError) as exc:
        return {"error": str(exc), "schema": "qa-insights/v1"}

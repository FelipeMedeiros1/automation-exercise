"""Evidence-aware risk-based testing; observations are not estimated probabilities."""
from datetime import date, timedelta


def level(impact, probability):
    if impact is None or probability is None:
        return None, "unassessed"
    score = impact * probability
    return score, ("critical" if score >= 20 else "high" if score >= 15
                   else "medium" if score >= 6 else "low")


def validate_register(register):
    if register is None:
        return []
    if register.get("schema") != "qa-risk-register/v1" or not isinstance(register.get("risks"), list):
        raise ValueError("risk register schema or list invalid")
    seen = set()
    for item in register["risks"]:
        if not isinstance(item, dict):
            raise ValueError("risk record must be an object")
        for key in ("id", "description", "owner"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError("risk id, description and owner required")
        if item["id"] in seen:
            raise ValueError("duplicate risk ID")
        seen.add(item["id"])
        if item.get("category") not in ("software", "project"):
            raise ValueError("risk category must be software or project")
        if item.get("scope") not in ("global", "paths"):
            raise ValueError("risk scope must be global or paths")
        for key in ("paths", "mitigation_specs"):
            if not isinstance(item.get(key), list) or not all(isinstance(x, str) and x.strip() for x in item[key]):
                raise ValueError("paths and mitigation_specs require lists of nonempty strings")
        if (item["scope"] == "paths") != bool(item["paths"]):
            raise ValueError("path scope requires paths; global scope must have an empty paths list")
        for key in ("impact", "probability"):
            value = item.get(key)
            if value is not None and (type(value) is not int or not 1 <= value <= 5):
                raise ValueError("impact/probability must be integer 1–5 or null")
        if item.get("reviewed_on") is not None:
            date.fromisoformat(item["reviewed_on"])
    return register["risks"]


def common_risk_checks(changes, run):
    """Return a review checklist, never infer cause, likelihood or absence of risk."""
    rows = changes or []
    tests = (run or {}).get("tests", [])
    states = [test["status"] for test in tests]
    all_passed = bool(states) and all(state == "passed" for state in states)
    failed = states.count("failed") if run else None
    incomplete = sum(state not in ("passed", "failed") for state in states) if run else None

    def paths_matching(predicate):
        return sorted({row["path"] for row in rows
                       if any(p and predicate(p) for p in (row["path"], row["previous_path"]))})

    test_paths = paths_matching(lambda p: p.startswith(("cypress/e2e/", "cypress/support/", "cypress/fixtures/"))
                               or p == "cypress.config.js")
    dependency_paths = paths_matching(lambda p: p in ("package.json", "package-lock.json", "cypress.config.js")
                                     or p.startswith("cypress/fixtures/") or p.split("/")[-1].startswith(".env"))
    infra_paths = paths_matching(lambda p: p.startswith((".github/", "docker/", "infra/"))
                                or p in ("cypress.config.js", ".nvmrc", "Dockerfile", "docker-compose.yml", "compose.yml"))
    gaps = sorted(row["path"] for row in rows if row["assessment"] != "mapped_tests_passed_not_coverage_proof")

    def check(key, category, paths, signals, action, missing):
        return {"id": key, "category": category, "status": "review_required" if signals else "not_assessed",
                "changed_paths": paths if changes is not None else None,
                "observed_signals": signals, "recommended_action": action,
                "additional_evidence_needed": missing,
                "impact": None, "probability": None, "score": None}

    return [
        check("TEST_MAINTENANCE_OVERHEAD", "project", test_paths,
              ["test_or_support_files_changed"] if test_paths else [],
              "Review affected tests, common helpers, obsolete cases and maintenance effort.",
              "Historical change frequency, maintenance time and obsolete-test review."),
        check("FALSE_SENSE_OF_SECURITY", "software", gaps,
              (["all_observed_tests_passed_not_coverage_proof"] if all_passed else [])
              + (["paths_without_passing_mapped_evidence"] if gaps else [])
              + (["comparison_unavailable"] if changes is None else [])
              + (["no_observed_test_cases"] if not states else []),
              "Review requirements, negative cases, assertions and coverage gaps; do not equate passing tests with correctness.",
              "Requirements traceability, coverage and independent assertion/negative-case review."),
        check("EXTERNAL_DEPENDENCY_MANAGEMENT", "project", dependency_paths,
              ["dependency_or_fixture_configuration_changed"] if dependency_paths else [],
              "Review dependency compatibility, test data, service health and environment contracts.",
              "External service health, dependency versions and failure-correlation evidence."),
        check("TEST_SCRIPT_QUALITY", "software", test_paths,
              (["test_or_support_files_changed"] if test_paths else [])
              + (["failed_test_cases_observed"] if failed else [])
              + (["incomplete_test_states_observed"] if incomplete else []),
              "Review assertions, test isolation, fixtures, selectors and reproducibility before attributing failures.",
              "Static analysis, code review, false-positive/negative investigation and repeatable execution."),
        check("TEST_EXECUTION_INFRASTRUCTURE", "project", infra_paths,
              (["delivery_or_runner_configuration_changed"] if infra_paths else [])
              + (["test_evidence_unavailable"] if not run else []),
              "Inspect runner resources, setup logs, environment availability and comparable execution times.",
              "Runner telemetry, resource limits, timing baselines and infrastructure logs."),
    ]


def assess_risks(changes, run, register, today=None):
    today = today or date.today()
    risks = validate_register(register)
    observed = {}
    if run:
        for case in run.get("tests", []):
            observed.setdefault(case["id"].split("::", 1)[0], []).append(case["status"])
    ranked = []
    for risk in risks:
        matched = None if changes is None else [
            row["path"] for row in changes
            if risk["scope"] == "global" or row["path"] in risk["paths"] or row["previous_path"] in risk["paths"]
        ]
        score, priority = level(risk.get("impact"), risk.get("probability"))
        reviewed = date.fromisoformat(risk["reviewed_on"]) if risk.get("reviewed_on") else None
        review_due = reviewed is None or reviewed > today or today - reviewed >= timedelta(days=30)
        evidence = []
        for spec in sorted(set(risk["mitigation_specs"])):
            states = observed.get(spec, [])
            status = ("not_observed" if not states else "failed" if "failed" in states
                      else "passed" if all(x == "passed" for x in states) else "incomplete")
            evidence.append({"spec": spec, "status": status})
        ranked.append({"id": risk["id"], "category": risk["category"], "scope": risk["scope"],
                       "description": risk["description"], "owner": risk["owner"],
                       "impact": risk.get("impact"), "probability": risk.get("probability"),
                       "score": score, "priority": priority, "matched_changed_paths": matched,
                       "reviewed_on": risk.get("reviewed_on"), "review_due": review_due,
                       "mitigation_tests": evidence,
                       "mitigation_status": ("not_defined" if not evidence else
                                             "failed" if any(x["status"] == "failed" for x in evidence) else
                                             "observed_pass_not_resolution" if all(x["status"] == "passed" for x in evidence)
                                             else "evidence_incomplete")})
    # Unknowns deliberately surface first; then confirmed assessments by descending score.
    ranked.sort(key=lambda x: (x["score"] is not None, -(x["score"] or 0), x["id"]))
    signals = []
    if changes is None:
        signals.append({"category": "project", "path": None, "signal": "comparison_unavailable",
                        "action": "Provide a verifiable baseline and rerun."})
    else:
        for row in changes:
            path = row["path"]
            linked = [r["id"] for r in ranked if r["scope"] == "paths" and path in r["matched_changed_paths"]]
            if not linked:
                signals.append({"category": "software_or_project_review", "path": path,
                                "signal": "no_path_specific_risk_assessment",
                                "action": "Assess impact and probability; define relevant mitigation tests."})
            if row["assessment"] != "mapped_tests_passed_not_coverage_proof":
                signals.append({"category": "software_or_project_review", "path": path,
                                "signal": row["assessment"],
                                "action": "Inspect test mapping and execution evidence; assess residual risk."})
            if any(p and (p.startswith(".github/") or p in ("package.json", "package-lock.json", "cypress.config.js"))
                   for p in (path, row["previous_path"])):
                signals.append({"category": "project", "path": path, "signal": "delivery_configuration_changed",
                                "action": "Review pipeline, dependency or test environment impact."})
    if not run:
        signals.append({"category": "project", "path": None, "signal": "test_evidence_unavailable",
                        "action": "Investigate execution and collect evidence."})
    return {"schema": "qa-risk-assessment/v1", "assessed_on": today.isoformat(),
            "policy": "Impact x probability (1–5); low 1–5, medium 6–14, high 15–19, critical 20–25; review after 30 days.",
            "risk_register_available": register is not None, "registered_risks": ranked,
            "review_signals": signals,
            "common_risk_checks": common_risk_checks(changes, run),
            "limitations": ["Signals are review candidates, not confirmed defects or scored risks.",
                            "A passing mitigation test does not demonstrate risk elimination.",
                            "Priorities rely on owner-provided impact and probability; no automatic risk estimates."]}

"""Produce a reviewable test maintenance plan without rewriting tests or assertions."""
CAUSES = {
    "approved_behavior_change": "Review approved acceptance criteria; adjust or add tests only after review.",
    "suspected_product_defect": "Record and communicate the failure to development; preserve the expected assertion.",
    "confirmed_product_defect": "Link the defect and coordinate correction; preserve the expected assertion.",
    "test_defect": "Review test implementation, fix the test and rerun against expected behavior.",
    "environment_or_dependency": "Investigate environment/dependency evidence and rerun after remediation.",
    "unknown": "Investigate product, test, data and environment; do not change expected results.",
}


def validated_triage(triage, run):
    if triage is None:
        return {}
    if not run or triage.get("schema") != "qa-failure-triage/v1" or any(
        triage.get(k) != run.get(k) for k in ("commit", "run_id", "suite", "environment")
    ):
        raise ValueError("triage must identify the same execution and environment")
    if not isinstance(triage.get("records"), list):
        raise ValueError("triage records required")
    failed = {item["id"] for item in run["tests"] if item["status"] == "failed"}
    result = {}
    for item in triage["records"]:
        if not isinstance(item, dict):
            raise ValueError("invalid triage record")
        ident = item.get("test_id")
        if ident not in failed or ident in result or item.get("classification") not in CAUSES:
            raise ValueError("triage requires unique failed test IDs and a valid classification")
        if not all(isinstance(item.get(k), str) and item[k].strip() for k in ("reviewer", "evidence_ref")):
            raise ValueError("reviewer and evidence reference required")
        result[ident] = item
    return result


def maintenance_plan(changes, run, triage=None):
    decisions = validated_triage(triage, run)
    files = []
    for row in changes or []:
        status = row["status"][0]
        spec_changed = any(p and p.startswith("cypress/e2e/") and p.endswith(".js")
                           for p in (row["path"], row["previous_path"]))
        if spec_changed:
            recommendation = {
                "A": "review_new_test",
                "D": "review_removed_test_coverage",
                "R": "review_renamed_test_mapping",
                "C": "review_copied_test_uniqueness",
            }.get(status, "review_modified_test")
        elif status == "D":
            recommendation = "review_obsolete_or_replacement_tests"
        elif not row["candidate_specs"]:
            recommendation = "assess_add_or_map_tests"
        elif status in ("A", "C"):
            recommendation = "assess_new_behavior_and_test_cases"
        else:
            recommendation = "review_mapped_test_updates"
        files.append({"path": row["path"], "previous_path": row["previous_path"],
                      "git_status": row["status"], "candidate_specs": row["candidate_specs"],
                      "execution_assessment": row["assessment"], "recommendation": recommendation,
                      "change_approval": "pending_human_review",
                      "validation_required": ["Review expected behavior and assertions",
                                              "Run impacted tests and full regression after approved changes"],
                      "documentation_required": ["Record changed code and affected tests",
                                                 "Update traceability, expected results and rationale"]})
    failures = []
    for test in (run or {}).get("tests", []):
        if test["status"] != "failed":
            continue
        ident = test["id"]
        spec = ident.split("::", 1)[0]
        supplied = decisions.get(ident)
        classification = supplied["classification"] if supplied else "unknown"
        failures.append({"test_id": ident, "spec": spec,
                         "candidate_changed_paths": [r["path"] for r in files if spec in r["candidate_specs"]]
                         if changes is not None else None,
                         "classification": classification,
                         "classification_source": "reviewer_supplied" if supplied else "unassessed",
                         "reviewer": supplied["reviewer"] if supplied else None,
                         "evidence_ref": supplied["evidence_ref"] if supplied else None,
                         "next_action": CAUSES[classification],
                         "status": "requires_review_and_resolution"})
    return {"schema": "qa-test-maintenance-plan/v1",
            "comparison_available": changes is not None,
            "run_available": run is not None,
            "execution_id": run.get("run_id") if run else None,
            "commit": run.get("commit") if run else None,
            "workflow": ["triage_failure", "map_change_scope", "recommend_test_update",
                         "review_implement_and_validate", "update_test_documentation"],
            "file_reviews": files if changes is not None else None,
            "failure_reviews": failures if run else None,
            "limitations": ["Recommendations do not authorize adding, changing or deleting tests.",
                            "A candidate changed path is not a verified failure cause.",
                            "No ticket creation, test code mutation or automatic approval is performed."]}

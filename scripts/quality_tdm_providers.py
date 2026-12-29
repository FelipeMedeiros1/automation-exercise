"""Evidence-based TDM tool evaluation. No vendor SDK, network, provisioning or credentials."""
CRITERIA = {
    "synthetic_generation": "Synthetic test data generation and reproducibility",
    "masking_privacy": "Masking and privacy controls",
    "subset_provisioning": "Test-data subsetting and provisioning",
    "refresh_restore": "Refresh, backup, restoration and cleanup",
    "parallel_isolation": "Isolation of concurrent execution and data consumption",
    "ci_integration": "CI/CD integration and execution evidence",
    "governance_audit": "Metadata, access, approvals and traceability",
}


def validate_registry(registry):
    if registry is None:
        return []
    if not isinstance(registry, dict) or registry.get("schema") != "qa-tdm-provider-registry/v1":
        raise ValueError("unsupported provider registry schema")
    if not isinstance(registry.get("providers"), list):
        raise ValueError("provider list required")
    seen = set()
    for provider in registry["providers"]:
        if not isinstance(provider, dict) or set(provider) != {"id", "name", "evaluations", "review_status", "approval_ref"}:
            raise ValueError("provider registry is metadata only")
        if not all(isinstance(provider[k], str) and provider[k].strip() for k in ("id", "name")):
            raise ValueError("provider ID and name required")
        if provider["id"] in seen:
            raise ValueError("duplicate provider ID")
        seen.add(provider["id"])
        if provider["review_status"] not in ("candidate", "approved_for_evaluation"):
            raise ValueError("no automatic provider activation supported")
        if provider["review_status"] == "approved_for_evaluation":
            if not isinstance(provider["approval_ref"], str) or not provider["approval_ref"].strip():
                raise ValueError("evaluation approval reference required")
        elif provider["approval_ref"] is not None:
            raise ValueError("candidate approval reference must be null")
        evaluations = provider["evaluations"]
        if not isinstance(evaluations, dict) or not set(evaluations) <= set(CRITERIA):
            raise ValueError("invalid evaluation criteria")
        for value in evaluations.values():
            if not isinstance(value, dict) or set(value) != {"status", "source_ref", "reviewer"}:
                raise ValueError("invalid evidence record")
            if value["status"] not in ("observed_support", "observed_gap", "not_applicable"):
                raise ValueError("only attributable evaluations supported")
            if not all(isinstance(value[k], str) and value[k].strip() for k in ("source_ref", "reviewer")):
                raise ValueError("evaluated capability requires source and reviewer")
    return registry["providers"]


def assess_providers(registry, database_lifecycle=None, test_data=None):
    rows = []
    for provider in validate_registry(registry):
        criteria = {key: provider["evaluations"].get(key, {"status": "not_assessed", "source_ref": None, "reviewer": None})
                    for key in CRITERIA}
        rows.append({"id": provider["id"], "name": provider["name"], "review_status": provider["review_status"],
                     "approval_ref": provider["approval_ref"], "criteria": criteria,
                     "integration_status": "not_configured_or_verified",
                     "review_pending": any(v["status"] == "not_assessed" for v in criteria.values())})
    demo = (database_lifecycle or {}).get("isolated_demo")
    known_data = bool((test_data or {}).get("catalog_available"))
    return {"schema": "qa-tdm-provider-assessment/v1", "registry_available": registry is not None,
            "criteria": CRITERIA, "providers": rows,
            "native_reference": {"name": "QA Agents / Cypress / Python / SQLite",
                                 "test_data_catalog": "metadata_catalog_available" if known_data else "not_available",
                                 "isolated_restore_demo": demo["status"] if demo else "not_verified",
                                 "external_provisioning": "not_implemented", "masking": "not_implemented",
                                 "parallel_resource_reservation": "not_implemented"},
            "limitations": ["Candidate names are supplied references, not capability or licensing claims.",
                            "Evidence is reviewer-supplied and not independently verified.",
                            "Approval for evaluation is not approval for purchase, production use or integration.",
                            "No external service is contacted and no provider is activated."]}

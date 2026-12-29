"""Tool-selection POC governance; ratings require controlled, attributable evidence."""
from quality_tool_selection import recommend

CRITERIA = ("application_fit", "integration_fit", "team_experience", "test_coverage",
            "maintainability", "ci_execution", "security_privacy", "licensing_cost")


def assess_poc(registry):
    if registry is None:
        return {"schema": "qa-tool-poc-assessment/v1", "registry_available": False,
                "candidates": [], "criteria": list(CRITERIA), "recommendation": "not_assessed"}
    if (not isinstance(registry, dict) or registry.get("schema") != "qa-tool-poc/v1"
            or not isinstance(registry.get("protocol"), dict) or not isinstance(registry.get("candidates"), list)):
        raise ValueError("invalid POC registry")
    protocol = registry["protocol"]
    keys = ("scope", "scenario", "environment", "acceptance_criteria", "measurement_method")
    if not all(isinstance(protocol.get(k), str) and protocol[k].strip() for k in keys):
        raise ValueError("controlled POC protocol required")
    seen = set()
    rows = []
    for item in registry["candidates"]:
        if not isinstance(item, dict) or set(item) != {"id", "name", "role", "evaluations"}:
            raise ValueError("invalid POC candidate metadata")
        if not all(isinstance(item[k], str) and item[k].strip() for k in ("id", "name", "role")) or item["id"] in seen:
            raise ValueError("unique candidate identity required")
        seen.add(item["id"])
        if not isinstance(item["evaluations"], dict) or not set(item["evaluations"]) <= set(CRITERIA):
            raise ValueError("unknown POC criteria")
        outcomes = {}
        for criterion in CRITERIA:
            r = item["evaluations"].get(criterion)
            if r is None:
                outcomes[criterion] = {"status": "not_assessed"}
                continue
            if (not isinstance(r, dict) or set(r) - {"context_id"} != {"status", "source_ref", "reviewer", "execution_id"}
                    or r["status"] not in ("met", "not_met", "not_applicable")
                    or not all(isinstance(r[k], str) and r[k].strip() for k in ("source_ref", "reviewer", "execution_id"))):
                raise ValueError("POC criterion needs attributable execution evidence")
            outcomes[criterion] = r
        rows.append({"id": item["id"], "name": item["name"], "role": item["role"],
                     "criteria": outcomes, "review_pending": any(r["status"] == "not_assessed" for r in outcomes.values())})
    recommendation = recommend(registry["context"], registry["candidates"]) if registry.get("context") is not None else None
    return {"schema": "qa-tool-poc-assessment/v1", "registry_available": True, "protocol": protocol,
            "criteria": list(CRITERIA), "candidates": rows, "recommendation": "human_decision_required", "contextual_recommendation": recommendation,
            "limitations": ["No comparative benchmark is performed by this collector.",
                            "Current project usage is not a comparative proof of suitability.",
                            "Review approval, evidence and tradeoffs before selecting a tool."]}

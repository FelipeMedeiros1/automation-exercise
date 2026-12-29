"""Context-aware tool recommendation: deterministic policy, not vendor claims."""
from datetime import date

CRITERIA = ("application_fit", "integration_fit", "team_experience", "test_coverage",
            "maintainability", "ci_execution", "security_privacy", "licensing_cost")


POC_STAGES = (
    ("define_idea", "Defina a ideia do projeto", "Document purpose, scope and expected value.", "QA Lead / Product Owner"),
    ("define_success", "Defina o sucesso", "Approve acceptance criteria, baseline and measurement method.", "QA Lead / Stakeholders"),
    ("list_resources", "Faça uma lista de recursos", "Confirm people, access, test data, tools, environment and licensing.", "QA / DevOps / Delivery Lead"),
    ("create_schedule", "Crie um cronograma", "Estimate effort, dependencies and dates with owners.", "Delivery Lead / QA Lead"),
    ("build_and_test", "Construa e teste o protótipo", "Run equivalent controlled scenarios and retain evidence.", "QA / Development"),
    ("evaluate_improve", "Avalie e melhore", "Compare outcomes, investigate gaps and repeat approved changes.", "QA Lead / Test Owner"),
    ("present_poc", "Apresente a prova de conceito", "Present scope, evidence, limitations and recommendation for decision.", "QA Lead / Stakeholders"),
)


def plan_lifecycle(context, candidates, unresolved, decision):
    """Construct a proposed plan; only owner-supplied evidence can mark stages complete."""
    progress = context.get("poc_progress", {})
    if not isinstance(progress, dict) or not set(progress) <= {x[0] for x in POC_STAGES}:
        raise ValueError("POC progress must reference known stages")
    steps = []
    seen_incomplete = False
    for step_id, title, action, role in POC_STAGES:
        provided = progress.get(step_id, {})
        if not isinstance(provided, dict) or not set(provided) <= {"status", "owner", "due_on", "evidence_ref", "reviewer"}:
            raise ValueError("invalid POC stage metadata")
        state = provided.get("status", "planned")
        if state not in ("planned", "in_progress", "blocked", "completed"):
            raise ValueError("invalid POC stage status")
        for field in ("owner", "evidence_ref", "reviewer"):
            if provided.get(field) is not None and (not isinstance(provided[field], str) or not provided[field].strip()):
                raise ValueError("POC stage attribution must be nonempty text or null")
        due = provided.get("due_on")
        if due is not None:
            if not isinstance(due, str):
                raise ValueError("POC milestone date must be ISO date or null")
            date.fromisoformat(due)
        if state == "completed" and not all(provided.get(k) for k in ("owner", "evidence_ref", "reviewer")):
            raise ValueError("completed POC stage requires owner, evidence reference and reviewer")
        alerts = []
        if due is None:
            alerts.append("schedule_not_confirmed")
        if state == "completed" and seen_incomplete:
            alerts.append("earlier_stage_not_completed_review_sequence")
        if state != "completed":
            seen_incomplete = True
        steps.append({"id": step_id, "title": title, "action": action, "suggested_role": role,
                      "status": state, "owner": provided.get("owner"), "due_on": due,
                      "evidence_ref": provided.get("evidence_ref"), "reviewer": provided.get("reviewer"),
                      "alerts": alerts})
    resources = context.get("poc_resources", [])
    if not isinstance(resources, list) or any(not isinstance(r, dict) or set(r) != {"resource", "availability", "owner"}
            or not isinstance(r["resource"], str) or not r["resource"].strip()
            or r["availability"] not in ("confirmed", "pending", "unavailable")
            or (r["owner"] is not None and (not isinstance(r["owner"], str) or not r["owner"].strip()))
            or (r["availability"] == "confirmed" and not r["owner"]) for r in resources):
        raise ValueError("invalid POC resource list; confirmed resources require owner")
    return {"schema": "qa-poc-lifecycle-plan/v1", "context_id": context["context_id"],
            "idea": {"why": context["why"], "goal": context["goal"], "scope": context["test_scope"]},
            "success_criteria": context["success_criteria"], "prerequisites": context["prerequisites"],
            "resources": resources, "resource_checklist": ["authorized environment", "test data", "people and skills",
                                                          "tool versions and licensing", "CI/CD access", "evidence storage"],
            "stages": steps, "candidates": [r["id"] for r in candidates],
            "tests_to_plan": [{"candidate": r["id"], "criteria": r["missing_criteria"]} for r in unresolved],
            "current_recommendation": decision,
            "presentation_checklist": ["problem and objective", "controlled scenario and criteria", "actual evidence and limitations",
                                       "comparison and trade-offs", "recommendation and next steps"],
            "limitations": ["Dates and owners are not invented; unspecified values remain null.",
                            "Stage completion is reviewer-supplied, not independently verified.",
                            "A plan or policy score is not completed prototype execution or approval."]}


def recommend(context, candidates):
    if not isinstance(context, dict):
        raise ValueError("context object required")
    required = ("context_id", "application_type", "test_scope", "why", "goal", "success_criteria", "prerequisites")
    if not all(isinstance(context.get(k), str) and context[k].strip() for k in required):
        raise ValueError("context requires application, scope, purpose, goals, success criteria and prerequisites")
    weights = context.get("weights")
    mandatory = context.get("mandatory")
    if (not isinstance(weights, dict) or not weights or not set(weights) <= set(CRITERIA)
            or any(type(v) is not int or not 1 <= v <= 100 for v in weights.values())):
        raise ValueError("explicit positive integer criterion weights required")
    if not isinstance(mandatory, list) or not all(isinstance(k, str) and k in weights for k in mandatory):
        raise ValueError("mandatory criteria must be active criteria")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("candidate tools required")
    rows, seen = [], set()
    for candidate in candidates:
        if not isinstance(candidate, dict) or not all(
            isinstance(candidate.get(k), str) and candidate[k].strip() for k in ("id", "name")):
            raise ValueError("candidate identity required")
        if candidate["id"] in seen:
            raise ValueError("duplicate candidate")
        seen.add(candidate["id"])
        evaluations = candidate.get("evaluations")
        if not isinstance(evaluations, dict) or not set(evaluations) <= set(CRITERIA):
            raise ValueError("candidate evaluations must use known criteria")
        eligible, unknown, met, unmet, rejected = [], [], [], [], []
        for criterion in weights:
            record = evaluations.get(criterion)
            if not isinstance(record, dict) or record.get("context_id") != context["context_id"]:
                unknown.append(criterion)
                continue
            if record.get("status") not in ("met", "not_met", "not_applicable") or not all(
                    isinstance(record.get(k), str) and record[k].strip() for k in ("source_ref", "reviewer", "execution_id")):
                raise ValueError("context-specific evidence needs status, source, reviewer and execution ID")
            state = record["status"]
            if state == "not_applicable":
                unknown.append(criterion)  # active criteria cannot be silently removed from denominator
            elif state == "met":
                met.append(criterion)
                eligible.append(record["source_ref"])
            else:
                unmet.append(criterion)
                eligible.append(record["source_ref"])
                if criterion in mandatory:
                    rejected.append(criterion)
        status = "excluded_by_mandatory_constraint" if rejected else "poc_required" if unknown else "evaluated"
        score = round(100 * sum(weights[k] for k in met) / sum(weights.values()), 2) if status == "evaluated" else None
        rows.append({"id": candidate["id"], "name": candidate["name"], "status": status,
                     "missing_criteria": unknown, "met": met, "unmet": unmet, "mandatory_failures": rejected,
                     "policy_score_percent": score, "source_refs": sorted(set(eligible))})
    existing = context.get("existing_tool")
    if existing is not None and (not isinstance(existing, str) or existing not in seen):
        raise ValueError("existing tool must be a candidate or null")
    viable = [r for r in rows if r["status"] != "excluded_by_mandatory_constraint"]
    completed = [r for r in viable if r["status"] == "evaluated"]
    unresolved = [r for r in viable if r["status"] == "poc_required"]
    winners = []
    if not viable:
        decision = "no_candidate_meets_mandatory_constraints"
    elif not unresolved:
        best_score = max(r["policy_score_percent"] for r in completed)
        winners = [r["id"] for r in completed if r["policy_score_percent"] == best_score]
        decision = "recommended_by_context_evidence" if len(winners) == 1 else "tie_requires_human_tradeoff"
    elif existing and any(r["id"] == existing for r in viable):
        winners = [existing]
        decision = "retain_existing_provisionally_pending_poc"
    elif completed:
        best_score = max(r["policy_score_percent"] for r in completed)
        winners = [r["id"] for r in completed if r["policy_score_percent"] == best_score]
        decision = "provisional_best_evidenced_pending_poc"
    else:
        decision = "poc_required_no_evidenced_winner"
    return {"schema": "qa-contextual-tool-recommendation/v1", "context_id": context["context_id"],
            "context": {k: context[k] for k in required}, "weights": weights, "mandatory": mandatory,
            "decision": decision, "recommended_candidate_ids": winners,
            "poc_lifecycle": plan_lifecycle(context, rows, unresolved, decision),
            "candidates": rows, "poc_plan": [{"candidate": r["id"], "criteria_to_validate": r["missing_criteria"]}
                                            for r in unresolved],
            "limitations": ["Scores are policy-weighted criterion fulfillment, not productivity metrics.",
                            "Only evidence scoped to this context is compared; missing evidence never scores zero.",
                            "Provisional recommendation is not approval or proof of superiority.",
                            "Tool selection does not authorize installation, purchase, migration or data access."]}


def recomendar_ferramenta_qa(contexto_json: str, candidatos_json: str) -> dict:
    """Recommend a tool from explicit context, weights and attributed PoC evidence, or propose a PoC."""
    import json
    try:
        return recommend(json.loads(contexto_json), json.loads(candidatos_json))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return {"status": "invalid_or_missing_context", "message": str(exc)}

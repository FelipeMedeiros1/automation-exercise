"""Validate a role-level RACI matrix; never assign actual people or approve governance."""

LEGEND = {
    "R": "Responsible — executa a atividade",
    "A": "Accountable — responde e aprova a atividade",
    "C": "Consulted — consultado",
    "I": "Informed — informado",
}


def validate_raci(matrix):
    if matrix is None:
        return None
    if not isinstance(matrix, dict) or matrix.get("schema") != "qa-raci/v1":
        raise ValueError("expected qa-raci/v1")
    if matrix.get("status") not in ("proposed", "approved"):
        raise ValueError("RACI status must be proposed or approved")
    if matrix["status"] == "approved" and not all(
        isinstance(matrix.get(k), str) and matrix[k].strip() for k in ("approved_by", "approval_ref")
    ):
        raise ValueError("approved RACI requires approver and approval reference")
    roles = matrix.get("roles")
    if not isinstance(roles, list) or not roles or not all(isinstance(r, str) and r.strip() for r in roles):
        raise ValueError("nonempty role list required")
    if len(roles) != len(set(roles)):
        raise ValueError("duplicate role")
    activities = matrix.get("activities")
    if not isinstance(activities, list) or not activities:
        raise ValueError("nonempty activities list required")
    seen = set()
    for row in activities:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip()
                                                for k in ("id", "activity")):
            raise ValueError("activity ID and label required")
        if row["id"] in seen:
            raise ValueError("duplicate activity ID")
        seen.add(row["id"])
        assignments = row.get("assignments")
        if not isinstance(assignments, dict) or set(assignments) != set(roles):
            raise ValueError("assignments must match configured roles exactly")
        values = list(assignments.values())
        if any(not isinstance(v, str) or v not in LEGEND for v in values):
            raise ValueError("assignments must be R, A, C or I")
        if values.count("A") != 1 or values.count("R") < 1:
            raise ValueError("each activity requires exactly one A and at least one R")
    return {**matrix, "legend": LEGEND,
            "limitations": ["Role assignments are not person assignments.",
                            "Approval, if declared, is supplied by the project owner and not independently verified."]}


def assess_governance(matrix):
    """Produce structural review signals and decision routes, not measured team bottlenecks."""
    base = {"schema": "qa-raci-governance/v1", "matrix_available": matrix is not None,
            "validation_status": "not_assessed", "issues": [], "activities": None,
            "role_counts": None, "review_signals": [],
            "limitations": ["Role assignments are not individual workload or capacity measurements.",
                            "Multiple R roles can be legitimate; clarify ownership instead of assuming duplication.",
                            "Approval concentration is a structural review signal, not a measured delay.",
                            "Communication routes are recommendations, not notifications sent."]}
    if matrix is None:
        return base
    try:
        validate_raci(matrix)
        base["validation_status"] = "valid"
    except (ValueError, TypeError, KeyError) as exc:
        base["validation_status"] = "invalid"
        base["issues"].append({"activity_id": None, "issue": "invalid_matrix", "detail": str(exc)})
    if not isinstance(matrix, dict):
        return base
    roles = matrix.get("roles")
    rows = matrix.get("activities")
    if (not isinstance(roles, list) or not roles or any(not isinstance(r, str) or not r.strip() for r in roles)
            or len(set(roles)) != len(roles) or not isinstance(rows, list) or not rows):
        return base
    counts = {role: {key: 0 for key in LEGEND} for role in roles}
    routes = []
    complete_rows = 0
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip() or row["id"] in seen:
            base["issues"].append({"activity_id": None, "issue": "invalid_or_duplicate_activity"})
            continue
        ident = row["id"]
        seen.add(ident)
        assignments = row.get("assignments")
        if not isinstance(assignments, dict):
            base["issues"].append({"activity_id": ident, "issue": "assignments_missing"})
            continue
        groups = {key: [role for role in roles if assignments.get(role) == key] for key in LEGEND}
        malformed = (set(assignments) != set(roles) or any(not isinstance(v, str) or v not in LEGEND for v in assignments.values()))
        if malformed:
            base["issues"].append({"activity_id": ident, "issue": "role_assignment_incomplete_or_invalid"})
        if not groups["R"]:
            base["issues"].append({"activity_id": ident, "issue": "responsibility_gap_no_executor"})
        if len(groups["A"]) == 0:
            base["issues"].append({"activity_id": ident, "issue": "accountability_gap_no_approver"})
        if len(groups["A"]) > 1:
            base["issues"].append({"activity_id": ident, "issue": "ambiguous_final_approval"})
        if len(groups["R"]) > 1:
            base["review_signals"].append({"activity_id": ident, "signal": "multiple_responsible_roles",
                                           "action": "Clarify shared work and lead owner; avoid duplicate execution."})
        routing_valid = not malformed and bool(groups["R"]) and len(groups["A"]) == 1
        routes.append({"activity_id": ident, "activity": row.get("activity") if isinstance(row.get("activity"), str) else ident,
                       "execute": groups["R"], "approve": groups["A"][0] if routing_valid else None,
                       "consult_before_decision": groups["C"], "inform_after_decision": groups["I"],
                       "route_status": "proposed_role_route" if routing_valid else "review_required"})
        if routing_valid:
            complete_rows += 1
            for role in roles:
                counts[role][assignments[role]] += 1
    base["activities"] = routes
    if base["validation_status"] == "valid" and complete_rows == len(rows):
        base["role_counts"] = counts
        # Explicit review rule: one role has over half of all final approvals.
        for role, values in counts.items():
            if len(rows) >= 2 and values["A"] * 2 > len(rows):
                base["review_signals"].append({"role": role, "signal": "approval_concentration",
                                              "approvals": values["A"], "activities": len(rows),
                                              "action": "Review decision delegation and capacity with project owners."})
    return base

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

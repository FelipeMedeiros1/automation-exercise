"""Assess test-data metadata, not payloads, credentials or runtime data availability."""
from datetime import date, timedelta
from pathlib import PurePosixPath


def valid_path(value):
    return (isinstance(value, str) and bool(value) and not value.startswith("/")
            and "\\" not in value and not any(p in ("", ".", "..") for p in value.split("/"))
            and str(PurePosixPath(value)) == value)


def validate_catalog(catalog):
    if catalog is None:
        return None
    if not isinstance(catalog, dict) or catalog.get("schema") != "qa-test-data/v1":
        raise ValueError("expected qa-test-data/v1")
    if not isinstance(catalog.get("datasets"), list):
        raise ValueError("datasets must be a list")
    seen = set()
    for row in catalog["datasets"]:
        if not isinstance(row, dict) or set(row) != {"id", "purpose", "source_kind", "classification",
                "owner_role", "source_paths", "fields", "creation_approaches", "requirements", "reviewed_on", "expires_on"}:
            raise ValueError("dataset metadata fields must match schema; do not include raw values")
        for key in ("id", "purpose", "owner_role"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError("dataset identifier, purpose and owner role required")
        if row["id"] in seen:
            raise ValueError("duplicate dataset ID")
        seen.add(row["id"])
        if row["source_kind"] not in ("synthetic_generator", "static_scenario_input", "public_demo_runtime", "approved_masked_source"):
            raise ValueError("unknown data source kind")
        if row["classification"] not in ("synthetic", "public_demo", "approved_masked", "unassessed"):
            raise ValueError("unknown data classification")
        if not isinstance(row["source_paths"], list) or not row["source_paths"] or not all(valid_path(x) for x in row["source_paths"]):
            raise ValueError("source paths must be repo-relative")
        if not isinstance(row["fields"], list) or not row["fields"] or not all(
                isinstance(x, str) and x.strip() for x in row["fields"]):
            raise ValueError("field names required; no actual input values")
        approaches = row["creation_approaches"]
        allowed = {"constant", "fabricated", "time_sensitive", "pre_existing", "unassessed"}
        if (not isinstance(approaches, dict) or not approaches or not set(approaches) <= allowed
                or any(not isinstance(fields, list) or not fields or not all(
                    isinstance(f, str) and f in row["fields"] for f in fields) for fields in approaches.values())
                or {f for fields in approaches.values() for f in fields} != set(row["fields"])):
            raise ValueError("each field needs a declared creation approach; no raw values")
        if not isinstance(row["requirements"], list) or not row["requirements"]:
            raise ValueError("dataset requires scenario requirements")
        specs = set()
        for item in row["requirements"]:
            if not isinstance(item, dict) or set(item) != {"spec", "condition", "preparation", "cleanup"}:
                raise ValueError("scenario must describe spec, condition, preparation and cleanup")
            if not valid_path(item["spec"]) or item["spec"] in specs:
                raise ValueError("a dataset requires unique repo-relative specs")
            specs.add(item["spec"])
            if not all(isinstance(item[k], str) and item[k].strip() for k in ("condition", "preparation", "cleanup")):
                raise ValueError("scenario lifecycle metadata required")
        for key in ("reviewed_on", "expires_on"):
            if row[key] is not None:
                date.fromisoformat(row[key])
    return catalog


def assess_test_data(catalog, tracked_paths, changes, run, today=None):
    catalog = validate_catalog(catalog)
    today = today or date.today()
    tracked = set(tracked_paths) if tracked_paths is not None else None
    observed = {test["id"].split("::", 1)[0] for test in (run or {}).get("tests", [])}
    observed = observed if run else None
    # Discover from actual Git snapshot rather than assuming every documented scenario ran.
    specs = set(p for p in tracked or [] if p.startswith("cypress/e2e/") and p.endswith(".js"))
    if observed is not None:
        specs |= observed
    rows = []
    covered = set()
    known_sources = set()
    for dataset in (catalog or {}).get("datasets", []):
        sources = set(dataset["source_paths"])
        known_sources |= sources
        requirements = dataset["requirements"]
        mapped_specs = {r["spec"] for r in requirements}
        covered |= mapped_specs
        missing = sorted((sources | mapped_specs) - tracked) if tracked is not None else None
        affected = None if changes is None else sorted({
            row["path"] for row in changes
            if {row["path"], row["previous_path"]} & (sources | mapped_specs)
        })
        review_date = date.fromisoformat(dataset["reviewed_on"]) if dataset["reviewed_on"] else None
        expires = date.fromisoformat(dataset["expires_on"]) if dataset["expires_on"] else None
        alerts = []
        if missing:
            alerts.append("catalog_paths_missing_from_snapshot")
        if tracked is None:
            alerts.append("snapshot_unavailable")
        if review_date is None or review_date > today or today - review_date >= timedelta(days=30):
            alerts.append("metadata_review_due")
        if expires and expires <= today:
            alerts.append("declared_expiry_reached")
        if affected:
            alerts.append("source_or_scenario_changed")
        if dataset["classification"] == "unassessed":
            alerts.append("classification_review_required")
        rows.append({**dataset, "missing_paths": missing, "affected_paths": affected,
                     "observed_specs": sorted(mapped_specs & observed) if observed is not None else None,
                     "alerts": alerts,
                     "runtime_readiness": "not_verified"})
    unmapped_sources = None if changes is None else sorted({
        r["path"] for r in changes if any(p and p.startswith(("cypress/fixtures/", "cypress/utils/"))
                                         for p in (r["path"], r["previous_path"]))
        and not {r["path"], r["previous_path"]} & known_sources
    })
    return {"schema": "qa-test-data-assessment/v1", "catalog_available": catalog is not None,
            "snapshot_available": tracked is not None, "assessed_on": today.isoformat(),
            "datasets": rows, "unmapped_specs": sorted(specs - covered) if tracked is not None or observed is not None else None,
            "unmapped_changed_data_paths": unmapped_sources,
            "limitations": ["Metadata describes fields and rules; no raw values are read or exported.",
                            "A catalog mapping or observed test result does not prove all necessary data existed.",
                            "Unmapped scenarios require data-needs review, not automatic data generation.",
                            "Classification and ownership are declarations and require project review."]}

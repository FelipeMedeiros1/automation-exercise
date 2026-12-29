"""Safe restoration demonstration: only internally created disposable SQLite files."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

STEPS = ("restore_timing", "initial_backup", "pipeline_restore", "post_test_cleanup", "post_restore_validation")


def snapshot(connection):
    return connection.execute("SELECT id, state FROM demo_records ORDER BY id").fetchall()


def validate(connection, expected):
    return (connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            and snapshot(connection) == expected)


def demo_restore(commit, run_id):
    """Never accept DB path, server, connection string, credentials, or SQL from caller."""
    checks = {step: "not_run" for step in STEPS}
    failure = False
    try:
        with tempfile.TemporaryDirectory(prefix="qa-db-restore-") as directory:
            db = Path(directory) / "ephemeral.sqlite"
            backup = Path(directory) / "baseline.sqlite"
            expected = [(1, "initial"), (2, "initial")]
            with closing(sqlite3.connect(db)) as conn, closing(sqlite3.connect(backup)) as initial:
                conn.execute("CREATE TABLE demo_records(id INTEGER PRIMARY KEY, state TEXT NOT NULL)")
                conn.executemany("INSERT INTO demo_records VALUES (?, ?)", expected)
                conn.commit()
                conn.backup(initial)
                checks["initial_backup"] = "passed" if validate(initial, expected) else "failed"
                # Demonstrate restore before a scenario after deliberate fixture mutation.
                conn.execute("DELETE FROM demo_records WHERE id=1")
                conn.execute("UPDATE demo_records SET state='changed' WHERE id=2")
                conn.commit()
                if snapshot(conn) == expected:
                    raise RuntimeError("fixture mutation not observed")
                initial.backup(conn)
                checks["restore_timing"] = "passed" if validate(conn, expected) else "failed"
                # Post-test cleanup restores the same verified baseline.
                conn.execute("INSERT INTO demo_records VALUES (3, 'temporary')")
                conn.commit()
                initial.backup(conn)
                checks["pipeline_restore"] = "passed" if validate(conn, expected) else "failed"
                checks["post_restore_validation"] = "passed" if validate(conn, expected) else "failed"
            # TemporaryDirectory removes only the directory it created.
        checks["post_test_cleanup"] = "passed" if not Path(directory).exists() else "failed"
    except (sqlite3.Error, OSError, RuntimeError):
        failure = True
    passed = not failure and all(v == "passed" for v in checks.values())
    return {"schema": "qa-db-restore-demo/v1", "commit": commit, "run_id": run_id,
            "environment": "ephemeral-local-sqlite", "checks": checks,
            "status": "passed" if passed else "failed",
            "limitations": ["Synthetic, disposable SQLite fixture only.",
                            "No application database, external server or production data was accessed.",
                            "This is not proof of recovery time or business-data restoration."]}


def assess_lifecycle(policy, demo, commit, run_id):
    if policy is not None:
        if (not isinstance(policy, dict) or policy.get("schema") != "qa-db-lifecycle/v1"
                or policy.get("environment") != "public-demo"
                or policy.get("mode") != "no_direct_database_access"
                or not isinstance(policy.get("steps"), dict) or set(policy["steps"]) != set(STEPS)
                or not all(isinstance(v, str) and v.strip() for v in policy["steps"].values())):
            raise ValueError("invalid public-demo lifecycle policy")
    evidence = None
    if demo is not None:
        if (not isinstance(demo, dict) or demo.get("schema") != "qa-db-restore-demo/v1"
                or demo.get("environment") != "ephemeral-local-sqlite"
                or demo.get("commit") != commit or not run_id or demo.get("run_id") != run_id
                or not isinstance(demo.get("checks"), dict) or set(demo["checks"]) != set(STEPS)
                or any(v not in ("passed", "failed", "not_run") for v in demo["checks"].values())
                or demo.get("status") not in ("passed", "failed")
                or (demo["status"] == "passed") != all(v == "passed" for v in demo["checks"].values())):
            raise ValueError("restoration demo evidence invalid or stale")
        evidence = {k: demo[k] for k in ("environment", "commit", "run_id", "checks", "status")}
    return {"schema": "qa-db-lifecycle-assessment/v1",
            "application_database": "no_direct_database_access" if policy else "not_assessed",
            "policy": policy, "isolated_demo": evidence,
            "application_restoration_verified": False,
            "limitations": ["Application account cleanup is documented in code, not a full database restoration.",
                            "A passing isolated SQLite demonstration does not validate the application database.",
                            "External restoration requires authorized non-production environment, approved backup, access controls and validation."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    evidence = demo_restore(args.commit, args.run_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return 0 if evidence["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

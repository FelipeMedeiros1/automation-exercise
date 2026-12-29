"""Contract-scoped mock demonstration, isolated from the real Cypress suite."""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import subprocess
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, ProxyHandler

SCENARIOS = {
    "success": (200, {"status": "available"}),
    "service_unavailable": (503, {"error": "dependency_unavailable"}),
    "invalid_response": (200, {"unexpected": True}),
    "unknown_route": (404, {"error": "not_found"}),
}


class MockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Fixed local synthetic routes only; no upstream forwarding.
        scenario = self.path.removeprefix("/mock/") if self.path.startswith("/mock/") else ""
        status, payload = SCENARIOS.get(scenario, SCENARIOS["unknown_route"])
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


@contextmanager
def local_mock():
    # Bind loopback only, ephemeral port, no user URL or external dependency.
    with HTTPServer(("127.0.0.1", 0), MockHandler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=2)


def request(opener, url):
    try:
        with opener.open(url, timeout=2) as response:
            return response.status, response.headers.get_content_type(), json.loads(response.read())
    except HTTPError as response:
        with response:
            return response.code, response.headers.get_content_type(), json.loads(response.read())


def classify_response(status, body):
    if status >= 500:
        return "dependency_unavailable"
    if status != 200:
        return "unexpected_status"
    if not isinstance(body, dict) or body.get("status") != "available":
        return "contract_mismatch"
    return "available"


def demo_mock(commit, run_id):
    expected = {"success": "available", "service_unavailable": "dependency_unavailable",
                "invalid_response": "contract_mismatch", "unknown_route": "unexpected_status"}
    checks = {key: "not_run" for key in expected}
    try:
        with local_mock() as base:
            opener = build_opener(ProxyHandler({}))
            for key, result in expected.items():
                path = "/unregistered" if key == "unknown_route" else "/mock/" + key
                status, content_type, body = request(opener, base + path)
                checks[key] = "passed" if (
                    status == SCENARIOS[key][0] and content_type == "application/json"
                    and classify_response(status, body) == result
                ) else "failed"
    except (OSError, URLError, ValueError):
        pass
    return {"schema": "qa-mock-demo/v1", "commit": commit, "run_id": run_id,
            "environment": "synthetic-loopback-http", "checks": checks,
            "status": "passed" if all(x == "passed" for x in checks.values()) else "failed",
            "limitations": ["Synthetic HTTP contract only; no real upstream dependency was contacted.",
                            "No Cypress interception, external integration or timeout resilience is verified."]}


def discover_dependency_refs(commit):
    """Return path-only heuristic candidates from a Git snapshot; never print matched values."""
    if not isinstance(commit, str) or not commit.isalnum():
        return None
    pattern = r"cy\.request|cy\.intercept|fetch[[:space:]]*\(|axios|XMLHttpRequest|Cypress\.env|baseUrl|https?://|createConnection|connect[[:space:]]*\("
    result = subprocess.run(["git", "grep", "-l", "-z", "-E", pattern, commit, "--", "cypress/", "cypress.config.js"],
                            capture_output=True, check=False)
    if result.returncode not in (0, 1):
        return None
    paths = result.stdout.decode("utf-8", errors="surrogateescape").split("\0")
    return sorted({p.split(":", 1)[1] for p in paths if ":" in p})


def assess_mocks(catalog, demo, commit, run_id, discovered=None, changes=None):
    dependencies = []
    if catalog is not None:
        if not isinstance(catalog, dict) or catalog.get("schema") != "qa-mock-catalog/v1" or not isinstance(catalog.get("dependencies"), list):
            raise ValueError("invalid mock catalog")
        seen = set()
        for dep in catalog["dependencies"]:
            if not isinstance(dep, dict) or set(dep) != {"id", "name", "source_refs", "status", "review_note", "dependency_type", "control", "mock_need", "potential_impact", "required_evidence"}:
                raise ValueError("mock catalog must contain metadata only")
            if not all(isinstance(dep[k], str) and dep[k].strip() for k in ("id", "name", "review_note", "potential_impact", "required_evidence")):
                raise ValueError("dependency identity and review note required")
            if dep["id"] in seen or dep["status"] != "not_configured":
                raise ValueError("duplicate dependency or unsupported mock activation")
            seen.add(dep["id"])
            if (dep["dependency_type"] not in ("http_api", "external_ui", "authentication", "database", "environment")
                    or dep["control"] not in ("public_demo_external", "unknown")
                    or dep["mock_need"] not in ("review_required", "not_assessed")):
                raise ValueError("invalid dependency boundary or mock need")
            if not isinstance(dep["source_refs"], list) or not dep["source_refs"] or not all(
                isinstance(p, str) and (p.startswith("cypress/") or p.startswith("quality/") or p == "cypress.config.js") and ".." not in p.split("/") for p in dep["source_refs"]
            ):
                raise ValueError("source references required")
            affected = None if changes is None else sorted({r["path"] for r in changes
                       if {r["path"], r["previous_path"]} & set(dep["source_refs"])})
            dependencies.append({**dep, "affected_paths": affected})
    evidence = None
    if demo is not None:
        if (not isinstance(demo, dict) or demo.get("schema") != "qa-mock-demo/v1"
                or demo.get("environment") != "synthetic-loopback-http"
                or demo.get("commit") != commit or not run_id or demo.get("run_id") != run_id
                or not isinstance(demo.get("checks"), dict) or set(demo["checks"]) != set(SCENARIOS)
                or any(v not in ("passed", "failed", "not_run") for v in demo["checks"].values())
                or demo.get("status") not in ("passed", "failed")
                or (demo["status"] == "passed") != all(v == "passed" for v in demo["checks"].values())):
            raise ValueError("invalid or stale mock demo evidence")
        evidence = {key: demo[key] for key in ("environment", "commit", "run_id", "checks", "status")}
    mapped = {p for d in dependencies for p in d["source_refs"]}
    return {"schema": "qa-mock-assessment/v1", "catalog_available": catalog is not None,
            "dependencies": dependencies, "isolated_mock_demo": evidence,
            "heuristic_dependency_paths": discovered,
            "unmapped_dependency_candidates": sorted(set(discovered) - mapped) if discovered is not None else None,
            "real_integration_verified_by_mock": False,
            "limitations": ["Listed dependencies are candidates, not configured mocks.",
                            "Mock evidence is separate from Cypress E2E evidence and must not inflate its pass rate.",
                            "Actual contracts, versioning and real integration validation require authorized evidence.",
                            "Path-only static matching is heuristic; indirect or dynamic dependencies may be missed."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = demo_mock(args.commit, args.run_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Synthetic data-driven mock and contract drift review; no external service calls."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, ProxyHandler, Request

DEFAULT_CONTRACT = Path(__file__).resolve().parents[1] / "quality/data-driven-mock-contract.json"
INPUTS = {"vip": {"segment": "vip"}, "standard": {"segment": "standard"},
          "unsupported": {"segment": "unsupported"}, "missing": {}}
KNOWN_RESPONSES = ({"tier": "vip", "service": "priority"}, {"tier": "standard", "service": "standard"},
                   {"error": "invalid_segment"})


def provider_response(body):
    """Synthetic provider implementation; independent of consumer expectations."""
    if isinstance(body, dict) and set(body) == {"segment"}:
        if body["segment"] == "vip":
            return 200, {"tier": "vip", "service": "priority"}
        if body["segment"] == "standard":
            return 200, {"tier": "standard", "service": "standard"}
    return 400, {"error": "invalid_segment"}


def validate_contract(contract):
    if (not isinstance(contract, dict) or set(contract) != {"schema", "version", "method", "endpoint", "scenarios"}
            or contract["schema"] != "qa-data-driven-mock-contract/v1"
            or not isinstance(contract["version"], str) or not contract["version"].strip()
            or contract["method"] != "POST" or contract["endpoint"] != "/mock/customer"
            or not isinstance(contract["scenarios"], dict) or set(contract["scenarios"]) != set(INPUTS)):
        raise ValueError("unsupported synthetic contract")
    for key, scenario in contract["scenarios"].items():
        if (not isinstance(scenario, dict) or set(scenario) != {"request", "expected_status", "expected_response"}
                or scenario["request"] != INPUTS[key] or type(scenario["expected_status"]) is not int
                or scenario["expected_status"] not in (200, 400)
                or scenario["expected_response"] not in KNOWN_RESPONSES):
            raise ValueError("contract must use only approved synthetic fixture inputs and responses")
    return contract


def contract_digest(contract):
    return sha256(json.dumps(contract, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/mock/customer":
            self.send_error(404)
            return
        # Only a tiny synthetic JSON request, no forwarding and no raw-input log.
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 256:
                raise ValueError("invalid request size")
            body = json.loads(self.rfile.read(size))
        except (ValueError, TypeError):
            body = None
        status, response = provider_response(body)
        payload = json.dumps(response).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_):
        pass


@contextmanager
def mock_server():
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/mock/customer"
        finally:
            server.shutdown()
            thread.join(timeout=2)


def request_demo(url, synthetic_input):
    request = Request(url, data=json.dumps(synthetic_input).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open(request, timeout=2) as response:
            return response.status, json.loads(response.read())
    except HTTPError as response:
        with response:
            return response.code, json.loads(response.read())


def compare(expected, observed_status, observed_response):
    differences = []
    if observed_status != expected["expected_status"]:
        differences.append("http_status_mismatch")
    if observed_response != expected["expected_response"]:
        differences.append("response_contract_mismatch")
    return differences


def demo(commit, run_id, contract):
    contract = validate_contract(contract)
    results = {}
    try:
        with mock_server() as url:
            for key, expected in contract["scenarios"].items():
                status, response = request_demo(url, expected["request"])
                # Only known synthetic responses can enter artifacts.
                safe_response = response if response in KNOWN_RESPONSES else None
                differences = compare(expected, status, safe_response)
                results[key] = {"scenario": key, "http_status": status, "synthetic_response": safe_response,
                                "differences": differences, "status": "passed" if not differences else "failed"}
    except (OSError, URLError, ValueError):
        pass
    return {"schema": "qa-data-driven-mock-demo/v1", "commit": commit, "run_id": run_id,
            "environment": "synthetic-loopback-http", "contract_version": contract["version"],
            "contract_digest": contract_digest(contract), "results": results,
            "status": "passed" if len(results) == len(INPUTS) and all(r["status"] == "passed" for r in results.values()) else "failed",
            "real_provider_verified": False}


def assess(contract, evidence, mocks, changes, commit, run_id):
    if contract is not None:
        validate_contract(contract)
    valid_evidence = None
    if evidence is not None:
        if (contract is None or not isinstance(evidence, dict) or evidence.get("schema") != "qa-data-driven-mock-demo/v1"
                or evidence.get("environment") != "synthetic-loopback-http" or evidence.get("commit") != commit
                or not run_id or evidence.get("run_id") != run_id or evidence.get("contract_version") != contract["version"]
                or evidence.get("contract_digest") != contract_digest(contract)
                or not isinstance(evidence.get("results"), dict) or not set(evidence["results"]) <= set(INPUTS)
                or evidence.get("real_provider_verified") is not False):
            raise ValueError("data-driven mock evidence is invalid or stale")
        for key, row in evidence["results"].items():
            if (not isinstance(row, dict) or set(row) != {"scenario", "http_status", "synthetic_response", "differences", "status"}
                    or row["scenario"] != key or type(row["http_status"]) is not int
                    or (row["synthetic_response"] is not None and row["synthetic_response"] not in KNOWN_RESPONSES)):
                raise ValueError("invalid synthetic result")
            diffs = compare(contract["scenarios"][key], row["http_status"], row["synthetic_response"])
            if row["differences"] != diffs or row["status"] != ("failed" if diffs else "passed"):
                raise ValueError("inconsistent contract result")
        passed = len(evidence["results"]) == len(INPUTS) and all(r["status"] == "passed" for r in evidence["results"].values())
        if evidence.get("status") != ("passed" if passed else "failed"):
            raise ValueError("inconsistent overall status")
        valid_evidence = {key: evidence[key] for key in ("environment", "commit", "run_id", "contract_version",
                                                         "contract_digest", "results", "status", "real_provider_verified")}
    review = []
    for item in (mocks or {}).get("dependencies", []):
        affected = item["affected_paths"]
        review.append({"dependency": item["id"], "affected_paths": affected,
                       "status": "review_required" if affected else "not_assessed",
                       "real_contract_verified": False,
                       "recommended_action": "Review provider and consumer contracts with QA and Development; update mock only after approval."})
    contract_files = {"quality/mock-contracts.json", "quality/data-driven-mock-contract.json",
                      "scripts/quality_mock_management.py", "scripts/quality_data_driven_mock.py"}
    fixture_changes = None if changes is None else sorted({r["path"] for r in changes
                       if {r["path"], r["previous_path"]} & contract_files})
    return {"schema": "qa-mock-contract-drift-assessment/v1", "contract_available": contract is not None,
            "comparison_available": changes is not None, "fixture_changes": fixture_changes,
            "dependency_reviews": review, "unmapped_dependency_candidates": (mocks or {}).get("unmapped_dependency_candidates"),
            "synthetic_contract_evidence": valid_evidence, "real_provider_contract": "not_verified",
            "limitations": ["Git path change is a drift review signal, not proof of an upstream contract change.",
                            "Synthetic consumer expectations are compared to local provider responses only.",
                            "Real provider/consumer contract testing requires approved contracts and an authorized test environment."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--contract", type=Path, default=DEFAULT_CONTRACT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = demo(args.commit, args.run_id, json.loads(args.contract.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

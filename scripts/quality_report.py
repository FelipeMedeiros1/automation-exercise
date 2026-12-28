"""Create a sanitized QA run and offline report from Mochawesome JSON."""
import argparse
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import sys

from quality_insights import analyze_runs, validate_run


def state_of(test):
    state = test.get("state")
    flags = {"passed": test.get("pass") is True, "failed": test.get("fail") is True,
             "skipped": test.get("pending") is True or test.get("skipped") is True}
    explicit = {"passed": "passed", "failed": "failed", "pending": "skipped", "skipped": "skipped"}.get(state)
    marked = [name for name, flag in flags.items() if flag]
    if len(marked) > 1 or (explicit and marked and explicit != marked[0]):
        return "unknown"
    return explicit or (marked[0] if len(marked) == 1 else "unknown")


def normalize_spec(value):
    # Keep repo-relative Cypress spec paths portable between CI runners.
    value = str(value or "").replace("\\", "/")
    if not value:
        return ""
    if "/cypress/" in value:
        return "cypress/" + value.rsplit("/cypress/", 1)[1]
    if value.startswith("/") or (len(value) > 1 and value[1] == ":"):
        raise ValueError("absolute spec path outside cypress; sanitize input first")
    return value.removeprefix("./")


def collect_tests(report):
    if not isinstance(report, dict) or not isinstance(report.get("results"), list):
        raise ValueError("Mochawesome report must contain a results list")
    observed = []

    def visit(suite, spec="", titles=()):
        if not isinstance(suite, dict):
            raise ValueError("invalid suite object")
        spec = normalize_spec(suite.get("file") or suite.get("fullFile") or spec)
        title = suite.get("title")
        parents = titles + ((title,) if isinstance(title, str) and title else ())
        tests = suite.get("tests", [])
        children = suite.get("suites", [])
        if not isinstance(tests, list) or not isinstance(children, list):
            raise ValueError("invalid suite tests or children")
        for case in tests:
            if not isinstance(case, dict):
                raise ValueError("invalid test object")
            name = case.get("fullTitle") or " > ".join(parents + (str(case.get("title") or ""),))
            if not spec or not name.strip():
                raise ValueError("test lacks stable spec or full title")
            observed.append({"id": f"{spec}::{name}", "status": state_of(case)})
        for child in children:
            visit(child, spec, parents)
    for result in report["results"]:
        visit(result)
    return observed


def make_run(report, run_id, commit, suite, environment, occurred_at):
    # Does not include error messages, raw logs, screenshots, tokens or arbitrary payloads.
    return validate_run({"schema": "qa-run/v1", "run_id": run_id, "commit": commit,
                         "suite": suite, "environment": environment, "occurred_at": occurred_at,
                         "tests": collect_tests(report)})


def html_report(insights):
    esc = lambda v: escape(str(v))
    parts = ['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>QA Quality Insights</title>',
             '<style>body{font:16px system-ui;margin:32px;max-width:1100px;color:#19354a}table{border-collapse:collapse;width:100%;margin:16px 0}th,td{border:1px solid #d8e0e4;padding:9px;text-align:left}th{background:#edf4f6}caption{text-align:left;font-weight:700}.bar{height:12px;background:#167f75;border-radius:3px}.track{background:#e6eef0;width:100%;min-width:65px}small{color:#526675}.note{background:#fff3d1;padding:12px}section{margin:24px 0}</style>',
             '<h1>QA Quality Insights</h1><p class="note">Resultados observados, não garantem uma execução completa. Não representam o status global do pipeline. Candidatos flaky exigem investigação.</p>']
    for group in insights["groups"]:
        parts.append(f'<section><h2>{esc(group["suite"])} — {esc(group["environment"])}</h2>')
        parts.append('<table><caption>Histórico de execuções comparáveis por suite e ambiente</caption><thead><tr><th>Run / data / commit</th><th>Total</th><th>Aprovados</th><th>Falhas</th><th>Ignorados</th><th>Desconhecidos</th><th>Taxa de sucesso (denominador)</th></tr></thead><tbody>')
        for run in group["trend"]:
            rate = run["pass_rate_percent"]
            cell = 'N/A' if rate is None else f'{rate:.2f}% <div class="track"><div class="bar" style="width:{rate:.2f}%"></div></div>'
            parts.append(f'<tr><td>{esc(run["run_id"])}<br><small>{esc(run["occurred_at"])}<br>{esc(run["commit"])}</small></td>' +
                         ''.join(f'<td>{run[key]}</td>' for key in ("total_observed","passed","failed","skipped","unknown")) +
                         f'<td>{cell} (n={run["pass_rate_denominator"]})</td></tr>')
        parts.append('</tbody></table><h3>Candidatos flaky no mesmo commit</h3>')
        if not group["flaky_candidates"]:
            parts.append('<p>Nenhum candidato identificado nos dados disponíveis. Isto não comprova ausência de flakiness.</p>')
        else:
            parts.append('<ul>')
            for item in group["flaky_candidates"]:
                parts.append(f'<li>{esc(item["test_id"])} — commit {esc(item["commit"])}; aprovados: {esc(", ".join(item["passed_run_ids"]))}; falhas: {esc(", ".join(item["failed_run_ids"]))}.</li>')
            parts.append('</ul>')
        parts.append('</section>')
    parts.append('<h2>Limitações</h2><ul>' + ''.join(f'<li>{esc(text)}</li>' for text in insights["limitations"]) + '</ul>')
    parts.append('<p>Revise os dados e a comparabilidade antes de compartilhar. IA, e-mail e SharePoint não são executados por este coletor.</p></html>')
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--suite", required=True)
    parser.add_argument("--environment", required=True)
    parser.add_argument("--occurred-at", default=None)
    parser.add_argument("--history", nargs="*", type=Path, default=[])
    parser.add_argument("--allow-missing", action="store_true",
                        help="Only skip a missing report; do not convert invalid reports into successes.")
    args = parser.parse_args()
    if not args.input.is_file() and args.allow_missing:
        print(f"No test evidence available: {args.input}", file=sys.stderr)
        return
    try:
        current = make_run(json.loads(args.input.read_text(encoding="utf-8")), args.run_id,
                           args.commit, args.suite, args.environment,
                           args.occurred_at or datetime.now(timezone.utc).isoformat())
        previous = [json.loads(path.read_text(encoding="utf-8")) for path in args.history]
        insights = analyze_runs([*previous, current])
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "run.json").write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (args.output / "insights.json").write_text(json.dumps(insights, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (args.output / "index.html").write_text(html_report(insights), encoding="utf-8")
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"Quality evidence unavailable: {exc}\n")


if __name__ == "__main__":
    main()

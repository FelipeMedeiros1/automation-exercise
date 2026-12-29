"""Generate a management-friendly report from validated QA evidence, never release approval."""
from html import escape
from quality_insights import analyze_runs, summarize, validate_run
from quality_raci import validate_raci

ROLES = [
    ("QA / Test Engineer", "Maintain test mapping, investigate failures, update tests and evidence."),
    ("Development", "Investigate suspected product defects and implement approved corrections."),
    ("DevOps / Platform", "Investigate pipeline, dependency and environment failures."),
    ("QA Lead", "Review risks, coverage gaps, classifications and report quality."),
    ("Product Owner / Delivery Lead", "Confirm expected behavior, business impact and release decisions."),
]


def build_report(run, audit, suite_outcome="unknown", history=(), raci=None):
    current = summarize(validate_run(run)) if run else None
    responsibility_matrix = validate_raci(raci)
    if suite_outcome not in ("success", "failure", "cancelled", "skipped", "unknown"):
        raise ValueError("unsupported suite outcome")
    changes = audit["changes"]
    failures = audit["maintenance_plan"]["failure_reviews"]
    risks = audit["risk_assessment"]["registered_risks"]
    critical = [r for r in risks if r["priority"] == "critical"]
    failure_rows = []
    for failure in failures or []:
        linked = [r["id"] for r in critical if any(
            t["spec"] == failure["spec"] and t["status"] == "failed" for t in r["mitigation_tests"])]
        failure_rows.append({"test_id": failure["test_id"], "classification": failure["classification"],
                             "critical_risk_links": linked,
                             "severity": "critical_risk_link_review" if linked else "not_assessed",
                             "action": failure["next_action"]})
    groups = []
    if run:
        # Only compatible suite and environment; current execution must remain present.
        compared = [validate_run(r) for r in history]
        compared = [r for r in compared if r["suite"] == run["suite"] and r["environment"] == run["environment"]]
        groups = analyze_runs([*compared, run])["groups"]
    gap_count = None if changes is None else sum(
        r["assessment"] != "mapped_tests_passed_not_coverage_proof" for r in changes)
    warnings = list(audit["warnings"])
    actions = []
    if suite_outcome == "failure" or (current and current["failed"]):
        actions.append(("Investigate observed failures; preserve expectations until triage is approved.", "QA / Development"))
    if not current or not current["total_observed"]:
        actions.append(("Collect missing execution evidence and verify suite completion.", "QA / DevOps"))
    if changes is None:
        actions.append(("Provide a verifiable Git baseline and repeat the audit.", "QA / DevOps"))
    elif gap_count:
        actions.append(("Review changes without passing mapped test evidence.", "QA / Test Engineer"))
    if any(r["review_due"] or r["score"] is None or r["mitigation_status"] != "observed_pass_not_resolution" for r in risks):
        actions.append(("Review registered risks and mitigation evidence.", "QA Lead / Risk Owner"))
    if not risks:
        actions.append(("Assess risks with owners and approve the initial risk register.", "QA Lead / Delivery Lead"))
    if any(c["status"] == "review_required" for c in audit["risk_assessment"]["common_risk_checks"]):
        actions.append(("Investigate common risk signals; do not infer root causes.", "QA Lead / DevOps"))
    if any(v is None or (isinstance(v, dict) and "percent" in v and v["percent"] is None) for v in audit["metrics"].values()):
        actions.append(("Provide attributable inventory, defect and build evidence for missing indicators.", "QA Lead / Metric Owner"))
    data = audit.get("test_data")
    if data and (not data["catalog_available"] or data["unmapped_specs"]
                 or data["unmapped_changed_data_paths"] or any(d["alerts"] for d in data["datasets"])):
        actions.append(("Review test data requirements, source changes, lifecycle and missing mappings.", "QA / Data Owner"))
    db = audit.get("database_lifecycle")
    if db and not db["application_restoration_verified"]:
        actions.append(("Confirm authorized test database backup/restore policy where applicable; review cleanup gaps.", "QA / DevOps / Data Owner"))
    drift = audit.get("mock_contract_drift")
    if drift and (drift["fixture_changes"] or drift["unmapped_dependency_candidates"] or
                  any(d["status"] == "review_required" for d in drift["dependency_reviews"])):
        actions.append(("Review changed mock and dependency contracts with QA and Development.", "Test Owner / API Owner"))
    actions.append(("Review release readiness against acceptance criteria and residual risks.", "Product Owner / Delivery Lead"))
    # No global green status: only actual step outcome and evidence availability.
    return {"schema": "qa-executive-report/v1", "commit": audit["head"], "base": audit["base"],
            "suite_outcome": suite_outcome, "observed_run": current,
            "changed_paths": audit["changed_file_count"], "paths_requiring_coverage_review": gap_count,
            "metrics": audit["metrics"], "failure_reviews": failure_rows if failures is not None else None,
            "critical_registered_risks": [r["id"] for r in critical],
            "trends": groups, "actions": [{"action": a, "suggested_role": r} for a, r in actions],
            "roles": [{"role": r, "responsibility": d} for r, d in ROLES],
            "raci": responsibility_matrix,
            "raci_governance": audit.get("raci_governance"),
            "genai_raci_governance": audit.get("genai_raci_governance"),
            "test_data": data,
            "database_lifecycle": db,
            "tdm_providers": audit.get("tdm_providers"),
            "mock_management": audit.get("mock_management"),
            "mock_contract_drift": audit.get("mock_contract_drift"),
            "tool_poc": audit.get("tool_poc"),
            "warnings": warnings,
            "limitations": ["Observed results are not evidence of full coverage or release approval.",
                            "A critical-risk link is not a verified failure severity or root cause.",
                            "Historical comparisons require compatible evidence; one run is not a trend.",
                            "Roles are suggested; actual owners require project confirmation."]}


def display(value):
    return "N/A" if value is None else str(value)


def html_report(report):
    def e(value):
        return escape(display(value), quote=True)

    def table(headers, rows):
        return '<table><thead><tr>' + ''.join(f'<th scope="col">{e(x)}</th>' for x in headers) + '</tr></thead><tbody>' + ''.join(
            '<tr>' + ''.join(f'<td>{e(x)}</td>' for x in row) + '</tr>' for row in rows) + '</tbody></table>'

    cur = report["observed_run"]
    keys = ("total_observed", "passed", "failed", "skipped", "unknown", "pass_rate_percent")
    metrics = [
        ("Testes automatizáveis", "automatable_tests"),
        ("Efetividade dos scripts", "script_effectiveness"),
        ("Taxa de falha de build atribuída à automação", "build_failure_rate_due_to_test_automation"),
        ("Taxa de sucesso das builds", "build_success_rate"),
        ("Tempo de execução informado (ms)", "suite_execution_ms"),
    ]
    rows = []
    for label, key in metrics:
        v = report["metrics"].get(key)
        if v is None:
            rows.append((label, None, None, None))
        elif "percent" in v:
            src = v["source"]
            rows.append((label, f"{v['percent']}%" if v["percent"] is not None else None,
                         f"{v['numerator']}/{v['denominator']}", f"{src['source']} | {src['period']} | {src['owner']}"))
        else:
            rows.append((label, v["value"], None, v["source"] + " | " + v["scope"]))
    parts = ['<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>QA Agents — Relatório executivo</title><style>body{font:16px system-ui;color:#142f42;background:#f4f7f8;margin:0}main{max-width:1100px;margin:auto;padding:24px}section{background:white;border:1px solid #d8e1e7;padding:22px;margin:18px 0;border-radius:8px;overflow-wrap:anywhere}h1,h2{color:#164b60}table{border-collapse:collapse;width:100%;margin:12px 0}th,td{border:1px solid #d8e1e7;padding:9px;text-align:left;vertical-align:top}th{background:#eaf3f5}dt{font-weight:bold}dd{margin-bottom:8px}.note{background:#fff5d8;padding:12px}a{color:#075c79}small{color:#455}</style></head><body><main>',
             '<h1>QA Agents — Relatório executivo e técnico</h1><p>Automação contínua · Evidências de qualidade</p>',
             '<section><h2>1. Resumo executivo</h2>',
             f'<p>Commit: <code>{e(report["commit"])}</code><br>Baseline: <code>{e(report["base"] or None)}</code></p>',
             f'<p>Resultado da etapa Cypress: <strong>{e(report["suite_outcome"])}</strong>. Arquivos alterados: {e(report["changed_paths"])}. Arquivos que exigem revisão de cobertura: {e(report["paths_requiring_coverage_review"])}.</p>',
             '<p class="note">O resultado da etapa não representa aprovação de release. N/A significa evidência indisponível.</p>']
    if cur:
        parts.append(f'<p>Suite: {e(cur["suite"])} | Ambiente: {e(cur["environment"])} | Execução: {e(cur["run_id"])} | Data: {e(cur["occurred_at"])}</p>')
    parts.append(table(("Observados", "Aprovados", "Falharam", "Ignorados", "Desconhecidos", "Taxa de sucesso (%)"),
                       [[cur[k] if cur else None for k in keys]]))
    parts.extend(['</section><section><h2>2. Métricas de automação</h2>',
                  table(("Indicador", "Valor", "Numerador/denominador", "Fonte, período e responsável"), rows),
                  '</section><section><h2>3. Falhas críticas e investigação</h2>'])
    failures = report["failure_reviews"]
    if failures is None:
        parts.append('<p>Sem evidência de execução para classificar falhas.</p>')
    elif not failures:
        parts.append('<p>Nenhuma falha observada nos resultados disponíveis; não comprova ausência de defeitos.</p>')
    else:
        parts.append(table(("Teste", "Classificação", "Risco crítico associado", "Próxima ação"),
                           [(r["test_id"], r["classification"], ", ".join(r["critical_risk_links"]) or "Severidade não avaliada", r["action"]) for r in failures]))
    parts.append('<p>Associação a risco crítico não confirma gravidade ou causa da falha.</p></section><section><h2>4. Tendências e insights</h2>')
    if not report["trends"]:
        parts.append('<p>N/A — histórico comparável indisponível.</p>')
    for group in report["trends"]:
        if len(group["trend"]) < 2:
            parts.append('<p>Uma única execução observada; tendência não calculada.</p>')
        parts.append(table(("Execução", "Data", "Aprovados", "Falhas", "Taxa de sucesso (%)"),
                           [(r["run_id"], r["occurred_at"], r["passed"], r["failed"], r["pass_rate_percent"]) for r in group["trend"]]))
        parts.append(f'<p>Candidatos flaky nas evidências comparáveis: {len(group["flaky_candidates"])}. Exigem investigação.</p>')
    raci = report.get("raci")
    raci_html = '<p>Não configurada — revisar papéis e responsabilidades.</p>'
    if raci:
        raci_html = (f'<p>Status declarado: {e(raci["status"])}. A matriz atribui papéis, não pessoas.</p>'
                     + table(("Atividade", *raci["roles"]), [
                         (row["activity"], *(row["assignments"][role] for role in raci["roles"]))
                         for row in raci["activities"]])
                     + '<p>' + ' · '.join(e(v) for v in raci["legend"].values()) + '</p>')
    governance = report.get("raci_governance")
    if governance:
        raci_html += '<h4>Roteiro de decisão e comunicação</h4>'
        raci_html += table(("Atividade", "Executa", "Aprova", "Consultar antes de decidir", "Informar após decisão"),
                           [(r["activity"], ", ".join(r["execute"]), r["approve"], ", ".join(r["consult_before_decision"]),
                             ", ".join(r["inform_after_decision"])) for r in governance["activities"] or []])
        raci_html += '<p>Validação estrutural: ' + e(governance["validation_status"]) + '. Sinais para revisão: ' + e(len(governance["review_signals"])) + '.</p>'
        raci_html += '<p><a href="raci-governance.json">Alertas de responsabilidade e concentração de aprovação</a></p>'
    genai = report.get("genai_raci_governance")
    if genai and genai["matrix_available"]:
        raci_html += '<h4>Referência RACI para engenharia de testes com GenAI</h4>'
        raci_html += '<p>Referência separada da matriz operacional. Lacunas de aprovador permanecem não definidas até revisão humana.</p>'
        raci_html += table(("Atividade", "Executa", "Aprova", "Consultados", "Informados"), [
            (r["activity"], ", ".join(r["execute"]), r["approve"], ", ".join(r["consult_before_decision"]),
             ", ".join(r["inform_after_decision"])) for r in genai["activities"] or []])
        raci_html += '<p>Validação: ' + e(genai["validation_status"]) + '. <a href="genai-raci-governance.json">Lacunas da referência GenAI</a></p>'
    data = report.get("test_data")
    data_html = '<p>Catálogo de dados não disponível.</p>'
    if data:
        data_html = table(("Conjunto de dados", "Origem", "Campos necessários", "Abordagens", "Alertas"),
                          [(d["id"], d["source_kind"], ", ".join(d["fields"]), ", ".join(d["creation_approaches"]), ", ".join(d["alerts"]) or "Nenhum sinal observado")
                           for d in data["datasets"]])
        data_html += '<h4>Riscos de uso simultâneo dos dados</h4>' + table(
            ("Conjunto", "Uso único / reutilização", "Estado temporário / compartilhado", "Impacto em assertivas", "Controle recomendado"),
            [(d["id"], *(check["status"] + ": " + display(check["declared_value"]) for check in d["concurrency_review"]["checks"]),
              d["concurrency_review"]["recommended_control"]) for d in data["datasets"] if "concurrency_review" in d])
        data_html += '<p>Associação ao mesmo catálogo não comprova compartilhamento da mesma instância ou conflito em paralelo.</p>'
        data_html += '<p>Specs sem mapeamento declarado: ' + e(len(data["unmapped_specs"]) if data["unmapped_specs"] is not None else None) + '. A disponibilidade em execução não foi comprovada.</p><p><a href="test-data-assessment.json">Catálogo, condições e ciclo de vida por cenário</a></p>'
    db = report.get("database_lifecycle")
    db_html = '<p>Sem evidência de restauração.</p>'
    if db:
        demo = db["isolated_demo"]
        db_html = '<p>Banco da aplicação: ' + e(db["application_database"]) + '. Restauração real não verificada.</p>'
        if demo:
            db_html += '<p>Demonstração SQLite descartável: ' + e(demo["status"]) + '</p>' + table(
                ("Etapa demonstrada", "Resultado"), list(demo["checks"].items()))
        else:
            db_html += '<p>Demonstração isolada: N/A.</p>'
        db_html += '<p><a href="database-lifecycle-assessment.json">Política e evidência de restauração</a></p>'
    providers = report.get("tdm_providers")
    provider_html = '<p>Sem catálogo de ferramentas.</p>'
    if providers:
        provider_html = '<p>Ferramentas candidatas, sem integração externa verificada.</p>' + table(
            ("Ferramenta", "Avaliação", "Integração"), [(p["name"], p["review_status"], p["integration_status"]) for p in providers["providers"]])
        provider_html += '<p><a href="tdm-provider-assessment.json">Critérios, evidências e status de avaliação</a></p>'
    mocks = report.get("mock_management")
    mock_html = '<p>Sem evidência de mocks.</p>'
    if mocks:
        demo = mocks["isolated_mock_demo"]
        mock_html = '<p>Demonstração HTTP isolada: ' + e(demo["status"] if demo else None) + '. Não representa integração real da aplicação.</p>'
        if demo:
            mock_html += table(("Cenário sintético", "Resultado"), list(demo["checks"].items()))
            mock_html += '<p>Versão da fixture: ' + e(demo.get("fixture_version")) + '. Responsável: QA ou desenvolvedor proprietário do teste (proposta).</p>'
            mock_html += table(("Mock", "Teste", "HTTP", "Horário UTC"),
                               [(v["mock_id"], v["test_id"], v["http_status"], v["used_at"]) for v in demo.get("usage", [])])
            mock_html += '<p><a href="mock-usage.json">Log de utilização dos mocks</a></p>' 
        mock_html += table(("Dependência candidata", "Tipo", "Necessidade de mock"), [(d["name"], d["dependency_type"], d["mock_need"]) for d in mocks["dependencies"]])
        mock_html += '<p>Arquivos candidatos sem mapeamento: ' + e(len(mocks["unmapped_dependency_candidates"]) if mocks["unmapped_dependency_candidates"] is not None else None) + '.</p>'
        mock_html += '<p><a href="mock-assessment.json">Catálogo de dependências e evidência de mocks</a></p>'
    drift = report.get("mock_contract_drift")
    drift_html = '<p>Sem evidência de contrato.</p>'
    if drift:
        demo = drift["synthetic_contract_evidence"]
        drift_html = '<p>Contrato real do fornecedor: não verificado. Evidência sintética: ' + e(demo["status"] if demo else None) + '.</p>'
        if demo:
            drift_html += table(("Cenário baseado em dados", "HTTP", "Resultado"), [(d["scenario"], d["http_status"], d["status"]) for d in demo["results"].values()])
        drift_html += table(("Dependência", "Revisão de divergência"), [(d["dependency"], d["status"]) for d in drift["dependency_reviews"]])
        drift_html += '<p><a href="mock-contract-drift-assessment.json">Avaliação de contratos e dados sintéticos</a></p>'
    poc = report.get("tool_poc")
    poc_html = '<p>PoC de ferramentas não configurada.</p>'
    if poc:
        poc_html = '<p>Seleção de ferramenta: decisão humana baseada em evidências; sem benchmark comparativo executado.</p>' + table(
            ("Ferramenta", "Contexto", "Avaliação pendente"), [(d["name"], d["role"], d["review_pending"]) for d in poc["candidates"]])
        decision = poc.get("contextual_recommendation")
        if decision:
            poc_html += '<p>Recomendação contextual: ' + e(decision["decision"]) + ' | Candidatos: ' + e(", ".join(decision["recommended_candidate_ids"]) or None) + '.</p>'
            poc_html += table(("Candidato", "Status", "Critérios pendentes", "Pontuação de política (%)"),
                              [(d["name"], d["status"], ", ".join(d["missing_criteria"]), d["policy_score_percent"]) for d in decision["candidates"]])
            lifecycle = decision.get("poc_lifecycle")
            if lifecycle:
                poc_html += '<h4>Plano de execução da PoC</h4>' + table(
                    ("Etapa", "Ação", "Papel sugerido", "Status", "Data prevista"), [
                        (r["title"], r["action"], r["suggested_role"], r["status"], r["due_on"])
                        for r in lifecycle["stages"]])
                poc_html += '<p>Datas e recursos não confirmados não são presumidos. Etapas concluídas requerem evidências.</p>'
        poc_html += '<p><a href="tool-poc-assessment.json">Protocolo, critérios e evidências da PoC</a></p>'
    parts.extend(['</section><section><h2>5. Planejamento e ações futuras</h2>',
                  table(("Ação", "Papel sugerido"), [(a["action"], a["suggested_role"]) for a in report["actions"]]),
                  '<h3>Gestão de dados de teste</h3>', data_html,
                  '<h3>Restauração do banco de dados</h3>', db_html,
                  '<h3>Ferramentas de gestão de dados</h3>', provider_html,
                  '<h3>Gestão de mocks</h3>', mock_html,
                  '<h3>Evolução de contratos e mocks baseados em dados</h3>', drift_html,
                  '<h3>PoC e seleção de ferramentas</h3>', poc_html,
                  '<h3>Matriz RACI</h3>', raci_html,
                  '<h3>Descrição de papéis (referência complementar)</h3>', table(("Papel", "Responsabilidade"), [(r["role"], r["responsibility"]) for r in report["roles"]]),
                  '<h3>Evidências técnicas</h3><ul><li><a href="change-audit.json">Auditoria de mudanças</a></li><li><a href="risk-assessment.json">Avaliação de riscos</a></li><li><a href="maintenance-plan.json">Plano de manutenção</a></li></ul>',
                  '<h3>Limitações e alertas</h3><ul>' + ''.join(f'<li>{e(x)}</li>' for x in report["warnings"] + report["limitations"]) + '</ul></section></main></body></html>'])
    return "\n".join(parts)


def job_summary(report):
    # Only fixed labels and validated numbers: no untrusted test titles or input paths.
    cur = report["observed_run"]
    return "\n".join([
        "## QA Agents — Resumo executivo",
        f"- Etapa Cypress: **{report['suite_outcome']}**",
        f"- Testes observados: {display(cur['total_observed'] if cur else None)}",
        f"- Aprovados: {display(cur['passed'] if cur else None)} | Falhas: {display(cur['failed'] if cur else None)}",
        f"- Arquivos alterados: {display(report['changed_paths'])}",
        f"- Arquivos que exigem revisão de cobertura: {display(report['paths_requiring_coverage_review'])}",
        "- Relatório completo: abra o artefato de evidências desta execução e consulte `quality/executive-report.html`.",
        "- N/A = evidência indisponível. Não representa aprovação de release.",
        "",
    ])

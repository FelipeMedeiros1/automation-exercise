# Automation Exercise - Cypress

O trabalho de performance com k6 está em [performance/README.md](performance/README.md),
com API local, cenários de carga e instruções independentes deste projeto Cypress.

[![Cypress E2E Tests](https://github.com/FelipeMedeiros1/automation-exercise/actions/workflows/cypress.yml/badge.svg)](https://github.com/FelipeMedeiros1/automation-exercise/actions/workflows/cypress.yml)

Projeto individual de automacao dos casos 1, 2, 3, 4, 5, 8, 9, 10, 15 e 16 do
[Automation Exercise](https://www.automationexercise.com/test_cases).

Repositorio da entrega: https://github.com/FelipeMedeiros1/automation-exercise

## Requisitos e instalacao

- Node.js 24 (versao definida em `.nvmrc`).
- npm e Google Chrome instalados.
- Acesso a internet: os testes utilizam a aplicacao publica e suas APIs.

```bash
git clone https://github.com/FelipeMedeiros1/automation-exercise.git
cd automation-exercise
npm ci
npx cypress install
```

O `package-lock.json` acompanha o projeto para reproduzir as dependencias.

## Executar

```bash
# Analise estatica e os 10 casos no Chrome
npm run validate

# Somente a suite completa, com relatorio HTML
npm test

# Interface interativa do Cypress
npm run cy:open

# Executar um caso
npm test -- --spec cypress/e2e/products-details.js

# Somente analise estatica
npm run lint
```

## Casos implementados

| Caso | Cenario | Arquivo em `cypress/e2e` |
| --- | --- | --- |
| 1 | Cadastro e exclusao de usuario | `register-user.js` |
| 2 | Login com credenciais corretas | `login-user.js` |
| 3 | Login com credenciais incorretas | `login-invalid-user.js` |
| 4 | Logout e retorno para a pagina de login | `logout-user.js` |
| 5 | Cadastro com email ja existente | `register-existing-user.js` |
| 8 | Lista de produtos e detalhes do primeiro produto | `products-details.js` |
| 9 | Pesquisa de produtos | `search-products.js` |
| 10 | Inscricao por email na pagina inicial | `subscription-home.js` |
| 15 | Cadastro antes da finalizacao da compra | `order-register-before-checkout.js` |
| 16 | Login antes da finalizacao da compra | `order-login-before-checkout.js` |

## Organizacao

```text
.github/workflows/cypress.yml     Execucao automatica e upload de evidencias
cypress/
  e2e/                           Cenarios com chamadas de funcoes
  modules/
    cadastro/
    compra/
    conta/
    inscricao/
    login/
    logout/
    produtos/
  asserts/                       Validacoes por funcionalidade
  requests/                      Criacao e exclusao de contas pela API
  common/                        Navegacao e locators compartilhados
  utils/                         Dados ficticios e tratamento de respostas
  support/e2e.js                 Integracao do relatorio com o Cypress
```

Cada modulo tem `function.js` para seus fluxos e `locators.js` para seletores e
textos de localizacao. Os testes contêm somente chamadas aos modulos; as
validacoes ficam em `asserts`. Os nomes `login`, `cadastro`, `conta` e os demais
objetos de locators seguem a nomenclatura do projeto.

## Padroes utilizados

- Seletores `data-qa` quando disponiveis; IDs, links e seletores de componente
  quando a aplicacao nao oferece identificadores de teste.
- Dados exclusivos por execucao, com nomes, enderecos e pagamento ficticios.
- Cenarios independentes: os casos que precisam de conta existente a preparam
  pela API; o caso 1 e o caso 15 fazem o cadastro pela interface.
- Os casos 2, 4, 5, 15 e 16 possuem limpeza da conta de preparacao em `afterEach`.
- Os casos 1, 2, 15 e 16 validam a exclusao pela interface conforme o enunciado.
- A lista geral valida a visibilidade do primeiro produto. Os detalhes comparam
  nome, preco e URL com o item selecionado. A pesquisa confere a correspondencia
  de todos os nomes retornados com o termo informado.
- As compras validam carrinho, quantidade, valores, enderecos de entrega e
  cobranca, revisao do pedido e confirmacao final.
- Esperas por elementos e assertions com retentativa do Cypress, sem pausas fixas,
  sem ignorar erros de JavaScript e sem desativar falhas por HTTP.
- Uma repeticao automatica por teste em modo `run`; nenhuma em modo interativo.
  O relatorio preserva as tentativas para permitir identificar instabilidade.

Na compra, o site pode mostrar a mensagem final `Congratulations! Your order has
been confirmed!`, enquanto o enunciado descreve `Your order has been placed
successfully!`. O assert aceita essas duas confirmacoes e exige tambem o titulo
`Order Placed!` e a URL final do pedido.

## Relatorios e evidencias

Depois de `npm test` ou `npm run validate`:

- `cypress/reports/index.html`: relatorio HTML com os resultados e screenshots
  de falha incorporados. Abra o arquivo no navegador.
- `cypress/reports/index.json`: resultados estruturados da mesma execucao.
- `cypress/screenshots/`: capturas automaticas em caso de falha.
- `cypress/videos/`: gravacoes dos testes, inclusive execucoes bem-sucedidas.

O relatorio e atualizado a cada execucao de `cypress run`. Para produzir a
entrega completa, rode a suite sem `--spec`. Os arquivos gerados sao ignorados
pelo Git e publicados como artefatos no Actions.

Relatorio configurado conforme a
[documentacao do cypress-mochawesome-reporter](https://github.com/LironEr/cypress-mochawesome-reporter).

## GitHub Actions

O workflow `.github/workflows/cypress.yml` executa em pushes e pull requests para
`main` e tambem manualmente por **Actions > Cypress E2E Tests > Run workflow**.

Ele instala as dependencias com `npm ci`, executa o ESLint e roda os 10 casos no
Chrome. Se uma verificacao falhar, a execucao fica vermelha. O passo de upload
roda mesmo em falhas e disponibiliza relatorios e evidencias durante 14 dias.
Nao e necessario Cypress Cloud nem configurar credenciais de usuarios do site.

Para consultar as evidencias:

1. Acesse a [pagina de execucoes](https://github.com/FelipeMedeiros1/automation-exercise/actions/workflows/cypress.yml).
2. Abra uma execucao concluida e confira os jobs e logs.
3. Em **Artifacts**, baixe `cypress-evidence-<numero da execucao>`.
4. Extraia o ZIP e abra `reports/index.html`. Os videos ficam em `videos/`.

A automacao depende da disponibilidade do site publico. Erros externos, como
HTTP 503, continuam visiveis nos logs; uma suite verde comprova aquela execucao,
sem garantir disponibilidade futura do servico.

## Entrega

Enviar a URL do repositorio e indicar uma execucao verde do Actions com o
artefato de evidencias disponivel. A configuracao do workflow so e validada no
GitHub depois que os arquivos sao enviados e o job termina.

## Quality Insights e pipelines flaky

Uma ferramenta local (Python 3.10+, somente biblioteca padrão) converte o JSON
Mochawesome real em contagens, taxa de sucesso, resumo JSON e relatório HTML.
O Actions inclui testes unitários e publica o resumo junto aos artefatos quando
há evidência de testes disponível, sem transformar uma falha Cypress em sucesso.

Após executar os testes, rode (troque os identificadores pelos da execução real):

```bash
python scripts/quality_report.py --input cypress/reports/index.json --output cypress/reports/quality --run-id run-atual --commit "$(git rev-parse HEAD)" --suite automation-exercise-e2e-chrome --environment public-demo
```

- Abra `cypress/reports/quality/index.html` para o relatório.
- `run.json` preserva casos observados, identidades e status, sem copiar logs, screenshots ou mensagens de erro.
- `insights.json` contém contagens e tendências para revisão ou consumo por um agente QA.
- Guarde snapshots `run.json` de execuções anteriores em local autorizado e passe
  `--history caminho/run-anterior.json outro/run.json` para comparar. Não há
  recuperação automática de histórico dos Actions.
- A taxa de sucesso considera apenas aprovados e falhas. Candidatos flaky exigem
  pelo menos duas execuções do mesmo teste no mesmo commit, suite e ambiente;
  não representam causa raiz comprovada. Revisão humana dos títulos/IDs e métricas
  antes de compartilhar é obrigatória.
- Execute `python -m unittest discover -s scripts -p "test_quality_*.py"`.
- E-mail semanal e SharePoint são integrações futuras, sem envio automático.

### Auditoria contínua de mudanças e métricas

Em pushes e pull requests de qualquer branch, a pipeline executa a suíte Cypress completa
e registra `cypress/reports/quality/change-audit.json` e `change-audit.txt` nos artefatos,
mesmo quando a execução dos testes falha. O comparador usa o SHA anterior do push ou o SHA
base do PR contra o commit efetivamente testado. Execuções manuais exigem um SHA base.
Se o baseline não existir (por exemplo, push inicial de branch), a auditoria sinaliza
a ausência e falha; nunca informa zero mudanças por falta de dados.

Todos os caminhos alterados (incluindo exclusões, renomeações, configuração, documentação e
testes) aparecem no relatório. O mapa `quality/change-test-map.json` associa caminhos exatos
a listas de specs Cypress; começa vazio até revisão humana. Specs alteradas são candidatas
automaticamente. A associação é confrontada com os resultados observados no mesmo commit.
Um teste aprovado não comprova cobertura de todos os comportamentos; mudanças sem associação,
evidência ausente, falhas e testes incompletos são marcados para investigação. Os alertas por
arquivo não reprovam automaticamente a pipeline; a suíte e a ausência de baseline mantêm
seus próprios estados de falha. Não há seleção de subconjunto de testes.

As métricas adicionais são calculadas apenas quando houver dados atribuíveis:
- Testes automatizáveis / total do inventário × 100.
- Defeitos detectados pela automação / total de defeitos registrados × 100.
- Duração da execução conforme `stats.duration` do Mochawesome (ms); pode ser parcial.
- Builds com falha atribuída à automação / total de builds × 100 (taxa de falha; menor é melhor).
- Builds bem-sucedidos / total de builds × 100 (taxa de sucesso separada).

Opcionalmente, forneça `quality/metrics-evidence.json` com schema
`qa-metrics-evidence/v1` e seções `test_inventory`, `defects`, `builds`.
Cada seção exige `source`, `period`, `owner` e `records` com IDs únicos.
Para o inventário, cada registro usa `automatable` (booleano); para defeitos,
`detected_by` (`automation` ou `other`); para builds, `outcome` (`success`,
`failed_automation`, `failed_other`). Use apenas registros aprovados, completos e
de escopo e período comparáveis. Não versionar dados confidenciais ou identificadores reais.
Campos ausentes, denominadores vazios ou classificações desconhecidas retornam N/A (null),
não zero. Falha Cypress não é automaticamente um defeito nem uma falha causada pela automação.
Não há integração automática com Jira, Xray, e-mail ou SharePoint nesta versão.

### Testes baseados em risco (Risk-Based Testing)

A auditoria gera também `risk-assessment.json`, com avaliação versionada e sinais
de revisão por mudança. Riscos de software (comportamento, cobertura, regressão)
e de projeto (prazo, recursos, ambiente e pipeline) são registrados separadamente.
Arquivos não avaliados, testes sem evidência e alterações de configuração geram
sinais de revisão; não são classificados como defeitos confirmados.

Adicione riscos reais, autorizados e revisados em `quality/risk-register.json`.
O arquivo inicial está vazio intencionalmente. Use schema `qa-risk-register/v1`
e a lista `risks`; cada item deve conter:
- `id`, `description`, `owner`, `category` (`software` ou `project`);
- `scope` (`paths` ou `global`); `paths` contém caminhos exatos para o primeiro
  caso, ou lista vazia para o segundo;
- `impact` e `probability` de 1 (baixo) a 5 (muito alto), ou null se não avaliados;
- `mitigation_specs`: lista de specs Cypress associadas ao risco;
- `reviewed_on`: data da revisão humana (YYYY-MM-DD), ou null.

Política inicial configurada para este projeto: risco = impacto × probabilidade;
1–5 baixo, 6–14 médio, 15–19 alto, 20–25 crítico. Sem avaliação humana, o nível
é desconhecido e deve ser revisado, não presumido baixo. Os riscos desconhecidos
aparecem primeiro, seguidos dos riscos avaliados em ordem decrescente de pontuação.
Uma avaliação sem data ou com 30 dias ou mais sinaliza revisão pendente.
Este modelo de pontuação e periodicidade são uma proposta revisável, não medições históricas.

A mitigação é confrontada com a execução do commit auditado. Testes não observados,
incompletos ou com falha são sinalizados. Testes aprovados não eliminam o risco.
O registro global não substitui a revisão de caminhos específicos.
A priorização orienta a investigação e a evolução da suíte, sem omitir testes
na pipeline. Não há aceitação automática do risco nem bloqueio automático por
pontuação; decisões de release permanecem com os responsáveis.

#### Checklist de riscos comuns (em todas as auditorias)

O campo `common_risk_checks` contém cinco categorias permanentes com sinais
observados, caminhos relevantes, ação recomendada e evidências adicionais necessárias.

| Risco | Sinal de revisão (não é diagnóstico) | Evidência para aprofundar |
| --- | --- | --- |
| Sobrecarga de manutenção | Mudança em specs, helpers, fixtures ou configuração de teste | Histórico de mudanças, tempo de manutenção e testes obsoletos |
| Falsa sensação de segurança | Testes observados aprovados, lacunas no mapeamento ou evidência ausente | Rastreabilidade de requisitos, cobertura e cenários negativos |
| Dependências externas | Mudança de manifestos, lockfiles, fixtures ou configuração relevante | Saúde dos serviços, versões e correlação de falhas |
| Qualidade dos scripts | Mudanças em testes, falhas ou execução incompleta | Revisão de código, assertivas, falsos positivos/negativos e reprodutibilidade |
| Infraestrutura inadequada | Mudança de runners/pipeline/configuração ou evidência ausente | Telemetria, recursos, logs e duração comparável |

`review_required` significa que um sinal exige investigação; `not_assessed`
significa que não houve sinal suficiente para avaliar, e não ausência de risco.
Probabilidade, impacto e pontuação dos checks automáticos ficam null. A avaliação
formal continua no registro de riscos revisado pelos responsáveis. Nenhuma falha
é automaticamente atribuída a scripts, dependências ou infraestrutura.

#### Plano de manutenção após mudanças ou falhas

A auditoria também gera `maintenance-plan.json` (incluído nos artefatos da
pipeline). O plano identifica todos os caminhos alterados, incluindo remoções
e renomeações, e todos os testes observados com falha, mesmo sem vínculo
com um caminho alterado. Um vínculo é apenas um candidato ao impacto,
não a causa da falha.

Para cada caminho, o plano recomenda revisar a necessidade de adicionar,
modificar, mapear ou retirar testes obsoletos, e explicita a validação
e documentação requeridas. A retirada de um teste nunca é autorizada pelo
script: é necessário revisar a cobertura e os requisitos vigentes.

Por padrão, a causa das falhas permanece `unknown`. Opcionalmente, um
responsável pode fornecer `--failure-triage /caminho/aprovado/triage.json`
ao coletor local para incorporar uma classificação humana fundamentada.
O arquivo usa schema `qa-failure-triage/v1`, contém `commit`, `run_id`,
`suite`, `environment` exatamente iguais à execução observada e
`records` com `test_id`, `classification`, `reviewer`, `evidence_ref`.
Classificações aceitas: `approved_behavior_change`, `suspected_product_defect`,
`confirmed_product_defect`, `test_defect`, `environment_or_dependency`, `unknown`.
A referência deve apontar para evidência aprovada, sem conteúdo confidencial.
Classificações de outra execução, duplicadas ou inválidas são rejeitadas.

O fluxo recomenda registrar e comunicar falhas à equipe de desenvolvimento,
preservar assertivas quando há suspeita de defeito, revisar mudanças conforme
os critérios de aceitação aprovados, executar novamente a suíte e atualizar
rastreabilidade e documentação. O coletor não cria tickets, modifica scripts,
aceita riscos, comunica equipes nem confirma implementação automaticamente.

### Relatório executivo e técnico

A auditoria gera `executive-report.html` (HTML offline, sem dependências externas)
e `executive-report.json` (consumo por ferramentas e agentes). São cinco seções:
resumo executivo; métricas de automação com fontes; falhas e associações a riscos
críticos; tendências e insights; planejamento, ações futuras e papéis responsáveis.
A gravidade real das falhas permanece não avaliada até revisão humana. A associação
a um risco crítico é um sinal de revisão, não uma confirmação de severidade.
Resultados observados, status da etapa Cypress e status global da entrega não são
equivalentes. O relatório jamais declara aprovação de release.

**Compartilhamento e acesso:** a pipeline publica os artefatos automaticamente
em cada execução, inclusive nas falhas quando o runner chega à etapa de auditoria,
e escreve um resumo no GitHub Actions Job Summary. O download do HTML e JSON
é consumo sob demanda, sujeito ao acesso ao repositório e à retenção configurada.
A execução manual (`workflow_dispatch`, com SHA base) permite geração sob demanda.
E-mail, Teams e SharePoint não são enviados automaticamente; requerem autorização,
destinatários, credenciais e configuração de integração externa. Não publique
artefatos contendo dados confidenciais sem aprovação.

**Histórico:** opcionalmente passe `--history caminho/run-anterior.json ...` ao
script de auditoria para comparar execuções da mesma suíte e ambiente. Sem dois
registros compatíveis, não há tendência. O CI não recupera automaticamente
histórico remoto nesta versão. O status da etapa Cypress é passado pelo workflow
em `--suite-outcome`; fora do CI, use unknown se não houver evidência.

**Papéis (modelo a confirmar):** QA/Test Engineer mantém testes e mapeamento;
Development investiga defeitos; DevOps/Platform investiga ambiente e pipeline;
QA Lead valida riscos, métricas e cobertura; Product Owner/Delivery Lead
valida impacto de negócio e decisão de release. O relatório recomenda papéis,
não nomeia pessoas nem abre tickets ou envia mensagens.

#### Matriz RACI por projeto

A seção 5 do relatório executivo inclui a matriz de responsabilidades de
`quality/raci.json`, com as sete atividades e cinco papéis fornecidos como
referência inicial. R = Responsible (executa), A = Accountable (responde/aprova),
C = Consulted (consultado), I = Informed (informado).

A configuração `qa-raci/v1` contém uma lista de papéis (`roles`) e atividades
(`activities`, cada uma com `id`, `activity` e `assignments`). Cada atividade
deve possuir exatamente um A e pelo menos um R, com uma marcação R/A/C/I por
papel. IDs e papéis devem ser únicos. O status inicial é `proposed`;
`approved` exige `approved_by` e `approval_ref`, fornecidos por responsável
autorizado. A ferramenta valida a estrutura, não verifica aprovação externa.

O workflow passa a matriz em `--raci quality/raci.json`. Em execução local
pode-se indicar outra matriz aprovada. Se faltar ou for inválida, o relatório
não inventa atribuições e sinaliza necessidade de revisão. A matriz é publicada
no HTML e JSON do relatório executivo; os papéis sugeridos nas recomendações
são orientações complementares, não atribuições formais. Não são enviados
avisos nem realizadas alterações automáticas em tickets ou permissões.

### Gestão de dados de teste (Test Data Management)

O catálogo `quality/test-data-catalog.json` registra metadados de dados de teste
identificados através da leitura dos scripts desta suite: seis conjuntos de dados
e dez specs de referência. Não armazena os valores dos campos, credenciais,
números de cartão, logs ou dados pessoais. A classificação é uma proposta
a confirmar com o responsável de QA; não é certificação de anonimização.

Cada conjunto descreve a finalidade, origem (arquivo gerador, entrada definida
no cenário ou catálogo público de demonstração), campos necessários, condição,
preparação e limpeza por spec, papel responsável, revisão e expiração opcional.
As quatro abordagens de criação são declaradas por campo:
- `constant`: valores fixados no código/cenário (por exemplo, termo de pesquisa).
- `fabricated`: dados gerados dinamicamente (por exemplo, e-mail sintético).
- `time_sensitive`: dados dependentes do tempo (e-mail com timestamp, ano de expiração).
- `pre_existing`: dados já existentes no ambiente (produto do catálogo de demonstração).
Um campo pode utilizar mais de uma abordagem. Contas que precisam existir antes
do teste são preparadas por API conforme o cenário; não se deve usar dados reais.
A classificação `unassessed` está disponível quando não houver evidência.

O catálogo inicial referencia `cypress/utils/user.js`, `cypress/utils/payment.js`,
as funções de cadastro, login, compra, produto, inscrição e preparação de contas.
A limpeza de inscrições e pedidos não foi comprovada e requer revisão.
Não há cenário de cartão inválido implementado apenas por constar no material de
referência; deve ser planejado e aprovado antes de ser incluído na suíte.

A auditoria `--test-data-catalog quality/test-data-catalog.json` compara os
caminhos do catálogo com o snapshot Git, indica arquivos alterados, fontes
ausentes, specs sem mapeamento, mudanças em fixtures/utils sem cadastro, expiração
declarada e revisão pendente (30 dias como política inicial ajustável).
Gera `test-data-assessment.json` e inclui o resumo no relatório executivo.
Não lê valores das fontes, não cria nem exclui dados e não comprova prontidão
do ambiente, disponibilidade real ou integridade dos dados em execução.
Revisar o catálogo antes de compartilhá-lo; não incluir segredos ou dados reais
nos metadados. Datas de revisão/expiração não confirmadas permanecem null.

#### Riscos de utilização simultânea dos dados de teste

O catálogo inclui metadados opcionais `concurrency` para cada conjunto:
`reuse` (one_time/reusable/unknown), `state`
(temporary/shared_external/read_only/unknown), `isolation`
(per_test_generated/shared_constant/shared_external/unknown),
`assertion_dependency` (true/false/null) e `recommended_control`.

O relatório sinaliza os três riscos: restrições de uso único ou reutilização,
estado temporário/compartilhado e impacto nas assertivas. Pares de specs que
referenciam o mesmo conjunto são candidatos à revisão, não evidência de que
usaram o mesmo registro ou executaram simultaneamente. Quando não há evidência
sobre reutilização, o campo fica desconhecido; quando há controle declarado,
ainda é necessária revisão (`declared_control_review`).

A recomendação é usar identidades exclusivas por cenário, preparar e limpar
somente dados pertencentes à execução, verificar regras de consumo único,
isolar recursos mutáveis, usar snapshots de valores em assertivas e revisar
dependências externas. A origem dos dados e as estratégias declaradas não
comprovam isolamento entre workers. O coletor não cria reservas, locks nem
habilita execução paralela. Essas capacidades exigem estratégia de ambiente
e validação de integração específica.

### Restauração e validação do banco de dados de teste

O ambiente público de demonstração não fornece acesso autorizado ao banco
de dados. A política `quality/database-lifecycle.json` documenta as cinco
etapas (momento da restauração, backup inicial, automação, limpeza e validação)
e distingue limpeza de contas por API, identificada no código, de restauração
integral do banco. A limpeza completa de pedidos e inscrições não foi verificada.

A referência executável `scripts/quality_database_lifecycle.py` demonstra
as cinco etapas em SQLite local descartável: cria seu próprio diretório temporário,
cria registros sintéticos, usa a API de backup SQLite, modifica o estado de teste,
restaura o backup antes/depois de cenários simulados, valida o conteúdo e
`PRAGMA integrity_check` e remove o diretório que criou. Não aceita caminho
de banco, endereço, credencial ou SQL de terceiros. O argumento de saída é
somente o arquivo de evidência JSON. Não conecta a qualquer banco de aplicação.

A pipeline executa a demonstração e produz `db-restore-demo.json`, identificado
por commit e execução. A auditoria valida a identidade da evidência e gera
`database-lifecycle-assessment.json`, incluindo o resultado no relatório
executivo. Falha da demonstração preserva o estado de falha do passo; ausência
ou evidência incompatível não é interpretada como sucesso.

Uma restauração real deve ocorrer apenas em ambiente de teste autorizado,
com backup validado, isolamento, aprovação do responsável pelo banco e
verificação de integridade funcional pós-restauração. Não confundir o teste
do mecanismo SQLite com validação de RTO/RPO, backup real, recuperação de
dados de negócio ou prova de prontidão de release.

### Ferramentas de gestão de dados de teste (avaliação de provedores)

O registro `quality/test-data-providers.json` lista referências fornecidas no
material de estudo: GenRocket, DATPROF, IBM InfoSphere Optim, Informatica e
Delphix. Todas começam como candidatas **não avaliadas**. A lista não afirma
funcionalidades, disponibilidade comercial, licenças ou contratação.
Nenhum SDK, conector, credencial ou serviço externo é utilizado.

O relatório `tdm-provider-assessment.json` dispõe de critérios comuns:
geração sintética, mascaramento/privacidade, subconjuntos/provisionamento,
atualização/restauração, isolamento paralelo, integração CI/CD e governança.
Em cada critério, uma avaliação declara `observed_support`, `observed_gap`
ou `not_applicable`, com `source_ref` e `reviewer`. Se não houver evidência,
permanece `not_assessed`. O status `approved_for_evaluation` requer uma
referência de aprovação; não autoriza compra, integração ou uso em produção.
A avaliação estrutural não comprova os resultados registrados pelo responsável.

A referência nativa já existente (Cypress/Python/SQLite) é apresentada
separadamente do catálogo de fornecedores. O resultado da demonstração
SQLite é obtido de evidência da execução, quando disponível. Mascaramento
real, provisionamento externo e reserva paralela não estão implementados.
O objetivo é permitir uma futura seleção e prova de valor baseadas em
requisitos, segurança, licenciamento, evidência e autorização do projeto,
sem dependência obrigatória de fornecedor.

### Gestão de mocks e mapeamento de dependências

O catálogo `quality/mock-catalog.json` registra candidatos à análise com
referências ao código, tipo de dependência, controle direto da equipe,
impacto potencial, necessidade de mock e evidências requeridas. As referências
identificadas incluem API de contas, UI de autenticação, produtos, checkout,
inscrição e ambiente público. O banco externo é uma fronteira não verificada;
não se presume que exista um conector de banco ou provedor de pagamento
independente. Nenhum mock de aplicação real está configurado.

A auditoria também usa `git grep` apenas para localizar nomes de arquivos
com padrões de chamadas HTTP, configuração, interceptação ou conexão.
Ela compara os caminhos com o catálogo, aponta candidatos sem mapeamento e
referências afetadas por mudanças. Essa descoberta é heurística, não exaustiva:
dependências indiretas, dinâmicas e serviços remotos precisam de revisão humana.
O relatório não exporta trechos de código, URLs detectadas, payloads ou segredos.

A demonstração `scripts/quality_mock_management.py` abre um servidor HTTP
apenas em loopback, porta efêmera, com rotas sintéticas fixas e sem encaminhar
chamadas. Valida sucesso HTTP 200, indisponibilidade HTTP 503, divergência de
contrato (HTTP 200 com resposta incompatível) e rota desconhecida HTTP 404.
A evidência `mock-demo.json` pertence ao commit/execução especificados, e a
auditoria valida essa identidade. O arquivo `mock-assessment.json` consolida
o catálogo e a evidência; o relatório executivo os apresenta separadamente
dos testes Cypress reais. A demonstração não comprova timeout, integração
de terceiros ou comportamento do sistema real e não modifica a suíte E2E.
Mocks reais exigem contrato autorizado, cobertura de casos de erro, revisão
de versão, isolamento, e validação periódica contra a dependência real.

#### Processo de criação, responsabilidade e log dos mocks

A referência `quality/mock-contracts.json` registra as etapas do processo:
identificar requisição HTTP, definir comportamento esperado, implementar
mock, testar e documentar/versionar. A configuração descreve método GET,
rota sintética, status HTTP, corpo fictício, classificação esperada e
identificador do teste, com versão de fixture. O script valida a correspondência
exata entre contrato e implementação; divergências são rejeitadas.
A versão inicial é 1.0.0. A responsabilidade proposta pela criação e manutenção
pertence ao QA ou desenvolvedor proprietário do teste, conforme o acordo
do time; não há atribuição automática a pessoas nem aprovação de contratos reais.

O log `mock-usage.json` registra eventos efetivamente servidos pelo mock local:
identificador do mock, método, endpoint sintético, status HTTP, corpo fictício
da resposta, horário UTC, identificador do teste e versão do contrato.
É associado ao commit e à execução. Cada check aprovado exige um evento
compatível; uso sem identificação, duplicado, corpo divergente ou log
ausente não comprova aprovação. Somente os quatro payloads sintéticos
fixos são permitidos: nenhum corpo real, credencial, cabeçalho arbitrário,
query string ou URL externa é exportado. A auditoria incorpora a evidência
validada e o relatório executivo apresenta a rastreabilidade do uso.

Manter contratos reais requer revisão do proprietário do teste e do
responsável pela API, registro das mudanças de versão e revalidação contra
as dependências autorizadas. Os contratos e logs aqui são exclusivamente
da demonstração local e não substituem evidências E2E.

#### Evolução de contratos e mocks orientados a dados

O contrato sintético `quality/data-driven-mock-contract.json` descreve uma
requisição POST local com categoria de cliente fictícia. O mock implementado
em `scripts/quality_data_driven_mock.py` responde de forma diferente a VIP e
cliente comum, rejeitando categoria desconhecida ou ausente (HTTP 400).
São usados apenas os quatro inputs e respostas sintéticas aprovados no
exemplo, sem encaminhar dados a serviços externos. A expectativa do consumidor
vem do arquivo de contrato, enquanto a lógica do provedor sintético é
implementada separadamente. O teste usa HTTP loopback real e compara status
e corpo; uma divergência reprova a demonstração. A evidência registra versão,
hash do contrato, commit e ID de execução, sem dados de clientes reais.

A auditoria gera `mock-contract-drift-assessment.json`: mudanças nos arquivos
referenciados pelo catálogo e nos contratos/implementações dos mocks são
sinais para revisão de QA e Development. Caminhos não mapeados também
permanecem como candidatos. Não comprovam mudança de API externa.
A atualização de mocks requer revisão dos contratos do consumidor e
fornecedor, coordenação com respectivos responsáveis e validação de integração
no ambiente autorizado. Não existe teste de contrato real do fornecedor nesta
versão; a demonstração comprova apenas comparação contra o provedor sintético.

### Provas de conceito e seleção de ferramentas

`quality/tool-poc.json` define um protocolo inicial proposto de PoC para
automação web E2E com cenários equivalentes de autenticação válida e inválida.
Cypress é a ferramenta em uso no repositório; Playwright é candidato de
avaliação. A escolha deve considerar aplicação, integração, experiência da
equipe, cobertura, manutenibilidade, CI/CD, segurança/privacidade e licenciamento/
custo. Cada avaliação requer status, referência de evidência, responsável e
ID de execução; sem evidência permanece não avaliada. Não há benchmark
comparativo executado, nem adoção de novo framework ou ranking automático.

A pipeline gera `tool-poc-assessment.json` e disponibiliza a matriz no relatório
executivo. O proprietário da avaliação deve executar a PoC em ambiente
controlado com cenários equivalentes, versões, critérios e dados aprovados,
registrar resultados e discutir trade-offs antes de decidir a ferramenta.

#### Recomendação contextual baseada em evidências

O protocolo de PoC agora inclui as quatro perguntas: por que avaliar,
o que alcançar, como medir sucesso e quais pré-requisitos existem.
O contexto declara tipo de aplicação, escopo de teste, ferramenta atual,
pesos de critérios e restrições obrigatórias. A referência inicial usa
pesos iguais e exige adequação à aplicação, integração, cobertura e segurança;
esses são critérios propostos e ajustáveis por projeto.

A avaliação `quality_tool_selection.py` só usa registros atribuíveis ao
mesmo `context_id`; critérios ativos sem evidência ou não aplicáveis
permanecem pendentes. Um candidato que falha em requisito obrigatório é
eliminado. Candidatos completamente avaliados recebem pontuação de política
(ponderação de critérios atendidos, não métrica de produtividade). Se houver
empate, recomenda discussão; se houver evidência incompleta, propõe a PoC
necessária ou continuidade provisória da ferramenta em uso, sem afirmar
superioridade. Para o contexto de referência, Cypress permanece provisional
enquanto a comparação com Playwright não for executada.

#### Ciclo de execução da prova de conceito

O plano contextual contém sete marcos: ideia, sucesso, recursos, cronograma,
construção/teste do protótipo, avaliação/melhoria e apresentação. Cada marco
contém ação, papel sugerido, status, responsável, data prevista e evidência
quando fornecidos. O plano inclui os critérios ainda não comprovados
por candidato e um checklist de apresentação (objetivo, cenário, evidência,
limitações, comparação e próximos passos).

O contexto aceita `poc_resources` (resource, availability, owner) e
`poc_progress` por ID de etapa (status, owner, due_on, evidence_ref,
reviewer). Disponibilidade confirmada exige responsável; conclusão
de etapa exige responsável, referência de evidência e revisor.
Etapas fora de sequência são sinalizadas para revisão. A matriz inicial
planeja a PoC Cypress/Playwright, sem inventar disponibilidade de recursos,
cronograma, ou declarar marco concluído. O plano aparece no relatório
executivo e no artefato JSON da avaliação contextual.

#### Governança RACI: responsabilidades, decisão e comunicação

A auditoria emite `raci-governance.json` com verificação estrutural e roteiro
por atividade: R executa, A aprova, C é consultado antes da decisão e I recebe
a informação depois da decisão. Uma atividade sem R ou A, com múltiplos A,
atribuições ausentes ou inválidas é sinalizada. Múltiplos R são possíveis
em trabalho colaborativo, mas geram sinal para esclarecer a divisão de
tarefas e evitar duplicidade. A matriz original não é modificada nem
automaticamente aprovada.

Também contabiliza a distribuição de R/A/C/I por papel apenas quando a matriz
é estruturalmente válida. Se mais da metade das atividades concentra A em um
único papel, recomenda revisão de capacidade/delegação (regra inicial de
revisão, não uma métrica de atraso). O roteiro não envia notificações, não
atribui pessoas nem prova gargalos, sobrecarga ou redução de reuniões.
O objetivo é tornar responsabilidades e rotas de comunicação claras,
mantendo essas decisões com os responsáveis do projeto.

#### Referência RACI para automação com GenAI

A segunda matriz, `quality/raci-genai-reference.json`, preserva as quatro
atividades e os quatro papéis da referência fornecida pelo autor; não
substitui a matriz operacional de automação. A criação de scripts com GenAI
e a análise de falsos positivos têm R, C e I, mas não possuem A.
A validação as marca como lacunas de responsabilidade final e não atribui
automaticamente aprovador. As duas outras atividades explicitam Gerente de
QA como A. Sugere-se discutir com QA Lead/Gerente de QA e arquitetura
qual papel deve assumir a responsabilidade final nas atividades pendentes.

A opção `--genai-raci-reference` produz `genai-raci-governance.json` e
apresenta a referência em seção própria no relatório executivo. As lacunas
sinalizam revisão, sem alterar a matriz principal, aprovar automaticamente
scripts gerados por IA ou emitir notificação. A referência é uma proposta
do material fornecido e não uma matriz operacional aprovada.

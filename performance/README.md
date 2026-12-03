# Desafio de performance com k6

Projeto independente dos testes Cypress existentes na raiz. Inclui uma cópia
da [API de eCommerce do professor](https://github.com/tiagotaq/ecommerce_performance_lab_api)
em `api/`, sem alterações funcionais. O commit está em `upstream.json`.
Os dados ficam em memória e são reiniciados ao reiniciar a API.

## Preparar e executar

Requisitos: Node.js 24, npm e [k6](https://grafana.com/docs/k6/latest/set-up/install-k6/).
No Windows, instale o k6 com `winget install k6 --source winget` ou use o binário
oficial portátil. Nesta máquina ele foi baixado em `../.tools/k6/`, ignorado pelo Git.
O executor procura esse binário, depois o comando `k6` no PATH.
Também aceita `K6_BIN` com o caminho do executável.
Não é necessário Docker, banco de dados ou conta Grafana.

No primeiro terminal, partindo da raiz do repositório:

```powershell
cd performance
npm run api:install
npm run api:start
```

A API atende em http://localhost:3000 e o Swagger em http://localhost:3000/api-docs.
Mantenha esse terminal aberto. Em outro terminal, na pasta `performance`:

```powershell
npm run test:smoke
npm run test:closed
npm run test:open
```

Execute os testes sequencialmente. O smoke faz uma jornada com um usuário;
o fechado dura aproximadamente 40 segundos; o aberto, 50 segundos, além da
preparação e finalização. Reinicie a API para repetir a medição com dados limpos.
O teste aberto foi feito para investigar a degradação da API e pode terminar
com código 99 por violação de thresholds. Isso é um resultado de performance.
Leia a saída e o JSON para distinguir violações de erro de configuração.

Os comandos geram `results/smoke-summary.json`, `results/closed-summary.json`
e `results/open-summary.json`. Cada nova execução do mesmo modo substitui seu
arquivo anterior. Não são necessárias dependências npm na pasta `performance`;
somente as dependências de `api/` são instaladas com o lockfile fornecido.

## Executar diretamente com k6 (PowerShell)

Com a API iniciada, abra outro terminal e entre na pasta `performance` a partir
da raiz do repositório. Se já estiver nessa pasta, não repita o `cd`.

```powershell
cd performance

# Smoke: uma jornada para validar o ambiente
k6 run -e MODE=smoke -e RUN_ID=$([guid]::NewGuid().ToString()) --summary-export results/smoke-summary.json test/k6/main.js

# Modelo fechado: subida, sustentação e descida de usuários virtuais
k6 run -e MODE=closed -e RUN_ID=$([guid]::NewGuid().ToString()) --summary-export results/closed-summary.json test/k6/main.js

# Modelo aberto: taxa de chegada de até 80 iterações por segundo
k6 run -e MODE=open -e RUN_ID=$([guid]::NewGuid().ToString()) --summary-export results/open-summary.json test/k6/main.js
```

Cada comando gera um `RUN_ID` novo para evitar repetir emails entre execuções.
Execute um comando por vez. Os exemplos acima exigem `k6` no PATH.
Para usar o executável portátil já baixado nesta máquina, ainda na pasta
`performance`, defina este alias antes de executar os mesmos comandos:

```powershell
Set-Alias -Name k6 -Value (Resolve-Path '../.tools/k6/k6-v2.4.0-windows-amd64/k6.exe').Path
k6 version
```

O alias vale somente para o terminal atual. Em outra máquina, instale o k6
conforme os requisitos ou use os scripts npm apresentados acima.

## Onde cada conceito foi aplicado

| Conceito exigido | Aplicação no código |
| --- | --- |
| Rampup e rampdown (stages) | `test/k6/lib/config.js`: `ramping-vus` sobe de 0 a 5 VUs, sustenta e volta a 0; `ramping-arrival-rate` também possui subida, sustentação e descida. |
| Think Time | `customer()` em `test/k6/main.js`: `sleep(thinkTime)` entre jornadas. |
| Checks | `lib/api.js`: status HTTP esperado e latência até 400 ms; `main.js`: token, identidade do usuário e itens do catálogo. |
| Thresholds | `lib/config.js`: todos os checks devem passar, falhas HTTP abaixo de 1%, latência máxima e p95 até 400 ms, falhas customizadas iguais a zero. No aberto há limites separados por endpoint e zero iterações descartadas. |
| Dados dinâmicos únicos | `customer()`: email combina `RUN_ID`, identificador do VU e índice da iteração. `scripts/run.cjs` gera um UUID novo por execução. |
| Reaproveitamento de outra request | O login retorna um JWT usado em `/users/me`; o token do `setup()` é retornado para as jornadas e enviado na consulta de produto. A consulta de produto é pública, mas o perfil exige o token obtido pelo login do usuário. |
| Variáveis de ambiente | `lib/config.js` lê `BASE_URL`, `MODE`, `THINK_TIME` e `RUN_ID`; `setup()` lê `ADMIN_EMAIL` e `ADMIN_PASSWORD`; o executor aceita `K6_BIN`. |
| SharedArray e massa externa | `main.js` carrega `data/searches.json` durante a inicialização via `new SharedArray`. As iterações alternam termos de pesquisa e IDs. |
| setup | `setup()` verifica `/status`, autentica o administrador uma vez e retorna o token compartilhado. Interrompe a execução se a preparação falhar. |
| Métricas customizadas | `lib/api.js`: `Counter registrations`, `Rate business_failures` e `Trend endpoint_latency` (milissegundos), com tags por endpoint. |
| Modelo fechado | Cenário `customers`, executor `ramping-vus`: quantidade de usuários definida, throughput resultante depende da duração da jornada e do think time. |
| Modelo aberto | Cenário `catalog`, executor `ramping-arrival-rate`: chega até 80 iterações/s, cada uma com uma requisição. Alterna listagem e busca; até cerca de 40 req/s por endpoint no patamar. |
| Modularização | `main.js` coordena jornadas; `lib/config.js` concentra configurações; `lib/api.js` concentra HTTP/checks/métricas; `data/` guarda a massa; `scripts/run.cjs` executa e gera identificadores. |

O SLO informado foi interpretado literalmente: **nenhuma requisição deve
ultrapassar 400 ms** (`max<=400`). O p95 também é mostrado para análise da
distribuição. O limite de erro de 1% é um critério adicional escolhido para o
projeto, pois o enunciado não especifica uma taxa. Os checks de contrato são
incluídos no threshold global de checks.

No modelo aberto, não há `sleep`: a taxa de chegada controla o ritmo. Os 200 VUs
pré-alocados e o limite de 300 acomodam requisições lentas; `dropped_iterations`
indica se o gerador deixou de entregar a taxa. A taxa configurada é de
iterações por segundo; só equivale a req/s nesse cenário porque há uma única
requisição por iteração, excluindo as duas requisições iniciais do setup.

## Variáveis no PowerShell

```powershell
$env:BASE_URL = 'http://localhost:3000'
$env:THINK_TIME = '2'
npm run test:closed
Remove-Item Env:THINK_TIME
```

Padrões: `BASE_URL=http://localhost:3000`, `THINK_TIME=1`,
`ADMIN_EMAIL=admin@ecommerce.local`, `ADMIN_PASSWORD=123456`.
Credenciais pertencem à API didática local. Arquivos `.env` não são carregados
automaticamente; defina as variáveis no terminal.

Os comandos diretos da seção "Executar diretamente com k6" geram `RUN_ID`
automaticamente. Ao definir essa variável manualmente, use um novo valor a
cada execução.

## Investigação do bônus

Execute `npm run test:open` com a API local e sem outros testes simultâneos.
As tags `endpoint:products` e `endpoint:search` mostram métricas separadas.
Compare `max` e `p(95)` com 400 ms. O código original oferece as hipóteses:

- `GET /products`: `applyProfile('gradual-latency')` aumenta a espera para
  800 ms quando a taxa global supera 60 req/s e para 2500 ms acima de 100.
- `GET /search/products`: `applyProfile('abrupt-latency')` aumenta a espera
  para 2000 ms quando a taxa global supera 60 req/s.

A taxa considerada pela API é global, em janela móvel; não é a taxa individual
de cada endpoint. Veja `api/src/utils/performance.js` e
`api/src/services/requestRateMonitor.js`. Essas condições no código são
hipóteses para a investigação; as evidências medidas estão em `RESULTADOS.md`.
A aprovação do bônus depende da avaliação do professor.

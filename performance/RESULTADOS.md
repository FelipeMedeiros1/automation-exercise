# Validação local

Execução em **03/12/2026**, Windows, Node.js 24.19.0, k6 2.4.0,
API local em `http://localhost:3000`, commit
`2aa7a155eaf4d2de665940fcfa5a9d8cfc5e3119` do repositório do professor.
Os cenários foram executados sequencialmente, na mesma instância da API.

| Verificação | Resultado |
| --- | --- |
| `npm run lint` na raiz | Aprovado |
| `npm run test:smoke` | 1 jornada; 14 checks aprovados; 0% erros HTTP; máximo 27,17 ms |
| `npm run test:closed` | 141 jornadas; 566 requests incluindo setup; 1.414 checks aprovados; 0% erros HTTP; p95 67,83 ms; máximo 118,97 ms |
| `npm run test:open` | 2.504 iterações de catálogo; 2.506 requests incluindo setup; zero iterações descartadas; 0% erros HTTP; thresholds de latência reprovados |

## Dois endpoints acima do SLO de 400 ms

| Endpoint | Amostras | Média | p95 | Máximo | Respostas acima de 400 ms |
| --- | --- | --- | --- | --- | --- |
| `GET /products` | 1.252 | 669,20 ms | 813,01 ms | 864,61 ms | 989 |
| `GET /search/products` | 1.252 | cerca de 1.590 ms | cerca de 2.010 ms | cerca de 2.020 ms | 986 |

Ambos retornaram HTTP 200 e listas válidas durante essa execução, mas violaram
o SLO de latência. Não foi observada falha HTTP nesses dois endpoints.
O critério de latência é suficiente para identificar duas degradações;
a pontuação do bônus depende da interpretação do professor.

O perfil aberto subiu até 80 iterações/s, manteve esse patamar por 20 segundos
e reduziu até zero. A média da execução inteira ficou em cerca de 50 req/s,
porque inclui subida e descida. Durante o patamar, a taxa global ultrapassou
60 req/s, condição que ativa as esperas no código original da API.
O gerador usou até 114 VUs e não descartou iterações, indicando que conseguiu
aplicar a carga configurada nessa máquina.

As cópias dos relatórios dessa execução estão em `evidence/*-summary.json`,
sem os dados de autenticação retornados pelo setup. Os relatórios de novas
execuções ficam em `results/` e não substituem essas evidências.
O comando k6 aberto terminou com código 99 por thresholds violados; o npm
reportou falha do comando, como esperado. Não relaxamos os limites para
produzir uma aprovação artificial.

Os números são medições locais, dependem do ambiente e não representam
capacidade de um ambiente de produção. Para reproduzir, siga o README.

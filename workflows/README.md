# workflows

**Status: não implementado.** Fase C.

Orquestração assíncrona por domínio (Celery + Redis). Nenhuma requisição HTTP fica aberta durante cálculo (§8.5).

- `protein/` — identidade do alvo, qualidade estrutural, preparação
- `docking/` — docking nos dois estados, ISC, cache por hash
- `pharmacology/` — inferência T1–T4, calibração conformal, domínio
- `optimization/` — enumeração de análogos e pontuação multiparamétrica (Fase E)

Toda execução grava em `workflow_runs` com chave de cache, parâmetros, ambiente de software e custo medido. Teto de orçamento por projeto bloqueia a execução **antes** do estouro, com status `budget_blocked` (§8.4).

# ADR 0001 — Fundação antes de modelo, e nenhum motor científico na Fase 0

- **Data:** 2026-11-29
- **Status:** aceita
- **Referência:** Documento Mestre v2.0, §12 e §16

## Contexto

O v1.0 do documento mandava criar repositório e rodar Docker como próxima ação, antes de saber se o problema científico tinha dado para existir. O v2.0 inverte a ordem: a Fase A não tem código, e o gate dela pode encerrar o projeto.

Ao mesmo tempo, a §8.6 define uma estrutura de repositório com seis subpacotes em `engine/`, e a §16 adverte que um prompt que pede oito módulos recebe oito módulos rasos.

## Decisão

1. A Fase 0 entrega **apenas fundação**: estrutura, configuração, Docker Compose, API mínima, banco, migrações, health checks, logging e testes. Nenhum motor científico.
2. Os subpacotes de `engine/` são criados com **interface e docstring declarando escopo, fase responsável e regra científica aplicável** — e nada mais. Não há função que retorne valor plausível sem cálculo real.
3. As quatro tabelas de rastreabilidade (`organizations`, `software_environments`, `workflow_runs`, `data_provenance`) entram já na Fase 0, antes de haver o que rastrear.
4. As regras científicas da §16 são implementadas como **código testável** desde já, mesmo sem motor que as consuma.

## Consequências

**Positivas.** A fundação é compatível com qualquer resultado da Fase A — inclusive com o encerramento do projeto, caso em que nada de científico foi desperdiçado. As regras científicas passam a ter teste de regressão antes de existir modelo que possa violá-las. Rastreabilidade não precisa ser retroajustada.

**Negativas.** O repositório não demonstra nada científico. Para um observador externo, parece pouco. Essa é a aparência correta do estado real do projeto, e disfarçá-la com módulos rasos seria o erro que o documento descreve.

**Risco aceito.** Declarar interface sem implementação pode envelhecer: uma interface desenhada antes dos dados pode não servir. Mitigação: as docstrings declaram escopo e regra, não assinatura de função, justamente para não congelar decisão que depende de dado inexistente.

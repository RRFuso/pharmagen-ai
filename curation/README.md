# Curadoria

**Status: não implementado.** Fase 1.

A curadoria é o gargalo do projeto e o ativo proprietário real da empresa: o dado público é de todos, o juízo de curadoria é seu (§9.2).

## O que vive aqui

- `rules/` — regras de harmonização versionadas. Mudança de regra exige reexecução da curadoria com preservação do histórico de decisões anteriores (§11.3).
- `pipeline/` — ingestão, deduplicação, harmonização e sinalização de conflito.

## As regras de harmonização (§5.1)

1. **Agonista de referência declarado por alvo.** Para os receptores β-adrenérgicos, isoprenalina. Emax de qualquer composto é expresso como fração do Emax da referência no mesmo artigo e no mesmo ensaio.
2. **Registro obrigatório de tipo de ensaio, sistema de expressão, espécie e leitura.** A falta de qualquer um impede o uso do registro para T1 e T2.
3. **Ensaio como efeito aleatório** no modelo de potência, não como variável ignorada.
4. **Proibição de conversão automática** entre IC50 e Ki.
5. **Faixa de corte declarada e versionada** para a classificação ordinal, fixada na Fase B e registrada, nunca ajustada depois de ver o resultado.

O item 5 é onde quase todo modelo publicado nesta área falha: limiares escolhidos após observar a métrica são uma forma silenciosa de sobreajuste.

As regras 1, 2 e 4 já existem como código executável em `backend/app/core/pharmacology_rules.py`, com teste em `tests/scientific_validation/`.

## Deduplicação

Por InChIKey, **considerando forma de sal e tautômero** (§9.3). O mesmo princípio ativo registrado como cloridrato e como base livre gera duplicatas que inflam o conjunto de treino e vazam entre treino e teste.

## Curation Console

Interface própria, Fase 1 (§11.3): fila de registros pendentes, exibição lado a lado do registro bruto e dos campos normalizados, sinalização automática de conflito entre artigos, aprovação ou rejeição com justificativa obrigatória e autoria registrada, aplicação em lote com pré-visualização.

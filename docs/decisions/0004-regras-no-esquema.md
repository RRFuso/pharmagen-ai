# ADR 0004 — Duas regras científicas vivem no esquema, não em Python

- **Data:** 2026-11-29
- **Status:** aceita
- **Referência:** Documento Mestre v2.0, §9.4 e §5.1 item 1

## Contexto

As regras científicas da §16 estão implementadas em
`backend/app/core/pharmacology_rules.py`, com teste. Isso protege contra erro,
mas não contra contorno: qualquer caminho de código novo — uma ingestão em
lote, um script de correção, uma consulta de reparo — pode escrever no banco
sem passar por elas.

Duas dessas regras decidem se um rótulo pode treinar um modelo. São as mais
caras de violar e as mais fáceis de violar por acidente.

## Decisão

**§9.4 — elegibilidade de treino.** `experimental_assays.eligible_for_training`
é coluna `GENERATED ALWAYS AS ... STORED`, calculada de espécie, sistema de
expressão e tipo de ensaio, com `btrim` para que string em branco não conte
como preenchida. O ORM não tem setter; o banco calcula.

**§5.1 item 1 — normalização de Emax.** `experimental_results` guarda apenas
medida bruta: não existe coluna de Emax relativo. Um valor relativo existe só
como linha de `normalization_records`, que referencia obrigatoriamente a medida
da referência e carrega `CHECK (same_article)` e `CHECK (same_assay)`.

A garantia é estrutural antes de ser restritiva: não há lugar no esquema onde um
Emax relativo órfão caiba.

## Consequências

Um registro incompleto não pode ser marcado como elegível nem por engano nem de
propósito. Um Emax relativo sem procedência de normalização é impossível de
representar. As duas regras sobrevivem a refatoração, a script ad-hoc e a
mudança de equipe.

O custo é flexibilidade: corrigir um registro mal normalizado exige apagar e
recriar a linha de normalização, em vez de editar um número. Isso é aceitável —
e, na verdade, desejável, porque a correção passa a deixar rastro.

## Desvio de nome registrado

A §9.1 lista a tabela como `references`. O nome implementado é
`bibliographic_references`, porque `references` é palavra reservada no
PostgreSQL: o identificador sairia citado e toda consulta SQL crua da Curation
Console precisaria de aspas permanentemente. O papel da tabela não muda.

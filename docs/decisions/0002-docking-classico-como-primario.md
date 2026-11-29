# ADR 0002 — Docking clássico como motor primário

- **Data:** 2026-11-29
- **Status:** aceita
- **Referência:** Documento Mestre v2.0, §14.2

## Contexto

Métodos de docking por aprendizado profundo apresentam desempenho reportado atraente. Há crítica metodológica publicada (arXiv:2412.02889) indicando que o desempenho reportado do DiffDock está fortemente associado à presença, no conjunto de treino, de complexos quase idênticos aos de teste — com diferença de cerca de 40 pontos percentuais entre casos com e sem vizinho próximo, comportamento descrito pelos autores como próximo de uma consulta a tabela.

O alvo primário deste projeto, ADRB2, é abundante no PDB.

## Decisão

Docking clássico é o motor primário. Métodos de aprendizado profundo entram apenas como **comparação reportada**, nunca como fonte das poses que alimentam o índice de seletividade conformacional.

## Consequências

O resultado inicial do projeto não será inflado pela abundância do ADRB2 no PDB, e não quebrará na expansão para receptores menos representados. O custo é desempenho de pose possivelmente inferior ao que um método de aprendizado profundo reportaria neste alvo específico — o que é exatamente o ponto.

Esta decisão interage com a ablation obrigatória (§4.3): a comparação entre métodos de docking é reportada ao lado da ablation, não no lugar dela.

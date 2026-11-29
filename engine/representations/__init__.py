"""Camada de representação (§3.2, §8.2).

É o que conecta os módulos científicos e o que separa um motor de um
orquestrador. Calcula uma vez e reutiliza, via feature store versionado.

Representações de referência (baseline honesto, a ser superado e não pulado):

- Ligante: ECFP4 (raio 2, 2048 bits) + descritores físico-químicos.
- Proteína: vetor de resíduos do sítio em numeração de Ballesteros–Weinstein.
- Interface: vetor de contatos ligante–resíduo por pose, identidade preservada.
  **É aqui que o sinal de eficácia vive.**
- Estado conformacional: par de pontuações de docking (ativo, inativo) e a
  diferença entre elas.

A numeração de Ballesteros–Weinstein não é detalhe: é o que torna um resíduo de
TM5 do ADRB2 comparável ao resíduo equivalente de outro receptor da classe.
Sem ela, não há transferência entre alvos.

Fase responsável: C (fundação da camada) e 2 (vetores de contato).
"""

PHASE = "C"

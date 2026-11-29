"""Binding Intelligence — docking em dois estados e ISC (§4.1).

Índice de seletividade conformacional:

    ISC = ΔG_ativo − ΔG_inativo

Leitura prevista: ISC negativo indica preferência pelo estado ativo e tendência
a agonismo; ISC positivo, preferência pelo inativo e tendência a agonismo
inverso; ISC próximo de zero, antagonismo neutro.

Três cuidados sem os quais o índice é ruído (§4.1):

1. **Preparação idêntica** nos dois estados: mesma protonação, mesmo tratamento
   de águas, mesma caixa, mesma semente. Qualquer assimetria vira sinal falso.
2. **Normalização por tamanho do ligante** — funções de pontuação escalam com
   número de átomos pesados.
3. **Ensemble de estruturas por estado** quando houver mais de uma, com média e
   dispersão reportadas.

Decisão de método: **docking clássico como motor primário**. Métodos de docking
por aprendizado profundo entram apenas como comparação reportada, pela crítica
de vazamento por vizinho próximo no conjunto de treino (§14.2).

Nenhuma saída deste módulo é evidência de ligação ou de atividade (§16).

Fase responsável: 2 / D.
"""

PHASE = "2"

"""Experimental Intelligence — ingestão e comparação previsto × observado (§6).

O loop entre este módulo e o de farmacologia é o que torna a plataforma um
motor e não um relatório: resultado experimental que chega atualiza o modelo e
a curadoria.

Campos obrigatórios por medida experimental (§9.4): unidade original e
normalizada, espécie, sistema de expressão, tipo de ensaio, leitura, agonista
de referência, atividade basal quando aplicável, temperatura, pH, protocolo,
replicatas, referência bibliográfica e julgamento de qualidade.

Registro sem espécie, sistema de expressão ou tipo de ensaio pode ser
armazenado e exibido; **não pode treinar** (§9.4).

Fase responsável: 1 / F.
"""

PHASE = "1"

"""Protein Intelligence (§2.1, §2.2, §11.2).

Identidade do alvo, sequência, domínios, cadeias, cofatores, qualidade
estrutural, estados conformacionais disponíveis e mapeamento de sítios
ortostéricos e alostéricos.

Entradas: FASTA, UniProt ID, PDB ID, upload PDB/mmCIF — com validação de
formato, resolução e resíduos ausentes.

Regra: estrutura de referência não entra em uso sem verificação de resolução,
cadeias, resíduos ausentes, mutações de constructo e ligantes presentes (§10.2).

Fase responsável: C (identidade e qualidade) e 2 (preparação em dois estados).
"""

PHASE = "C"

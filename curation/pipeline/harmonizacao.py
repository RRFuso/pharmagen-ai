"""Harmonização de Emax contra agonista de referência (§5.1, item 1).

A regra: Emax de qualquer composto é expresso como fração do Emax da referência
**no mesmo artigo e no mesmo ensaio**. Isso não é preferência metodológica.
Emax depende de reserva de receptor, sistema de expressão e leitura; o mesmo
composto aparece como agonista parcial num ensaio e total noutro. Um modelo
treinado sobre rótulos não harmonizados aprende o laboratório, não a
farmacologia.

A consequência prática é desconfortável e é o ponto: a maioria dos registros de
Emax do ChEMBL **não tem** a referência medida no mesmo artigo e ensaio. Esses
registros não produzem rótulo harmonizado. Quantos são é uma das respostas que
a Fase A precisa dar — e é por isso que este módulo conta os descartes em vez
de escondê-los atrás de uma conversão plausível.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from backend.app.core.pharmacology_rules import ScientificRuleViolation, normalize_emax
from curation.pipeline.elegibilidade import RegistroAuditado


class MotivoDescarte:
    SEM_REFERENCIA_NO_GRUPO = "sem_referencia_no_mesmo_artigo_e_ensaio"
    UNIDADES_DIVERGENTES = "unidades_divergentes_entre_composto_e_referencia"
    REFERENCIA_ZERO = "emax_da_referencia_igual_a_zero"
    VALOR_AUSENTE = "valor_de_emax_ausente"
    SEM_AGRUPAMENTO = "artigo_ou_ensaio_nao_identificado"


@dataclass(slots=True)
class RegistroHarmonizado:
    registro: RegistroAuditado
    emax_relativo: float
    referencia_molecule_chembl_id: str
    grupo: tuple[str, str]
    """(document_chembl_id, assay_chembl_id)."""


@dataclass(slots=True)
class ResultadoHarmonizacao:
    harmonizados: list[RegistroHarmonizado]
    descartes: dict[str, int]
    grupos_com_referencia: int
    grupos_sem_referencia: int

    @property
    def total_descartado(self) -> int:
        return sum(self.descartes.values())


def harmonizar(
    registros: list[RegistroAuditado],
    *,
    referencia_ids: set[str],
) -> ResultadoHarmonizacao:
    """Normaliza Emax por grupo (artigo, ensaio).

    `referencia_ids` são os ChEMBL IDs do agonista de referência, resolvidos por
    nome e registrados no relatório — não embutidos no código.
    """
    grupos: dict[tuple[str, str], list[RegistroAuditado]] = defaultdict(list)
    descartes: dict[str, int] = defaultdict(int)

    for registro in registros:
        if registro.grandeza != "eficacia":
            continue
        if not registro.document_chembl_id or not registro.assay_chembl_id:
            descartes[MotivoDescarte.SEM_AGRUPAMENTO] += 1
            continue
        grupos[(registro.document_chembl_id, registro.assay_chembl_id)].append(registro)

    harmonizados: list[RegistroHarmonizado] = []
    grupos_com_referencia = 0
    grupos_sem_referencia = 0

    for grupo, membros in grupos.items():
        referencias = [
            m
            for m in membros
            if m.molecule_chembl_id in referencia_ids and m.standard_value is not None
        ]
        if not referencias:
            grupos_sem_referencia += 1
            descartes[MotivoDescarte.SEM_REFERENCIA_NO_GRUPO] += len(membros)
            continue

        grupos_com_referencia += 1
        # Mais de uma medida da referência no mesmo grupo: usa a de maior Emax,
        # que é a definição de "resposta máxima do sistema" para aquele ensaio.
        referencia = max(referencias, key=lambda m: m.standard_value or 0.0)

        for membro in membros:
            if membro.molecule_chembl_id in referencia_ids:
                continue
            if membro.standard_value is None:
                descartes[MotivoDescarte.VALOR_AUSENTE] += 1
                continue
            if (membro.standard_units or None) != (referencia.standard_units or None):
                descartes[MotivoDescarte.UNIDADES_DIVERGENTES] += 1
                continue
            try:
                relativo = normalize_emax(
                    compound_emax=membro.standard_value,
                    reference_agonist_emax=referencia.standard_value or 0.0,
                    same_article=True,
                    same_assay=True,
                )
            except ScientificRuleViolation:
                descartes[MotivoDescarte.REFERENCIA_ZERO] += 1
                continue

            harmonizados.append(
                RegistroHarmonizado(
                    registro=membro,
                    emax_relativo=relativo,
                    referencia_molecule_chembl_id=referencia.molecule_chembl_id or "",
                    grupo=grupo,
                )
            )

    return ResultadoHarmonizacao(
        harmonizados=harmonizados,
        descartes=dict(descartes),
        grupos_com_referencia=grupos_com_referencia,
        grupos_sem_referencia=grupos_sem_referencia,
    )

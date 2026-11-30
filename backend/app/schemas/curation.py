"""Contratos da Curation Console (§11.3).

A curadoria é o gargalo do projeto e o ativo proprietário real. A interface
dela não é tela de administração: é a bancada onde o juízo farmacológico é
exercido e registrado.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import Field

from backend.app.schemas.common import ApiModel

#: Justificativa mais curta que isto não é justificativa. "ok" e "confirmado"
#: não permitem refazer a curadoria quando uma regra muda (§11.3), que é a
#: razão de o campo existir.
MINIMO_JUSTIFICATIVA = 15


class TipoPendencia(StrEnum):
    SISTEMA_DE_EXPRESSAO = "sistema_de_expressao"
    """Detectado por heurística no texto livre; aguarda confirmação humana."""

    ATIVIDADE_BASAL = "atividade_basal"
    """Sinal de atividade constitutiva no texto; decide se o subtipo de
    antagonismo é determinável (§2.3)."""

    CONFLITO_DE_CLASSE = "conflito_de_classe"
    """Mesmo ligante com classes divergentes entre artigos."""


class AcaoCuradoria(StrEnum):
    CONFIRMAR = "confirmar"
    REJEITAR = "rejeitar"
    INCONCLUSIVO = "inconclusivo"


class ItemDaFila(ApiModel):
    """Um registro aguardando julgamento."""

    assay_id: str
    external_assay_id: str | None
    tipo: TipoPendencia
    description: str | None

    species: str | None
    assay_type: str | None
    expression_system: str | None
    expression_system_candidate: str | None
    expression_system_source: str | None
    basal_activity_measurable: bool | None
    basal_activity_candidate: bool | None

    reference_external_id: str | None
    reference_year: int | None
    medidas: int = 0

    eligible_for_training: bool
    """Vem do banco, não é recalculado aqui (§9.4)."""

    campos_ausentes: list[str] = Field(default_factory=list)
    """O que falta para o registro poder treinar, se for suprível."""


class ConflitoNaFila(ApiModel):
    conflict_id: str
    parent_inchikey: str
    uniprot_accession: str | None
    divergent_classes: dict[str, list[str]]
    spans_articles: bool
    status: str


class DecisaoRequest(ApiModel):
    """Decisão de curadoria. Justificativa obrigatória, com piso de tamanho."""

    acao: AcaoCuradoria
    justificativa: str = Field(min_length=MINIMO_JUSTIFICATIVA, max_length=4000)
    regra: str | None = Field(
        default=None, description="Código da regra de curadoria aplicada, quando houver."
    )
    valor_confirmado: str | None = Field(
        default=None,
        description=(
            "Para confirmar sistema de expressão: o valor que passa a ser oficial. "
            "Pode corrigir o candidato detectado por heurística."
        ),
    )
    atividade_basal_confirmada: bool | None = None
    dupla_anotacao: bool = False
    """Marca anotação independente de uma amostra, para medir concordância."""


class DecisaoResponse(ApiModel):
    decision_id: str
    assay_id: str | None
    conflict_id: str | None
    acao: AcaoCuradoria
    eligible_for_training: bool | None
    """Estado da coluna gerada depois da decisão — lido do banco, não inferido."""

    decidido_em: datetime


class ProgressoCuradoria(ApiModel):
    """Estado da curadoria. Nenhum número aqui é estimado ou simulado."""

    ensaios_total: int
    ensaios_elegiveis: int
    ensaios_pendentes: int
    ensaios_inelegiveis: int

    conflitos_abertos: int
    conflitos_resolvidos: int

    decisoes_registradas: int
    decisoes_com_dupla_anotacao: int

    ligantes: int
    medidas: int
    normalizacoes: int

    base_vazia: bool
    """True quando nada foi ingerido. A interface diz isso em vez de mostrar
    zeros que parecem resultado (§8.5)."""

    @property
    def cobertura_dupla_anotacao(self) -> float:
        if not self.decisoes_registradas:
            return 0.0
        return self.decisoes_com_dupla_anotacao / self.decisoes_registradas


class ConcordanciaResponse(ApiModel):
    """Concordância entre anotadores (§9.2).

    `kappa` é nulo quando indefinido, com o motivo declarado. Devolver zero no
    lugar mentiria para baixo quando a concordância observada é total; devolver
    um mentiria para cima quando o acaso explica tudo.
    """

    itens_pareados: int
    concordancia_observada: float
    concordancia_esperada: float | None
    kappa: float | None
    motivo_indefinido: str | None
    leitura: str | None
    matriz: dict[str, dict[str, int]]
    decisoes_totais: int
    decisoes_marcadas_como_independentes: int


class RegraDeCuradoria(ApiModel):
    code: str
    version: int
    description: str
    document_section: str | None
    active: bool
    automatizada: bool
    """False quando a regra exige leitura do artigo. Declarado, não fingido."""

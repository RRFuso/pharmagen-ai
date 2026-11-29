"""Contratos compartilhados.

A regra de apresentação da §11.4 — dado experimental, predição e hipótese
visualmente distintos, sempre — começa aqui: a distinção é um campo do
contrato, não uma convenção de frontend.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class EvidenceKind(StrEnum):
    """Natureza epistêmica de um valor exibido (§1.5, §11.4)."""

    OBSERVED = "observed"
    """Medida experimental."""

    COMPUTED = "computed"
    """Resultado de cálculo ou inferência. Nunca é prova de atividade."""

    HYPOTHESIS = "hypothesis"
    """Afirmação derivada da literatura, ainda não verificada neste projeto."""


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class AnnotatedValue(ApiModel):
    """Valor acompanhado de sua natureza e da sua proveniência."""

    value: float | str | None
    evidence_kind: EvidenceKind
    source: str | None = Field(
        default=None, description="Referência bibliográfica, base de origem ou versão de modelo."
    )
    uncertainty: str | None = Field(
        default=None, description="Intervalo, conjunto conformal ou dispersão (§5.2)."
    )
    out_of_domain: bool | None = Field(
        default=None, description="Sinal de fora-de-domínio quando aplicável (§5.3)."
    )

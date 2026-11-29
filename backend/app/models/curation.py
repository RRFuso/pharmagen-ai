"""Curadoria: regras, decisões e conflitos (§9.2, §11.3).

`curation_decisions` é o ativo proprietário real da empresa: o dado público é
de todos, o juízo de curadoria é seu. Duas consequências de desenho:

- **Justificativa obrigatória**, com CHECK no banco. Decisão sem razão escrita
  não é curadoria, é digitação, e não permite refazer a curadoria quando uma
  regra muda.
- **Autoria e regra registradas.** Quem aceitou qual registro, sob qual regra e
  em que data (§9.2). É o que torna possível medir concordância entre
  anotadores — e curador único não consegue medir reprodutibilidade do próprio
  juízo, que é o que um revisor de data paper vai pedir.

Regras são **versionadas** porque mudança de regra exige reexecução da
curadoria preservando o histórico das decisões anteriores (§11.3).
"""

from __future__ import annotations

import uuid
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base, Timestamped, UUIDPrimaryKey


class CurationOutcome(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"
    """Resposta válida e preferida à classificação forçada (§2.3)."""


class ConflictStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    UNRESOLVABLE = "unresolvable"
    """Fontes irreconciliáveis. Fica fora do treino, com a razão registrada."""


class CurationRule(UUIDPrimaryKey, Timestamped, Base):
    """Regra de harmonização versionada (§11.3)."""

    __tablename__ = "curation_rules"
    __table_args__ = (UniqueConstraint("code", "version", name="uq_curation_rule_code_version"),)

    code: Mapped[str] = mapped_column(String(60), nullable=False)
    """Ex.: emax-normalizacao-referencia, ic50-ki-proibida."""

    version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    document_section: Mapped[str | None] = mapped_column(String(20))
    """Seção do Documento Mestre que a regra implementa, ex.: 5.1."""

    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )


class CurationDecision(UUIDPrimaryKey, Timestamped, Base):
    """Decisão de curadoria sobre um registro, com autoria e justificativa."""

    __tablename__ = "curation_decisions"
    __table_args__ = (
        CheckConstraint("btrim(justification) <> ''", name="ck_decision_justification_present"),
        CheckConstraint(
            "experimental_result_id IS NOT NULL OR experimental_assay_id IS NOT NULL",
            name="ck_decision_has_subject",
        ),
    )

    experimental_result_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("experimental_results.id", ondelete="CASCADE")
    )
    experimental_assay_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("experimental_assays.id", ondelete="CASCADE")
    )
    curation_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("curation_rules.id", ondelete="SET NULL")
    )
    curator_user_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    outcome: Mapped[CurationOutcome] = mapped_column(
        Enum(
            CurationOutcome,
            name="curation_outcome",
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
            create_constraint=True,
        ),
        nullable=False,
    )
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    """Obrigatória por CHECK. Decisão sem razão escrita não permite refazer a curadoria."""

    superseded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("curation_decisions.id", ondelete="SET NULL")
    )
    """Reexecução por mudança de regra preserva a decisão anterior (§11.3)."""

    is_double_annotation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.false()
    )
    """Marca a dupla anotação independente usada para medir concordância.

    Curador único não consegue medir reprodutibilidade do próprio juízo. Uma
    amostra dupla-anotada por um segundo farmacólogo converte 'confie em mim'
    num kappa reportável.
    """

    rule: Mapped[CurationRule | None] = relationship()


class CurationConflict(UUIDPrimaryKey, Timestamped, Base):
    """Mesmo composto e alvo com classes funcionais divergentes (§11.3).

    Rótulo em conflito não é rótulo até alguém decidir. Fica fora da contagem
    do gate e nesta fila.
    """

    __tablename__ = "curation_conflicts"
    __table_args__ = (
        UniqueConstraint("ligand_id", "target_id", name="uq_conflict_ligand_target"),
    )

    ligand_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("ligands.id", ondelete="CASCADE"), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("protein_targets.id", ondelete="CASCADE"), nullable=False
    )
    resolving_decision_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("curation_decisions.id", ondelete="SET NULL")
    )

    divergent_classes: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    """Classes em conflito e os artigos de onde cada uma vem."""

    spans_articles: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.false()
    )
    status: Mapped[ConflictStatus] = mapped_column(
        Enum(
            ConflictStatus,
            name="conflict_status",
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
            create_constraint=True,
        ),
        nullable=False,
        default=ConflictStatus.OPEN,
        server_default=ConflictStatus.OPEN.value,
    )

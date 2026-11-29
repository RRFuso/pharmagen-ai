"""Evidência experimental, referência de ensaio e normalização (§9.1, §9.4).

Duas regras do documento são codificadas **no esquema**, não em Python, para
que nenhum caminho de código possa contorná-las:

**§9.4 — registro sem espécie, sistema de expressão ou tipo de ensaio não
treina.** `eligible_for_training` é coluna gerada pelo banco a partir dos três
campos. Não há setter: o banco calcula, e um registro incompleto não pode ser
marcado como elegível nem por engano nem de propósito.

**§5.1 item 1 — Emax só é comparável contra referência declarada, no mesmo
artigo e no mesmo ensaio.** `experimental_results` guarda apenas medida bruta.
Emax relativo existe só como `normalization_records`, que por construção
aponta para a medida da referência e carrega um CHECK exigindo mesmo artigo e
mesmo ensaio. Um Emax relativo sem procedência de normalização é
estruturalmente impossível, não apenas proibido.
"""

from __future__ import annotations

import uuid
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base, Timestamped, UUIDPrimaryKey

#: Expressão que o banco usa para decidir elegibilidade de treino (§9.4).
EXPRESSAO_ELEGIBILIDADE = (
    "species IS NOT NULL AND btrim(species) <> '' "
    "AND expression_system IS NOT NULL AND btrim(expression_system) <> '' "
    "AND assay_type IS NOT NULL AND btrim(assay_type) <> ''"
)


class MeasurementKind(StrEnum):
    """Grandeza medida. Afinidade, potência e eficácia nunca se misturam (§16)."""

    KI = "Ki"
    KD = "Kd"
    IC50 = "IC50"
    EC50 = "EC50"
    EMAX = "Emax"


class Reference(UUIDPrimaryKey, Timestamped, Base):
    """Referência bibliográfica. Campo obrigatório por medida (§9.4)."""

    __tablename__ = "bibliographic_references"
    """Desvio deliberado do nome da §9.1.

    O documento lista a tabela como `references`, que é palavra reservada no
    PostgreSQL: o identificador sairia citado ("references") e toda consulta
    SQL crua da Curation Console precisaria de aspas para sempre. O nome muda,
    o papel não.
    """

    doi: Mapped[str | None] = mapped_column(String(200), unique=True)
    pmid: Mapped[str | None] = mapped_column(String(20), unique=True)
    external_document_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    """Identificador na base de origem, ex.: documento do ChEMBL."""

    year: Mapped[int | None] = mapped_column(Integer)
    """Usado pelo split temporal (§10.5)."""

    data_provenance_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("data_provenance.id", ondelete="SET NULL")
    )


class ReferenceAgonist(UUIDPrimaryKey, Timestamped, Base):
    """Agonista de referência declarado por alvo (§5.1, item 1; §9.2).

    Sem esta tabela a normalização da §5.1 não é representável e o rótulo de T1
    não é auditável. Para os receptores β-adrenérgicos, isoprenalina.
    """

    __tablename__ = "reference_agonists"
    __table_args__ = (
        UniqueConstraint("target_id", "ligand_id", name="uq_reference_agonist_target_ligand"),
    )

    target_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("protein_targets.id", ondelete="CASCADE"), nullable=False
    )
    ligand_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("ligands.id", ondelete="RESTRICT"), nullable=False
    )
    declared_by: Mapped[str] = mapped_column(String(200), nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text)


class ExperimentalAssay(UUIDPrimaryKey, Timestamped, Base):
    """Ensaio, com os metadados que decidem elegibilidade de treino (§9.4)."""

    __tablename__ = "experimental_assays"
    __table_args__ = (
        UniqueConstraint("external_assay_id", name="uq_assay_external_id"),
    )

    reference_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("bibliographic_references.id", ondelete="RESTRICT"), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("protein_targets.id", ondelete="CASCADE"), nullable=False
    )
    reference_agonist_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("reference_agonists.id", ondelete="SET NULL")
    )
    data_provenance_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("data_provenance.id", ondelete="SET NULL")
    )

    external_assay_id: Mapped[str | None] = mapped_column(String(50), index=True)
    description: Mapped[str | None] = mapped_column(Text)

    # Os três campos da §9.4. Ausência impede treino, não armazenamento.
    species: Mapped[str | None] = mapped_column(String(120))
    expression_system: Mapped[str | None] = mapped_column(String(120))
    assay_type: Mapped[str | None] = mapped_column(String(80))

    # Campos CANDIDATOS: o que a heurística sobre texto livre sugeriu, e de
    # onde. Deliberadamente separados dos campos acima: escrever um valor
    # heurístico em `expression_system` faria a coluna gerada marcar o
    # registro como elegível para treino com base em suposição. Enquanto o
    # curador não confirmar, o campo oficial fica nulo e o registro não treina.
    #
    # É assim que as três camadas de elegibilidade do inventário —
    # elegivel / pendente_curadoria / inelegivel — passam a ser propriedade do
    # banco e não convenção de código.
    expression_system_candidate: Mapped[str | None] = mapped_column(String(120))
    expression_system_source: Mapped[str | None] = mapped_column(String(40))
    """structured ou heuristic_description. Nulo quando não houve sinal."""

    basal_activity_candidate: Mapped[bool | None] = mapped_column(Boolean)
    basal_activity_source: Mapped[str | None] = mapped_column(String(40))

    readout: Mapped[str | None] = mapped_column(String(120))
    temperature_celsius: Mapped[float | None] = mapped_column(Float)
    ph: Mapped[float | None] = mapped_column(Float)
    protocol: Mapped[str | None] = mapped_column(Text)

    basal_activity_measurable: Mapped[bool | None] = mapped_column(Boolean)
    """Pré-requisito para distinguir agonista inverso de antagonista neutro (§2.3).

    Nulo significa 'não se sabe', que é diferente de false. Com nulo ou false, a
    classe reportada é 'antagonista, subtipo indeterminado'.
    """

    eligible_for_training: Mapped[bool] = mapped_column(
        Boolean,
        Computed(EXPRESSAO_ELEGIBILIDADE, persisted=True),
        nullable=False,
    )
    """Coluna GERADA pelo banco (§9.4). Não há caminho de código que a escreva."""

    results: Mapped[list[ExperimentalResult]] = relationship(back_populates="assay")


class ExperimentalResult(UUIDPrimaryKey, Timestamped, Base):
    """Medida bruta. Nenhum valor relativo vive aqui — ver NormalizationRecord."""

    __tablename__ = "experimental_results"
    __table_args__ = (
        CheckConstraint("replicates IS NULL OR replicates > 0", name="ck_result_replicates"),
        UniqueConstraint(
            "assay_id",
            "ligand_id",
            "measurement_kind",
            "value_original",
            name="uq_result_natural",
        ),
    )
    """A chave natural torna a ingestão idempotente: reexecutar não duplica.

    Ressalva registrada: em PostgreSQL NULL não é igual a NULL, então medidas
    sem valor podem duplicar sob esta restrição. Medida sem valor não entra em
    treino de todo modo, e forçar um sentinela seria inventar dado.
    """

    assay_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("experimental_assays.id", ondelete="CASCADE"),
        nullable=False,
    )
    ligand_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("ligands.id", ondelete="RESTRICT"), nullable=False
    )

    measurement_kind: Mapped[MeasurementKind] = mapped_column(
        Enum(
            MeasurementKind,
            name="measurement_kind",
            native_enum=False,
            length=10,
            values_callable=lambda e: [m.value for m in e],
            create_constraint=True,
        ),
        nullable=False,
    )
    value_original: Mapped[float | None] = mapped_column(Float)
    unit_original: Mapped[str | None] = mapped_column(String(30))
    value_normalized: Mapped[float | None] = mapped_column(Float)
    unit_normalized: Mapped[str | None] = mapped_column(String(30))
    """Normalização de UNIDADE (nM, %), não de Emax contra referência."""

    relation: Mapped[str | None] = mapped_column(String(5))
    """=, >, <. Medida censurada não é medida pontual."""

    replicates: Mapped[int | None] = mapped_column(Integer)
    quality_judgement: Mapped[str | None] = mapped_column(String(60))
    source_comment: Mapped[str | None] = mapped_column(Text)

    assay: Mapped[ExperimentalAssay] = relationship(back_populates="results")


class NormalizationRecord(UUIDPrimaryKey, Timestamped, Base):
    """Emax relativo, com a medida da referência que o produziu (§5.1, item 1).

    O CHECK exigindo mesmo artigo e mesmo ensaio está no banco de propósito:
    cruzar fontes faz o modelo aprender o laboratório, não a farmacologia, e
    essa é a falha mais silenciosa da área.
    """

    __tablename__ = "normalization_records"
    __table_args__ = (
        CheckConstraint("same_article", name="ck_normalization_same_article"),
        CheckConstraint("same_assay", name="ck_normalization_same_assay"),
        CheckConstraint(
            "result_id <> reference_result_id", name="ck_normalization_distinct_results"
        ),
        UniqueConstraint("result_id", name="uq_normalization_result"),
    )

    result_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("experimental_results.id", ondelete="CASCADE"),
        nullable=False,
    )
    reference_result_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("experimental_results.id", ondelete="RESTRICT"),
        nullable=False,
    )
    curation_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("curation_rules.id", ondelete="SET NULL")
    )

    relative_emax: Mapped[float] = mapped_column(Float, nullable=False)
    same_article: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )
    same_assay: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )

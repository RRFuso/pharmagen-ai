"""Alvos proteicos, estruturas e estados conformacionais (§9.1).

Estrutura de referência não entra em uso sem verificação de resolução,
cadeias, resíduos ausentes, mutações de constructo e ligantes presentes
(§10.2). Esses campos existem aqui para que a verificação seja registrada, e
não apenas feita.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base, Timestamped, UUIDPrimaryKey


class ConformationalState(UUIDPrimaryKey, Timestamped, Base):
    """Estado conformacional, com o critério que o caracteriza.

    Tabela em vez de enum porque o critério importa: o motivo DRY em TM3 e o
    NPxxY em TM7 diferenciam estado ativo de inativo (§4.2), e esse critério é
    uma propriedade do estado, não de cada estrutura. Registrá-lo uma vez
    evita que cada estrutura receba uma justificativa escrita à mão.
    """

    __tablename__ = "conformational_states"

    code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    """active, inactive, intermediate, unknown."""

    description: Mapped[str] = mapped_column(Text, nullable=False)
    structural_criteria: Mapped[str | None] = mapped_column(Text)
    """Critério estrutural declarado — ex.: estado dos motivos DRY e NPxxY."""


class ProteinTarget(UUIDPrimaryKey, Timestamped, Base):
    """Alvo, com UniProt como identidade primária.

    UniProt e não ChEMBL: o mapeamento entre eles muda entre releases, e a
    identidade do alvo não pode depender da base de onde o dado veio.
    """

    __tablename__ = "protein_targets"

    uniprot_accession: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    gene_name: Mapped[str | None] = mapped_column(String(50))
    preferred_name: Mapped[str] = mapped_column(String(200), nullable=False)
    organism: Mapped[str] = mapped_column(String(120), nullable=False)
    family: Mapped[str | None] = mapped_column(String(120))
    """Ex.: class A aminergic GPCR. Governa a extensão por adaptadores (§1.5)."""

    structures: Mapped[list[ProteinStructure]] = relationship(back_populates="target")


class ProteinStructure(UUIDPrimaryKey, Timestamped, Base):
    """Estrutura experimental, com a qualidade registrada."""

    __tablename__ = "protein_structures"
    __table_args__ = (UniqueConstraint("pdb_id", "assembly", name="uq_structure_pdb_assembly"),)

    target_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("protein_targets.id", ondelete="CASCADE"), nullable=False
    )
    conformational_state_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("conformational_states.id", ondelete="SET NULL")
    )
    data_provenance_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("data_provenance.id", ondelete="SET NULL")
    )

    pdb_id: Mapped[str] = mapped_column(String(10), nullable=False)
    assembly: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    experimental_method: Mapped[str | None] = mapped_column(String(60))
    resolution_angstrom: Mapped[float | None] = mapped_column(Float)

    chains: Mapped[str | None] = mapped_column(String(120))
    missing_residues: Mapped[str | None] = mapped_column(Text)
    construct_mutations: Mapped[str | None] = mapped_column(Text)
    bound_ligands: Mapped[str | None] = mapped_column(Text)

    quality_reviewed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.false()
    )
    """Marca a verificação da §10.2 como feita, por quem a fez, em review_notes."""

    review_notes: Mapped[str | None] = mapped_column(Text)

    target: Mapped[ProteinTarget] = relationship(back_populates="structures")
    conformational_state: Mapped[ConformationalState | None] = relationship()

"""Ligantes e propriedades moleculares (§9.3).

Campos obrigatórios por molécula: SMILES canonizado, InChI, InChIKey,
estereoquímica, forma de sal, carga, tautômero considerado e coordenadas 3D
quando houver.

A forma de sal e o tautômero importam mais do que parece: o mesmo princípio
ativo registrado como cloridrato e como base livre gera duplicatas que inflam
o conjunto de treino e vazam entre treino e teste. Por isso a identidade
canônica da tabela é o **InChIKey do parente** — sal e solvato removidos,
carga neutralizada, tautômero canonizado — com a estereoquímica preservada.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy import Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base, Timestamped, UUIDPrimaryKey


class Ligand(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "ligands"

    parent_inchikey: Mapped[str] = mapped_column(String(27), nullable=False, unique=True)
    """Identidade canônica. Sal e tautômero colapsados, estereoquímica preservada."""

    parent_inchi: Mapped[str] = mapped_column(Text, nullable=False)
    parent_smiles: Mapped[str] = mapped_column(Text, nullable=False)
    scaffold_smiles: Mapped[str | None] = mapped_column(Text)
    """Esqueleto de Bemis–Murcko. Vazio para compostos acíclicos (§10.5)."""

    observed_salt_forms: Mapped[str | None] = mapped_column(Text)
    """Formas de sal vistas nas fontes, para rastrear de onde o parente veio."""

    tautomer_note: Mapped[str | None] = mapped_column(Text)
    stereochemistry: Mapped[str | None] = mapped_column(String(120))
    net_charge: Mapped[int | None] = mapped_column(Integer)
    has_3d_coordinates: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=sa.false()
    )

    data_provenance_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("data_provenance.id", ondelete="SET NULL")
    )

    properties: Mapped[list[MolecularProperty]] = relationship(back_populates="ligand")


class MolecularProperty(UUIDPrimaryKey, Timestamped, Base):
    """Descritor ou propriedade calculada, com o método declarado.

    O método é obrigatório porque propriedade calculada não é observação: sem
    saber como foi calculada, ela não é comparável nem reproduzível (§1.5).
    """

    __tablename__ = "molecular_properties"
    __table_args__ = (
        UniqueConstraint("ligand_id", "name", "method", name="uq_property_ligand_name_method"),
    )

    ligand_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("ligands.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    value_numeric: Mapped[float | None] = mapped_column(Float)
    value_text: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str | None] = mapped_column(String(30))
    method: Mapped[str] = mapped_column(String(120), nullable=False)
    software_version: Mapped[str | None] = mapped_column(String(60))

    ligand: Mapped[Ligand] = relationship(back_populates="properties")

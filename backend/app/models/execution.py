"""Execução, ambiente de software e orçamento (§8.3, §8.4, §9.1).

Estas três tabelas existem na Fase 0, antes de qualquer motor científico, por
uma razão: rastreabilidade adicionada depois é rastreabilidade incompleta. Toda
execução futura — preparação, docking, inferência, treino — grava aqui.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base, Timestamped, UUIDPrimaryKey


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CACHED = "cached"
    BUDGET_BLOCKED = "budget_blocked"
    """Execução barrada pelo teto de orçamento antes de consumir recurso (§8.4)."""


class SoftwareEnvironment(UUIDPrimaryKey, Timestamped, Base):
    """Ambiente que produziu um resultado (§9.1, MLOps).

    Sem isto, reexecução idêntica não é verificável e o critério de sucesso
    técnico da §15 não é auditável.
    """

    __tablename__ = "software_environments"
    __table_args__ = (UniqueConstraint("fingerprint", name="uq_software_env_fingerprint"),)

    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    """Hash do conjunto de versões declaradas abaixo."""

    platform_version: Mapped[str] = mapped_column(String(50), nullable=False)
    python_version: Mapped[str] = mapped_column(String(50), nullable=False)
    dependencies: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    container_image: Mapped[str | None] = mapped_column(String(300))
    git_commit: Mapped[str | None] = mapped_column(String(64))


class WorkflowRun(UUIDPrimaryKey, Timestamped, Base):
    """Execução de workflow, com chave de cache e custo medido."""

    __tablename__ = "workflow_runs"
    __table_args__ = (
        Index("ix_workflow_runs_cache_key", "cache_key"),
        Index("ix_workflow_runs_project_status", "project_id", "status"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    software_environment_id: Mapped[uuid.UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("software_environments.id", ondelete="SET NULL")
    )

    workflow_kind: Mapped[str] = mapped_column(String(80), nullable=False)
    """Ex.: structure_preparation, docking, inference, training (§8.4)."""

    status: Mapped[RunStatus] = mapped_column(
        Enum(
            RunStatus,
            name="run_status",
            native_enum=False,
            length=30,
            values_callable=lambda e: [m.value for m in e],
            create_constraint=True,
        ),
        nullable=False,
        default=RunStatus.PENDING,
        server_default=RunStatus.PENDING.value,
    )

    cache_key: Mapped[str | None] = mapped_column(String(64))
    """Digest de ExecutionKey (§8.3). Nulo apenas para workflows não cacheáveis."""

    parameters: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    measured_cost: Mapped[float | None] = mapped_column(Float)
    """Custo medido em unidades internas (§8.4). Obrigatório a partir da Fase C."""

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    failure_reason: Mapped[str | None] = mapped_column(Text)
    """Falhas são exibidas, nunca ocultadas (§11.4)."""

    software_environment: Mapped[SoftwareEnvironment | None] = relationship()


class DataProvenance(UUIDPrimaryKey, Timestamped, Base):
    """Proveniência e licença por registro, não por base (§9.2, §14.1).

    É o que torna possível separar fisicamente a camada de dado de terceiro da
    camada de curadoria própria — mitigação arquitetural do share-alike do
    ChEMBL (§14.1).
    """

    __tablename__ = "data_provenance"
    __table_args__ = (
        Index("ix_data_provenance_record", "source_name", "source_record_id"),
        Index("ix_data_provenance_license", "license_code"),
    )

    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    """Ex.: ChEMBL, BindingDB, PDB, UniProt, user_upload."""

    source_record_id: Mapped[str | None] = mapped_column(String(200))
    source_version: Mapped[str | None] = mapped_column(String(100))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    license_code: Mapped[str] = mapped_column(String(50), nullable=False)
    """Ex.: CC-BY-SA-3.0, CC-BY-4.0, MIT, proprietary (§14.1)."""

    share_alike: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=sa.false()
    )
    """Marca registros cuja redistribuição derivada herda a mesma licença."""

    commercial_use_permitted: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=sa.false()
    )
    license_url: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[str | None] = mapped_column(Text)

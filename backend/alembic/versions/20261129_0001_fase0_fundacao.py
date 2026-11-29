"""Fase 0 — fundação: identidade, execução, ambiente e proveniência de licença.

Revision ID: 0001_fase0_fundacao
Revises:
Create Date: 2026-11-29
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_fase0_fundacao"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUN_STATUS = sa.Enum(
    "pending",
    "running",
    "succeeded",
    "failed",
    "cached",
    "budget_blocked",
    name="run_status",
    native_enum=False,
    length=30,
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False, unique=True),
        sa.Column("slug", sa.String(80), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("full_name", sa.String(200)),
        sa.Column("role", sa.String(50), nullable=False, server_default="researcher"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("organization_id", "email", name="uq_users_org_email"),
    )

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("description", sa.String(2000)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("organization_id", "slug", name="uq_projects_org_slug"),
    )

    op.create_table(
        "software_environments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("platform_version", sa.String(50), nullable=False),
        sa.Column("python_version", sa.String(50), nullable=False),
        sa.Column("dependencies", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("container_image", sa.String(300)),
        sa.Column("git_commit", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("fingerprint", name="uq_software_env_fingerprint"),
    )

    op.create_table(
        "workflow_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "software_environment_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("software_environments.id", ondelete="SET NULL"),
        ),
        sa.Column("workflow_kind", sa.String(80), nullable=False),
        sa.Column("status", RUN_STATUS, nullable=False, server_default="pending"),
        sa.Column("cache_key", sa.String(64)),
        sa.Column("parameters", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("measured_cost", sa.Float),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("failure_reason", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_workflow_runs_cache_key", "workflow_runs", ["cache_key"])
    op.create_index("ix_workflow_runs_project_status", "workflow_runs", ["project_id", "status"])

    op.create_table(
        "data_provenance",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_name", sa.String(100), nullable=False),
        sa.Column("source_record_id", sa.String(200)),
        sa.Column("source_version", sa.String(100)),
        sa.Column("retrieved_at", sa.DateTime(timezone=True)),
        sa.Column("license_code", sa.String(50), nullable=False),
        sa.Column("share_alike", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("commercial_use_permitted", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("license_url", sa.String(500)),
        sa.Column("notes", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_data_provenance_record", "data_provenance", ["source_name", "source_record_id"])
    op.create_index("ix_data_provenance_license", "data_provenance", ["license_code"])


def downgrade() -> None:
    op.drop_index("ix_data_provenance_license", table_name="data_provenance")
    op.drop_index("ix_data_provenance_record", table_name="data_provenance")
    op.drop_table("data_provenance")
    op.drop_index("ix_workflow_runs_project_status", table_name="workflow_runs")
    op.drop_index("ix_workflow_runs_cache_key", table_name="workflow_runs")
    op.drop_table("workflow_runs")
    op.drop_table("software_environments")
    op.drop_table("projects")
    op.drop_table("users")
    op.drop_table("organizations")

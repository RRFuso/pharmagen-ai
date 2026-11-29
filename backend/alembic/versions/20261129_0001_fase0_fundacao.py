"""Fase 0 — fundação: identidade, execução, ambiente e proveniência de licença.

Revision ID: 0001_fase0_fundacao
Revises: (nenhuma)
Create Date: 2026-11-29

O DDL é **renderizado do mesmo metadata que o ORM usa**, não transcrito à mão:
transcrever dezenove tabelas convida a divergência entre modelo e esquema. Há
teste que confere que as duas descrições coincidem.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001_fase0_fundacao"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # pgcrypto é requisito duro: gen_random_uuid() é o default das chaves
    # primárias, e hashes de proveniência dependem dele (§8.3).
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    # pgvector é tolerante NESTA migração por uma razão específica: nenhuma
    # coluna do esquema atual é vetor. A extensão passa a ser requisito duro na
    # migração que introduzir a primeira coluna de embedding — a camada de
    # representação (§8.2, Fase C) —, e lá a falta deve interromper a migração.
    #
    # Exigi-la aqui impediria rodar as migrações em ambiente de desenvolvimento
    # sem pgvector compilado, sem proteger nada em troca. A ausência vira
    # WARNING no log, não silêncio.
    op.execute(
        """
        DO $$
        BEGIN
            CREATE EXTENSION IF NOT EXISTS vector;
        EXCEPTION
            WHEN feature_not_supported OR undefined_file OR insufficient_privilege THEN
                RAISE WARNING
                    'pgvector indisponivel: nenhuma coluna vetor existe ainda, '
                    'mas a camada de representacao (Fase C) vai exigi-la.';
        END
        $$;
        """
    )

    op.execute(
        """
CREATE TABLE organizations (
	name VARCHAR(200) NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	UNIQUE (slug)
)
        """
    )
    op.execute(
        """
CREATE TABLE users (
	organization_id UUID NOT NULL, 
	email VARCHAR(320) NOT NULL, 
	full_name VARCHAR(200), 
	role VARCHAR(50) DEFAULT 'researcher' NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_users_org_email UNIQUE (organization_id, email), 
	FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE CASCADE
)
        """
    )
    op.execute(
        """
CREATE TABLE projects (
	organization_id UUID NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	description VARCHAR(2000), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_projects_org_slug UNIQUE (organization_id, slug), 
	FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE CASCADE
)
        """
    )
    op.execute(
        """
CREATE TABLE software_environments (
	fingerprint VARCHAR(64) NOT NULL, 
	platform_version VARCHAR(50) NOT NULL, 
	python_version VARCHAR(50) NOT NULL, 
	dependencies JSONB DEFAULT '{}' NOT NULL, 
	container_image VARCHAR(300), 
	git_commit VARCHAR(64), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_software_env_fingerprint UNIQUE (fingerprint)
)
        """
    )
    op.execute(
        """
CREATE TABLE workflow_runs (
	project_id UUID NOT NULL, 
	software_environment_id UUID, 
	workflow_kind VARCHAR(80) NOT NULL, 
	status VARCHAR(30) DEFAULT 'pending' NOT NULL, 
	cache_key VARCHAR(64), 
	parameters JSONB DEFAULT '{}' NOT NULL, 
	measured_cost FLOAT, 
	started_at TIMESTAMP WITH TIME ZONE, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	failure_reason TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE, 
	FOREIGN KEY(software_environment_id) REFERENCES software_environments (id) ON DELETE SET NULL, 
	CONSTRAINT run_status CHECK (status IN ('pending', 'running', 'succeeded', 'failed', 'cached', 'budget_blocked'))
)
        """
    )
    op.execute("CREATE INDEX ix_workflow_runs_cache_key ON workflow_runs (cache_key)")
    op.execute("CREATE INDEX ix_workflow_runs_project_status ON workflow_runs (project_id, status)")
    op.execute(
        """
CREATE TABLE data_provenance (
	source_name VARCHAR(100) NOT NULL, 
	source_record_id VARCHAR(200), 
	source_version VARCHAR(100), 
	retrieved_at TIMESTAMP WITH TIME ZONE, 
	license_code VARCHAR(50) NOT NULL, 
	share_alike BOOLEAN DEFAULT false NOT NULL, 
	commercial_use_permitted BOOLEAN DEFAULT false NOT NULL, 
	license_url VARCHAR(500), 
	notes TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
)
        """
    )
    op.execute("CREATE INDEX ix_data_provenance_record ON data_provenance (source_name, source_record_id)")
    op.execute("CREATE INDEX ix_data_provenance_license ON data_provenance (license_code)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS data_provenance CASCADE")
    op.execute("DROP TABLE IF EXISTS workflow_runs CASCADE")
    op.execute("DROP TABLE IF EXISTS software_environments CASCADE")
    op.execute("DROP TABLE IF EXISTS projects CASCADE")
    op.execute("DROP TABLE IF EXISTS users CASCADE")
    op.execute("DROP TABLE IF EXISTS organizations CASCADE")
    op.execute("DROP TYPE IF EXISTS run_status")

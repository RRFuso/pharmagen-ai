"""Fase 1 — modelo de dados da §9: alvos, química, evidência e curadoria.

Revision ID: 0002_fase1_modelo_de_dados
Revises: 0001_fase0_fundacao
Create Date: 2026-11-29

O DDL é **renderizado do mesmo metadata que o ORM usa**, não transcrito à mão:
transcrever dezenove tabelas convida a divergência entre modelo e esquema. Há
teste que confere que as duas descrições coincidem.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0002_fase1_modelo_de_dados"
down_revision: str | None = "0001_fase0_fundacao"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
CREATE TABLE conformational_states (
	code VARCHAR(30) NOT NULL, 
	description TEXT NOT NULL, 
	structural_criteria TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
)
        """
    )
    op.execute(
        """
CREATE TABLE protein_targets (
	uniprot_accession VARCHAR(20) NOT NULL, 
	gene_name VARCHAR(50), 
	preferred_name VARCHAR(200) NOT NULL, 
	organism VARCHAR(120) NOT NULL, 
	family VARCHAR(120), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (uniprot_accession)
)
        """
    )
    op.execute(
        """
CREATE TABLE protein_structures (
	target_id UUID NOT NULL, 
	conformational_state_id UUID, 
	data_provenance_id UUID, 
	pdb_id VARCHAR(10) NOT NULL, 
	assembly INTEGER DEFAULT '1' NOT NULL, 
	experimental_method VARCHAR(60), 
	resolution_angstrom FLOAT, 
	chains VARCHAR(120), 
	missing_residues TEXT, 
	construct_mutations TEXT, 
	bound_ligands TEXT, 
	quality_reviewed BOOLEAN DEFAULT false NOT NULL, 
	review_notes TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_structure_pdb_assembly UNIQUE (pdb_id, assembly), 
	FOREIGN KEY(target_id) REFERENCES protein_targets (id) ON DELETE CASCADE, 
	FOREIGN KEY(conformational_state_id) REFERENCES conformational_states (id) ON DELETE SET NULL, 
	FOREIGN KEY(data_provenance_id) REFERENCES data_provenance (id) ON DELETE SET NULL
)
        """
    )
    op.execute(
        """
CREATE TABLE ligands (
	parent_inchikey VARCHAR(27) NOT NULL, 
	parent_inchi TEXT NOT NULL, 
	parent_smiles TEXT NOT NULL, 
	scaffold_smiles TEXT, 
	observed_salt_forms TEXT, 
	tautomer_note TEXT, 
	stereochemistry VARCHAR(120), 
	net_charge INTEGER, 
	has_3d_coordinates BOOLEAN DEFAULT false NOT NULL, 
	data_provenance_id UUID, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (parent_inchikey), 
	FOREIGN KEY(data_provenance_id) REFERENCES data_provenance (id) ON DELETE SET NULL
)
        """
    )
    op.execute(
        """
CREATE TABLE molecular_properties (
	ligand_id UUID NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	value_numeric FLOAT, 
	value_text TEXT, 
	unit VARCHAR(30), 
	method VARCHAR(120) NOT NULL, 
	software_version VARCHAR(60), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_property_ligand_name_method UNIQUE (ligand_id, name, method), 
	FOREIGN KEY(ligand_id) REFERENCES ligands (id) ON DELETE CASCADE
)
        """
    )
    op.execute(
        """
CREATE TABLE bibliographic_references (
	doi VARCHAR(200), 
	pmid VARCHAR(20), 
	external_document_id VARCHAR(50), 
	year INTEGER, 
	data_provenance_id UUID, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (doi), 
	UNIQUE (pmid), 
	UNIQUE (external_document_id), 
	FOREIGN KEY(data_provenance_id) REFERENCES data_provenance (id) ON DELETE SET NULL
)
        """
    )
    op.execute(
        """
CREATE TABLE reference_agonists (
	target_id UUID NOT NULL, 
	ligand_id UUID NOT NULL, 
	declared_by VARCHAR(200) NOT NULL, 
	rationale TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_reference_agonist_target_ligand UNIQUE (target_id, ligand_id), 
	FOREIGN KEY(target_id) REFERENCES protein_targets (id) ON DELETE CASCADE, 
	FOREIGN KEY(ligand_id) REFERENCES ligands (id) ON DELETE RESTRICT
)
        """
    )
    op.execute(
        """
CREATE TABLE experimental_assays (
	reference_id UUID NOT NULL, 
	target_id UUID NOT NULL, 
	reference_agonist_id UUID, 
	data_provenance_id UUID, 
	external_assay_id VARCHAR(50), 
	description TEXT, 
	species VARCHAR(120), 
	expression_system VARCHAR(120), 
	assay_type VARCHAR(80), 
	expression_system_candidate VARCHAR(120), 
	expression_system_source VARCHAR(40), 
	basal_activity_candidate BOOLEAN, 
	basal_activity_source VARCHAR(40), 
	readout VARCHAR(120), 
	temperature_celsius FLOAT, 
	ph FLOAT, 
	protocol TEXT, 
	basal_activity_measurable BOOLEAN, 
	eligible_for_training BOOLEAN GENERATED ALWAYS AS (species IS NOT NULL AND btrim(species) <> '' AND expression_system IS NOT NULL AND btrim(expression_system) <> '' AND assay_type IS NOT NULL AND btrim(assay_type) <> '') STORED NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_assay_external_id UNIQUE (external_assay_id), 
	FOREIGN KEY(reference_id) REFERENCES bibliographic_references (id) ON DELETE RESTRICT, 
	FOREIGN KEY(target_id) REFERENCES protein_targets (id) ON DELETE CASCADE, 
	FOREIGN KEY(reference_agonist_id) REFERENCES reference_agonists (id) ON DELETE SET NULL, 
	FOREIGN KEY(data_provenance_id) REFERENCES data_provenance (id) ON DELETE SET NULL
)
        """
    )
    op.execute("CREATE INDEX ix_experimental_assays_external_assay_id ON experimental_assays (external_assay_id)")
    op.execute(
        """
CREATE TABLE experimental_results (
	assay_id UUID NOT NULL, 
	ligand_id UUID NOT NULL, 
	measurement_kind VARCHAR(10) NOT NULL, 
	value_original FLOAT, 
	unit_original VARCHAR(30), 
	value_normalized FLOAT, 
	unit_normalized VARCHAR(30), 
	relation VARCHAR(5), 
	replicates INTEGER, 
	quality_judgement VARCHAR(60), 
	source_comment TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_result_replicates CHECK (replicates IS NULL OR replicates > 0), 
	CONSTRAINT uq_result_natural UNIQUE (assay_id, ligand_id, measurement_kind, value_original), 
	FOREIGN KEY(assay_id) REFERENCES experimental_assays (id) ON DELETE CASCADE, 
	FOREIGN KEY(ligand_id) REFERENCES ligands (id) ON DELETE RESTRICT, 
	CONSTRAINT measurement_kind CHECK (measurement_kind IN ('Ki', 'Kd', 'IC50', 'EC50', 'Emax'))
)
        """
    )
    op.execute(
        """
CREATE TABLE curation_rules (
	code VARCHAR(60) NOT NULL, 
	version INTEGER DEFAULT '1' NOT NULL, 
	description TEXT NOT NULL, 
	document_section VARCHAR(20), 
	active BOOLEAN DEFAULT true NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_curation_rule_code_version UNIQUE (code, version)
)
        """
    )
    op.execute(
        """
CREATE TABLE normalization_records (
	result_id UUID NOT NULL, 
	reference_result_id UUID NOT NULL, 
	curation_rule_id UUID, 
	relative_emax FLOAT NOT NULL, 
	same_article BOOLEAN DEFAULT true NOT NULL, 
	same_assay BOOLEAN DEFAULT true NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_normalization_same_article CHECK (same_article), 
	CONSTRAINT ck_normalization_same_assay CHECK (same_assay), 
	CONSTRAINT ck_normalization_distinct_results CHECK (result_id <> reference_result_id), 
	CONSTRAINT uq_normalization_result UNIQUE (result_id), 
	FOREIGN KEY(result_id) REFERENCES experimental_results (id) ON DELETE CASCADE, 
	FOREIGN KEY(reference_result_id) REFERENCES experimental_results (id) ON DELETE RESTRICT, 
	FOREIGN KEY(curation_rule_id) REFERENCES curation_rules (id) ON DELETE SET NULL
)
        """
    )
    op.execute(
        """
CREATE TABLE curation_decisions (
	experimental_result_id UUID, 
	experimental_assay_id UUID, 
	curation_rule_id UUID, 
	curator_user_id UUID NOT NULL, 
	outcome VARCHAR(20) NOT NULL, 
	justification TEXT NOT NULL, 
	superseded_by_id UUID, 
	is_double_annotation BOOLEAN DEFAULT false NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_decision_justification_present CHECK (btrim(justification) <> ''), 
	CONSTRAINT ck_decision_has_subject CHECK (experimental_result_id IS NOT NULL OR experimental_assay_id IS NOT NULL), 
	FOREIGN KEY(experimental_result_id) REFERENCES experimental_results (id) ON DELETE CASCADE, 
	FOREIGN KEY(experimental_assay_id) REFERENCES experimental_assays (id) ON DELETE CASCADE, 
	FOREIGN KEY(curation_rule_id) REFERENCES curation_rules (id) ON DELETE SET NULL, 
	FOREIGN KEY(curator_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
	CONSTRAINT curation_outcome CHECK (outcome IN ('approved', 'rejected', 'inconclusive')), 
	FOREIGN KEY(superseded_by_id) REFERENCES curation_decisions (id) ON DELETE SET NULL
)
        """
    )
    op.execute(
        """
CREATE TABLE curation_conflicts (
	ligand_id UUID NOT NULL, 
	target_id UUID NOT NULL, 
	resolving_decision_id UUID, 
	divergent_classes JSONB DEFAULT '{}' NOT NULL, 
	spans_articles BOOLEAN DEFAULT false NOT NULL, 
	status VARCHAR(20) DEFAULT 'open' NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_conflict_ligand_target UNIQUE (ligand_id, target_id), 
	FOREIGN KEY(ligand_id) REFERENCES ligands (id) ON DELETE CASCADE, 
	FOREIGN KEY(target_id) REFERENCES protein_targets (id) ON DELETE CASCADE, 
	FOREIGN KEY(resolving_decision_id) REFERENCES curation_decisions (id) ON DELETE SET NULL, 
	CONSTRAINT conflict_status CHECK (status IN ('open', 'resolved', 'unresolvable'))
)
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS curation_conflicts CASCADE")
    op.execute("DROP TABLE IF EXISTS curation_decisions CASCADE")
    op.execute("DROP TABLE IF EXISTS normalization_records CASCADE")
    op.execute("DROP TABLE IF EXISTS curation_rules CASCADE")
    op.execute("DROP TABLE IF EXISTS experimental_results CASCADE")
    op.execute("DROP TABLE IF EXISTS experimental_assays CASCADE")
    op.execute("DROP TABLE IF EXISTS reference_agonists CASCADE")
    op.execute("DROP TABLE IF EXISTS bibliographic_references CASCADE")
    op.execute("DROP TABLE IF EXISTS molecular_properties CASCADE")
    op.execute("DROP TABLE IF EXISTS ligands CASCADE")
    op.execute("DROP TABLE IF EXISTS protein_structures CASCADE")
    op.execute("DROP TABLE IF EXISTS protein_targets CASCADE")
    op.execute("DROP TABLE IF EXISTS conformational_states CASCADE")

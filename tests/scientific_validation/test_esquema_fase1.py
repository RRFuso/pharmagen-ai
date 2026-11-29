"""O esquema garante regras que Python poderia contornar.

Duas regras do Documento Mestre deixam de depender de disciplina de código e
passam a ser propriedade do banco. Estes testes verificam que elas estão no
DDL, porque uma regra que vive só na intenção do autor se perde na primeira
refatoração.

Nenhum destes testes precisa de banco: o DDL é renderizado do metadata.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from backend.app import models  # noqa: F401 - registra o metadata
from backend.app.database.base import Base
from backend.app.models.evidence import (
    EXPRESSAO_ELEGIBILIDADE,
    MeasurementKind,
)

pytestmark = pytest.mark.scientific

MIGRACAO = Path("backend/alembic/versions/20261129_0002_fase1_modelo_de_dados.py")
DIALETO = postgresql.dialect()

TABELAS_FASE_1 = (
    "conformational_states",
    "protein_targets",
    "protein_structures",
    "ligands",
    "molecular_properties",
    "bibliographic_references",
    "reference_agonists",
    "experimental_assays",
    "experimental_results",
    "curation_rules",
    "normalization_records",
    "curation_decisions",
    "curation_conflicts",
)


@pytest.fixture(scope="module")
def ddl_migracao() -> str:
    return MIGRACAO.read_text(encoding="utf-8")


def _ddl_do_modelo(tabela: str) -> str:
    return str(CreateTable(Base.metadata.tables[tabela]).compile(dialect=DIALETO)).strip()


class TestMigracaoNaoDivergeDoModelo:
    """A migração afirma ser renderizada do metadata. Isto confere a afirmação."""

    @pytest.mark.parametrize("tabela", TABELAS_FASE_1)
    def test_ddl_da_tabela_esta_na_migracao(self, tabela: str, ddl_migracao: str) -> None:
        assert _ddl_do_modelo(tabela) in ddl_migracao

    def test_migracao_cobre_todas_as_tabelas_novas(self, ddl_migracao: str) -> None:
        da_fase_0 = {
            "organizations",
            "users",
            "projects",
            "software_environments",
            "workflow_runs",
            "data_provenance",
        }
        novas = set(Base.metadata.tables) - da_fase_0
        assert novas == set(TABELAS_FASE_1)
        for tabela in novas:
            assert f"CREATE TABLE {tabela}" in ddl_migracao


class TestElegibilidadeDeTreinoNoBanco:
    """§9.4 — registro sem espécie, sistema de expressão ou tipo de ensaio não treina."""

    def test_coluna_e_gerada_pelo_banco(self, ddl_migracao: str) -> None:
        assert "eligible_for_training BOOLEAN GENERATED ALWAYS AS" in ddl_migracao
        assert "STORED" in ddl_migracao

    @pytest.mark.parametrize("campo", ["species", "expression_system", "assay_type"])
    def test_os_tres_campos_obrigatorios_entram_na_expressao(self, campo: str) -> None:
        assert f"{campo} IS NOT NULL" in EXPRESSAO_ELEGIBILIDADE
        assert f"btrim({campo}) <> \'\'" in EXPRESSAO_ELEGIBILIDADE

    def test_coluna_nao_tem_setter_no_orm(self) -> None:
        """Coluna gerada: o ORM não a escreve, o banco a calcula."""
        coluna = Base.metadata.tables["experimental_assays"].c.eligible_for_training
        assert coluna.computed is not None
        assert coluna.computed.persisted is True

    def test_campo_em_branco_nao_conta_como_preenchido(self) -> None:
        """btrim na expressão: ' ' não é sistema de expressão declarado."""
        assert "btrim" in EXPRESSAO_ELEGIBILIDADE


class TestNormalizacaoDeEmaxEstrutural:
    """§5.1 item 1 — Emax relativo não existe sem a referência que o produziu."""

    def test_medida_bruta_nao_guarda_emax_relativo(self) -> None:
        """A garantia é estrutural: não há coluna onde um relativo órfão caiba."""
        colunas = set(Base.metadata.tables["experimental_results"].c.keys())
        assert "relative_emax" not in colunas
        assert "emax_relative" not in colunas

    def test_relativo_so_existe_apontando_para_a_referencia(self) -> None:
        tabela = Base.metadata.tables["normalization_records"]
        assert "relative_emax" in tabela.c
        assert tabela.c.reference_result_id.nullable is False

    @pytest.mark.parametrize(
        "restricao", ["ck_normalization_same_article", "ck_normalization_same_assay"]
    )
    def test_banco_recusa_normalizacao_entre_fontes(
        self, restricao: str, ddl_migracao: str
    ) -> None:
        """Cruzar artigo ou ensaio faz o modelo aprender o laboratório (§5.1)."""
        assert restricao in ddl_migracao

    def test_referencia_nao_pode_ser_o_proprio_registro(self, ddl_migracao: str) -> None:
        assert "ck_normalization_distinct_results" in ddl_migracao

    def test_um_registro_tem_no_maximo_uma_normalizacao(self, ddl_migracao: str) -> None:
        assert "uq_normalization_result" in ddl_migracao


class TestCuradoriaAuditavel:
    """§9.2, §11.3 — o juízo de curadoria é o ativo, e precisa ser auditável."""

    def test_justificativa_e_obrigatoria_no_banco(self, ddl_migracao: str) -> None:
        assert "ck_decision_justification_present" in ddl_migracao
        assert "btrim(justification) <> ''" in ddl_migracao

    def test_decisao_precisa_de_autor(self) -> None:
        coluna = Base.metadata.tables["curation_decisions"].c.curator_user_id
        assert coluna.nullable is False

    def test_decisao_precisa_de_sujeito(self, ddl_migracao: str) -> None:
        assert "ck_decision_has_subject" in ddl_migracao

    def test_historico_e_preservado_por_supersessao(self) -> None:
        """Mudança de regra reexecuta a curadoria sem apagar o que foi decidido."""
        assert "superseded_by_id" in Base.metadata.tables["curation_decisions"].c

    def test_dupla_anotacao_e_marcavel(self) -> None:
        """Curador único não mede reprodutibilidade do próprio juízo."""
        assert "is_double_annotation" in Base.metadata.tables["curation_decisions"].c

    def test_regras_sao_versionadas(self, ddl_migracao: str) -> None:
        assert "uq_curation_rule_code_version" in ddl_migracao

    def test_inconclusivo_e_desfecho_valido(self) -> None:
        from backend.app.models.curation import CurationOutcome

        assert CurationOutcome.INCONCLUSIVE.value == "inconclusive"


class TestAtividadeBasalEIdentidadeQuimica:
    def test_atividade_basal_distingue_nulo_de_falso(self) -> None:
        """Nulo é 'não se sabe'; falso é 'medido e ausente'. Não são o mesmo (§2.3)."""
        coluna = Base.metadata.tables["experimental_assays"].c.basal_activity_measurable
        assert coluna.nullable is True

    def test_identidade_do_ligante_e_o_inchikey_do_parente(self) -> None:
        coluna = Base.metadata.tables["ligands"].c.parent_inchikey
        assert coluna.nullable is False
        assert coluna.unique is True

    def test_esqueleto_fica_registrado_por_ligante(self) -> None:
        assert "scaffold_smiles" in Base.metadata.tables["ligands"].c

    def test_alvo_tem_uniprot_como_identidade(self) -> None:
        coluna = Base.metadata.tables["protein_targets"].c.uniprot_accession
        assert coluna.unique is True

    def test_estado_conformacional_registra_o_criterio(self) -> None:
        assert "structural_criteria" in Base.metadata.tables["conformational_states"].c

    def test_grandezas_de_medida_sao_as_da_especificacao(self) -> None:
        assert {m.value for m in MeasurementKind} == {"Ki", "Kd", "IC50", "EC50", "Emax"}

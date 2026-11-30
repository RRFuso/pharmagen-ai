"""Verificação contra PostgreSQL real.

Tudo aqui só se prova com banco: coluna gerada, CHECK, chave natural,
idempotência do upsert. Os testes sem banco conferem a regra; estes conferem
que o banco a aplica.

    DATABASE_URL=postgresql+psycopg://user@host:porta/db pytest -m requires_db

Cada teste roda numa transação revertida ao fim, então a ordem não importa e
nada fica no banco.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.chemistry import Ligand
from backend.app.models.curation import CurationConflict, CurationDecision, CurationOutcome
from backend.app.models.evidence import (
    ExperimentalAssay,
    ExperimentalResult,
    MeasurementKind,
    NormalizationRecord,
    Reference,
)
from backend.app.models.identity import Organization, User
from backend.app.models.targets import ProteinTarget
from curation.pipeline.ingestao import planejar
from curation.pipeline.persistencia import aplicar
from tests.conftest import pular_ou_falhar

pytestmark = pytest.mark.requires_db

REFERENCIA = "CHEMBL1189"
SMILES_REFERENCIA = "CC(C)NCC(O)c1ccc(O)c(O)c1"
DESCRICAO = "Agonist activity at human beta-2 adrenoceptor in HEK293 cells by cAMP assay"


@pytest.fixture(scope="module")
def engine():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pular_ou_falhar("DATABASE_URL não definida")
    motor = create_engine(url, future=True)
    try:
        with motor.connect() as conexao:
            conexao.execute(text("select 1"))
    except Exception as exc:  # noqa: BLE001 - qualquer falha de conexão serve
        # DATABASE_URL definida mas banco inacessível. Sem este tratamento o
        # erro sobe como ERROR de fixture, que não diz se o problema é o
        # ambiente ou o código.
        pular_ou_falhar(f"Banco inacessível em {url.rsplit('@', 1)[-1]}: {type(exc).__name__}")
    return motor


#: Tabelas limpas no início de cada teste, em ordem de dependência.
#: O TRUNCATE roda DENTRO da transação do teste, que é revertida ao fim — então
#: dado pré-existente volta. Sem isso, os testes só passam num banco vazio, e
#: passariam a falhar sozinhos na primeira vez que alguém rodasse a suíte
#: contra um banco com dado real.
TABELAS = (
    "curation_decisions curation_conflicts normalization_records experimental_results "
    "experimental_assays reference_agonists bibliographic_references molecular_properties "
    "ligands protein_structures protein_targets curation_rules users projects "
    "organizations data_provenance"
).split()


@pytest.fixture
def sessao(engine) -> Iterator[Session]:
    conexao = engine.connect()
    transacao = conexao.begin()
    conexao.execute(text(f"TRUNCATE {', '.join(TABELAS)} CASCADE"))
    with Session(bind=conexao, join_transaction_mode="create_savepoint") as s:
        yield s
    transacao.rollback()
    conexao.close()


@pytest.fixture
def curador(sessao: Session) -> User:
    org = Organization(name=f"org-{uuid.uuid4().hex[:8]}", slug=uuid.uuid4().hex[:8])
    sessao.add(org)
    sessao.flush()
    usuario = User(
        organization_id=org.id,
        email=f"{uuid.uuid4().hex[:8]}@exemplo.test",
        full_name="Rafael Rocco Fuso",
        role="curator",
    )
    sessao.add(usuario)
    sessao.flush()
    return usuario


def atividade(**kwargs: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "molecule_chembl_id": "CHEMBL200",
        "canonical_smiles": "CNCC(O)COc1ccccc1",
        "standard_type": "Emax",
        "standard_value": "45",
        "standard_units": "%",
        "assay_chembl_id": f"A-{uuid.uuid4().hex[:8]}",
        "assay_description": DESCRICAO,
        "assay_type": "F",
        "assay_cell_type": "HEK293",
        "target_organism": "Homo sapiens",
        "document_chembl_id": f"D-{uuid.uuid4().hex[:8]}",
        "document_year": 2015,
    }
    base.update(kwargs)
    return base


def par_harmonizavel(**kwargs: Any) -> list[dict[str, Any]]:
    """Referência e composto no mesmo artigo e mesmo ensaio."""
    comum = {
        "assay_chembl_id": f"A-{uuid.uuid4().hex[:8]}",
        "document_chembl_id": f"D-{uuid.uuid4().hex[:8]}",
    }
    comum.update(kwargs)
    return [
        atividade(
            molecule_chembl_id=REFERENCIA,
            canonical_smiles=SMILES_REFERENCIA,
            standard_value="100",
            **comum,
        ),
        atividade(**comum),
    ]


def ingerir(sessao: Session, atividades: list[dict[str, Any]], **extra: Any):
    plano = planejar(
        uniprot_accession=f"P{uuid.uuid4().hex[:5].upper()}",
        atividades=atividades,
        referencia_ids={REFERENCIA},
        **extra,
    )
    resultado = aplicar(
        plano,
        sessao,
        proveniencia={
            "source_name": "ChEMBL",
            "source_version": "35",
            "license_code": "CC-BY-SA-3.0",
            "share_alike": True,
            "commercial_use_permitted": True,
        },
        nome_do_alvo="ADRB2",
        organismo="Homo sapiens",
    )
    sessao.flush()
    return plano, resultado


# --------------------------------------------------------- coluna gerada


class TestColunaGeradaNoBancoReal:
    """§9.4 — o banco calcula a elegibilidade e recusa que a forcem."""

    def test_campos_completos_viram_elegivel(self, sessao: Session) -> None:
        _, resultado = ingerir(sessao, par_harmonizavel())
        elegiveis = sessao.execute(
            select(func.count())
            .select_from(ExperimentalAssay)
            .where(ExperimentalAssay.eligible_for_training.is_(True))
        ).scalar_one()
        assert elegiveis == 1
        assert resultado.ensaios_gravados == 1

    def test_sistema_so_heuristico_nao_vira_elegivel(self, sessao: Session) -> None:
        ingerir(sessao, par_harmonizavel(assay_cell_type=None))
        ensaio = sessao.execute(select(ExperimentalAssay)).scalar_one()
        assert ensaio.expression_system is None
        assert ensaio.expression_system_candidate == "HEK293"
        assert ensaio.eligible_for_training is False

    def test_confirmar_o_sistema_destrava_a_elegibilidade(self, sessao: Session) -> None:
        """O fluxo da Console: confirmar o campo oficial, e o banco concede."""
        ingerir(sessao, par_harmonizavel(assay_cell_type=None))
        ensaio = sessao.execute(select(ExperimentalAssay)).scalar_one()
        assert ensaio.eligible_for_training is False

        ensaio.expression_system = "HEK293"
        sessao.flush()
        sessao.refresh(ensaio)
        assert ensaio.eligible_for_training is True

    def test_valor_em_branco_nao_destrava(self, sessao: Session) -> None:
        ingerir(sessao, par_harmonizavel(assay_cell_type=None))
        ensaio = sessao.execute(select(ExperimentalAssay)).scalar_one()
        ensaio.expression_system = "   "
        sessao.flush()
        sessao.refresh(ensaio)
        assert ensaio.eligible_for_training is False

    def test_banco_recusa_forcar_a_coluna(self, sessao: Session) -> None:
        ingerir(sessao, par_harmonizavel(assay_cell_type=None))
        with pytest.raises(Exception, match="generated column|can only be updated"):
            sessao.execute(
                text("update experimental_assays set eligible_for_training = true")
            )


# ------------------------------------------------- normalização estrutural


class TestNormalizacaoNoBancoReal:
    """§5.1 item 1 — os CHECKs recusam de fato."""

    def _duas_medidas(self, sessao: Session) -> tuple[ExperimentalResult, ExperimentalResult]:
        ingerir(sessao, par_harmonizavel())
        medidas = (
            sessao.execute(select(ExperimentalResult).order_by(ExperimentalResult.value_original))
            .scalars()
            .all()
        )
        assert len(medidas) == 2
        return medidas[0], medidas[1]

    def test_normalizacao_valida_e_gravada(self, sessao: Session) -> None:
        _, resultado = ingerir(sessao, par_harmonizavel())
        assert resultado.normalizacoes_gravadas == 1
        assert resultado.normalizacoes_nao_resolvidas == 0

        norma = sessao.execute(select(NormalizationRecord)).scalar_one()
        assert norma.relative_emax == pytest.approx(0.45)
        assert norma.result_id != norma.reference_result_id

    @pytest.mark.parametrize(
        ("campo", "restricao"),
        [("same_article", "ck_normalization_same_article"), ("same_assay", "ck_normalization_same_assay")],
    )
    def test_banco_recusa_normalizacao_entre_fontes(
        self, sessao: Session, campo: str, restricao: str
    ) -> None:
        medida, referencia = self._duas_medidas(sessao)
        sessao.execute(text("delete from normalization_records"))
        with pytest.raises(IntegrityError, match=restricao):
            sessao.add(
                NormalizationRecord(
                    result_id=medida.id,
                    reference_result_id=referencia.id,
                    relative_emax=0.5,
                    **{campo: False},
                )
            )
            sessao.flush()

    def test_banco_recusa_referencia_igual_ao_registro(self, sessao: Session) -> None:
        medida, _ = self._duas_medidas(sessao)
        sessao.execute(text("delete from normalization_records"))
        with pytest.raises(IntegrityError, match="ck_normalization_distinct_results"):
            sessao.add(
                NormalizationRecord(
                    result_id=medida.id, reference_result_id=medida.id, relative_emax=1.0
                )
            )
            sessao.flush()

    def test_banco_recusa_duas_normalizacoes_para_a_mesma_medida(
        self, sessao: Session
    ) -> None:
        medida, referencia = self._duas_medidas(sessao)
        with pytest.raises(IntegrityError, match="uq_normalization_result"):
            sessao.add(
                NormalizationRecord(
                    result_id=medida.id, reference_result_id=referencia.id, relative_emax=0.9
                )
            )
            sessao.flush()

    def test_medida_bruta_nao_tem_coluna_de_relativo(self, sessao: Session) -> None:
        colunas = sessao.execute(
            text(
                "select column_name from information_schema.columns "
                "where table_name = 'experimental_results'"
            )
        ).scalars().all()
        assert not [c for c in colunas if "relative" in c or "relativo" in c]


# --------------------------------------------------------------- curadoria


class TestCuradoriaNoBancoReal:
    def test_justificativa_em_branco_e_recusada(
        self, sessao: Session, curador: User
    ) -> None:
        ingerir(sessao, par_harmonizavel(assay_cell_type=None))
        ensaio = sessao.execute(select(ExperimentalAssay)).scalar_one()
        with pytest.raises(IntegrityError, match="ck_decision_justification_present"):
            sessao.add(
                CurationDecision(
                    experimental_assay_id=ensaio.id,
                    curator_user_id=curador.id,
                    outcome=CurationOutcome.APPROVED,
                    justification="   ",
                )
            )
            sessao.flush()

    def test_decisao_sem_sujeito_e_recusada(self, sessao: Session, curador: User) -> None:
        with pytest.raises(IntegrityError, match="ck_decision_has_subject"):
            sessao.add(
                CurationDecision(
                    curator_user_id=curador.id,
                    outcome=CurationOutcome.APPROVED,
                    justification="justificativa suficientemente longa para o CHECK",
                )
            )
            sessao.flush()

    def test_decisao_valida_e_gravada_com_autoria(
        self, sessao: Session, curador: User
    ) -> None:
        ingerir(sessao, par_harmonizavel(assay_cell_type=None))
        ensaio = sessao.execute(select(ExperimentalAssay)).scalar_one()
        decisao = CurationDecision(
            experimental_assay_id=ensaio.id,
            curator_user_id=curador.id,
            outcome=CurationOutcome.APPROVED,
            justification="Metodos do artigo confirmam HEK293 estavelmente transfectada.",
            is_double_annotation=True,
        )
        sessao.add(decisao)
        sessao.flush()
        assert decisao.id is not None
        assert decisao.created_at is not None
        assert decisao.is_double_annotation is True


# ------------------------------------------------- idempotência e conflito


class TestIdempotenciaDaIngestao:
    def test_reingerir_nao_duplica(self, sessao: Session) -> None:
        atividades = par_harmonizavel()
        plano = planejar(
            uniprot_accession="P07550", atividades=atividades, referencia_ids={REFERENCIA}
        )
        prov = {"source_name": "ChEMBL", "license_code": "CC-BY-SA-3.0"}

        primeiro = aplicar(plano, sessao, proveniencia=prov)
        segundo = aplicar(plano, sessao, proveniencia=prov)
        sessao.flush()

        assert primeiro.ligantes_gravados == 2
        assert segundo.ligantes_gravados == 0, "segunda passada não deve inserir ligante"
        assert sessao.execute(select(func.count()).select_from(Ligand)).scalar_one() == 2
        assert (
            sessao.execute(select(func.count()).select_from(ExperimentalResult)).scalar_one() == 2
        )
        assert sessao.execute(select(func.count()).select_from(Reference)).scalar_one() == 1
        assert sessao.execute(select(func.count()).select_from(ProteinTarget)).scalar_one() == 1

    def test_sal_e_base_colapsam_num_ligante(self, sessao: Session) -> None:
        comum = {"assay_chembl_id": "A-SAL", "document_chembl_id": "D-SAL"}
        ingerir(
            sessao,
            [
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    canonical_smiles=SMILES_REFERENCIA,
                    standard_value="100",
                    **comum,
                ),
                atividade(
                    molecule_chembl_id="M-SAL",
                    canonical_smiles=SMILES_REFERENCIA + ".Cl",
                    standard_value="90",
                    **comum,
                ),
            ],
        )
        assert sessao.execute(select(func.count()).select_from(Ligand)).scalar_one() == 1

    def test_conflito_entre_artigos_fica_aberto_na_fila(self, sessao: Session) -> None:
        composto = "CNCC(O)COc1ccccc1"
        atividades: list[dict[str, Any]] = []
        for i, valor in enumerate(("95", "45")):
            comum = {"assay_chembl_id": f"A{i}", "document_chembl_id": f"D{i}"}
            atividades += [
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    canonical_smiles=SMILES_REFERENCIA,
                    standard_value="100",
                    **comum,
                ),
                atividade(canonical_smiles=composto, standard_value=valor, **comum),
            ]
        _, resultado = ingerir(sessao, atividades)

        assert resultado.conflitos_abertos == 1
        conflito = sessao.execute(select(CurationConflict)).scalar_one()
        assert conflito.spans_articles is True
        assert set(conflito.divergent_classes) == {"full_agonist", "partial_agonist"}


class TestDefaultsNoBanco:
    """Default só em Python não protege SQL cru nem operação em lote."""

    def test_insert_cru_sem_booleanos_funciona(self, sessao: Session) -> None:
        sessao.execute(
            text(
                "insert into ligands (parent_inchikey, parent_inchi, parent_smiles) "
                "values ('TESTEKEY-UHFFFAOYSA-N', 'InChI=1S/x', 'CCO')"
            )
        )
        sessao.flush()
        ligante = sessao.execute(select(Ligand)).scalar_one()
        assert ligante.id is not None, "chave primária precisa de default no banco"
        assert ligante.has_3d_coordinates is False

    def test_insert_cru_de_decisao_usa_defaults(
        self, sessao: Session, curador: User
    ) -> None:
        ingerir(sessao, par_harmonizavel(assay_cell_type=None))
        ensaio = sessao.execute(select(ExperimentalAssay)).scalar_one()
        sessao.execute(
            text(
                "insert into curation_decisions "
                "(experimental_assay_id, curator_user_id, outcome, justification) "
                "values (:a, :u, 'approved', 'justificativa longa o suficiente aqui')"
            ),
            {"a": ensaio.id, "u": curador.id},
        )
        sessao.flush()
        decisao = sessao.execute(select(CurationDecision)).scalar_one()
        assert decisao.is_double_annotation is False


class TestMedidasEGrandezas:
    def test_grandeza_e_persistida_como_declarada(self, sessao: Session) -> None:
        ingerir(sessao, par_harmonizavel())
        grandezas = sessao.execute(
            select(ExperimentalResult.measurement_kind).distinct()
        ).scalars().all()
        assert set(grandezas) == {MeasurementKind.EMAX}

    def test_chave_natural_impede_medida_duplicada(self, sessao: Session) -> None:
        ingerir(sessao, par_harmonizavel())
        medida = sessao.execute(select(ExperimentalResult).limit(1)).scalar_one()
        with pytest.raises(IntegrityError, match="uq_result_natural"):
            sessao.add(
                ExperimentalResult(
                    assay_id=medida.assay_id,
                    ligand_id=medida.ligand_id,
                    measurement_kind=medida.measurement_kind,
                    value_original=medida.value_original,
                )
            )
            sessao.flush()

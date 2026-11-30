"""Endpoints da Curation Console contra PostgreSQL real.

As consultas destes endpoints — os joins, a subquery de contagem de medidas, o
filtro na coluna gerada — não se provam sem banco. A lógica deles já tem 31
testes sem banco; aqui o que se verifica é o SQL.

    DATABASE_URL=postgresql+psycopg://... pytest -m requires_db
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from backend.app.database.session import get_db
from backend.app.main import app
from backend.app.models.identity import Organization, User
from curation.pipeline.ingestao import planejar
from curation.pipeline.persistencia import aplicar
from tests.conftest import pular_ou_falhar

pytestmark = pytest.mark.requires_db

REFERENCIA = "CHEMBL1189"
SMILES_REFERENCIA = "CC(C)NCC(O)c1ccc(O)c(O)c1"
DESCRICAO = "Agonist activity at human beta-2 adrenoceptor in HEK293 cells by cAMP assay"

TABELAS = (
    "curation_decisions curation_conflicts normalization_records experimental_results "
    "experimental_assays reference_agonists bibliographic_references molecular_properties "
    "ligands protein_structures protein_targets curation_rules users projects "
    "organizations data_provenance"
).split()


@pytest.fixture(scope="module")
def motor():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pular_ou_falhar("DATABASE_URL não definida")
    motor = create_engine(url, future=True)
    try:
        with motor.connect() as conexao:
            conexao.execute(text("select 1"))
    except Exception as exc:  # noqa: BLE001
        pular_ou_falhar(f"Banco inacessível em {url.rsplit('@', 1)[-1]}: {type(exc).__name__}")
    return motor


@pytest.fixture
def conexao_isolada(motor) -> Iterator[Any]:
    """Conexão única, em transação revertida ao fim.

    Todo o teste — o semeador e os endpoints — compartilha esta conexão, e o
    rollback final desfaz tudo. A versão anterior usava TRUNCATE commitado, que
    passava nos testes e **apagava dado real** de quem rodasse a suíte contra um
    banco em uso. Teste de integração não pode destruir o que verifica.
    """
    conexao = motor.connect()
    transacao = conexao.begin()
    conexao.execute(text(f"TRUNCATE {', '.join(TABELAS)} CASCADE"))
    yield conexao
    transacao.rollback()
    conexao.close()


@pytest.fixture
def cliente(conexao_isolada) -> Iterator[TestClient]:
    """Cliente com a sessão presa à transação do teste."""
    Fabrica = sessionmaker(
        bind=conexao_isolada,
        autocommit=False,
        autoflush=False,
        future=True,
        join_transaction_mode="create_savepoint",
    )

    def sobrepor() -> Iterator[Session]:
        sessao = Fabrica()
        try:
            yield sessao
        finally:
            sessao.close()

    app.dependency_overrides[get_db] = sobrepor
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def atividade(**kwargs: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "molecule_chembl_id": "CHEMBL200",
        "canonical_smiles": "CNCC(O)COc1ccccc1",
        "standard_type": "Emax",
        "standard_value": "45",
        "standard_units": "%",
        "assay_chembl_id": "A1",
        "assay_description": DESCRICAO,
        "assay_type": "F",
        "assay_cell_type": "HEK293",
        "target_organism": "Homo sapiens",
        "document_chembl_id": "D1",
        "document_year": 2015,
    }
    base.update(kwargs)
    return base


def par(**kwargs: Any) -> list[dict[str, Any]]:
    return [
        atividade(
            molecule_chembl_id=REFERENCIA,
            canonical_smiles=SMILES_REFERENCIA,
            standard_value="100",
            **kwargs,
        ),
        atividade(**kwargs),
    ]


def semear(conexao, atividades: list[dict[str, Any]], *, com_curador: bool = True) -> None:
    """Semeia pela MESMA conexão do teste, para que o rollback alcance tudo."""
    Fabrica = sessionmaker(
        bind=conexao, future=True, join_transaction_mode="create_savepoint"
    )
    with Fabrica() as sessao:
        if com_curador and sessao.execute(select(User).limit(1)).scalar_one_or_none() is None:
            sufixo = uuid.uuid4().hex[:6]
            org = Organization(name=f"UNIFAMMA-{sufixo}", slug=f"u{sufixo}")
            sessao.add(org)
            sessao.flush()
            sessao.add(
                User(
                    organization_id=org.id,
                    email=f"rafael-{sufixo}@exemplo.test",
                    full_name="Rafael Rocco Fuso",
                    role="curator",
                )
            )
        plano = planejar(
            uniprot_accession="P07550", atividades=atividades, referencia_ids={REFERENCIA}
        )
        aplicar(
            plano,
            sessao,
            proveniencia={"source_name": "ChEMBL", "license_code": "CC-BY-SA-3.0"},
            nome_do_alvo="ADRB2",
            organismo="Homo sapiens",
        )
        # commit em modo create_savepoint LIBERA o savepoint para a transação
        # externa; não escreve no banco. close() sem commit reverteria o
        # savepoint e descartaria tudo que foi semeado.
        sessao.commit()


class TestProgresso:
    def test_base_vazia_e_declarada_vazia(self, cliente: TestClient) -> None:
        corpo = cliente.get("/api/v1/curation/progress").json()
        assert corpo["base_vazia"] is True
        assert corpo["ensaios_total"] == 0

    def test_base_com_dado_reporta_as_camadas(self, cliente: TestClient, conexao_isolada) -> None:
        semear(conexao_isolada, par(assay_chembl_id="A_OK"))
        semear(conexao_isolada, par(assay_chembl_id="A_PEND", assay_cell_type=None))

        corpo = cliente.get("/api/v1/curation/progress").json()
        assert corpo["base_vazia"] is False
        assert corpo["ensaios_total"] == 2
        assert corpo["ensaios_elegiveis"] == 1
        assert corpo["ensaios_pendentes"] == 1
        assert corpo["ensaios_inelegiveis"] == 0
        assert corpo["ligantes"] == 2
        assert corpo["medidas"] == 4
        assert corpo["normalizacoes"] == 2


class TestFila:
    def test_fila_vazia_quando_tudo_elegivel(self, cliente: TestClient, conexao_isolada) -> None:
        semear(conexao_isolada, par())
        assert cliente.get("/api/v1/curation/queue").json() == []

    def test_pendente_aparece_com_candidato_e_origem(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
        semear(conexao_isolada, par(assay_cell_type=None))
        fila = cliente.get("/api/v1/curation/queue").json()

        assert len(fila) == 1
        item = fila[0]
        assert item["tipo"] == "sistema_de_expressao"
        assert item["expression_system_candidate"] == "HEK293"
        assert item["expression_system_source"] == "heuristic_description"
        assert item["eligible_for_training"] is False
        assert item["campos_ausentes"] == ["expression_system"]
        assert item["medidas"] == 2
        assert item["reference_external_id"] == "D1"


class TestDecisao:
    def _item(self, cliente: TestClient) -> dict[str, Any]:
        fila = cliente.get("/api/v1/curation/queue").json()
        assert fila, "fila vazia: o teste precisa de um pendente"
        return fila[0]

    def test_confirmar_destrava_elegibilidade_lida_do_banco(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
        semear(conexao_isolada, par(assay_cell_type=None))
        item = self._item(cliente)

        resposta = cliente.post(
            f"/api/v1/curation/assays/{item['assay_id']}/decisions",
            json={
                "acao": "confirmar",
                "justificativa": "Metodos do artigo confirmam HEK293 estavelmente transfectada.",
                "valor_confirmado": "HEK293",
            },
        )
        assert resposta.status_code == 201, resposta.text
        corpo = resposta.json()
        assert corpo["eligible_for_training"] is True

        assert cliente.get("/api/v1/curation/queue").json() == []
        progresso = cliente.get("/api/v1/curation/progress").json()
        assert progresso["ensaios_elegiveis"] == 1
        assert progresso["decisoes_registradas"] == 1

    def test_justificativa_curta_e_recusada_pela_api(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
        semear(conexao_isolada, par(assay_cell_type=None))
        item = self._item(cliente)
        resposta = cliente.post(
            f"/api/v1/curation/assays/{item['assay_id']}/decisions",
            json={"acao": "confirmar", "justificativa": "ok", "valor_confirmado": "HEK293"},
        )
        assert resposta.status_code == 422

    def test_confirmar_sem_valor_e_recusado(self, cliente: TestClient, conexao_isolada) -> None:
        semear(conexao_isolada, par(assay_cell_type=None))
        item = self._item(cliente)
        resposta = cliente.post(
            f"/api/v1/curation/assays/{item['assay_id']}/decisions",
            json={
                "acao": "confirmar",
                "justificativa": "Justificativa longa o suficiente para passar.",
                "valor_confirmado": "   ",
            },
        )
        assert resposta.status_code == 422
        assert "valor que passa a ser oficial" in resposta.text

    def test_rejeitar_nao_destrava_elegibilidade(self, cliente: TestClient, conexao_isolada) -> None:
        semear(conexao_isolada, par(assay_cell_type=None))
        item = self._item(cliente)
        resposta = cliente.post(
            f"/api/v1/curation/assays/{item['assay_id']}/decisions",
            json={
                "acao": "rejeitar",
                "justificativa": "O artigo nao identifica o sistema de expressao usado.",
            },
        )
        assert resposta.status_code == 201
        assert resposta.json()["eligible_for_training"] is False
        assert len(cliente.get("/api/v1/curation/queue").json()) == 1

    def test_dupla_anotacao_entra_no_progresso(self, cliente: TestClient, conexao_isolada) -> None:
        semear(conexao_isolada, par(assay_cell_type=None))
        item = self._item(cliente)
        cliente.post(
            f"/api/v1/curation/assays/{item['assay_id']}/decisions",
            json={
                "acao": "inconclusivo",
                "justificativa": "Descricao ambigua entre HEK293 e CHO; precisa de terceiro.",
                "dupla_anotacao": True,
            },
        )
        progresso = cliente.get("/api/v1/curation/progress").json()
        assert progresso["decisoes_com_dupla_anotacao"] == 1

    def test_sem_curador_cadastrado_a_decisao_e_barrada(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
        """Decisão sem autoria não é auditável (§9.2)."""
        semear(conexao_isolada, par(assay_cell_type=None), com_curador=False)
        item = self._item(cliente)
        resposta = cliente.post(
            f"/api/v1/curation/assays/{item['assay_id']}/decisions",
            json={
                "acao": "rejeitar",
                "justificativa": "Justificativa longa o suficiente para passar.",
            },
        )
        assert resposta.status_code == 409
        assert "autoria" in resposta.text

    def test_ensaio_inexistente_da_404(self, cliente: TestClient) -> None:
        resposta = cliente.post(
            f"/api/v1/curation/assays/{uuid.uuid4()}/decisions",
            json={
                "acao": "rejeitar",
                "justificativa": "Justificativa longa o suficiente para passar.",
            },
        )
        assert resposta.status_code == 404


class TestConflitos:
    def test_conflito_entre_artigos_aparece_na_api(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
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
        semear(conexao_isolada, atividades)

        conflitos = cliente.get("/api/v1/curation/conflicts").json()
        assert len(conflitos) == 1
        assert conflitos[0]["spans_articles"] is True
        assert conflitos[0]["uniprot_accession"] == "P07550"
        assert set(conflitos[0]["divergent_classes"]) == {"full_agonist", "partial_agonist"}

    def test_sem_conflito_a_lista_e_vazia(self, cliente: TestClient, conexao_isolada) -> None:
        semear(conexao_isolada, par())
        assert cliente.get("/api/v1/curation/conflicts").json() == []


class TestReadiness:
    def test_readiness_reporta_banco_ok(self, cliente: TestClient) -> None:
        corpo = cliente.get("/api/v1/health/ready").json()
        assert corpo["checks"]["database"] == "ok"


class TestConcordanciaEndpoint:
    """A lacuna do curador único tem de ser visível enquanto existir."""

    def _decidir(self, cliente, assay_id, **extra):
        corpo = {
            "acao": "confirmar",
            "justificativa": "Secao de metodos confirma a linhagem usada no ensaio.",
            "valor_confirmado": "HEK293",
        }
        corpo.update(extra)
        return cliente.post(f"/api/v1/curation/assays/{assay_id}/decisions", json=corpo)

    def test_sem_decisao_o_kappa_e_indefinido_nao_zero(self, cliente: TestClient) -> None:
        corpo = cliente.get("/api/v1/curation/agreement").json()
        assert corpo["kappa"] is None
        assert corpo["motivo_indefinido"] == "anotadores_sem_item_em_comum"
        assert corpo["decisoes_totais"] == 0

    def test_curador_unico_nao_produz_kappa(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
        semear(conexao_isolada, par(assay_cell_type=None))
        item = cliente.get("/api/v1/curation/queue").json()[0]
        assert self._decidir(cliente, item["assay_id"]).status_code == 201

        corpo = cliente.get("/api/v1/curation/agreement").json()
        assert corpo["decisoes_totais"] == 1
        assert corpo["decisoes_marcadas_como_independentes"] == 0
        assert corpo["kappa"] is None, "uma decisão de um curador não é concordância"

    def test_anotacao_independente_do_mesmo_curador_nao_pareia(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
        """Concordância consigo mesmo não é concordância entre anotadores."""
        semear(conexao_isolada, par(assay_cell_type=None))
        item = cliente.get("/api/v1/curation/queue").json()[0]
        self._decidir(cliente, item["assay_id"])

        corpo = cliente.get("/api/v1/curation/agreement").json()
        assert corpo["itens_pareados"] == 0


class TestRegrasEndpoint:
    def test_regras_semeadas_aparecem_com_versao(
        self, cliente: TestClient, conexao_isolada
    ) -> None:
        from sqlalchemy.orm import sessionmaker

        from backend.app.models.curation import CurationRule
        from curation.rules.base import REGRAS

        Fabrica = sessionmaker(
            bind=conexao_isolada, future=True, join_transaction_mode="create_savepoint"
        )
        with Fabrica() as s:
            for regra in REGRAS:
                s.add(
                    CurationRule(
                        code=regra.code,
                        version=regra.version,
                        description=regra.description,
                        document_section=regra.document_section,
                    )
                )
            s.commit()

        corpo = cliente.get("/api/v1/curation/rules").json()
        assert len(corpo) == len(REGRAS)
        assert all(r["version"] == 1 for r in corpo)

        automatizadas = [r for r in corpo if r["automatizada"]]
        julgamento = [r for r in corpo if not r["automatizada"]]
        assert len(automatizadas) == 6
        assert len(julgamento) == 2, "regras de julgamento são declaradas, não fingidas"

    def test_catalogo_aponta_secao_do_documento(self, cliente: TestClient) -> None:
        from curation.rules.base import REGRAS

        assert all(r.document_section for r in REGRAS)
        assert {r.document_section for r in REGRAS} >= {"5.1", "9.4", "2.3", "11.3", "9.3"}

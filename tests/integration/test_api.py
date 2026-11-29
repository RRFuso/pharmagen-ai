"""Integração da API.

Não exige banco: liveness e capacidades respondem sem dependência externa. O
readiness, que depende de Postgres e Redis, é testado em ambiente com serviços
(marcador `requires_db`).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_raiz_declara_fase_e_versao(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "PHARMAGEN AI"
    assert "Fase 0" in body["phase"]


def test_liveness_responde_sem_dependencia(client: TestClient) -> None:
    r = client.get("/api/v1/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "checks": {"process": "ok"}}


def test_capacidades_declaram_o_que_nao_esta_implementado(client: TestClient) -> None:
    r = client.get("/api/v1/meta/capabilities")
    assert r.status_code == 200
    body = r.json()

    assert body["intended_use"] == "research_only"
    assert body["document_version"] == "2.0"
    assert body["implemented"]
    assert body["not_implemented"], "a lista de exclusões é parte da especificação"

    texto = " ".join(body["not_implemented"]).lower()
    for ausente in ("t1", "docking", "curation console", "geração de novo"):
        assert ausente in texto


def test_disclaimers_negam_comprovacao_e_uso_clinico(client: TestClient) -> None:
    body = client.get("/api/v1/meta/capabilities").json()
    texto = " ".join(body["disclaimers"]).lower()
    assert "não é evidência" in texto
    assert "decisão clínica" in texto
    assert "mock" in texto


@pytest.mark.requires_db
def test_readiness_verifica_dependencias(client: TestClient) -> None:
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 200
    assert r.json()["checks"]["database"] == "ok"

"""Configuração e finalidade declarada."""

from __future__ import annotations

from backend.app.core.config import FORBIDDEN_RESULT_LABELS, Settings


def test_url_montada_a_partir_das_partes_quando_database_url_ausente() -> None:
    s = Settings(
        postgres_user="u",
        postgres_password="p",
        postgres_host="h",
        postgres_port=5433,
        postgres_db="d",
        database_url=None,
    )
    assert s.sqlalchemy_url == "postgresql+psycopg://u:p@h:5433/d"


def test_database_url_explicita_tem_precedencia() -> None:
    s = Settings(database_url="postgresql+psycopg://a:b@c:1/d")
    assert s.sqlalchemy_url == "postgresql+psycopg://a:b@c:1/d"


def test_finalidade_padrao_e_apenas_pesquisa() -> None:
    assert Settings().is_research_only


def test_finalidade_diferente_e_detectada() -> None:
    assert not Settings(pharmagen_intended_use="clinical_decision_support").is_research_only


def test_rotulos_proibidos_cobrem_portugues_e_ingles() -> None:
    for termo in ("validado", "validated", "eficaz", "seguro", "comprovado", "proven"):
        assert termo in FORBIDDEN_RESULT_LABELS

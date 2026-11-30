"""Guarda contra rodar os testes de integração num banco em uso.

Os testes `requires_db` limpam tabelas para isolar cada caso. A limpeza é
transacional e revertida ao fim, mas um erro de fixture, um `commit` esquecido
ou um `TRUNCATE` fora da transação transformam a suíte num apagador de base
curada — e isso aconteceu uma vez durante o desenvolvimento.

A proteção não é confiança no cuidado: é o banco de teste ser outro. O nome do
banco precisa conter 'test', ou a execução precisa ser liberada explicitamente
por quem sabe o que está fazendo.
"""

from __future__ import annotations

import os

import pytest

VARIAVEL_DE_LIBERACAO = "PHARMAGEN_PERMITIR_BANCO_NAO_TESTE"


def _nome_do_banco(url: str) -> str:
    return url.rsplit("/", 1)[-1].split("?")[0]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        if os.environ.get("PHARMAGEN_EXIGIR_INTEGRACAO") == "1":
            raise pytest.UsageError(
                "PHARMAGEN_EXIGIR_INTEGRACAO=1 mas DATABASE_URL não está definida. "
                "As fixtures de integração leem DATABASE_URL, não as variáveis "
                "POSTGRES_*: sem ela, a suíte passaria verde tendo pulado tudo."
            )
        return

    nome = _nome_do_banco(url)
    if "test" in nome.lower() or os.environ.get(VARIAVEL_DE_LIBERACAO) == "1":
        return

    motivo = (
        f"Banco '{nome}' não parece ser de teste. Os testes de integração limpam "
        "tabelas para isolar cada caso e não devem apontar para um banco em uso.\n"
        f"Use um banco cujo nome contenha 'test', ou defina "
        f"{VARIAVEL_DE_LIBERACAO}=1 se a perda de dado for aceitável."
    )

    # Onde a integração é obrigatória, apontar para o banco errado é erro de
    # configuração, não motivo para pular: pular aqui seria verde por omissão.
    if os.environ.get("PHARMAGEN_EXIGIR_INTEGRACAO") == "1":
        raise pytest.UsageError(motivo)

    marca = pytest.mark.skip(reason=motivo)
    for item in items:
        if "requires_db" in item.keywords:
            item.add_marker(marca)

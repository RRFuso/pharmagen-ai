"""Resiliência do cliente ChEMBL, sem rede.

A documentação do ChEMBL descreve o recurso `activity` sem listar seus campos,
então a presença de `assay_cell_type` não é confirmável de antemão. Se a API
recusar a requisição por causa dele, a coleta precisa degradar e registrar a
degradação — não falhar na primeira chamada e deixar o inventário sem resposta.
"""

from __future__ import annotations

import httpx
import pytest

from curation.pipeline.chembl_client import CAMPOS_ATIVIDADE, CAMPOS_INCERTOS, ChemblClient


@pytest.fixture
def cliente(tmp_path) -> ChemblClient:
    return ChemblClient(cache_dir=tmp_path / "cache", pausa_entre_paginas=0)


def _resposta(status: int, corpo: dict) -> httpx.Response:
    return httpx.Response(status, json=corpo, request=httpx.Request("GET", "http://x"))


class TestDegradacaoPorCampoIncerto:
    def test_descarta_campo_recusado_e_segue(self, cliente, monkeypatch) -> None:
        chamadas: list[list[str]] = []

        def falso_get(rota: str, params: dict):
            campos = params["only"].split(",")
            chamadas.append(campos)
            if "assay_cell_type" in campos:
                raise httpx.HTTPStatusError(
                    "400", request=httpx.Request("GET", "http://x"),
                    response=_resposta(400, {"error": "unknown field"}),
                )
            return {"activities": [{"molecule_chembl_id": "M1"}], "page_meta": {"total_count": 1}}

        monkeypatch.setattr(cliente, "_get", falso_get)
        registros = cliente.atividades("CHEMBL210")

        assert len(registros) == 1
        assert len(chamadas) == 2, "deve tentar uma vez com o campo e uma sem"
        assert "assay_cell_type" in chamadas[0]
        assert "assay_cell_type" not in chamadas[1]

    def test_degradacao_fica_registrada_nao_silenciada(self, cliente, monkeypatch) -> None:
        def falso_get(rota: str, params: dict):
            if "assay_cell_type" in params["only"]:
                raise httpx.HTTPStatusError(
                    "400", request=httpx.Request("GET", "http://x"),
                    response=_resposta(400, {}),
                )
            return {"activities": [], "page_meta": {"total_count": 0}}

        monkeypatch.setattr(cliente, "_get", falso_get)
        cliente.atividades("CHEMBL210")
        assert cliente.campos_descartados == ("assay_cell_type",)

    def test_erro_de_servidor_nao_e_degradado(self, cliente, monkeypatch) -> None:
        """500 é indisponibilidade, não campo errado: o erro tem de subir."""
        def falso_get(rota: str, params: dict):
            raise httpx.HTTPStatusError(
                "503", request=httpx.Request("GET", "http://x"), response=_resposta(503, {})
            )

        monkeypatch.setattr(cliente, "_get", falso_get)
        with pytest.raises(httpx.HTTPStatusError):
            cliente.atividades("CHEMBL210")

    def test_erro_sem_campo_incerto_envolvido_sobe(self, cliente, monkeypatch) -> None:
        """Se já não há campo incerto a remover, não há degradação possível."""
        def falso_get(rota: str, params: dict):
            raise httpx.HTTPStatusError(
                "400", request=httpx.Request("GET", "http://x"), response=_resposta(400, {})
            )

        monkeypatch.setattr(cliente, "_get", falso_get)
        cliente._campos_descartados.update(CAMPOS_INCERTOS)
        with pytest.raises(httpx.HTTPStatusError):
            cliente.atividades("CHEMBL210")

    def test_campos_incertos_sao_minoria_declarada(self) -> None:
        assert set(CAMPOS_ATIVIDADE) >= CAMPOS_INCERTOS
        assert len(CAMPOS_INCERTOS) < len(CAMPOS_ATIVIDADE) / 2

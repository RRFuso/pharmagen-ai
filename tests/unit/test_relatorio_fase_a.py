"""Renderização do relatório da Fase A."""

from __future__ import annotations

import pytest

from curation.pipeline.inventario import inventariar_alvo, montar_resultado
from curation.pipeline.limiares import carregar_limiares
from curation.pipeline.relatorio import renderizar_markdown

REFERENCIA = "CHEMBL1189"


@pytest.fixture
def limiares(tmp_path):
    caminho = tmp_path / "limiares.toml"
    caminho.write_text(
        """
[gate]
minimo_classe_minoritaria = 15
minimo_total_por_alvo = 50
minimo_artigos_distintos = 5
minimo_esqueletos_classe_minoritaria = 5
maxima_fracao_por_esqueleto = 0.2

[registro]
fixado_em = "2026-11-29"
fixado_por = "Rafael Rocco Fuso"
justificativa = "numero minimo para scaffold split com classe minoritaria presente no teste"

[alvos]
primario = "P07550"
secundario = "P08588"

[harmonizacao]
agonista_referencia = "isoprenaline"
agonista_referencia_sinonimos = ["isoproterenol"]
""",
        encoding="utf-8",
    )
    return carregar_limiares(caminho)


@pytest.fixture
def resultado(limiares):
    registros = [
        {
            "molecule_chembl_id": REFERENCIA,
            "canonical_smiles": "CC(C)NCC(O)c1ccc(O)c(O)c1",
            "standard_type": "Emax",
            "standard_value": "100",
            "standard_units": "%",
            "assay_chembl_id": "CHEMBL_A1",
            "assay_description": "Agonist activity at human beta-2 adrenoceptor in HEK293 by cAMP",
            "assay_type": "F",
            "assay_cell_type": "HEK293",
            "target_organism": "Homo sapiens",
            "document_chembl_id": "CHEMBL_DOC1",
            "document_year": 2015,
        },
        {
            "molecule_chembl_id": "CHEMBL200",
            "canonical_smiles": "CNCC(O)COc1ccccc1",
            "standard_type": "Emax",
            "standard_value": "95",
            "standard_units": "%",
            "assay_chembl_id": "CHEMBL_A1",
            "assay_description": "Agonist activity at human beta-2 adrenoceptor in HEK293 by cAMP",
            "assay_type": "F",
            "assay_cell_type": "HEK293",
            "target_organism": "Homo sapiens",
            "document_chembl_id": "CHEMBL_DOC1",
            "document_year": 2015,
        },
    ]
    alvo = inventariar_alvo(
        uniprot="P07550",
        target_chembl_ids=["CHEMBL210"],
        atividades=registros,
        referencia_ids={REFERENCIA},
    )
    return montar_resultado(
        alvos=[alvo],
        limiares=limiares,
        proveniencia={
            "source_name": "ChEMBL",
            "source_version": "35",
            "retrieved_at": "2026-11-29T19:00:00+00:00",
            "license_code": "CC-BY-SA-3.0",
            "share_alike": True,
            "commercial_use_permitted": True,
            "license_url": "https://example.invalid/licenca",
            "consultas": ["https://example.invalid/q1"],
            "referencia_resolvida": [REFERENCIA],
        },
    )


def test_relatorio_declara_o_veredito_e_os_limiares(resultado) -> None:
    texto = renderizar_markdown(resultado)
    assert "Veredito do gate" in texto
    assert "Limiares — registrados antes da contagem" in texto
    assert "Rafael Rocco Fuso" in texto


def test_relatorio_marca_cortes_como_provisorios(resultado) -> None:
    texto = renderizar_markdown(resultado)
    assert "provisórias" in texto.lower() or "provisórios" in texto.lower()


def test_relatorio_declara_share_alike(resultado) -> None:
    """A licença é consequência de negócio, não nota de pé de página (§14.1)."""
    texto = renderizar_markdown(resultado)
    assert "CC-BY-SA-3.0" in texto
    assert "share-alike" in texto


def test_relatorio_diz_o_que_nao_diz(resultado) -> None:
    texto = renderizar_markdown(resultado)
    assert "O que este relatório não diz" in texto
    assert "hipótese central é verdadeira" in texto


def test_relatorio_separa_elegivel_de_pendente_de_curadoria(resultado) -> None:
    texto = renderizar_markdown(resultado)
    assert "Com pendentes de curadoria" in texto


def test_relatorio_mostra_diversidade_de_esqueleto(resultado) -> None:
    texto = renderizar_markdown(resultado)
    assert "Diversidade de esqueleto na classe minoritária" in texto
    assert "Esqueletos distintos" in texto


def test_relatorio_mostra_desduplicacao_e_conflito(resultado) -> None:
    texto = renderizar_markdown(resultado)
    assert "Desduplicação e conflito" in texto
    assert "InChIKey do parente" in texto
    assert "estereoquímica preservada" in texto


def test_relatorio_declara_os_limiares_de_esqueleto(resultado) -> None:
    texto = renderizar_markdown(resultado)
    assert "Mínimo de esqueletos na classe minoritária" in texto
    assert "Teto de concentração por esqueleto" in texto


def test_relatorio_nao_promete_resolver_conflito(resultado) -> None:
    """Listar conflito é trabalho do inventário; decidi-lo é da curadoria."""
    texto = renderizar_markdown(resultado)
    assert "Não resolve os conflitos que lista" in texto

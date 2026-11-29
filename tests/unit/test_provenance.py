"""Chave de cache por hash (§8.3).

O cache é a diferença entre viável e inviável no orçamento de uma equipe
pequena. Uma chave instável transforma cache em fonte de resultado errado.
"""

from __future__ import annotations

from backend.app.core.provenance import build_execution_key, hash_parameters


def _key(**overrides):
    base = {
        "prepared_structure": "ATOM 1 N MET A 1",
        "canonical_ligand": "CC(C)NCC(O)c1ccc(O)c(O)c1",
        "parameters": {"exhaustiveness": 8, "seed": 42, "box": [20, 20, 20]},
        "software_version": "docking-1.2.3",
    }
    base.update(overrides)
    return build_execution_key(**base)


def test_chave_e_deterministica() -> None:
    assert _key().digest() == _key().digest()


def test_ordem_das_chaves_de_parametro_nao_altera_o_hash() -> None:
    a = hash_parameters({"seed": 42, "exhaustiveness": 8})
    b = hash_parameters({"exhaustiveness": 8, "seed": 42})
    assert a == b


def test_mudanca_de_semente_muda_a_chave() -> None:
    assert _key().digest() != _key(parameters={"exhaustiveness": 8, "seed": 43, "box": [20, 20, 20]}).digest()


def test_mudanca_de_versao_de_software_muda_a_chave() -> None:
    assert _key().digest() != _key(software_version="docking-1.2.4").digest()


def test_mudanca_de_estrutura_preparada_muda_a_chave() -> None:
    assert _key().digest() != _key(prepared_structure="ATOM 1 N MET A 2").digest()


def test_mudanca_de_ligante_muda_a_chave() -> None:
    assert _key().digest() != _key(canonical_ligand="CC(C)NCC(O)c1ccccc1").digest()


def test_chave_exporta_os_quatro_componentes_e_o_algoritmo() -> None:
    exportado = _key().as_dict()
    assert set(exportado) == {
        "structure_hash",
        "ligand_hash",
        "parameters_hash",
        "software_version",
        "digest",
        "algorithm",
    }
    assert exportado["algorithm"] == "sha256"

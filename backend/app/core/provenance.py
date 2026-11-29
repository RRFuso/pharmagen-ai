"""Proveniência e chave de cache por hash (§8.3).

A chave de cache é:

    hash(estrutura preparada) + hash(ligante canonizado) + hash(parâmetros) + versão do software

Este módulo implementa apenas a composição determinística da chave. A
canonização química (InChIKey, tautômero, forma de sal — §9.3) e a preparação
de estrutura pertencem ao `engine` e entram nas Fases 1 e 2; aqui os hashes de
entrada são recebidos já calculados, para que a regra de composição seja
testável de forma isolada.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

HASH_ALGORITHM = "sha256"


def hash_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def hash_text(payload: str) -> str:
    return hash_bytes(payload.encode("utf-8"))


def hash_parameters(parameters: dict[str, Any]) -> str:
    """Hash estável de um dicionário de parâmetros.

    Ordenação de chaves e separadores fixos são obrigatórios: sem eles, a mesma
    execução gera chaves diferentes e o cache deixa de ser confiável.
    """
    canonical = json.dumps(parameters, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hash_text(canonical)


@dataclass(frozen=True, slots=True)
class ExecutionKey:
    """Identidade reproduzível de uma execução científica."""

    structure_hash: str
    ligand_hash: str
    parameters_hash: str
    software_version: str

    def digest(self) -> str:
        parts = (
            self.structure_hash,
            self.ligand_hash,
            self.parameters_hash,
            self.software_version,
        )
        return hash_text("|".join(parts))

    def as_dict(self) -> dict[str, str]:
        return {
            "structure_hash": self.structure_hash,
            "ligand_hash": self.ligand_hash,
            "parameters_hash": self.parameters_hash,
            "software_version": self.software_version,
            "digest": self.digest(),
            "algorithm": HASH_ALGORITHM,
        }


def build_execution_key(
    *,
    prepared_structure: str,
    canonical_ligand: str,
    parameters: dict[str, Any],
    software_version: str,
) -> ExecutionKey:
    return ExecutionKey(
        structure_hash=hash_text(prepared_structure),
        ligand_hash=hash_text(canonical_ligand),
        parameters_hash=hash_parameters(parameters),
        software_version=software_version,
    )

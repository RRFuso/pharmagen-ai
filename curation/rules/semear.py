"""Semeia as regras de curadoria no banco, de forma idempotente.

    python -m curation.rules.semear

Insere o que falta e NÃO sobrescreve o que existe: mudar o texto de uma regra
exige nova versão, porque decisões antigas referenciam a versão sob a qual
foram tomadas (§11.3).
"""

from __future__ import annotations

import sys

from sqlalchemy import select

from backend.app.database.session import SessionLocal
from backend.app.models.curation import CurationRule
from curation.rules.base import REGRAS


def semear() -> tuple[int, int]:
    """Devolve (inseridas, já presentes)."""
    inseridas = 0
    presentes = 0
    with SessionLocal() as sessao:
        for regra in REGRAS:
            existe = sessao.execute(
                select(CurationRule.id).where(
                    CurationRule.code == regra.code, CurationRule.version == regra.version
                )
            ).scalar_one_or_none()
            if existe is not None:
                presentes += 1
                continue
            sessao.add(
                CurationRule(
                    code=regra.code,
                    version=regra.version,
                    description=regra.description,
                    document_section=regra.document_section,
                    active=True,
                )
            )
            inseridas += 1
        sessao.commit()
    return inseridas, presentes


def main() -> int:
    inseridas, presentes = semear()
    print(f"regras inseridas: {inseridas}")
    print(f"já presentes (não sobrescritas): {presentes}")
    print()
    print("Mudar o texto de uma regra exige nova versão, nunca edição: decisões")
    print("antigas referenciam a versão sob a qual foram tomadas (§11.3).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Contratos de metainformação da plataforma."""

from __future__ import annotations

from backend.app.schemas.common import ApiModel


class HealthStatus(ApiModel):
    status: str
    checks: dict[str, str]


class CapabilityStatus(ApiModel):
    """Declaração do que a plataforma faz e do que não faz (§"O que a plataforma não faz").

    Exposta pela API de propósito: a lista de exclusões é parte da
    especificação, não aviso legal de rodapé.
    """

    name: str
    version: str
    document_version: str
    intended_use: str
    phase: str
    implemented: list[str]
    not_implemented: list[str]
    disclaimers: list[str]

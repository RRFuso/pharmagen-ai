"""Entrada da aplicação PHARMAGEN AI.

Fase 1: dados e curadoria. Nenhum motor científico de predição está
implementado, e a API declara isso em /api/v1/meta/capabilities em vez de
deixar o usuário descobrir.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.api.v1.router import api_router
from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging, get_logger

configure_logging()
log = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    log.info(
        "app.startup",
        app=settings.app_name,
        version=settings.app_version,
        document_version=settings.document_version,
        env=settings.pharmagen_env,
        intended_use=settings.pharmagen_intended_use,
    )
    if not settings.is_research_only:
        log.warning(
            "app.intended_use_changed",
            message=(
                "Finalidade diferente de research_only exige reavaliação regulatória "
                "antes de qualquer anúncio (§14.4)."
            ),
            intended_use=settings.pharmagen_intended_use,
        )
    yield
    log.info("app.shutdown")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    summary=(
        "Motor de predição de atividade funcional e seletividade para GPCRs aminérgicos "
        "de classe A. Ferramenta de pesquisa; não é dispositivo médico."
    ),
    lifespan=lifespan,
)

app.include_router(api_router, prefix=settings.pharmagen_api_prefix)


@app.get("/", tags=["meta"])
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "phase": "Fase 1 — dados e curadoria",
        "capabilities": f"{settings.pharmagen_api_prefix}/meta/capabilities",
        "docs": "/docs",
    }

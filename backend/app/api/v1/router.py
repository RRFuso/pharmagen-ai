"""Agregador de rotas da v1."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1 import curation, health, meta

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(meta.router)
api_router.include_router(curation.router)

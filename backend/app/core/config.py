"""Configuração da aplicação.

Toda configuração vem de ambiente. Nenhum segredo no repositório (§8.5).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Finalidade declarada do produto. Trava explícita: a plataforma é ferramenta de
# pesquisa e priorização de hipóteses, não dispositivo médico (§14.4).
INTENDED_USE_RESEARCH_ONLY = "research_only"

# Rótulos proibidos em qualquer saída da plataforma (§11.4).
FORBIDDEN_RESULT_LABELS: frozenset[str] = frozenset(
    {"validado", "validated", "eficaz", "effective", "seguro", "safe", "comprovado", "proven"}
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PHARMAGEN AI"
    app_version: str = "0.1.0"
    """Versão da plataforma. Distinta das versões de modelo científico (§5.3)."""

    document_version: str = "2.0"
    """Versão do Documento Mestre que esta implementação segue."""

    pharmagen_env: Literal["development", "test", "staging", "production"] = "development"
    pharmagen_log_level: str = "INFO"
    pharmagen_log_format: Literal["json", "console"] = "json"
    pharmagen_api_prefix: str = "/api/v1"
    pharmagen_intended_use: str = INTENDED_USE_RESEARCH_ONLY

    postgres_user: str = "pharmagen"
    postgres_password: str = "change_me"
    postgres_db: str = "pharmagen"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    database_url: str | None = None

    redis_url: str = "redis://localhost:6379/0"

    pharmagen_default_project_budget: float = Field(
        default=0.0,
        ge=0.0,
        description="Teto de custo por projeto (§8.4). 0 desativa o teto e só é aceitável em dev.",
    )

    pharmagen_data_dir: str = "./datasets"
    pharmagen_cache_dir: str = "./.cache"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_research_only(self) -> bool:
        return self.pharmagen_intended_use == INTENDED_USE_RESEARCH_ONLY


@lru_cache
def get_settings() -> Settings:
    return Settings()

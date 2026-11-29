.PHONY: help install test test-all test-scientific lint fmt migrate up down logs

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

install:  ## Instala dependências de desenvolvimento
	python3 -m venv .venv
	.venv/bin/pip install -r requirements-dev.txt

test:  ## Testes que não exigem banco
	.venv/bin/python -m pytest -m "not requires_db"

test-all:  ## Todos os testes (exige Postgres e Redis)
	.venv/bin/python -m pytest

test-scientific:  ## Apenas as regras científicas do Documento Mestre
	.venv/bin/python -m pytest -m scientific

lint:  ## Lint
	.venv/bin/python -m ruff check .

fmt:  ## Formata e corrige o que for automático
	.venv/bin/python -m ruff check --fix .
	.venv/bin/python -m ruff format .

fase-a:  ## Inventário da Fase A (exige rede e limiar registrado e comprometido)
	.venv/bin/python -m curation.pipeline.fase_a

migrate:  ## Aplica migrações
	.venv/bin/python -m alembic -c backend/alembic.ini upgrade head

migrate-sql:  ## Gera o SQL das migrações sem aplicar (verificação offline)
	.venv/bin/python -m alembic -c backend/alembic.ini upgrade head --sql

up:  ## Sobe o ambiente completo
	docker compose up --build

down:  ## Derruba o ambiente
	docker compose down

logs:  ## Logs da API
	docker compose logs -f api

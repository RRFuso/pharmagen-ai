.PHONY: help install test test-all test-scientific lint fmt migrate up down logs

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

install:  ## Instala dependências de desenvolvimento
	python3 -m venv .venv
	.venv/bin/pip install -r requirements-dev.txt

test:  ## Testes que não exigem banco
	.venv/bin/python -m pytest -m "not requires_db"

test-all:  ## Todos os testes (exige Postgres e Redis, em banco de TESTE)
	@echo 'Os testes de integracao limpam tabelas. O banco precisa ser de teste.'
	.venv/bin/python -m pytest

test-scientific:  ## Apenas as regras científicas do Documento Mestre
	.venv/bin/python -m pytest -m scientific

lint:  ## Lint
	.venv/bin/python -m ruff check .

fmt:  ## Formata e corrige o que for automático
	.venv/bin/python -m ruff check --fix .
	.venv/bin/python -m ruff format .

seed-rules:  ## Semeia as regras de curadoria (idempotente)
	.venv/bin/python -m curation.rules.semear

fase-a:  ## Inventário da Fase A (exige rede e limiar registrado e comprometido)
	.venv/bin/python -m curation.pipeline.fase_a

db-local:  ## Sobe Postgres local sem Docker (dev). UTF8 obrigatório.
	@mkdir -p /tmp/pharmagen-pg /tmp/pharmagen-run
	@chown postgres:postgres /tmp/pharmagen-pg /tmp/pharmagen-run 2>/dev/null || true
	@runuser -u postgres -- bash -c 'export PATH=/usr/lib/postgresql/16/bin:$$PATH; \
	  [ -f /tmp/pharmagen-pg/PG_VERSION ] || initdb -U pharmagen --auth=trust -D /tmp/pharmagen-pg -E UTF8 --locale=C >/dev/null; \
	  pg_ctl -D /tmp/pharmagen-pg -o "-p 55432 -k /tmp/pharmagen-run -c listen_addresses=127.0.0.1" -l /tmp/pharmagen-pg/pg.log start || true; \
	  sleep 2; createdb -h 127.0.0.1 -p 55432 -U pharmagen -E UTF8 --locale=C --template=template0 pharmagen 2>/dev/null || true'
	@runuser -u postgres -- bash -c 'export PATH=/usr/lib/postgresql/16/bin:$$PATH; \
	  createdb -h 127.0.0.1 -p 55432 -U pharmagen -E UTF8 --locale=C --template=template0 pharmagen_test 2>/dev/null || true'
	@echo 'DATABASE_URL=postgresql+psycopg://pharmagen@127.0.0.1:55432/pharmagen        (uso)'
	@echo 'DATABASE_URL=postgresql+psycopg://pharmagen@127.0.0.1:55432/pharmagen_test   (testes)'
	@echo 'Encoding UTF8 é requisito: em SQL_ASCII o psycopg devolve bytes e o SQLAlchemy quebra.'

db-local-stop:  ## Derruba o Postgres local
	@runuser -u postgres -- /usr/lib/postgresql/16/bin/pg_ctl -D /tmp/pharmagen-pg stop || true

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

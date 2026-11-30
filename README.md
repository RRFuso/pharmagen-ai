# PHARMAGEN AI

Motor de predição de atividade funcional e seletividade para GPCRs aminérgicos de classe A.

**Estado: Fase 1 — dados e curadoria.** Não há motor de predição implementado: nenhum modelo treinado, nenhum docking, nenhuma estimativa de atividade. O que existe é a base curada e a bancada para produzi-la — que é o ativo do projeto e o que sobrevive a qualquer resultado do gate da Fase A.

Implementação do Documento Mestre v2.0 (28/11/2026).

---

## O que este repositório faz hoje

| Entregue | Onde |
| --- | --- |
| Estrutura de repositório conforme §8.6 | árvore do projeto |
| API FastAPI com contratos validados e health checks | `backend/app/api/v1/` |
| Declaração pública de capacidades e de exclusões | `GET /api/v1/meta/capabilities` |
| Banco com identidade, execução, ambiente de software e proveniência de licença | `backend/app/models/`, migração `0001` |
| Logging estruturado em JSON | `backend/app/core/logging.py` |
| Chave de cache por hash de execução (§8.3) | `backend/app/core/provenance.py` |
| Regras farmacológicas invioláveis como código testável | `backend/app/core/pharmacology_rules.py` |
| Ambientes reproduzíveis | `docker-compose.yml`, `infrastructure/docker/` |
| Inventário da Fase A, com gate que recusa rodar sem limiar registrado | `curation/pipeline/`, `make fase-a` |
| Modelo de dados da §9, com elegibilidade e normalização garantidas pelo esquema | `backend/app/models/`, migração `0002` |
| Ingestão com rejeição por motivo e proveniência por registro | `curation/pipeline/ingestao.py` |
| Curation Console: fila, conflitos, decisão com justificativa | `backend/app/api/v1/curation.py`, `frontend/src/pages/` |
| Desduplicação por InChIKey de parente, conflito de rótulo e diversidade de esqueleto | `curation/pipeline/quimica.py` |

## O que este repositório **não** faz

Esta lista é parte da especificação, não aviso legal:

- Não prediz classe funcional, eficácia, potência, seletividade ou risco ADMET.
- Não tem camada de representação nem serviço de inferência.
- Não faz docking nem calcula o índice de seletividade conformacional.
- Não contém modelo treinado, conjunto de treino ou métrica de desempenho.
- Não afirma que qualquer molécula é segura, eficaz ou candidata a fármaco.
- Não é ferramenta de decisão clínica e não é dispositivo médico na finalidade declarada (§14.4).
- Nenhum dado sintético ou mock é exibido como resultado real.

## A ordem importa

O Documento Mestre é explícito: **nenhuma linha de código de modelagem deve ser escrita antes da Fase A** — o inventário de quantos ligantes existem, por classe funcional e por tipo de ensaio, nos receptores-alvo (ADRB2, ADRB1).

Esta fundação é deliberadamente neutra quanto ao resultado da Fase A. Se o inventário disser que não há rótulo funcional suficiente, as saídas previstas são, nesta ordem:

1. Estender ao conjunto de transferência aminérgico.
2. Reduzir T1 a problema binário e tratar eficácia por regressão contínua (T2).
3. Se nenhuma das duas resolver, o projeto não segue na forma atual.

Nada do que está neste repositório presume que a hipótese central é verdadeira.

O inventário está implementado e **se recusa a rodar** enquanto o limiar mínimo por classe funcional não estiver registrado, assinado e comprometido no git — e grava no relatório o commit desse arquivo, para que a ordem "limiar antes da contagem" seja auditável:

```bash
# descomente e preencha experiments/PHARMAGEN-001/fase_a_limiares.toml, assine, commite
make fase-a
```

Ver `docs/fase-a-inventario.md`.

---

## Instalação

**Um comando:**

```bash
bash scripts/setup.sh
```

O script escolhe um Python compatível, cria `.venv/` e instala tudo. Depois,
chame o ambiente direto, **sem ativar**:

```bash
./.venv/bin/python -m curation.pipeline.fase_a     # inventário da Fase A
./.venv/bin/python -m pytest -m 'not requires_db'  # testes sem banco
```

### GitHub Codespaces

Há `.devcontainer/` no projeto: abra o repositório em um Codespace **novo** e o
ambiente sai pronto, com Python 3.12 e o setup já rodado. A imagem padrão do
Codespaces traz Python 3.14, em que o `pip install` deste projeto **falha** —
ver abaixo.

### Versão do Python: 3.12 ou 3.13

As versões em `requirements.txt` são fixadas para reprodutibilidade, e o
`psycopg` fixado não publica roda compilada para 3.14. O CI roda 3.12. O
`requires-python` declara `>=3.12,<3.14` — limite real, não aspiracional.

Outros requisitos: Docker com Compose (para a API e a Console), Node 20+
(opcional, para o frontend fora do Compose).

**O inventário da Fase A não usa banco de dados.** Só precisa de Python, rede e
o registro assinado — nada de Docker, Postgres ou Redis.

O RDKit é dependência de execução, não opcional: sem ele o gate da Fase A se recusa
a emitir veredito, porque a contagem não é desduplicável.

```bash
git clone git@github.com:RRFuso/pharmagen-ai.git
cd pharmagen-ai
cp .env.example .env     # edite POSTGRES_PASSWORD antes de subir
```

### Com Docker (recomendado)

```bash
docker compose up --build
```

Sobe Postgres com pgvector, Redis e a API. As migrações rodam automaticamente antes do servidor.

- API: http://localhost:8000
- Documentação interativa: http://localhost:8000/docs
- Capacidades declaradas: http://localhost:8000/api/v1/meta/capabilities

### Sem Docker

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

# Postgres com a extensão pgvector precisa estar disponível
alembic -c backend/alembic.ini upgrade head
uvicorn backend.app.main:app --reload
```

### Frontend

O `docker compose up` já sobe o frontend em http://localhost:5173. Fora do
Compose:

```bash
cd frontend && npm install && npm run dev
```

Quatro telas: progresso da curadoria, fila de julgamento, conflitos de classe e
a declaração de capacidades. Com a base vazia, a tela de progresso diz que está
vazia e aponta o próximo passo — em vez de exibir zeros que parecem resultado.

## Testes

**Estado verificado:** 284 testes passando contra PostgreSQL 16 e Redis reais,
sem nenhum deselecionado. Migrações aplicadas em banco limpo; coluna gerada,
CHECKs, chaves naturais e idempotência do upsert conferidos no banco, não só
no DDL.

```bash
# Sem dependências externas
python -m pytest -m "not requires_db"

# Suíte completa — exige Postgres (UTF8) e Redis, em banco de TESTE
make db-local            # sobe o cluster e cria pharmagen e pharmagen_test
redis-server --daemonize yes
DATABASE_URL=postgresql+psycopg://pharmagen@127.0.0.1:55432/pharmagen_test \
  REDIS_URL=redis://127.0.0.1:6379/0 python -m pytest

# Com Postgres e Redis disponíveis
python -m pytest

# Apenas as regras científicas
python -m pytest -m scientific

# Lint
python -m ruff check .
```

Os testes de integração **pulam** se o nome do banco não contiver `test`: eles
limpam tabelas para isolar cada caso, e apontar a suíte para um banco em uso
seria apagar a base curada. A limpeza é transacional e revertida ao fim — há
teste que confere que dado pré-existente sobrevive à suíte inteira —, mas a
proteção não é confiança no cuidado: é o banco de teste ser outro.

O banco precisa ser **UTF8**. Em `SQL_ASCII` o psycopg devolve a versão do
servidor como bytes e o SQLAlchemy quebra na conexão — a imagem Docker do
Postgres já usa UTF8, mas um `initdb` em container sem locale não.

Três camadas de teste, conforme §8.5:

- `tests/unit/` — unidades isoladas (hash de execução, configuração).
- `tests/integration/` — API com dependências.
- `tests/scientific_validation/` — **regras científicas do Documento Mestre.** Falha aqui bloqueia release. Não mede desempenho de modelo; garante que a plataforma não consegue afirmar mais do que a evidência sustenta.

Os testes marcados `requires_db` verificam o que só o banco prova: que a coluna
gerada da §9.4 calcula e **recusa ser forçada**, que os CHECKs da §5.1 rejeitam
normalização entre fontes, e que reexecutar a ingestão não duplica.

## Estrutura

```
pharmagen-ai/
├── frontend/              # React + TypeScript (Fase 0: tela de capacidades)
├── backend/
│   ├── app/
│   │   ├── api/v1/        # rotas e contratos
│   │   ├── core/          # config, logging, proveniência, regras científicas
│   │   ├── database/      # base declarativa e sessão
│   │   ├── models/        # ORM
│   │   ├── schemas/       # contratos Pydantic
│   │   └── services/      # (Fase 1)
│   └── alembic/           # migrações
├── engine/                # motores científicos — interface declarada, não implementada
│   ├── representations/   # descritores, embeddings, contatos (Fase C)
│   ├── protein_intelligence/
│   ├── binding_intelligence/  # docking em dois estados, ISC (Fase 2)
│   ├── pharmacology/      # T1–T4, conformal, domínio (Fase D)
│   ├── experimental/      # ingestão e comparação (Fase 1)
│   └── knowledge/
├── curation/
│   ├── pipeline/          # inventário da Fase A, cliente ChEMBL, harmonização
│   └── rules/             # regras de harmonização versionadas (Fase 1)
├── workflows/             # orquestração por domínio
├── datasets/              # versionados, com procedência de licença
├── experiments/PHARMAGEN-001/   # protocolo pré-registrado
├── infrastructure/
├── tests/
└── docs/
```

Cada subpacote de `engine/` tem docstring que declara o que fará, em que fase e sob que regra científica — e levanta `NotImplementedError` em vez de devolver resultado falso. A alternativa, oito pacotes vazios, convida a construir oito módulos rasos em paralelo (§8.6).

## Licenciamento de dados

Restrição que afeta o modelo de negócio, não detalhe de conformidade:

| Recurso | Licença | Consequência |
| --- | --- | --- |
| ChEMBL | CC-BY-SA 3.0 | Share-alike sobre base curada derivada. Exige parecer antes da oferta Enterprise |
| BindingDB | CC-BY-SA (importado do ChEMBL) ou CC-BY (curado próprio) | Rastrear origem por registro |
| Boltz-2 | MIT | Via limpa. Baseline de afinidade |
| AlphaFold 3 | Parâmetros não comerciais | **Excluído de qualquer caminho comercial** |

A tabela `data_provenance` registra licença **por registro, não por base** — é o que torna possível separar fisicamente a camada de dado de terceiro da camada de curadoria própria (§14.1). Nenhuma base ou modelo é incorporado sem revisão documentada de licença de código, pesos, dados de treino e dependências.

## Documentação

- `docs/arquitetura.md` — camadas, fluxo e por que a camada de representação existe
- `docs/fase-a-inventario.md` — o que a Fase A precisa responder antes de qualquer modelagem
- `docs/regras-cientificas.md` — as regras invioláveis e onde cada uma está codificada
- `docs/decisions/` — registro de decisões arquiteturais (ADR)
- `experiments/PHARMAGEN-001/README.md` — protocolo pré-registrado
- `experiments/PHARMAGEN-001/metodologia-fibonacci.md` — onde proporções de Fibonacci são legítimas no método, e onde não são

## Limites e aviso

PHARMAGEN AI é ferramenta de pesquisa e de apoio à decisão científica. Nenhuma saída substitui validação experimental ou revisão especializada. Na finalidade declarada — pesquisa e priorização de hipóteses — a plataforma não é dispositivo médico nem ferramenta de decisão clínica. Qualquer mudança de finalidade que aproxime o produto de uso clínico ou diagnóstico exige reavaliação regulatória específica, inclusive perante a ANVISA, antes de ser anunciada.

Os determinantes estruturais da §4.2 do Documento Mestre são hipóteses derivadas da literatura e devem ser verificados contra fontes primárias antes da implementação, com referência registrada para cada um. Nenhum deles está implementado neste repositório.

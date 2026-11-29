# Arquitetura

Referência: Documento Mestre v2.0, §6 e §8.

## Fluxo de alto nível

```
Frontend
  → API (contratos, autenticação, validação)
  → Orquestrador de workflows
  → Camada de representação
  → Serviços científicos
  → Serviço de inferência
  → Agregador
  → Relatório / API externa
```

Persistência e armazenamento de objetos atravessam todas as camadas.

A **camada de representação** e o **serviço de inferência** são o que separa um motor de um orquestrador. Sem eles, a plataforma apenas encadeia ferramentas de terceiros — o que o v1.0 do documento descrevia e o v2.0 abandonou.

## Estado por camada na Fase 0

| Camada | Fase 0 | Fase responsável |
| --- | --- | --- |
| Frontend | Tela de capacidades | C (telas reais) |
| API | Rotas de health e meta, contratos Pydantic | C |
| Autenticação / RBAC | Modelo de dados pronto (`users.role`), enforcement ausente | C |
| Orquestrador | Celery e Redis declarados no compose, nenhuma task | C |
| Camada de representação | Interface declarada | C |
| Serviços científicos | Interface declarada | 2 / D |
| Serviço de inferência | Ausente | D |
| Persistência | Identidade, execução, ambiente, proveniência | §9 completo na Fase 1 |

## Por que estas quatro tabelas na Fase 0

`organizations`, `workflow_runs`, `software_environments` e `data_provenance` existem antes de qualquer motor científico porque rastreabilidade adicionada depois é rastreabilidade incompleta.

- **`organizations`** — isolamento por organização é requisito de segurança (§1.5). Toda entidade científica futura pende daqui. Introduzir isolamento depois significa migrar todas as tabelas.
- **`software_environments`** — o critério de sucesso técnico da §15 exige que reexecução produza resultado idêntico. Isso não é verificável sem registrar o ambiente que produziu cada resultado.
- **`workflow_runs`** — carrega `cache_key` (§8.3) e `measured_cost` (§8.4). O custo por execução é o que torna possível precificar planos; medido depois, é estimado, não medido.
- **`data_provenance`** — licença por registro, não por base. É a mitigação arquitetural do share-alike do ChEMBL (§14.1), e ela só funciona se existir desde o primeiro registro ingerido.

## Cache por hash (§8.3)

```
chave = hash(estrutura preparada)
      + hash(ligante canonizado)
      + hash(parâmetros)
      + versão do software
```

Implementado em `backend/app/core/provenance.py`. A composição é determinística: parâmetros são serializados com chaves ordenadas e separadores fixos, porque sem isso a mesma execução gera chaves diferentes e o cache passa a servir resultado errado.

Num pipeline que faz docking de cada ligante em dois estados conformacionais, com ensembles e reexecuções de validação, o cache é a diferença entre viável e inviável no orçamento de uma equipe pequena. Não é otimização prematura.

A canonização química que alimenta `hash(ligante)` — InChIKey, tautômero, forma de sal (§9.3) — pertence ao `engine` e entra na Fase 1. Até então, a função recebe a representação já canonizada, para que a regra de composição seja testável de forma isolada.

## Separação de serviços (§8.5)

API, orquestração, representação, inferência e motores científicos são serviços separados. Na Fase 0 a separação é de pacote e de interface, não de processo: `backend/` não importa de `engine/`, e `engine/` não importa de `backend/app/api`. Essa disciplina é o que permite extrair cada um para um serviço próprio sem reescrever a aplicação.

Workflows longos são assíncronos. Nenhuma requisição HTTP fica aberta durante cálculo.

## Modularidade e universalidade

Cada motor científico é substituível sem reconstruir a plataforma. Adaptadores por família de receptor existem no desenho (Apêndice A do documento), mas **a extensão não é promessa de roadmap** e não é vendida antes de entregue. O v1 cobre GPCRs aminérgicos de classe A, e nada mais.

## Decisão sobre método de docking

Docking clássico é o motor primário. Métodos de docking por aprendizado profundo entram apenas como comparação reportada, pela crítica de vazamento por vizinho próximo (§14.2): o ADRB2 é abundante no PDB, o que pode inflar artificialmente o resultado inicial e quebrar na expansão. Ver `docs/decisions/0002-docking-classico-como-primario.md`.

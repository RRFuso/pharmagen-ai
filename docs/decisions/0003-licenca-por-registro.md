# ADR 0003 — Licença registrada por registro, não por base

- **Data:** 2026-11-29
- **Status:** aceita
- **Referência:** Documento Mestre v2.0, §9.2 e §14.1

## Contexto

O ChEMBL é CC-BY-SA 3.0: uso comercial permitido, mas adaptações redistribuídas devem sair sob a mesma licença. A base curada derivada — que é o ativo proprietário real do projeto — herdaria o share-alike se não houver separação.

O BindingDB complica: dado importado do ChEMBL mantém CC-BY-SA, dado curado pela própria equipe do BindingDB sai sob CC-BY. A distinção existe **dentro** da mesma base.

A oferta Enterprise, que costuma ser a mais lucrativa, é justamente a que entrega a base ao cliente.

## Decisão

A tabela `data_provenance` registra licença por registro, com os campos `license_code`, `share_alike`, `commercial_use_permitted`, `source_name`, `source_record_id` e `source_version`. Nenhum registro é ingerido sem proveniência.

A camada de dado de terceiro e a camada de curadoria própria são separadas fisicamente, de modo que a parte proprietária possa ser isolada e, se necessário, recomposta sem o dado contaminado.

## Consequências

Permite responder, por registro, se ele pode entrar numa entrega comercial. Sem isso, a resposta é "não sabemos", e "não sabemos" sobre share-alike é equivalente a "sim, está contaminado".

A oferta Enterprise continua exigindo parecer jurídico antes de ser prometida a qualquer cliente. Esta decisão torna o parecer respondível; não o substitui.

AlphaFold 3 fica excluído de qualquer caminho comercial: parâmetros restritos a uso não comercial, e a saída não pode treinar modelos similares.

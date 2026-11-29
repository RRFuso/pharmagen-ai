# datasets

**Vazio por decisão.** Nenhum dado é ingerido antes do gate da Fase A e do parecer de licença.

Arquivos de dados não são versionados no git (ver `.gitignore`). O que é versionado:

- `*.manifest.json` — manifesto de um conjunto: versão, origem, licença, data de obtenção, hash do arquivo e contagem de registros.
- `README.md` de cada subdiretório.

Todo conjunto ingerido gera registros em `data_provenance` com licença **por registro, não por base** (§9.2, ADR 0003).

## Restrições de licença conhecidas

| Fonte | Licença | Uso comercial | Share-alike |
| --- | --- | --- | --- |
| ChEMBL | CC-BY-SA 3.0 | permitido | **sim** |
| BindingDB (importado do ChEMBL) | CC-BY-SA | permitido | **sim** |
| BindingDB (curado pelo BindingDB) | CC-BY | permitido | não |
| PDB, UniProt, PubChem | aberto com atribuição | permitido | não |
| AlphaFold 3 (parâmetros) | restrita | **não** | — |

Disponibilidade pública não implica uso comercial permitido.

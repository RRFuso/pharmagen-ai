# Regras científicas invioláveis

Regra escrita em prosa é regra que se perde na primeira refatoração. Cada regra do Documento Mestre que pode ser expressa como código está em `backend/app/core/pharmacology_rules.py` e tem teste correspondente em `tests/scientific_validation/`.

Falha nesses testes bloqueia release.

| Regra | §  | Onde está codificada | Teste |
| --- | --- | --- | --- |
| Afinidade, potência e eficácia nunca são intercambiáveis | 16 | `AFFINITY_MEASUREMENTS`, `POTENCY_MEASUREMENTS`, `EFFICACY_MEASUREMENTS` | `TestDistincaoEntreGrandezas` |
| Sem atividade basal mensurável, reportar "antagonista, subtipo indeterminado" | 2.3 | `resolve_antagonist_subtype()` | `TestAntagonistaNeutroVersusAgonistaInverso` |
| Classes são cortes num contínuo ordinal, não categorias independentes | 3.3 | `ORDINAL_POSITION`, `ordinal_error()` | `TestContinuoOrdinal` |
| Registro sem espécie, sistema de expressão ou tipo de ensaio não treina | 9.4 | `is_eligible_for_training()` | `TestElegibilidadeParaTreino` |
| Nunca converter IC50 em Ki automaticamente | 5.1 | `assert_no_automatic_ic50_to_ki()` | `TestConversaoIC50ParaKi` |
| Emax normalizado contra agonista de referência, mesmo artigo e mesmo ensaio | 5.1 | `normalize_emax()` | `TestNormalizacaoDeEmax` |
| Rótulos "validado", "eficaz", "seguro", "comprovado" proibidos para resultado in silico | 11.4 | `assert_label_is_permitted()` | `TestRotulosProibidos` |
| Dado observado, resultado computacional e hipótese visualmente distintos | 11.4 | `EvidenceKind` em `schemas/common.py` | contrato |
| Finalidade de pesquisa declarada; mudança exige reavaliação regulatória | 14.4 | `Settings.is_research_only`, log de alerta no startup | `test_config.py` |
| Mock nunca é exibido como resultado real | 8.5 | `engine/` levanta `NotImplementedError` | — |
| Deduplicar por InChIKey considerando sal e tautômero | 9.3 | `curation/pipeline/quimica.identificar()` | `TestDesduplicacao` |
| Estereoquímica preservada na desduplicação | 9.3 | idem | `TestDesduplicacao` |
| Conflito de classe entre artigos não produz rótulo | 11.3 | `inventario._resolver_classes_sem_conflito()` | `TestConflitoEntreArtigos` |
| Scaffold split exige diversidade de esqueleto | 10.5 | `quimica.medir_diversidade()`, `inventario.decidir_gate()` | `TestDiversidadeEsqueleto` |
| Sem canonização química o gate não emite veredito | 9.3 | `inventario.decidir_gate()` | `TestFalhaFechadaSemCanonizacao` |

## Regras que ainda não são codificáveis

Estas dependem de fases posteriores e estão registradas para não serem esquecidas:

- **Preparação idêntica nos dois estados conformacionais** — mesma protonação, mesmo tratamento de águas, mesma caixa, mesma semente. Qualquer assimetria invalida o ISC (§4.1). Codificável na Fase 2, como verificação automática de simetria de protocolo.
- **Normalização do ISC por tamanho do ligante** (§4.1). Fase 2.
- **Limiares de classificação fixados antes do treino e registrados** (§5.1, item 5). Fase B, como parâmetro versionado do protocolo.
- **Abstenção quando o conjunto conformal contém mais de uma classe** (§5.2). Fase D.
- **Sinal de fora-de-domínio e bloqueio de entrada em ranking sem confirmação explícita** (§5.3, §11.4). Fase D.
- **Três camadas de split e auditoria de vizinho mais próximo; nenhuma métrica reportada sem a distribuição de similaridade ao lado** (§10.5). Fase D.
- **Separação entre feature de ligação e feature de eficácia.** D113 em TM3 é feature de ligação, comum a agonistas e antagonistas; as serinas de TM5 são candidatas a feature de eficácia (§4.2). Um modelo alimentado apenas com contatos comuns a todas as classes aprende afinidade e devolve afinidade — exatamente o erro que o projeto existe para evitar. Fase 2 / D.

Os determinantes estruturais da §4.2 são **hipóteses a validar contra a literatura primária**, não fatos assumidos. Nenhum entra no modelo sem confirmação e sem referência registrada.

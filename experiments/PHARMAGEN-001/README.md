# PHARMAGEN-001 — protocolo pré-registrado

**Status: não iniciado.** Depende do gate da Fase A (`docs/fase-a-inventario.md`) e da revisão externa da Fase B.

Este não é "um experimento de validação da plataforma". É **o produto mínimo**, escrito como protocolo pré-registrado: desenho, métricas e limiares fixados antes de ver resultado.

## Pergunta

A integração de informação conformacional (índice de seletividade conformacional e contatos de ativação) melhora a classificação de classe funcional em GPCRs aminérgicos de classe A, em relação a modelos baseados apenas em descritores de ligante ou em docking de estado único?

## Alvos

- **Primário:** ADRB2 humano. Estruturas de referência candidatas: PDB 2RH1 (estado inativo, complexada com carazolol) e PDB 3SN6 (estado ativo, com agonista e proteína de sinalização). Antes do uso, verificar resolução, cadeias, resíduos ausentes, mutações de constructo, ligantes e adequação à pergunta.
- **Secundário:** ADRB1 humano, para a tarefa de seletividade.
- **Conjunto de transferência:** demais GPCRs aminérgicos de classe A com estruturas em ambos os estados e dado funcional disponível.

## Ablation obrigatória

Quatro execuções comparadas:

1. Apenas descritores de ligante.
2. Descritores + pontuação de docking em um único estado.
3. Descritores + ISC.
4. Descritores + ISC + features de contato.

**Se 3 e 4 não superarem 1 e 2 na validação pré-registrada, a hipótese central está refutada para este alvo, e isso é reportado como resultado.**

## Baselines obrigatórios

Nenhuma afirmação de desempenho é aceita sem os quatro comparadores:

1. Descritores químicos isolados.
2. Docking isolado, em estado único.
3. Modelo integrado (ISC + contatos).
4. **Modelo aberto de afinidade de referência** — hoje, Boltz-2 sob licença MIT.

O quarto é o teste comercial: se o motor não superar um modelo aberto e gratuito, não há produto a vender.

## Desenho de validação

Três camadas, todas obrigatórias:

| Camada | Propósito |
| --- | --- |
| Scaffold split (Bemis–Murcko) | Generalização para novas séries químicas |
| Split temporal por data de publicação | Simula uso prospectivo real |
| Auditoria de vizinho mais próximo | Distribuição de similaridade de Tanimoto entre teste e treino |

A terceira é a mais importante e a mais negligenciada. Ligantes aminérgicos compartilham amplamente o esqueleto ariloxipropanolamina, o que torna o scaffold split por si só insuficiente. **Nenhuma métrica é reportada sem a distribuição de similaridade ao lado.**

## Métricas

- Classificação: AUROC, AUPRC, F1 macro, matriz de confusão, erro ordinal médio, curva de calibração.
- Regressão: MAE, RMSE, correlação de Spearman.
- Incerteza: cobertura conformal empírica contra nominal, taxa de abstenção, acurácia entre os não abstidos.
- Por subgrupo: desempenho por tipo de ensaio e por faixa de similaridade ao treino.

O **erro ordinal médio** é a métrica que melhor reflete utilidade. Implementada em `backend/app/core/pharmacology_rules.ordinal_error()`.

## Critério de sucesso e condição de refutação

**Sucesso:** o modelo integrado supera os quatro baselines em erro ordinal médio e em acurácia entre não abstidos, com cobertura conformal dentro do nominal, nos três splits.

**Refutação:** se não superar, a hipótese de que a integração conformacional agrega sinal está refutada para estes alvos. Isso é reportado e publicado como resultado negativo útil, e a plataforma passa a se posicionar sobre curadoria e rastreabilidade em vez de predição funcional.

## Método de varredura e de busca de parâmetro

Onde a sequência de Fibonacci entra — grade de amostragem progressiva e busca do
corte de fora-de-domínio — e onde não entra — valores de corte de Tanimoto e
magnitude do limiar do gate: `metodologia-fibonacci.md`.

O limiar mínimo de rótulos por classe deriva da distribuição Beta da cobertura
conformal, não do cronograma de amostragem.

## Metas numéricas

**Deliberadamente omitidas.** Fixar uma meta de AUROC antes de conhecer o volume e o balanceamento dos dados convida a ajustar o problema à meta. Os limiares são fixados na Fase B, depois da contagem da Fase A e antes do treino, e registrados aqui.

## Registro de limiares

A preencher na Fase B, antes de qualquer treino:

```
Faixa de corte para agonista total (Emax relativo ≥):   ______
Faixa de corte para agonista parcial (Emax relativo):   ______ a ______
Faixa de corte para antagonista (Emax relativo ≤):      ______
Agonista inverso (Emax relativo <):                     ______
Nível conformal (1 − α):                                ______
Limiar de fora-de-domínio (Tanimoto ao vizinho mais próximo <): ______

Fixado em: ____ / ____ / ______      Por: ______________________
Revisado por farmacólogo externo: ______________________
Revisado por estatístico externo:  ______________________
Preprint do protocolo: ______________________
```

Agonista de referência para os receptores β-adrenérgicos: isoprenalina. Emax de qualquer composto é expresso como fração do Emax da referência no mesmo artigo e no mesmo ensaio.

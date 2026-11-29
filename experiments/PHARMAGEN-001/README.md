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

## Desenho de validação registrado

| Parâmetro | Valor | Origem |
| --- | --- | --- |
| Split | 60% treino / 20% calibração / 20% teste | registrado em `fase_a_limiares.toml` |
| Dobras do scaffold split | 5 | registrado |
| Nível conformal nominal | 90% (α = 0,10) | §10.7 |
| Mínimo por classe funcional | 340 ligantes | derivado, abaixo |
| Esqueletos distintos na classe minoritária | ≥ 15 (3k) | derivado, abaixo |
| Concentração máxima por esqueleto | 20% (1/k) | derivado, abaixo |
| Artigos distintos | ≥ 21 | split temporal (§10.5) |

### Derivação do mínimo de 340 por classe

A cobertura realizada do conformal split é Beta-distribuída: com calibração de
tamanho n e nível nominal 1 − α, tem-se C ~ Beta(n+1−k, k) com k = ⌊(n+1)α⌋.

Exigir que o percentil 5 de C fique em 0,85 ou acima — isto é, **tolerância
unilateral de 5 pontos percentuais com 95% de confiança**, a α = 0,10 — dá
**n = 68 observações de calibração por classe**.

Por classe, e não no total, porque a plataforma precisa de cobertura
**condicional por classe**: cobertura marginal com agonista inverso raro se
satisfaz cobrindo apenas as classes comuns, o que é precisamente o que não
serve ao produto.

Com fração de calibração de 0,20: **68 / 0,20 = 340**.

A tolerância é unilateral de propósito. A falha que importa é **subcobertura** —
declarar 90% de cobertura e entregar menos. Sobrecobertura é conservadora:
aumenta a taxa de abstenção e não afirma mais do que a evidência sustenta.

O split é campo registrado porque o limiar depende dele. A mesma exigência de
cobertura daria 454 ligantes com 70/15/15 e 272 com 50/25/25; sem o split no
registro, a derivação do 340 não é reproduzível a partir do arquivo.

### Derivação dos critérios de esqueleto

O piso **não** é um esqueleto por dobra. Com exatamente k esqueletos e k
dobras, cada dobra recebe um único esqueleto da classe minoritária, e a
estimativa por dobra passa a medir "generaliza para este esqueleto", k vezes,
em vez de "generaliza entre esqueletos". Além disso o teto de 1/k colide com o
piso, forçando distribuição exatamente uniforme.

Para cerca de três esqueletos por dobra: **3k = 15 esqueletos com k = 5**, com
teto de **1/k = 20%** por esqueleto. Em 15 esqueletos o teto deixa de ser
vinculante numa distribuição saudável e passa a pegar só concentração genuína,
que é o seu papel.

## Fallbacks pré-registrados (§10.3, saída 2)

Fixados **antes** da contagem, junto com o desenho de quatro classes. Fixá-los
depois de ver o número seria a mesma violação de ordem que o gate existe para
impedir.

| Fallback | Exigência | Por quê difere |
| --- | --- | --- |
| T1 binário (ativa / não ativa) | 340 na classe minoritária das duas | Duas classes, conformal condicional por classe: mesma exigência de 68 por classe |
| T2 regressão contínua | 340 no total | Conformal de regressão calibra no conjunto inteiro, não por classe |

No desenho binário, os antagonistas de subtipo indeterminado — excluídos do
gate de quatro classes porque não se distingue neutro de inverso sem atividade
constitutiva (§2.3) — tornam-se informativos: "sem eficácia própria" é resposta
binária válida. A classe minoritária binária é por isso mais povoada que
qualquer classe de quatro.

O inventário confere os dois fallbacks em toda execução e reporta o veredito de
cada um, de modo que a primeira contagem responda "reprova para quatro classes,
passa para o binário" em vez de apenas "reprova".

## Corte de fora-de-domínio (§5.3)

| Parâmetro | Valor |
| --- | --- |
| ε (janela de refinamento) | 0,02 |
| Avaliações na grade grossa | 5 |
| Avaliações na busca | 9 |
| Total de avaliações | 14 |
| Aplicação dos tetos | por classe, nunca agregado |
| Estimado em | conjunto de calibração, exclusivamente |
| Congelado | antes de qualquer acesso ao conjunto de teste |
| Corte | um por configuração de ablation |

### Dois tetos de fora-de-domínio, por classe

O teto governa **apenas** a marcação de fora-de-domínio. A taxa de inconclusivo
do conjunto conformal é governada por α, já registrado, e é reportada à parte;
a indisponibilidade total é a união das duas e é métrica de produto.

Os dois casos de uso têm cobertura de domínio estruturalmente diferente, logo
dois tetos:

| Caso de uso | Teto | Disponível | n efetivo | IC 95% | Leitura |
| --- | ---: | ---: | ---: | ---: | --- |
| Otimização de lead | 10% | 90% | 61 | ±12,2pp | utilizável |
| Descoberta | 30% | 70% | 48 | ±13,6pp | limítrofe |

**Otimização de lead, 10%.** Os candidatos são análogos de um composto
conhecido, similares ao treino por construção. Taxa maior que esta é sinal de
alerta sobre a adequação da série ao domínio do modelo, não um resultado a
aceitar.

**Descoberta, 30%.** Esqueletos novos; abstenção alta é o comportamento
correto. O trade-off está registrado: este teto preserva ~48 casos de teste por
classe, que o cálculo de poder classifica como **limítrofe**, não "utilizável".
A alternativa considerada foi 20% também para descoberta, que seria utilizável
(±12,9pp) ao custo de uma guarda de domínio menos permissiva. Escolheu-se 30%
para privilegiar a rejeição de compostos fora do domínio.

**Compromisso pré-registrado:** se a taxa observada tornar a avaliação
inconclusiva, isso é **reportado**. O teto não é aumentado depois de ver o
resultado.

### Aplicação por classe

Teto agregado esconderia abstenção alta na classe minoritária, que é
precisamente a capacidade que o produto promete — a mesma razão pela qual o
gate de quatro classes existe. O validador do registro recusa qualquer valor
diferente de `por_classe`.

### Um corte por configuração de ablation

A §4.3 compara quatro configurações. Cada uma tem acurácia diferente, logo
corte ótimo diferente. Sintonizar cada configuração no seu próprio corte,
exclusivamente na calibração e sob o teto aplicável ao caso de uso, compara
cada método no seu melhor — que é a comparação justa. Um corte compartilhado
favoreceria a configuração que por acaso lhe conviesse.

### O teto não é decisão livre

Abstenção remove compostos do estimador de acurácia entre não abstidos, que é a
métrica do critério de sucesso da §10.7. Com 340 por classe e fração de teste
de 0,20 há 68 compostos de teste por classe; acima de ~40% de abstenção o
intervalo de confiança passa de ±15pp e a demonstração de que o subconjunto
respondido é bom — o argumento inteiro de uma ferramenta que se abstém — fica
inconclusiva.

Sustentar tetos mais permissivos exigiria N maior: 530 por classe para 50%, 660
para 60%, 875 para 70%.

Os valores de 10% e 30% são **decisões de produto**, informadas por esse limite
de poder mas não derivadas dele. Não saem da distribuição conformal nem de
nenhuma sequência numérica.

### Por que ε = 0,02

É a granularidade **medida** do Tanimoto ECFP4 nesta série química, não um
número escolhido. O coeficiente é c/(a+b−c) com contagens inteiras de bits; com
28 a 39 bits ligados, o passo mínimo é da ordem de 1/50.

Medido em propranolol, atenolol, metoprolol, pindolol, isoprenalina e
salbutamol: passo entre 0,0161 e 0,0238, média 0,0196. Refinar o corte abaixo
disso mede discretização de fingerprint, não farmacologia.

### Objetivo e a restrição que o torna bem posto

"Maximizar acurácia entre não abstidos" é degenerado sozinho: um corte
severíssimo abstém de quase tudo e a acurácia entre os poucos restantes vai a
100%. O objetivo registrado é:

> maximizar acurácia entre não abstidos **sujeito a** taxa de fora-de-domínio ≤
> teto do caso de uso, **por classe**

### Regra de ramificação, pré-registrada

```
unimodal  -> busca de Fibonacci, conforme o plano (Kiefer, 1953)
monótona  -> Fibonacci NÃO se aplica; o corte sai por bisseção na fronteira
             que respeita o teto de abstenção
```

Acurácia entre não abstidos é plausivelmente **monótona crescente** no corte,
caso em que o máximo está na borda e a busca de Fibonacci é a ferramenta
errada. A grade grossa de cinco pontos existe para detectar isso.

Registrar o desvio antes é o que torna o pré-registro real — inclusive
admitindo que a justificação de Fibonacci pode não sobreviver ao contato com o
dado.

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

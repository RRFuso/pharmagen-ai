# Onde a sequência de Fibonacci entra no protocolo — e onde não entra

Documento de método. Complementa `README.md` (protocolo pré-registrado) e
`fase_a_limiares.toml` (registro de limiares).

A sequência de Fibonacci tem três usos candidatos neste protocolo. Dois são
defensáveis, um é rejeitado, e nenhum deles decide ordem de grandeza. O quadro
abaixo é o resumo; as seções seguintes dão a autoridade de cada linha.

| Uso candidato | Veredito | Autoridade |
| --- | --- | --- |
| Grade de amostragem progressiva (curva de aprendizado) | **Aceito** — como cronograma geométrico de razão ≈φ | Provost, Jensen & Oates (1999): eficiência assintótica de cronogramas geométricos |
| Busca do corte de fora-de-domínio | **Aceito sob condição** — só se a curva for unimodal | Kiefer (1953): otimalidade minimax para função unimodal |
| Valores de corte de similaridade de Tanimoto | **Rejeitado** | Jasial, Hu, Vogt & Bajorath (2016): não existem cortes de Tc universais |
| Magnitude do limiar do gate da Fase A | **Rejeitado** | Distribuição Beta da cobertura conformal |
| Tetos de fora-de-domínio (10% e 30%) | **Rejeitado** | Decisão de produto, informada pelo limite de poder do desenho |

---

## 1. O que decide a ordem de grandeza — e não é Fibonacci

O limiar mínimo de ligantes por classe funcional sai da exigência de cobertura
conformal da §10.7, não de nenhuma sequência.

O quantil conformal split usa o ⌈(n+1)(1−α)⌉-ésimo score de não conformidade.
Para existir, exige n ≥ 1/α − 1. Porque a plataforma precisa de cobertura
**condicional por classe** — cobertura marginal com agonista inverso raro se
satisfaz cobrindo apenas as classes comuns —, a exigência vale por classe.

A cobertura realizada é Beta-distribuída: com calibração n e nível nominal
1−α, tem-se C ~ Beta(n+1−k, k), com k = ⌊(n+1)α⌋.

| Exigência (α = 0,10) | n calibração por classe | N da classe, split 60/20/20 |
| --- | ---: | ---: |
| Piso matemático | 9 | 45 |
| Cobertura ±10 pp, confiança 95% | 14 | 70 |
| Cobertura ±5 pp, confiança 95% | 68 | 340 |
| Cobertura ±2 pp, confiança 95% | 558 | 2790 |

Fibonacci pode arredondar 340 para 377 — e arredondar para cima é a direção
conservadora, o que torna o arredondamento inócuo. O que Fibonacci **não** pode
fazer é produzir o 340. Qualquer redação que sugira o contrário é indefensável
na revisão da Fase B.

**Restrição adicional, não coberta por nenhuma sequência.** Scaffold split
agrupa por esqueleto de Bemis–Murcko, não por molécula. Como ligantes
aminérgicos compartilham amplamente a ariloxipropanolamina (§10.5), a classe
minoritária precisa de pelo menos k esqueletos distintos para k dobras, com
nenhum esqueleto carregando mais de 1/k da classe. Contagem de ligantes
suficiente com diversidade de esqueleto insuficiente é um limiar que **parece**
atendido.

O gate verifica isso: `minimo_esqueletos_classe_minoritaria` e
`maxima_fracao_por_esqueleto` são critérios registrados junto com os demais, e
reprovam uma contagem nominalmente suficiente cujos ligantes se concentram em
poucos esqueletos. Nenhuma proporção de Fibonacci participa dessa verificação —
o piso vem do número de dobras do split, e o teto é 1/k.

---

## 2. Uso aceito — cronograma geométrico de amostragem progressiva

### Fundamento

Provost, Jensen & Oates (1999) analisam amostragem progressiva — começar com
amostras pequenas e aumentá-las enquanto a acurácia melhora — e mostram que um
cronograma geométrico simples é eficiente em sentido assintótico. O argumento
é sobre ordem de grandeza desconhecida: sem palpite preciso do número correto
de exemplos, cronograma aritmético (passo fixo) exige um número desarrazoado de
iterações, enquanto o geométrico alcança rápido o tamanho apropriado.

Fibonacci é assintoticamente geométrica com razão φ = 1,618. Portanto ela
**pertence** à família que o resultado cobre.

### Custo da varredura, como múltiplo do custo do ajuste final

Para cronograma n_i = a·b^i, o custo total é limitado por b/(b−1) vezes o custo
do último ajuste.

| razão b | fator de custo | passos de 13 a 377 |
| ---: | ---: | ---: |
| 1,2 | 6,00 | 19 |
| 1,5 | 3,00 | 9 |
| φ = 1,618 | 2,62 | 7 |
| 2,0 | 2,00 | 5 |
| 3,0 | 1,50 | 4 |

### Grade adotada

13, 21, 34, 55, 89, 144, 233, 377 — subamostras da classe minoritária.

### Limite honesto desta justificação

O resultado de Provost et al. é de **eficiência assintótica de cronogramas
geométricos**, não de otimalidade de φ. Qualquer razão em aproximadamente
[1,5; 2,0] é igualmente defensável. A vantagem concreta de φ aqui é única e
modesta: os termos são inteiros, o que dispensa arredondar tamanho de amostra a
cada passo.

O protocolo não afirma que φ é ótimo para amostragem progressiva, porque não é
isso que a referência demonstra.

---

## 3. Uso rejeitado — valores de corte de similaridade de Tanimoto

### Por que é rejeitado

Jasial, Hu, Vogt & Bajorath (2016) são explícitos: valores de corte de
coeficiente de Tanimoto geralmente aplicáveis como indicador de similaridade de
atividade não existem, porque as distribuições de similaridade dependem da
classe de compostos e do fingerprint usado.

O corte de 0,85 que circula na área é específico de fingerprint Daylight, e
nasceu de observação empírica de que homologia relativamente alta é necessária
para ver similaridade de atividade biológica com aquele fingerprint. Com ECFP4
— o baseline de ligante deste projeto (§3.2) — o valor equivalente é
substancialmente menor.

Em consequência: o limiar de similaridade é quantidade **calibrada
empiricamente, por fingerprint e por classe química**. Impor proporções de
Fibonacci sobre ela substitui um número calibrado por um número arbitrário, e
o faz num ponto da literatura onde a inexistência de cortes universais está
publicada. O risco não é apenas o corte errado: é a perda de credibilidade do
protocolo inteiro, incluindo as partes corretas.

### O que o protocolo faz em lugar disso

A §10.5 exige reportar a distribuição de similaridade ao vizinho mais próximo
ao lado de toda métrica. As faixas de estratificação são definidas por
**quantis da distribuição empírica** do próprio conjunto de teste, não por
valores fixos:

- Faixas aproximadamente equipovoadas, para que cada faixa tenha compostos
  suficientes para um intervalo de confiança utilizável.
- Número de faixas fixado antes de ver o desempenho, junto com os demais
  parâmetros do protocolo (§5.1, item 5).
- A distribuição completa é publicada, não apenas as bordas das faixas.

Observação para evitar coincidência interpretada como fundamento: os pontos de
seção áurea 0,382 e 0,618 caem perto de faixas plausíveis de similaridade
ECFP4. Isso é coincidência numérica e não é usado como justificação em nenhum
ponto deste protocolo.

---

## 4. Uso aceito — busca de Fibonacci para o corte de fora-de-domínio

### Fundamento

Este é o único uso em que Fibonacci é **provadamente ótima**, e a autoridade é
Kiefer (1953), não Provost et al.

Kiefer descobriu e demonstrou ótima, em sentido minimax, a busca de Fibonacci:
para função unimodal de uma variável em intervalo finito, é a estratégia
sequencial mais eficiente de localizar o máximo. A otimalidade vale sob a
restrição de que o número total de avaliações seja fixado previamente.

### Onde se aplica neste protocolo

Ao **corte de fora-de-domínio** da §5.3 — o valor de similaridade ao vizinho
mais próximo abaixo do qual a predição é marcada como fora de domínio.

O objetivo a maximizar é a acurácia entre os não abstidos (§10.7). Ele é
plausivelmente unimodal no corte: corte baixo abstém de casos que o modelo
acertaria, corte alto admite casos fora de domínio, e existe um ponto
intermediário de máximo.

### ε = 0,02, medido e não escolhido

A janela de refinamento é a granularidade do próprio coeficiente. O Tanimoto é
c/(a+b−c) com contagens inteiras de bits; com 28 a 39 bits ligados, típico
desta série, o passo mínimo é da ordem de 1/50.

Medido em propranolol, atenolol, metoprolol, pindolol, isoprenalina e
salbutamol com ECFP4 de 2048 bits:

| Par | Tc | União | Passo |
| --- | ---: | ---: | ---: |
| propranolol × atenolol | 0,440 | 50 | 0,0200 |
| propranolol × pindolol | 0,644 | 45 | 0,0222 |
| atenolol × metoprolol | 0,622 | 45 | 0,0222 |
| atenolol × salbutamol | 0,167 | 60 | 0,0167 |
| isoprenalina × salbutamol | 0,452 | 42 | 0,0238 |

Passo médio 0,0196. Refinar o corte abaixo disso mede discretização de
fingerprint, não farmacologia.

Observação lateral que confirma a rejeição da seção 3: propranolol e atenolol,
dois β-bloqueadores da mesma série, dão Tc de 0,44 com ECFP4. O limiar de 0,85
herdado do fingerprint Daylight os chamaria de não relacionados. A dependência
de fingerprint não é abstrata — aparece na química deste próprio projeto.

### Orçamento de avaliações registrado

Cinco pontos na grade grossa, para verificar a forma da curva, mais nove na
busca de Fibonacci: **14 avaliações no total**, fixadas previamente — é a
condição sob a qual a otimalidade foi demonstrada.

### Economia de avaliações

Cada avaliação é um ciclo completo de treino, calibração conformal e avaliação
nos três splits. Avaliações necessárias para localizar o máximo numa janela de
largura ε no intervalo [0,1]:

| ε | grade uniforme | seção áurea | Fibonacci |
| ---: | ---: | ---: | ---: |
| 0,100 | 9 | 5 | 6 |
| 0,050 | 19 | 7 | 7 |
| 0,020 | 49 | 9 | 9 |
| 0,010 | 99 | 10 | 11 |
| 0,005 | 199 | 12 | 12 |

A grade uniforme cresce com 1/ε; Fibonacci cresce com log(1/ε).

### O objetivo precisa de restrição para existir

"Maximizar acurácia entre não abstidos" é degenerado sozinho: um corte
severíssimo abstém de quase tudo e a acurácia entre os poucos restantes vai a
100%. O objetivo registrado é

> maximizar acurácia entre não abstidos **sujeito a** taxa de abstenção ≤ teto

e o teto é decisão de produto, sem valor estatisticamente derivável. Estão
registrados dois tetos, por caso de uso e aplicados por classe: 10% para
otimização de lead e 30% para descoberta.

Nenhum dos dois sai de proporção de Fibonacci, da distribuição conformal ou de
qualquer derivação. São escolhas de produto, informadas pelo limite de poder do
desenho — acima de ~40% de abstenção o intervalo de confiança da acurácia entre
não abstidos passa de ±15pp e a avaliação deixa de sustentar a afirmação. O
limite restringe a faixa; não escolhe o ponto dentro dela.

### A regra de ramificação, e a admissão que ela carrega

Acurácia entre não abstidos é plausivelmente **monótona crescente** no corte:
corte mais severo deixa casos mais fáceis. Se for monótona, o máximo está na
borda da restrição, e **busca de Fibonacci é a ferramenta errada** — o problema
passa a ser cruzamento de limiar monótono, para o qual bisseção é ótima.

Pré-registrado antes de ver a curva:

```
unimodal  -> busca de Fibonacci (Kiefer, 1953)
monótona  -> bisseção na fronteira que respeita o teto de abstenção
```

Isto é o que torna o pré-registro real: ele admite, por escrito e antes do
dado, que a justificação de Fibonacci pode não sobreviver ao contato com a
curva. A grade grossa de cinco pontos existe exatamente para decidir isso, e a
decisão não é discricionária no momento da análise.

### Condições obrigatórias

1. **Verificar a forma antes de refinar.** Grade grossa de 5 pontos primeiro.
   Se a curva for multimodal ou dominada por ruído, a garantia de Kiefer não se
   aplica e a busca converge para ótimo local; o protocolo reporta a grade
   grossa e declara o corte por ela, sem refinamento. Se for monótona, aplica-se
   a bisseção acima.
2. **Número de avaliações fixado previamente**, porque é a condição sob a qual
   a otimalidade foi demonstrada.
3. **A busca roda apenas no conjunto de calibração.** O corte é fixado antes de
   o conjunto de teste ser tocado (§5.1, item 5). Buscar o corte no teste é
   sobreajuste silencioso, exatamente o que o pré-registro existe para impedir.

### Onde não se aplica

À pergunta "menor n que atinge desempenho alvo". Essa função é monótona, não
unimodal, e para cruzamento de limiar monótono a bisseção é ótima. Usar
Fibonacci ali seria aplicar o teorema fora de sua hipótese.

---

## 5. Redação para o manuscrito

Texto proposto, com as atribuições nos lugares corretos:

> A curva de aprendizado da classe minoritária foi levantada com cronograma de
> amostragem progressiva geométrico de razão aproximadamente φ (13, 21, 34, 55,
> 89, 144, 233, 377), apoiado na eficiência assintótica de cronogramas
> geométricos demonstrada por Provost, Jensen & Oates (1999); termos inteiros
> dispensam arredondamento de tamanho de amostra. O corte de fora-de-domínio
> foi localizado por busca de Fibonacci (Kiefer, 1953), ótima em sentido
> minimax para função unimodal com número de avaliações fixado previamente,
> após verificação de unimodalidade em grade grossa e usando exclusivamente o
> conjunto de calibração. As faixas de similaridade para estratificação de
> desempenho foram definidas por quantis da distribuição empírica de
> similaridade ao vizinho mais próximo, e não por valores fixos, uma vez que
> cortes de Tanimoto geralmente aplicáveis não existem (Jasial et al., 2016).
> Os limiares mínimos de rótulos por classe funcional derivam da distribuição
> Beta da cobertura conformal realizada, não do cronograma de amostragem.

A última frase é a mais importante das seis. Ela antecipa a objeção óbvia do
revisor — "vocês escolheram tamanhos de amostra por estética numérica?" — e a
responde antes de ser feita.

---

## 6. Atribuição correta

Confundir qual resultado pertence a quem é o erro que mais rápido custa
credibilidade, porque é verificável em trinta segundos.

| Afirmação | Autoria correta | Autoria incorreta frequente |
| --- | --- | --- |
| Cronograma geométrico de amostragem é assintoticamente eficiente | Provost, Jensen & Oates (1999) | — |
| Busca de Fibonacci é ótima em sentido minimax para função unimodal | **Kiefer (1953)** | atribuída a Provost et al. |
| Não existem cortes de Tanimoto universais para similaridade de atividade | Jasial, Hu, Vogt & Bajorath (2016) | — |
| Cobertura conformal realizada é Beta-distribuída | resultado padrão de conformal split | — |

Provost, Jensen & Oates **não** demonstram otimalidade de Fibonacci, e não
tratam de Fibonacci: tratam de cronogramas geométricos em geral. A otimalidade
é de Kiefer, para um problema diferente — busca de máximo, não dimensionamento
de amostra.

---

## 7. Referências

- Kiefer, J. (1953). Sequential minimax search for a maximum. *Proceedings of
  the American Mathematical Society*, 4(3), 502–506.
  DOI: 10.1090/S0002-9939-1953-0055639-3
- Provost, F., Jensen, D., & Oates, T. (1999). Efficient progressive sampling.
  *Proceedings of the 5th ACM SIGKDD International Conference on Knowledge
  Discovery and Data Mining*, 23–32.
- Jasial, S., Hu, Y., Vogt, M., & Bajorath, J. (2016). Activity-relevant
  similarity values for fingerprints and implications for similarity searching.
  *F1000Research*, 5:591. DOI: 10.12688/f1000research.8357.2

Verificadas em 29/11/2026. Antes da submissão, confirmar paginação e versão
contra as fontes primárias.

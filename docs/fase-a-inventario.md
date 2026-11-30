# Fase A — inventário de dados

**Esta fase precede qualquer código de modelagem.** Construir infraestrutura de modelo antes desta contagem é o erro mais caro disponível (Documento Mestre, "A decisão que antecede tudo").

A Fase 0 deste repositório é compatível com qualquer resultado da Fase A: nada do que foi construído presume que a hipótese central é verdadeira, e nada precisa ser desfeito se ela cair.

## Entrega da fase

Uma tabela de contagem, por alvo, de ligantes com dado funcional elegível segundo os critérios da §9.4, estratificada por:

- classe funcional (agonista total, parcial, antagonista neutro, agonista inverso)
- tipo de ensaio
- sistema de expressão
- espécie

Elegibilidade é verificável em código: `is_eligible_for_training()` em `backend/app/core/pharmacology_rules.py`. Registro sem espécie, sistema de expressão ou tipo de ensaio pode ser armazenado e exibido; não pode treinar.

## Alvos

- **Primário:** ADRB2 humano
- **Secundário:** ADRB1 humano (tarefa de seletividade)
- **Conjunto de transferência:** demais GPCRs aminérgicos de classe A com estruturas em ambos os estados e dado funcional disponível

## A ordem que torna o gate honesto

O número mínimo de ligantes por classe funcional precisa ser **fixado antes da contagem**, não depois. Limiar escolhido após ver o número é limiar ajustado ao resultado — a mesma falha que a §5.1, item 5, descreve para os cortes de classificação.

Registrar aqui, com data e assinatura, antes de contar:

```
Limiar mínimo de ligantes elegíveis na classe minoritária, por alvo: ______
Fixado em: ____ / ____ / ______
Por: ______________________
```

A derivação do número — e o lugar exato em que proporções de Fibonacci são
legítimas, que não é este — está em
`experiments/PHARMAGEN-001/metodologia-fibonacci.md`.

## Os cinco critérios do gate

| Critério | Exigência | Por quê |
| --- | --- | --- |
| `minimo_classe_minoritaria` | Ligantes distintos na classe menos povoada | Calibração conformal e teste por classe |
| `minimo_total_por_alvo` | Ligantes distintos no total | Massa mínima de treino |
| `minimo_artigos_distintos` | Artigos contribuindo rótulos | Split temporal (§10.5) |
| `minimo_esqueletos_classe_minoritaria` | Esqueletos de Bemis–Murcko distintos | Scaffold split (§10.5) |
| `maxima_fracao_por_esqueleto` | Teto de concentração num só esqueleto | Impede que uma dobra carregue a classe |

Os dois últimos existem porque contagem de ligantes não compensa esqueleto
concentrado: 20 agonistas inversos distribuídos em 1 esqueleto passam no
primeiro critério e tornam o scaffold split impossível. O limiar pareceria
atendido.

## Três coisas que a contagem ingênua errava

**Desduplicação (§9.3).** Ligantes são contados por InChIKey do parente, não por
identificador do ChEMBL: contraíons e solvatos são removidos, carga neutralizada
e tautômero canonizado, de modo que cloridrato e base livre colapsam num
ligante. A estereoquímica é **preservada** — R- e S-propranolol não são o mesmo
composto, e estereoquímica é campo obrigatório da §9.3. Forma de sal não é
informação farmacológica; configuração absoluta é.

**Conflito (§11.3).** Um ligante só conta para uma classe se todos os seus
registros elegíveis concordarem. Divergência não produz dois rótulos, produz
nenhum, e o ligante vai para a fila da Curation Console com as classes e os
artigos envolvidos.

**Falha fechada.** Sem a canonização química, o gate devolve `nao_verificavel`
em vez de um veredito. Contagem que não se consegue desduplicar não é contagem
conservadora: é contagem inflada por quantidade desconhecida.

## Gate de saída

Se o número de ligantes elegíveis na classe minoritária for insuficiente para validação com separação por scaffold, há três saídas, **nesta ordem**:

1. Estender ao conjunto de transferência aminérgico.
2. Reduzir T1 a problema binário (ativa / não ativa) e tratar eficácia por regressão contínua (T2).
3. Se nenhuma das duas resolver, **o projeto não segue na forma atual.**

A terceira saída precisa estar escrita para ser possível. Um projeto sem critério de parada não tem gate, tem inércia.

## Também na Fase A

- **Parecer de licença.** ChEMBL é CC-BY-SA 3.0; o share-alike incide sobre a base curada derivada e afeta diretamente a oferta Enterprise (§14.1). O parecer precede a promessa comercial, não a sucede.
- **Escopo reescrito** à luz da contagem.

## Como rodar

**O inventário não usa banco de dados.** Ele lê o registro de limiares, consulta
o ChEMBL, calcula e escreve dois arquivos. Não precisa de Docker, Postgres nem
Redis — só de Python, rede e o registro assinado.

```bash
bash scripts/assinar.sh "Seu Nome Completo"
git commit -am "Preenche a assinatura do registro da Fase A"
./.venv/bin/python -m curation.pipeline.fase_a
```

O `assinar.sh` escreve o bloco `[registro]` no lugar certo e **confere com o
parser** antes de terminar — editar à mão já colocou o valor dentro do
comentário uma vez, onde o TOML o ignora. O script não faz commit: a assinatura
é um ato de quem decide, e o commit é o que a registra.

Saída: `experiments/PHARMAGEN-001/relatorios/fase-a-inventario.md` e o `.json`.

Códigos de saída: `0` o gate passou, `1` não passou, `2` registro incompleto.

O relatório grava o commit git do arquivo de limiares e a data, de modo que a
ordem "limiar antes da contagem" fique **auditável** e não apenas afirmada.
Arquivo não comprometido ou com alteração pendente gera aviso explícito.

Saída: `experiments/PHARMAGEN-001/relatorios/fase-a-inventario.md` e o `.json` correspondente.

Códigos de saída: `0` o gate passou, `1` não passou, `2` limiar não registrado.

O relatório grava o commit git do arquivo de limiares e a data, de modo que a ordem "limiar antes da contagem" fique **auditável** e não apenas afirmada. Arquivo não comprometido ou com alteração pendente gera aviso explícito no relatório.

## Três camadas, não duas

O documento diz que registro sem espécie, sistema de expressão ou tipo de ensaio não treina (§9.4). Na prática, o ChEMBL fornece espécie e tipo de ensaio como campos estruturados, mas o sistema de expressão aparece — quando aparece — no texto livre da descrição do ensaio.

Extrair sistema de expressão por expressão regular é heurística, não curadoria. O inventário classifica cada registro em três camadas:

| Camada | Significado | Conta para o gate |
| --- | --- | --- |
| `elegivel` | Campos obrigatórios presentes como dado estruturado | **sim** |
| `pendente_curadoria` | Campo inferível do texto livre, aguardando juízo humano | não |
| `inelegivel` | Campo obrigatório ausente, sem sinal no texto | não |

O número da primeira camada decide o gate. O da segunda estima quanto trabalho de curadoria humana compraria quantos rótulos — informação de que o planejamento precisa, mas que não pode ser contada como rótulo hoje.

## O que o inventário descarta, e por quê

A harmonização de Emax exige a referência medida no mesmo artigo **e** no mesmo ensaio (§5.1, item 1). Registros sem essa referência não produzem rótulo harmonizado, e o relatório conta os descartes por motivo em vez de preenchê-los com conversão plausível.

Antagonistas sem sistema de atividade constitutiva mensurável aparecem como `antagonist_subtype_undetermined` e **ficam fora do gate**: sem esse dado não há como distinguir antagonismo neutro de agonismo inverso (§2.3). O tamanho desse grupo é, por si, um resultado — mede quanto do dado publicado não permite a distinção que o produto promete fazer.

## Faixas de corte usadas na contagem

As faixas que estratificam esta contagem são **provisórias** e estão em `curation/pipeline/elegibilidade.py`, impressas em todo relatório. Os limiares definitivos de classificação são fixados na Fase B e registrados no protocolo, antes do treino (§5.1, item 5). Contagem e classificação final são decisões separadas, e misturá-las é o atalho que a §5.1 descreve.

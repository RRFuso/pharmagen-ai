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

## Gate de saída

Se o número de ligantes elegíveis na classe minoritária for insuficiente para validação com separação por scaffold, há três saídas, **nesta ordem**:

1. Estender ao conjunto de transferência aminérgico.
2. Reduzir T1 a problema binário (ativa / não ativa) e tratar eficácia por regressão contínua (T2).
3. Se nenhuma das duas resolver, **o projeto não segue na forma atual.**

A terceira saída precisa estar escrita para ser possível. Um projeto sem critério de parada não tem gate, tem inércia.

## Também na Fase A

- **Parecer de licença.** ChEMBL é CC-BY-SA 3.0; o share-alike incide sobre a base curada derivada e afeta diretamente a oferta Enterprise (§14.1). O parecer precede a promessa comercial, não a sucede.
- **Escopo reescrito** à luz da contagem.

## Por que isto não é código ainda

Um script que raspa o ChEMBL e conta linhas é fácil de escrever e fácil de escrever errado. A contagem só vale se os critérios de elegibilidade e o limiar estiverem fixados antes, e se a harmonização de Emax contra agonista de referência (§5.1) estiver definida — senão o que se conta não é rótulo funcional comparável, é número.

Quando essas decisões estiverem registradas, o script de inventário entra em `curation/pipeline/`.

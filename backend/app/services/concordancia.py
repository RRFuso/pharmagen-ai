"""Concordância entre anotadores (kappa de Cohen).

Existe porque curador único não consegue medir a reprodutibilidade do próprio
juízo, e a reprodutibilidade do juízo de curadoria é o que um revisor de data
paper vai pedir. A tabela `curation_decisions` já marca anotação independente
com `is_double_annotation`; este módulo é o que transforma essa marca num
número reportável.

## Kappa indefinido é um estado real

Três situações em que o kappa não existe, e em nenhuma delas a resposta é zero:

- **Menos de dois itens pareados.** Não há o que medir.
- **Um único rótulo usado por ambos.** A concordância esperada por acaso é 1, o
  denominador é zero, e o kappa é indefinido mesmo com 100% de concordância
  observada. É o paradoxo clássico do kappa, e reportá-lo como 0 ou como 1
  seria mentir em direções opostas.
- **Anotadores sem item em comum.** Nada a pareaar.

Reportar "indefinido" com a razão é a única saída honesta. A alternativa —
devolver um número — produz um kappa que parece medida e não é.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

#: Faixas de leitura convencionais (Landis & Koch, 1977), declaradas para que a
#: interpretação não seja inventada caso a caso. São convenção de reporte, não
#: critério de aprovação: o limiar aceitável é decisão do protocolo.
FAIXAS = (
    (0.81, "quase perfeita"),
    (0.61, "substancial"),
    (0.41, "moderada"),
    (0.21, "razoavel"),
    (0.00, "leve"),
)


class MotivoIndefinido:
    ITENS_INSUFICIENTES = "menos_de_dois_itens_pareados"
    ROTULO_UNICO = "ambos_usaram_um_unico_rotulo"
    SEM_PAREAMENTO = "anotadores_sem_item_em_comum"


@dataclass(frozen=True, slots=True)
class Concordancia:
    """Resultado da medida de concordância."""

    itens_pareados: int
    concordancia_observada: float
    concordancia_esperada: float | None
    kappa: float | None
    motivo_indefinido: str | None
    leitura: str | None
    matriz: dict[str, dict[str, int]] = field(default_factory=dict)
    """Matriz de confusão entre anotadores, para inspeção do desacordo."""

    @property
    def definido(self) -> bool:
        return self.kappa is not None

    def as_dict(self) -> dict[str, Any]:
        return {
            "itens_pareados": self.itens_pareados,
            "concordancia_observada": round(self.concordancia_observada, 4),
            "concordancia_esperada": (
                round(self.concordancia_esperada, 4)
                if self.concordancia_esperada is not None
                else None
            ),
            "kappa": round(self.kappa, 4) if self.kappa is not None else None,
            "motivo_indefinido": self.motivo_indefinido,
            "leitura": self.leitura,
            "matriz": self.matriz,
        }


def _ler(kappa: float) -> str:
    for piso, rotulo in FAIXAS:
        if kappa >= piso:
            return rotulo
    return "nula ou pior que o acaso"


def _matriz(pares: list[tuple[str, str]]) -> dict[str, dict[str, int]]:
    rotulos = sorted({r for par in pares for r in par})
    contagem = Counter(pares)
    return {
        a: {b: contagem.get((a, b), 0) for b in rotulos} for a in rotulos
    }


def medir(pares: list[tuple[str, str]]) -> Concordancia:
    """Kappa de Cohen sobre pares (rótulo do anotador A, rótulo do anotador B).

    `pares` tem um elemento por item anotado em duplicata. A ordem dentro do
    par não altera o kappa.
    """
    if len(pares) < 2:
        return Concordancia(
            itens_pareados=len(pares),
            concordancia_observada=(
                1.0 if len(pares) == 1 and pares[0][0] == pares[0][1] else 0.0
            ),
            concordancia_esperada=None,
            kappa=None,
            motivo_indefinido=(
                MotivoIndefinido.SEM_PAREAMENTO
                if not pares
                else MotivoIndefinido.ITENS_INSUFICIENTES
            ),
            leitura=None,
            matriz=_matriz(pares),
        )

    n = len(pares)
    observada = sum(1 for a, b in pares if a == b) / n

    marginais_a = Counter(a for a, _ in pares)
    marginais_b = Counter(b for _, b in pares)
    rotulos = set(marginais_a) | set(marginais_b)
    esperada = sum(
        (marginais_a[r] / n) * (marginais_b[r] / n) for r in rotulos
    )

    if esperada >= 1.0:
        # Ambos usaram um único rótulo: o denominador do kappa é zero. Mesmo com
        # concordância observada de 100%, o kappa é indefinido.
        return Concordancia(
            itens_pareados=n,
            concordancia_observada=observada,
            concordancia_esperada=esperada,
            kappa=None,
            motivo_indefinido=MotivoIndefinido.ROTULO_UNICO,
            leitura=None,
            matriz=_matriz(pares),
        )

    kappa = (observada - esperada) / (1 - esperada)
    return Concordancia(
        itens_pareados=n,
        concordancia_observada=observada,
        concordancia_esperada=esperada,
        kappa=kappa,
        motivo_indefinido=None,
        leitura=_ler(kappa),
        matriz=_matriz(pares),
    )


def parear_decisoes(linhas: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Monta os pares a partir de decisões sobre o mesmo ensaio.

    Um item entra no pareamento quando tem exatamente uma decisão marcada como
    anotação independente e ao menos uma decisão de outro curador. Decisões do
    mesmo curador não pareiam: concordância consigo mesmo não é concordância
    entre anotadores.
    """
    por_ensaio: dict[str, list[dict[str, Any]]] = {}
    for linha in linhas:
        por_ensaio.setdefault(str(linha["assay_id"]), []).append(linha)

    pares: list[tuple[str, str]] = []
    for decisoes in por_ensaio.values():
        duplas = [d for d in decisoes if d.get("is_double_annotation")]
        primarias = [d for d in decisoes if not d.get("is_double_annotation")]
        if len(duplas) != 1 or not primarias:
            continue

        dupla = duplas[0]
        candidatas = [
            d for d in primarias if str(d["curator_user_id"]) != str(dupla["curator_user_id"])
        ]
        if not candidatas:
            continue

        # Mais recente entre as primárias de outro curador.
        primaria = max(candidatas, key=lambda d: d["decided_at"])
        pares.append((str(primaria["outcome"]), str(dupla["outcome"])))

    return pares

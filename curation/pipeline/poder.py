"""Poder estatístico implicado pelo desenho e pelos tetos de abstenção.

Existe por uma razão específica: o teto de abstenção não é decisão livre. Ele
remove compostos do estimador de acurácia entre os não abstidos, que é a
métrica do critério de sucesso da §10.7. Um teto permissivo demais torna
inconclusiva exatamente a demonstração que justifica uma ferramenta que se
abstém.

Este módulo **reporta** esse limite; não o impõe. Os tetos são decisões de
produto, registradas antes da análise. A regra pré-registrada é reportar a
avaliação como inconclusiva se a taxa observada levar a isso — nunca aumentar o
teto depois de ver o resultado.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

Z_95 = 1.96

#: Faixas de leitura do intervalo de confiança da acurácia entre não abstidos.
#: São convenções de relatório, declaradas para que a classificação não seja
#: inventada caso a caso.
LIMITE_UTILIZAVEL = 0.13
LIMITE_LIMITROFE = 0.17


def meia_largura_wilson(n: int, p: float = 0.5, z: float = Z_95) -> float:
    """Meia-largura do intervalo de Wilson.

    Wilson em vez do intervalo normal porque é honesto em n pequeno, que é
    precisamente o regime em que o teto de abstenção coloca a avaliação.
    """
    if n < 1:
        return 1.0
    centro_denominador = 1 + z * z / n
    raio = (z / centro_denominador) * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return raio


def classificar_poder(meia_largura: float) -> str:
    if meia_largura <= LIMITE_UTILIZAVEL:
        return "utilizavel"
    if meia_largura <= LIMITE_LIMITROFE:
        return "limitrofe"
    return "inconclusiva"


@dataclass(frozen=True, slots=True)
class PoderImplicado:
    """Poder da avaliação implicado por um teto de abstenção."""

    teto: float
    n_teste_por_classe: int
    n_efetivo: int
    meia_largura: float
    classificacao: str

    @property
    def disponibilidade_minima(self) -> float:
        """Proporção mínima de predições que permanece disponível."""
        return 1.0 - self.teto

    def as_dict(self) -> dict[str, float | int | str]:
        return {
            "teto": self.teto,
            "disponibilidade_minima": round(self.disponibilidade_minima, 4),
            "n_teste_por_classe": self.n_teste_por_classe,
            "n_efetivo": self.n_efetivo,
            "meia_largura_ic95": round(self.meia_largura, 4),
            "classificacao": self.classificacao,
        }


def poder_implicado(
    *, minimo_por_classe: int, fracao_teste: float, teto: float
) -> PoderImplicado:
    """Poder da acurácia entre não abstidos, no pior caso p = 0,5.

    `minimo_por_classe` é o limiar registrado do gate; `fracao_teste` vem do
    split registrado. O cálculo é o mesmo que fundamenta a faixa em que a
    decisão de produto pode viver.
    """
    n_teste = int(minimo_por_classe * fracao_teste)
    n_efetivo = max(1, round(n_teste * (1 - teto)))
    meia_largura = meia_largura_wilson(n_efetivo)
    return PoderImplicado(
        teto=teto,
        n_teste_por_classe=n_teste,
        n_efetivo=n_efetivo,
        meia_largura=meia_largura,
        classificacao=classificar_poder(meia_largura),
    )

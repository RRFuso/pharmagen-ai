"""Fixtures compartilhadas.

O registro de limiares completo vive aqui em um único lugar: duplicá-lo em cada
arquivo de teste faria com que um campo obrigatório novo passasse a ser
esquecido em metade dos testes.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from curation.pipeline.limiares import Limiares, carregar_limiares

#: Em CI, pular teste de integração é verde por omissão — esconde que a
#: verificação não aconteceu. Com esta variável em "1", a ausência de banco
#: deixa de ser motivo para pular e passa a ser falha.
EXIGIR_INTEGRACAO = "PHARMAGEN_EXIGIR_INTEGRACAO"


def pular_ou_falhar(motivo: str) -> None:
    """Pula no desenvolvimento; falha onde a integração é obrigatória."""
    import os

    if os.environ.get(EXIGIR_INTEGRACAO) == "1":
        pytest.fail(
            f"{motivo}\n\n{EXIGIR_INTEGRACAO}=1 exige que os testes de integração "
            "rodem. Pular aqui seria passar verde sem ter verificado."
        )
    pytest.skip(motivo)

TEMPLATE = """
[validacao]
fracao_treino = {fracao_treino}
fracao_calibracao = {fracao_calibracao}
fracao_teste = {fracao_teste}
dobras = {dobras}
alpha_conformal = {alpha_conformal}

[gate]
minimo_classe_minoritaria = {minoritaria}
minimo_total_por_alvo = {total}
minimo_artigos_distintos = {artigos}
minimo_esqueletos_classe_minoritaria = {esqueletos}
maxima_fracao_por_esqueleto = {fracao_esqueleto}

[fallback_t1_binario]
minimo_classe_minoritaria = {fallback_t1}

[fallback_t2_regressao]
minimo_total = {fallback_t2}

[dominio]
epsilon = {epsilon}
avaliacoes_grade_grossa = {grade_grossa}
avaliacoes_busca = {busca}
teto_fora_de_dominio_otimizacao = {teto_otimizacao}
teto_fora_de_dominio_descoberta = {teto_descoberta}
aplicacao_do_teto = "por_classe"
corte_por_configuracao_de_ablation = true
reportar_indisponibilidade_total = true
regra_ramificacao = "unimodal:fibonacci;monotona:bisseccao_no_teto_de_abstencao"
estimado_em = "calibracao"
congelado_antes_do_teste = true

[registro]
fixado_em = "2026-11-29"
fixado_por = "Rafael Rocco Fuso"
justificativa = "derivado da distribuicao Beta da cobertura conformal"

[alvos]
primario = "P07550"
secundario = "P08588"

[harmonizacao]
agonista_referencia = "isoprenaline"
agonista_referencia_sinonimos = ["isoproterenol"]
"""

PADROES: dict[str, object] = {
    "fracao_treino": 0.60,
    "fracao_calibracao": 0.20,
    "fracao_teste": 0.20,
    "dobras": 5,
    "alpha_conformal": 0.10,
    "minoritaria": 15,
    "total": 50,
    "artigos": 3,
    "esqueletos": 5,
    "fracao_esqueleto": 1.0,
    "fallback_t1": 15,
    "fallback_t2": 15,
    "epsilon": 0.02,
    "grade_grossa": 5,
    "busca": 9,
    "teto_otimizacao": 0.10,
    "teto_descoberta": 0.30,
}


def escrever_registro(destino: Path, **ajustes: object) -> Path:
    """Escreve um registro de limiares completo, com os ajustes pedidos."""
    valores = {**PADROES, **ajustes}
    destino.write_text(TEMPLATE.format(**valores), encoding="utf-8")
    return destino


@pytest.fixture
def limiares_de(tmp_path: Path) -> Callable[..., Limiares]:
    """Fábrica de limiares válidos, com campos sobrescrevíveis por teste."""

    def construir(**ajustes: object) -> Limiares:
        caminho = escrever_registro(tmp_path / "limiares.toml", **ajustes)
        return carregar_limiares(caminho)

    return construir


REGISTRO_DO_PROJETO = Path("experiments/PHARMAGEN-001/fase_a_limiares.toml")


@pytest.fixture
def registro_assinado() -> Limiares:
    """O registro real do projeto, se já estiver assinado.

    Pula com motivo enquanto o bloco [registro] estiver em branco. Um
    pré-registro sem assinatura não é um pré-registro, e os testes que afirmam
    coerência sobre ele estariam afirmando sobre algo que ainda não existe.

    Quem assina ativa a verificação: o commit da assinatura liga estes testes.
    """
    from curation.pipeline.limiares import LimiarNaoRegistrado

    try:
        return carregar_limiares(REGISTRO_DO_PROJETO)
    except LimiarNaoRegistrado as exc:
        pytest.skip(
            "Registro da Fase A ainda não assinado — "
            f"a coerência só é verificável depois da assinatura. Detalhe: {exc}"
        )

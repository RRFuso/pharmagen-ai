"""Regras científicas invioláveis, expressas como código executável.

O Documento Mestre lista regras que nenhuma camada da plataforma pode violar
(§2.3, §5.1, §11.4, §16). Regra escrita em prosa é regra que se perde na
primeira refatoração; aqui ela é testável.

Nada neste módulo prediz nada. Ele apenas impede que a plataforma afirme mais
do que a evidência sustenta.
"""

from __future__ import annotations

from enum import StrEnum

from backend.app.core.config import FORBIDDEN_RESULT_LABELS


class FunctionalClass(StrEnum):
    """Classes funcionais contempladas (§2.3).

    A ordem dos membros reflete o contínuo de eficácia intrínseca usado pela
    cabeça ordinal de T1 (§3.3) — não é alfabética e não deve ser reordenada.
    """

    INVERSE_AGONIST = "inverse_agonist"
    NEUTRAL_ANTAGONIST = "neutral_antagonist"
    ANTAGONIST_SUBTYPE_UNDETERMINED = "antagonist_subtype_undetermined"
    PARTIAL_AGONIST = "partial_agonist"
    FULL_AGONIST = "full_agonist"
    INCONCLUSIVE = "inconclusive"


#: Posição no contínuo de eficácia, para cálculo de erro ordinal (§10.6).
#: Confundir agonista total com parcial é erro pequeno; com agonista inverso,
#: é erro que custa um programa.
ORDINAL_POSITION: dict[FunctionalClass, int] = {
    FunctionalClass.INVERSE_AGONIST: 0,
    FunctionalClass.NEUTRAL_ANTAGONIST: 1,
    FunctionalClass.PARTIAL_AGONIST: 2,
    FunctionalClass.FULL_AGONIST: 3,
}


class MeasurementKind(StrEnum):
    """Grandezas experimentais aceitas (§2.1).

    Afinidade, potência e eficácia são grandezas distintas e nunca são
    intercambiáveis (§16).
    """

    KI = "Ki"
    KD = "Kd"
    IC50 = "IC50"
    EC50 = "EC50"
    EMAX = "Emax"


AFFINITY_MEASUREMENTS = frozenset({MeasurementKind.KI, MeasurementKind.KD})
POTENCY_MEASUREMENTS = frozenset({MeasurementKind.IC50, MeasurementKind.EC50})
EFFICACY_MEASUREMENTS = frozenset({MeasurementKind.EMAX})


class ScientificRuleViolation(ValueError):
    """Tentativa de produzir uma afirmação que a evidência não sustenta."""


def ordinal_error(predicted: FunctionalClass, observed: FunctionalClass) -> int:
    """Distância ordinal entre classes (§10.6).

    Levanta erro para classes sem posição no contínuo: `inconclusive` e
    `antagonist_subtype_undetermined` são respostas sobre o estado da evidência,
    não pontos na escala de eficácia, e não entram no cálculo.
    """
    for label in (predicted, observed):
        if label not in ORDINAL_POSITION:
            raise ScientificRuleViolation(
                f"{label} não tem posição no contínuo de eficácia e não entra em erro ordinal"
            )
    return abs(ORDINAL_POSITION[predicted] - ORDINAL_POSITION[observed])


def resolve_antagonist_subtype(*, has_measurable_basal_activity: bool) -> FunctionalClass:
    """Distingue antagonista neutro de agonista inverso — ou se recusa a distinguir.

    A distinção exige sistema com atividade constitutiva mensurável. Sem esse
    dado, a resposta é "antagonista, subtipo indeterminado" (§2.3). A plataforma
    nunca escolhe um dos dois por conveniência.
    """
    if not has_measurable_basal_activity:
        return FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED
    return FunctionalClass.NEUTRAL_ANTAGONIST


def is_eligible_for_training(
    *,
    species: str | None,
    expression_system: str | None,
    assay_type: str | None,
) -> bool:
    """Elegibilidade de um registro para treino de T1 e T2 (§9.4).

    Registro sem espécie, sistema de expressão ou tipo de ensaio pode ser
    armazenado e exibido; não pode treinar.
    """
    return all(bool(field and field.strip()) for field in (species, expression_system, assay_type))


def assert_no_automatic_ic50_to_ki(
    *,
    substrate_or_radioligand_concentration: float | None,
    known_kd: float | None,
) -> None:
    """Proíbe conversão automática de IC50 em Ki (§5.1, item 4).

    A conversão só é admissível com concentração de substrato ou radioligante e
    Kd conhecidos, e com os pressupostos registrados.
    """
    if substrate_or_radioligand_concentration is None or known_kd is None:
        raise ScientificRuleViolation(
            "Conversão IC50→Ki exige concentração de substrato/radioligante e Kd conhecidos, "
            "com pressupostos registrados (§5.1)"
        )


def normalize_emax(
    *,
    compound_emax: float,
    reference_agonist_emax: float,
    same_article: bool,
    same_assay: bool,
) -> float:
    """Normaliza Emax contra o agonista de referência (§5.1, item 1).

    A normalização só é válida dentro do mesmo artigo e do mesmo ensaio. Emax
    depende de reserva de receptor, sistema de expressão e leitura; cruzar
    fontes faz o modelo aprender o laboratório, não a farmacologia.
    """
    if not (same_article and same_assay):
        raise ScientificRuleViolation(
            "Emax só é normalizável contra referência do mesmo artigo e do mesmo ensaio (§5.1)"
        )
    if reference_agonist_emax == 0:
        raise ScientificRuleViolation("Emax do agonista de referência igual a zero: normalização indefinida")
    return compound_emax / reference_agonist_emax


def assert_label_is_permitted(label: str) -> None:
    """Bloqueia rótulos proibidos para resultado in silico (§11.4)."""
    if label.strip().lower() in FORBIDDEN_RESULT_LABELS:
        raise ScientificRuleViolation(
            f"'{label}' é rótulo proibido para resultado in silico (§11.4). "
            "Predição não é comprovação."
        )

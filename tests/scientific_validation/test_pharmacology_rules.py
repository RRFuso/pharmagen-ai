"""Validação das regras científicas invioláveis.

Estes testes não medem desempenho de modelo — não há modelo. Eles garantem que
a plataforma não consegue afirmar mais do que a evidência sustenta. Falha aqui
é bloqueio de release, não bug cosmético.
"""

from __future__ import annotations

import pytest

from backend.app.core.pharmacology_rules import (
    AFFINITY_MEASUREMENTS,
    EFFICACY_MEASUREMENTS,
    ORDINAL_POSITION,
    POTENCY_MEASUREMENTS,
    FunctionalClass,
    ScientificRuleViolation,
    assert_label_is_permitted,
    assert_no_automatic_ic50_to_ki,
    is_eligible_for_training,
    normalize_emax,
    ordinal_error,
    resolve_antagonist_subtype,
)

pytestmark = pytest.mark.scientific


class TestDistincaoEntreGrandezas:
    """Afinidade, potência e eficácia nunca são intercambiáveis (§16)."""

    def test_conjuntos_de_grandezas_sao_disjuntos(self) -> None:
        assert not AFFINITY_MEASUREMENTS & POTENCY_MEASUREMENTS
        assert not AFFINITY_MEASUREMENTS & EFFICACY_MEASUREMENTS
        assert not POTENCY_MEASUREMENTS & EFFICACY_MEASUREMENTS


class TestAntagonistaNeutroVersusAgonistaInverso:
    """A distinção exige atividade constitutiva mensurável (§2.3)."""

    def test_sem_atividade_basal_o_subtipo_fica_indeterminado(self) -> None:
        resultado = resolve_antagonist_subtype(has_measurable_basal_activity=False)
        assert resultado is FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED

    def test_com_atividade_basal_a_classe_e_declarada(self) -> None:
        resultado = resolve_antagonist_subtype(has_measurable_basal_activity=True)
        assert resultado is FunctionalClass.NEUTRAL_ANTAGONIST

    def test_nunca_escolhe_agonista_inverso_por_conveniencia(self) -> None:
        resultado = resolve_antagonist_subtype(has_measurable_basal_activity=False)
        assert resultado is not FunctionalClass.INVERSE_AGONIST


class TestContinuoOrdinal:
    """As classes são cortes num contínuo de eficácia, não categorias (§3.3)."""

    def test_ordem_do_continuo_preservada(self) -> None:
        assert (
            ORDINAL_POSITION[FunctionalClass.INVERSE_AGONIST]
            < ORDINAL_POSITION[FunctionalClass.NEUTRAL_ANTAGONIST]
            < ORDINAL_POSITION[FunctionalClass.PARTIAL_AGONIST]
            < ORDINAL_POSITION[FunctionalClass.FULL_AGONIST]
        )

    def test_erro_vizinho_e_menor_que_erro_oposto(self) -> None:
        erro_vizinho = ordinal_error(FunctionalClass.FULL_AGONIST, FunctionalClass.PARTIAL_AGONIST)
        erro_oposto = ordinal_error(FunctionalClass.FULL_AGONIST, FunctionalClass.INVERSE_AGONIST)
        assert erro_vizinho == 1
        assert erro_oposto == 3
        assert erro_oposto > erro_vizinho

    @pytest.mark.parametrize(
        "classe",
        [FunctionalClass.INCONCLUSIVE, FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED],
    )
    def test_respostas_sobre_a_evidencia_nao_entram_na_escala(self, classe: FunctionalClass) -> None:
        with pytest.raises(ScientificRuleViolation):
            ordinal_error(classe, FunctionalClass.FULL_AGONIST)


class TestElegibilidadeParaTreino:
    """Metadados experimentais obrigatórios (§9.4)."""

    def test_registro_completo_e_elegivel(self) -> None:
        assert is_eligible_for_training(
            species="Homo sapiens", expression_system="HEK293", assay_type="cAMP accumulation"
        )

    @pytest.mark.parametrize("campo_ausente", ["species", "expression_system", "assay_type"])
    def test_falta_de_qualquer_campo_impede_treino(self, campo_ausente: str) -> None:
        campos = {
            "species": "Homo sapiens",
            "expression_system": "HEK293",
            "assay_type": "cAMP accumulation",
        }
        campos[campo_ausente] = None
        assert not is_eligible_for_training(**campos)  # type: ignore[arg-type]

    def test_campo_em_branco_nao_conta_como_preenchido(self) -> None:
        assert not is_eligible_for_training(
            species="   ", expression_system="HEK293", assay_type="cAMP"
        )


class TestConversaoIC50ParaKi:
    """Proibida de forma automática (§5.1, item 4)."""

    def test_sem_pressupostos_a_conversao_e_recusada(self) -> None:
        with pytest.raises(ScientificRuleViolation):
            assert_no_automatic_ic50_to_ki(
                substrate_or_radioligand_concentration=None, known_kd=None
            )

    def test_com_pressupostos_registrados_a_conversao_e_admissivel(self) -> None:
        assert_no_automatic_ic50_to_ki(
            substrate_or_radioligand_concentration=1.0e-9, known_kd=2.5e-10
        )


class TestNormalizacaoDeEmax:
    """Emax só é comparável contra referência do mesmo artigo e ensaio (§5.1)."""

    def test_normalizacao_valida(self) -> None:
        assert normalize_emax(
            compound_emax=45.0,
            reference_agonist_emax=90.0,
            same_article=True,
            same_assay=True,
        ) == pytest.approx(0.5)

    @pytest.mark.parametrize(
        ("same_article", "same_assay"),
        [(False, True), (True, False), (False, False)],
    )
    def test_fontes_cruzadas_sao_recusadas(self, same_article: bool, same_assay: bool) -> None:
        with pytest.raises(ScientificRuleViolation):
            normalize_emax(
                compound_emax=45.0,
                reference_agonist_emax=90.0,
                same_article=same_article,
                same_assay=same_assay,
            )

    def test_referencia_zero_e_indefinida(self) -> None:
        with pytest.raises(ScientificRuleViolation):
            normalize_emax(
                compound_emax=45.0, reference_agonist_emax=0.0, same_article=True, same_assay=True
            )


class TestRotulosProibidos:
    """Predição nunca é apresentada como comprovação (§11.4)."""

    @pytest.mark.parametrize(
        "rotulo", ["validado", "Validated", " EFICAZ ", "seguro", "comprovado", "proven"]
    )
    def test_rotulos_proibidos_sao_bloqueados(self, rotulo: str) -> None:
        with pytest.raises(ScientificRuleViolation):
            assert_label_is_permitted(rotulo)

    @pytest.mark.parametrize("rotulo", ["predito", "inconclusivo", "fora de domínio", "observado"])
    def test_rotulos_honestos_passam(self, rotulo: str) -> None:
        assert_label_is_permitted(rotulo)

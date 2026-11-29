"""A interface não pode conceder o que a evidência não sustenta.

Testes da lógica da Console, sem banco. Três regras:

1. Confirmar sistema de expressão exige declarar o valor — aceitação tácita do
   candidato gravaria suposição da heurística como dado curado (§9.4).
2. Justificativa tem piso de conteúdo, não só de existência. 'ok' passa num
   CHECK de string não vazia e não permite refazer a curadoria (§11.3).
3. Base vazia é reportada como vazia, não como zeros que parecem resultado.
"""

from __future__ import annotations

from typing import Any

import pytest

from backend.app.schemas.curation import (
    MINIMO_JUSTIFICATIVA,
    AcaoCuradoria,
    TipoPendencia,
)
from backend.app.services.curation import (
    DecisaoInvalida,
    campos_ausentes,
    classificar_pendencia,
    montar_fila,
    montar_item,
    montar_progresso,
    validar_decisao,
)

pytestmark = pytest.mark.scientific

JUSTIFICATIVA = "Metodos do artigo confirmam HEK293 estavelmente transfectada."


def linha(**kwargs: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "11111111-1111-1111-1111-111111111111",
        "external_assay_id": "CHEMBL_A1",
        "description": "Agonist activity at human beta-2 in HEK293 by cAMP",
        "species": "Homo sapiens",
        "assay_type": "F",
        "expression_system": None,
        "expression_system_candidate": "HEK293",
        "expression_system_source": "heuristic_description",
        "basal_activity_measurable": None,
        "basal_activity_candidate": None,
        "eligible_for_training": False,
        "reference_external_id": "CHEMBL_DOC1",
        "reference_year": 2015,
        "medidas": 3,
    }
    base.update(kwargs)
    return base


class TestClassificacaoDaPendencia:
    def test_sistema_heuristico_vira_pendencia(self) -> None:
        assert classificar_pendencia(linha()) is TipoPendencia.SISTEMA_DE_EXPRESSAO

    def test_sem_candidato_nao_ha_o_que_julgar(self) -> None:
        """Campo ausente sem sinal no texto é inelegível, não pendente."""
        assert classificar_pendencia(linha(expression_system_candidate=None)) is None

    def test_atividade_basal_vira_pendencia_quando_ha_sinal(self) -> None:
        item = linha(
            expression_system="HEK293",
            expression_system_candidate=None,
            basal_activity_candidate=True,
        )
        assert classificar_pendencia(item) is TipoPendencia.ATIVIDADE_BASAL

    def test_sistema_tem_prioridade_sobre_atividade_basal(self) -> None:
        """Sistema destrava treino; atividade basal só decide o subtipo (§2.3)."""
        item = linha(basal_activity_candidate=True)
        assert classificar_pendencia(item) is TipoPendencia.SISTEMA_DE_EXPRESSAO

    def test_registro_completo_sai_da_fila(self) -> None:
        item = linha(expression_system="HEK293", basal_activity_measurable=True)
        assert classificar_pendencia(item) is None
        assert montar_item(item) is None

    @pytest.mark.parametrize("valor", [None, "", "   "])
    def test_campo_em_branco_conta_como_ausente(self, valor) -> None:
        assert "species" in campos_ausentes(linha(species=valor))


class TestOrdemDaFila:
    def test_sistema_antes_de_atividade_basal(self) -> None:
        fila = montar_fila(
            [
                linha(
                    id="a",
                    expression_system="HEK293",
                    expression_system_candidate=None,
                    basal_activity_candidate=True,
                ),
                linha(id="b"),
            ]
        )
        assert [i.tipo for i in fila] == [
            TipoPendencia.SISTEMA_DE_EXPRESSAO,
            TipoPendencia.ATIVIDADE_BASAL,
        ]

    def test_mais_medidas_primeiro(self) -> None:
        """Julgar um ensaio com muitas medidas destrava mais rótulos de uma vez."""
        fila = montar_fila([linha(id="a", medidas=2), linha(id="b", medidas=9)])
        assert [i.medidas for i in fila] == [9, 2]

    def test_fila_nao_traz_quem_nao_pede_decisao(self) -> None:
        fila = montar_fila([linha(expression_system="HEK293")])
        assert fila == []

    def test_item_carrega_a_origem_do_candidato(self) -> None:
        """O curador precisa ver que o valor veio de heurística, não de campo."""
        item = montar_item(linha())
        assert item is not None
        assert item.expression_system_source == "heuristic_description"
        assert item.eligible_for_training is False
        assert item.campos_ausentes == ["expression_system"]


class TestValidacaoDaDecisao:
    def _validar(self, **ajustes: Any) -> None:
        argumentos: dict[str, Any] = {
            "acao": AcaoCuradoria.CONFIRMAR,
            "justificativa": JUSTIFICATIVA,
            "tipo": TipoPendencia.SISTEMA_DE_EXPRESSAO,
            "valor_confirmado": "HEK293",
            "atividade_basal_confirmada": None,
        }
        argumentos.update(ajustes)
        validar_decisao(**argumentos)

    def test_decisao_completa_passa(self) -> None:
        self._validar()

    @pytest.mark.parametrize("texto", ["", "ok", "confirmado", "   sim   "])
    def test_justificativa_curta_e_recusada(self, texto: str) -> None:
        with pytest.raises(DecisaoInvalida, match="caracteres"):
            self._validar(justificativa=texto)

    def test_piso_da_justificativa_e_o_declarado_no_contrato(self) -> None:
        with pytest.raises(DecisaoInvalida):
            self._validar(justificativa="a" * (MINIMO_JUSTIFICATIVA - 1))
        self._validar(justificativa="a" * MINIMO_JUSTIFICATIVA)

    @pytest.mark.parametrize("valor", [None, "", "   "])
    def test_confirmar_sistema_exige_valor_declarado(self, valor) -> None:
        """Aceitação tácita do candidato gravaria suposição como dado curado."""
        with pytest.raises(DecisaoInvalida, match="valor que passa a ser oficial"):
            self._validar(valor_confirmado=valor)

    def test_confirmar_atividade_basal_exige_dizer_se_e_mensuravel(self) -> None:
        with pytest.raises(DecisaoInvalida, match="não se sabe"):
            self._validar(
                tipo=TipoPendencia.ATIVIDADE_BASAL,
                valor_confirmado=None,
                atividade_basal_confirmada=None,
            )

    def test_atividade_basal_falsa_e_decisao_valida(self) -> None:
        """'Medido e ausente' é diferente de 'não se sabe' (§2.3)."""
        self._validar(
            tipo=TipoPendencia.ATIVIDADE_BASAL,
            valor_confirmado=None,
            atividade_basal_confirmada=False,
        )

    @pytest.mark.parametrize(
        "acao", [AcaoCuradoria.REJEITAR, AcaoCuradoria.INCONCLUSIVO]
    )
    def test_rejeitar_e_inconclusivo_nao_exigem_valor(self, acao) -> None:
        """Inconclusivo é resposta válida e preferida à classificação forçada (§2.3)."""
        self._validar(acao=acao, valor_confirmado=None)

    @pytest.mark.parametrize(
        "acao", [AcaoCuradoria.REJEITAR, AcaoCuradoria.INCONCLUSIVO]
    )
    def test_mas_sempre_exigem_justificativa(self, acao) -> None:
        with pytest.raises(DecisaoInvalida):
            self._validar(acao=acao, valor_confirmado=None, justificativa="nao serve")


class TestProgressoHonesto:
    def test_base_vazia_e_declarada_vazia(self) -> None:
        """Zeros que parecem resultado são proibidos (§8.5)."""
        progresso = montar_progresso({})
        assert progresso.base_vazia is True
        assert progresso.ensaios_total == 0

    def test_base_com_dado_nao_e_vazia(self) -> None:
        progresso = montar_progresso({"ensaios_total": 4, "ligantes": 2})
        assert progresso.base_vazia is False

    def test_contagens_sao_repassadas_sem_estimativa(self) -> None:
        progresso = montar_progresso(
            {
                "ensaios_total": 10,
                "ensaios_elegiveis": 3,
                "ensaios_pendentes": 5,
                "ensaios_inelegiveis": 2,
                "ligantes": 7,
                "medidas": 21,
                "normalizacoes": 6,
                "conflitos_abertos": 2,
                "decisoes_registradas": 4,
                "decisoes_com_dupla_anotacao": 1,
            }
        )
        assert progresso.ensaios_elegiveis == 3
        assert progresso.medidas == 21
        assert progresso.cobertura_dupla_anotacao == pytest.approx(0.25)

    def test_cobertura_de_dupla_anotacao_zero_sem_decisao(self) -> None:
        """Curador único: a cobertura é 0 e a interface mostra isso como lacuna."""
        assert montar_progresso({}).cobertura_dupla_anotacao == 0.0

"""Kappa de Cohen, com os casos em que ele não existe.

O ponto destes testes não é a aritmética — é que kappa indefinido seja
reportado como indefinido. Devolver zero quando a concordância observada é 100%
mentiria para baixo; devolver um quando o acaso explica tudo mentiria para cima.
"""

from __future__ import annotations

import pytest

from backend.app.services.concordancia import (
    MotivoIndefinido,
    medir,
    parear_decisoes,
)

pytestmark = pytest.mark.scientific


class TestKappaCalculado:
    def test_concordancia_total_com_dois_rotulos(self) -> None:
        resultado = medir([("approved", "approved")] * 3 + [("rejected", "rejected")] * 3)
        assert resultado.kappa == pytest.approx(1.0)
        assert resultado.concordancia_observada == pytest.approx(1.0)
        assert resultado.leitura == "quase perfeita"

    def test_discordancia_total(self) -> None:
        resultado = medir([("approved", "rejected"), ("rejected", "approved")])
        assert resultado.kappa == pytest.approx(-1.0)
        assert resultado.concordancia_observada == 0.0

    def test_valor_conhecido(self) -> None:
        """4 itens, 3 concordâncias: po=0,75; pe=0,3125; kappa=0,636."""
        resultado = medir(
            [
                ("approved", "approved"),
                ("approved", "rejected"),
                ("rejected", "rejected"),
                ("inconclusive", "inconclusive"),
            ]
        )
        assert resultado.concordancia_observada == pytest.approx(0.75)
        assert resultado.kappa == pytest.approx(0.6364, abs=1e-4)
        assert resultado.leitura == "substancial"

    def test_ordem_do_par_nao_altera_o_kappa(self) -> None:
        pares = [("approved", "rejected"), ("rejected", "rejected"), ("approved", "approved")]
        invertidos = [(b, a) for a, b in pares]
        assert medir(pares).kappa == pytest.approx(medir(invertidos).kappa)

    def test_matriz_de_confusao_mostra_o_desacordo(self) -> None:
        resultado = medir([("approved", "rejected"), ("approved", "approved")])
        assert resultado.matriz["approved"]["rejected"] == 1
        assert resultado.matriz["approved"]["approved"] == 1


class TestKappaIndefinido:
    """Três estados em que o kappa não existe, e nenhum deles é zero."""

    def test_rotulo_unico_e_indefinido_apesar_de_100_por_cento(self) -> None:
        """O paradoxo do kappa: acaso explica tudo, denominador zera."""
        resultado = medir([("approved", "approved")] * 10)
        assert resultado.concordancia_observada == pytest.approx(1.0)
        assert resultado.kappa is None
        assert resultado.motivo_indefinido == MotivoIndefinido.ROTULO_UNICO
        assert resultado.definido is False

    def test_um_item_nao_sustenta_kappa(self) -> None:
        resultado = medir([("approved", "approved")])
        assert resultado.kappa is None
        assert resultado.motivo_indefinido == MotivoIndefinido.ITENS_INSUFICIENTES

    def test_sem_par_nenhum(self) -> None:
        resultado = medir([])
        assert resultado.kappa is None
        assert resultado.motivo_indefinido == MotivoIndefinido.SEM_PAREAMENTO

    def test_indefinido_nunca_vira_numero(self) -> None:
        for pares in ([], [("a", "a")], [("a", "a")] * 7):
            assert medir(pares).kappa is None
            assert medir(pares).leitura is None


class TestPareamentoDeDecisoes:
    def _decisao(self, **kw):
        base = {
            "assay_id": "A1",
            "curator_user_id": "U1",
            "outcome": "approved",
            "is_double_annotation": False,
            "decided_at": 1,
        }
        base.update(kw)
        return base

    def test_pareia_primaria_com_anotacao_independente(self) -> None:
        pares = parear_decisoes(
            [
                self._decisao(),
                self._decisao(curator_user_id="U2", outcome="rejected", is_double_annotation=True),
            ]
        )
        assert pares == [("approved", "rejected")]

    def test_mesmo_curador_nao_pareia(self) -> None:
        """Concordância consigo mesmo não é concordância entre anotadores."""
        pares = parear_decisoes(
            [
                self._decisao(),
                self._decisao(outcome="rejected", is_double_annotation=True),
            ]
        )
        assert pares == []

    def test_sem_anotacao_independente_nao_pareia(self) -> None:
        pares = parear_decisoes([self._decisao(), self._decisao(curator_user_id="U2")])
        assert pares == []

    def test_duas_anotacoes_independentes_nao_pareiam(self) -> None:
        """Mais de uma dupla no mesmo item: qual seria a referência? Nenhuma."""
        pares = parear_decisoes(
            [
                self._decisao(),
                self._decisao(curator_user_id="U2", is_double_annotation=True),
                self._decisao(curator_user_id="U3", is_double_annotation=True),
            ]
        )
        assert pares == []

    def test_usa_a_primaria_mais_recente(self) -> None:
        pares = parear_decisoes(
            [
                self._decisao(outcome="approved", decided_at=1),
                self._decisao(outcome="inconclusive", decided_at=5),
                self._decisao(
                    curator_user_id="U2", outcome="rejected", is_double_annotation=True
                ),
            ]
        )
        assert pares == [("inconclusive", "rejected")]

    def test_ensaios_distintos_geram_pares_distintos(self) -> None:
        pares = parear_decisoes(
            [
                self._decisao(assay_id="A1"),
                self._decisao(
                    assay_id="A1", curator_user_id="U2", is_double_annotation=True
                ),
                self._decisao(assay_id="A2", outcome="rejected"),
                self._decisao(
                    assay_id="A2",
                    curator_user_id="U2",
                    outcome="rejected",
                    is_double_annotation=True,
                ),
            ]
        )
        assert len(pares) == 2
        assert ("rejected", "rejected") in pares

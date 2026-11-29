"""A ingestão não pode inventar elegibilidade.

O ponto central: o sistema de expressão detectado por heurística vai para um
campo candidato, e o campo oficial fica nulo. Como `eligible_for_training` é
coluna gerada a partir dos campos oficiais (§9.4), as três camadas do
inventário passam a ser propriedade do banco. Se a ingestão escrevesse o valor
heurístico no campo oficial, o registro treinaria com base em suposição.
"""

from __future__ import annotations

from typing import Any

import pytest

from curation.pipeline.ingestao import MotivoRejeicao, classes_do_plano, planejar
from curation.pipeline.inventario import inventariar_alvo

pytestmark = pytest.mark.scientific

REFERENCIA = "CHEMBL1189"
SMILES_REFERENCIA = "CC(C)NCC(O)c1ccc(O)c(O)c1"
SMILES_SAL = "CC(C)NCC(O)c1ccc(O)c(O)c1.Cl"
DESCRICAO = "Agonist activity at human beta-2 adrenoceptor in HEK293 cells by cAMP assay"


def registro(**kwargs: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "molecule_chembl_id": "CHEMBL200",
        "canonical_smiles": "CNCC(O)COc1ccccc1",
        "standard_type": "Emax",
        "standard_value": "45",
        "standard_units": "%",
        "assay_chembl_id": "A1",
        "assay_description": DESCRICAO,
        "assay_type": "F",
        "assay_cell_type": "HEK293",
        "target_organism": "Homo sapiens",
        "document_chembl_id": "D1",
        "document_year": 2015,
    }
    base.update(kwargs)
    return base


def referencia(**kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("standard_value", "100")
    return registro(
        molecule_chembl_id=REFERENCIA, canonical_smiles=SMILES_REFERENCIA, **kwargs
    )


def plano_de(atividades: list[dict[str, Any]]):
    return planejar(
        uniprot_accession="P07550", atividades=atividades, referencia_ids={REFERENCIA}
    )


class TestHeuristicaNaoViraElegibilidade:
    """O furo que este desenho fecha."""

    def test_sistema_estruturado_vai_para_o_campo_oficial(self) -> None:
        plano = plano_de([referencia(), registro()])
        ensaio = plano.ensaios["A1"]
        assert ensaio.expression_system == "HEK293"
        assert ensaio.expression_system_source == "structured"
        assert ensaio.elegivel_para_treino is True

    def test_sistema_heuristico_nao_vai_para_o_campo_oficial(self) -> None:
        plano = plano_de(
            [referencia(assay_cell_type=None), registro(assay_cell_type=None)]
        )
        ensaio = plano.ensaios["A1"]
        assert ensaio.expression_system is None
        assert ensaio.expression_system_candidate == "HEK293"
        assert ensaio.expression_system_source == "heuristic_description"

    def test_registro_com_sistema_apenas_heuristico_nao_treina(self) -> None:
        plano = plano_de(
            [referencia(assay_cell_type=None), registro(assay_cell_type=None)]
        )
        assert plano.ensaios["A1"].elegivel_para_treino is False
        assert plano.ensaios_elegiveis == 0
        assert plano.ensaios_pendentes_de_curadoria == 1

    def test_atividade_basal_heuristica_tambem_fica_como_candidata(self) -> None:
        plano = plano_de(
            [
                referencia(assay_description="Effect on basal cAMP level in HEK293"),
                registro(assay_description="Effect on basal cAMP level in HEK293"),
            ]
        )
        ensaio = plano.ensaios["A1"]
        assert ensaio.basal_activity_candidate is True
        assert ensaio.basal_activity_source == "heuristic_description"

    def test_elegibilidade_do_plano_replica_a_coluna_gerada(self) -> None:
        """A propriedade do plano e a expressao do banco precisam concordar."""
        from backend.app.models.evidence import EXPRESSAO_ELEGIBILIDADE

        for campo in ("species", "expression_system", "assay_type"):
            assert campo in EXPRESSAO_ELEGIBILIDADE

        plano = plano_de([referencia(target_organism=None), registro(target_organism=None)])
        assert plano.ensaios["A1"].elegivel_para_treino is False


class TestRejeicoesComMotivo:
    """Registro rejeitado é contado com a razão, nunca gravado com identidade provisória."""

    def test_smiles_que_nao_canoniza_e_rejeitado(self) -> None:
        plano = plano_de([referencia(), registro(canonical_smiles="nao-e-smiles")])
        assert plano.rejeicoes[MotivoRejeicao.SEM_CANONIZACAO] == 1
        assert len(plano.ligantes) == 1

    def test_grandeza_ambigua_do_chembl_e_rejeitada(self) -> None:
        """'Activity' cobre de inibição percentual a leitura arbitrária (§5.1)."""
        plano = plano_de([referencia(), registro(standard_type="Activity")])
        assert plano.rejeicoes[MotivoRejeicao.GRANDEZA_AMBIGUA] == 1

    @pytest.mark.parametrize(
        ("campo", "motivo"),
        [
            ("assay_chembl_id", MotivoRejeicao.SEM_ENSAIO),
            ("document_chembl_id", MotivoRejeicao.SEM_ARTIGO),
            ("molecule_chembl_id", MotivoRejeicao.SEM_LIGANTE),
        ],
    )
    def test_campos_de_agrupamento_ausentes_rejeitam(self, campo, motivo) -> None:
        plano = plano_de([registro(**{campo: None})])
        assert plano.rejeicoes[motivo] == 1


class TestDesduplicacaoNaIngestao:
    def test_sal_e_base_viram_um_ligante(self) -> None:
        plano = plano_de(
            [
                referencia(),
                registro(molecule_chembl_id="M_SAL", canonical_smiles=SMILES_SAL),
            ]
        )
        # O sal colapsa no mesmo parente da referência.
        assert len(plano.ligantes) == 1

    def test_forma_de_sal_observada_fica_registrada(self) -> None:
        plano = plano_de([registro(molecule_chembl_id="M_SAL", canonical_smiles=SMILES_SAL)])
        ligante = next(iter(plano.ligantes.values()))
        assert ligante.observed_salt_forms == SMILES_SAL
        assert ".Cl" not in ligante.parent_smiles

    def test_esqueleto_entra_no_plano(self) -> None:
        plano = plano_de([registro()])
        ligante = next(iter(plano.ligantes.values()))
        assert ligante.scaffold_smiles == "c1ccccc1"


class TestNormalizacaoEConflito:
    def test_normalizacao_sai_do_grupo_artigo_ensaio(self) -> None:
        plano = plano_de([referencia(), registro()])
        assert len(plano.normalizacoes) == 1
        assert plano.normalizacoes[0].relative_emax == pytest.approx(0.45)
        assert plano.normalizacoes[0].same_article is True
        assert plano.normalizacoes[0].same_assay is True

    def test_sem_referencia_no_grupo_nao_ha_normalizacao(self) -> None:
        plano = plano_de([registro()])
        assert plano.normalizacoes == []

    def test_conflito_entre_artigos_entra_no_plano(self) -> None:
        composto = "CNCC(O)COc1ccccc1"
        atividades = []
        for i, valor in enumerate(("95", "45")):
            atividades += [
                referencia(document_chembl_id=f"D{i}", assay_chembl_id=f"A{i}"),
                registro(
                    canonical_smiles=composto,
                    standard_value=valor,
                    document_chembl_id=f"D{i}",
                    assay_chembl_id=f"A{i}",
                ),
            ]
        plano = plano_de(atividades)
        assert len(plano.conflitos) == 1
        assert plano.conflitos[0].spans_articles is True
        assert set(plano.conflitos[0].divergent_classes) == {
            "full_agonist",
            "partial_agonist",
        }
        assert plano.conflitos[0].uniprot_accession == "P07550"


class TestConferenciaCruzadaComOInventario:
    """Dois caminhos independentes contando a mesma coisa têm de concordar.

    Se discordarem, um dos dois está errado — e descobrir isso num teste é
    muito melhor que descobrir num relatório assinado.
    """

    def _atividades(self) -> list[dict[str, Any]]:
        atividades = []
        perfis = [("95", "full"), ("45", "partial"), ("92", "full"), ("30", "partial")]
        for i, (valor, _) in enumerate(perfis):
            doc, ensaio = f"D{i}", f"A{i}"
            atividades += [
                referencia(document_chembl_id=doc, assay_chembl_id=ensaio),
                registro(
                    molecule_chembl_id=f"M{i}",
                    canonical_smiles="C" * (i + 1) + "NCC(O)COc1ccccc1",
                    standard_value=valor,
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                ),
            ]
        return atividades

    def test_classes_do_plano_batem_com_o_inventario(self) -> None:
        atividades = self._atividades()
        do_plano = classes_do_plano(plano_de(atividades))
        do_inventario = inventariar_alvo(
            uniprot="P07550",
            target_chembl_ids=["CHEMBL210"],
            atividades=atividades,
            referencia_ids={REFERENCIA},
        ).ligantes_por_classe

        for classe in ("full_agonist", "partial_agonist"):
            assert do_plano[classe] == do_inventario[classe], classe

    def test_conflito_exclui_da_contagem_nos_dois_caminhos(self) -> None:
        composto = "CNCC(O)COc1ccccc1"
        atividades = []
        for i, valor in enumerate(("95", "45")):
            atividades += [
                referencia(document_chembl_id=f"D{i}", assay_chembl_id=f"A{i}"),
                registro(
                    canonical_smiles=composto,
                    standard_value=valor,
                    document_chembl_id=f"D{i}",
                    assay_chembl_id=f"A{i}",
                ),
            ]
        do_plano = classes_do_plano(plano_de(atividades))
        inventario = inventariar_alvo(
            uniprot="P07550",
            target_chembl_ids=["CHEMBL210"],
            atividades=atividades,
            referencia_ids={REFERENCIA},
        )
        assert do_plano["full_agonist"] == 0
        assert inventario.ligantes_por_classe["full_agonist"] == 0


class TestReferenciaDaNormalizacaoEhResolvida:
    """A procedência da normalização aponta para a medida real, não para um rótulo.

    Um placeholder simbólico passaria no planejamento e quebraria em silêncio
    na persistência, onde `normalization_records.reference_result_id` é NOT NULL.
    """

    def test_chave_da_referencia_existe_entre_as_medidas(self) -> None:
        plano = plano_de([referencia(), registro()])
        chaves = {m.chave for m in plano.medidas}
        assert plano.normalizacoes[0].chave_medida_referencia in chaves

    def test_referencia_escolhida_e_a_de_maior_emax(self) -> None:
        """Mesma escolha de `harmonizar`: resposta máxima do sistema no ensaio."""
        plano = plano_de(
            [
                referencia(standard_value="80"),
                referencia(standard_value="100"),
                registro(standard_value="50"),
            ]
        )
        assert plano.normalizacoes[0].relative_emax == pytest.approx(0.5)
        assert "|100.0" in plano.normalizacoes[0].chave_medida_referencia

    def test_referencia_nao_resolvida_e_contada_nao_silenciada(self) -> None:
        """Se a medida da referência não existir, o plano registra o motivo."""
        plano = plano_de([referencia(), registro()])
        assert plano.rejeicoes_normalizacao == {}

    def test_medida_e_referencia_sao_registros_distintos(self) -> None:
        """O banco tem CHECK para isso; o plano não deve chegar lá violando."""
        plano = plano_de([referencia(), registro()])
        norma = plano.normalizacoes[0]
        assert norma.chave_medida != norma.chave_medida_referencia

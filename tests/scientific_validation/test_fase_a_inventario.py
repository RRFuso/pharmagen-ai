"""Validação da regra de contagem da Fase A — sem rede.

A coleta precisa de ChEMBL; a contagem não. Essa separação existe para que a
regra que decide o destino do projeto seja verificável com fixtures locais, que
é onde ela deve ser verificada.
"""

from __future__ import annotations

from typing import Any

import pytest

from backend.app.core.pharmacology_rules import FunctionalClass
from curation.pipeline import inventario as modulo_inventario
from curation.pipeline.elegibilidade import (
    Camada,
    auditar_registro,
    classificar_classe_funcional,
    classificar_grandeza,
    detectar_sistema_expressao,
    tem_atividade_basal_mensuravel,
)
from curation.pipeline.harmonizacao import MotivoDescarte, harmonizar
from curation.pipeline.inventario import (
    Veredito,
    decidir_gate,
    inventariar_alvo,
)
from curation.pipeline.limiares import LimiarNaoRegistrado, carregar_limiares
from curation.pipeline.poder import poder_implicado
from tests.conftest import escrever_registro

pytestmark = pytest.mark.scientific

REFERENCIA = "CHEMBL1189"

#: Aneis distintos para controlar diversidade de esqueleto nas fixtures.
ANEIS = (
    "c1ccccc1",
    "c1ccc2ccccc2c1",
    "c1ccncc1",
    "c1ccc2[nH]ccc2c1",
    "c1ccsc1",
    "c1ccc2occc2c1",
)

SMILES_SAL = "CC(C)NCC(O)c1ccc(O)c(O)c1.Cl"
SMILES_BASE = "CC(C)NCC(O)c1ccc(O)c(O)c1"
SMILES_R = "CC(C)NC[C@H](O)c1ccc(O)c(O)c1"
SMILES_S = "CC(C)NC[C@@H](O)c1ccc(O)c(O)c1"


def smiles_distinto(indice: int, anel: int = 0) -> str:
    """Molécula única, com esqueleto de Bemis-Murcko escolhido pelo chamador."""
    return "C" * (indice + 1) + "NCC(O)CO" + ANEIS[anel % len(ANEIS)]


def atividade(**kwargs: Any) -> dict[str, Any]:
    """Registro de atividade no formato do ChEMBL, com defaults completos."""
    base: dict[str, Any] = {
        "molecule_chembl_id": "CHEMBL100",
        "canonical_smiles": "CC(C)NCC(O)c1ccc(O)c(O)c1",
        "standard_type": "Emax",
        "standard_value": "80",
        "standard_units": "%",
        "assay_chembl_id": "CHEMBL_A1",
        "assay_description": "Agonist activity at human beta-2 adrenoceptor expressed in HEK293 cells by cAMP assay",
        "assay_type": "F",
        "assay_cell_type": "HEK293",
        "target_organism": "Homo sapiens",
        "document_chembl_id": "CHEMBL_DOC1",
        "document_year": 2015,
    }
    base.update(kwargs)
    return base


# ------------------------------------------------------- camadas de elegibilidade


class TestCamadasDeElegibilidade:
    """Campo inferido de texto livre não é campo curado (§9.4)."""

    def test_campos_estruturados_completos_sao_elegiveis(self) -> None:
        assert auditar_registro(atividade()).camada is Camada.ELEGIVEL

    def test_sistema_so_no_texto_livre_fica_pendente_de_curadoria(self) -> None:
        registro = auditar_registro(atividade(assay_cell_type=None))
        assert registro.camada is Camada.PENDENTE_CURADORIA
        assert registro.sistema_expressao == "HEK293"
        assert registro.sistema_expressao_origem == "heuristica_descricao"

    def test_sem_sinal_de_sistema_em_lugar_nenhum_e_inelegivel(self) -> None:
        registro = auditar_registro(
            atividade(assay_cell_type=None, assay_description="Agonist activity at beta-2")
        )
        assert registro.camada is Camada.INELEGIVEL
        assert "sistema_expressao" in registro.campos_ausentes

    @pytest.mark.parametrize(
        ("campo", "esperado"),
        [("target_organism", "especie"), ("assay_type", "tipo_ensaio")],
    )
    def test_falta_de_campo_estruturado_obrigatorio_e_inelegivel(
        self, campo: str, esperado: str
    ) -> None:
        registro = auditar_registro(atividade(**{campo: None}))
        assert registro.camada is Camada.INELEGIVEL
        assert esperado in registro.campos_ausentes

    def test_avisos_do_chembl_sao_preservados_nao_descartados(self) -> None:
        registro = auditar_registro(
            atividade(data_validity_comment="Outside typical range", potential_duplicate=1)
        )
        assert len(registro.problemas) == 2


class TestClassificacaoDeGrandeza:
    """Afinidade, potência e eficácia são grandezas distintas (§16)."""

    @pytest.mark.parametrize(
        ("tipo", "grandeza"),
        [
            ("Emax", "eficacia"),
            ("Intrinsic activity", "eficacia"),
            ("EC50", "potencia"),
            ("IC50", "potencia"),
            ("Ki", "afinidade"),
            ("Kd", "afinidade"),
        ],
    )
    def test_tipos_conhecidos(self, tipo: str, grandeza: str) -> None:
        assert classificar_grandeza(tipo) == grandeza

    @pytest.mark.parametrize("tipo", ["Activity", "Effect", "Response"])
    def test_tipos_ambiguos_nao_contam_como_eficacia(self, tipo: str) -> None:
        """'Activity' no ChEMBL cobre desde percentual de inibição até leitura
        arbitrária. Tratá-lo como eficácia é o confundimento da §5.1."""
        assert classificar_grandeza(tipo) == "ambigua"


class TestHeuristicas:
    @pytest.mark.parametrize(
        ("descricao", "esperado"),
        [
            ("expressed in CHO-K1 cells", "CHO"),
            ("HEK 293 membranes", "HEK293"),
            ("COS-7 transfected cells", "COS-7"),
            ("Sf9 insect cell membranes", "Sf9"),
            ("rat tissue", None),
        ],
    )
    def test_deteccao_de_sistema_de_expressao(self, descricao: str, esperado: str | None) -> None:
        assert detectar_sistema_expressao(descricao) == esperado

    @pytest.mark.parametrize(
        "descricao",
        [
            "Inverse agonist activity against constitutive activity",
            "Effect on basal cAMP level",
            "agonist-independent receptor activity",
        ],
    )
    def test_sinais_de_atividade_basal(self, descricao: str) -> None:
        assert tem_atividade_basal_mensuravel(descricao)

    def test_ausencia_de_sinal_de_atividade_basal(self) -> None:
        assert not tem_atividade_basal_mensuravel("Agonist activity by cAMP accumulation")


# ------------------------------------------------------ classificação funcional


class TestClassificacaoFuncional:
    def test_sem_emax_relativo_a_resposta_e_inconclusiva(self) -> None:
        """Não há classe funcional a inferir de afinidade ou potência (§16)."""
        assert (
            classificar_classe_funcional(emax_relativo=None, atividade_basal_mensuravel=True)
            is FunctionalClass.INCONCLUSIVE
        )

    @pytest.mark.parametrize(
        ("emax", "esperado"),
        [
            (1.0, FunctionalClass.FULL_AGONIST),
            (0.85, FunctionalClass.FULL_AGONIST),
            (0.5, FunctionalClass.PARTIAL_AGONIST),
            (0.25, FunctionalClass.PARTIAL_AGONIST),
        ],
    )
    def test_agonismo(self, emax: float, esperado: FunctionalClass) -> None:
        assert (
            classificar_classe_funcional(
                emax_relativo=emax, atividade_basal_mensuravel=False
            )
            is esperado
        )

    def test_emax_negativo_com_atividade_basal_e_agonista_inverso(self) -> None:
        assert (
            classificar_classe_funcional(emax_relativo=-0.3, atividade_basal_mensuravel=True)
            is FunctionalClass.INVERSE_AGONIST
        )

    def test_emax_negativo_sem_atividade_basal_fica_indeterminado(self) -> None:
        """A distinção exige sistema com atividade constitutiva (§2.3)."""
        assert (
            classificar_classe_funcional(emax_relativo=-0.3, atividade_basal_mensuravel=False)
            is FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED
        )

    def test_emax_nulo_sem_atividade_basal_fica_indeterminado(self) -> None:
        assert (
            classificar_classe_funcional(emax_relativo=0.02, atividade_basal_mensuravel=False)
            is FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED
        )

    def test_emax_nulo_com_atividade_basal_e_antagonista_neutro(self) -> None:
        assert (
            classificar_classe_funcional(emax_relativo=0.02, atividade_basal_mensuravel=True)
            is FunctionalClass.NEUTRAL_ANTAGONIST
        )


# --------------------------------------------------------------- harmonização


class TestHarmonizacao:
    def test_normaliza_contra_referencia_do_mesmo_artigo_e_ensaio(self) -> None:
        registros = [
            auditar_registro(atividade(molecule_chembl_id=REFERENCIA, standard_value="100")),
            auditar_registro(atividade(molecule_chembl_id="CHEMBL200", standard_value="40")),
        ]
        resultado = harmonizar(registros, referencia_ids={REFERENCIA})

        assert len(resultado.harmonizados) == 1
        assert resultado.harmonizados[0].emax_relativo == pytest.approx(0.4)
        assert resultado.grupos_com_referencia == 1

    def test_grupo_sem_referencia_e_descartado_nao_estimado(self) -> None:
        registros = [auditar_registro(atividade(molecule_chembl_id="CHEMBL200"))]
        resultado = harmonizar(registros, referencia_ids={REFERENCIA})

        assert resultado.harmonizados == []
        assert resultado.grupos_sem_referencia == 1
        assert resultado.descartes[MotivoDescarte.SEM_REFERENCIA_NO_GRUPO] == 1

    def test_referencia_de_outro_artigo_nao_serve(self) -> None:
        """Cruzar artigos faz o modelo aprender o laboratório (§5.1)."""
        registros = [
            auditar_registro(
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    standard_value="100",
                    document_chembl_id="CHEMBL_DOC_OUTRO",
                )
            ),
            auditar_registro(atividade(molecule_chembl_id="CHEMBL200", standard_value="40")),
        ]
        resultado = harmonizar(registros, referencia_ids={REFERENCIA})
        assert resultado.harmonizados == []

    def test_referencia_de_outro_ensaio_nao_serve(self) -> None:
        registros = [
            auditar_registro(
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    standard_value="100",
                    assay_chembl_id="CHEMBL_A_OUTRO",
                )
            ),
            auditar_registro(atividade(molecule_chembl_id="CHEMBL200", standard_value="40")),
        ]
        resultado = harmonizar(registros, referencia_ids={REFERENCIA})
        assert resultado.harmonizados == []

    def test_unidades_divergentes_sao_descartadas(self) -> None:
        registros = [
            auditar_registro(atividade(molecule_chembl_id=REFERENCIA, standard_value="100")),
            auditar_registro(
                atividade(
                    molecule_chembl_id="CHEMBL200", standard_value="40", standard_units="nM"
                )
            ),
        ]
        resultado = harmonizar(registros, referencia_ids={REFERENCIA})
        assert resultado.descartes[MotivoDescarte.UNIDADES_DIVERGENTES] == 1

    def test_registros_de_potencia_nao_entram_na_harmonizacao_de_emax(self) -> None:
        registros = [
            auditar_registro(atividade(molecule_chembl_id=REFERENCIA, standard_value="100")),
            auditar_registro(
                atividade(
                    molecule_chembl_id="CHEMBL200", standard_type="EC50", standard_value="12"
                )
            ),
        ]
        resultado = harmonizar(registros, referencia_ids={REFERENCIA})
        assert resultado.harmonizados == []


# ------------------------------------------------------------- inventário e gate


def _inventario_sintetico(
    n_por_classe: dict[str, int],
    artigos: int = 5,
    n_esqueletos: int = 6,
    camada_pendente: bool = False,
):
    """Monta um inventário a partir de contagens desejadas, com dados completos.

    `n_esqueletos` controla a diversidade de esqueleto: com 1, toda a classe
    compartilha um único esqueleto de Bemis-Murcko.
    """
    registros: list[dict[str, Any]] = []
    contador = 0

    perfis = {
        "full_agonist": ("95", False),
        "partial_agonist": ("45", False),
        "neutral_antagonist": ("1", True),
        "inverse_agonist": ("-30", True),
    }

    for indice, (classe, quantidade) in enumerate(n_por_classe.items()):
        valor, basal = perfis[classe]
        for i in range(quantidade):
            doc = f"CHEMBL_DOC{i % artigos}"
            ensaio = f"CHEMBL_A{indice}_{i % artigos}"
            descricao = (
                "Activity at human beta-2 adrenoceptor in HEK293 cells, basal cAMP measured"
                if basal
                else "Agonist activity at human beta-2 adrenoceptor in HEK293 cells by cAMP"
            )
            extra = {"assay_cell_type": None} if camada_pendente else {}
            registros.append(
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    canonical_smiles=SMILES_BASE,
                    standard_value="100",
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                    assay_description=descricao,
                    **extra,
                )
            )
            registros.append(
                atividade(
                    molecule_chembl_id=f"CHEMBL_M{contador}",
                    canonical_smiles=smiles_distinto(contador, anel=i % n_esqueletos),
                    standard_value=valor,
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                    assay_description=descricao,
                    **extra,
                )
            )
            contador += 1

    return inventariar_alvo(
        uniprot="P07550",
        target_chembl_ids=["CHEMBL210"],
        atividades=registros,
        referencia_ids={REFERENCIA},
    )


class TestInventario:
    def test_conta_ligantes_distintos_por_classe(self) -> None:
        inventario = _inventario_sintetico(
            {
                "full_agonist": 12,
                "partial_agonist": 8,
                "neutral_antagonist": 5,
                "inverse_agonist": 3,
            }
        )
        assert inventario.ligantes_por_classe["full_agonist"] == 12
        assert inventario.ligantes_por_classe["partial_agonist"] == 8
        assert inventario.ligantes_por_classe["neutral_antagonist"] == 5
        assert inventario.ligantes_por_classe["inverse_agonist"] == 3

    def test_identifica_a_classe_minoritaria(self) -> None:
        inventario = _inventario_sintetico(
            {
                "full_agonist": 12,
                "partial_agonist": 8,
                "neutral_antagonist": 5,
                "inverse_agonist": 3,
            }
        )
        nome, quantidade = inventario.classe_minoritaria()
        assert nome == "inverse_agonist"
        assert quantidade == 3

    def test_classe_ausente_conta_zero_e_pode_ser_a_minoritaria(self) -> None:
        """Classe sem nenhum rótulo é o pior caso do gate, não um caso omisso."""
        inventario = _inventario_sintetico({"full_agonist": 30, "partial_agonist": 20})
        nome, quantidade = inventario.classe_minoritaria()
        assert quantidade == 0
        assert nome in {"neutral_antagonist", "inverse_agonist"}

    def test_pendentes_de_curadoria_nao_entram_na_contagem_elegivel(self) -> None:
        registros = [
            atividade(
                molecule_chembl_id=REFERENCIA,
                canonical_smiles=SMILES_BASE,
                standard_value="100",
                assay_cell_type=None,
            ),
            atividade(
                molecule_chembl_id="CHEMBL200",
                canonical_smiles=smiles_distinto(0),
                standard_value="90",
                assay_cell_type=None,
            ),
        ]
        inventario = inventariar_alvo(
            uniprot="P07550",
            target_chembl_ids=["CHEMBL210"],
            atividades=registros,
            referencia_ids={REFERENCIA},
        )
        assert inventario.ligantes_por_classe["full_agonist"] == 0
        assert inventario.ligantes_por_classe_com_pendentes["full_agonist"] == 1


class TestGate:
    """O gate é mecânico: o limiar foi fixado antes, a função só compara."""

    def test_segue_quando_os_tres_limiares_sao_atingidos(self, limiares_de) -> None:
        inventario = _inventario_sintetico(
            {
                "full_agonist": 40,
                "partial_agonist": 30,
                "neutral_antagonist": 25,
                "inverse_agonist": 20,
            }
        )
        limiares = limiares_de()
        veredito, _ = decidir_gate([inventario], limiares)
        assert veredito == Veredito.SEGUE

    def test_classe_minoritaria_insuficiente_nao_passa(self, limiares_de) -> None:
        inventario = _inventario_sintetico(
            {
                "full_agonist": 40,
                "partial_agonist": 30,
                "neutral_antagonist": 25,
                "inverse_agonist": 4,
            }
        )
        limiares = limiares_de()
        veredito, justificativa = decidir_gate([inventario], limiares)

        assert veredito == Veredito.ESTENDER_AO_CONJUNTO_AMINERGICO
        assert any("inverse_agonist" in linha for linha in justificativa)

    def test_justificativa_nomeia_as_tres_saidas_inclusive_a_de_parada(
        self, limiares_de
    ) -> None:
        """A terceira saída precisa estar escrita para ser possível (§10.3)."""
        inventario = _inventario_sintetico({"full_agonist": 2})
        limiares = limiares_de()
        _, justificativa = decidir_gate([inventario], limiares)

        texto = " ".join(justificativa)
        assert "não segue na forma atual" in texto
        assert "binário" in texto
        assert "aminérgico" in texto

    def test_poucos_artigos_inviabilizam_split_temporal(self, limiares_de) -> None:
        inventario = _inventario_sintetico(
            {
                "full_agonist": 40,
                "partial_agonist": 30,
                "neutral_antagonist": 25,
                "inverse_agonist": 20,
            },
            artigos=2,
        )
        limiares = limiares_de(artigos=10)
        _, justificativa = decidir_gate([inventario], limiares)
        assert any("artigos distintos" in linha for linha in justificativa)


class TestRecusaSemLimiarRegistrado:
    """O inventário não roda antes de o limiar ser fixado (§10.3)."""

    def test_limiar_ausente_recusa_execucao(self, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            "minimo_classe_minoritaria = 15", "# minimo_classe_minoritaria = 15", 1
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="minimo_classe_minoritaria"):
            carregar_limiares(caminho)

    def test_arquivo_malformado_nao_vaza_traceback_do_parser(self, tmp_path) -> None:
        caminho = tmp_path / "limiares.toml"
        caminho.write_text("[gate]\nminimo_classe_minoritaria = null\n", encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="malformado"):
            carregar_limiares(caminho)

    def test_registro_do_projeto_carrega_e_e_coerente(self, registro_assinado) -> None:
        """Coerência interna do registro — só verificável depois de assinado.

        Enquanto o bloco [registro] estiver em branco, este teste é PULADO com
        o motivo: um pré-registro sem assinatura não é um pré-registro, e
        afirmar coerência sobre ele seria afirmar sobre algo que não existe.

        A consequência é deliberada: o commit da assinatura **ativa** a
        verificação das decisões de quem assinou.
        """
        limiares = registro_assinado

        assert limiares.fixado_por
        # 340 x 0,20 = 68, que e a exigencia de onde o 340 saiu.
        assert (
            limiares.validacao.calibracao_implicada(limiares.minimo_classe_minoritaria) == 68
        )
        assert limiares.dominio.aplicacao_do_teto == "por_classe"
        assert limiares.dominio.tetos == {
            "otimizacao_de_lead": 0.10,
            "descoberta": 0.30,
        }

    def test_registro_sem_assinatura_recusa_execucao(self, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            'fixado_em = "2026-11-29"', 'fixado_em = ""'
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="fixado_em"):
            carregar_limiares(caminho)

    @pytest.mark.parametrize("valor", [0, -5, 1.5, True, "quinze"])
    def test_limiar_invalido_recusa_execucao(self, valor: object, tmp_path) -> None:
        caminho = tmp_path / "limiares.toml"
        literal = f'"{valor}"' if isinstance(valor, str) else str(valor).lower()
        caminho.write_text(
            f"[gate]\nminimo_classe_minoritaria = {literal}\n", encoding="utf-8"
        )
        with pytest.raises(LimiarNaoRegistrado):
            carregar_limiares(caminho)


# ------------------------------------------- furo 1: desduplicacao (§9.3)


class TestDesduplicacao:
    """Contar identificador do ChEMBL infla o numero que decide o gate (§9.3)."""

    def _contar(self, smiles_por_composto: list[tuple[str, str]]):
        registros = [
            atividade(
                molecule_chembl_id=REFERENCIA,
                canonical_smiles=SMILES_BASE,
                standard_value="100",
            )
        ]
        registros += [
            atividade(
                molecule_chembl_id=chembl_id,
                canonical_smiles=smiles,
                standard_value="95",
            )
            for chembl_id, smiles in smiles_por_composto
        ]
        return inventariar_alvo(
            uniprot="P07550",
            target_chembl_ids=["CHEMBL210"],
            atividades=registros,
            referencia_ids={REFERENCIA},
        )

    def test_sal_e_base_livre_contam_como_um_ligante(self) -> None:
        """Cloridrato e base livre sao o mesmo principio ativo."""
        inventario = self._contar(
            [("CHEMBL_SAL", SMILES_SAL), ("CHEMBL_BASE", SMILES_BASE)]
        )
        assert inventario.ligantes_por_classe["full_agonist"] == 1

    def test_identificadores_distintos_da_mesma_estrutura_nao_duplicam(self) -> None:
        inventario = self._contar(
            [("CHEMBL_A", smiles_distinto(0)), ("CHEMBL_B", smiles_distinto(0))]
        )
        assert inventario.ligantes_por_classe["full_agonist"] == 1

    def test_estereoisomeros_contam_separado(self) -> None:
        """R- e S-propranolol nao sao o mesmo composto farmacologicamente.

        Forma de sal nao e informacao farmacologica; configuracao absoluta e.
        """
        inventario = self._contar([("CHEMBL_R", SMILES_R), ("CHEMBL_S", SMILES_S)])
        assert inventario.ligantes_por_classe["full_agonist"] == 2

    def test_smiles_que_nao_canoniza_nao_conta_como_ligante(self) -> None:
        """Ligante que nao se canoniza e ligante que nao se garante unico."""
        inventario = self._contar(
            [("CHEMBL_OK", smiles_distinto(0)), ("CHEMBL_LIXO", "nao-e-smiles")]
        )
        assert inventario.ligantes_por_classe["full_agonist"] == 1
        assert inventario.registros_sem_canonizacao == 1

    def test_smiles_ausente_nao_conta_como_ligante(self) -> None:
        inventario = self._contar([("CHEMBL_SEM", None)])
        assert inventario.ligantes_por_classe["full_agonist"] == 0
        assert inventario.registros_sem_canonizacao == 1


# --------------------------------- furo 2: conflito entre artigos (§11.3)


class TestConflitoEntreArtigos:
    """Rotulo em conflito nao e rotulo ate a curadoria decidir (§11.3)."""

    def _com_conflito(self, valor_a: str, valor_b: str, mesmo_artigo: bool = False):
        composto = smiles_distinto(0)
        registros = []
        for indice, valor in enumerate((valor_a, valor_b)):
            doc = "CHEMBL_DOC1" if mesmo_artigo else f"CHEMBL_DOC{indice}"
            ensaio = f"CHEMBL_A{indice}"
            registros += [
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    canonical_smiles=SMILES_BASE,
                    standard_value="100",
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                ),
                atividade(
                    molecule_chembl_id="CHEMBL_X",
                    canonical_smiles=composto,
                    standard_value=valor,
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                ),
            ]
        return inventariar_alvo(
            uniprot="P07550",
            target_chembl_ids=["CHEMBL210"],
            atividades=registros,
            referencia_ids={REFERENCIA},
        )

    def test_classes_divergentes_ficam_fora_da_contagem(self) -> None:
        """Divergencia nao produz dois rotulos; produz nenhum."""
        inventario = self._com_conflito("95", "45")  # total vs parcial
        assert inventario.ligantes_por_classe["full_agonist"] == 0
        assert inventario.ligantes_por_classe["partial_agonist"] == 0
        assert inventario.conflitos_total == 1

    def test_conflito_entre_artigos_e_sinalizado_como_tal(self) -> None:
        inventario = self._com_conflito("95", "45")
        assert inventario.conflitos_entre_artigos == 1
        assert inventario.conflitos[0]["entre_artigos"] is True
        assert set(inventario.conflitos[0]["classes"]) == {"full_agonist", "partial_agonist"}

    def test_divergencia_dentro_do_mesmo_artigo_tambem_e_conflito(self) -> None:
        inventario = self._com_conflito("95", "45", mesmo_artigo=True)
        assert inventario.conflitos_total == 1
        assert inventario.conflitos_entre_artigos == 0

    def test_registros_concordantes_em_artigos_distintos_contam_uma_vez(self) -> None:
        inventario = self._com_conflito("95", "92")  # ambos agonista total
        assert inventario.ligantes_por_classe["full_agonist"] == 1
        assert inventario.conflitos_total == 0

    def test_conflito_nao_infla_o_total_de_elegiveis(self) -> None:
        inventario = self._com_conflito("95", "45")
        assert inventario.ligantes_elegiveis_total == 0


# ----------------------------- furo 3: diversidade de esqueleto (§10.5)


class TestDiversidadeEsqueleto:
    """Contagem suficiente com esqueleto concentrado e limiar que so parece atendido."""

    def test_mede_esqueletos_distintos_da_classe(self) -> None:
        inventario = _inventario_sintetico({"full_agonist": 12}, n_esqueletos=6)
        div = inventario.diversidade_por_classe["full_agonist"]
        assert div["esqueletos_distintos"] == 6
        assert div["ligantes"] == 12

    def test_classe_concentrada_num_esqueleto_e_detectada(self) -> None:
        inventario = _inventario_sintetico({"full_agonist": 20}, n_esqueletos=1)
        div = inventario.diversidade_por_classe["full_agonist"]
        assert div["esqueletos_distintos"] == 1
        assert div["fracao_maior_esqueleto"] == 1.0

    def test_gate_reprova_contagem_suficiente_com_esqueleto_concentrado(
        self, limiares_de
    ) -> None:
        """O ponto inteiro do criterio: 40 ligantes num esqueleto nao passam."""
        inventario = _inventario_sintetico(
            {
                "full_agonist": 40,
                "partial_agonist": 30,
                "neutral_antagonist": 25,
                "inverse_agonist": 20,
            },
            n_esqueletos=1,
        )
        limiares = limiares_de(esqueletos=5, fracao_esqueleto=0.2)
        veredito, justificativa = decidir_gate([inventario], limiares)

        assert veredito == Veredito.ESTENDER_AO_CONJUNTO_AMINERGICO
        texto = " ".join(justificativa)
        assert "esqueletos de Bemis–Murcko distintos" in texto
        assert "concentra" in texto

    def test_gate_aprova_quando_ha_diversidade(self, limiares_de) -> None:
        inventario = _inventario_sintetico(
            {
                "full_agonist": 40,
                "partial_agonist": 30,
                "neutral_antagonist": 25,
                "inverse_agonist": 20,
            },
            n_esqueletos=6,
        )
        limiares = limiares_de(esqueletos=5, fracao_esqueleto=0.25)
        veredito, _ = decidir_gate([inventario], limiares)
        assert veredito == Veredito.SEGUE


class TestFalhaFechadaSemCanonizacao:
    """Sem RDKit o gate nao emite veredito de seguir."""

    def test_gate_devolve_nao_verificavel(self, limiares_de, monkeypatch) -> None:
        monkeypatch.setattr(modulo_inventario, "RDKIT_DISPONIVEL", False)
        inventario = _inventario_sintetico(
            {
                "full_agonist": 40,
                "partial_agonist": 30,
                "neutral_antagonist": 25,
                "inverse_agonist": 20,
            }
        )
        assert inventario.canonizacao_disponivel is False

        limiares = limiares_de(minoritaria=1, total=1, artigos=1)
        veredito, justificativa = decidir_gate([inventario], limiares)

        assert veredito == Veredito.NAO_VERIFICAVEL
        texto = " ".join(justificativa)
        assert "inflada" in texto


# ------------------- registro do desenho, fallbacks e corte de dominio


class TestDesenhoRegistrado:
    """O split entra no registro porque o limiar de 340 depende dele."""

    def test_split_precisa_somar_um(self, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml", fracao_teste=0.30)
        with pytest.raises(LimiarNaoRegistrado, match="somar 1"):
            carregar_limiares(caminho)

    def test_split_registrado_fica_acessivel(self, limiares_de) -> None:
        limiares = limiares_de()
        assert limiares.validacao.fracao_calibracao == 0.20
        assert limiares.validacao.dobras == 5

    def test_calibracao_implicada_pelo_limiar(self, limiares_de) -> None:
        """340 x 0,20 = 68 observacoes de calibracao por classe."""
        limiares = limiares_de(minoritaria=340)
        assert limiares.validacao.calibracao_implicada(limiares.minimo_classe_minoritaria) == 68

    def test_esqueletos_abaixo_do_numero_de_dobras_e_recusado(self, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml", dobras=5, esqueletos=3)
        with pytest.raises(LimiarNaoRegistrado, match="menor que"):
            carregar_limiares(caminho)


class TestTetosDeForaDeDominio:
    """Dois tetos, por classe, so sobre fora-de-dominio (§5.3)."""

    @pytest.mark.parametrize(
        ("campo", "valor"),
        [
            ("teto_fora_de_dominio_otimizacao", "0.1"),
            ("teto_fora_de_dominio_descoberta", "0.3"),
        ],
    )
    def test_cada_teto_e_obrigatorio(self, campo, valor, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            f"{campo} = {valor}", f"# {campo} ="
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="degenerado"):
            carregar_limiares(caminho)

    def test_os_dois_tetos_ficam_acessiveis_por_caso_de_uso(self, limiares_de) -> None:
        tetos = limiares_de().dominio.tetos
        assert tetos["otimizacao_de_lead"] == 0.10
        assert tetos["descoberta"] == 0.30

    def test_teto_agregado_e_recusado(self, tmp_path) -> None:
        """Teto agregado esconderia abstencao alta na classe minoritaria."""
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            'aplicacao_do_teto = "por_classe"', 'aplicacao_do_teto = "agregado"'
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="classe minoritária"):
            carregar_limiares(caminho)

    def test_corte_compartilhado_entre_ablations_e_recusado(self, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            "corte_por_configuracao_de_ablation = true",
            "corte_por_configuracao_de_ablation = false",
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="comparação justa"):
            carregar_limiares(caminho)

    def test_indisponibilidade_total_precisa_ser_reportada(self, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            "reportar_indisponibilidade_total = true",
            "reportar_indisponibilidade_total = false",
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="inconclusivo"):
            carregar_limiares(caminho)

    def test_descoberta_e_mais_permissiva_que_otimizacao(self, registro_assinado) -> None:
        """Os dois casos de uso tem cobertura de dominio diferente por natureza."""
        tetos = registro_assinado.dominio.tetos
        assert tetos["descoberta"] > tetos["otimizacao_de_lead"]


class TestPoderImplicadoPelosTetos:
    """O teto nao e livre: ele reduz o estimador do critério de sucesso."""

    def test_reproduz_a_faixa_que_fundamentou_a_decisao(self) -> None:
        esperado = {
            0.10: ("utilizavel", 61),
            0.20: ("utilizavel", 54),
            0.30: ("limitrofe", 48),
            0.60: ("inconclusiva", 27),
        }
        for teto, (classificacao, n_efetivo) in esperado.items():
            poder = poder_implicado(minimo_por_classe=340, fracao_teste=0.20, teto=teto)
            assert poder.n_efetivo == n_efetivo
            assert poder.classificacao == classificacao

    def test_tetos_registrados_batem_com_o_que_o_protocolo_afirma(self, limiares_de) -> None:
        """O protocolo diz: otimizacao 'utilizavel', descoberta 'limitrofe'."""
        limiares = limiares_de(minoritaria=340)
        otimizacao = poder_implicado(
            minimo_por_classe=340,
            fracao_teste=limiares.validacao.fracao_teste,
            teto=limiares.dominio.teto_fora_de_dominio_otimizacao,
        )
        descoberta = poder_implicado(
            minimo_por_classe=340,
            fracao_teste=limiares.validacao.fracao_teste,
            teto=limiares.dominio.teto_fora_de_dominio_descoberta,
        )
        assert otimizacao.classificacao == "utilizavel"
        assert descoberta.classificacao == "limitrofe"
        assert descoberta.n_efetivo == 48

    def test_disponibilidade_e_o_complemento_do_teto(self) -> None:
        poder = poder_implicado(minimo_por_classe=340, fracao_teste=0.20, teto=0.30)
        assert poder.disponibilidade_minima == pytest.approx(0.70)


class TestRegraDeRamificacao:
    """A escolha entre Fibonacci e bissecao fica fixada antes de ver a curva."""

    @pytest.mark.parametrize("ramo_faltante", ["unimodal", "monotona"])
    def test_regra_precisa_cobrir_os_dois_ramos(self, ramo_faltante, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            'regra_ramificacao = "unimodal:fibonacci;monotona:bisseccao_no_teto_de_abstencao"',
            f'regra_ramificacao = "apenas_{"monotona" if ramo_faltante == "unimodal" else "unimodal"}"',
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="ramo"):
            carregar_limiares(caminho)

    def test_corte_estimado_no_teste_e_recusado(self, tmp_path) -> None:
        """Estimar o corte no teste e sobreajuste silencioso (§5.1, item 5)."""
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            'estimado_em = "calibracao"', 'estimado_em = "teste"'
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="sobreajuste"):
            carregar_limiares(caminho)

    def test_corte_nao_congelado_e_recusado(self, tmp_path) -> None:
        caminho = escrever_registro(tmp_path / "l.toml")
        texto = caminho.read_text(encoding="utf-8").replace(
            "congelado_antes_do_teste = true", "congelado_antes_do_teste = false"
        )
        caminho.write_text(texto, encoding="utf-8")
        with pytest.raises(LimiarNaoRegistrado, match="congelado"):
            carregar_limiares(caminho)

    def test_orcamento_de_avaliacoes_soma_catorze(self, limiares_de) -> None:
        assert limiares_de().dominio.avaliacoes_totais == 14


class TestFallbacksPreRegistrados:
    """A saida 2 da §10.3 e decidida por limiar fixado antes da contagem."""

    def _inventario(self, n_por_classe: dict[str, int]):
        return _inventario_sintetico(n_por_classe, n_esqueletos=6)

    def test_binario_reaproveita_antagonista_de_subtipo_indeterminado(self) -> None:
        """No binario, 'sem eficacia propria' e resposta valida (§2.3)."""
        registros = []
        for i, (chembl, valor) in enumerate([("CHEMBL_A", "95"), ("CHEMBL_B", "1")]):
            doc, ensaio = f"CHEMBL_DOC{i}", f"CHEMBL_A{i}"
            descricao = "Agonist activity at human beta-2 adrenoceptor in HEK293 by cAMP"
            registros += [
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    canonical_smiles=SMILES_BASE,
                    standard_value="100",
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                    assay_description=descricao,
                ),
                atividade(
                    molecule_chembl_id=chembl,
                    canonical_smiles=smiles_distinto(i),
                    standard_value=valor,
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                    assay_description=descricao,
                ),
            ]
        inv = inventariar_alvo(
            uniprot="P07550",
            target_chembl_ids=["CHEMBL210"],
            atividades=registros,
            referencia_ids={REFERENCIA},
        )
        # O segundo composto e antagonista de subtipo indeterminado: fora do
        # gate de quatro classes, dentro do binario como 'nao_ativa'.
        assert inv.ligantes_por_classe["neutral_antagonist"] == 0
        assert inv.ligantes_binario["ativa"] == 1
        assert inv.ligantes_binario["nao_ativa"] == 1

    def test_divergencia_entre_total_e_parcial_nao_e_conflito_binario(self) -> None:
        """Ambas mapeiam para 'ativa': o conflito e recalculado no nivel binario."""
        composto = smiles_distinto(0)
        registros = []
        for i, valor in enumerate(("95", "45")):
            doc, ensaio = f"CHEMBL_DOC{i}", f"CHEMBL_A{i}"
            registros += [
                atividade(
                    molecule_chembl_id=REFERENCIA,
                    canonical_smiles=SMILES_BASE,
                    standard_value="100",
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                ),
                atividade(
                    molecule_chembl_id="CHEMBL_X",
                    canonical_smiles=composto,
                    standard_value=valor,
                    document_chembl_id=doc,
                    assay_chembl_id=ensaio,
                ),
            ]
        inv = inventariar_alvo(
            uniprot="P07550",
            target_chembl_ids=["CHEMBL210"],
            atividades=registros,
            referencia_ids={REFERENCIA},
        )
        assert inv.conflitos_total == 1
        assert inv.conflitos_binario == 0
        assert inv.ligantes_binario["ativa"] == 1

    def test_pool_de_t2_conta_ligantes_com_emax_harmonizado(self) -> None:
        inv = self._inventario({"full_agonist": 7, "partial_agonist": 5})
        assert inv.ligantes_com_emax_harmonizado == 12

    def test_veredito_reporta_fallback_atendido(self, limiares_de) -> None:
        inv = self._inventario(
            {"full_agonist": 40, "partial_agonist": 30, "neutral_antagonist": 25}
        )
        limiares = limiares_de(minoritaria=15, fallback_t1=20, fallback_t2=20)
        veredito, justificativa = decidir_gate([inv], limiares)
        texto = " ".join(justificativa)

        assert veredito == Veredito.ESTENDER_AO_CONJUNTO_AMINERGICO
        assert "fallback T1 binário atendido" in texto
        assert "fallback T2 regressão atendido" in texto
        assert "Saída 2 da §10.3 já está viável" in texto

    def test_veredito_reporta_fallback_nao_atendido(self, limiares_de) -> None:
        inv = self._inventario({"full_agonist": 6, "partial_agonist": 4})
        limiares = limiares_de(fallback_t1=340, fallback_t2=340)
        _, justificativa = decidir_gate([inv], limiares)
        texto = " ".join(justificativa)

        assert "fallback T1 binário NÃO atendido" in texto
        assert "não segue na forma atual" in texto

    def test_ordem_das_saidas_segue_o_documento(self, limiares_de) -> None:
        """A extensao ao conjunto aminergico vem antes da reducao a binario."""
        inv = self._inventario({"full_agonist": 6, "partial_agonist": 4})
        _, justificativa = decidir_gate([inv], limiares_de())
        texto = " ".join(justificativa)
        assert texto.index("Saída 1") < texto.index("fallback T1")

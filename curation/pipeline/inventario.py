"""Inventário da Fase A — contagem, estratificação e veredito do gate.

Este módulo não treina nada e não prediz nada. Ele responde uma pergunta:
**existem rótulos funcionais suficientes para que o projeto siga na forma
atual?** As três saídas possíveis estão na §10.3, e a terceira é o projeto não
seguir.

A contagem é separada da coleta de propósito: a coleta precisa de rede, a
contagem não. Isso torna a regra de contagem testável com fixtures locais, que
é onde ela deve ser verificada.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from backend.app.core.pharmacology_rules import FunctionalClass
from curation.pipeline.elegibilidade import (
    CORTE_AGONISTA_INVERSO_PROVISORIO,
    CORTE_AGONISTA_PARCIAL_MINIMO_PROVISORIO,
    CORTE_AGONISTA_TOTAL_PROVISORIO,
    Camada,
    auditar_registro,
    classificar_classe_funcional,
)
from curation.pipeline.harmonizacao import ResultadoHarmonizacao, harmonizar
from curation.pipeline.limiares import Limiares

#: Classes que contam para o gate. `INCONCLUSIVE` e
#: `ANTAGONIST_SUBTYPE_UNDETERMINED` descrevem o estado da evidência, não um
#: ponto na escala de eficácia, e não sustentam rótulo de treino para T1.
CLASSES_DO_GATE = (
    FunctionalClass.FULL_AGONIST,
    FunctionalClass.PARTIAL_AGONIST,
    FunctionalClass.NEUTRAL_ANTAGONIST,
    FunctionalClass.INVERSE_AGONIST,
)


class Veredito:
    SEGUE = "segue"
    ESTENDER_AO_CONJUNTO_AMINERGICO = "estender_ao_conjunto_aminergico"
    REDUZIR_A_BINARIO = "reduzir_t1_a_binario_e_t2_continuo"
    NAO_SEGUE_NA_FORMA_ATUAL = "nao_segue_na_forma_atual"


@dataclass(slots=True)
class InventarioAlvo:
    """Inventário de um alvo."""

    uniprot: str
    target_chembl_ids: list[str]
    total_registros: int

    por_camada: dict[str, int]
    por_grandeza: dict[str, int]
    campos_ausentes: dict[str, int]
    por_tipo_ensaio: dict[str, int]
    por_sistema_expressao: dict[str, int]
    por_especie: dict[str, int]
    registros_com_problema: int

    harmonizacao: dict[str, Any]

    ligantes_por_classe: dict[str, int]
    """Ligantes **distintos** por classe funcional, camada ELEGIVEL."""

    ligantes_por_classe_com_pendentes: dict[str, int]
    """O mesmo, incluindo PENDENTE_CURADORIA — mostra o retorno da curadoria."""

    ligantes_elegiveis_total: int
    artigos_distintos: int

    def classe_minoritaria(self) -> tuple[str, int]:
        presentes = {
            classe.value: self.ligantes_por_classe.get(classe.value, 0)
            for classe in CLASSES_DO_GATE
        }
        nome = min(presentes, key=lambda k: presentes[k])
        return nome, presentes[nome]


@dataclass(slots=True)
class ResultadoInventario:
    gerado_em: str
    limiares: dict[str, Any]
    proveniencia: dict[str, Any]
    cortes_provisorios: dict[str, float]
    alvos: list[InventarioAlvo]
    veredito: str
    justificativa_veredito: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def _contar(valores: list[str | None], *, rotulo_ausente: str = "(ausente)") -> dict[str, int]:
    contador = Counter(v if v else rotulo_ausente for v in valores)
    return dict(sorted(contador.items(), key=lambda kv: (-kv[1], kv[0])))


def inventariar_alvo(
    *,
    uniprot: str,
    target_chembl_ids: list[str],
    atividades: list[dict[str, Any]],
    referencia_ids: set[str],
) -> InventarioAlvo:
    """Audita, harmoniza e conta — sem rede."""
    auditados = [auditar_registro(bruto) for bruto in atividades]

    por_camada = _contar([r.camada.value for r in auditados])
    por_grandeza = _contar([r.grandeza for r in auditados])

    ausentes: Counter[str] = Counter()
    for registro in auditados:
        ausentes.update(registro.campos_ausentes)

    utilizaveis = [r for r in auditados if r.camada is not Camada.INELEGIVEL]
    resultado_harm = harmonizar(utilizaveis, referencia_ids=referencia_ids)

    classes_elegiveis: dict[str, set[str]] = defaultdict(set)
    classes_com_pendentes: dict[str, set[str]] = defaultdict(set)
    artigos: set[str] = set()

    for item in resultado_harm.harmonizados:
        registro = item.registro
        classe = classificar_classe_funcional(
            emax_relativo=item.emax_relativo,
            atividade_basal_mensuravel=registro.atividade_basal_mensuravel,
        )
        ligante = registro.molecule_chembl_id
        if not ligante:
            continue

        classes_com_pendentes[classe.value].add(ligante)
        if registro.camada is Camada.ELEGIVEL:
            classes_elegiveis[classe.value].add(ligante)
            if registro.document_chembl_id:
                artigos.add(registro.document_chembl_id)

    ligantes_por_classe = {k: len(v) for k, v in sorted(classes_elegiveis.items())}
    for classe in CLASSES_DO_GATE:
        ligantes_por_classe.setdefault(classe.value, 0)

    elegiveis_total = len(
        {ligante for grupo in classes_elegiveis.values() for ligante in grupo}
    )

    return InventarioAlvo(
        uniprot=uniprot,
        target_chembl_ids=target_chembl_ids,
        total_registros=len(auditados),
        por_camada=por_camada,
        por_grandeza=por_grandeza,
        campos_ausentes=dict(sorted(ausentes.items(), key=lambda kv: -kv[1])),
        por_tipo_ensaio=_contar([r.assay_type for r in auditados]),
        por_sistema_expressao=_contar([r.sistema_expressao for r in auditados]),
        por_especie=_contar([r.especie for r in auditados]),
        registros_com_problema=sum(1 for r in auditados if r.problemas),
        harmonizacao=_resumir_harmonizacao(resultado_harm),
        ligantes_por_classe=dict(sorted(ligantes_por_classe.items())),
        ligantes_por_classe_com_pendentes={
            k: len(v) for k, v in sorted(classes_com_pendentes.items())
        },
        ligantes_elegiveis_total=elegiveis_total,
        artigos_distintos=len(artigos),
    )


def _resumir_harmonizacao(resultado: ResultadoHarmonizacao) -> dict[str, Any]:
    return {
        "registros_harmonizados": len(resultado.harmonizados),
        "grupos_com_referencia": resultado.grupos_com_referencia,
        "grupos_sem_referencia": resultado.grupos_sem_referencia,
        "descartes": resultado.descartes,
        "total_descartado": resultado.total_descartado,
    }


def decidir_gate(
    alvos: list[InventarioAlvo], limiares: Limiares
) -> tuple[str, list[str]]:
    """Aplica o gate da §10.3, nas três saídas, nesta ordem.

    A decisão é mecânica de propósito: o limiar foi fixado antes da contagem, e
    a função só compara. Nenhum julgamento entra aqui.
    """
    justificativa: list[str] = []
    falhas: list[str] = []

    for alvo in alvos:
        nome_minoritaria, n_minoritaria = alvo.classe_minoritaria()

        if n_minoritaria < limiares.minimo_classe_minoritaria:
            falhas.append(
                f"{alvo.uniprot}: classe minoritária '{nome_minoritaria}' tem "
                f"{n_minoritaria} ligantes elegíveis, abaixo do mínimo registrado "
                f"({limiares.minimo_classe_minoritaria})."
            )
        if alvo.ligantes_elegiveis_total < limiares.minimo_total_por_alvo:
            falhas.append(
                f"{alvo.uniprot}: {alvo.ligantes_elegiveis_total} ligantes elegíveis no "
                f"total, abaixo do mínimo registrado ({limiares.minimo_total_por_alvo})."
            )
        if alvo.artigos_distintos < limiares.minimo_artigos_distintos:
            falhas.append(
                f"{alvo.uniprot}: rótulos vêm de {alvo.artigos_distintos} artigos distintos, "
                f"abaixo do mínimo registrado ({limiares.minimo_artigos_distintos}). "
                "Split temporal fica inviável."
            )

    if not falhas:
        justificativa.append(
            "Todos os alvos atingem os três limiares registrados antes da contagem."
        )
        return Veredito.SEGUE, justificativa

    justificativa.extend(falhas)
    justificativa.append(
        "Saída 1 da §10.3: estender ao conjunto de transferência aminérgico e recontar. "
        "Se a extensão não resolver, saída 2: reduzir T1 a problema binário (ativa / não "
        "ativa) e tratar eficácia por regressão contínua em T2. Se nenhuma das duas "
        "resolver, saída 3: o projeto não segue na forma atual."
    )
    return Veredito.ESTENDER_AO_CONJUNTO_AMINERGICO, justificativa


def montar_resultado(
    *,
    alvos: list[InventarioAlvo],
    limiares: Limiares,
    proveniencia: dict[str, Any],
) -> ResultadoInventario:
    veredito, justificativa = decidir_gate(alvos, limiares)

    avisos: list[str] = []
    if aviso := limiares.registro_git.aviso:
        avisos.append(aviso)
    avisos.append(
        "As faixas de corte usadas nesta contagem são PROVISÓRIAS e servem apenas para "
        "estratificar o inventário. Os limiares definitivos de classificação são fixados "
        "na Fase B e registrados no protocolo, antes do treino (§5.1 item 5)."
    )
    avisos.append(
        "Sistema de expressão detectado por heurística sobre texto livre não é campo "
        "curado. Registros nessa condição aparecem como PENDENTE_CURADORIA e não contam "
        "para o gate."
    )

    return ResultadoInventario(
        gerado_em=datetime.now(UTC).isoformat(),
        limiares=limiares.as_dict(),
        proveniencia=proveniencia,
        cortes_provisorios={
            "agonista_total_minimo": CORTE_AGONISTA_TOTAL_PROVISORIO,
            "agonista_parcial_minimo": CORTE_AGONISTA_PARCIAL_MINIMO_PROVISORIO,
            "agonista_inverso_maximo": CORTE_AGONISTA_INVERSO_PROVISORIO,
        },
        alvos=alvos,
        veredito=veredito,
        justificativa_veredito=justificativa,
        avisos=avisos,
    )

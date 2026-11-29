"""Inventário da Fase A — contagem, estratificação e veredito do gate.

Este módulo não treina nada e não prediz nada. Ele responde uma pergunta:
**existem rótulos funcionais suficientes para que o projeto siga na forma
atual?** As três saídas possíveis estão na §10.3, e a terceira é o projeto não
seguir.

A contagem é separada da coleta de propósito: a coleta precisa de rede, a
contagem não. Isso torna a regra de contagem testável com fixtures locais, que
é onde ela deve ser verificada.

## Três exigências que a contagem ingênua não cumpria

1. **Desduplicação por InChIKey de parente (§9.3).** Contar identificadores do
   ChEMBL infla o número do gate: cloridrato e base livre são o mesmo princípio
   ativo com identificadores distintos.
2. **Conflito entre artigos (§11.3).** O mesmo ligante com classes funcionais
   divergentes não é dois rótulos, é zero rótulos até alguém curar. Rótulo em
   conflito fica fora da contagem e entra na fila da Curation Console.
3. **Diversidade de esqueleto (§10.5).** Contagem suficiente com esqueletos
   concentrados é um limiar que parece atendido: o scaffold split agrupa por
   esqueleto, e uma classe de 90 ligantes em 3 esqueletos vira 3 blocos
   indivisíveis.

## Falha fechada

Sem canonização química o gate **não pode** emitir veredito de seguir: ele
devolve `nao_verificavel`. Contagem que não se consegue desduplicar não é
contagem conservadora, é contagem inflada por quantidade desconhecida.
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
from curation.pipeline.quimica import (
    RDKIT_DISPONIVEL,
    DiversidadeEsqueleto,
    IdentidadeQuimica,
    identificar,
    medir_diversidade,
    versao_rdkit,
)

#: Classes que contam para o gate. `INCONCLUSIVE` e
#: `ANTAGONIST_SUBTYPE_UNDETERMINED` descrevem o estado da evidência, não um
#: ponto na escala de eficácia, e não sustentam rótulo de treino para T1.
CLASSES_DO_GATE = (
    FunctionalClass.FULL_AGONIST,
    FunctionalClass.PARTIAL_AGONIST,
    FunctionalClass.NEUTRAL_ANTAGONIST,
    FunctionalClass.INVERSE_AGONIST,
)

#: Mapeamento das quatro classes para o desenho binário do fallback (§10.3,
#: saída 2). Antagonistas de subtipo indeterminado — fora do gate de quatro
#: classes porque não se distingue neutro de inverso sem atividade constitutiva
#: (§2.3) — tornam-se informativos aqui: "sem eficácia própria" é resposta
#: binária válida. A classe minoritária binária é por isso mais povoada que
#: qualquer classe de quatro.
BINARIO = {
    FunctionalClass.FULL_AGONIST.value: "ativa",
    FunctionalClass.PARTIAL_AGONIST.value: "ativa",
    FunctionalClass.NEUTRAL_ANTAGONIST.value: "nao_ativa",
    FunctionalClass.INVERSE_AGONIST.value: "nao_ativa",
    FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED.value: "nao_ativa",
}

#: Conflitos listados no relatório. O total é sempre reportado.
LIMITE_CONFLITOS_LISTADOS = 50


class Veredito:
    SEGUE = "segue"
    ESTENDER_AO_CONJUNTO_AMINERGICO = "estender_ao_conjunto_aminergico"
    REDUZIR_A_BINARIO = "reduzir_t1_a_binario_e_t2_continuo"
    NAO_SEGUE_NA_FORMA_ATUAL = "nao_segue_na_forma_atual"
    NAO_VERIFICAVEL = "nao_verificavel_sem_canonizacao_quimica"


@dataclass(frozen=True, slots=True)
class Conflito:
    """Mesmo ligante com classes funcionais divergentes (§11.3)."""

    inchikey: str
    classes: tuple[str, ...]
    documentos: tuple[str, ...]

    @property
    def entre_artigos(self) -> bool:
        return len(self.documentos) > 1

    def as_dict(self) -> dict[str, Any]:
        return {
            "inchikey": self.inchikey,
            "classes": list(self.classes),
            "documentos": list(self.documentos),
            "entre_artigos": self.entre_artigos,
        }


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

    canonizacao_disponivel: bool
    versao_rdkit: str | None
    registros_sem_canonizacao: int
    """Registros harmonizados cujo SMILES não canonizou. Excluídos do gate."""

    ligantes_por_classe: dict[str, int]
    """Ligantes distintos por InChIKey de parente, camada ELEGIVEL, sem conflito."""

    ligantes_por_classe_com_pendentes: dict[str, int]
    """O mesmo, incluindo PENDENTE_CURADORIA — mostra o retorno da curadoria."""

    ligantes_elegiveis_total: int
    artigos_distintos: int

    conflitos_total: int
    conflitos_entre_artigos: int
    conflitos: list[dict[str, Any]]

    diversidade_por_classe: dict[str, dict[str, float | int]]

    ligantes_binario: dict[str, int]
    """Contagem do desenho binário do fallback, com conflito recalculado.

    Um ligante divergente entre agonista total e parcial **não** é conflito
    binário: as duas classes mapeiam para 'ativa'. O conflito tem de ser
    resolvido no nível binário, não herdado do nível de quatro classes.
    """

    conflitos_binario: int
    ligantes_com_emax_harmonizado: int
    """Pool de T2: ligantes distintos com ao menos um Emax harmonizado.

    Conformal de regressão calibra no conjunto inteiro, não por classe, então a
    exigência do fallback T2 é de total.
    """

    def classe_minoritaria(self) -> tuple[str, int]:
        presentes = {
            classe.value: self.ligantes_por_classe.get(classe.value, 0)
            for classe in CLASSES_DO_GATE
        }
        nome = min(presentes, key=lambda k: presentes[k])
        return nome, presentes[nome]

    def classe_minoritaria_binaria(self) -> tuple[str, int]:
        presentes = {
            rotulo: self.ligantes_binario.get(rotulo, 0) for rotulo in ("ativa", "nao_ativa")
        }
        nome = min(presentes, key=lambda k: presentes[k])
        return nome, presentes[nome]

    def diversidade_minoritaria(self) -> dict[str, float | int]:
        nome, _ = self.classe_minoritaria()
        return self.diversidade_por_classe.get(
            nome,
            {
                "ligantes": 0,
                "esqueletos_distintos": 0,
                "maior_esqueleto_ligantes": 0,
                "fracao_maior_esqueleto": 0.0,
                "aciclicos": 0,
            },
        )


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


def _resumir_harmonizacao(resultado: ResultadoHarmonizacao) -> dict[str, Any]:
    return {
        "registros_harmonizados": len(resultado.harmonizados),
        "grupos_com_referencia": resultado.grupos_com_referencia,
        "grupos_sem_referencia": resultado.grupos_sem_referencia,
        "descartes": resultado.descartes,
        "total_descartado": resultado.total_descartado,
    }


def _resolver_classes_sem_conflito(
    classes_por_ligante: dict[str, dict[str, set[str]]],
) -> tuple[dict[str, set[str]], list[Conflito]]:
    """Separa rótulos consistentes de rótulos em conflito.

    Um ligante só conta para uma classe se **todos** os seus registros
    concordarem com ela. Divergência não produz dois rótulos; produz nenhum,
    até que a curadoria decida (§11.3).
    """
    por_classe: dict[str, set[str]] = defaultdict(set)
    conflitos: list[Conflito] = []

    for inchikey, classes in classes_por_ligante.items():
        if len(classes) == 1:
            (classe,) = classes
            por_classe[classe].add(inchikey)
        else:
            documentos = sorted({d for docs in classes.values() for d in docs})
            conflitos.append(
                Conflito(
                    inchikey=inchikey,
                    classes=tuple(sorted(classes)),
                    documentos=tuple(documentos),
                )
            )

    return por_classe, conflitos


def inventariar_alvo(
    *,
    uniprot: str,
    target_chembl_ids: list[str],
    atividades: list[dict[str, Any]],
    referencia_ids: set[str],
) -> InventarioAlvo:
    """Audita, harmoniza, desduplica, detecta conflito e conta — sem rede."""
    auditados = [auditar_registro(bruto) for bruto in atividades]

    ausentes: Counter[str] = Counter()
    for registro in auditados:
        ausentes.update(registro.campos_ausentes)

    utilizaveis = [r for r in auditados if r.camada is not Camada.INELEGIVEL]
    resultado_harm = harmonizar(utilizaveis, referencia_ids=referencia_ids)

    # Classe por ligante canonizado, em duas camadas. O documento de origem é
    # guardado para que o conflito reportado diga entre quais artigos ele é.
    classes_elegivel: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    classes_com_pendentes: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    identidades: dict[str, IdentidadeQuimica] = {}
    classes_binario: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    pool_t2: set[str] = set()
    artigos_elegiveis: set[str] = set()
    sem_canonizacao = 0

    for item in resultado_harm.harmonizados:
        registro = item.registro
        identidade = identificar(registro.canonical_smiles)
        if identidade is None:
            # Ligante que não se canoniza é ligante que não se garante único.
            sem_canonizacao += 1
            continue

        classe = classificar_classe_funcional(
            emax_relativo=item.emax_relativo,
            atividade_basal_mensuravel=registro.atividade_basal_mensuravel,
        ).value
        documento = registro.document_chembl_id or "(sem artigo)"
        chave = identidade.inchikey
        identidades[chave] = identidade

        classes_com_pendentes[chave][classe].add(documento)
        if registro.camada is Camada.ELEGIVEL:
            pool_t2.add(chave)
            if rotulo_binario := BINARIO.get(classe):
                classes_binario[chave][rotulo_binario].add(documento)
            classes_elegivel[chave][classe].add(documento)
            if registro.document_chembl_id:
                artigos_elegiveis.add(registro.document_chembl_id)

    por_classe_elegivel, conflitos = _resolver_classes_sem_conflito(dict(classes_elegivel))
    por_classe_binario, conflitos_bin = _resolver_classes_sem_conflito(dict(classes_binario))
    por_classe_pendentes, _ = _resolver_classes_sem_conflito(dict(classes_com_pendentes))

    ligantes_por_classe = {
        classe.value: len(por_classe_elegivel.get(classe.value, set()))
        for classe in CLASSES_DO_GATE
    }
    for classe, conjunto in por_classe_elegivel.items():
        ligantes_por_classe.setdefault(classe, len(conjunto))

    diversidade: dict[str, dict[str, float | int]] = {}
    for classe, conjunto in por_classe_elegivel.items():
        medida: DiversidadeEsqueleto = medir_diversidade(
            [identidades[k] for k in sorted(conjunto)]
        )
        diversidade[classe] = medida.as_dict()

    return InventarioAlvo(
        uniprot=uniprot,
        target_chembl_ids=target_chembl_ids,
        total_registros=len(auditados),
        por_camada=_contar([r.camada.value for r in auditados]),
        por_grandeza=_contar([r.grandeza for r in auditados]),
        campos_ausentes=dict(sorted(ausentes.items(), key=lambda kv: -kv[1])),
        por_tipo_ensaio=_contar([r.assay_type for r in auditados]),
        por_sistema_expressao=_contar([r.sistema_expressao for r in auditados]),
        por_especie=_contar([r.especie for r in auditados]),
        registros_com_problema=sum(1 for r in auditados if r.problemas),
        harmonizacao=_resumir_harmonizacao(resultado_harm),
        canonizacao_disponivel=RDKIT_DISPONIVEL,
        versao_rdkit=versao_rdkit(),
        registros_sem_canonizacao=sem_canonizacao,
        ligantes_por_classe=dict(sorted(ligantes_por_classe.items())),
        ligantes_por_classe_com_pendentes={
            classe: len(conjunto) for classe, conjunto in sorted(por_classe_pendentes.items())
        },
        ligantes_elegiveis_total=len(
            {k for conjunto in por_classe_elegivel.values() for k in conjunto}
        ),
        artigos_distintos=len(artigos_elegiveis),
        conflitos_total=len(conflitos),
        conflitos_entre_artigos=sum(1 for c in conflitos if c.entre_artigos),
        conflitos=[c.as_dict() for c in conflitos[:LIMITE_CONFLITOS_LISTADOS]],
        diversidade_por_classe=diversidade,
        ligantes_binario={
            rotulo: len(por_classe_binario.get(rotulo, set()))
            for rotulo in ("ativa", "nao_ativa")
        },
        conflitos_binario=len(conflitos_bin),
        ligantes_com_emax_harmonizado=len(pool_t2),
    )


def decidir_gate(alvos: list[InventarioAlvo], limiares: Limiares) -> tuple[str, list[str]]:
    """Aplica o gate da §10.3, nas três saídas, nesta ordem.

    A decisão é mecânica de propósito: o limiar foi fixado antes da contagem, e
    a função só compara. Nenhum julgamento entra aqui.
    """
    justificativa: list[str] = []

    if any(not alvo.canonizacao_disponivel for alvo in alvos):
        return Veredito.NAO_VERIFICAVEL, [
            "RDKit indisponível: não foi possível desduplicar por InChIKey de parente "
            "(§9.3) nem medir diversidade de esqueleto (§10.5). A contagem obtida está "
            "inflada por quantidade desconhecida de duplicatas de sal e tautômero, e o "
            "gate não emite veredito sobre ela.",
            "Instale as dependências químicas e repita o inventário.",
        ]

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

        div = alvo.diversidade_minoritaria()
        esqueletos = int(div["esqueletos_distintos"])
        fracao = float(div["fracao_maior_esqueleto"])

        if esqueletos < limiares.minimo_esqueletos_classe_minoritaria:
            falhas.append(
                f"{alvo.uniprot}: classe minoritária '{nome_minoritaria}' tem "
                f"{esqueletos} esqueletos de Bemis–Murcko distintos, abaixo do mínimo "
                f"registrado ({limiares.minimo_esqueletos_classe_minoritaria}). "
                "Contagem de ligantes não compensa esqueleto concentrado: o scaffold "
                "split agruparia a classe em poucos blocos indivisíveis."
            )
        if fracao > limiares.maxima_fracao_por_esqueleto:
            falhas.append(
                f"{alvo.uniprot}: o esqueleto mais populoso da classe minoritária "
                f"'{nome_minoritaria}' concentra {fracao:.0%} dela, acima do teto "
                f"registrado ({limiares.maxima_fracao_por_esqueleto:.0%}). Uma dobra do "
                "scaffold split carregaria essa fração inteira."
            )

    if not falhas:
        justificativa.append(
            "Todos os alvos atingem os limiares registrados antes da contagem, incluindo "
            "diversidade de esqueleto na classe minoritária."
        )
        return Veredito.SEGUE, justificativa

    justificativa.extend(falhas)
    justificativa.append(
        "Saída 1 da §10.3: estender ao conjunto de transferência aminérgico e recontar. "
        "Esta execução cobriu apenas os alvos registrados, então a saída 1 ainda não foi "
        "exercida."
    )
    justificativa.extend(_avaliar_fallbacks(alvos, limiares))
    return Veredito.ESTENDER_AO_CONJUNTO_AMINERGICO, justificativa


def _avaliar_fallbacks(alvos: list[InventarioAlvo], limiares: Limiares) -> list[str]:
    """Confere os fallbacks pré-registrados contra as contagens obtidas.

    Existe para que a saída 2 da §10.3 seja **decidida por limiar fixado antes
    da contagem**, e não escolhida depois de ver o número. A ordem das saídas é
    a do documento: a extensão ao conjunto aminérgico vem primeiro, e o que
    segue é informação para quando ela não resolver.
    """
    linhas: list[str] = []
    t1_ok = True
    t2_ok = True

    for alvo in alvos:
        rotulo, n_binario = alvo.classe_minoritaria_binaria()
        if n_binario < limiares.fallback_t1_minimo_classe_minoritaria:
            t1_ok = False
            linhas.append(
                f"{alvo.uniprot}: fallback T1 binário NÃO atendido — classe '{rotulo}' tem "
                f"{n_binario} ligantes, abaixo do mínimo pré-registrado "
                f"({limiares.fallback_t1_minimo_classe_minoritaria})."
            )
        else:
            linhas.append(
                f"{alvo.uniprot}: fallback T1 binário atendido — classe '{rotulo}' tem "
                f"{n_binario} ligantes (mínimo pré-registrado: "
                f"{limiares.fallback_t1_minimo_classe_minoritaria})."
            )

        if alvo.ligantes_com_emax_harmonizado < limiares.fallback_t2_minimo_total:
            t2_ok = False
            linhas.append(
                f"{alvo.uniprot}: fallback T2 regressão NÃO atendido — "
                f"{alvo.ligantes_com_emax_harmonizado} ligantes com Emax harmonizado, "
                f"abaixo do mínimo pré-registrado ({limiares.fallback_t2_minimo_total})."
            )
        else:
            linhas.append(
                f"{alvo.uniprot}: fallback T2 regressão atendido — "
                f"{alvo.ligantes_com_emax_harmonizado} ligantes com Emax harmonizado "
                f"(mínimo pré-registrado: {limiares.fallback_t2_minimo_total})."
            )

    if t1_ok and t2_ok:
        linhas.append(
            "Saída 2 da §10.3 já está viável com os dados atuais: se a extensão ao "
            "conjunto aminérgico não resolver o desenho de quatro classes, T1 binário e "
            "T2 contínuo podem seguir sem novo registro de limiar."
        )
    else:
        linhas.append(
            "Saída 2 da §10.3 NÃO está viável com os dados atuais. Se a extensão ao "
            "conjunto aminérgico também não resolver, resta a saída 3: o projeto não "
            "segue na forma atual."
        )
    return linhas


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
    avisos.append(
        "Ligantes são contados por InChIKey do parente, com sal e tautômero colapsados e "
        "estereoquímica preservada (§9.3). Contagem por identificador do ChEMBL seria "
        "maior e errada."
    )

    total_conflitos = sum(alvo.conflitos_total for alvo in alvos)
    if total_conflitos:
        entre_artigos = sum(alvo.conflitos_entre_artigos for alvo in alvos)
        avisos.append(
            f"{total_conflitos} ligantes com classes funcionais divergentes "
            f"({entre_artigos} entre artigos distintos) estão fora da contagem e na fila "
            "da Curation Console. Rótulo em conflito não é rótulo até alguém decidir "
            "(§11.3)."
        )

    sem_canonizacao = sum(alvo.registros_sem_canonizacao for alvo in alvos)
    if sem_canonizacao:
        avisos.append(
            f"{sem_canonizacao} registros harmonizados tiveram SMILES que não canonizou e "
            "foram excluídos da contagem, não contados como ligantes próprios."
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

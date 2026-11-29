"""Elegibilidade e classificação funcional para o inventário da Fase A.

A pergunta da Fase A não é "quantos registros existem no ChEMBL". É "quantos
registros sustentam um rótulo de classe funcional segundo as regras da §9.4".
São números muito diferentes, e a distância entre eles é o resultado da fase.

## Três camadas, não duas

O documento diz que registro sem espécie, sistema de expressão ou tipo de
ensaio não treina (§9.4). Na prática, o ChEMBL fornece espécie e tipo de ensaio
como campos estruturados, mas **não fornece sistema de expressão** — ele aparece,
quando aparece, no texto livre da descrição do ensaio.

Extrair sistema de expressão por expressão regular é heurística, não curadoria.
Tratar o resultado dessa heurística como campo curado seria inventar
procedência. Então o inventário classifica cada registro em três camadas:

- **ELEGIVEL** — todos os campos obrigatórios presentes como dado estruturado.
- **PENDENTE_CURADORIA** — campo ausente do dado estruturado mas plausivelmente
  presente no texto livre. Entra na fila da Curation Console (§11.3) e **não
  conta como elegível** no veredito do gate.
- **INELEGIVEL** — campo obrigatório ausente, sem sinal no texto.

O número que decide o gate é o da primeira camada. O da segunda diz quanto
trabalho de curadoria humana compraria quantos rótulos — que é a informação de
que o planejamento precisa.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from backend.app.core.pharmacology_rules import FunctionalClass

# --------------------------------------------------------------------- camadas


class Camada(StrEnum):
    ELEGIVEL = "elegivel"
    PENDENTE_CURADORIA = "pendente_curadoria"
    INELEGIVEL = "inelegivel"


CAMPOS_OBRIGATORIOS = ("especie", "sistema_expressao", "tipo_ensaio")

# ------------------------------------------------------------------- medidas

#: Tipos do ChEMBL que carregam eficácia. Base para rótulo de T1 e T2.
TIPOS_EFICACIA = frozenset({"emax", "efficacy", "intrinsic activity", "ia"})

#: Tipos de potência. Base para T3; não sustentam rótulo de classe funcional.
TIPOS_POTENCIA = frozenset({"ec50", "ic50", "pec50", "pic50"})

#: Tipos de afinidade. Não sustentam classe funcional nem potência funcional.
TIPOS_AFINIDADE = frozenset({"ki", "kd", "pki", "pkd"})

#: Deliberadamente fora de TIPOS_EFICACIA: "Activity" no ChEMBL é um rótulo
#: genérico que cobre desde percentual de inibição até leitura arbitrária. Usá-lo
#: como eficácia é exatamente o confundimento que a §5.1 descreve.
TIPOS_AMBIGUOS = frozenset({"activity", "effect", "response"})


# ---------------------------------------------------- heurísticas de texto livre

#: Sistemas de expressão recorrentes na literatura de GPCR. A detecção é
#: heurística e serve apenas para encaminhar o registro à curadoria humana.
PADROES_SISTEMA_EXPRESSAO: tuple[tuple[str, str], ...] = (
    (r"\bhek[\s-]?293[a-z]*\b", "HEK293"),
    (r"\bcho[\s-]?(k1|k-1)?\b", "CHO"),
    (r"\bcos[\s-]?7\b", "COS-7"),
    (r"\bsf9\b", "Sf9"),
    (r"\bhela\b", "HeLa"),
    (r"\bu2os\b", "U2OS"),
    (r"\b3t3\b", "NIH-3T3"),
    (r"\bc6\b", "C6 glioma"),
    (r"\bs49\b", "S49 lymphoma"),
    (r"\bsaccharomyces\b|\byeast\b", "yeast"),
    (r"\bxenopus\b|\boocyte", "Xenopus oocyte"),
)

#: Sinais de que o sistema tem atividade constitutiva mensurável — pré-requisito
#: para distinguir agonista inverso de antagonista neutro (§2.3).
PADROES_ATIVIDADE_BASAL: tuple[str, ...] = (
    r"\bconstitutiv",
    r"\bbasal\b",
    r"\binverse agonis",
    r"\bspontaneous activ",
    r"\bagonist[\s-]independent\b",
)

#: Sinais de que o ensaio é funcional, não de ligação.
PADROES_ENSAIO_FUNCIONAL: tuple[str, ...] = (
    r"\bcamp\b",
    r"\badenylyl cyclase\b|\badenylate cyclase\b",
    r"\bgtp(gamma|γ)?s\b",
    r"\bcalcium\b|\bca2\+|\bca\(2\+\)",
    r"\bip1\b|\bip3\b|\binositol phosphate\b",
    r"\bbeta[\s-]?arrestin\b|\bβ[\s-]?arrestin\b",
    r"\berk\b|\bphosphorylation\b",
    r"\breporter gene\b|\bluciferase\b|\bcre[\s-]?luc\b",
    r"\brelaxation\b|\bcontraction\b|\bchronotrop|\binotrop",
)


def _casa_algum(texto: str, padroes: tuple[str, ...]) -> bool:
    return any(re.search(p, texto) for p in padroes)


def detectar_sistema_expressao(descricao: str | None) -> str | None:
    """Detecta sistema de expressão no texto livre. Heurística, não curadoria."""
    if not descricao:
        return None
    texto = descricao.lower()
    for padrao, rotulo in PADROES_SISTEMA_EXPRESSAO:
        if re.search(padrao, texto):
            return rotulo
    return None


def tem_atividade_basal_mensuravel(descricao: str | None) -> bool:
    """Sinal de atividade constitutiva no texto livre. Heurística (§2.3)."""
    return bool(descricao) and _casa_algum(descricao.lower(), PADROES_ATIVIDADE_BASAL)


def parece_ensaio_funcional(descricao: str | None) -> bool:
    """Sinal de leitura funcional no texto livre. Heurística."""
    return bool(descricao) and _casa_algum(descricao.lower(), PADROES_ENSAIO_FUNCIONAL)


# --------------------------------------------------------------------- registro


@dataclass(slots=True)
class RegistroAuditado:
    """Um registro de atividade, com o veredito de elegibilidade e o porquê."""

    molecule_chembl_id: str | None
    canonical_smiles: str | None
    standard_type: str | None
    standard_value: float | None
    standard_units: str | None
    assay_chembl_id: str | None
    assay_description: str | None
    assay_type: str | None
    especie: str | None
    document_chembl_id: str | None
    document_year: int | None

    camada: Camada
    campos_ausentes: tuple[str, ...]
    sistema_expressao: str | None
    sistema_expressao_origem: str | None
    """'estruturado' ou 'heuristica_descricao'. Nunca None quando há sistema."""

    atividade_basal_mensuravel: bool
    grandeza: str
    """'eficacia', 'potencia', 'afinidade', 'ambigua' ou 'desconhecida'."""

    problemas: tuple[str, ...] = field(default_factory=tuple)
    """Avisos do próprio ChEMBL: data_validity_comment, potential_duplicate."""


def _float_ou_none(valor: Any) -> float | None:
    try:
        return float(valor) if valor is not None else None
    except (TypeError, ValueError):
        return None


def _int_ou_none(valor: Any) -> int | None:
    try:
        return int(valor) if valor is not None else None
    except (TypeError, ValueError):
        return None


def classificar_grandeza(standard_type: str | None) -> str:
    if not standard_type:
        return "desconhecida"
    t = standard_type.strip().lower()
    if t in TIPOS_EFICACIA:
        return "eficacia"
    if t in TIPOS_POTENCIA:
        return "potencia"
    if t in TIPOS_AFINIDADE:
        return "afinidade"
    if t in TIPOS_AMBIGUOS:
        return "ambigua"
    return "desconhecida"


def auditar_registro(bruto: dict[str, Any]) -> RegistroAuditado:
    """Audita um registro de atividade do ChEMBL contra os critérios da §9.4."""
    descricao = bruto.get("assay_description")
    especie = (bruto.get("target_organism") or "").strip() or None
    tipo_ensaio = (bruto.get("assay_type") or "").strip() or None

    sistema_estruturado = (bruto.get("assay_cell_type") or "").strip() or None
    if sistema_estruturado:
        sistema, origem = sistema_estruturado, "estruturado"
    else:
        detectado = detectar_sistema_expressao(descricao)
        sistema, origem = detectado, ("heuristica_descricao" if detectado else None)

    ausentes: list[str] = []
    if not especie:
        ausentes.append("especie")
    if not tipo_ensaio:
        ausentes.append("tipo_ensaio")
    if sistema is None:
        ausentes.append("sistema_expressao")

    if ausentes:
        camada = Camada.INELEGIVEL
    elif origem == "heuristica_descricao":
        # Campo inferido de texto livre não é campo curado. A diferença entre
        # inferir e curar é a diferença entre procedência e suposição.
        camada = Camada.PENDENTE_CURADORIA
    else:
        camada = Camada.ELEGIVEL

    problemas: list[str] = []
    if validade := bruto.get("data_validity_comment"):
        problemas.append(f"data_validity_comment: {validade}")
    if bruto.get("potential_duplicate"):
        problemas.append("potential_duplicate")
    if comentario := bruto.get("activity_comment"):
        problemas.append(f"activity_comment: {comentario}")

    return RegistroAuditado(
        molecule_chembl_id=bruto.get("molecule_chembl_id"),
        canonical_smiles=bruto.get("canonical_smiles"),
        standard_type=bruto.get("standard_type"),
        standard_value=_float_ou_none(bruto.get("standard_value")),
        standard_units=bruto.get("standard_units"),
        assay_chembl_id=bruto.get("assay_chembl_id"),
        assay_description=descricao,
        assay_type=tipo_ensaio,
        especie=especie,
        document_chembl_id=bruto.get("document_chembl_id"),
        document_year=_int_ou_none(bruto.get("document_year")),
        camada=camada,
        campos_ausentes=tuple(ausentes),
        sistema_expressao=sistema,
        sistema_expressao_origem=origem,
        atividade_basal_mensuravel=tem_atividade_basal_mensuravel(descricao),
        grandeza=classificar_grandeza(bruto.get("standard_type")),
        problemas=tuple(problemas),
    )


# ------------------------------------------------- classificação funcional

#: Faixas de corte **provisórias**, usadas apenas para estratificar a contagem
#: da Fase A. Os limiares definitivos são fixados na Fase B e registrados no
#: protocolo, antes do treino (§5.1 item 5). Trocar estes números aqui não é
#: ajuste de modelo — nenhum modelo existe — mas a contagem muda, e por isso o
#: relatório sempre imprime os valores usados.
CORTE_AGONISTA_TOTAL_PROVISORIO = 0.80
CORTE_AGONISTA_PARCIAL_MINIMO_PROVISORIO = 0.20
CORTE_AGONISTA_INVERSO_PROVISORIO = -0.05


def classificar_classe_funcional(
    *,
    emax_relativo: float | None,
    atividade_basal_mensuravel: bool,
    corte_total: float = CORTE_AGONISTA_TOTAL_PROVISORIO,
    corte_parcial_minimo: float = CORTE_AGONISTA_PARCIAL_MINIMO_PROVISORIO,
    corte_inverso: float = CORTE_AGONISTA_INVERSO_PROVISORIO,
) -> FunctionalClass:
    """Atribui classe funcional a partir de Emax relativo normalizado.

    Sem Emax relativo, a resposta é `INCONCLUSIVE` — não há classe a inferir de
    afinidade ou potência (§16).

    Emax relativo em torno de zero significa ausência de resposta própria. Isso
    é antagonismo, mas **qual** antagonismo depende de haver atividade
    constitutiva mensurável no sistema. Sem esse dado, a resposta é
    "antagonista, subtipo indeterminado" (§2.3) — a plataforma não escolhe entre
    neutro e inverso por conveniência.
    """
    if emax_relativo is None:
        return FunctionalClass.INCONCLUSIVE

    if emax_relativo >= corte_total:
        return FunctionalClass.FULL_AGONIST
    if emax_relativo >= corte_parcial_minimo:
        return FunctionalClass.PARTIAL_AGONIST
    if emax_relativo <= corte_inverso:
        if atividade_basal_mensuravel:
            return FunctionalClass.INVERSE_AGONIST
        return FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED
    if atividade_basal_mensuravel:
        return FunctionalClass.NEUTRAL_ANTAGONIST
    return FunctionalClass.ANTAGONIST_SUBTYPE_UNDETERMINED

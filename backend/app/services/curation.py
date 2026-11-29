"""Lógica da Curation Console, separada do banco.

A separação é a mesma do inventário e da ingestão: a regra é verificável sem
Postgres, e a camada de API só traduz linhas em contratos. Aqui vivem três
regras que a interface não pode contornar.
"""

from __future__ import annotations

from typing import Any

from backend.app.schemas.curation import (
    MINIMO_JUSTIFICATIVA,
    AcaoCuradoria,
    ItemDaFila,
    ProgressoCuradoria,
    TipoPendencia,
)

CAMPOS_OBRIGATORIOS = ("species", "expression_system", "assay_type")


class DecisaoInvalida(ValueError):
    """Decisão que a curadoria não pode registrar como está."""


def campos_ausentes(linha: dict[str, Any]) -> list[str]:
    """Campos da §9.4 ausentes. Em branco não conta como preenchido."""
    return [
        campo
        for campo in CAMPOS_OBRIGATORIOS
        if not (linha.get(campo) or "").strip()
    ]


def classificar_pendencia(linha: dict[str, Any]) -> TipoPendencia | None:
    """Que julgamento este registro pede, se pede algum.

    Sistema de expressão vem primeiro porque é o que destrava elegibilidade de
    treino; atividade basal decide apenas o subtipo de antagonismo (§2.3), que
    é informativo mas não bloqueia T1.
    """
    ausentes = campos_ausentes(linha)

    if "expression_system" in ausentes and linha.get("expression_system_candidate"):
        return TipoPendencia.SISTEMA_DE_EXPRESSAO

    if linha.get("basal_activity_measurable") is None and linha.get(
        "basal_activity_candidate"
    ):
        return TipoPendencia.ATIVIDADE_BASAL

    return None


def montar_item(linha: dict[str, Any]) -> ItemDaFila | None:
    """Traduz uma linha de ensaio em item de fila, ou None se nada a julgar."""
    tipo = classificar_pendencia(linha)
    if tipo is None:
        return None

    return ItemDaFila(
        assay_id=str(linha["id"]),
        external_assay_id=linha.get("external_assay_id"),
        tipo=tipo,
        description=linha.get("description"),
        species=linha.get("species"),
        assay_type=linha.get("assay_type"),
        expression_system=linha.get("expression_system"),
        expression_system_candidate=linha.get("expression_system_candidate"),
        expression_system_source=linha.get("expression_system_source"),
        basal_activity_measurable=linha.get("basal_activity_measurable"),
        basal_activity_candidate=linha.get("basal_activity_candidate"),
        reference_external_id=linha.get("reference_external_id"),
        reference_year=linha.get("reference_year"),
        medidas=int(linha.get("medidas") or 0),
        eligible_for_training=bool(linha.get("eligible_for_training")),
        campos_ausentes=campos_ausentes(linha),
    )


def montar_fila(linhas: list[dict[str, Any]]) -> list[ItemDaFila]:
    """Fila de julgamento, sem os registros que não pedem decisão."""
    itens = [item for linha in linhas if (item := montar_item(linha)) is not None]
    # Sistema de expressão antes de atividade basal: destrava treino.
    ordem = {
        TipoPendencia.SISTEMA_DE_EXPRESSAO: 0,
        TipoPendencia.ATIVIDADE_BASAL: 1,
        TipoPendencia.CONFLITO_DE_CLASSE: 2,
    }
    return sorted(itens, key=lambda i: (ordem[i.tipo], -i.medidas))


def validar_decisao(
    *,
    acao: AcaoCuradoria,
    justificativa: str,
    tipo: TipoPendencia,
    valor_confirmado: str | None,
    atividade_basal_confirmada: bool | None,
) -> None:
    """Regras que a interface não pode contornar.

    O banco já exige justificativa não vazia por CHECK. Aqui o piso é de
    conteúdo: 'ok' passa num CHECK de string não vazia e não permite refazer a
    curadoria quando uma regra muda, que é a razão de o campo existir (§11.3).
    """
    if len(justificativa.strip()) < MINIMO_JUSTIFICATIVA:
        raise DecisaoInvalida(
            f"Justificativa precisa de ao menos {MINIMO_JUSTIFICATIVA} caracteres. "
            "Decisão sem razão escrita não permite refazer a curadoria quando uma "
            "regra muda (§11.3)."
        )

    if acao is not AcaoCuradoria.CONFIRMAR:
        return

    if tipo is TipoPendencia.SISTEMA_DE_EXPRESSAO:
        if not (valor_confirmado or "").strip():
            raise DecisaoInvalida(
                "Confirmar sistema de expressão exige o valor que passa a ser oficial. "
                "Aceitar o candidato sem declará-lo gravaria uma suposição da "
                "heurística como dado curado (§9.4)."
            )
    elif tipo is TipoPendencia.ATIVIDADE_BASAL and atividade_basal_confirmada is None:
        raise DecisaoInvalida(
            "Confirmar atividade basal exige dizer se ela é mensurável. Nulo é 'não "
            "se sabe', e 'não se sabe' mantém o subtipo de antagonismo indeterminado "
            "(§2.3)."
        )


def montar_progresso(contagens: dict[str, int]) -> ProgressoCuradoria:
    """Progresso a partir de contagens do banco. Nada é estimado.

    `base_vazia` existe para que a interface diga 'nada ingerido' em vez de
    exibir zeros que parecem resultado (§8.5).
    """
    ensaios_total = contagens.get("ensaios_total", 0)
    return ProgressoCuradoria(
        ensaios_total=ensaios_total,
        ensaios_elegiveis=contagens.get("ensaios_elegiveis", 0),
        ensaios_pendentes=contagens.get("ensaios_pendentes", 0),
        ensaios_inelegiveis=contagens.get("ensaios_inelegiveis", 0),
        conflitos_abertos=contagens.get("conflitos_abertos", 0),
        conflitos_resolvidos=contagens.get("conflitos_resolvidos", 0),
        decisoes_registradas=contagens.get("decisoes_registradas", 0),
        decisoes_com_dupla_anotacao=contagens.get("decisoes_com_dupla_anotacao", 0),
        ligantes=contagens.get("ligantes", 0),
        medidas=contagens.get("medidas", 0),
        normalizacoes=contagens.get("normalizacoes", 0),
        base_vazia=ensaios_total == 0 and contagens.get("ligantes", 0) == 0,
    )

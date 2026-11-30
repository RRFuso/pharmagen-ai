"""Endpoints da Curation Console (§11.3).

A lógica está em `services/curation.py` e é testada sem banco. Aqui só há
tradução de linhas para contratos e a transação da decisão.

Uma escolha de desenho visível na resposta: `eligible_for_training` é **lida
do banco depois** da decisão, nunca inferida. A coluna é gerada (§9.4), e
reportar um valor calculado em Python abriria a possibilidade de a interface
afirmar elegibilidade que o banco não concedeu.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.database.session import get_db
from backend.app.models.chemistry import Ligand
from backend.app.models.curation import (
    ConflictStatus,
    CurationConflict,
    CurationDecision,
    CurationOutcome,
    CurationRule,
)
from backend.app.models.evidence import (
    ExperimentalAssay,
    ExperimentalResult,
    NormalizationRecord,
    Reference,
)
from backend.app.models.identity import User
from backend.app.models.targets import ProteinTarget
from backend.app.schemas.curation import (
    AcaoCuradoria,
    ConcordanciaResponse,
    ConflitoNaFila,
    DecisaoRequest,
    DecisaoResponse,
    ItemDaFila,
    ProgressoCuradoria,
    RegraDeCuradoria,
    TipoPendencia,
)
from backend.app.services.concordancia import medir, parear_decisoes
from backend.app.services.curation import (
    DecisaoInvalida,
    classificar_pendencia,
    montar_fila,
    montar_progresso,
    validar_decisao,
)
from curation.rules.base import regras_por_codigo

router = APIRouter(prefix="/curation", tags=["curation"])
log = get_logger(__name__)

DESFECHO = {
    AcaoCuradoria.CONFIRMAR: CurationOutcome.APPROVED,
    AcaoCuradoria.REJEITAR: CurationOutcome.REJECTED,
    AcaoCuradoria.INCONCLUSIVO: CurationOutcome.INCONCLUSIVE,
}


def _contar(db: Session, consulta) -> int:
    return int(db.execute(consulta).scalar_one() or 0)


@router.get("/progress", response_model=ProgressoCuradoria)
def progresso(db: Session = Depends(get_db)) -> ProgressoCuradoria:
    """Estado real da curadoria. Base vazia é reportada como vazia."""
    assay = ExperimentalAssay
    pendentes = _contar(
        db,
        select(func.count())
        .select_from(assay)
        .where(
            assay.eligible_for_training.is_(False),
            assay.expression_system_candidate.isnot(None),
        ),
    )
    total = _contar(db, select(func.count()).select_from(assay))
    elegiveis = _contar(
        db,
        select(func.count()).select_from(assay).where(assay.eligible_for_training.is_(True)),
    )

    return montar_progresso(
        {
            "ensaios_total": total,
            "ensaios_elegiveis": elegiveis,
            "ensaios_pendentes": pendentes,
            "ensaios_inelegiveis": total - elegiveis - pendentes,
            "conflitos_abertos": _contar(
                db,
                select(func.count())
                .select_from(CurationConflict)
                .where(CurationConflict.status == ConflictStatus.OPEN),
            ),
            "conflitos_resolvidos": _contar(
                db,
                select(func.count())
                .select_from(CurationConflict)
                .where(CurationConflict.status == ConflictStatus.RESOLVED),
            ),
            "decisoes_registradas": _contar(
                db, select(func.count()).select_from(CurationDecision)
            ),
            "decisoes_com_dupla_anotacao": _contar(
                db,
                select(func.count())
                .select_from(CurationDecision)
                .where(CurationDecision.is_double_annotation.is_(True)),
            ),
            "ligantes": _contar(db, select(func.count()).select_from(Ligand)),
            "medidas": _contar(db, select(func.count()).select_from(ExperimentalResult)),
            "normalizacoes": _contar(
                db, select(func.count()).select_from(NormalizationRecord)
            ),
        }
    )


@router.get("/queue", response_model=list[ItemDaFila])
def fila(
    limite: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ItemDaFila]:
    """Fila de registros aguardando julgamento."""
    assay = ExperimentalAssay
    contagem_medidas = (
        select(ExperimentalResult.assay_id, func.count().label("medidas"))
        .group_by(ExperimentalResult.assay_id)
        .subquery()
    )

    linhas = db.execute(
        select(
            assay.id,
            assay.external_assay_id,
            assay.description,
            assay.species,
            assay.assay_type,
            assay.expression_system,
            assay.expression_system_candidate,
            assay.expression_system_source,
            assay.basal_activity_measurable,
            assay.basal_activity_candidate,
            assay.eligible_for_training,
            Reference.external_document_id.label("reference_external_id"),
            Reference.year.label("reference_year"),
            func.coalesce(contagem_medidas.c.medidas, 0).label("medidas"),
        )
        .join(Reference, Reference.id == assay.reference_id)
        .outerjoin(contagem_medidas, contagem_medidas.c.assay_id == assay.id)
        .where(assay.eligible_for_training.is_(False))
        .limit(limite * 4)
    ).mappings()

    return montar_fila([dict(linha) for linha in linhas])[:limite]


@router.get("/conflicts", response_model=list[ConflitoNaFila])
def conflitos(
    limite: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ConflitoNaFila]:
    """Conflitos de classe funcional abertos (§11.3)."""
    linhas = db.execute(
        select(
            CurationConflict.id,
            Ligand.parent_inchikey,
            ProteinTarget.uniprot_accession,
            CurationConflict.divergent_classes,
            CurationConflict.spans_articles,
            CurationConflict.status,
        )
        .join(Ligand, Ligand.id == CurationConflict.ligand_id)
        .join(ProteinTarget, ProteinTarget.id == CurationConflict.target_id)
        .where(CurationConflict.status == ConflictStatus.OPEN)
        .limit(limite)
    ).mappings()

    return [
        ConflitoNaFila(
            conflict_id=str(linha["id"]),
            parent_inchikey=linha["parent_inchikey"],
            uniprot_accession=linha["uniprot_accession"],
            divergent_classes=linha["divergent_classes"] or {},
            spans_articles=bool(linha["spans_articles"]),
            status=str(linha["status"]),
        )
        for linha in linhas
    ]


@router.post(
    "/assays/{assay_id}/decisions",
    response_model=DecisaoResponse,
    status_code=status.HTTP_201_CREATED,
)
def decidir(
    assay_id: uuid.UUID,
    pedido: DecisaoRequest,
    db: Session = Depends(get_db),
) -> DecisaoResponse:
    """Registra uma decisão de curadoria sobre um ensaio.

    Confirmar o sistema de expressão escreve o campo oficial, e a coluna
    gerada passa a conceder elegibilidade de treino — por isso a confirmação
    exige valor declarado, e não aceitação tácita do candidato.
    """
    ensaio = db.get(ExperimentalAssay, assay_id)
    if ensaio is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ensaio não encontrado")

    tipo = classificar_pendencia(
        {
            "species": ensaio.species,
            "expression_system": ensaio.expression_system,
            "assay_type": ensaio.assay_type,
            "expression_system_candidate": ensaio.expression_system_candidate,
            "basal_activity_measurable": ensaio.basal_activity_measurable,
            "basal_activity_candidate": ensaio.basal_activity_candidate,
        }
    )
    if tipo is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Este ensaio não tem pendência de curadoria"
        )

    try:
        validar_decisao(
            acao=pedido.acao,
            justificativa=pedido.justificativa,
            tipo=tipo,
            valor_confirmado=pedido.valor_confirmado,
            atividade_basal_confirmada=pedido.atividade_basal_confirmada,
        )
    except DecisaoInvalida as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    curador = db.execute(select(User).limit(1)).scalar_one_or_none()
    if curador is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Nenhum curador cadastrado: decisão sem autoria não é auditável (§9.2)",
        )

    regra_id = None
    if pedido.regra:
        regra_id = db.execute(
            select(CurationRule.id)
            .where(CurationRule.code == pedido.regra, CurationRule.active.is_(True))
            .order_by(CurationRule.version.desc())
            .limit(1)
        ).scalar_one_or_none()

    if pedido.acao is AcaoCuradoria.CONFIRMAR:
        if tipo is TipoPendencia.SISTEMA_DE_EXPRESSAO:
            ensaio.expression_system = (pedido.valor_confirmado or "").strip()
        elif tipo is TipoPendencia.ATIVIDADE_BASAL:
            ensaio.basal_activity_measurable = pedido.atividade_basal_confirmada

    decisao = CurationDecision(
        experimental_assay_id=ensaio.id,
        curation_rule_id=regra_id,
        curator_user_id=curador.id,
        outcome=DESFECHO[pedido.acao],
        justification=pedido.justificativa.strip(),
        is_double_annotation=pedido.dupla_anotacao,
    )
    db.add(decisao)
    db.commit()

    # Recarrega: a elegibilidade vem da coluna gerada, não de cálculo local.
    db.refresh(ensaio)
    log.info(
        "curation.decision",
        assay_id=str(ensaio.id),
        acao=pedido.acao.value,
        eligible_for_training=ensaio.eligible_for_training,
        dupla_anotacao=pedido.dupla_anotacao,
    )

    return DecisaoResponse(
        decision_id=str(decisao.id),
        assay_id=str(ensaio.id),
        conflict_id=None,
        acao=pedido.acao,
        eligible_for_training=ensaio.eligible_for_training,
        decidido_em=decisao.created_at,
    )


@router.get("/agreement", response_model=ConcordanciaResponse)
def concordancia(db: Session = Depends(get_db)) -> ConcordanciaResponse:
    """Concordância entre anotadores sobre a amostra dupla-anotada.

    Curador único não mede a reprodutibilidade do próprio juízo. Este endpoint
    existe para que a lacuna seja visível enquanto existir, e para que o número
    exista assim que um segundo farmacólogo anotar a amostra.
    """
    linhas = db.execute(
        select(
            CurationDecision.experimental_assay_id.label("assay_id"),
            CurationDecision.curator_user_id,
            CurationDecision.outcome,
            CurationDecision.is_double_annotation,
            CurationDecision.created_at.label("decided_at"),
        ).where(CurationDecision.experimental_assay_id.isnot(None))
    ).mappings()

    registros = [dict(linha) for linha in linhas]
    resultado = medir(parear_decisoes(registros))

    return ConcordanciaResponse(
        **resultado.as_dict(),
        decisoes_totais=len(registros),
        decisoes_marcadas_como_independentes=sum(
            1 for r in registros if r["is_double_annotation"]
        ),
    )


@router.get("/rules", response_model=list[RegraDeCuradoria])
def regras(db: Session = Depends(get_db)) -> list[RegraDeCuradoria]:
    """Regras de curadoria registradas, com a versão sob a qual valem."""
    catalogo = regras_por_codigo()
    linhas = db.execute(
        select(CurationRule).order_by(CurationRule.code, CurationRule.version.desc())
    ).scalars()

    return [
        RegraDeCuradoria(
            code=regra.code,
            version=regra.version,
            description=regra.description,
            document_section=regra.document_section,
            active=regra.active,
            automatizada=bool(
                (base := catalogo.get(regra.code)) and base.implementada_em is not None
            ),
        )
        for regra in linhas
    ]

"""Aplicação do plano de ingestão no banco (§9).

Separado de `ingestao.planejar()` de propósito: a regra de ingestão é testável
sem banco, e esta camada só executa o que o plano já decidiu.

**Não verificado neste ambiente.** O esquema usa recursos específicos do
PostgreSQL — coluna gerada, JSONB, UUID — e não havia banco disponível quando
este módulo foi escrito. O DDL foi conferido em SQL offline e as regras de
ingestão têm teste; a execução contra Postgres real é a primeira coisa a
validar quando o ambiente existir. Os testes deste módulo estão marcados
`requires_db`.

Idempotência por chave natural: reexecutar a ingestão não duplica. Alvo por
UniProt, ligante por InChIKey de parente, artigo e ensaio por identificador
externo, medida pela chave natural de `uq_result_natural`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.models.chemistry import Ligand
from backend.app.models.curation import ConflictStatus, CurationConflict
from backend.app.models.evidence import (
    ExperimentalAssay,
    ExperimentalResult,
    MeasurementKind,
    NormalizationRecord,
    Reference,
)
from backend.app.models.execution import DataProvenance
from backend.app.models.targets import ProteinTarget
from curation.pipeline.ingestao import PlanoDeIngestao


@dataclass(slots=True)
class ResultadoAplicacao:
    alvo_id: uuid.UUID
    proveniencia_id: uuid.UUID | None
    ligantes_gravados: int
    artigos_gravados: int
    ensaios_gravados: int
    medidas_gravadas: int
    normalizacoes_gravadas: int
    conflitos_abertos: int
    normalizacoes_nao_resolvidas: int

    def resumo(self) -> dict[str, Any]:
        return {
            "alvo_id": str(self.alvo_id),
            "proveniencia_id": str(self.proveniencia_id) if self.proveniencia_id else None,
            "ligantes": self.ligantes_gravados,
            "artigos": self.artigos_gravados,
            "ensaios": self.ensaios_gravados,
            "medidas": self.medidas_gravadas,
            "normalizacoes": self.normalizacoes_gravadas,
            "conflitos_abertos": self.conflitos_abertos,
            "normalizacoes_nao_resolvidas": self.normalizacoes_nao_resolvidas,
        }


def _upsert_retornando_id(sessao: Session, modelo, valores: dict[str, Any], chaves: list[str]):
    """Insere ou recupera, devolvendo o id. Sem UPDATE: fonte não sobrescreve curadoria.

    `ON CONFLICT DO NOTHING` em vez de `DO UPDATE` por decisão: se um curador
    já corrigiu um campo, uma reingestão da mesma fonte não deve desfazer a
    correção. Reconciliação de divergência entre fonte e curadoria é trabalho
    da Curation Console, com decisão registrada (§11.3).
    """
    comando = (
        insert(modelo)
        .values(**valores)
        .on_conflict_do_nothing(index_elements=chaves)
        .returning(modelo.id)
    )
    identificador = sessao.execute(comando).scalar_one_or_none()
    if identificador is not None:
        return identificador, True

    condicoes = [getattr(modelo, chave) == valores[chave] for chave in chaves]
    return sessao.execute(select(modelo.id).where(*condicoes)).scalar_one(), False


def aplicar(
    plano: PlanoDeIngestao,
    sessao: Session,
    *,
    proveniencia: dict[str, Any] | None = None,
    nome_do_alvo: str = "",
    organismo: str = "",
) -> ResultadoAplicacao:
    """Grava o plano. Uma transação; o chamador faz commit."""
    registro_proveniencia: uuid.UUID | None = None
    if proveniencia:
        prov = DataProvenance(
            source_name=proveniencia.get("source_name", "desconhecida"),
            source_version=proveniencia.get("source_version"),
            retrieved_at=datetime.now(UTC),
            license_code=proveniencia["license_code"],
            share_alike=bool(proveniencia.get("share_alike", False)),
            commercial_use_permitted=bool(proveniencia.get("commercial_use_permitted", False)),
            license_url=proveniencia.get("license_url"),
        )
        sessao.add(prov)
        sessao.flush()
        registro_proveniencia = prov.id

    alvo_id, _ = _upsert_retornando_id(
        sessao,
        ProteinTarget,
        {
            "id": uuid.uuid4(),
            "uniprot_accession": plano.uniprot_accession,
            "preferred_name": nome_do_alvo or plano.uniprot_accession,
            "organism": organismo or "desconhecido",
        },
        ["uniprot_accession"],
    )

    ligantes: dict[str, uuid.UUID] = {}
    gravados_ligantes = 0
    for chave, intencao in plano.ligantes.items():
        identificador, novo = _upsert_retornando_id(
            sessao,
            Ligand,
            {
                "id": uuid.uuid4(),
                "parent_inchikey": intencao.parent_inchikey,
                "parent_inchi": intencao.parent_inchi,
                "parent_smiles": intencao.parent_smiles,
                "scaffold_smiles": intencao.scaffold_smiles or None,
                "observed_salt_forms": intencao.observed_salt_forms,
                "data_provenance_id": registro_proveniencia,
            },
            ["parent_inchikey"],
        )
        ligantes[chave] = identificador
        gravados_ligantes += int(novo)

    artigos: dict[str, uuid.UUID] = {}
    gravados_artigos = 0
    for chave, intencao in plano.artigos.items():
        identificador, novo = _upsert_retornando_id(
            sessao,
            Reference,
            {
                "id": uuid.uuid4(),
                "external_document_id": intencao.external_document_id,
                "year": intencao.year,
                "data_provenance_id": registro_proveniencia,
            },
            ["external_document_id"],
        )
        artigos[chave] = identificador
        gravados_artigos += int(novo)

    ensaios: dict[str, uuid.UUID] = {}
    gravados_ensaios = 0
    for chave, intencao in plano.ensaios.items():
        identificador, novo = _upsert_retornando_id(
            sessao,
            ExperimentalAssay,
            {
                "id": uuid.uuid4(),
                "external_assay_id": intencao.external_assay_id,
                "reference_id": artigos[intencao.external_document_id],
                "target_id": alvo_id,
                "description": intencao.description,
                "assay_type": intencao.assay_type,
                "species": intencao.species,
                "expression_system": intencao.expression_system,
                "expression_system_candidate": intencao.expression_system_candidate,
                "expression_system_source": intencao.expression_system_source,
                "basal_activity_candidate": intencao.basal_activity_candidate,
                "basal_activity_source": intencao.basal_activity_source,
                "data_provenance_id": registro_proveniencia,
            },
            ["external_assay_id"],
        )
        ensaios[chave] = identificador
        gravados_ensaios += int(novo)

    medidas: dict[str, uuid.UUID] = {}
    gravadas_medidas = 0
    for intencao in plano.medidas:
        try:
            grandeza = MeasurementKind(intencao.measurement_kind)
        except ValueError:
            continue
        identificador, novo = _upsert_retornando_id(
            sessao,
            ExperimentalResult,
            {
                "id": uuid.uuid4(),
                "assay_id": ensaios[intencao.external_assay_id],
                "ligand_id": ligantes[intencao.parent_inchikey],
                "measurement_kind": grandeza,
                "value_original": intencao.value_original,
                "unit_original": intencao.unit_original,
                "replicates": intencao.replicates,
                "quality_judgement": intencao.quality_judgement,
                "source_comment": intencao.source_comment,
            },
            ["assay_id", "ligand_id", "measurement_kind", "value_original"],
        )
        medidas[intencao.chave] = identificador
        gravadas_medidas += int(novo)

    gravadas_normalizacoes = 0
    nao_resolvidas = 0
    for intencao in plano.normalizacoes:
        alvo_medida = medidas.get(intencao.chave_medida)
        referencia_medida = medidas.get(intencao.chave_medida_referencia)
        if alvo_medida is None or referencia_medida is None:
            nao_resolvidas += 1
            continue
        _upsert_retornando_id(
            sessao,
            NormalizationRecord,
            {
                "id": uuid.uuid4(),
                "result_id": alvo_medida,
                "reference_result_id": referencia_medida,
                "relative_emax": intencao.relative_emax,
                "same_article": intencao.same_article,
                "same_assay": intencao.same_assay,
            },
            ["result_id"],
        )
        gravadas_normalizacoes += 1

    conflitos = 0
    for intencao in plano.conflitos:
        _upsert_retornando_id(
            sessao,
            CurationConflict,
            {
                "id": uuid.uuid4(),
                "ligand_id": ligantes[intencao.parent_inchikey],
                "target_id": alvo_id,
                "divergent_classes": intencao.divergent_classes,
                "spans_articles": intencao.spans_articles,
                "status": ConflictStatus.OPEN,
            },
            ["ligand_id", "target_id"],
        )
        conflitos += 1

    sessao.flush()
    return ResultadoAplicacao(
        alvo_id=alvo_id,
        proveniencia_id=registro_proveniencia,
        ligantes_gravados=gravados_ligantes,
        artigos_gravados=gravados_artigos,
        ensaios_gravados=gravados_ensaios,
        medidas_gravadas=gravadas_medidas,
        normalizacoes_gravadas=gravadas_normalizacoes,
        conflitos_abertos=conflitos,
        normalizacoes_nao_resolvidas=nao_resolvidas,
    )

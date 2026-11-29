"""Ingestão: do registro bruto do ChEMBL para o esquema da §9.

Decisão separada de IO, como na contagem. `planejar()` é puro e devolve o que
*seria* gravado; `aplicar()` executa. A separação existe porque a regra de
ingestão é onde se decide o que entra no conjunto de treino, e essa regra
precisa ser verificável sem banco.

## O que a ingestão NUNCA faz

**Não escreve valor heurístico em campo oficial.** O sistema de expressão
detectado por expressão regular sobre a descrição do ensaio vai para
`expression_system_candidate`, com a origem registrada. O campo
`expression_system` fica nulo até um curador confirmar. Como
`eligible_for_training` é coluna gerada a partir dos campos oficiais (§9.4), as
três camadas do inventário — elegível, pendente de curadoria, inelegível —
passam a ser propriedade do banco: um registro com sistema apenas heurístico
**não treina**, e nenhum caminho de código consegue mudar isso sem passar pela
curadoria.

**Não ingere ligante que não canoniza.** Sem InChIKey de parente não há
garantia de que o ligante não é duplicata de sal ou tautômero (§9.3). O
registro é rejeitado com motivo, não gravado com identidade provisória.

**Não grava Emax relativo solto.** O valor relativo só existe como
`normalization_records`, apontando para a medida da referência, com mesmo
artigo e mesmo ensaio (§5.1, item 1).

**Não grava sem proveniência.** Licença por registro, não por base (§14.1,
ADR 0003).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from backend.app.core.pharmacology_rules import FunctionalClass
from curation.pipeline.elegibilidade import (
    Camada,
    RegistroAuditado,
    auditar_registro,
    classificar_classe_funcional,
)
from curation.pipeline.harmonizacao import harmonizar
from curation.pipeline.quimica import identificar


class MotivoRejeicao:
    SEM_CANONIZACAO = "smiles_nao_canoniza"
    SEM_LIGANTE = "molecula_sem_identificador"
    SEM_ENSAIO = "ensaio_nao_identificado"
    SEM_ARTIGO = "artigo_nao_identificado"
    GRANDEZA_DESCONHECIDA = "grandeza_de_medida_nao_reconhecida"
    GRANDEZA_AMBIGUA = "grandeza_ambigua_no_chembl"
    REFERENCIA_NAO_RESOLVIDA = "medida_do_agonista_de_referencia_nao_encontrada"


@dataclass(frozen=True, slots=True)
class IntencaoLigante:
    parent_inchikey: str
    parent_inchi: str
    parent_smiles: str
    scaffold_smiles: str
    observed_salt_forms: str | None


@dataclass(frozen=True, slots=True)
class IntencaoArtigo:
    external_document_id: str
    year: int | None


@dataclass(frozen=True, slots=True)
class IntencaoEnsaio:
    external_assay_id: str
    external_document_id: str
    description: str | None
    assay_type: str | None
    species: str | None
    expression_system: str | None
    """Só preenchido quando veio como dado estruturado. Heurística vai em candidate."""

    expression_system_candidate: str | None
    expression_system_source: str | None
    basal_activity_candidate: bool | None
    basal_activity_source: str | None

    @property
    def elegivel_para_treino(self) -> bool:
        """Replica a coluna gerada (§9.4), para verificação sem banco."""
        return all(
            bool(campo and campo.strip())
            for campo in (self.species, self.expression_system, self.assay_type)
        )


@dataclass(frozen=True, slots=True)
class IntencaoMedida:
    external_assay_id: str
    parent_inchikey: str
    measurement_kind: str
    value_original: float | None
    unit_original: str | None
    replicates: int | None
    quality_judgement: str | None
    source_comment: str | None
    chave: str
    """Identidade local da medida, usada para ligar normalizações."""


@dataclass(frozen=True, slots=True)
class IntencaoNormalizacao:
    chave_medida: str
    chave_medida_referencia: str
    relative_emax: float
    same_article: bool = True
    same_assay: bool = True


@dataclass(frozen=True, slots=True)
class IntencaoConflito:
    parent_inchikey: str
    uniprot_accession: str
    divergent_classes: dict[str, list[str]]
    spans_articles: bool


@dataclass(slots=True)
class PlanoDeIngestao:
    """O que seria gravado, sem gravar nada."""

    uniprot_accession: str
    ligantes: dict[str, IntencaoLigante] = field(default_factory=dict)
    artigos: dict[str, IntencaoArtigo] = field(default_factory=dict)
    ensaios: dict[str, IntencaoEnsaio] = field(default_factory=dict)
    medidas: list[IntencaoMedida] = field(default_factory=list)
    normalizacoes: list[IntencaoNormalizacao] = field(default_factory=list)
    conflitos: list[IntencaoConflito] = field(default_factory=list)
    rejeicoes: dict[str, int] = field(default_factory=dict)
    rejeicoes_normalizacao: dict[str, int] = field(default_factory=dict)

    @property
    def ensaios_elegiveis(self) -> int:
        return sum(1 for e in self.ensaios.values() if e.elegivel_para_treino)

    @property
    def ensaios_pendentes_de_curadoria(self) -> int:
        return sum(
            1
            for e in self.ensaios.values()
            if not e.elegivel_para_treino and e.expression_system_candidate
        )

    def resumo(self) -> dict[str, Any]:
        return {
            "uniprot": self.uniprot_accession,
            "ligantes": len(self.ligantes),
            "artigos": len(self.artigos),
            "ensaios": len(self.ensaios),
            "ensaios_elegiveis": self.ensaios_elegiveis,
            "ensaios_pendentes_de_curadoria": self.ensaios_pendentes_de_curadoria,
            "medidas": len(self.medidas),
            "normalizacoes": len(self.normalizacoes),
            "conflitos": len(self.conflitos),
            "rejeicoes": self.rejeicoes,
            "rejeicoes_normalizacao": self.rejeicoes_normalizacao,
        }


def _chave_medida(assay_id: str, inchikey: str, kind: str, valor: float | None) -> str:
    return f"{assay_id}|{inchikey}|{kind}|{valor}"


def _intencao_ensaio(registro: RegistroAuditado, bruto: dict[str, Any]) -> IntencaoEnsaio:
    estruturado = (bruto.get("assay_cell_type") or "").strip() or None
    if estruturado:
        oficial, candidato, origem = estruturado, estruturado, "structured"
    else:
        oficial, candidato = None, registro.sistema_expressao
        origem = "heuristic_description" if candidato else None

    basal = registro.atividade_basal_mensuravel
    return IntencaoEnsaio(
        external_assay_id=registro.assay_chembl_id or "",
        external_document_id=registro.document_chembl_id or "",
        description=registro.assay_description,
        assay_type=registro.assay_type,
        species=registro.especie,
        expression_system=oficial,
        expression_system_candidate=candidato,
        expression_system_source=origem,
        basal_activity_candidate=True if basal else None,
        basal_activity_source="heuristic_description" if basal else None,
    )


def planejar(
    *,
    uniprot_accession: str,
    atividades: list[dict[str, Any]],
    referencia_ids: set[str],
) -> PlanoDeIngestao:
    """Monta o plano de ingestão. Puro: nenhuma conexão, nenhuma escrita."""
    plano = PlanoDeIngestao(uniprot_accession=uniprot_accession)
    rejeicoes: Counter[str] = Counter()
    auditados: list[tuple[RegistroAuditado, dict[str, Any], str]] = []
    chembl_para_inchikey: dict[str, str] = {}

    for bruto in atividades:
        registro = auditar_registro(bruto)

        if not registro.molecule_chembl_id:
            rejeicoes[MotivoRejeicao.SEM_LIGANTE] += 1
            continue
        if not registro.assay_chembl_id:
            rejeicoes[MotivoRejeicao.SEM_ENSAIO] += 1
            continue
        if not registro.document_chembl_id:
            rejeicoes[MotivoRejeicao.SEM_ARTIGO] += 1
            continue
        if registro.grandeza == "ambigua":
            rejeicoes[MotivoRejeicao.GRANDEZA_AMBIGUA] += 1
            continue
        if registro.grandeza == "desconhecida":
            rejeicoes[MotivoRejeicao.GRANDEZA_DESCONHECIDA] += 1
            continue

        identidade = identificar(registro.canonical_smiles)
        if identidade is None:
            rejeicoes[MotivoRejeicao.SEM_CANONIZACAO] += 1
            continue

        chave = identidade.inchikey
        if chave not in plano.ligantes:
            salto = registro.canonical_smiles
            plano.ligantes[chave] = IntencaoLigante(
                parent_inchikey=chave,
                parent_inchi="",
                parent_smiles=identidade.smiles_parente,
                scaffold_smiles=identidade.scaffold_smiles,
                observed_salt_forms=salto if salto != identidade.smiles_parente else None,
            )

        plano.artigos.setdefault(
            registro.document_chembl_id,
            IntencaoArtigo(
                external_document_id=registro.document_chembl_id,
                year=registro.document_year,
            ),
        )
        plano.ensaios.setdefault(
            registro.assay_chembl_id, _intencao_ensaio(registro, bruto)
        )

        chave_medida = _chave_medida(
            registro.assay_chembl_id, chave, registro.standard_type or "", registro.standard_value
        )
        plano.medidas.append(
            IntencaoMedida(
                external_assay_id=registro.assay_chembl_id,
                parent_inchikey=chave,
                measurement_kind=registro.standard_type or "",
                value_original=registro.standard_value,
                unit_original=registro.standard_units,
                replicates=None,
                quality_judgement=None,
                source_comment="; ".join(registro.problemas) or None,
                chave=chave_medida,
            )
        )
        chembl_para_inchikey[registro.molecule_chembl_id] = chave
        auditados.append((registro, bruto, chave))

    _planejar_normalizacoes(plano, auditados, referencia_ids, chembl_para_inchikey)
    plano.rejeicoes = dict(rejeicoes)
    return plano


def _planejar_normalizacoes(
    plano: PlanoDeIngestao,
    auditados: list[tuple[RegistroAuditado, dict[str, Any], str]],
    referencia_ids: set[str],
    chembl_para_inchikey: dict[str, str],
) -> None:
    """Normalizações e conflitos, a partir da harmonização já implementada."""
    utilizaveis = [r for r, _, _ in auditados if r.camada is not Camada.INELEGIVEL]
    resultado = harmonizar(utilizaveis, referencia_ids=referencia_ids)

    por_registro = {id(r): chave for r, _, chave in auditados}
    classes: dict[str, dict[str, set[str]]] = {}

    # Para cada (ensaio, ligante), a chave da medida de maior valor — a mesma
    # escolha que `harmonizar` faz para a referência: resposta máxima do
    # sistema naquele ensaio.
    melhor: dict[tuple[str, str], tuple[float, str]] = {}
    for medida in plano.medidas:
        chave_par = (medida.external_assay_id, medida.parent_inchikey)
        valor = medida.value_original if medida.value_original is not None else float("-inf")
        atual = melhor.get(chave_par)
        if atual is None or valor > atual[0]:
            melhor[chave_par] = (valor, medida.chave)
    medidas_por_ensaio = {par: ref[1] for par, ref in melhor.items()}

    for item in resultado.harmonizados:
        inchikey = por_registro.get(id(item.registro))
        if inchikey is None:
            continue

        assay_id = item.registro.assay_chembl_id or ""
        chave = _chave_medida(
            assay_id, inchikey, item.registro.standard_type or "", item.registro.standard_value
        )

        # A medida da referência é resolvida de verdade, não por placeholder:
        # `aplicar()` precisa do registro exato para gravar a procedência da
        # normalização, e um rótulo simbólico quebraria silenciosamente ali.
        inchikey_referencia = chembl_para_inchikey.get(
            item.referencia_molecule_chembl_id
        )
        chave_referencia = medidas_por_ensaio.get((assay_id, inchikey_referencia))
        if chave_referencia is None:
            plano.rejeicoes_normalizacao[
                MotivoRejeicao.REFERENCIA_NAO_RESOLVIDA
            ] = plano.rejeicoes_normalizacao.get(
                MotivoRejeicao.REFERENCIA_NAO_RESOLVIDA, 0
            ) + 1
        else:
            plano.normalizacoes.append(
                IntencaoNormalizacao(
                    chave_medida=chave,
                    chave_medida_referencia=chave_referencia,
                    relative_emax=item.emax_relativo,
                )
            )

        classe = classificar_classe_funcional(
            emax_relativo=item.emax_relativo,
            atividade_basal_mensuravel=item.registro.atividade_basal_mensuravel,
        ).value
        documento = item.registro.document_chembl_id or "(sem artigo)"
        classes.setdefault(inchikey, {}).setdefault(classe, set()).add(documento)

    for inchikey, por_classe in classes.items():
        if len(por_classe) <= 1:
            continue
        documentos = {d for docs in por_classe.values() for d in docs}
        plano.conflitos.append(
            IntencaoConflito(
                parent_inchikey=inchikey,
                uniprot_accession=plano.uniprot_accession,
                divergent_classes={k: sorted(v) for k, v in sorted(por_classe.items())},
                spans_articles=len(documentos) > 1,
            )
        )


def classes_do_plano(plano: PlanoDeIngestao) -> dict[str, int]:
    """Classes funcionais implicadas pelo plano, para conferência cruzada.

    Serve de verificação independente contra o inventário: se os dois caminhos
    discordarem, um deles está errado e o relatório deve dizer isso.
    """
    contagem: Counter[str] = Counter()
    conflitantes = {c.parent_inchikey for c in plano.conflitos}
    vistos: set[tuple[str, str]] = set()

    for norma in plano.normalizacoes:
        inchikey = norma.chave_medida.split("|")[1]
        if inchikey in conflitantes:
            continue
        ensaio = plano.ensaios.get(norma.chave_medida.split("|")[0])
        if ensaio is None or not ensaio.elegivel_para_treino:
            continue
        classe = classificar_classe_funcional(
            emax_relativo=norma.relative_emax,
            atividade_basal_mensuravel=bool(ensaio.basal_activity_candidate),
        ).value
        if (inchikey, classe) not in vistos:
            vistos.add((inchikey, classe))
            contagem[classe] += 1

    for classe in FunctionalClass:
        contagem.setdefault(classe.value, 0)
    return dict(sorted(contagem.items()))

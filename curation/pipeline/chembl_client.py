"""Cliente do ChEMBL para o inventário da Fase A.

Três requisitos que não são opcionais:

- **Proveniência por consulta** (§9.2): versão da base, data de obtenção e
  licença ficam registradas. O ChEMBL é CC-BY-SA 3.0, com share-alike sobre
  base derivada (§14.1, ADR 0003).
- **Cache em disco**: a contagem é reexecutada muitas vezes enquanto as regras
  de elegibilidade se ajustam. Sem cache, cada ajuste é uma nova maratona de
  requisições contra um serviço público.
- **Nenhum dado inventado**: se a API não responde, o erro sobe. Não há valor
  plausível de fallback (§8.5).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "https://www.ebi.ac.uk/chembl/api/data"
PAGE_SIZE = 1000

LICENCA = {
    "source_name": "ChEMBL",
    "license_code": "CC-BY-SA-3.0",
    "share_alike": True,
    "commercial_use_permitted": True,
    "license_url": (
        "https://chembl.gitbook.io/chembl-interface-documentation/"
        "frequently-asked-questions/general-questions"
    ),
}

#: Campos cuja presença no recurso `activity` não está documentada. Se a API
#: recusar a requisição por causa deles, a coleta repete sem eles e registra a
#: degradação — em vez de falhar inteira na primeira chamada.
#:
#: `assay_cell_type` é o caso concreto: a documentação do ChEMBL descreve o
#: recurso `activity` sem listar seus campos, então não há como confirmar de
#: antemão. Sem ele, o sistema de expressão cai para heurística e o registro
#: vira PENDENTE_CURADORIA — que é o comportamento correto, não uma falha.
CAMPOS_INCERTOS = frozenset({"assay_cell_type"})

#: Campos pedidos à API. Lista explícita em vez de payload completo: o que não
#: é pedido não é usado, e o que é usado está declarado aqui.
CAMPOS_ATIVIDADE = (
    "molecule_chembl_id",
    "canonical_smiles",
    "standard_type",
    "standard_relation",
    "standard_value",
    "standard_units",
    "standard_flag",
    "pchembl_value",
    "activity_comment",
    "data_validity_comment",
    "potential_duplicate",
    "assay_chembl_id",
    "assay_description",
    "assay_type",
    "assay_cell_type",
    "bao_label",
    "target_chembl_id",
    "target_organism",
    "document_chembl_id",
    "document_year",
    "src_id",
)


@dataclass(frozen=True, slots=True)
class Proveniencia:
    """Proveniência de uma coleta, para gravação em `data_provenance`."""

    source_name: str
    source_version: str
    retrieved_at: str
    license_code: str
    share_alike: bool
    commercial_use_permitted: bool
    license_url: str
    consultas: tuple[str, ...]
    campos_descartados: tuple[str, ...] = ()
    """Campos que a API recusou e foram removidos da coleta."""

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "source_version": self.source_version,
            "retrieved_at": self.retrieved_at,
            "license_code": self.license_code,
            "share_alike": self.share_alike,
            "commercial_use_permitted": self.commercial_use_permitted,
            "license_url": self.license_url,
            "consultas": list(self.consultas),
            "campos_descartados": list(self.campos_descartados),
        }


class ChemblClient:
    def __init__(
        self,
        *,
        cache_dir: str | Path = ".cache/chembl",
        base_url: str = BASE_URL,
        timeout: float = 60.0,
        pausa_entre_paginas: float = 0.2,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout
        self.pausa = pausa_entre_paginas
        self._consultas: list[str] = []
        self._campos_descartados: set[str] = set()
        self._client = httpx.Client(
            timeout=timeout,
            headers={"Accept": "application/json", "User-Agent": "pharmagen-ai/0.1 (fase-a)"},
            follow_redirects=True,
        )

    def __enter__(self) -> ChemblClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self._client.close()

    # ------------------------------------------------------------------ cache

    def _caminho_cache(self, chave: str) -> Path:
        return self.cache_dir / f"{chave}.json"

    def _ler_cache(self, chave: str) -> Any | None:
        caminho = self._caminho_cache(chave)
        if not caminho.exists():
            return None
        try:
            return json.loads(caminho.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            caminho.unlink(missing_ok=True)
            return None

    def _gravar_cache(self, chave: str, valor: Any) -> None:
        self._caminho_cache(chave).write_text(
            json.dumps(valor, ensure_ascii=False), encoding="utf-8"
        )

    # -------------------------------------------------------------- requisições

    def _get(self, rota: str, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/{rota.lstrip('/')}"
        self._consultas.append(f"{url}?{httpx.QueryParams(params)}")
        resposta = self._client.get(url, params=params)
        resposta.raise_for_status()
        return resposta.json()

    @property
    def campos_descartados(self) -> tuple[str, ...]:
        return tuple(sorted(self._campos_descartados))

    def versao(self) -> str:
        """Versão da base. Entra na proveniência de todo registro coletado."""
        cache = self._ler_cache("status")
        if cache is None:
            cache = self._get("status", {"format": "json"})
            self._gravar_cache("status", cache)
        return str(cache.get("chembl_db_version") or cache.get("chembl_release_version") or "desconhecida")

    def alvos_por_uniprot(self, accession: str) -> list[dict[str, Any]]:
        """Resolve alvos ChEMBL a partir de um accession UniProt.

        A identidade primária do alvo é o UniProt, não o ChEMBL ID: o
        mapeamento pode mudar entre releases e precisa ficar registrado.
        """
        chave = f"target_uniprot_{accession}"
        cache = self._ler_cache(chave)
        if cache is None:
            cache = self._get(
                "target",
                {
                    "target_components__accession": accession,
                    "format": "json",
                    "limit": 100,
                },
            )
            self._gravar_cache(chave, cache)
        return list(cache.get("targets", []))

    def atividades(self, target_chembl_id: str) -> list[dict[str, Any]]:
        """Todas as atividades de um alvo, paginadas e cacheadas.

        Sem filtro por tipo de medida: o inventário precisa contar também o que
        é **inelegível**, porque a proporção de registros descartados é parte do
        resultado da Fase A.
        """
        chave = f"activities_{target_chembl_id}"
        cache = self._ler_cache(chave)
        if cache is not None:
            return list(cache)

        coletadas: list[dict[str, Any]] = []
        offset = 0
        campos = list(CAMPOS_ATIVIDADE)

        while True:
            try:
                pagina = self._get(
                    "activity",
                    {
                        "target_chembl_id": target_chembl_id,
                        "format": "json",
                        "limit": PAGE_SIZE,
                        "offset": offset,
                        "only": ",".join(campos),
                    },
                )
            except httpx.HTTPStatusError as exc:
                incertos = [c for c in campos if c in CAMPOS_INCERTOS]
                if exc.response.status_code >= 500 or not incertos:
                    raise
                # Degrada em vez de falhar: tenta sem os campos não documentados
                # e registra quais foram descartados, para o relatório dizer.
                self._campos_descartados.update(incertos)
                campos = [c for c in campos if c not in CAMPOS_INCERTOS]
                continue
            registros = pagina.get("activities", [])
            coletadas.extend(registros)

            meta = pagina.get("page_meta", {})
            total = meta.get("total_count")
            offset += PAGE_SIZE
            if not registros or (total is not None and offset >= total):
                break
            time.sleep(self.pausa)

        self._gravar_cache(chave, coletadas)
        return coletadas

    def moleculas_por_nome(self, nome: str) -> list[dict[str, Any]]:
        """Resolve molécula por nome preferido ou sinônimo.

        Usado para localizar o agonista de referência (isoprenalina) sem
        embutir um ChEMBL ID no código — o mapeamento fica registrado no
        relatório, verificável, em vez de assumido.
        """
        chave = f"molecule_name_{nome.lower().replace(' ', '_')}"
        cache = self._ler_cache(chave)
        if cache is None:
            cache = self._get(
                "molecule",
                {
                    "molecule_synonyms__molecule_synonym__iexact": nome,
                    "format": "json",
                    "limit": 25,
                    "only": "molecule_chembl_id,pref_name,molecule_structures",
                },
            )
            self._gravar_cache(chave, cache)
        return list(cache.get("molecules", []))

    def detalhes_ensaios(self, assay_ids: list[str]) -> dict[str, dict[str, Any]]:
        """Busca tipo celular e organismo por ensaio, no recurso `assay`.

        Existe porque o sistema de expressão é campo obrigatório (§9.4) e o
        recurso `activity` não o serve de forma confiável. Quando o recurso
        `assay` também não traz `assay_cell_type`, a ausência é registrada como
        tal e o registro cai para PENDENTE_CURADORIA ou INELEGIVEL — nunca é
        preenchida por suposição.
        """
        resultado: dict[str, dict[str, Any]] = {}
        pendentes: list[str] = []

        for assay_id in dict.fromkeys(filter(None, assay_ids)):
            cache = self._ler_cache(f"assay_{assay_id}")
            if cache is not None:
                resultado[assay_id] = cache
            else:
                pendentes.append(assay_id)

        LOTE = 50
        for inicio in range(0, len(pendentes), LOTE):
            lote = pendentes[inicio : inicio + LOTE]
            pagina = self._get(
                "assay",
                {
                    "assay_chembl_id__in": ",".join(lote),
                    "format": "json",
                    "limit": LOTE,
                    "only": "assay_chembl_id,assay_cell_type,assay_organism,assay_type,"
                    "assay_tissue,bao_label,description",
                },
            )
            for registro in pagina.get("assays", []):
                assay_id = registro.get("assay_chembl_id")
                if not assay_id:
                    continue
                resultado[assay_id] = registro
                self._gravar_cache(f"assay_{assay_id}", registro)
            time.sleep(self.pausa)

        return resultado

    def proveniencia(self) -> Proveniencia:
        return Proveniencia(
            source_version=self.versao(),
            retrieved_at=datetime.now(UTC).isoformat(),
            consultas=tuple(self._consultas),
            campos_descartados=tuple(sorted(self._campos_descartados)),
            **LICENCA,  # type: ignore[arg-type]
        )

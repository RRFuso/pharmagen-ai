"""CLI do inventário da Fase A.

    python -m curation.pipeline.fase_a --limiares experiments/PHARMAGEN-001/fase_a_limiares.toml

Exige rede (ChEMBL). Recusa-se a rodar enquanto o limiar não estiver registrado
e comprometido no git.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from curation.pipeline.chembl_client import ChemblClient
from curation.pipeline.inventario import (
    InventarioAlvo,
    Veredito,
    inventariar_alvo,
    montar_resultado,
)
from curation.pipeline.limiares import LimiarNaoRegistrado, carregar_limiares
from curation.pipeline.relatorio import renderizar_markdown

DESTINO_PADRAO = Path("experiments/PHARMAGEN-001/relatorios")


def resolver_referencia(client: ChemblClient, nome: str, sinonimos: tuple[str, ...]) -> set[str]:
    """Resolve os ChEMBL IDs do agonista de referência por nome.

    Sem resultado, o inventário para: harmonizar Emax sem referência resolvida
    produziria rótulos que parecem harmonizados e não são.
    """
    encontrados: set[str] = set()
    nomes_registrados: list[str] = []

    for candidato in (nome, *sinonimos):
        for molecula in client.moleculas_por_nome(candidato):
            if chembl_id := molecula.get("molecule_chembl_id"):
                encontrados.add(chembl_id)
                nomes_registrados.append(f"{chembl_id} ({molecula.get('pref_name') or candidato})")

    if not encontrados:
        raise SystemExit(
            f"Agonista de referência '{nome}' não resolvido no ChEMBL. A harmonização de "
            "Emax depende dele (§5.1) e não há substituto automático. Verifique o nome e "
            "os sinônimos no arquivo de limiares."
        )

    print(f"Agonista de referência resolvido: {', '.join(sorted(set(nomes_registrados)))}")
    return encontrados


def coletar_alvo(client: ChemblClient, uniprot: str, referencia_ids: set[str]) -> InventarioAlvo:
    alvos = client.alvos_por_uniprot(uniprot)
    target_ids = [a["target_chembl_id"] for a in alvos if a.get("target_chembl_id")]

    if not target_ids:
        raise SystemExit(f"Nenhum alvo ChEMBL encontrado para o UniProt {uniprot}.")

    print(f"{uniprot}: {len(target_ids)} alvo(s) ChEMBL — {', '.join(target_ids)}")

    atividades: list[dict] = []
    for target_id in target_ids:
        registros = client.atividades(target_id)
        print(f"  {target_id}: {len(registros)} registros de atividade")
        atividades.extend(registros)

    # Enriquecimento com o recurso `assay`, única fonte estruturada de tipo
    # celular. Falha aqui não inventa o campo: ele fica ausente e o registro cai
    # para PENDENTE_CURADORIA ou INELEGIVEL.
    ids_ensaio = [r.get("assay_chembl_id") for r in atividades]
    try:
        detalhes = client.detalhes_ensaios([i for i in ids_ensaio if i])
    except Exception as exc:  # noqa: BLE001
        print(f"  aviso: enriquecimento de ensaios falhou ({type(exc).__name__}); "
              f"sistema de expressão ficará por heurística ou ausente")
        detalhes = {}

    for registro in atividades:
        detalhe = detalhes.get(registro.get("assay_chembl_id") or "")
        if detalhe and not registro.get("assay_cell_type"):
            registro["assay_cell_type"] = detalhe.get("assay_cell_type")

    return inventariar_alvo(
        uniprot=uniprot,
        target_chembl_ids=target_ids,
        atividades=atividades,
        referencia_ids=referencia_ids,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inventário de rótulos funcionais — Fase A")
    parser.add_argument(
        "--limiares",
        default="experiments/PHARMAGEN-001/fase_a_limiares.toml",
        help="Arquivo de limiares registrados antes da contagem",
    )
    parser.add_argument("--destino", default=str(DESTINO_PADRAO), help="Diretório de saída")
    parser.add_argument("--cache", default=".cache/chembl", help="Diretório de cache de consultas")
    args = parser.parse_args(argv)

    try:
        limiares = carregar_limiares(args.limiares)
    except LimiarNaoRegistrado as exc:
        print(f"\nInventário não executado.\n\n{exc}\n", file=sys.stderr)
        return 2

    if not limiares.registro_git.auditavel:
        print(f"aviso: {limiares.registro_git.aviso}", file=sys.stderr)

    destino = Path(args.destino)
    destino.mkdir(parents=True, exist_ok=True)

    with ChemblClient(cache_dir=args.cache) as client:
        print(f"ChEMBL versão {client.versao()}")
        referencia_ids = resolver_referencia(
            client, limiares.agonista_referencia, limiares.agonista_referencia_sinonimos
        )

        alvos = [
            coletar_alvo(client, limiares.alvo_primario, referencia_ids),
            coletar_alvo(client, limiares.alvo_secundario, referencia_ids),
        ]

        proveniencia = client.proveniencia().as_dict()
        proveniencia["referencia_resolvida"] = sorted(referencia_ids)

    resultado = montar_resultado(alvos=alvos, limiares=limiares, proveniencia=proveniencia)

    caminho_md = destino / "fase-a-inventario.md"
    caminho_json = destino / "fase-a-inventario.json"
    caminho_md.write_text(renderizar_markdown(resultado), encoding="utf-8")
    caminho_json.write_text(
        json.dumps(asdict(resultado), ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    print(f"\nRelatório: {caminho_md}")
    print(f"Dados: {caminho_json}")
    print(f"\nVeredito: {resultado.veredito}")
    for item in resultado.justificativa_veredito:
        print(f"  - {item}")

    return 0 if resultado.veredito == Veredito.SEGUE else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Renderização do relatório da Fase A em Markdown.

O relatório é a entrega da fase. Ele precisa ser legível por um farmacólogo que
não leu o código e suficiente para sustentar — ou derrubar — a decisão de
seguir.
"""

from __future__ import annotations

from typing import Any

from curation.pipeline.inventario import (
    CLASSES_DO_GATE,
    InventarioAlvo,
    ResultadoInventario,
    Veredito,
)

VEREDITO_LEGIVEL = {
    Veredito.SEGUE: "SEGUE — os três limiares registrados foram atingidos",
    Veredito.ESTENDER_AO_CONJUNTO_AMINERGICO: (
        "NÃO ATINGIDO — aplicar as saídas da §10.3, nesta ordem"
    ),
    Veredito.REDUZIR_A_BINARIO: "NÃO ATINGIDO — reduzir T1 a problema binário",
    Veredito.NAO_SEGUE_NA_FORMA_ATUAL: "NÃO SEGUE NA FORMA ATUAL",
    Veredito.NAO_VERIFICAVEL: (
        "NÃO VERIFICÁVEL — sem canonização química, a contagem não é desduplicável"
    ),
}


def _tabela(titulo: str, dados: dict[str, Any], cabecalho: tuple[str, str]) -> list[str]:
    if not dados:
        return [f"**{titulo}:** nenhum registro.", ""]
    linhas = [f"**{titulo}**", "", f"| {cabecalho[0]} | {cabecalho[1]} |", "| --- | ---: |"]
    linhas += [f"| {chave} | {valor} |" for chave, valor in dados.items()]
    linhas.append("")
    return linhas


def _secao_alvo(alvo: InventarioAlvo) -> list[str]:
    nome_minoritaria, n_minoritaria = alvo.classe_minoritaria()

    linhas = [
        f"## Alvo {alvo.uniprot}",
        "",
        f"- Alvos ChEMBL resolvidos: {', '.join(alvo.target_chembl_ids) or '(nenhum)'}",
        f"- Registros de atividade coletados: **{alvo.total_registros}**",
        f"- Ligantes distintos com rótulo funcional elegível: **{alvo.ligantes_elegiveis_total}**",
        f"- Artigos distintos contribuindo rótulos elegíveis: **{alvo.artigos_distintos}**",
        f"- Classe minoritária: **{nome_minoritaria}** com **{n_minoritaria}** ligantes",
        f"- Registros com aviso do próprio ChEMBL: {alvo.registros_com_problema}",
        "",
        "### Ligantes distintos por classe funcional",
        "",
        "A coluna *elegível* é a que decide o gate. A coluna *com pendentes de curadoria*",
        "mostra quanto a curadoria humana adicionaria — é a estimativa de retorno do",
        "trabalho de curadoria, não um número utilizável hoje.",
        "",
        "| Classe | Elegível | Com pendentes de curadoria |",
        "| --- | ---: | ---: |",
    ]

    for classe in CLASSES_DO_GATE:
        elegivel = alvo.ligantes_por_classe.get(classe.value, 0)
        com_pendentes = alvo.ligantes_por_classe_com_pendentes.get(classe.value, 0)
        linhas.append(f"| {classe.value} | {elegivel} | {com_pendentes} |")

    indeterminado = alvo.ligantes_por_classe_com_pendentes.get(
        "antagonist_subtype_undetermined", 0
    )
    inconclusivo = alvo.ligantes_por_classe_com_pendentes.get("inconclusive", 0)
    linhas += [
        f"| antagonist_subtype_undetermined (fora do gate) | "
        f"{alvo.ligantes_por_classe.get('antagonist_subtype_undetermined', 0)} | "
        f"{indeterminado} |",
        f"| inconclusive (fora do gate) | "
        f"{alvo.ligantes_por_classe.get('inconclusive', 0)} | {inconclusivo} |",
        "",
        "Antagonistas de subtipo indeterminado não entram no gate: sem sistema com",
        "atividade constitutiva mensurável, não há como distinguir antagonismo neutro de",
        "agonismo inverso, e a plataforma não escolhe por conveniência (§2.3). O tamanho",
        "desse grupo é, por si, um resultado: ele mede quanto do dado publicado não",
        "permite a distinção que o produto promete fazer.",
        "",
    ]

    div = alvo.diversidade_minoritaria()
    linhas += [
        "### Diversidade de esqueleto na classe minoritária (§10.5)",
        "",
        "Scaffold split agrupa por esqueleto de Bemis–Murcko, não por molécula. Contagem",
        "de ligantes suficiente com esqueletos concentrados é um limiar que apenas parece",
        "atendido: uma dobra carregaria a classe quase inteira.",
        "",
        f"- Esqueletos distintos: **{div['esqueletos_distintos']}**",
        f"- Ligantes no esqueleto mais populoso: **{div['maior_esqueleto_ligantes']}**",
        f"- Fração concentrada no maior esqueleto: "
        f"**{float(div['fracao_maior_esqueleto']):.1%}**",
        f"- Compostos acíclicos (sem esqueleto agrupável): {div['aciclicos']}",
        "",
        "### Desduplicação e conflito",
        "",
        f"- Canonização química: "
        f"{'RDKit ' + (alvo.versao_rdkit or '') if alvo.canonizacao_disponivel else 'INDISPONÍVEL'}",
        f"- Registros cujo SMILES não canonizou, excluídos da contagem: "
        f"**{alvo.registros_sem_canonizacao}**",
        f"- Ligantes com classes divergentes, fora da contagem: **{alvo.conflitos_total}**"
        f" (entre artigos distintos: {alvo.conflitos_entre_artigos})",
        "",
        "Ligantes são contados por InChIKey do parente: sal e tautômero colapsados,",
        "estereoquímica preservada (§9.3). Rótulo em conflito não é rótulo até a curadoria",
        "decidir, e por isso não conta — nem para uma classe, nem para a outra (§11.3).",
        "",
    ]

    if alvo.conflitos:
        linhas += [
            "**Conflitos (amostra para a fila de curadoria)**",
            "",
            "| InChIKey | Classes divergentes | Artigos |",
            "| --- | --- | ---: |",
        ]
        for conflito in alvo.conflitos[:15]:
            classes = ", ".join(conflito["classes"])
            linhas.append(
                f"| `{conflito['inchikey']}` | {classes} | {len(conflito['documentos'])} |"
            )
        linhas.append("")

    harm = alvo.harmonizacao
    linhas += [
        "### Harmonização de Emax (§5.1)",
        "",
        f"- Registros harmonizados: **{harm['registros_harmonizados']}**",
        f"- Grupos (artigo × ensaio) com agonista de referência medido: "
        f"**{harm['grupos_com_referencia']}**",
        f"- Grupos sem a referência no mesmo artigo e ensaio: "
        f"**{harm['grupos_sem_referencia']}**",
        f"- Registros descartados na harmonização: **{harm['total_descartado']}**",
        "",
    ]
    linhas += _tabela("Motivos de descarte", harm["descartes"], ("Motivo", "Registros"))

    linhas += _tabela(
        "Registros por camada de elegibilidade", alvo.por_camada, ("Camada", "Registros")
    )
    linhas += _tabela(
        "Registros por grandeza medida", alvo.por_grandeza, ("Grandeza", "Registros")
    )
    linhas += _tabela(
        "Campos obrigatórios ausentes (§9.4)", alvo.campos_ausentes, ("Campo", "Registros")
    )
    linhas += _tabela("Registros por tipo de ensaio", alvo.por_tipo_ensaio, ("Tipo", "Registros"))
    linhas += _tabela(
        "Registros por sistema de expressão", alvo.por_sistema_expressao, ("Sistema", "Registros")
    )
    linhas += _tabela("Registros por espécie", alvo.por_especie, ("Espécie", "Registros"))

    return linhas


def renderizar_markdown(resultado: ResultadoInventario) -> str:
    lim = resultado.limiares
    cortes = resultado.cortes_provisorios

    linhas = [
        "# Fase A — inventário de rótulos funcionais",
        "",
        f"Gerado em {resultado.gerado_em}.",
        "",
        "Este relatório responde a uma pergunta e só uma: existem rótulos funcionais",
        "suficientes para que o projeto siga na forma atual? Não há modelo, predição ou",
        "medida de desempenho aqui.",
        "",
        "## Veredito do gate",
        "",
        f"**{VEREDITO_LEGIVEL.get(resultado.veredito, resultado.veredito)}**",
        "",
    ]
    linhas += [f"- {item}" for item in resultado.justificativa_veredito]
    linhas += [
        "",
        "## Limiares — registrados antes da contagem",
        "",
        f"- Mínimo na classe minoritária, por alvo: **{lim['minimo_classe_minoritaria']}**",
        f"- Mínimo total por alvo: **{lim['minimo_total_por_alvo']}**",
        f"- Mínimo de artigos distintos: **{lim['minimo_artigos_distintos']}**",
        f"- Mínimo de esqueletos na classe minoritária: "
        f"**{lim['minimo_esqueletos_classe_minoritaria']}**",
        f"- Teto de concentração por esqueleto: "
        f"**{float(lim['maxima_fracao_por_esqueleto']):.0%}**",
        f"- Fixado em {lim['fixado_em']} por {lim['fixado_por']}",
        f"- Justificativa: {lim['justificativa']}",
        f"- Commit do arquivo de limiares: `{lim['commit'] or '(não comprometido)'}`"
        f" de {lim['data_commit'] or '(sem data)'}",
        f"- **Ordem auditável:** {'sim' if lim['ordem_auditavel'] else 'NÃO'}",
        "",
        "A ordem importa mais que o número. Limiar fixado depois de ver a contagem é",
        "limiar ajustado ao resultado, e o gate deixa de ser gate.",
        "",
        "## Faixas de corte usadas nesta contagem (provisórias)",
        "",
        f"- Agonista total: Emax relativo ≥ {cortes['agonista_total_minimo']}",
        f"- Agonista parcial: Emax relativo ≥ {cortes['agonista_parcial_minimo']}",
        f"- Agonista inverso: Emax relativo ≤ {cortes['agonista_inverso_maximo']}",
        "",
    ]

    for alvo in resultado.alvos:
        linhas += _secao_alvo(alvo)

    prov = resultado.proveniencia
    linhas += [
        "## Proveniência e licença",
        "",
        f"- Fonte: {prov.get('source_name')}",
        f"- Versão da base: **{prov.get('source_version')}**",
        f"- Obtido em: {prov.get('retrieved_at')}",
        f"- Licença: **{prov.get('license_code')}**"
        f" (share-alike: {'sim' if prov.get('share_alike') else 'não'};"
        f" uso comercial: {'permitido' if prov.get('commercial_use_permitted') else 'não'})",
        f"- Termos: {prov.get('license_url')}",
        f"- Agonista de referência resolvido: {prov.get('referencia_resolvida')}",
        f"- Consultas executadas: {len(prov.get('consultas', []))}",
        "",
        "O share-alike incide sobre base curada derivada e precisa de parecer antes de",
        "qualquer oferta que entregue a base ao cliente (§14.1, ADR 0003).",
        "",
        "## Avisos",
        "",
    ]
    linhas += [f"- {aviso}" for aviso in resultado.avisos]
    linhas += [
        "",
        "## O que este relatório não diz",
        "",
        "- Não diz que a hipótese central é verdadeira. Diz apenas se há dado para testá-la.",
        "- Não diz que os rótulos contados são corretos. Diz que são elegíveis segundo a §9.4.",
        "- Não substitui a revisão da Fase B por farmacólogo e estatístico externos.",
        "- Não resolve os conflitos que lista. Listá-los é o trabalho do inventário;",
        "  decidi-los é trabalho de curadoria, com justificativa e autoria registradas.",
        "",
    ]

    return "\n".join(linhas)

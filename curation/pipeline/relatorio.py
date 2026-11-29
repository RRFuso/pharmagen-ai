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
from curation.pipeline.poder import poder_implicado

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

    rotulo_bin, n_bin = alvo.classe_minoritaria_binaria()
    linhas += [
        "### Desenho binário e pool de regressão (fallbacks)",
        "",
        f"- Ligantes 'ativa': **{alvo.ligantes_binario.get('ativa', 0)}**",
        f"- Ligantes 'não ativa': **{alvo.ligantes_binario.get('nao_ativa', 0)}**",
        f"- Classe minoritária binária: **{rotulo_bin}** com **{n_bin}**",
        f"- Conflitos no nível binário: {alvo.conflitos_binario}",
        f"- Pool de T2 (ligantes com Emax harmonizado): "
        f"**{alvo.ligantes_com_emax_harmonizado}**",
        "",
        "No binário, antagonistas de subtipo indeterminado passam a ser informativos:",
        "'sem eficácia própria' é resposta binária válida, embora não permita escolher",
        "entre antagonismo neutro e agonismo inverso (§2.3). O conflito é recalculado no",
        "nível binário — divergência entre agonista total e parcial não é conflito aqui,",
        "porque as duas mapeiam para 'ativa'.",
        "",
    ]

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
    val = lim["validacao"]
    dom = lim["dominio"]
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
        "### Desenho de validação registrado",
        "",
        f"- Split: {val['fracao_treino']:.0%} treino / {val['fracao_calibracao']:.0%} "
        f"calibração / {val['fracao_teste']:.0%} teste",
        f"- Dobras do scaffold split: **{val['dobras']}**",
        f"- Nível conformal nominal: **{1 - float(val['alpha_conformal']):.0%}** "
        f"(α = {val['alpha_conformal']})",
        "",
        f"Derivação do mínimo por classe: {lim['minimo_classe_minoritaria']} × "
        f"{val['fracao_calibracao']:.2f} = "
        f"{int(lim['minimo_classe_minoritaria'] * float(val['fracao_calibracao']))} "
        "observações de calibração por classe. A exigência é de 68, para tolerância",
        "**unilateral** de 5 pontos percentuais com 95% de confiança a α = 0,10.",
        "",
        "A tolerância é unilateral de propósito: a falha que importa é subcobertura —",
        "declarar 90% e entregar menos. Sobrecobertura é conservadora, porque aumenta a",
        "abstenção e não afirma mais do que a evidência sustenta.",
        "",
        "O split entra no registro porque o limiar depende dele: a mesma exigência de",
        "cobertura daria 454 ligantes com 70/15/15 e 272 com 50/25/25.",
        "",
        "### Fallbacks pré-registrados (§10.3, saída 2)",
        "",
        f"- T1 binário, mínimo na classe minoritária: "
        f"**{lim['fallback_t1_minimo_classe_minoritaria']}**",
        f"- T2 regressão contínua, mínimo total: **{lim['fallback_t2_minimo_total']}**",
        "",
        "Registrados antes da contagem, de propósito. Fixar o limiar do fallback depois",
        "de ver o número do desenho de quatro classes seria a mesma violação de ordem que",
        "o gate existe para impedir.",
        "",
        "### Corte de fora-de-domínio (§5.3) — parâmetros registrados",
        "",
        f"- ε = **{dom['epsilon']}** (granularidade medida do Tanimoto ECFP4 nesta série)",
        f"- Avaliações: {dom['avaliacoes_grade_grossa']} na grade grossa + "
        f"{dom['avaliacoes_busca']} na busca = **{dom['avaliacoes_totais']}**",
        f"- Aplicação do teto: **{dom['aplicacao_do_teto']}**",
        f"- Corte por configuração de ablation: "
        f"**{'sim' if dom['corte_por_configuracao_de_ablation'] else 'NÃO'}**",
        f"- Indisponibilidade total reportada à parte: "
        f"**{'sim' if dom['reportar_indisponibilidade_total'] else 'NÃO'}**",
        f"- Regra de ramificação: `{dom['regra_ramificacao']}`",
        f"- Estimado em: **{dom['estimado_em']}**, congelado antes do teste: "
        f"**{'sim' if dom['congelado_antes_do_teste'] else 'NÃO'}**",
        "",
        "A regra de ramificação está fixada antes de ver a forma da curva: se ela for",
        "unimodal, busca de Fibonacci; se for monótona, Fibonacci não se aplica e o corte",
        "sai por bisseção na fronteira que respeita o teto de abstenção.",
        "",
        "#### Tetos de fora-de-domínio e o poder que eles implicam",
        "",
        "Os tetos são decisões de produto, aplicadas **por classe**, e governam apenas a",
        "marcação de fora-de-domínio. A taxa de inconclusivo do conjunto conformal é",
        "governada por α e reportada à parte; a indisponibilidade total é a união das duas.",
        "",
        "Abstenção remove compostos do estimador de acurácia entre não abstidos, que é a",
        "métrica do critério de sucesso da §10.7. A tabela mostra o que cada teto deixa:",
        "",
        "| Caso de uso | Teto | Disponível | n efetivo | IC 95% | Leitura |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]

    for caso, teto in dom["tetos_fora_de_dominio"].items():
        poder = poder_implicado(
            minimo_por_classe=int(lim["minimo_classe_minoritaria"]),
            fracao_teste=float(val["fracao_teste"]),
            teto=float(teto),
        )
        linhas.append(
            f"| {caso.replace('_', ' ')} | {teto:.0%} | "
            f"{poder.disponibilidade_minima:.0%} | {poder.n_efetivo} | "
            f"±{poder.meia_largura * 100:.1f}pp | {poder.classificacao} |"
        )

    linhas += [
        "",
        "**Compromisso pré-registrado:** se a taxa observada tornar a avaliação",
        "inconclusiva, isso é reportado. O teto não é aumentado depois de ver o resultado.",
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

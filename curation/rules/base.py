"""As regras de curadoria do Documento Mestre, como dados versionados.

A tabela `curation_rules` existia vazia. Decisão sem regra referenciada não
permite reexecutar a curadoria quando a regra muda (§11.3) — e reexecutar é
justamente o que justifica guardar a decisão em vez de só o resultado.

Cada regra aponta a seção que a origina e, quando existe, a função que a
implementa. Regra que não tem implementação é marcada como tal: é trabalho de
julgamento humano, não automatizável, e dizer isso é mais útil que fingir
cobertura.

Versão começa em 1. Mudar o texto de uma regra exige **nova versão**, nunca
edição da existente: as decisões antigas referenciam a versão sob a qual foram
tomadas, e reescrevê-la apagaria o significado do que foi decidido.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RegraBase:
    code: str
    version: int
    description: str
    document_section: str
    implementada_em: str | None
    """Função que aplica a regra, ou None quando exige julgamento humano."""


REGRAS: tuple[RegraBase, ...] = (
    RegraBase(
        code="emax-normalizacao-referencia",
        version=1,
        description=(
            "Emax de qualquer composto é expresso como fração do Emax do agonista de "
            "referência declarado para o alvo, medido no MESMO artigo e no MESMO ensaio. "
            "Para os receptores beta-adrenérgicos, a referência é a isoprenalina. "
            "Normalização cruzando artigo ou ensaio é proibida: Emax depende de reserva "
            "de receptor, sistema de expressão e leitura, e cruzar fontes faz o modelo "
            "aprender o laboratório em vez da farmacologia."
        ),
        document_section="5.1",
        implementada_em="backend.app.core.pharmacology_rules.normalize_emax",
    ),
    RegraBase(
        code="metadados-obrigatorios-para-treino",
        version=1,
        description=(
            "Registro sem espécie, sistema de expressão e tipo de ensaio pode ser "
            "armazenado e exibido, mas não pode treinar modelo. Valor em branco não "
            "conta como preenchido. Campo inferido de texto livre por heurística não é "
            "campo curado: fica como candidato até confirmação humana."
        ),
        document_section="9.4",
        implementada_em="experimental_assays.eligible_for_training (coluna gerada)",
    ),
    RegraBase(
        code="proibicao-conversao-ic50-ki",
        version=1,
        description=(
            "Conversão automática de IC50 em Ki é proibida. A conversão só é admissível "
            "com concentração de substrato ou radioligante e Kd conhecidos, e com os "
            "pressupostos registrados no próprio registro."
        ),
        document_section="5.1",
        implementada_em="backend.app.core.pharmacology_rules.assert_no_automatic_ic50_to_ki",
    ),
    RegraBase(
        code="antagonista-subtipo-indeterminado",
        version=1,
        description=(
            "Distinguir antagonista neutro de agonista inverso exige sistema com "
            "atividade constitutiva mensurável. Sem esse dado, a classe reportada é "
            "'antagonista, subtipo indeterminado'. Nulo em atividade basal significa "
            "'não se sabe', que é diferente de 'medido e ausente'."
        ),
        document_section="2.3",
        implementada_em="backend.app.core.pharmacology_rules.resolve_antagonist_subtype",
    ),
    RegraBase(
        code="desduplicacao-por-parente",
        version=1,
        description=(
            "Ligantes são identificados pelo InChIKey do parente: contraíons e solvatos "
            "removidos, carga neutralizada, tautômero canonizado. A estereoquímica é "
            "PRESERVADA — forma de sal não é informação farmacológica, configuração "
            "absoluta é. Ligante que não canoniza não é ingerido."
        ),
        document_section="9.3",
        implementada_em="curation.pipeline.quimica.identificar",
    ),
    RegraBase(
        code="conflito-de-classe-nao-conta",
        version=1,
        description=(
            "Ligante com classes funcionais divergentes não conta para nenhuma delas. "
            "Divergência não produz dois rótulos; produz zero, até que a curadoria "
            "decida com justificativa registrada."
        ),
        document_section="11.3",
        implementada_em="curation.pipeline.inventario._resolver_classes_sem_conflito",
    ),
    RegraBase(
        code="julgamento-de-sistema-de-expressao",
        version=1,
        description=(
            "Confirmar o sistema de expressão sugerido por heurística exige leitura da "
            "seção de métodos do artigo e declaração explícita do valor que passa a ser "
            "oficial. Aceitação tácita do candidato não é curadoria."
        ),
        document_section="11.3",
        implementada_em=None,
    ),
    RegraBase(
        code="comparabilidade-de-ensaio",
        version=1,
        description=(
            "Julgar se duas medidas são comparáveis — mesma leitura, mesma linhagem, "
            "mesma construção do receptor — é juízo farmacológico sobre a seção de "
            "métodos. Não há regra automatizável que substitua a leitura do artigo."
        ),
        document_section="5.1",
        implementada_em=None,
    ),
)


def regras_por_codigo() -> dict[str, RegraBase]:
    return {regra.code: regra for regra in REGRAS}


def regras_automatizadas() -> tuple[RegraBase, ...]:
    return tuple(r for r in REGRAS if r.implementada_em is not None)


def regras_de_julgamento() -> tuple[RegraBase, ...]:
    """Regras que exigem leitura do artigo. Declaradas, não fingidas."""
    return tuple(r for r in REGRAS if r.implementada_em is None)

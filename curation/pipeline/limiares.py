"""Leitura e verificação do registro de limiares da Fase A.

O gate só é honesto se o limiar for fixado antes da contagem (§10.3, Apêndice B
item 4). Este módulo faz três coisas:

1. Recusa a execução do inventário enquanto houver campo obrigatório sem valor.
2. Verifica a coerência interna do desenho — frações que somam 1, esqueletos
   compatíveis com o número de dobras, regra de ramificação completa.
3. Registra o commit git do arquivo de limiares, com data, para que a ordem
   seja **auditável** e não apenas afirmada. Arquivo não comprometido gera
   aviso explícito no relatório.
"""

from __future__ import annotations

import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TOLERANCIA_SOMA_FRACOES = 1e-6


class LimiarNaoRegistrado(RuntimeError):
    """O inventário foi disparado antes de o registro estar completo."""


@dataclass(frozen=True, slots=True)
class RegistroGit:
    """Estado do arquivo de limiares no controle de versão."""

    commit: str | None
    data_commit: str | None
    limpo: bool
    """False quando o arquivo tem alteração não comprometida."""

    @property
    def auditavel(self) -> bool:
        return self.commit is not None and self.limpo

    @property
    def aviso(self) -> str | None:
        if self.commit is None:
            return (
                "Arquivo de limiares não está comprometido no git. A ordem "
                "'limiar antes da contagem' não é verificável — faça commit antes de rodar."
            )
        if not self.limpo:
            return (
                "Arquivo de limiares tem alteração não comprometida. O limiar efetivo "
                "pode diferir do que está registrado no histórico."
            )
        return None


@dataclass(frozen=True, slots=True)
class DesenhoValidacao:
    """Split e parâmetros do desenho (§10.5, §5.2).

    O split é registrado porque o limiar da classe minoritária depende dele: a
    mesma exigência de cobertura dá 454 ligantes com 70/15/15 e 272 com
    50/25/25. Sem o split no arquivo, a derivação do limiar não é reproduzível
    a partir do arquivo.
    """

    fracao_treino: float
    fracao_calibracao: float
    fracao_teste: float
    dobras: int
    alpha_conformal: float

    def calibracao_implicada(self, n_por_classe: int) -> int:
        """Observações de calibração que um N por classe produz.

        Permite verificar, no relatório, que o limiar registrado entrega a
        calibração que a exigência de cobertura pede.
        """
        return int(n_por_classe * self.fracao_calibracao)

    def as_dict(self) -> dict[str, Any]:
        return {
            "fracao_treino": self.fracao_treino,
            "fracao_calibracao": self.fracao_calibracao,
            "fracao_teste": self.fracao_teste,
            "dobras": self.dobras,
            "alpha_conformal": self.alpha_conformal,
        }


@dataclass(frozen=True, slots=True)
class CorteDominio:
    """Parâmetros do corte de fora-de-domínio (§5.3).

    Não são entrada do gate da Fase A. Estão no registro, e bloqueiam a
    execução, porque o arquivo é assinado como um todo: assinar com campo
    obrigatório em branco seria assinar um pré-registro incompleto.

    **Dois tetos, não um.** Os dois casos de uso do produto têm cobertura de
    domínio estruturalmente diferente: na otimização de lead a entrada são
    análogos de um composto conhecido, similares ao treino por construção, e
    abstenção alta ali é sinal de alerta sobre a adequação da série; na
    descoberta a entrada traz esqueletos novos e abstenção alta é o
    comportamento correto.

    **Teto só sobre fora de domínio.** A taxa de inconclusivo do conjunto
    conformal é governada por α, já registrado, e é reportada à parte. Acoplar
    as duas faria o corte depender da qualidade do modelo.

    **Aplicado por classe.** Teto agregado esconderia abstenção alta na classe
    minoritária, que é precisamente a capacidade que o produto promete — a
    mesma razão pela qual o gate de quatro classes existe.
    """

    epsilon: float
    avaliacoes_grade_grossa: int
    avaliacoes_busca: int
    teto_fora_de_dominio_otimizacao: float
    teto_fora_de_dominio_descoberta: float
    aplicacao_do_teto: str
    corte_por_configuracao_de_ablation: bool
    reportar_indisponibilidade_total: bool
    regra_ramificacao: str
    estimado_em: str
    congelado_antes_do_teste: bool

    @property
    def avaliacoes_totais(self) -> int:
        return self.avaliacoes_grade_grossa + self.avaliacoes_busca

    @property
    def tetos(self) -> dict[str, float]:
        return {
            "otimizacao_de_lead": self.teto_fora_de_dominio_otimizacao,
            "descoberta": self.teto_fora_de_dominio_descoberta,
        }

    def as_dict(self) -> dict[str, Any]:
        return {
            "epsilon": self.epsilon,
            "avaliacoes_grade_grossa": self.avaliacoes_grade_grossa,
            "avaliacoes_busca": self.avaliacoes_busca,
            "avaliacoes_totais": self.avaliacoes_totais,
            "tetos_fora_de_dominio": self.tetos,
            "aplicacao_do_teto": self.aplicacao_do_teto,
            "corte_por_configuracao_de_ablation": self.corte_por_configuracao_de_ablation,
            "reportar_indisponibilidade_total": self.reportar_indisponibilidade_total,
            "regra_ramificacao": self.regra_ramificacao,
            "estimado_em": self.estimado_em,
            "congelado_antes_do_teste": self.congelado_antes_do_teste,
        }


@dataclass(frozen=True, slots=True)
class Limiares:
    minimo_classe_minoritaria: int
    minimo_total_por_alvo: int
    minimo_artigos_distintos: int
    minimo_esqueletos_classe_minoritaria: int
    maxima_fracao_por_esqueleto: float
    fallback_t1_minimo_classe_minoritaria: int
    fallback_t2_minimo_total: int
    validacao: DesenhoValidacao
    dominio: CorteDominio
    fixado_em: str
    fixado_por: str
    justificativa: str
    alvo_primario: str
    alvo_secundario: str
    agonista_referencia: str
    agonista_referencia_sinonimos: tuple[str, ...]
    registro_git: RegistroGit
    caminho: Path = field(compare=False)

    def as_dict(self) -> dict[str, Any]:
        return {
            "minimo_classe_minoritaria": self.minimo_classe_minoritaria,
            "minimo_total_por_alvo": self.minimo_total_por_alvo,
            "minimo_artigos_distintos": self.minimo_artigos_distintos,
            "minimo_esqueletos_classe_minoritaria": self.minimo_esqueletos_classe_minoritaria,
            "maxima_fracao_por_esqueleto": self.maxima_fracao_por_esqueleto,
            "fallback_t1_minimo_classe_minoritaria": self.fallback_t1_minimo_classe_minoritaria,
            "fallback_t2_minimo_total": self.fallback_t2_minimo_total,
            "validacao": self.validacao.as_dict(),
            "dominio": self.dominio.as_dict(),
            "fixado_em": self.fixado_em,
            "fixado_por": self.fixado_por,
            "justificativa": self.justificativa,
            "arquivo": str(self.caminho),
            "commit": self.registro_git.commit,
            "data_commit": self.registro_git.data_commit,
            "ordem_auditavel": self.registro_git.auditavel,
        }


def _git(args: list[str], cwd: Path) -> str | None:
    try:
        saida = subprocess.run(  # noqa: S603 - argumentos fixos, sem shell
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if saida.returncode != 0:
        return None
    return saida.stdout.strip()


def inspecionar_git(caminho: Path) -> RegistroGit:
    raiz = caminho.parent
    commit = _git(["log", "-1", "--format=%H", "--", str(caminho)], raiz) or None
    data = _git(["log", "-1", "--format=%cI", "--", str(caminho)], raiz) or None
    sujo = _git(["status", "--porcelain", "--", str(caminho)], raiz)
    limpo = sujo == "" if sujo is not None else False
    return RegistroGit(commit=commit or None, data_commit=data or None, limpo=limpo)


# --------------------------------------------------------------- validadores


def _ausente(campo: str) -> LimiarNaoRegistrado:
    return LimiarNaoRegistrado(
        f"'{campo}' não está registrado. Preencha, assine e faça commit do arquivo de "
        "limiares antes de contar — essa ordem é o que torna o gate honesto (§10.3). "
        "O inventário não roda sem isso."
    )


def _exigir_inteiro_positivo(valor: Any, campo: str, *, minimo: int = 1) -> int:
    if valor is None:
        raise _ausente(campo)
    if not isinstance(valor, int) or isinstance(valor, bool) or valor < minimo:
        raise LimiarNaoRegistrado(
            f"'{campo}' deve ser inteiro >= {minimo}; recebido: {valor!r}"
        )
    return valor


def _exigir_fracao(valor: Any, campo: str, *, aberto_em_um: bool = False) -> float:
    if valor is None:
        raise _ausente(campo)
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise LimiarNaoRegistrado(f"'{campo}' deve ser número entre 0 e 1; recebido: {valor!r}")
    numero = float(valor)
    limite_ok = 0 < numero < 1 if aberto_em_um else 0 < numero <= 1
    if not limite_ok:
        intervalo = "(0, 1)" if aberto_em_um else "(0, 1]"
        raise LimiarNaoRegistrado(f"'{campo}' deve estar em {intervalo}; recebido: {valor!r}")
    return numero


def _exigir_texto(valor: Any, campo: str) -> str:
    texto = (valor or "").strip() if isinstance(valor, str) else ""
    if not texto:
        raise LimiarNaoRegistrado(
            f"'{campo}' não está preenchido. O registro de quem fixou o limiar, quando e "
            "por quê é parte do gate, não burocracia.\n\n"
            "Atenção ao lugar do valor: ele vai ENTRE AS ASPAS. Texto depois de '#' é "
            "comentário e o TOML ignora — "
            f'{campo.split(".")[-1]} = ""   # valor aqui  →  continua vazio.'
        )
    return texto


def _carregar_validacao(bruto: dict[str, Any]) -> DesenhoValidacao:
    treino = _exigir_fracao(bruto.get("fracao_treino"), "validacao.fracao_treino")
    calibracao = _exigir_fracao(bruto.get("fracao_calibracao"), "validacao.fracao_calibracao")
    teste = _exigir_fracao(bruto.get("fracao_teste"), "validacao.fracao_teste")

    soma = treino + calibracao + teste
    if abs(soma - 1.0) > TOLERANCIA_SOMA_FRACOES:
        raise LimiarNaoRegistrado(
            f"As frações do split devem somar 1; somam {soma:.6f}. "
            "Split malformado invalida a derivação do limiar da classe minoritária."
        )

    return DesenhoValidacao(
        fracao_treino=treino,
        fracao_calibracao=calibracao,
        fracao_teste=teste,
        dobras=_exigir_inteiro_positivo(bruto.get("dobras"), "validacao.dobras", minimo=2),
        alpha_conformal=_exigir_fracao(
            bruto.get("alpha_conformal"), "validacao.alpha_conformal", aberto_em_um=True
        ),
    )


def _carregar_dominio(bruto: dict[str, Any]) -> CorteDominio:
    tetos: dict[str, float] = {}
    for caso, campo in (
        ("otimizacao de lead", "teto_fora_de_dominio_otimizacao"),
        ("descoberta", "teto_fora_de_dominio_descoberta"),
    ):
        if bruto.get(campo) is None:
            raise LimiarNaoRegistrado(
                f"'dominio.{campo}' não está registrado, e o inventário não roda sem "
                f"ele.\n\n"
                "O objetivo 'maximizar acurácia entre não abstidos' é degenerado sozinho: "
                "corte severíssimo abstém de quase tudo e a acurácia entre os poucos "
                "restantes vai a 100%. O objetivo só fica bem posto sob restrição — "
                "maximizar acurácia entre não abstidos SUJEITO A taxa de fora-de-domínio "
                f"<= teto, por classe, no caso de uso '{caso}'.\n\n"
                "O teto é decisão de produto (§5.2), informada pelo limite de poder do "
                "desenho mas não derivada dele. Nenhum valor é escolhido automaticamente."
            )
        tetos[campo] = _exigir_fracao(bruto.get(campo), f"dominio.{campo}", aberto_em_um=True)

    aplicacao = _exigir_texto(bruto.get("aplicacao_do_teto"), "dominio.aplicacao_do_teto")
    if aplicacao != "por_classe":
        raise LimiarNaoRegistrado(
            "'dominio.aplicacao_do_teto' deve ser 'por_classe'. Teto agregado esconde "
            "abstenção alta na classe minoritária, que é a capacidade que o produto "
            "promete — a mesma razão pela qual o gate de quatro classes existe."
        )

    if bruto.get("corte_por_configuracao_de_ablation") is not True:
        raise LimiarNaoRegistrado(
            "'dominio.corte_por_configuracao_de_ablation' deve ser true. A §4.3 compara "
            "quatro configurações, e cada uma tem acurácia diferente, logo corte ótimo "
            "diferente: sintonizar cada uma no seu próprio corte, só na calibração, é a "
            "comparação justa — compara cada método no seu melhor."
        )

    if bruto.get("reportar_indisponibilidade_total") is not True:
        raise LimiarNaoRegistrado(
            "'dominio.reportar_indisponibilidade_total' deve ser true. O teto governa "
            "apenas fora-de-domínio; a indisponibilidade total — união com o inconclusivo "
            "do conjunto conformal — é métrica de produto e é reportada à parte."
        )

    regra = _exigir_texto(bruto.get("regra_ramificacao"), "dominio.regra_ramificacao")
    for ramo in ("unimodal", "monotona"):
        if ramo not in regra:
            raise LimiarNaoRegistrado(
                f"'dominio.regra_ramificacao' precisa cobrir o ramo '{ramo}'. A regra "
                "existe para que a escolha entre busca de Fibonacci e bisseção esteja "
                "fixada ANTES de ver a forma da curva."
            )

    estimado_em = _exigir_texto(bruto.get("estimado_em"), "dominio.estimado_em")
    if estimado_em != "calibracao":
        raise LimiarNaoRegistrado(
            "'dominio.estimado_em' deve ser 'calibracao'. Estimar o corte no conjunto de "
            "teste é sobreajuste silencioso, que é o que o pré-registro existe para "
            "impedir (§5.1, item 5)."
        )

    if bruto.get("congelado_antes_do_teste") is not True:
        raise LimiarNaoRegistrado(
            "'dominio.congelado_antes_do_teste' deve ser true. O corte é congelado antes "
            "de qualquer acesso ao conjunto de teste (§5.1, item 5)."
        )

    return CorteDominio(
        epsilon=_exigir_fracao(bruto.get("epsilon"), "dominio.epsilon", aberto_em_um=True),
        avaliacoes_grade_grossa=_exigir_inteiro_positivo(
            bruto.get("avaliacoes_grade_grossa"), "dominio.avaliacoes_grade_grossa", minimo=3
        ),
        avaliacoes_busca=_exigir_inteiro_positivo(
            bruto.get("avaliacoes_busca"), "dominio.avaliacoes_busca", minimo=2
        ),
        teto_fora_de_dominio_otimizacao=tetos["teto_fora_de_dominio_otimizacao"],
        teto_fora_de_dominio_descoberta=tetos["teto_fora_de_dominio_descoberta"],
        aplicacao_do_teto=aplicacao,
        corte_por_configuracao_de_ablation=True,
        reportar_indisponibilidade_total=True,
        regra_ramificacao=regra,
        estimado_em=estimado_em,
        congelado_antes_do_teste=True,
    )


def carregar_limiares(caminho: str | Path) -> Limiares:
    """Carrega o registro de limiares, recusando execução se incompleto."""
    caminho = Path(caminho).resolve()
    if not caminho.exists():
        raise LimiarNaoRegistrado(f"Arquivo de limiares não encontrado: {caminho}")

    try:
        with caminho.open("rb") as fh:
            dados = tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise LimiarNaoRegistrado(
            f"Arquivo de limiares malformado ({caminho}): {exc}. "
            "TOML não tem valor nulo — represente 'não registrado' deixando a linha "
            "comentada."
        ) from exc

    gate = dados.get("gate", {})
    registro = dados.get("registro", {})
    alvos = dados.get("alvos", {})
    harmonizacao = dados.get("harmonizacao", {})

    validacao = _carregar_validacao(dados.get("validacao", {}))
    dominio = _carregar_dominio(dados.get("dominio", {}))

    minimo_esqueletos = _exigir_inteiro_positivo(
        gate.get("minimo_esqueletos_classe_minoritaria"),
        "gate.minimo_esqueletos_classe_minoritaria",
    )
    if minimo_esqueletos < validacao.dobras:
        raise LimiarNaoRegistrado(
            f"'gate.minimo_esqueletos_classe_minoritaria' ({minimo_esqueletos}) é menor que "
            f"o número de dobras ({validacao.dobras}). Abaixo disso alguma dobra fica sem "
            "a classe minoritária e o scaffold split deixa de ser split."
        )

    return Limiares(
        minimo_classe_minoritaria=_exigir_inteiro_positivo(
            gate.get("minimo_classe_minoritaria"), "gate.minimo_classe_minoritaria"
        ),
        minimo_total_por_alvo=_exigir_inteiro_positivo(
            gate.get("minimo_total_por_alvo"), "gate.minimo_total_por_alvo"
        ),
        minimo_artigos_distintos=_exigir_inteiro_positivo(
            gate.get("minimo_artigos_distintos"), "gate.minimo_artigos_distintos"
        ),
        minimo_esqueletos_classe_minoritaria=minimo_esqueletos,
        maxima_fracao_por_esqueleto=_exigir_fracao(
            gate.get("maxima_fracao_por_esqueleto"), "gate.maxima_fracao_por_esqueleto"
        ),
        fallback_t1_minimo_classe_minoritaria=_exigir_inteiro_positivo(
            dados.get("fallback_t1_binario", {}).get("minimo_classe_minoritaria"),
            "fallback_t1_binario.minimo_classe_minoritaria",
        ),
        fallback_t2_minimo_total=_exigir_inteiro_positivo(
            dados.get("fallback_t2_regressao", {}).get("minimo_total"),
            "fallback_t2_regressao.minimo_total",
        ),
        validacao=validacao,
        dominio=dominio,
        fixado_em=_exigir_texto(registro.get("fixado_em"), "registro.fixado_em"),
        fixado_por=_exigir_texto(registro.get("fixado_por"), "registro.fixado_por"),
        justificativa=_exigir_texto(registro.get("justificativa"), "registro.justificativa"),
        alvo_primario=_exigir_texto(alvos.get("primario"), "alvos.primario"),
        alvo_secundario=_exigir_texto(alvos.get("secundario"), "alvos.secundario"),
        agonista_referencia=_exigir_texto(
            harmonizacao.get("agonista_referencia"), "harmonizacao.agonista_referencia"
        ),
        agonista_referencia_sinonimos=tuple(
            str(s).lower() for s in harmonizacao.get("agonista_referencia_sinonimos", [])
        ),
        registro_git=inspecionar_git(caminho),
        caminho=caminho,
    )

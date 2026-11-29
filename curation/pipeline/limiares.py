"""Leitura e verificação do registro de limiares da Fase A.

O gate só é honesto se o limiar for fixado antes da contagem (§10.3, Apêndice B
item 4). Este módulo faz duas coisas:

1. Recusa a execução do inventário enquanto o limiar for nulo.
2. Registra o commit git do arquivo de limiares, com data, para que a ordem
   seja **auditável** e não apenas afirmada. Arquivo não comprometido gera
   aviso explícito no relatório.
"""

from __future__ import annotations

import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class LimiarNaoRegistrado(RuntimeError):
    """O inventário foi disparado antes de o limiar ser fixado."""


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
class Limiares:
    minimo_classe_minoritaria: int
    minimo_total_por_alvo: int
    minimo_artigos_distintos: int
    minimo_esqueletos_classe_minoritaria: int
    maxima_fracao_por_esqueleto: float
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


def _exigir_inteiro_positivo(valor: Any, campo: str) -> int:
    if valor is None:
        raise LimiarNaoRegistrado(
            f"'{campo}' não está registrado. Fixe o limiar, assine e faça commit do "
            "arquivo de limiares antes de contar — essa ordem é o que torna o gate "
            "honesto (§10.3). O inventário não roda sem isso."
        )
    if not isinstance(valor, int) or isinstance(valor, bool) or valor <= 0:
        raise LimiarNaoRegistrado(f"'{campo}' deve ser inteiro positivo; recebido: {valor!r}")
    return valor


def _exigir_fracao(valor: Any, campo: str) -> float:
    if valor is None:
        raise LimiarNaoRegistrado(
            f"'{campo}' não está registrado. Fixe o limiar, assine e faça commit do "
            "arquivo de limiares antes de contar — essa ordem é o que torna o gate "
            "honesto (§10.3). O inventário não roda sem isso."
        )
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise LimiarNaoRegistrado(f"'{campo}' deve ser número entre 0 e 1; recebido: {valor!r}")
    if not 0 < float(valor) <= 1:
        raise LimiarNaoRegistrado(f"'{campo}' deve estar em (0, 1]; recebido: {valor!r}")
    return float(valor)


def _exigir_texto(valor: Any, campo: str) -> str:
    texto = (valor or "").strip() if isinstance(valor, str) else ""
    if not texto:
        raise LimiarNaoRegistrado(
            f"'{campo}' não está preenchido. O registro de quem fixou o limiar, quando e "
            "por quê é parte do gate, não burocracia."
        )
    return texto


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
        minimo_esqueletos_classe_minoritaria=_exigir_inteiro_positivo(
            gate.get("minimo_esqueletos_classe_minoritaria"),
            "gate.minimo_esqueletos_classe_minoritaria",
        ),
        maxima_fracao_por_esqueleto=_exigir_fracao(
            gate.get("maxima_fracao_por_esqueleto"), "gate.maxima_fracao_por_esqueleto"
        ),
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

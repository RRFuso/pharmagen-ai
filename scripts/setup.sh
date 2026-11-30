#!/usr/bin/env bash
# Prepara o ambiente do PHARMAGEN AI. Um comando, sem bloco para colar.
#
#   bash scripts/setup.sh
#
# Existe porque a instrução anterior era um bloco com comentários: colado no
# terminal, as linhas de ativação do venv viraram comentários e o pip instalou
# no Python do sistema. Script não tem esse problema.
set -euo pipefail

cd "$(dirname "$0")/.."

# --- versão do Python -------------------------------------------------------
# As versões em requirements.txt são fixadas para reprodutibilidade, e o
# psycopg fixado não tem roda compilada para 3.14. O CI roda 3.12.
MINIMA="3.12"
MAXIMA_EXCLUSIVA="3.14"

achar_python() {
  for candidato in python3.13 python3.12 python3 python; do
    if command -v "$candidato" >/dev/null 2>&1; then
      local v
      v=$("$candidato" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo "0.0")
      if [ "$(printf '%s\n%s\n' "$MINIMA" "$v" | sort -V | head -1)" = "$MINIMA" ] &&
         [ "$(printf '%s\n%s\n' "$v" "$MAXIMA_EXCLUSIVA" | sort -V | head -1)" = "$v" ] &&
         [ "$v" != "$MAXIMA_EXCLUSIVA" ]; then
        echo "$candidato"
        return 0
      fi
    fi
  done
  return 1
}

if ! PY=$(achar_python); then
  echo "ERRO: nenhum Python entre $MINIMA e $MAXIMA_EXCLUSIVA (exclusivo) encontrado." >&2
  echo >&2
  echo "Versões vistas:" >&2
  for c in python3.14 python3.13 python3.12 python3 python; do
    command -v "$c" >/dev/null 2>&1 && echo "  $c -> $("$c" -V 2>&1)" >&2
  done
  echo >&2
  echo "As versões de requirements.txt são fixadas, e o psycopg fixado não tem" >&2
  echo "roda compilada para 3.14. Em Codespaces, reabra o repo em um Codespace" >&2
  echo "novo: o .devcontainer deste projeto usa 3.12." >&2
  exit 1
fi

echo "Python: $PY ($("$PY" -V 2>&1))"

# --- ambiente virtual -------------------------------------------------------
# Um .venv que ja existe pode ter sido criado com versao fora da faixa — por
# exemplo o 3.14 da imagem padrao do Codespaces. Reaproveitar sem checar fazia
# o pip falhar no meio e deixar o ambiente incompleto, com erro distante da
# causa ("No module named httpx" numa execucao posterior).
recriar=0
if [ -x .venv/bin/python ]; then
  V_VENV=$(./.venv/bin/python -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo "0.0")
  if [ "$(printf '%s\n%s\n' "$MINIMA" "$V_VENV" | sort -V | head -1)" != "$MINIMA" ] ||
     [ "$V_VENV" = "$MAXIMA_EXCLUSIVA" ] ||
     [ "$(printf '%s\n%s\n' "$V_VENV" "$MAXIMA_EXCLUSIVA" | sort -V | head -1)" != "$V_VENV" ]; then
    echo "O .venv existente usa Python $V_VENV, fora da faixa. Recriando."
    recriar=1
  fi
else
  recriar=1
fi

if [ "$recriar" = "1" ]; then
  rm -rf .venv
  "$PY" -m venv .venv
fi

# --- pip dentro do venv -----------------------------------------------------
# Em Debian/Ubuntu (a base do Codespaces) o modulo `ensurepip` vem no pacote
# separado pythonX.Y-venv. Sem ele `python -m venv` cria o .venv mas sem pip, e
# o erro aparece longe da causa: "No module named pip". Aqui o script repara
# isso em vez de abortar, porque a distribuicao e quem falta, nao o projeto.
garantir_pip() {
  if ./.venv/bin/python -m pip --version >/dev/null 2>&1; then
    return 0
  fi
  echo "O .venv foi criado sem pip. Instalando com ensurepip."
  if ./.venv/bin/python -m ensurepip --default-pip >/dev/null 2>&1 &&
     ./.venv/bin/python -m pip --version >/dev/null 2>&1; then
    return 0
  fi
  echo "ensurepip indisponivel neste Python. Tentando o get-pip.py oficial."
  if command -v curl >/dev/null 2>&1 &&
     curl -fsSL https://bootstrap.pypa.io/get-pip.py -o .venv/get-pip.py &&
     ./.venv/bin/python .venv/get-pip.py --quiet &&
     ./.venv/bin/python -m pip --version >/dev/null 2>&1; then
    rm -f .venv/get-pip.py
    return 0
  fi
  rm -f .venv/get-pip.py
  return 1
}

V_ALVO=$(./.venv/bin/python -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo "3.12")
if ! garantir_pip; then
  echo "ERRO: nao foi possivel instalar o pip dentro do .venv." >&2
  echo "Instale o pacote de venv da distribuicao e rode este script de novo:" >&2
  echo "  sudo apt-get update && sudo apt-get install -y python${V_ALVO}-venv" >&2
  exit 1
fi

# Chama o python do venv diretamente, em vez de depender de `activate`: assim
# o script funciona igual em terminal interativo e em postCreateCommand.
./.venv/bin/python -m pip install --quiet --upgrade pip
./.venv/bin/python -m pip install -r requirements-dev.txt

# --- o script verifica o proprio resultado ----------------------------------
# `pip install` pode terminar com pacote faltando sem que o erro apareca onde
# importa. Falhar aqui, com o nome do modulo, e melhor que falhar depois numa
# execucao do inventario.
echo
echo "Conferindo o ambiente..."
if ! ./.venv/bin/python - <<'PYCHECK'
import sys

OBRIGATORIOS = {
    "httpx": "cliente HTTP do ChEMBL",
    "rdkit": "canonizacao quimica e esqueletos de Bemis-Murcko",
    "pytest": "suite de testes",
    "fastapi": "API",
    "sqlalchemy": "modelo de dados",
}
faltando = []
for modulo, para_que in OBRIGATORIOS.items():
    try:
        __import__(modulo)
    except ImportError:
        faltando.append(f"  {modulo} ({para_que})")

if faltando:
    print("Modulos obrigatorios ausentes:", file=sys.stderr)
    print("\n".join(faltando), file=sys.stderr)
    sys.exit(1)
print(f"  Python {sys.version.split()[0]} — todos os modulos obrigatorios presentes")
PYCHECK
then
  echo >&2
  echo "ERRO: o ambiente ficou incompleto. A saida do pip acima tem a causa." >&2
  echo "Em Codespaces, a imagem padrao traz Python 3.14, em que este projeto" >&2
  echo "nao instala: abra um Codespace NOVO para usar o .devcontainer (3.12)." >&2
  exit 1
fi

echo
echo "Pronto. O ambiente está em .venv/ — chame-o direto, sem ativar:"
echo
echo "  ./.venv/bin/python -m curation.pipeline.fase_a     # inventário da Fase A"
echo "  ./.venv/bin/python -m pytest -m 'not requires_db'  # testes sem banco"
echo
echo "O inventário NÃO precisa de banco. Antes de rodá-lo, assine o bloco"
echo "[registro] em experiments/PHARMAGEN-001/fase_a_limiares.toml e faça commit."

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
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv
fi

# Chama o python do venv diretamente, em vez de depender de `activate`: assim
# o script funciona igual em terminal interativo e em postCreateCommand.
./.venv/bin/python -m pip install --quiet --upgrade pip
./.venv/bin/python -m pip install --quiet -r requirements-dev.txt

echo
echo "Pronto. O ambiente está em .venv/ — chame-o direto, sem ativar:"
echo
echo "  ./.venv/bin/python -m curation.pipeline.fase_a     # inventário da Fase A"
echo "  ./.venv/bin/python -m pytest -m 'not requires_db'  # testes sem banco"
echo
echo "O inventário NÃO precisa de banco. Antes de rodá-lo, assine o bloco"
echo "[registro] em experiments/PHARMAGEN-001/fase_a_limiares.toml e faça commit."

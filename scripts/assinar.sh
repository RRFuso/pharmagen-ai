#!/usr/bin/env bash
# Preenche o bloco [registro] do arquivo de limiares da Fase A.
#
#   bash scripts/assinar.sh "Seu Nome Completo"
#   bash scripts/assinar.sh "Seu Nome" "justificativa propria"
#
# Existe porque editar esse bloco a mao e erro facil: o template tinha
# comentarios nas mesmas linhas, e o valor acabou dentro do comentario, onde o
# TOML o ignora. Um script escreve no lugar certo e CONFERE com o proprio
# parser antes de terminar.
#
# O script NAO faz commit. A assinatura e um ato de quem decide, e o commit e
# o que a registra: ele fica com voce.
set -euo pipefail

cd "$(dirname "$0")/.."

ARQUIVO="experiments/PHARMAGEN-001/fase_a_limiares.toml"

JUSTIFICATIVA_ACORDADA="Desenho e limiares fixados antes da contagem. Tetos de fora-de-dominio definidos por classe e caso de uso; o teto de 30% para descoberta aceita poder limitrofe, que sera reportado sem elevar o teto apos observar os resultados."

if [ $# -lt 1 ]; then
  echo "uso: bash scripts/assinar.sh \"Seu Nome Completo\" [justificativa]" >&2
  exit 2
fi

NOME="$1"
JUSTIFICATIVA="${2:-$JUSTIFICATIVA_ACORDADA}"
DATA=$(date +%F)

PY=./.venv/bin/python
[ -x "$PY" ] || PY=python3

NOME="$NOME" JUSTIFICATIVA="$JUSTIFICATIVA" DATA="$DATA" ARQUIVO="$ARQUIVO" "$PY" - <<'PYEOF'
import os
import pathlib
import re
import sys
import tomllib

arquivo = pathlib.Path(os.environ["ARQUIVO"])
nome = os.environ["NOME"].strip()
justificativa = os.environ["JUSTIFICATIVA"].strip()
data = os.environ["DATA"].strip()

if not arquivo.exists():
    sys.exit(f"ERRO: {arquivo} nao encontrado. Rode do diretorio do projeto.")

if '"' in nome or '"' in justificativa:
    sys.exit('ERRO: nome e justificativa nao podem conter aspas duplas.')

texto = arquivo.read_text(encoding="utf-8")
valores = {"fixado_em": data, "fixado_por": nome, "justificativa": justificativa}

for campo, valor in valores.items():
    # Substitui a linha inteira, com ou sem comentario, dentro ou fora das
    # aspas: qualquer estado anterior converge para o certo.
    padrao = re.compile(rf'^{campo}\s*=.*$', re.MULTILINE)
    if not padrao.search(texto):
        sys.exit(f"ERRO: linha '{campo} = ...' nao encontrada em {arquivo}.")
    texto = padrao.sub(f'{campo} = "{valor}"', texto, count=1)

arquivo.write_text(texto, encoding="utf-8")

# Confere com o proprio parser, nao com a vista.
with arquivo.open("rb") as fh:
    registro = tomllib.load(fh)["registro"]

for campo, esperado in valores.items():
    obtido = registro.get(campo, "")
    if obtido != esperado:
        sys.exit(f"ERRO: '{campo}' ficou como {obtido!r}, esperado {esperado!r}.")

print("Registro preenchido e conferido pelo parser:")
print(f"  fixado_em     : {registro['fixado_em']}")
print(f"  fixado_por    : {registro['fixado_por']}")
print(f"  justificativa : {len(registro['justificativa'])} caracteres")
PYEOF

echo
echo "Conferindo se o gate aceita o registro completo..."
if "$PY" -c "
from curation.pipeline.limiares import carregar_limiares
l = carregar_limiares('$ARQUIVO')
print(f'  aceito — assinado por {l.fixado_por} em {l.fixado_em}')
print(f'  calibracao implicada: {l.validacao.calibracao_implicada(l.minimo_classe_minoritaria)} obs/classe (exigencia: 68)')
" 2>&1; then
  echo
  echo "Agora o commit, que e o que registra a autoria:"
  echo
  echo "  git commit -am \"Preenche a assinatura do registro da Fase A\""
  echo "  git push"
  echo "  ./.venv/bin/python -m curation.pipeline.fase_a"
else
  echo >&2
  echo "O gate ainda recusa. A mensagem acima diz o que falta." >&2
  exit 1
fi

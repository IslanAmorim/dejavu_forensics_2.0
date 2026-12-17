#!/usr/bin/env bash
# ============================================================================
#  Dejavu Forensics 2.0 - CRIAR UMA EXTENSAO NOVA a partir de exemplos
#
#    1) coloque 1000 arquivos na pasta  extensoes_novas/<ext>/
#       (ex.: extensoes_novas/psd/ com 1000 .psd, como cada classe da tese)
#    2) bash ADICIONAR_EXTENSAO.sh psd
#
#  A ferramenta aprende o inicio (numero magico) e o fim do formato, treina
#  as redes MLP com a classe nova e mede tudo em 1/3 dos exemplos que ficou
#  fora do treino. Se a recuperacao e a rede passarem de 80%, a extensao
#  entra no software sozinha; se nao, fica de fora e ele diz por que.
#  Ver tambem:  bash ADICIONAR_EXTENSAO.sh --listar  |  --remover psd
# ============================================================================
cd "$(dirname "$0")"
PY=.venv/bin/python
if [ ! -x "$PY" ]; then
  echo "Rode antes:  bash INSTALAR.sh"
  exit 1
fi

case "$1" in
  --listar)  exec $PY -m dejavu_forensics nova-extensao --listar ;;
  --remover) exec $PY -m dejavu_forensics nova-extensao "$2" --remover ;;
esac

EXT="$1"
if [ -z "$EXT" ]; then
  read -rp "Qual extensao quer criar? (ex.: psd): " EXT
fi
EXT="${EXT#.}"
EXT="${EXT,,}"
[ -z "$EXT" ] && exit 1

PASTA="extensoes_novas/$EXT"
N=$(find "$PASTA" -maxdepth 1 -type f ! -iname 'LEIA-ME*' 2>/dev/null | wc -l)
if [ "$N" -lt 10 ]; then
  mkdir -p "$PASTA"
  echo "Coloque 1000 arquivos .$EXT (como cada classe da tese) na pasta:"
  echo "   $(pwd)/$PASTA"
  echo "(tem $N agora) e rode de novo:  bash ADICIONAR_EXTENSAO.sh $EXT"
  exit 0
fi

$PY -m dejavu_forensics nova-extensao "$EXT"

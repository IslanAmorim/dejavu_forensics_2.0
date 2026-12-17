#!/usr/bin/env bash
# ============================================================================
#  Dejavu Forensics 2.0 - PODA DOS NEURONIOS DE ENTRADA GUIADA PELO
#  ORCAMENTO DE ERRO (no Kali)
#
#    bash PODA_RODAR.sh                  relatorio + recuperacao com a rede
#                                        podada (1 minuto)
#    bash PODA_RODAR.sh rapido           refaz o experimento numa amostra
#                                        (300 arquivos/classe, ~15-30 min)
#    bash PODA_RODAR.sh completo         refaz o experimento inteiro, com a
#                                        recuperacao PREVISTA (~1-2 h)
#    bash PODA_RODAR.sh completo /caminho/16MIl
#                                        idem + recuperacao MEDIDA arquivo por
#                                        arquivo na base original (~2-3 h)
# ============================================================================
set -e
cd "$(dirname "$0")"

# rede podada usada na demonstracao de recuperacao (gerada no Windows)
K=32
REDE="modelos/poda/footer_ext_mlp_orcamento_k${K}.joblib"
MODO="${1:-relatorio}"
BASE="$2"

if [ ! -x .venv/bin/python ]; then
  echo "== preparando o ambiente (so na 1a vez) =="
  if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update -y
    sudo apt-get install -y python3 python3-venv python3-pip
  fi
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt
fi
PY=.venv/bin/python

case "$MODO" in
  relatorio)
    if [ ! -f resultados_poda/resultados_poda.json ]; then
      echo "Os resultados do experimento ainda nao estao neste pacote."
      echo "Para gerar aqui mesmo:  bash PODA_RODAR.sh rapido"
      exit 0
    fi
    echo "== resultados do experimento (rodado no Windows, base completa) =="
    $PY -m dejavu_forensics podar --so-relatorio -o resultados_poda
    ;;
  rapido)
    echo "== experimento de poda, amostra rapida =="
    $PY -m dejavu_forensics podar --rapido -o resultados_poda_kali
    ;;
  completo)
    echo "== experimento de poda completo =="
    if [ -n "$BASE" ]; then
      $PY -m dejavu_forensics podar -o resultados_poda_kali --base "$BASE"
    else
      $PY -m dejavu_forensics podar -o resultados_poda_kali
    fi
    ;;
  *)
    echo "uso: bash PODA_RODAR.sh [relatorio|rapido|completo] [pasta_da_base]"
    exit 2
    ;;
esac

if [ ! -f "$REDE" ]; then
  echo
  echo "(rede podada $REDE ainda nao incluida - pulando a recuperacao com ela)"
  exit 0
fi
echo
echo "== recuperacao com a REDE PODADA (${K} entradas) decidindo o fim do arquivo =="
rm -rf recuperados_podada
$PY -m dejavu_forensics carve disco_de_teste.img -o recuperados_podada \
    --fex ext --modelo mlp --rodape ml --rede-rodape "$REDE"

echo
echo "== conferencia byte a byte com o gabarito =="
sha256sum recuperados_podada/* | awk '{print $1}' | sort > /tmp/dejavu_a.txt
sha256sum gabarito/*           | awk '{print $1}' | sort > /tmp/dejavu_b.txt
if diff /tmp/dejavu_a.txt /tmp/dejavu_b.txt >/dev/null; then
  echo ">> IDENTICOS: $(wc -l < /tmp/dejavu_b.txt) de $(wc -l < /tmp/dejavu_b.txt) arquivos"
else
  echo ">> DIFERENTES - veja: diff /tmp/dejavu_a.txt /tmp/dejavu_b.txt"
fi
echo
echo "Relatorio e graficos (abrir no navegador):"
ls -1 resultados_poda*/RELATORIO_PODA.txt resultados_poda*/*.svg 2>/dev/null

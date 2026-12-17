#!/usr/bin/env bash
# Copia N exemplos sinteticos de cada uma das 34 extensoes do catalogo
set -e
ORIG=~/dejavu_build/extensoes_novas
DEST="$1"; N="${2:-20}"
for d in "$ORIG"/*/; do
  e=$(basename "$d"); E=${e^^}
  mkdir -p "$DEST/$E"
  find "$d" -maxdepth 1 -type f | sort | shuf -n "$N" --random-source=<(yes 2026) | while read -r f; do cp "$f" "$DEST/$E/"; done
  echo "$E $(ls "$DEST/$E" | wc -l)"
done

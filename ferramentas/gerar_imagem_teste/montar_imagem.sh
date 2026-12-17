#!/usr/bin/env bash
# Monta a imagem FAT32 de teste (clusters de 4096 B) com as amostras
# sinteticas, em ordem sorteada, e o gabarito (SHA-256 de cada arquivo).
#   sudo bash montar_imagem.sh <pasta_amostras> <saida_dir>
set -euo pipefail
AM="$1"; OUT="$2"
mkdir -p "$OUT"
IMG="$OUT/disco_50_extensoes.dd"
TOTAL=$(du -sb "$AM" | cut -f1)
MB=$(( TOTAL * 13 / 10 / 1048576 + 64 ))
rm -f "$IMG"
# o dispositivo do experimento foi esterilizado com dados aleatorios
head -c "${MB}M" /dev/urandom > "$IMG"
mkfs.vfat -F 32 -s 8 -S 512 -n DEJAVU "$IMG" >/dev/null
MNT=$(mktemp -d)
mount -o loop "$IMG" "$MNT"
GAB="$OUT/gabarito_50_extensoes.csv"
echo "extensao,arquivo,tamanho,sha256,origem" > "$GAB"
cd "$AM"
find . -type f | sort | shuf --random-source=<(yes 2026) > "$OUT/ordem_de_gravacao.txt"
while read -r f; do
  e=$(basename "$(dirname "$f")")
  mkdir -p "$MNT/$e"
  cp "$f" "$MNT/$e/"
  echo "$e,$(basename "$f"),$(stat -c %s "$f"),$(sha256sum "$f" | cut -d' ' -f1),sintetico" >> "$GAB"
done < "$OUT/ordem_de_gravacao.txt"
sync; umount "$MNT"; rmdir "$MNT"
# cada arquivo vai para a sua pasta de originais (a auditoria compara por SHA-256)
mkdir -p "$OUT/originais_50_extensoes"
cp -r "$AM"/. "$OUT/originais_50_extensoes/"
sha256sum "$IMG" > "$IMG.sha256"
echo "imagem: $IMG ($MB MB), $(($(wc -l < "$GAB") - 1)) arquivos"

#!/usr/bin/env bash
# Imagem de demonstracao com as 50 extensoes: 3 arquivos sinteticos de cada
# (o 5o, o 10o e o 15o menores das 20 da imagem de teste), FAT32 de 36 MB com
# clusters de 4096 B, espaco livre aleatorio, formatada depois de gravada.
#   sudo bash montar_demo_50.sh <originais_50_extensoes> <saida_dir>
set -euo pipefail
SRC="$1"; OUT="$2"
rm -rf "$OUT"; mkdir -p "$OUT/amostras" "$OUT/originais_demo_50_extensoes"
python3 - "$SRC" "$OUT" <<'PY'
import os, shutil, sys
src, out = sys.argv[1], sys.argv[2]
for ext in sorted(os.listdir(src)):
    p = os.path.join(src, ext)
    arqs = sorted((os.path.getsize(os.path.join(p, f)), f) for f in os.listdir(p))
    os.makedirs(os.path.join(out, "amostras", ext))
    for n, i in enumerate((4, 9, 14), 1):
        f = arqs[i][1]
        nome = f"{ext}_{n:02d}{os.path.splitext(f)[1]}"
        shutil.copyfile(os.path.join(p, f), os.path.join(out, "amostras", ext, nome))
        shutil.copyfile(os.path.join(p, f), os.path.join(out, "originais_demo_50_extensoes", nome))
PY
IMG="$OUT/disco_demo_50_extensoes.dd"
head -c 36M /dev/urandom > "$IMG"            # disco esterilizado com dados aleatorios
mkfs.vfat -F 32 -s 8 -S 512 -n DEJAVU "$IMG" > /dev/null
MNT=$(mktemp -d); mount -o loop "$IMG" "$MNT"
cd "$OUT/amostras"
find . -type f | sort | shuf --random-source=<(yes 2026) | while read -r f; do
  e=$(basename "$(dirname "$f")"); mkdir -p "$MNT/$e"; cp "$f" "$MNT/$e/"
done
sync; df -h "$MNT" | tail -n 1; umount "$MNT"; rmdir "$MNT"
# formatacao rapida: o sistema de arquivos some, os dados continuam no disco
mkfs.vfat -F 32 -s 8 -S 512 -n DEJAVU "$IMG" > /dev/null
rm -rf "$OUT/amostras"
chown -R kali:kali "$OUT"
echo "imagem: $(stat -c %s "$IMG") bytes, $(ls "$OUT/originais_demo_50_extensoes" | wc -l) arquivos, $(ls "$OUT/originais_demo_50_extensoes" | sed -E 's/_[0-9]+\..*//' | sort -u | wc -l) extensoes"
sha256sum "$IMG"

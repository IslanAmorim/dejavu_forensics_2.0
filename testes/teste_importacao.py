"""Qualquer modulo pode ser o primeiro a ser importado (sem importacao circular)."""
import os, subprocess, sys
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for m in ("carver", "formats", "catalogo", "extensoes", "evidencia", "train", "features", "cli"):
    r = subprocess.run([sys.executable, "-c", f"import dejavu_forensics.{m}; from dejavu_forensics import formats, carver; print(len(formats.CLASSES))"],
                       cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, f"{m}: {r.stderr[-400:]}"
    print(m, "ok", r.stdout.strip(), "extensoes")

# Rotulo repetido mistura duas classes no treino (aconteceu): ativar o catalogo
# inteiro por cima de um extensoes.json com buracos nao pode repetir nenhum.
import sys                                              # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dejavu_forensics import catalogo, formats          # noqa: E402
for _n in catalogo.NOMES:
    catalogo.ativar(_n)
assert len(set(formats.LABEL.values())) == len(formats.LABEL), formats.LABEL
print("rotulos unicos:", len(formats.LABEL))

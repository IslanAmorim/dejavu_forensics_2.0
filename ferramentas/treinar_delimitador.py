"""
Treina o delimitador sequencial (dejavu_forensics/delimitador.py).

    python treinar_delimitador.py <saida.joblib> [--base16 <pasta 16MIl>]
        [--extras <pasta com uma subpasta por extensao>] [--por-classe N]
        [--dobra 0|1]      usa so metade da base (hash do nome), para avaliar
                           na outra metade

--base16: base rotulada por dados/rotulos.csv. --extras: ex. extensoes_novas.
"""
import argparse
import csv
import os
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from dejavu_forensics import catalogo, delimitador, formats  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("saida")
    ap.add_argument("--base16")
    ap.add_argument("--extras")
    ap.add_argument("--por-classe", type=int, default=1000)
    ap.add_argument("--corpos", type=int, default=16)
    ap.add_argument("--dobra", type=int)
    a = ap.parse_args()
    for n in catalogo.NOMES:                 # rotula todas, aprovadas ou nao
        catalogo.ativar(n)
    arq, classes = [], []
    if a.base16:
        rot = [r for r in csv.DictReader(open(os.path.join(
            RAIZ, "dados", "rotulos.csv"), encoding="utf-8"))
            if r["classe"] != "DESCONHECIDO"]
        for c in dict.fromkeys(r["classe"] for r in rot):
            fs = [r["arquivo"] for r in rot if r["classe"] == c]
            if a.dobra is not None:
                fs = [f for f in fs if int(f[:8], 16) % 2 == a.dobra]
            arq += [(os.path.join(a.base16, f), c) for f in fs[:a.por_classe]]
            classes.append(c)
    if a.extras:
        for d in sorted(os.listdir(a.extras)):
            c, p = d.upper(), os.path.join(a.extras, d)
            if c in classes or not os.path.isdir(p):
                continue
            fs = sorted(f for f in os.listdir(p) if os.path.isfile(os.path.join(p, f)))
            arq += [(os.path.join(p, f), c) for f in fs[:a.por_classe]]
            classes.append(c)
    classes = sorted(classes)
    print(f"{len(arq)} arquivos, {len(classes)} classes", flush=True)
    t = time.time()
    d = delimitador.treinar(arq, classes, corpos=a.corpos)
    os.makedirs(os.path.dirname(os.path.abspath(a.saida)), exist_ok=True)
    d.salvar(a.saida)
    print(f"gravado em {a.saida} ({time.time() - t:.0f}s)")


if __name__ == "__main__":
    main()

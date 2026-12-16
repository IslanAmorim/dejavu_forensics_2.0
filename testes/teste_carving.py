"""
Teste de ponta a ponta do motor de carving, em imagem sintetica.

Monta uma imagem pericial artificial com arquivos conhecidos das 16 classes,
alinhados em cluster e separados por espaco zerado -- o mesmo arranjo que um
pendrive esterilizado com wipe e depois formatado apresenta. Em seguida
recupera e confere byte a byte, por SHA-256.

E o teste que separa erro de algoritmo de limitacao dos dados: aqui a
resposta certa e conhecida.

    python testes/teste_carving.py [--base CAMINHO] [--por-classe N]
"""

from __future__ import annotations

import argparse
import hashlib
import os
import random
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dejavu_forensics import carver, catalogo, formats                       # noqa: E402

# Base de 16 mil: pasta ao lado do programa, ou DEJAVU_BASE.
BASE_PADRAO = os.environ.get("DEJAVU_BASE", os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..",
    "Files_16000-003", "16MIl"))
CLUSTER = 4096


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def monta_imagem(base: str, por_classe: int, destino: str, seed: int = 7,
                 slack: str = "real"):
    """Grava a imagem sintetica e devolve o gabarito {sha: classe}.

    slack="real" e o que se mediu na imagem de 8 GB: zeros ate o fim do
    setor de 512 bytes (o sistema operacional completa) e, dai em diante, o
    ruido do wipe. "aleatorio" nao tem os zeros; nenhum disco e assim, mas e o
    pior caso para o fim de SQL e EML.
    slack="zero" e o caso mais facil, util para isolar problemas.
    """
    rng = random.Random(seed)
    nomes = sorted(os.listdir(base))
    rng.shuffle(nomes)

    # so as 16 do conjunto inicial: a base nao tem arquivos das extensoes do catalogo
    escolhidos: dict[str, list] = {c: [] for c in formats.CLASSES
                                   if c not in catalogo.NOMES}
    for nome in nomes:
        if all(len(v) >= por_classe for v in escolhidos.values()):
            break
        caminho = os.path.join(base, nome)
        if not os.path.isfile(caminho):
            continue
        try:
            with open(caminho, "rb") as fh:
                dados = fh.read(64 << 20)
        except OSError:
            continue
        rot = formats.deep_label(dados)
        if not rot:
            continue
        cls = rot[0]
        if len(escolhidos.get(cls, nomes)) < por_classe:
            escolhidos[cls].append((nome, dados))

    def enche(n: int) -> bytes:
        if n <= 0:
            return b""
        if slack == "zero":
            return b"\x00" * n
        return bytes(rng.randrange(256) for _ in range(n))

    gabarito = {}
    with open(destino, "wb") as img:
        img.write(b"\x00" * CLUSTER * 4)              # setor de boot ficticio
        itens = [(c, n, d) for c, v in escolhidos.items() for n, d in v]
        rng.shuffle(itens)
        for cls, nome, dados in itens:
            gabarito[sha(dados)] = (cls, nome, len(dados))
            img.write(dados)
            sobra = (-len(dados)) % CLUSTER                    # slack
            if slack == "real":        # zeros ate o fim do setor, depois ruido
                zeros = (-len(dados)) % 512
                img.write(bytes(zeros))
                sobra -= zeros
            img.write(enche(sobra))
            img.write(enche(CLUSTER * rng.randint(0, 2)))      # intervalo
    return gabarito, {c: len(v) for c, v in escolhidos.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE_PADRAO)
    ap.add_argument("--por-classe", type=int, default=3)
    ap.add_argument("--manter", action="store_true",
                    help="nao apagar a pasta temporaria ao final")
    ap.add_argument("--slack", default="real",
                    choices=["real", "aleatorio", "zero"],
                    help="conteudo do espaco livre (padrao: real, como no disco)")
    args = ap.parse_args()
    if not os.path.isdir(args.base):
        sys.exit("este teste usa a base de 16 mil arquivos, que nao acompanha o "
                 "programa: --base <pasta> ou DEJAVU_BASE")

    tmp = tempfile.mkdtemp(prefix="df16_teste_")
    imagem = os.path.join(tmp, "sintetica.img")
    saida = os.path.join(tmp, "recuperados")

    print(f"montando imagem sintetica em {imagem} (slack {args.slack}) ...",
          flush=True)
    gabarito, contagem = monta_imagem(args.base, args.por_classe, imagem,
                                      slack=args.slack)
    faltando = [c for c, n in contagem.items() if n < args.por_classe]
    if faltando:
        print(f"  aviso: classes com menos amostras que o pedido: {faltando}")
    print(f"  {len(gabarito)} arquivos, {os.path.getsize(imagem) / 1e6:.1f} MB")

    print("recuperando (sem rede neural, so estrutura) ...", flush=True)
    c = carver.Carver(imagem, saida, models=None, use_ml=False, verbose=False)
    stats = c.run()
    print(f"  {stats['arquivos']} arquivos em {stats['tempo_s']} s "
          f"({stats['candidatos']} candidatos)")

    recuperados = {}
    for nome in os.listdir(saida):
        p = os.path.join(saida, nome)
        with open(p, "rb") as fh:
            recuperados[sha(fh.read())] = nome

    exatos = {c_: 0 for c_ in formats.CLASSES}
    perdidos = {c_: [] for c_ in formats.CLASSES}
    for h, (cls, nome, tam) in gabarito.items():
        if h in recuperados:
            exatos[cls] += 1
        else:
            perdidos[cls].append((nome, tam))

    print("\nclasse      esperados  exatos  extensao correta")
    print("-" * 52)
    ok_ext = {c_: 0 for c_ in formats.CLASSES}
    for h, nome in recuperados.items():
        if h in gabarito:
            cls = gabarito[h][0]
            ext = os.path.splitext(nome)[1].lstrip(".")
            if ext in (formats.EXT[cls], formats.EXT_OOXML.get(cls, "")):
                ok_ext[cls] += 1

    total_esp = total_ok = 0
    for cls in formats.CLASSES:
        esp = contagem.get(cls, 0)
        total_esp += esp
        total_ok += exatos[cls]
        marca = "" if exatos[cls] == esp else "   <<<"
        print(f"{cls:<11} {esp:>9}  {exatos[cls]:>6}  {ok_ext[cls]:>15}{marca}")
    print("-" * 52)
    taxa = 100.0 * total_ok / total_esp if total_esp else 0.0
    print(f"{'TOTAL':<11} {total_esp:>9}  {total_ok:>6}   ({taxa:.1f}% exatos)")

    falsos = len(recuperados) - total_ok
    print(f"\narquivos gravados que nao batem com nenhum original: {falsos}")

    for cls, lst in perdidos.items():
        if lst:
            print(f"  perdidos em {cls}: " +
                  ", ".join(f"{n[:12]}({t}B)" for n, t in lst[:4]))

    if args.manter:
        print(f"\npasta mantida: {tmp}")
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if total_ok == total_esp else 1


if __name__ == "__main__":
    sys.exit(main())

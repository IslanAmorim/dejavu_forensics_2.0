"""
Experimento das contribuicoes do doutorado.

Monta uma imagem pericial sintetica com tres populacoes de arquivos e mede
quanto cada estrategia recupera de cada uma:

  INTACTOS     -- arquivo normal, contiguo, com cabecalho. Todo carver por
                  assinatura recupera. E o controle.
  SEM CABECALHO-- o primeiro cluster foi sobrescrito com ruido, como
                  acontece quando outro arquivo reaproveita aquele cluster.
                  O arquivo continua inteiro no disco, mas nao ha numero
                  magico. Foremost, Scalpel, PhotoRec, DECA e o Dejavu 1.0
                  recuperam ZERO desses -- por construcao, nao por falha.
  FRAGMENTADOS -- o arquivo foi partido em dois pedacos por outro arquivo
                  gravado no meio, que e como a fragmentacao ocorre de
                  verdade num sistema de arquivos. O DECA e o Dejavu 1.0
                  assumem contiguidade e descartam o candidato.

    python testes/teste_resgate.py --por-classe 4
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

from dejavu_forensics import carver, formats, resgate, train        # noqa: E402

# Base de 16 mil: pasta ao lado do programa, ou DEJAVU_BASE.
BASE_PADRAO = os.environ.get("DEJAVU_BASE", os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..",
    "Files_16000-003", "16MIl"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELOS = os.path.join(RAIZ, "modelos")
CLUSTER = 4096

# Classes com fim estrutural: so nelas a remontagem pode ser VERIFICADA,
# porque o proprio formato declara o tamanho.
CLASSES_ESTRUTURAIS = ("JPEG", "PNG", "TIFF", "PUB", "MSG", "XLS",
                       "DOC", "ODT", "ODS", "ODP", "PPT", "ONE", "JEX")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escolher(base: str, por_classe: int, rng):
    """Pega `por_classe` arquivos de cada classe estrutural."""
    nomes = sorted(os.listdir(base))
    rng.shuffle(nomes)
    saida: dict[str, list] = {c: [] for c in CLASSES_ESTRUTURAIS}
    for nome in nomes:
        if all(len(v) >= por_classe * 3 for v in saida.values()):
            break
        caminho = os.path.join(base, nome)
        if not os.path.isfile(caminho):
            continue
        try:
            with open(caminho, "rb") as fh:
                dados = fh.read(16 << 20)
        except OSError:
            continue
        if len(dados) < 6 * CLUSTER:      # precisa caber cabeca e cauda
            continue
        rot = formats.deep_label(dados)
        if not rot or rot[0] not in saida:
            continue
        if len(saida[rot[0]]) < por_classe * 3:
            saida[rot[0]].append((nome, dados))
    return saida


def monta(base: str, por_classe: int, destino: str, seed: int = 11):
    """Grava a imagem e devolve o gabarito das tres populacoes."""
    rng = random.Random(seed)
    escolhidos = escolher(base, por_classe, rng)

    intactos, sem_cab, fragment = [], [], []
    for cls, itens in escolhidos.items():
        n = len(itens) // 3
        intactos += [(cls, *x) for x in itens[:n]]
        sem_cab += [(cls, *x) for x in itens[n:2 * n]]
        fragment += [(cls, *x) for x in itens[2 * n:3 * n]]

    def ruido(n):
        return bytes(rng.randrange(256) for _ in range(n))

    gab = {"intacto": {}, "sem_cabecalho": {}, "fragmentado": {}}
    regioes = []          # posicao real de cada arquivo, em clusters

    with open(destino, "wb") as img:
        def escreve(b: bytes):
            img.write(b)

        def cluster_atual() -> int:
            return img.tell() // CLUSTER

        escreve(ruido(CLUSTER * 4))

        for cls, nome, dados in intactos:
            ini = cluster_atual()
            gab["intacto"][sha(dados)] = (cls, nome, len(dados))
            escreve(dados)
            escreve(ruido((-len(dados)) % CLUSTER))
            regioes.append({"pop": "intacto", "classe": cls, "arquivo": nome,
                            "ini": ini, "fim": cluster_atual(),
                            "bytes": len(dados)})

        # Cabecalho destruido: o primeiro cluster vira ruido. O resto do
        # arquivo continua intacto no disco.
        for cls, nome, dados in sem_cab:
            corpo = dados[CLUSTER:]
            escreve(ruido(CLUSTER))
            ini = cluster_atual()
            gab["sem_cabecalho"][sha(corpo)] = (cls, nome, len(corpo))
            escreve(corpo)
            escreve(ruido((-len(dados)) % CLUSTER))
            regioes.append({"pop": "sem_cabecalho", "classe": cls,
                            "arquivo": nome, "ini": ini,
                            "fim": cluster_atual(), "bytes": len(corpo)})

        # Fragmentado: um intruso e gravado no meio do arquivo, que e como
        # a fragmentacao acontece de fato.
        intrusos = [d for _c, _n, d in intactos] or [b"\x00" * CLUSTER]
        for k, (cls, nome, dados) in enumerate(fragment):
            ini = cluster_atual()
            gab["fragmentado"][sha(dados)] = (cls, nome, len(dados))
            corte = CLUSTER * rng.randint(1, max(1, len(dados) // CLUSTER - 1))
            intruso = intrusos[k % len(intrusos)]
            escreve(dados[:corte])
            escreve(intruso)                         # o que causa a quebra
            escreve(ruido((-len(intruso)) % CLUSTER))
            escreve(dados[corte:])
            escreve(ruido((-len(dados)) % CLUSTER))
            regioes.append({"pop": "fragmentado", "classe": cls,
                            "arquivo": nome, "ini": ini,
                            "fim": cluster_atual(), "bytes": len(dados)})
    return gab, regioes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE_PADRAO)
    ap.add_argument("--por-classe", type=int, default=4)
    ap.add_argument("--fex", default="ext")
    ap.add_argument("--modelo", default="mlp")
    ap.add_argument("--limiar", type=float, default=0.60)
    ap.add_argument("--manter", action="store_true")
    args = ap.parse_args()
    if not os.path.isdir(args.base):
        sys.exit("este teste usa a base de 16 mil arquivos, que nao acompanha o "
                 "programa: --base <pasta> ou DEJAVU_BASE")

    tmp = tempfile.mkdtemp(prefix="df16_resgate_")
    imagem = os.path.join(tmp, "cenario.img")
    saida = os.path.join(tmp, "recuperados")

    print("montando cenario com tres populacoes ...", flush=True)
    gab, regioes = monta(args.base, args.por_classe, imagem)
    for k, v in gab.items():
        print(f"   {k:<14} {len(v)} arquivos")
    print(f"   imagem: {os.path.getsize(imagem) / 1e6:.1f} MB")

    modelos = train.load_models(MODELOS, args.fex, args.modelo)
    if not modelos.get("body"):
        print("\nERRO: rede de corpo nao treinada. Rode antes:")
        print("   python -m dejavu_forensics treinar --fex ext --modelo mlp")
        return 2

    c = carver.Carver(imagem, saida, models=modelos, mode=args.fex,
                      use_ml=True, verbose=False)
    st = c.run()
    print(f"\ncarving normal: {st['arquivos']} arquivos em {st['tempo_s']} s, "
          f"{len(c.fragmentados)} candidatos a fragmentado")

    achados = {}

    def registrar(fase):
        for nome in os.listdir(saida):
            p = os.path.join(saida, nome)
            if not os.path.isfile(p):
                continue
            with open(p, "rb") as fh:
                h = sha(fh.read())
            achados.setdefault(h, (fase, nome))

    registrar("carving")
    depois_carving = dict(achados)

    print("\nremontando fragmentados ...", flush=True)
    r_frag = resgate.remontar_fragmentados(c, verbose=False)
    print(f"   {r_frag['remontados']} remontados de "
          f"{r_frag['tentados']} candidatos")
    registrar("remontagem")

    print("resgatando sem cabecalho ...", flush=True)
    r_sem = resgate.sem_cabecalho(c, limiar=args.limiar, verbose=False)
    print(f"   {r_sem.get('resgatados', 0)} resgatados de "
          f"{r_sem.get('clusters_examinados', 0)} clusters livres")
    registrar("resgate")

    print(f"\n=== recuperacao byte a byte (SHA-256) ===")
    print(f"{'populacao':<16} {'total':>6} {'carving':>9} {'+remont':>9} "
          f"{'+resgate':>9}")
    print("-" * 54)
    for pop in ("intacto", "fragmentado", "sem_cabecalho"):
        tot = len(gab[pop])
        so_carving = sum(1 for h in gab[pop] if h in depois_carving)
        total_final = sum(1 for h in gab[pop] if h in achados)
        pela_remont = sum(1 for h in gab[pop]
                          if achados.get(h, ("", ""))[0] == "remontagem")
        pelo_resg = sum(1 for h in gab[pop]
                        if achados.get(h, ("", ""))[0] == "resgate")
        print(f"{pop:<16} {tot:>6} {so_carving:>9} {pela_remont:>9} "
              f"{pelo_resg:>9}   -> {total_final}/{tot}")
    print("-" * 54)
    print("carving  = o que qualquer ferramenta por assinatura alcanca")
    print("+remont  = ganho da remontagem de fragmentos (contribuicao 2)")
    print("+resgate = ganho da rede de corpo sem cabecalho (contribuicao 1)")

    # --- medicao posicional do resgate sem cabecalho -----------------------
    # Exigir hash exato de um arquivo sem cabecalho E sem rodape e exigir o
    # impossivel: nada no conteudo marca onde ele termina. A pergunta que
    # cabe fazer e outra -- o trecho foi LOCALIZADO e a classe esta certa?
    resgatados = []
    for nome in os.listdir(saida):
        if "_sem_cabecalho." not in nome:
            continue
        caminho = os.path.join(saida, nome)
        ini = int(nome.split("_", 1)[0])
        n_cl = (os.path.getsize(caminho) + CLUSTER - 1) // CLUSTER
        ext = os.path.splitext(nome)[1].lstrip(".")
        classe = next((c for c, e in formats.EXT.items() if e == ext), "?")
        resgatados.append((ini, ini + n_cl, classe))

    alvos = [r for r in regioes if r["pop"] == "sem_cabecalho"]
    localizados = classe_ok = 0
    cobertos = 0
    for r in alvos:
        total_cl = r["fim"] - r["ini"]
        melhor = 0
        melhor_classe = None
        for a, b, cls in resgatados:
            sobre = max(0, min(b, r["fim"]) - max(a, r["ini"]))
            if sobre > melhor:
                melhor, melhor_classe = sobre, cls
        if melhor > 0:
            localizados += 1
            cobertos += melhor / max(total_cl, 1)
            if melhor_classe == r["classe"]:
                classe_ok += 1

    n = len(alvos) or 1
    print(f"\n=== sem cabecalho: medicao posicional ===")
    print(f"arquivos com o cabecalho destruido ..... {len(alvos)}")
    print(f"trechos gravados pelo resgate .......... {len(resgatados)}")
    print(f"localizados no disco ................... {localizados} "
          f"({100 * localizados / n:.1f}%)")
    print(f"com a classe correta ................... {classe_ok} "
          f"({100 * classe_ok / n:.1f}%)")
    print(f"cobertura media dos clusters do arquivo  "
          f"{100 * cobertos / n:.1f}%")
    print("\nNenhuma ferramenta por assinatura localiza qualquer um destes:")
    print("o primeiro cluster foi sobrescrito e nao ha numero magico.")

    if args.manter:
        print(f"\npasta mantida: {tmp}")
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

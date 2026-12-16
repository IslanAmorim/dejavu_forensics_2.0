"""
Treinamento em lote das extensoes do catalogo (catalogo.py).

Para cada formato candidato com exemplos em extensoes_novas/<ext>/:
  1. so entram exemplos que a propria estrutura confirma (deep_label);
  2. 2/3 aprendem, 1/3 so mede -- os mesmos arquivos de teste servem para a
     recuperacao (imagem dd + SHA-256) e para a rede;
  3. as candidatas sao treinadas JUNTAS, numa rede unica com as 16 classes
     iniciais (cabecalho, rodape e corpo), como o software vai usa-las;
  4. cada classe e medida CLASSE x CONTRA-CLASSE com SVM e MLP, o protocolo
     do mestrado (classe_contraclasse.py), nos mesmos arquivos de teste;
  5. APROVACAO (regra do autor): recuperacao >= 80% E F1 >= 80% da MLP
     classe x contra-classe no cabecalho e no rodape. O SVM e a rede unica
     (todas as classes ao mesmo tempo, mais o NEG) saem no relatorio;
  6. so as aprovadas entram no software: redes finais em
     modelos/com_extensoes, atributos em dados/atributos_extensoes.npz,
     definicoes em extensoes.json. Relatorio em relatorios_extensoes/.
"""

from __future__ import annotations

import os
import random
import shutil
import time

import numpy as np

from . import catalogo, extensoes, formats
from . import classe_contraclasse as cc

LIMIAR = extensoes.LIMIAR
N_JOBS = int(os.environ.get("DEJAVU_JOBS", "-1"))
NOMES_REDE = {"header": "cabecalho", "footer": "rodape", "body": "corpo"}


def _exemplos(nome, log):
    ext = catalogo.FORMATOS[nome][0]
    pasta = os.path.join(extensoes.PASTA_EXEMPLOS, ext)
    if not os.path.isdir(pasta):
        return None, 0
    lidos = extensoes._ler_exemplos(pasta)
    ok = [d for _, d in lidos if (formats.deep_label(d) or (None,))[0] == nome]
    return ok, len(lidos)


def treinar(nomes=None, log=print) -> dict:
    from sklearn.metrics import accuracy_score, f1_score, recall_score

    from . import train
    t0 = time.time()
    nomes = list(nomes or catalogo.NOMES)
    for n in nomes:                              # todas antes de validar
        catalogo.ativar(n)

    # Uma extensao por vez: le, testa a estrutura, tira os atributos e libera
    # os arquivos (34 x 1000 arquivos nao cabem juntos na memoria).
    log(f"[1-3/6] exemplos, recuperacao pela estrutura (imagem dd + SHA-256)"
        f" e atributos, extensao por extensao...")
    dados, lidos, estrutura, atrib = {}, {}, {}, {}
    for n in nomes:
        ok, total = _exemplos(n, log)
        if ok is None:
            log(f"      {n:<7} sem pasta extensoes_novas/{catalogo.FORMATOS[n][0]}")
            continue
        lidos[n] = total
        if len(ok) < extensoes.MINIMO:
            log(f"      {n:<7} {len(ok)}/{total} confirmados pela estrutura: poucos")
            continue
        random.Random(1).shuffle(ok)
        c = len(ok) * 2 // 3
        tr, te = ok[:c], ok[c:]
        k = extensoes.autoteste(n, te)
        estrutura[n] = k / len(te)
        atrib[n] = (extensoes._clusters(tr), extensoes._clusters(te))
        dados[n] = (len(tr), len(te))
        log(f"      {n:<7} {len(ok)}/{total} confirmados | {c} aprendem, "
            f"{len(te)} medem | recuperados {k}/{len(te)} "
            f"({estrutura[n] * 100:.1f}%)")
        del ok, tr, te

    log(f"[4/6] treinando a rede unica: 16 classes + {len(dados)} novas...")
    base = extensoes._base_atributos()
    rng = np.random.default_rng(1)
    tr, te = {}, {}
    for key in ("head", "foot", "body"):
        idx = rng.permutation(len(base["X_" + key]))
        c = int(len(idx) * 0.8)
        for k in ("X_", "y_"):
            tr[k + key] = base[k + key][idx[:c]]
            te[k + key] = base[k + key][idx[c:]]
    alvo = float(np.median(np.bincount(tr["y_head"].astype(np.int64))[1:17]))
    extras_tr, extras_te = [], []
    for n, ((Htr, Ftr, Btr), (Hte, Fte, Bte)) in atrib.items():
        rep = max(1, int(round(alvo / max(len(Htr), 1))))
        extras_tr.append((formats.LABEL[n], Htr, Ftr, Btr, rep))
        extras_te.append((formats.LABEL[n], Hte, Fte, Bte, 1))
    outras = extensoes._outras_aprovadas(tuple(dados))
    for o, H, F, B in outras:
        extras_tr.append((formats.LABEL[o], H, F, B, 1))
    tr = extensoes._juntar(tr, extras_tr)
    te = extensoes._juntar(te, extras_te)
    novos = {formats.LABEL[n] for n in dados}
    rede = {n: {} for n in dados}
    acc16 = {}
    for part in train.PARTS:
        t = time.time()
        Xtr, ytr = extensoes._xy(tr, part, seed=1)
        Xte, yte = extensoes._xy(te, part, seed=2)
        est = train._estimator("mlp", 1).fit(Xtr, ytr)
        p = est.predict(Xte)
        antigas = ~np.isin(yte, list(novos))
        acc16[part] = float(accuracy_score(yte[antigas], p[antigas]))
        for n in dados:
            r = formats.LABEL[n]
            rede[n][part] = {
                "f1": float(f1_score(yte, p, labels=[r], average=None,
                                     zero_division=0)[0]),
                "acerto": float(recall_score(yte, p, labels=[r], average=None,
                                             zero_division=0)[0]),
                "amostras_teste": int((yte == r).sum())}
        log(f"      rede de {NOMES_REDE[part]:<9} pronta em {time.time() - t:.0f} s"
            f"  (16 classes iniciais: {acc16[part] * 100:.1f}%)")

    log(f"[5/6] classe x contra-classe (SVM e MLP) e aprovacao (recuperacao e "
        f"MLP >= {LIMIAR * 100:.0f}%):")
    div = cc.separar(cc.carregar_base(excluir=tuple(dados)))
    for n, (a, b) in atrib.items():
        div[n] = {"tr": {"header": a[0], "footer": a[1]},
                  "te": {"header": b[0], "footer": b[1]}}
    cxc = cc.treinar_banco(div=div, gravar_em_disco=False, log=log,
                           n_jobs=N_JOBS)
    modelos_cxc = cxc.pop("_resultados")
    aprovadas, decisao = [], {}
    for n in dados:
        r = rede[n]
        motivos = []
        if estrutura[n] < LIMIAR:
            motivos.append(f"recuperacao {estrutura[n] * 100:.0f}%")
        for p in cc.POSICOES:
            if cxc[n, p]["mlp"]["f1"] < LIMIAR:
                motivos.append(f"MLP {NOMES_REDE[p]} "
                               f"{cxc[n, p]['mlp']['f1'] * 100:.0f}%")
        decisao[n] = motivos
        if not motivos:
            aprovadas.append(n)
        log(f"      {n:<7} {'APROVADA ' if not motivos else 'REPROVADA'}  "
            f"recup {estrutura[n] * 100:5.1f}%  MLP cab "
            f"{cxc[n, 'header']['mlp']['f1'] * 100:5.1f}% rod "
            f"{cxc[n, 'footer']['mlp']['f1'] * 100:5.1f}%  SVM cab "
            f"{cxc[n, 'header']['svm']['f1'] * 100:5.1f}% rod "
            f"{cxc[n, 'footer']['svm']['f1'] * 100:5.1f}%  rede unica cab "
            f"{r['header']['f1'] * 100:5.1f}% rod {r['footer']['f1'] * 100:5.1f}%"
            + (f"   <- {', '.join(motivos)}" if motivos else ""))

    if aprovadas:
        log(f"[6/6] redes finais com {len(aprovadas)} extensoes aprovadas "
            f"(todos os exemplos)...")
        _finais(aprovadas, atrib, base, log)
        cc.gravar([m for m in modelos_cxc
                   if m["classe"] not in dados or m["classe"] in aprovadas])
        defs = extensoes.carregar()
        for n in aprovadas:
            _, n_te = dados[n]
            defs[n] = {"catalogo": True, "extensao": catalogo.FORMATOS[n][0],
                       "rotulo": formats.LABEL[n],
                       "autoteste": {"exemplos": n_te,
                                     "identicos": int(round(estrutura[n] * n_te)),
                                     "separados": True},
                       "rede": {p: {k: round(v, 4) if isinstance(v, float) else v
                                    for k, v in x.items()}
                                for p, x in rede[n].items()},
                       "cxc": {p: cxc[n, p] for p in cc.POSICOES},
                       "criada": time.strftime("%Y-%m-%d %H:%M")}
        extensoes._gravar(defs)
    else:
        log("[6/6] nenhuma aprovada; o software continua como estava")

    res = {"nomes": nomes, "lidos": lidos,
           "exemplos": dict(dados),
           "estrutura": estrutura, "rede": rede, "acc16": acc16, "cxc": cxc,
           "todas": list(div),
           "aprovadas": aprovadas, "decisao": decisao,
           "tempo_min": round((time.time() - t0) / 60, 1)}
    res["relatorio"] = relatorio(res)
    log(f"      relatorio: {res['relatorio']}")
    return res


def _finais(aprovadas, atrib, base, log):
    """Redes finais: 16 classes + aprovadas (todos os exemplos) + as
    extensoes ja aprovadas antes. Grava redes e o banco de atributos."""
    import joblib

    from . import train
    banco = extensoes.carregar_banco_ext()
    extras = []
    for n in aprovadas:
        (Ht, Ft, Bt), (He, Fe, Be) = atrib[n]
        H, F, B = (np.concatenate([Ht, He]), np.concatenate([Ft, Fe]),
                   np.concatenate([Bt, Be]))
        banco[n] = (H, F, B[:2 * len(H)])
        extras.append((formats.LABEL[n], H, F, B, 1))
    for o, H, F, B in extensoes._outras_aprovadas(tuple(aprovadas)):
        extras.append((formats.LABEL[o], H, F, B, 1))
    data = extensoes._juntar(base, extras)
    novo = extensoes.MODELOS_EXT + ".novo"
    shutil.rmtree(novo, ignore_errors=True)
    os.makedirs(novo)
    nomes_ext = sorted(set(aprovadas) | {e[0] for e in
                                         extensoes._outras_aprovadas(tuple(aprovadas))})
    for part in train.PARTS:
        t = time.time()
        X, y = extensoes._xy(data, part, seed=1)
        est = train._estimator("mlp", 1).fit(X, y)
        joblib.dump({"estimator": est, "mode": "ext", "part": part,
                     "kind": "mlp", "classes": est.classes_.tolist(),
                     "extensoes": nomes_ext},
                    os.path.join(novo, f"{part}_ext_mlp.joblib"))
        log(f"      rede de {NOMES_REDE[part]} gravada ({time.time() - t:.0f} s)")
    shutil.rmtree(extensoes.MODELOS_EXT, ignore_errors=True)
    os.replace(novo, extensoes.MODELOS_EXT)
    # redes refeitas: a copia guardada para o remover deixou de valer
    shutil.rmtree(extensoes.MODELOS_EXT_ORIGINAL, ignore_errors=True)
    extensoes.gravar_banco_ext(banco)


def relatorio(r: dict) -> str:
    import platform

    import sklearn
    os.makedirs(extensoes.PASTA_RELATORIOS, exist_ok=True)
    pct = lambda v: f"{v * 100:5.1f}%"
    L = []
    w = L.append
    w("=" * 92)
    w("  DEJAVU FORENSICS 2.0 - TREINAMENTO DO CATALOGO DE EXTENSOES")
    w(f"  Desenvolvido por {extensoes.AUTOR}")
    w("=" * 92)
    w(f"Data: {time.strftime('%d/%m/%Y %H:%M')}   tempo: {r['tempo_min']} min   "
      f"Python {platform.python_version()} ({platform.system()}), "
      f"scikit-learn {sklearn.__version__}")
    w(f"Regra de aprovacao: recuperacao >= {LIMIAR * 100:.0f}% E F1 da MLP classe x "
      f"contra-classe >= {LIMIAR * 100:.0f}%")
    w("no cabecalho e no rodape.")
    w("Medidas em 1/3 dos exemplos de cada extensao, que NAO entrou no treino.")
    w("Classe x contra-classe: protocolo do mestrado, balanceado, SVM (histograma,")
    w("linear ou polinomial grau 3) e MLP (256-128, 266 atributos); rodape com a")
    w("sobra do cluster como no disco. Rede unica: uma MLP com todas as classes e o")
    w("NEG ao mesmo tempo -- pergunta mais dificil, sai aqui so como informacao.")
    w("")
    w(f"{'classe':<8}{'exemplos':>9}{'recup.':>8} |{'MLP cab':>8}{'MLP rod':>8} |"
      f"{'SVM cab':>8}{'SVM rod':>8} |{'unica c':>8}{'unica r':>8}   decisao")
    w("-" * 92)
    for n in r["nomes"]:
        if n not in r["rede"]:
            w(f"{n:<8}{r['lidos'].get(n, 0):>10}   sem exemplos validos suficientes")
            continue
        a, b = r["exemplos"][n]
        x = r["rede"][n]
        dec = "APROVADA" if not r["decisao"][n] else \
            "REPROVADA (" + ", ".join(r["decisao"][n]) + ")"
        c = lambda p, q: pct(r["cxc"][n, p][q]["f1"])
        w(f"{n:<8}{a + b:>9}{pct(r['estrutura'][n]):>8} |{c('header', 'mlp'):>8}"
          f"{c('footer', 'mlp'):>8} |{c('header', 'svm'):>8}{c('footer', 'svm'):>8} |"
          f"{pct(x['header']['f1']):>8}{pct(x['footer']['f1']):>8}   {dec}")
    w("-" * 92)
    w("Classes que o software ja tinha, medidas do mesmo jeito:")
    for n in r["todas"]:
        if n in r["rede"]:
            continue
        c = lambda p, q: pct(r["cxc"][n, p][q]["f1"])
        w(f"{n:<8}{'':>17} |{c('header', 'mlp'):>8}{c('footer', 'mlp'):>8} |"
          f"{c('header', 'svm'):>8}{c('footer', 'svm'):>8} |")
    w("-" * 92)
    w(f"Aprovadas: {len(r['aprovadas'])} de {len(r['rede'])}  ->  o software passa a "
      f"reconhecer {16 + len(r['aprovadas'])} extensoes.")
    w(f"16 classes iniciais na mesma rede (acuracia): cabecalho "
      f"{r['acc16']['header'] * 100:.1f}% | rodape {r['acc16']['footer'] * 100:.1f}% | "
      f"corpo {r['acc16']['body'] * 100:.1f}%")
    w("")
    w("Os exemplos sao arquivos GERADOS para o teste (ffmpeg, ImageMagick,")
    w("LibreOffice, mingw-w64, rar, 7z, xorriso e Python), sem dado pessoal.")
    w("Os modelos das 16 classes iniciais (pasta modelos/) nao sao alterados;")
    w("as redes com as extensoes ficam em modelos/com_extensoes.")
    w("")
    w(f"Dejavu Forensics 2.0 - desenvolvido por {extensoes.AUTOR}")
    caminho = os.path.join(extensoes.PASTA_RELATORIOS,
                           f"catalogo_{time.strftime('%Y%m%d_%H%M')}.txt")
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return caminho

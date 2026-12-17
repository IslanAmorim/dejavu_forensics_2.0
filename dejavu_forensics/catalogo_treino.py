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
from .idioma import _, N_

LIMIAR = extensoes.LIMIAR
N_JOBS = int(os.environ.get("DEJAVU_JOBS", "-1"))
NOMES_REDE = {"header": N_("cabecalho"), "footer": N_("rodape"),
              "body": N_("corpo")}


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
    log(_("[1-3/6] exemplos, recuperacao pela estrutura (imagem dd + SHA-256) "
          "e atributos, extensao por extensao..."))
    dados, lidos, estrutura, atrib = {}, {}, {}, {}
    for n in nomes:
        ok, total = _exemplos(n, log)
        if ok is None:
            log(_("      {n:<7} sem pasta extensoes_novas/{formatos}",
                  n=n, formatos=catalogo.FORMATOS[n][0]))
            continue
        lidos[n] = total
        if len(ok) < extensoes.MINIMO:
            log(_("      {n:<7} {ok}/{total} confirmados pela estrutura: "
                  "poucos", n=n, ok=len(ok), total=total))
            continue
        random.Random(1).shuffle(ok)
        c = len(ok) * 2 // 3
        tr, te = ok[:c], ok[c:]
        k = extensoes.autoteste(n, te)
        estrutura[n] = k / len(te)
        atrib[n] = (extensoes._clusters(tr), extensoes._clusters(te))
        dados[n] = (len(tr), len(te))
        log(_("      {n:<7} {ok}/{total} confirmados | {c} aprendem, {te} "
              "medem | recuperados {k}/{te} ({estrutura:.1f}%)",
              n=n,
              ok=len(ok),
              total=total,
              c=c,
              te=len(te),
              k=k,
              estrutura=estrutura[n] * 100))
        del ok, tr, te

    log(_("[4/6] treinando a rede unica: 16 classes + {dados} novas...",
          dados=len(dados)))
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
        log(_("      rede de {nomes_rede:<9} pronta em {t:.0f} s  (16 classes "
              "iniciais: {acc16:.1f}%)",
              nomes_rede=_(NOMES_REDE[part]),
              t=time.time() - t,
              acc16=acc16[part] * 100))

    log(_("[5/6] classe x contra-classe (SVM e MLP) e aprovacao (recuperacao "
          "e MLP >= {limiar:.0f}%):", limiar=LIMIAR * 100))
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
            motivos.append(_("recuperacao {p:.0f}%", p=estrutura[n] * 100))
        for p in cc.POSICOES:
            if cxc[n, p]["mlp"]["f1"] < LIMIAR:
                motivos.append(f"MLP {_(NOMES_REDE[p])} "
                               f"{cxc[n, p]['mlp']['f1'] * 100:.0f}%")
        decisao[n] = motivos
        if not motivos:
            aprovadas.append(n)
        log(_("      {n:<7} {motivos}  recup {estrutura:5.1f}%  MLP cab "
              "{f1:5.1f}% rod {f12:5.1f}%  SVM cab {f13:5.1f}% rod "
              "{f14:5.1f}%  rede unica cab {f15:5.1f}% rod {f16:5.1f}%",
              n=n,
              motivos=_('APROVADA ') if not motivos else _('REPROVADA'),
              estrutura=estrutura[n] * 100,
              f1=cxc[n, 'header']['mlp']['f1'] * 100,
              f12=cxc[n, 'footer']['mlp']['f1'] * 100,
              f13=cxc[n, 'header']['svm']['f1'] * 100,
              f14=cxc[n, 'footer']['svm']['f1'] * 100,
              f15=r['header']['f1'] * 100,
              f16=r['footer']['f1'] * 100)
            + (f"   <- {', '.join(motivos)}" if motivos else ""))

    if aprovadas:
        log(_("[6/6] redes finais com {aprovadas} extensoes aprovadas (todos "
              "os exemplos)...", aprovadas=len(aprovadas)))
        _finais(aprovadas, atrib, base, log)
        cc.gravar([m for m in modelos_cxc
                   if m["classe"] not in dados or m["classe"] in aprovadas])
        defs = extensoes.carregar()
        for n in aprovadas:
            __, n_te = dados[n]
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
        log(_("[6/6] nenhuma aprovada; o software continua como estava"))

    res = {"nomes": nomes, "lidos": lidos,
           "exemplos": dict(dados),
           "estrutura": estrutura, "rede": rede, "acc16": acc16, "cxc": cxc,
           "todas": list(div),
           "aprovadas": aprovadas, "decisao": decisao,
           "tempo_min": round((time.time() - t0) / 60, 1)}
    res["relatorio"] = relatorio(res)
    log(_("      relatorio: {relatorio}", relatorio=res['relatorio']))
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
        log(_("      rede de {nomes_rede} gravada ({t:.0f} s)",
              nomes_rede=_(NOMES_REDE[part]), t=time.time() - t))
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
    w(_("  DEJAVU FORENSICS 2.0 - TREINAMENTO DO CATALOGO DE EXTENSOES"))
    w(_("  Desenvolvido por {autor}", autor=extensoes.AUTOR))
    w("=" * 92)
    w(_("Data: {time}   tempo: {tempo_min} min   Python {platform} "
        "({platform2}), scikit-learn {version}",
        time=time.strftime('%d/%m/%Y %H:%M'),
        tempo_min=r['tempo_min'],
        platform=platform.python_version(),
        platform2=platform.system(),
        version=sklearn.__version__))
    w(_("Regra de aprovacao: recuperacao >= {limiar:.0f}% E F1 da MLP classe "
        "x contra-classe >= {limiar:.0f}%", limiar=LIMIAR * 100))
    w(_("no cabecalho e no rodape."))
    w(_("Medidas em 1/3 dos exemplos de cada extensao, que NAO entrou no treino."))
    w(_("Classe x contra-classe: protocolo do mestrado, balanceado, SVM (histograma,"))
    w(_("linear ou polinomial grau 3) e MLP (256-128, 266 atributos); rodape com a"))
    w(_("sobra do cluster como no disco. Rede unica: uma MLP com todas as classes e o"))
    w(_("NEG ao mesmo tempo -- pergunta mais dificil, sai aqui so como informacao."))
    w("")
    w(f"{'classe':<8}{'exemplos':>9}{'recup.':>8} |{'MLP cab':>8}{'MLP rod':>8} |"
      f"{'SVM cab':>8}{'SVM rod':>8} |{'unica c':>8}{'unica r':>8}   decisao")
    w("-" * 92)
    for n in r["nomes"]:
        if n not in r["rede"]:
            w(_("{n:<8}{lidos:>10}   sem exemplos validos suficientes",
                n=n, lidos=r['lidos'].get(n, 0)))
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
    w(_("Classes que o software ja tinha, medidas do mesmo jeito:"))
    for n in r["todas"]:
        if n in r["rede"]:
            continue
        c = lambda p, q: pct(r["cxc"][n, p][q]["f1"])
        w(f"{n:<8}{'':>17} |{c('header', 'mlp'):>8}{c('footer', 'mlp'):>8} |"
          f"{c('header', 'svm'):>8}{c('footer', 'svm'):>8} |")
    w("-" * 92)
    w(_("Aprovadas: {aprovadas} de {rede}  ->  o software passa a reconhecer "
        "{aprovadas2} extensoes.",
        aprovadas=len(r['aprovadas']),
        rede=len(r['rede']),
        aprovadas2=16 + len(r['aprovadas'])))
    w(_("16 classes iniciais na mesma rede (acuracia): cabecalho "
        "{header:.1f}% | rodape {footer:.1f}% | corpo {body:.1f}%",
        header=r['acc16']['header'] * 100,
        footer=r['acc16']['footer'] * 100,
        body=r['acc16']['body'] * 100))
    w("")
    w(_("Os exemplos sao arquivos GERADOS para o teste (ffmpeg, ImageMagick,"))
    w(_("LibreOffice, mingw-w64, rar, 7z, xorriso e Python), sem dado pessoal."))
    w(_("Os modelos das 16 classes iniciais (pasta modelos/) nao sao alterados;"))
    w(_("as redes com as extensoes ficam em modelos/com_extensoes."))
    w("")
    w(_("Dejavu Forensics 2.0 - desenvolvido por {autor}",
        autor=extensoes.AUTOR))
    caminho = os.path.join(extensoes.PASTA_RELATORIOS,
                           f"catalogo_{time.strftime('%Y%m%d_%H%M')}.txt")
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    return caminho

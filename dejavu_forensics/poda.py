"""
Poda dos neuronios de entrada guiada pelo orcamento de erro.

## A pergunta

A literatura poda as entradas de um classificador de fragmentos para
preservar a acuracia POR CLUSTER (ex.: Masoumi et al., 2021, SFS/SFFS sobre o
histograma de bytes). Mas o carver nao consulta a rede de rodape uma vez: ele
pergunta "este cluster e o ultimo?" em CADA cluster do arquivo. Pelo
orcamento de erro (evidencia.py), um arquivo de N clusters so sai inteiro se a
rede nao vir fim em nenhum dos N-2 clusters do meio e vir fim no ultimo:

    sucesso(arquivo) = d_c * (1 - f_c) ^ (N - 2)

    d_c -- a rede reconhece o ultimo cluster de um arquivo da classe c
    f_c -- a rede ve fim num cluster do MEIO de um arquivo da classe c
           (falso fim: o arquivo e cortado antes da hora)

Um falso fim custa N-2 vezes mais num arquivo grande. A acuracia por cluster
trata todos os erros como iguais; a recuperacao do arquivo, nao. Por isso o
criterio da poda deveria ser o segundo, e nao o primeiro.

## O metodo

1. Podar o neuronio de entrada i de uma rede treinada = fixar a entrada i no
   valor medio (entrada padronizada = 0): todos os pesos que saem dele deixam
   de contar. Assim o estrago de cada poda e medido sem retreinar.
2. Poda gulosa para tras: a cada passo saem os 10% de entradas cujo corte
   menos piora o criterio. Dois criterios, mesma rede, mesmos dados:
       acuracia  -- acuracia por cluster (o que a literatura otimiza);
       orcamento -- log da recuperacao por arquivo, que pesa cada falso fim
                    pelo numero de vezes que a rede sera consultada.
3. Para cada k, a rede e retreinada so com as k entradas mais importantes e
   testada em arquivos que ela nunca viu. A validacao cruzada separa por
   ARQUIVO: clusters do mesmo arquivo nunca ficam dos dois lados.
4. Com a base original (--base), cada arquivo de teste e varrido cluster a
   cluster, como o carver faz, e a recuperacao MEDIDA e comparada com a
   PREVISTA pelo orcamento. Isso testa a hipotese de independencia.
"""

from __future__ import annotations

import csv
import json
import math
import os
import time

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline

from . import corpus, features, formats, train
from .idioma import _

CONF = 0.5                 # mesmo limiar do carver (_extent_sem_estrutura)
K_PADRAO = (4, 8, 16, 32, 64, 128)
CRITERIOS = ("acuracia", "orcamento")
ALEATORIO = "aleatorio"    # linha de base: a mesma poda, em ordem sorteada
COMPLETA = "completa"
PASSO = 0.10               # fracao das entradas que sai a cada passo da poda
CL = corpus.CLUSTER

NOMES_EXT = [f"byte_{i:02X}" for i in range(256)] + [
    "entropia", "media", "desvio", "imprimivel", "nulos", "altos",
    "unicos", "delta", "corrida_zeros", "cauda_zeros"]


class Mascara(BaseEstimator, TransformerMixin):
    """Mantem so as colunas `idx`.

    Fica dentro do Pipeline gravado: a rede podada recebe o vetor completo
    de atributos, entao o carver usa a rede podada sem saber da poda.
    """

    def __init__(self, idx=None):
        self.idx = idx

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return np.asarray(X)[:, self.idx]


def nomes_entradas(mode: str) -> list[str]:
    if mode == "ext":
        return list(NOMES_EXT)
    if mode == "histo":
        return NOMES_EXT[:256]
    return [f"pos_{i}" for i in range(features.LENGTH[mode])]


def estimador(idx, seed: int) -> Pipeline:
    """A mesma rede da tese (train._estimator), so com as entradas idx."""
    base = train._estimator("mlp", seed)
    return Pipeline([("mascara", Mascara([int(i) for i in idx]))] + base.steps)


def arquivos_do_npz(datadir: str):
    """Arquivo de origem de cada linha do clusters.npz.

    corpus.build grava os arquivos em ordem: um cabecalho e um rodape por
    arquivo e min(3, total-1) corpos quando total > 2. Refazendo essa conta
    a partir do rotulos.csv, cada cluster volta ao seu arquivo -- o que
    permite separar treino e teste por ARQUIVO.
    """
    with open(os.path.join(datadir, "rotulos.csv"), encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["classe"] != "DESCONHECIDO"]
    nomes = [r["arquivo"] for r in rows]
    tam = np.array([int(r["tamanho"]) for r in rows], dtype=np.int64)
    cls = np.array([formats.LABEL[r["classe"]] for r in rows], dtype=np.int16)
    total = tam // CL
    n_corpo = np.where(total > 2, np.minimum(corpus.BODY_PER_FILE, total - 1), 0)
    arq_corpo = np.repeat(np.arange(len(rows)), n_corpo)
    n_clusters = -(-tam // CL)
    return nomes, cls, n_clusters, arq_corpo


def _decisoes(est, X):
    P = est.predict_proba(X)
    i = P.argmax(axis=1)
    return est.classes_[i], P[np.arange(len(P)), i]


def _objetivo(criterio, pf, cf, yf, pb, cb, yb, cls_val, n_val):
    """Nota de uma rede (podada ou nao) nos arquivos de validacao."""
    if criterio == "acuracia":
        # Acuracia balanceada rodape x NEG, como em train.build_xy.
        return 0.5 * float(np.mean(pf == yf)) + \
            0.5 * float(np.mean(pb == formats.NEG_LABEL))
    L = len(formats.CLASSES) + 1
    det = np.bincount(yf[(pf == yf) & (cf >= CONF)], minlength=L)
    nf = np.bincount(yf, minlength=L)
    ff = np.bincount(yb[(pb == yb) & (cb >= CONF)], minlength=L)
    nb = np.bincount(yb, minlength=L)
    d = (det + 0.5) / (nf + 1.0)          # suavizado: log(0) nao existe
    f = (ff + 0.5) / (nb + 1.0)
    m = n_val >= 2
    c, n = cls_val[m], n_val[m]
    return float(np.mean(np.log(d[c]) + (n - 2) * np.log1p(-f[c])))


def ranking(est, Vf, yf, Vb, yb, cls_val, n_val, criterio, log=None):
    """Ordem das entradas, da mais importante para a menos importante."""
    media = est.named_steps["standardscaler"].mean_
    X = np.vstack([Vf, Vb]).astype(np.float32)
    nF = len(Vf)
    ativos = list(range(X.shape[1]))
    removidos: list[int] = []
    Xr = X.copy()

    def nota(i):
        Xm = Xr.copy()
        Xm[:, i] = media[i]
        p, c = _decisoes(est, Xm)
        return _objetivo(criterio, p[:nF], c[:nF], yf, p[nF:], c[nF:], yb,
                         cls_val, n_val)

    while len(ativos) > 1:
        m = max(1, int(len(ativos) * PASSO))
        notas = np.array([nota(i) for i in ativos])
        sai = [ativos[j] for j in np.argsort(-notas, kind="stable")[:m]]
        for i in sai:
            Xr[:, i] = media[i]
        removidos += sai
        fora = set(sai)
        ativos = [i for i in ativos if i not in fora]
        if log and len(ativos) in (128, 64, 32, 16, 8, 4):
            log(_("      {criterio}: restam {ativos} entradas",
                  criterio=criterio, ativos=len(ativos)))
    removidos += ativos
    return removidos[::-1]


class _Acum:
    """Contagens fora-da-amostra de uma configuracao (criterio, k)."""

    def __init__(self, L: int, F: int):
        self.det = np.zeros(L)
        self.nf = np.zeros(L)
        self.ff = np.zeros(L)
        self.nb = np.zeros(L)
        self.ff_tot = np.zeros(L)        # base: todos os clusters do meio
        self.nb_tot = np.zeros(L)
        self.acerto_rodape = 0.0
        self.n_rodape = 0.0
        self.acerto_neg = 0.0
        self.n_neg = 0.0
        self.ok = np.full(F, np.nan)     # base: arquivo delimitado inteiro?
        self.falso_fim = np.full(F, np.nan)
        self.fim = np.full(F, np.nan)


def _conjunto(Xf, Xb, cls, arq_corpo, arqs, seed):
    """Rodapes dos arquivos `arqs` + igual numero de corpos deles como NEG."""
    rng = np.random.default_rng(seed)
    corpo = np.flatnonzero(np.isin(arq_corpo, arqs))
    n_neg = min(len(corpo), len(arqs))
    neg = rng.choice(corpo, size=n_neg, replace=False)
    X = np.vstack([Xf[arqs], Xb[neg]])
    y = np.concatenate([cls[arqs],
                        np.full(n_neg, formats.NEG_LABEL, dtype=np.int16)])
    return X, y


def _avaliar_npz(est, Xf, Xb, yb, cls, arq_corpo, te, a: _Acum):
    L = len(a.det)
    corpo = np.isin(arq_corpo, te)
    yf, ybt = cls[te], yb[corpo]
    pf, cf = _decisoes(est, Xf[te])
    pb, cb = _decisoes(est, Xb[corpo])
    a.det += np.bincount(yf[(pf == yf) & (cf >= CONF)], minlength=L)
    a.nf += np.bincount(yf, minlength=L)
    a.ff += np.bincount(ybt[(pb == ybt) & (cb >= CONF)], minlength=L)
    a.nb += np.bincount(ybt, minlength=L)
    a.acerto_rodape += float(np.sum(pf == yf))
    a.n_rodape += len(yf)
    a.acerto_neg += float(np.sum(pb == formats.NEG_LABEL))
    a.n_neg += len(pb)


def _clusters_varridos(data: bytes):
    """Clusters 1..N-1 do arquivo: os do meio e o ultimo (com zeros no fim,
    como corpus._clusters_of). O primeiro e o cabecalho: o carver nao
    pergunta pelo fim nele."""
    n = len(data)
    N = -(-n // CL)
    if N < 2:
        return []
    out = [data[i * CL:(i + 1) * CL] for i in range(1, N - 1)]
    start = (n // CL) * CL
    if start >= n:
        start = max(n - CL, 0)
    out.append(data[start:start + CL].ljust(CL, b"\x00"))
    return out


def _varrer(base, nomes, cls, arqs, modelos, mode, acum, log, lote=60000):
    """Varre cada arquivo de teste cluster a cluster, como o carver."""
    pend_X, pend = [], []
    linhas = 0

    def descarrega():
        X = np.vstack(pend_X)
        cortes = np.cumsum([0] + [n for _, n in pend])
        for chave, est in modelos.items():
            pred, conf = _decisoes(est, X)
            hit_all = (conf >= CONF)
            a = acum[chave]
            for j, (arq, __) in enumerate(pend):
                c = int(cls[arq])
                s, e = cortes[j], cortes[j + 1]
                hit = (pred[s:e] == c) & hit_all[s:e]
                meio = hit[:-1]
                a.ff_tot[c] += meio.sum()
                a.nb_tot[c] += len(meio)
                a.falso_fim[arq] = float(meio.any())
                a.fim[arq] = float(hit[-1])
                a.ok[arq] = float(hit[-1] and not meio.any())
        pend_X.clear()
        pend.clear()

    for feito, arq in enumerate(arqs, 1):
        try:
            with open(os.path.join(base, nomes[arq]), "rb") as fh:
                data = fh.read(corpus.MAX_READ)
        except OSError:
            continue
        clusters = _clusters_varridos(data)
        if not clusters:
            continue
        pend_X.append(features.matrix(clusters, mode))
        pend.append((arq, len(clusters)))
        linhas += len(clusters)
        if linhas >= lote:
            descarrega()
            linhas = 0
        if log and feito % 1000 == 0:
            log(_("      varridos {feito}/{arqs} arquivos",
                  feito=feito, arqs=len(arqs)))
    if pend:
        descarrega()


def alcance(d: float, f: float) -> float | None:
    """Alcance de delimitacao, em clusters: o maior arquivo que a rede
    delimita em pelo menos metade das vezes.

        d * (1-f)^(N-2) >= 1/2   ->   N <= 2 + ln(1/(2d)) / ln(1-f)

    E o orcamento de erro lido ao contrario: em vez de "qual f preciso para
    N", "ate que N chega esta rede". Junta os dois termos de proposito: uma
    rede podada que quase nunca responde tem f ~ 0, mas tambem nao acha o
    fim (d baixo) -- e alcance zero, nao infinito.
    0 = reconhece menos da metade dos fins; None = sem limite (f nulo).
    """
    if d < 0.5:
        return 0.0
    if f <= 0:
        return None
    if f >= 1:
        return 2.0
    return 2.0 + math.log(0.5 / d) / math.log1p(-f)


def _resumo(a: _Acum, cls, n_clusters, avaliados, com_base):
    nomes_cls = formats.CLASSES
    r = {"acuracia_cluster": 0.5 * a.acerto_rodape / max(a.n_rodape, 1)
         + 0.5 * a.acerto_neg / max(a.n_neg, 1)}
    m = np.zeros(len(cls), dtype=bool)
    m[avaliados] = True
    m &= n_clusters >= 2
    d = a.det / np.maximum(a.nf, 1)
    f = a.ff / np.maximum(a.nb, 1)
    f_tot = a.ff_tot / np.maximum(a.nb_tot, 1)
    prev = d[cls] * (1 - f[cls]) ** np.maximum(n_clusters - 2, 0)
    prev_tot = d[cls] * (1 - f_tot[cls]) ** np.maximum(n_clusters - 2, 0)
    por = {}
    for c, nome in enumerate(nomes_cls, 1):
        mc = m & (cls == c)
        item = {"d": float(d[c]), "f": float(f[c]),
                "arquivos": int(mc.sum()),
                "recuperacao_prevista": float(prev[mc].mean()) if mc.any() else None,
                "alcance": alcance(float(d[c]), float(f[c]))}
        if com_base:
            item["f_todos_clusters"] = float(f_tot[c])
            item["recuperacao_prevista_todos"] = \
                float(prev_tot[mc].mean()) if mc.any() else None
            ok = a.ok[mc]
            ok = ok[~np.isnan(ok)]
            item["recuperacao_medida"] = float(ok.mean()) if len(ok) else None
            ff = a.falso_fim[mc]
            ff = ff[~np.isnan(ff)]
            item["arquivos_com_falso_fim"] = float(ff.mean()) if len(ff) else None
            item["alcance_todos"] = alcance(float(d[c]), float(f_tot[c]))
        por[nome] = item
    r["por_classe"] = por
    r["recuperacao_prevista"] = float(prev[m].mean()) if m.any() else None
    if com_base:
        ok = a.ok[m]
        ok = ok[~np.isnan(ok)]
        r["recuperacao_medida"] = float(ok.mean()) if len(ok) else None
        r["recuperacao_prevista_todos"] = float(prev_tot[m].mean()) if m.any() else None
    return r


def executar(datadir: str, saida: str, base: str | None = None,
             mode: str = "ext", folds: int = 5, ks=K_PADRAO, seed: int = 1,
             salvar: str | None = None,
             limite: int | None = None, log=print) -> dict:
    """Roda o experimento completo e grava resultados_poda.json em `saida`."""
    t_ini = time.time()
    os.makedirs(saida, exist_ok=True)
    # Atributos prontos (atributos_<mode>.npz, sem bytes crus) ou calculados
    # do clusters.npz -- ver corpus.carregar_atributos.
    at = corpus.carregar_atributos(datadir, mode)
    nomes, cls, n_clusters, arq_corpo = arquivos_do_npz(datadir)
    if len(arq_corpo) != len(at["X_body"]) or \
            not np.array_equal(cls, at["y_foot"].astype(np.int16)):
        raise RuntimeError(_("rotulos.csv nao corresponde aos dados de treino; "
                           "refaca o comando 'base'"))
    if base and not os.path.isdir(base):
        raise RuntimeError(_("pasta da base nao encontrada: {base}", base=base))

    F = len(cls)
    log(_("[poda] {f} arquivos; atributos {mode}", f=F, mode=mode))
    Xf = at["X_foot"].astype(np.float32)
    Xb = at["X_body"].astype(np.float32)
    yb = at["y_body"].astype(np.int16)
    D = Xf.shape[1]
    ks = sorted({int(k) for k in ks if 0 < int(k) < D})
    entradas = nomes_entradas(mode)

    arquivos = np.arange(F)
    if limite:
        rng = np.random.default_rng(seed)
        arquivos = np.sort(np.concatenate(
            [rng.permutation(np.flatnonzero(cls == c))[:limite]
             for c in np.unique(cls)]))

    L = len(formats.CLASSES) + 1
    ordens = CRITERIOS + (ALEATORIO,)
    chaves = [(COMPLETA, D)] + [(cr, k) for cr in ordens for k in ks]
    acum = {ch: _Acum(L, F) for ch in chaves}
    rankings = {cr: [] for cr in ordens}

    skf = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    for fo, (i_tr, i_te) in enumerate(skf.split(arquivos, cls[arquivos]), 1):
        t_fold = time.time()
        tr, te = arquivos[i_tr], arquivos[i_te]
        ajuste, val = train_test_split(tr, test_size=0.2, stratify=cls[tr],
                                       random_state=seed + fo)
        log(_("\n[fold {fo}/{folds}] {tr} arquivos de treino, {te} de teste",
              fo=fo, folds=folds, tr=len(tr), te=len(te)))

        # 1) rede completa no trecho de ajuste -> ordem de poda
        Xa, ya = _conjunto(Xf, Xb, cls, arq_corpo, ajuste, seed + fo)
        est0 = estimador(range(D), seed + fo).fit(Xa, ya)
        corpo_val = np.isin(arq_corpo, val)
        for cr in CRITERIOS:
            log(_("   poda gulosa, criterio '{cr}'...", cr=cr))
            rankings[cr].append(ranking(
                est0, Xf[val], cls[val], Xb[corpo_val], yb[corpo_val],
                cls[val], n_clusters[val], cr, log))
        rankings[ALEATORIO].append(
            np.random.default_rng(seed + 1000 + fo).permutation(D).tolist())

        # 2) poda + retreino em todo o treino
        Xt, yt = _conjunto(Xf, Xb, cls, arq_corpo, tr, seed + 100 + fo)
        modelos = {(COMPLETA, D): estimador(range(D), seed + fo).fit(Xt, yt)}
        for cr in ordens:
            for k in ks:
                log(_("   retreino {cr} k={k}...", cr=cr, k=k))
                modelos[(cr, k)] = estimador(rankings[cr][-1][:k],
                                             seed + fo).fit(Xt, yt)

        # 3) teste em arquivos nunca vistos
        for ch, est in modelos.items():
            _avaliar_npz(est, Xf, Xb, yb, cls, arq_corpo, te, acum[ch])
        if base:
            log(_("   varrendo os arquivos de teste cluster a cluster..."))
            _varrer(base, nomes, cls, te, modelos, mode, acum, log)
        log(_("   fold {fo} em {t_fold:.0f} s",
              fo=fo, t_fold=time.time() - t_fold))

    resultados = {}
    for (cr, k), a in acum.items():
        resultados.setdefault(cr, {})[str(k)] = _resumo(
            a, cls, n_clusters, arquivos, bool(base))

    # ordem de consenso: posicao media de cada entrada nos folds
    consenso = {}
    for cr, lista in rankings.items():
        pos = np.zeros(D)
        for rk in lista:
            pos[np.array(rk)] += np.arange(D)
        ordem = np.argsort(pos / len(lista), kind="stable")
        consenso[cr] = [entradas[i] for i in ordem]

    n_por_classe = {}
    for c, nome in enumerate(formats.CLASSES, 1):
        v = np.sort(n_clusters[arquivos][cls[arquivos] == c])
        n_por_classe[nome] = {"arquivos": int(len(v)),
                              "mediana": int(np.median(v)) if len(v) else 0,
                              "p90": int(v[int(len(v) * 0.9)]) if len(v) else 0,
                              "media": float(v.mean()) if len(v) else 0.0}

    final = None
    if salvar:
        final = _treinar_finais(Xf, Xb, yb, cls, arq_corpo, n_clusters,
                                arquivos, D, ks, mode, entradas, seed,
                                salvar, log)

    saida_json = {
        "configuracao": {"atributos": mode, "entradas": D, "folds": folds,
                         "k": ks, "limiar": CONF,
                         "passo_poda": PASSO, "semente": seed,
                         "arquivos": int(len(arquivos)),
                         "base_varrida": bool(base), "limite": limite},
        "clusters_por_arquivo": n_por_classe,
        "resultados": resultados,
        "ordem_consenso": consenso,
        "ordem_por_fold": {cr: [[entradas[i] for i in rk] for rk in lista]
                           for cr, lista in rankings.items()},
        "modelos_salvos": final,
        "tempo_s": round(time.time() - t_ini, 1),
        "data": time.strftime("%Y-%m-%d %H:%M"),
    }
    caminho = os.path.join(saida, "resultados_poda.json")
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(saida_json, fh, indent=1, ensure_ascii=False)
    log(_("\n[poda] concluido em {tempo_s:.0f} s -> {caminho}",
          tempo_s=saida_json['tempo_s'], caminho=caminho))
    return saida_json


def _treinar_finais(Xf, Xb, yb, cls, arq_corpo, n_clusters, arquivos, D, ks,
                    mode, entradas, seed, destino, log):
    """Redes podadas finais, treinadas com todos os arquivos, prontas para o
    carver (--rede-rodape)."""
    import joblib
    os.makedirs(destino, exist_ok=True)
    ajuste, val = train_test_split(arquivos, test_size=0.2,
                                   stratify=cls[arquivos], random_state=seed)
    Xa, ya = _conjunto(Xf, Xb, cls, arq_corpo, ajuste, seed)
    est0 = estimador(range(D), seed).fit(Xa, ya)
    corpo_val = np.isin(arq_corpo, val)
    Xt, yt = _conjunto(Xf, Xb, cls, arq_corpo, arquivos, seed + 100)
    gravados = []
    for cr in CRITERIOS:
        log(_("\n[finais] poda gulosa '{cr}' em todos os arquivos...", cr=cr))
        rk = ranking(est0, Xf[val], cls[val], Xb[corpo_val], yb[corpo_val],
                     cls[val], n_clusters[val], cr, log)
        for k in ks:
            est = estimador(rk[:k], seed).fit(Xt, yt)
            nome = f"footer_{mode}_mlp_{cr}_k{k}.joblib"
            joblib.dump({"estimator": est, "mode": mode, "part": "footer",
                         "kind": "mlp", "classes": est.classes_.tolist(),
                         "criterio": cr, "k": k,
                         "entradas": [entradas[i] for i in rk[:k]]},
                        os.path.join(destino, nome))
            gravados.append(nome)
            log(_("   gravado {nome}", nome=nome))
    return gravados

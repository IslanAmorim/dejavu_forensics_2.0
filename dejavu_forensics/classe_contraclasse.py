"""
CLASSE x CONTRA-CLASSE -- SVM e MLP para todas as extensoes do software.

O protocolo do mestrado (SVM_v4_balanceado): para cada extensao e posicao,
um conjunto BALANCEADO responde "este cluster e da classe X ou da
contra-classe?". O mestrado fez isso para JPEG e PNG; a tese, para 16; aqui,
para quantas extensoes o software tiver (50 no catalogo completo), e com os
DOIS classificadores:

  * SVM (libsvm, C-SVC, C=1): histograma de contagem bruta (256), kernel
    linear e polinomial grau 3 com o gamma do mestrado (cabecalho 1, rodape
    1024). O kernel e escolhido em 10% do TREINO, nunca no teste. Gravado em
    .model, que o detector.c do Dejavu 1.0 le sem adaptacao.
  * MLP (256-128): atributos ext (266).

Cuidados que mudam o numero (e que a banca pode cobrar):
  * divisao por ARQUIVO: nenhum arquivo tem cluster nos dois lados;
  * contra-classe com a mesma quantidade de cada uma das outras extensoes;
  * rodape com a sobra do cluster como ela e no disco (ver
    delimitador.repor_slack), e nao zerada;
  * o modelo gravado e o modelo medido (treinado so com os 80%).

O que NAO se deve concluir: um F1 alto aqui diz que a rede separa a classe
das outras num conjunto balanceado. Delimitar arquivo e outra pergunta, feita
em todos os clusters (ver evidencia.py e delimitador.py).
"""

from __future__ import annotations

import json
import os
import shutil
import time
import warnings

import numpy as np

from . import formats
from .svm16 import GAMMA, ler_model, margem_svm
from .idioma import _

POSICOES = ("header", "footer")
NOME_POS = {"header": "cabecalho", "footer": "rodape"}
CL = 4096
LIMIAR = 0.80
TESTE = 0.20
ALVO, CONTRA = 1, 2                      # rotulos dos .model do mestrado


def pasta_padrao() -> str:
    from . import extensoes
    return os.path.join(extensoes._raiz(), "modelos", "cxc")


def contagem(E: np.ndarray) -> np.ndarray:
    """Histograma de contagem bruta (o do detector.c) a partir do ext."""
    return np.rint(E[:, :256].astype(np.float64) * CL)


# ------------------------------------------------------------------- dados
def carregar_base(excluir=()) -> dict:
    """{classe: {"header": E, "footer": E}} das extensoes do software.

    As linhas de header e footer sao dos mesmos arquivos, na mesma ordem: a
    divisao treino/teste e por arquivo.
    """
    from . import extensoes
    d = extensoes._base_atributos()
    nomes = {v: k for k, v in formats.LABEL.items()}
    base = {}
    for r in np.unique(d["y_head"]):
        i = np.flatnonzero(d["y_head"] == r)
        base[nomes[int(r)]] = {"header": d["X_head"][i], "footer": d["X_foot"][i]}
    for n, (H, F, _B) in extensoes.carregar_banco_ext().items():
        if n in formats.LABEL:
            base[n] = {"header": H, "footer": F}
    return {n: {p: x.astype(np.float32) for p, x in v.items()}
            for n, v in base.items() if n not in excluir}


def dividir(n: int, semente: int, teste: float = TESTE):
    """Indices de (treino, teste) dos n arquivos de uma classe."""
    i = np.random.default_rng(semente).permutation(n)
    c = max(1, int(round(n * teste)))
    return i[c:], i[:c]


def separar(base: dict) -> dict:
    """{classe: {"tr": {pos: E}, "te": {pos: E}}} com divisao por arquivo."""
    out = {}
    for n, v in base.items():
        tr, te = dividir(len(v["header"]), formats.LABEL[n])
        out[n] = {"tr": {p: v[p][tr] for p in POSICOES},
                  "te": {p: v[p][te] for p in POSICOES}}
    return out


def conjunto(div: dict, alvo: str, pos: str, parte: str, rng):
    """(E, y) balanceado: alvo contra partes iguais de cada outra classe."""
    P = div[alvo][parte][pos]
    outras = [c for c in div if c != alvo and len(div[c][parte][pos])]
    cota = -(-len(P) // max(len(outras), 1))
    N = np.concatenate([X[rng.permutation(len(X))[:cota]] for X in
                        (div[c][parte][pos] for c in outras)])
    N = N[rng.permutation(len(N))[:len(P)]]
    return (np.concatenate([P, N]),
            np.concatenate([np.full(len(P), ALVO), np.full(len(N), CONTRA)]))


# ------------------------------------------------------------------ treino
def _medidas(y, p) -> dict:
    vp = int(((p == ALVO) & (y == ALVO)).sum())
    fp = int(((p == ALVO) & (y == CONTRA)).sum())
    fn = int(((p == CONTRA) & (y == ALVO)).sum())
    pr = vp / (vp + fp) if vp + fp else 0.0
    rc = vp / (vp + fn) if vp + fn else 0.0
    return {"acuracia": float((p == y).mean()), "precisao": pr,
            "revocacao": rc, "f1": 2 * pr * rc / (pr + rc) if pr + rc else 0.0,
            "n": int(len(y))}


def _dados(div: dict, alvo: str, pos: str):
    rng = np.random.default_rng(1000 + formats.LABEL[alvo])
    return (*conjunto(div, alvo, pos, "tr", rng),
            *conjunto(div, alvo, pos, "te", rng))


def treinar_um(div: dict, alvo: str, pos: str) -> dict:
    """SVM e MLP de uma classe numa posicao, medidos nos arquivos de teste."""
    return _treinar(alvo, pos, *_dados(div, alvo, pos))


def _treinar(alvo: str, pos: str, E, y, Et, yt) -> dict:
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    warnings.filterwarnings("ignore")
    i = np.random.default_rng(7).permutation(len(y))
    nv = max(1, len(i) // 10)
    va, tr = i[:nv], i[nv:]
    H, Ht = contagem(E), contagem(Et)
    svm = None
    for kernel, kw in (("linear", {}),
                       ("poly", {"degree": 3, "gamma": GAMMA[pos], "coef0": 0.0})):
        # ponytail: max_iter corta o libsvm que nao converge em contagem
        # bruta; se algum F1 cair por isso, normalizar o histograma.
        e = SVC(kernel=kernel, C=1.0, max_iter=200_000, **kw).fit(H[tr], y[tr])
        a = float((e.predict(H[va]) == y[va]).mean())
        if svm is None or a > svm[0]:
            svm = (a, kernel, e)
    mlp = make_pipeline(StandardScaler(), MLPClassifier(
        (256, 128), early_stopping=True, validation_fraction=.1,
        n_iter_no_change=8, max_iter=200, random_state=1)).fit(E[tr], y[tr])
    return {"classe": alvo, "posicao": pos, "n_treino": int(len(y)),
            "kernel": svm[1], "svm": _medidas(yt, svm[2].predict(Ht)),
            "mlp": _medidas(yt, mlp.predict(Et)),
            "_svm": svm[2], "_mlp": mlp}


# ------------------------------------------------------------ gravar e ler
def gravar_model(svc, caminho: str):
    """Grava um SVC do scikit-learn no formato .model do libsvm.

    O scikit-learn expoe o modelo do libsvm com o sinal trocado quando ha
    duas classes; _dual_coef_ e _intercept_ sao os originais.
    """
    tipo = {"linear": "linear", "poly": "polynomial"}[svc.kernel]
    L = ["svm_type c_svc", f"kernel_type {tipo}"]
    if svc.kernel == "poly":
        L += [f"degree {svc.degree}", f"gamma {svc.gamma:g}",
              f"coef0 {svc.coef0:g}"]
    L += ["nr_class 2", f"total_sv {len(svc.support_vectors_)}",
          f"rho {float(-svc._intercept_[0])!r}",
          "label " + " ".join(str(int(c)) for c in svc.classes_),
          "nr_sv " + " ".join(str(int(n)) for n in svc.n_support_), "SV"]
    for c, v in zip(svc._dual_coef_[0], svc.support_vectors_):
        L.append(f"{float(c)!r} " + " ".join(
            f"{j + 1}:{v[j]:g}" for j in np.flatnonzero(v)))
    with open(caminho, "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")


class Banco:
    """Os classificadores classe x contra-classe gravados em modelos/cxc."""

    def __init__(self, pasta: str | None = None):
        self.pasta = pasta or pasta_padrao()
        with open(os.path.join(self.pasta, "manifesto.json"),
                  encoding="utf-8") as fh:
            self.manifesto = json.load(fh)
        self.classes = list(self.manifesto["classes"])
        z = np.load(os.path.join(self.pasta, "mlp.npz"))
        self.mlp = {k: z[k] for k in z.files}
        self._svm = {}

    def svm(self, classe: str, pos: str, E: np.ndarray) -> np.ndarray:
        """Margem do SVM (positiva = classe, negativa = contra-classe)."""
        k = (classe, pos)
        if k not in self._svm:
            self._svm[k] = ler_model(os.path.join(
                self.pasta, self.manifesto["classes"][classe][pos]["arquivo"]))
        return margem_svm(self._svm[k], contagem(E))

    def mlp_prob(self, classe: str, pos: str, E: np.ndarray) -> np.ndarray:
        """Probabilidade da classe segundo a MLP (0,5 e o meio)."""
        def g(q):
            return self.mlp[f"{pos}__{classe}__{q}"]
        x = (E - g("media")) / g("escala")
        x = np.maximum(x @ g("w0") + g("b0"), 0)
        x = np.maximum(x @ g("w1") + g("b1"), 0)
        z = (x @ g("w2") + g("b2"))[:, 0].astype(np.float64)
        return 1.0 / (1.0 + np.exp(np.clip(z, -60, 60)))   # saida = P(contra)


def _pesos(r: dict) -> dict:
    sc, nn = r["_mlp"][0], r["_mlp"][1]
    pre = f"{r['posicao']}__{r['classe']}__"
    d = {pre + "media": sc.mean_, pre + "escala": sc.scale_}
    for i, (w, b) in enumerate(zip(nn.coefs_, nn.intercepts_)):
        d[f"{pre}w{i}"], d[f"{pre}b{i}"] = w, b
    return {k: v.astype(np.float32) for k, v in d.items()}


def gravar(resultados, pasta: str | None = None, acrescentar: bool = False):
    """Grava .model, mlp.npz e manifesto.json (troca a pasta so no fim)."""
    pasta = pasta or pasta_padrao()
    novo = pasta + ".novo"
    shutil.rmtree(novo, ignore_errors=True)
    pesos, classes = {}, {}
    if acrescentar and os.path.exists(os.path.join(pasta, "manifesto.json")):
        shutil.copytree(pasta, novo)
        b = Banco(pasta)
        pesos, classes = dict(b.mlp), dict(b.manifesto["classes"])
    else:
        os.makedirs(novo)
    for r in resultados:
        arq = f"{r['posicao']}_{r['kernel'][:4]}_{r['classe']}.model"
        gravar_model(r["_svm"], os.path.join(novo, arq))
        pesos.update(_pesos(r))
        classes.setdefault(r["classe"], {})[r["posicao"]] = {
            "arquivo": arq, "kernel": r["kernel"], "n_treino": r["n_treino"],
            "svm": r["svm"], "mlp": r["mlp"]}
    np.savez_compressed(os.path.join(novo, "mlp.npz"), **pesos)
    with open(os.path.join(novo, "manifesto.json"), "w", encoding="utf-8") as fh:
        json.dump({"protocolo": "classe x contra-classe, balanceado, divisao "
                                "por arquivo 80/20, sobra do cluster medida "
                                "no disco",
                   "criado": time.strftime("%Y-%m-%d %H:%M"),
                   "classes": classes}, fh, indent=1, ensure_ascii=False)
    shutil.rmtree(pasta, ignore_errors=True)
    os.replace(novo, pasta)
    return pasta


def tirar(classe: str, pasta: str | None = None) -> bool:
    """Tira os classificadores de uma classe (troca a pasta so no fim)."""
    pasta = pasta or pasta_padrao()
    if not os.path.exists(os.path.join(pasta, "manifesto.json")):
        return False
    b = Banco(pasta)
    if classe not in b.manifesto["classes"]:
        return False
    novo = pasta + ".novo"
    shutil.rmtree(novo, ignore_errors=True)
    shutil.copytree(pasta, novo)
    for info in b.manifesto["classes"].pop(classe).values():
        arq = os.path.join(novo, info["arquivo"])
        if os.path.exists(arq):
            os.remove(arq)
    pre = tuple(f"{p}__{classe}__" for p in POSICOES)
    np.savez_compressed(os.path.join(novo, "mlp.npz"),
                        **{k: v for k, v in b.mlp.items()
                           if not k.startswith(pre)})
    with open(os.path.join(novo, "manifesto.json"), "w", encoding="utf-8") as fh:
        json.dump(b.manifesto, fh, indent=1, ensure_ascii=False)
    shutil.rmtree(pasta, ignore_errors=True)
    os.replace(novo, pasta)
    return True


def _publico(r: dict) -> dict:
    return {k: r[k] for k in ("kernel", "svm", "mlp", "n_treino")}


def treinar_banco(pasta: str | None = None, classes=None, n_jobs: int = -1,
                  div: dict | None = None, gravar_em_disco: bool = True,
                  log=print) -> dict:
    """Treina e mede SVM e MLP das classes (padrao: todas as do software).

    Devolve {(classe, posicao): medidas}; com gravar_em_disco=False devolve
    tambem os modelos em "_resultados", para gravar so os aprovados.
    """
    from joblib import Parallel, delayed
    t0 = time.time()
    div = div or separar(carregar_base())
    alvos = [c for c in (classes or div) if c in div]
    log(_("      classe x contra-classe: {alvos} extensoes x 2 posicoes x "
          "(SVM + MLP)", alvos=len(alvos)))
    res = []
    for r in Parallel(n_jobs=n_jobs, return_as="generator_unordered")(
            delayed(_treinar)(c, p, *_dados(div, c, p))
            for p in POSICOES for c in alvos):
        res.append(r)
        log(_("      {classe:<7} {posicao:<9} SVM ({kernel:<6}) F1 {f1:5.1f}% "
              "  MLP F1 {f12:5.1f}%",
              classe=r['classe'],
              posicao=NOME_POS[r['posicao']],
              kernel=r['kernel'],
              f1=r['svm']['f1'] * 100,
              f12=r['mlp']['f1'] * 100))
    out = {(r["classe"], r["posicao"]): _publico(r) for r in res}
    if gravar_em_disco:
        gravar(res, pasta, acrescentar=classes is not None)
        log(_("      banco gravado em {pasta} ({t0:.1f} min)",
              pasta=pasta or pasta_padrao(), t0=(time.time() - t0) / 60))
    else:
        out["_resultados"] = res
    return out


def minimo(res: dict, classe: str, qual: str = "mlp") -> float:
    """O menor F1 (cabecalho, rodape): e ele que decide a aprovacao."""
    return min(res[classe, p][qual]["f1"] for p in POSICOES)


# ------------------------------------------------------- par a par (A x B)
def _par(a, b, pos, da, db):
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    warnings.filterwarnings("ignore")
    X = np.concatenate([da["tr"][pos], db["tr"][pos]])
    y = np.r_[np.zeros(len(da["tr"][pos])), np.ones(len(db["tr"][pos]))]
    out = []
    for m in (SVC(kernel="rbf", C=10, gamma="scale", max_iter=100_000),
              MLPClassifier((64, 32), early_stopping=True, n_iter_no_change=6,
                            max_iter=80, random_state=1)):
        e = make_pipeline(StandardScaler(), m).fit(X, y)
        out.append(np.mean([(e.predict(d["te"][pos]) == v).mean()
                            for d, v in ((da, 0), (db, 1))]))
    return a, b, pos, out[0], out[1]


def matriz(n_jobs: int = -1, log=print) -> dict:
    """Acuracia balanceada de cada par de extensoes (JPEG x PNG, ...)."""
    from joblib import Parallel, delayed
    div = separar(carregar_base())
    nomes = list(div)
    ix = {n: i for i, n in enumerate(nomes)}
    M = {(q, p): np.full((len(nomes),) * 2, np.nan)
         for q in ("svm", "mlp") for p in POSICOES}
    tarefas = [(a, b, p) for p in POSICOES for i, a in enumerate(nomes)
               for b in nomes[i + 1:]]
    for k, (a, b, p, s, m) in enumerate(Parallel(
            n_jobs=n_jobs, return_as="generator_unordered")(
            delayed(_par)(a, b, p, div[a], div[b]) for a, b, p in tarefas)):
        for q, v in (("svm", s), ("mlp", m)):
            M[q, p][ix[a], ix[b]] = M[q, p][ix[b], ix[a]] = v
        if k % 200 == 0:
            log(_("      pares {k}/{tarefas}", k=k, tarefas=len(tarefas)))
    return {"nomes": nomes, **{f"{q}_{p}": v for (q, p), v in M.items()}}


# -------------------------------------- uso: confirmar arquivos recuperados
def confirmar(pasta: str, saida: str | None = None, banco=None,
              log=print) -> dict:
    """Segunda opiniao sobre cada arquivo recuperado: SVM e MLP, no cabecalho
    e no rodape, dizem se o conteudo e mesmo da classe declarada.

    Nao muda a recuperacao; serve ao laudo. A estrutura continua mandando: um
    arquivo com estrutura valida e 0 de 4 votos e um caso para o perito olhar,
    nao um descarte automatico.
    """
    import csv

    from . import features
    from .delimitador import repor_slack
    banco = banco or Banco()
    rng = np.random.default_rng(1)
    itens = {}                                  # classe -> [(nome, cab, rod)]
    for nome in sorted(os.listdir(pasta)):
        cam = os.path.join(pasta, nome)
        if not os.path.isfile(cam):
            continue
        with open(cam, "rb") as fh:
            dados = fh.read()
        lab = formats.deep_label(dados) if dados else None
        if not lab or lab[0] not in banco.manifesto["classes"]:
            continue
        k = (len(dados) - 1) // CL * CL
        itens.setdefault(lab[0], []).append(
            (nome, repor_slack(dados[:CL], rng), repor_slack(dados[k:], rng)))
    linhas, total = [], {}
    for classe, lst in sorted(itens.items()):
        v = []
        for j, pos in enumerate(POSICOES):
            E = features.matrix([x[1 + j] for x in lst], "ext")
            v += [banco.svm(classe, pos, E) > 0,
                  banco.mlp_prob(classe, pos, E) >= .5]
        V = np.array(v)                  # svm/mlp cabecalho, svm/mlp rodape
        for (nome, *__), votos in zip(lst, V.T):
            linhas.append([nome, classe, *(int(x) for x in votos),
                           int(votos.sum())])
        soma = V.sum(0)
        total[classe] = {"arquivos": len(lst),
                         "media_votos": float(soma.mean()),
                         "sem_voto": int((soma == 0).sum())}
        log(_("   {classe:<7} {lst:>6} arquivos   votos medios {soma:.2f} de "
              "4   sem nenhum voto: {soma2}",
              classe=classe,
              lst=len(lst),
              soma=soma.mean(),
              soma2=int((soma == 0).sum())))
    if saida:
        with open(saida, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["arquivo", "classe", "svm_cabecalho", "mlp_cabecalho",
                        "svm_rodape", "mlp_rodape", "votos"])
            w.writerows(linhas)
    return total

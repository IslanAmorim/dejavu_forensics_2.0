"""
Delimitador por segmentacao sequencial -- uma decisao por arquivo.

## O problema

Perguntar a rede "este cluster e o ultimo?" em cada cluster acumula erro:
com taxa de falso alarme f no interior e acerto d no ultimo cluster,

    P(arquivo certo) = d (1 - f)^(N-2)                (lei do primeiro alarme)

Medido na imagem real de 8 GB (14.795 arquivos, rede que nunca viu o
arquivo): 73,3% no geral e 5,8% em ACCDB, onde N passa de 300.

## A saida

A rede deixa de decidir e passa a so medir. Para cada cluster ela da a
probabilidade de ele ser CABECALHO, CORPO, RODAPE ou UNICO (arquivo de um
cluster so) de cada classe, ou ALEATORIO (espaco apagado). Essas
probabilidades viram a emissao de um modelo oculto de Markov -- a rede como
emissora de um HMM e a construcao classica da fala (Bourlard & Morgan) --
e o fim do arquivo sai da segmentacao mais provavel da sequencia INTEIRA
(Viterbi): corpo -> rodape -> o que vem depois (outro arquivo, espaco
apagado, ou pedaco de arquivo sem cabecalho).

Um cluster mal classificado deixa de ser fatal: e um termo numa soma.

Duas pecas que a medicao exigiu:
  * conteudo embutido -- bancos e documentos guardam imagens inteiras por
    dentro; sem esse estado o ACCDB para na primeira imagem (85,9 -> 91,9%);
  * fusao com a assinatura -- cluster que abre com numero magico pesa a
    favor de "comeca outro arquivo aqui", na medida em que cada classe
    costuma ter assinatura, sem virar regra absoluta.

A saida traz a RAZAO, em nats, entre o melhor corte e o segundo melhor. E o
selo de certeza: medido, acima de 10 nats acerta 99,8%; abaixo de 1, 34%.
"""

from __future__ import annotations

import os

import numpy as np

from . import features
from .idioma import _

CL = 4096
# Parametros da cadeia, escolhidos por dobra cruzada na imagem real.
E_ENTRA, E_FICA, E_SAI = np.log(0.02), np.log(0.97), np.log(0.03)
P_INICIO, P_ALEATORIO, P_ORFAO = 0.927, 0.07, 0.003
PISO = -12.0
JANELA = 64             # clusters examinados alem do fim


def _lse(a):
    return np.logaddexp.reduce(a, axis=1)


class Delimitador:
    """Rede de posicao + cadeia. `classes` na ordem dos estados da rede.

    Estados: [0,K) cabecalho, [K,2K) corpo, [2K,3K) rodape, [3K,4K) unico,
    4K aleatorio.
    """

    def __init__(self, estimador, classes, prioris, medias, p_assinatura,
                 p_interior, temperatura=1.5):
        self.est = estimador
        self.classes = list(classes)
        self.K = len(self.classes)
        self.prioris = np.maximum(np.asarray(prioris, float), 1e-4)
        mu = np.maximum(np.asarray(medias, float), 2.5)
        self.fica, self.sai = np.log(1 - 1 / mu), np.log(1 / mu)
        self.p_ass = np.clip(np.asarray(p_assinatura, float), 1e-3, 1 - 1e-4)
        self.p_int = max(float(p_interior), 1e-6)
        self.T = float(temperatura)

    # --- gravacao ---------------------------------------------------------
    def salvar(self, caminho: str):
        import joblib
        joblib.dump({"est": self.est, "classes": self.classes,
                     "prioris": self.prioris, "fica": self.fica,
                     "sai": self.sai, "p_ass": self.p_ass,
                     "p_int": self.p_int, "T": self.T}, caminho, compress=3)

    @classmethod
    def carregar(cls, caminho: str):
        if not os.path.exists(caminho):
            return None
        import joblib
        d = joblib.load(caminho)
        o = cls.__new__(cls)
        o.est, o.classes, o.K = d["est"], d["classes"], len(d["classes"])
        o.prioris, o.fica, o.sai = d["prioris"], d["fica"], d["sai"]
        o.p_ass, o.p_int, o.T = d["p_ass"], d["p_int"], d["T"]
        return o

    # --- probabilidades ---------------------------------------------------
    def log_prob(self, clusters) -> np.ndarray:
        """log P(estado | cluster), (n, 4K+1). Aceita matriz ou lista."""
        if isinstance(clusters, np.ndarray):
            X = np.concatenate([features._ext_bloco(clusters[i:i + 512])
                                for i in range(0, len(clusters), 512)])
        else:
            X = features.matrix(clusters, "ext")
        S = 4 * self.K + 1
        out = np.full((len(X), S), 1e-7)
        out[:, self.est.classes_] = np.clip(self.est.predict_proba(X), 1e-7, 1)
        return np.log(out)

    def _emissao(self, lp, assinatura):
        K = self.K
        z = lp / self.T
        z = z - _lse(z)[:, None]
        le = np.clip(z - np.log(self.prioris), PISO, None)
        if assinatura is not None:
            m = np.asarray(assinatura, bool)
            ini = np.r_[np.arange(K), np.arange(3 * K, 4 * K)]
            out = np.r_[np.arange(K, 3 * K), 4 * K]
            p = np.concatenate([self.p_ass, self.p_ass])
            le[np.ix_(m, out)] += np.log(self.p_int)
            le[np.ix_(m, ini)] += np.log(p)
            le[np.ix_(~m, ini)] += np.log(1 - p)
        return le

    # --- decisao ----------------------------------------------------------
    def fim(self, lp: np.ndarray, classe: str, assinatura=None):
        """(clusters do arquivo, certeza em nats) ou (None, 0).

        `lp` e a saida de log_prob para a sequencia que COMECA no cabecalho
        e passa do fim provavel; `assinatura[j]` diz se o cluster j abre com
        numero magico (None = nao usar a assinatura).
        """
        if classe not in self.classes or len(lp) == 0:
            return None, 0.0
        K, c, n = self.K, self.classes.index(classe), len(lp)
        le = self._emissao(lp, assinatura)
        corpo, rodape = le[:, K:2 * K], le[:, 2 * K:3 * K]
        cab, uni, rnd = le[:, :K], le[:, 3 * K:4 * K], le[:, 4 * K]
        # Conteudo embutido: "qualquer corpo, ou aleatorio".
        bg = _lse(np.concatenate([corpo, rnd[:, None]], axis=1)) - np.log(K + 1)
        a_ini = np.log(P_INICIO / (2 * K))
        a_rnd, a_orf = np.log(P_ALEATORIO), np.log(P_ORFAO / K)

        # Para tras: V[j] = melhor explicacao de tudo que vem de j em diante
        # quando o arquivo termina em j.
        V = np.zeros(n + 1)
        vb = vf = ve = None
        vr = 0.0
        for j in range(n - 1, -1, -1):
            nx = V[j + 1]
            f = rodape[j] + nx
            if vb is None:
                cont = ce = np.zeros(K)
            else:
                s = vf + self.sai
                cont = np.maximum(np.maximum(vb + self.fica, s), ve + E_ENTRA)
                ce = np.maximum(np.maximum(vb, s) + E_SAI, ve + E_FICA)
            b = corpo[j] + cont
            h = cab[j] + cont
            u = uni[j] + nx
            r = rnd[j] + (0.0 if j == n - 1 else
                          max(np.log(.9) + vr, np.log(.1) + nx))
            vb, vf, ve, vr = b, f, bg[j] + ce, r
            V[j] = max(a_ini + max(h.max(), u.max()), a_rnd + r,
                       a_orf + max(b.max(), f.max()))

        # Para frente no arquivo atual, so na classe dele.
        S = np.full(n + 1, -np.inf)
        S[1] = uni[0, c] + V[1]
        fc, sc = float(self.fica[c]), float(self.sai[c])
        lb, lf, lg = corpo[:, c].tolist(), rodape[:, c].tolist(), bg.tolist()
        pb, pe = float(cab[0, c]), -1e9
        for j in range(1, n):
            S[j + 1] = lf[j] + max(pb + sc, pe + E_SAI + sc) + V[j + 1]
            pb, pe = (lb[j] + max(pb + fc, pe + E_SAI),
                      lg[j] + max(pb + E_ENTRA, pe + E_FICA))
        k = int(np.argmax(S))
        segundo = float(np.partition(S, -2)[-2]) if n > 1 else -np.inf
        certeza = float(S[k] - segundo) if np.isfinite(segundo) else 99.0
        return k, certeza


# --- treinamento -----------------------------------------------------------
def repor_slack(buf: bytes, rng) -> bytes:
    """Completa o ultimo cluster como o disco faz.

    Medido na imagem real (12.227 arquivos): zero do fim do arquivo ate o
    fim do setor de 512 bytes; dai ao fim do cluster, o que ja estava no
    disco -- ruido, porque ele foi apagado com wipe.
    """
    sobra = (-len(buf)) % CL
    s = rng.integers(0, 256, sobra, dtype=np.uint8)
    s[:(-len(buf)) % 512] = 0
    return buf + s.tobytes()


def amostras(arquivos, classes, corpos=16, semente=1, aleatorios=5000,
             ler=None, verbose=True):
    """(X, y, medias, assinatura por classe) de [(caminho, classe)]."""
    from .carver import _family_at
    rng = np.random.default_rng(semente)
    K, ind = len(classes), {c: i for i, c in enumerate(classes)}
    F, y, lote = [], [], []
    tam = [[] for _ in classes]
    ass = np.zeros((K, 2))
    interior = [0, 0]

    def solta():
        if lote:
            F.append(features.matrix(lote, "ext"))
            lote.clear()

    for q, (caminho, cls) in enumerate(arquivos):
        with open(caminho, "rb") as fh:
            b = fh.read(64 << 20)
        if not b:
            continue
        c, n = ind[cls], -(-len(b) // CL)
        tam[c].append(n)
        ass[c] += (_family_at(b[:512]) is not None, 1)
        b = repor_slack(b, rng)
        if n == 1:
            lote.append(b)
            y.append(3 * K + c)
        else:
            lote += [b[:CL], b[(n - 1) * CL:n * CL]]
            y += [c, 2 * K + c]
            if n > 2:
                for j in rng.choice(np.arange(1, n - 1), min(corpos, n - 2),
                                    replace=False):
                    cl = b[j * CL:(j + 1) * CL]
                    lote.append(cl)
                    y.append(K + c)
                    interior[0] += _family_at(cl[:512]) is not None
                    interior[1] += 1
        if len(lote) > 4096:
            solta()
        if verbose and q % 4000 == 0:
            print(f"  {q}/{len(arquivos)}", flush=True)
    for __ in range(aleatorios):
        lote.append(rng.integers(0, 256, CL, dtype=np.uint8).tobytes())
        y.append(4 * K)
    solta()
    medias = [float(np.mean(t)) if t else 10.0 for t in tam]
    p_ass = (ass[:, 0] + 1) / (ass[:, 1] + 2)
    return (np.concatenate(F), np.array(y), medias, p_ass,
            (interior[0] + 1) / (interior[1] + 2))


def treinar(arquivos, classes, corpos=16, semente=1, verbose=True):
    """Treina a rede de posicao e devolve o Delimitador pronto."""
    from . import train
    X, y, medias, p_ass, p_int = amostras(arquivos, classes, corpos, semente,
                                          verbose=verbose)
    if verbose:
        print(_("  {y} clusters, {y2} estados", y=len(y), y2=len(np.unique(y))), flush=True)
    est = train._estimator("mlp", semente).fit(X, y)
    pri = np.bincount(y, minlength=4 * len(classes) + 1) / len(y)
    return Delimitador(est, classes, pri, medias, p_ass, p_int)


def padrao(modelos_dir: str | None = None, cluster: int = CL):
    """Delimitador gravado em <modelos>/delimitador.joblib, ou None.

    A rede foi treinada em clusters de 4096 bytes; noutro tamanho nao vale.
    """
    if cluster != CL:
        return None
    from . import extensoes
    pasta = modelos_dir or extensoes.MODELOS
    return Delimitador.carregar(os.path.join(pasta, "delimitador.joblib"))


def gravar_selos(selos, saida: str) -> str | None:
    """<saida>_certeza.csv com o selo de cada arquivo delimitado em sequencia."""
    if not selos:
        return None
    import csv
    destino = saida.rstrip("/\\") + "_certeza.csv"
    with open(destino, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["arquivo", "classe", "clusters", "certeza_nats"])
        w.writerows(selos)
    return destino


# --- uso no carver ---------------------------------------------------------
def extensao_do_arquivo(delim: Delimitador, img, inicio: int, classe: str,
                        max_clusters: int, eh_inicio):
    """(clusters, certeza) lendo a imagem em janelas que dobram.

    Le adiante so o quanto precisa: para quando o corte escolhido deixa
    JANELA clusters de folga, o bastante para o que vem depois confirmar.
    """
    n = 256
    lp = None
    assin = []
    antes = b""
    while True:
        n = min(n, max_clusters)
        feito = 0 if lp is None else len(lp)
        bruto = img.read_at(inicio + feito, n - feito)
        q = len(bruto) // img.cluster
        if q:
            A = np.frombuffer(bruto[:q * img.cluster], np.uint8)
            A = A.reshape(q, img.cluster)
            novo = delim.log_prob(A)
            lp = novo if lp is None else np.concatenate([lp, novo])
            for i in range(q):
                cl = A[i].tobytes()
                assin.append(eh_inicio(cl, antes))
                antes = cl[-64:]
        if lp is None:
            return None, 0.0
        k, certeza = delim.fim(lp, classe, np.array(assin))
        acabou = len(lp) < n or n >= max_clusters
        if k is None or acabou or k <= len(lp) - JANELA:
            return k, certeza
        n *= 2

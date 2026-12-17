"""
SVM das 16 extensoes -- a linhagem do mestrado, estendida.

O mestrado (SVM_v4_balanceado, svm_main.m) treinou uma Maquina de Vetores de
Suporte BINARIA por posicao: classe-alvo (label 1) contra contra-classe
(label 2), balanceada, com kernel linear e polinomial grau 3. O carver em C
carrega esses modelos via libsvm em detector.c (LOAD_MODEL / PREDICT).

Este modulo replica esse protocolo para as 14 extensoes novas, reaproveitando
os .model originais de JPEG e PNG. Cada SVM binario responde "este cluster e
da classe X, ou nao" -- exatamente a pergunta do mestrado, agora dezesseis
vezes.

Fidelidade a patente:
  * atributo: histograma de 256 posicoes com CONTAGEM BRUTA, identico ao que
    detector.c monta em DEJAVU_detector_tst_jpeg_svm_histo (h[i] += 1);
  * saida em formato .model do libsvm (svm_save_model), que o C le sem
    qualquer adaptacao;
  * parametros casados com os modelos originais -- C-SVC, polinomial grau 3,
    coef0 0, e o gamma que varia por posicao (cabecalho 1, rodape 1024).

O balanceamento (mesmo numero de positivos e negativos) e o que da nome ao
SVM_v4_BALANCEADO do mestrado: sem ele, a contra-classe de 15 tipos dominaria
o alvo unico.
"""

from __future__ import annotations

import json
import os
import shutil

import numpy as np

from . import features, formats
from .idioma import _

# Parametros dos .model originais do mestrado, por posicao.
GAMMA = {"header": 1.0, "footer": 1024.0}
KERNELS = ("linear", "polynomial")
POSICOES = ("header", "footer")
# JPEG e PNG vem prontos do mestrado; treinamos as 14 restantes.
REAPROVEITADAS = ("JPEG", "PNG")
NOVAS = tuple(c for c in formats.CLASSES if c not in REAPROVEITADAS)

# Onde estao os .model originais do mestrado (so para RETREINAR o banco SVM,
# reaproveitando JPEG e PNG). Padrao: pasta do Dejavu 1.0 ao lado desta;
# outra pasta pela variavel de ambiente DEJAVU_MESTRADO.
_MESTRADO = os.environ.get("DEJAVU_MESTRADO", os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..",
    "Dejavu-Forensics_1.0_with_graphic_interface_in_English",
    "Dejavu-Forensics_1.0_with_graphic_interface_in_English"))
ORIGINAIS = {c: os.path.join(_MESTRADO, f"dejavu-{c}", "dejavuModels")
             for c in ("JPEG", "PNG")}


def _kernel_id(kernel: str) -> int:
    return {"linear": 0, "polynomial": 1}[kernel]


def dataset_binario(data: dict, classe: str, posicao: str, seed: int = 1):
    """Conjunto balanceado alvo-vs-resto, no estilo SVM_v4_balanceado.

    Positivos: clusters da posicao pedida pertencentes a `classe`.
    Negativos: amostra balanceada dos clusters da mesma posicao das demais
    classes. Devolve (X_histo, y) com y em {1, 2} -- 1 = alvo, 2 = resto,
    a mesma convencao dos .model do mestrado (label 1 2).
    """
    chave = "head" if posicao == "header" else "foot"
    clusters = data[chave]
    rotulos = data[f"y_{chave}"].astype(np.int16)
    alvo = formats.LABEL[classe]

    pos = np.flatnonzero(rotulos == alvo)
    outros = np.flatnonzero(rotulos != alvo)
    rng = np.random.default_rng(seed)
    neg = rng.choice(outros, size=min(len(pos), len(outros)), replace=False)

    idx = np.concatenate([pos, neg])
    X = np.empty((len(idx), 256), dtype=np.float64)
    for i, j in enumerate(idx):
        X[i] = features.histo(clusters[j].tobytes())
    y = np.concatenate([np.ones(len(pos)), np.full(len(neg), 2.0)])
    return X, y


def treinar_svm(X, y, kernel: str, posicao: str, C: float = 1.0):
    """Treina um C-SVC binario com os parametros do mestrado."""
    from libsvm.svmutil import svm_parameter, svm_problem, svm_train

    prob = svm_problem(y.tolist(), X.tolist())
    opcoes = (f"-s 0 -t {_kernel_id(kernel)} -c {C} -q")
    if kernel == "polynomial":
        opcoes += f" -d 3 -g {GAMMA[posicao]} -r 0"
    param = svm_parameter(opcoes)
    return svm_train(prob, param)


def avaliar(modelo, X, y):
    """Acuracia, precisao e revocacao do alvo (label 1) sobre (X, y)."""
    from libsvm.svmutil import svm_predict

    pred, _acc, _val = svm_predict(y.tolist(), X.tolist(), modelo, "-q")
    pred = np.array(pred)
    acc = float((pred == y).mean())
    vp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 2)).sum())
    fn = int(((pred == 2) & (y == 1)).sum())
    prec = vp / (vp + fp) if vp + fp else 0.0
    rec = vp / (vp + fn) if vp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"acuracia": acc, "precisao": prec, "revocacao": rec, "f1": f1}


def treinar_todas(datadir: str, outdir: str, teste: float = 0.2,
                  classes=NOVAS, seed: int = 1, verbose: bool = True) -> dict:
    """Treina as 14 novas, reaproveita JPEG/PNG e grava tudo em .model."""
    from libsvm.svmutil import svm_save_model

    from . import corpus
    data = corpus.load(datadir)
    os.makedirs(outdir, exist_ok=True)
    rng = np.random.default_rng(seed)
    resumo = {"classes": {}, "reaproveitadas": {}}

    for classe in classes:
        resumo["classes"][classe] = {}
        for posicao in POSICOES:
            X, y = dataset_binario(data, classe, posicao, seed)
            # Divisao estratificada treino/teste.
            perm = rng.permutation(len(y))
            corte = int(len(y) * (1 - teste))
            tr, te = perm[:corte], perm[corte:]
            for kernel in KERNELS:
                modelo = treinar_svm(X[tr], y[tr], kernel, posicao)
                metricas = avaliar(modelo, X[te], y[te])
                nome = f"{posicao}_{kernel[:4]}_{classe}.model"
                svm_save_model(os.path.join(outdir, nome), modelo)
                resumo["classes"][classe][f"{posicao}_{kernel}"] = {
                    "acuracia": metricas["acuracia"],
                    "f1": metricas["f1"],
                    "precisao": metricas["precisao"],
                    "revocacao": metricas["revocacao"],
                    "positivos": int((y == 1).sum()),
                    "modelo": nome,
                }
                if verbose:
                    print(_("  {classe:<6} {posicao:<7} {kernel:<11} acc "
                            "{acuracia:5.2f}%  f1 {f1:5.2f}%",
                            classe=classe,
                            posicao=posicao,
                            kernel=kernel,
                            acuracia=metricas['acuracia'] * 100,
                            f1=metricas['f1'] * 100), flush=True)

    # Reaproveita os .model originais de JPEG e PNG.
    for classe in REAPROVEITADAS:
        origem = ORIGINAIS.get(classe)
        if not origem or not os.path.isdir(origem):
            resumo["reaproveitadas"][classe] = "origem nao encontrada"
            continue
        for posicao in POSICOES:
            src = os.path.join(origem, f"{posicao}_histo_system_dejavu.model")
            if os.path.exists(src):
                dst = os.path.join(outdir, f"{posicao}_poly_{classe}.model")
                shutil.copyfile(src, dst)
        resumo["reaproveitadas"][classe] = "copiado do mestrado"
        if verbose:
            print(_("  {classe:<6} reaproveitado do mestrado", classe=classe), flush=True)

    with open(os.path.join(outdir, "svm16_relatorio.json"), "w",
              encoding="utf-8") as fh:
        json.dump(resumo, fh, indent=2, ensure_ascii=False)
    return resumo


def ler_model(caminho: str) -> dict:
    """Le um .model binario (linear ou polinomial) para avaliar em lote."""
    cab, coef, linhas, sv = {}, [], [], False
    with open(caminho, encoding="ascii") as fh:
        for linha in fh:
            if sv:
                p = linha.split()
                coef.append(float(p[0]))
                linhas.append(p[1:])
            elif linha.strip() == "SV":
                sv = True
            else:
                k, __, v = linha.partition(" ")
                cab[k] = v.strip()
    V = np.zeros((len(linhas), 256))
    for i, p in enumerate(linhas):
        for x in p:
            j, __, v = x.partition(":")
            V[i, int(j) - 1] = float(v)
    s = 1.0 if int(cab["label"].split()[0]) == 1 else -1.0
    return {"coef": s * np.array(coef), "V": V, "rho": s * float(cab["rho"]),
            "poly": cab["kernel_type"] == "polynomial",
            "gamma": float(cab.get("gamma", 1)),
            "coef0": float(cab.get("coef0", 0)),
            "degree": int(cab.get("degree", 3))}


def margem_svm(m: dict, H: np.ndarray) -> np.ndarray:
    K = H @ m["V"].T
    if m["poly"]:
        K = (m["gamma"] * K + m["coef0"]) ** m["degree"]
    return K @ m["coef"] - m["rho"]


def carregar_banco(modelos_dir: str):
    """Carrega o banco de 16 SVM a partir de <modelos_dir>/svm, ou None."""
    pasta = os.path.join(modelos_dir, "svm")
    if not os.path.exists(os.path.join(pasta, "manifesto.json")):
        return None
    try:
        banco = BancoSVM(pasta)
        extra = os.path.join(modelos_dir, "cxc")   # extensoes alem das 16
        if os.path.exists(os.path.join(extra, "manifesto.json")):
            banco.acrescentar(extra)
        return banco
    except (OSError, ImportError, KeyError):
        return None


# --- uso no carver: decisao um-contra-todos, a logica do detector.c --------
class BancoSVM:
    """Carrega os 16 SVM binarios e decide a classe no estilo do mestrado.

    O detector.c roda um SVM por classe (dejavu-JPEG, dejavu-PNG, ...), cada
    um respondendo alvo-vs-contra-classe sobre o histograma do cluster. Aqui
    o mesmo banco atende as 16 de uma vez: para um cluster candidato de uma
    familia ambigua, pergunta a cada SVM da familia "e voce?" e fica com o
    que responde alvo com a maior margem de decisao.
    """

    def __init__(self, outdir: str):
        self.modelos = {}      # (classe, posicao) -> modelo
        self.acrescentar(outdir)

    def acrescentar(self, outdir: str):
        """Le os .model de uma pasta; quem ja foi carregado nao e trocado."""
        with open(os.path.join(outdir, "manifesto.json"),
                  encoding="utf-8") as fh:
            manifesto = json.load(fh)["classes"]
        for classe, posicoes in manifesto.items():
            for posicao, info in posicoes.items():
                if (classe, posicao) in self.modelos:
                    continue
                caminho = os.path.join(outdir, info["arquivo"])
                if not os.path.exists(caminho):
                    continue
                self.modelos[(classe, posicao)] = ler_model(caminho)

    def _margem_alvo(self, classe: str, posicao: str, buf: bytes):
        """Margem de decisao para o alvo; None se nao houver modelo."""
        m = self.modelos.get((classe, posicao))
        if not m:
            return None
        return float(margem_svm(m, features.histo(buf)[None].astype(np.float64))[0])

    def classificar(self, buf: bytes, posicao: str, permitidas):
        """(classe, margem) da classe alvo mais confiante, ou (None, 0).

        Positivo = a favor do alvo; negativo = contra-classe. Escolhe a maior
        margem positiva entre as classes permitidas -- e o um-contra-todos do
        mestrado, resolvendo empate pela distancia ao hiperplano.
        """
        melhor, margem = None, 0.0
        for classe in permitidas:
            m = self._margem_alvo(classe, posicao, buf)
            if m is not None and m > margem:
                melhor, margem = classe, m
        return melhor, margem

"""
Treino das maquinas de aprendizado do DF2.

O Dejavu 1.0 carrega oito modelos libsvm binarios (detector.c):
cabecalho/rodape x histograma/bruto x biclasse/oneclass. Cada modelo
responde uma pergunta de sim ou nao: "este cluster e da classe alvo?".
Com duas extensoes isso bastava.

Com 16 classes a pergunta muda: "de QUAL das 16 classes este cluster e?".
Por isso aqui os modelos sao multiclasse, com 17 saidas (as 16 classes da
Tabela 1 mais NEG, o cluster que nao inicia nem encerra arquivo nenhum).

Tres modelos, na mesma divisao das etapas em MATLAB do mestrado
(stage_3_Neural_Networks_Header e _Footer), mais um terceiro:

  cabecalho -- decide se um cluster inicia arquivo, e de que classe
  rodape    -- decide se um cluster encerra arquivo, e de que classe
  corpo     -- decide a classe de um cluster qualquer do meio do arquivo.
               Nao existe no Dejavu 1.0. E o que permite recuperar arquivo
               cujo cluster de cabecalho foi destruido, quando nao ha
               numero magico nenhum para procurar.
"""

from __future__ import annotations

import json
import os
import time

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from . import features, formats
from .idioma import _

PARTS = ("header", "footer", "body")


def _estimator(kind: str, seed: int):
    """Rede neural (tese) ou SVM polinomial (o mesmo do Dejavu 1.0)."""
    if kind == "mlp":
        clf = MLPClassifier(hidden_layer_sizes=(256, 128), activation="relu",
                            solver="adam", alpha=1e-4, batch_size=256,
                            learning_rate_init=1e-3, max_iter=120,
                            early_stopping=True, n_iter_no_change=8,
                            validation_fraction=0.1, random_state=seed)
    elif kind == "svm":
        # Mesma configuracao dos .model do Dejavu: C-SVC, kernel polinomial
        # de grau 3, gamma 1, coef0 0.
        clf = SVC(C=1.0, kernel="poly", degree=3, gamma=1.0, coef0=0.0,
                  cache_size=1000, random_state=seed)
    else:
        raise ValueError(_("estimador desconhecido: {kind}", kind=kind))
    return make_pipeline(StandardScaler(), clf)


def build_xy(data: dict, part: str, mode: str, seed: int = 1):
    """Matriz de atributos e rotulos de uma das tres perguntas.

    Para cabecalho e rodape, os clusters do meio entram como NEG: sao a
    contra-classe, o equivalente multiclasse do 'CounterClass' usado nos
    experimentos do mestrado.
    """
    rng = np.random.default_rng(seed)
    if part == "body":
        X_src, y = data["body"], data["y_body"].astype(np.int16)
    else:
        key = "head" if part == "header" else "foot"
        pos, y_pos = data[key], data[f"y_{key}"].astype(np.int16)
        neg_pool = data["body"]
        n_neg = min(len(neg_pool), len(pos))
        idx = rng.choice(len(neg_pool), size=n_neg, replace=False)
        X_src = np.concatenate([pos, neg_pool[idx]])
        y = np.concatenate([y_pos,
                            np.full(n_neg, formats.NEG_LABEL, dtype=np.int16)])

    X = np.empty((len(X_src), features.LENGTH[mode]), dtype=np.float32)
    for i, row in enumerate(X_src):
        X[i] = features.vector(row.tobytes(), mode)
    return X, y


def _names(labels) -> list[str]:
    inv = {v: k for k, v in formats.LABEL.items()}
    inv[formats.NEG_LABEL] = formats.NEG
    return [inv[int(l)] for l in labels]


def cross_validate(X, y, kind: str, folds: int, seed: int = 1) -> dict:
    """Validacao cruzada estratificada, no mesmo formato do mestrado."""
    skf = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    accs, y_true_all, y_pred_all = [], [], []
    for k, (tr, te) in enumerate(skf.split(X, y), 1):
        est = _estimator(kind, seed + k)
        est.fit(X[tr], y[tr])
        pred = est.predict(X[te])
        accs.append(float((pred == y[te]).mean()))
        y_true_all.append(y[te])
        y_pred_all.append(pred)
        print(_("      fold {k}/{folds}: acuracia {accs:.2f}%",
                k=k, folds=folds, accs=accs[-1] * 100), flush=True)
    y_true = np.concatenate(y_true_all)
    y_pred = np.concatenate(y_pred_all)
    labels = sorted(set(y.tolist()))
    return {
        "acuracia_media": float(np.mean(accs)),
        "acuracia_desvio": float(np.std(accs)),
        "acuracia_folds": accs,
        "relatorio": classification_report(
            y_true, y_pred, labels=labels, target_names=_names(labels),
            output_dict=True, zero_division=0),
        "confusao": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "classes": _names(labels),
    }


def train(datadir: str, outdir: str, mode: str = "ext", kind: str = "mlp",
          folds: int = 10, parts=PARTS, seed: int = 1) -> dict:
    """Treina os modelos, valida e grava em outdir."""
    import joblib

    from . import corpus
    data = corpus.load(datadir)
    os.makedirs(outdir, exist_ok=True)
    resumo = {}

    for part in parts:
        print(_("\n[{part}] montando atributos ({mode})...",
                part=part, mode=mode), flush=True)
        X, y = build_xy(data, part, mode, seed)
        print(_("   {x} amostras, {shape} atributos, {set} classes",
                x=len(X), shape=X.shape[1], set=len(set(y.tolist()))), flush=True)

        info = {"amostras": int(len(X)), "atributos": int(X.shape[1])}
        if folds and folds > 1:
            print(_("   validacao cruzada {folds}-fold ({kind})...",
                    folds=folds, kind=kind), flush=True)
            t0 = time.time()
            info.update(cross_validate(X, y, kind, folds, seed))
            info["tempo_validacao_s"] = round(time.time() - t0, 1)
            print(_("   >> acuracia {acuracia_media:.2f}% (+/- "
                    "{acuracia_desvio:.2f})",
                    acuracia_media=info['acuracia_media'] * 100,
                    acuracia_desvio=info['acuracia_desvio'] * 100), flush=True)

        print(_("   treino final ({kind})...", kind=kind), flush=True)
        t0 = time.time()
        est = _estimator(kind, seed)
        est.fit(X, y)
        info["tempo_treino_s"] = round(time.time() - t0, 1)

        path = os.path.join(outdir, f"{part}_{mode}_{kind}.joblib")
        joblib.dump({"estimator": est, "mode": mode, "part": part,
                     "kind": kind, "classes": est.classes_.tolist()}, path)
        info["modelo"] = os.path.basename(path)
        resumo[part] = info

    with open(os.path.join(outdir, f"relatorio_{mode}_{kind}.json"), "w",
              encoding="utf-8") as fh:
        json.dump(resumo, fh, indent=2, ensure_ascii=False)
    return resumo


def build_xy_bruto(data: dict, part: str, seed: int = 1):
    """Como build_xy, mas devolve tambem os clusters crus.

    O Transformer le os bytes em ordem, entao precisa do cluster inteiro --
    nao do histograma.
    """
    rng = np.random.default_rng(seed)
    if part == "body":
        X_src, y = data["body"], data["y_body"].astype(np.int16)
    else:
        key = "head" if part == "header" else "foot"
        pos, y_pos = data[key], data[f"y_{key}"].astype(np.int16)
        neg_pool = data["body"]
        n_neg = min(len(neg_pool), len(pos))
        idx = rng.choice(len(neg_pool), size=n_neg, replace=False)
        X_src = np.concatenate([pos, neg_pool[idx]])
        y = np.concatenate([y_pos,
                            np.full(n_neg, formats.NEG_LABEL, dtype=np.int16)])
    return np.ascontiguousarray(X_src), y


def treinar_cascata(datadir: str, outdir: str, part: str = "header",
                    mode: str = "ext", epocas: int = 8,
                    limiar: float = 0.85, seed: int = 1) -> dict:
    """Treina a camada 3 e mede o ganho real da cascata.

    A comparacao e feita na MESMA divisao: o MLP e retreinado so com o
    trecho de treino, para que o numero dele nao venha contaminado pelo
    conjunto de teste.
    """
    from sklearn.model_selection import train_test_split

    from . import corpus, transformer as tf

    if not tf.TORCH:
        raise RuntimeError(_("PyTorch nao esta instalado"))
    os.makedirs(outdir, exist_ok=True)
    data = corpus.load(datadir)

    Xb, y = build_xy_bruto(data, part, seed)
    tr, te = train_test_split(np.arange(len(y)), test_size=0.2,
                              stratify=y, random_state=seed)
    print(_("[{part}] {tr} treino, {te} teste, {set} classes",
            part=part, tr=len(tr), te=len(te), set=len(set(y.tolist()))), flush=True)

    # --- camada 2, retreinada so no trecho de treino --------------------
    print(_("   camada 2 (MLP sobre histograma)..."), flush=True)
    X2 = np.empty((len(y), features.LENGTH[mode]), dtype=np.float32)
    for i, row in enumerate(Xb):
        X2[i] = features.vector(row.tobytes(), mode)
    mlp = _estimator("mlp", seed)
    t0 = time.time()
    mlp.fit(X2[tr], y[tr])
    P2 = mlp.predict_proba(X2[te])
    classes2 = mlp.classes_
    pred2 = classes2[P2.argmax(axis=1)]
    conf2 = P2.max(axis=1)
    acc2 = float((pred2 == y[te]).mean())
    print(_("   camada 2: {acc2:.2f}%  ({t0:.0f}s)",
            acc2=acc2 * 100, t0=time.time() - t0),
          flush=True)

    # --- camada 3 --------------------------------------------------------
    classes_tr = sorted(set(y.tolist()))
    mapa = {c: i for i, c in enumerate(classes_tr)}
    y_tf = np.array([mapa[int(v)] for v in y], dtype=np.int64)
    print(_("   camada 3 (Transformer de bytes), {epocas} epocas...",
            epocas=epocas), flush=True)
    modelo, __ = tf.treinar(Xb[tr], y_tf[tr], len(classes_tr), epocas=epocas,
                           semente=seed)
    t0 = time.time()
    P3 = tf.prever(modelo, Xb[te])
    ms_por_cluster = (time.time() - t0) / max(len(te), 1) * 1000
    pred3 = np.array([classes_tr[i] for i in P3.argmax(axis=1)])
    acc3 = float((pred3 == y[te]).mean())
    print(_("   camada 3: {acc3:.2f}%  ({ms_por_cluster:.2f} ms/cluster)",
            acc3=acc3 * 100, ms_por_cluster=ms_por_cluster),
          flush=True)

    # --- cascata ---------------------------------------------------------
    duvida = conf2 < limiar
    predc = pred2.copy()
    predc[duvida] = pred3[duvida]
    accc = float((predc == y[te]).mean())
    fracao = float(duvida.mean())
    print(_("   cascata : {accc:.2f}%  escalando {fracao:.1f}% dos clusters",
            accc=accc * 100, fracao=fracao * 100), flush=True)

    inv = {v: k for k, v in formats.LABEL.items()}
    inv[formats.NEG_LABEL] = formats.NEG
    alvo = [inv[int(c)] for c in classes_tr]
    rel = {}
    for nome, pred in (("camada2", pred2), ("camada3", pred3),
                       ("cascata", predc)):
        rel[nome] = classification_report(
            y[te], pred, labels=classes_tr, target_names=alvo,
            output_dict=True, zero_division=0)

    caminho = os.path.join(outdir, f"{part}_transformer.pt")
    tf.salvar(modelo, alvo, caminho)

    resumo = {"parte": part, "limiar": limiar,
              "acuracia_camada2": acc2, "acuracia_camada3": acc3,
              "acuracia_cascata": accc, "fracao_escalada": fracao,
              "ms_por_cluster_camada3": ms_por_cluster,
              "modelo": os.path.basename(caminho), "relatorio": rel,
              "amostras_teste": int(len(te))}
    with open(os.path.join(outdir, f"cascata_{part}.json"), "w",
              encoding="utf-8") as fh:
        json.dump(resumo, fh, indent=2, ensure_ascii=False)
    return resumo


def configuracoes_disponiveis(outdir: str) -> list[dict]:
    """Combinacoes de atributo e modelo que tem modelo treinado no disco.

    Sem isso a interface oferece opcoes vazias: o usuario escolhe SVM, nao
    existe arquivo, e a ferramenta cai silenciosamente no caminho sem
    aprendizado. Melhor so mostrar o que existe.
    """
    achados = []
    # SVM binario um-contra-todos (linha do mestrado): detectado pelo
    # manifesto, nao por arquivos .joblib.
    if os.path.exists(os.path.join(outdir, "svm", "manifesto.json")):
        try:
            with open(os.path.join(outdir, "svm", "manifesto.json"),
                      encoding="utf-8") as fh:
                man = json.load(fh)["classes"]
            accs = [i["acuracia"] for v in man.values() for i in v.values()
                    if i.get("acuracia") is not None]
            achados.append({"fex": "histo", "modelo": "svm",
                            "partes": ["header", "footer"],
                            "acuracia_media": sum(accs) / len(accs)
                            if accs else None})
        except (OSError, json.JSONDecodeError, KeyError):
            pass
    for mode in ("ext", "histo", "raw"):
        for kind in ("mlp",):
            partes = {p: os.path.join(outdir, f"{p}_{mode}_{kind}.joblib")
                      for p in PARTS}
            presentes = {p: c for p, c in partes.items() if os.path.exists(c)}
            if not presentes:
                continue
            acuracia = None
            rel = os.path.join(outdir, f"relatorio_{mode}_{kind}.json")
            if os.path.exists(rel):
                try:
                    with open(rel, encoding="utf-8") as fh:
                        d = json.load(fh)
                    vals = [v["acuracia_media"] for v in d.values()
                            if isinstance(v, dict) and "acuracia_media" in v]
                    if vals:
                        acuracia = sum(vals) / len(vals)
                except (OSError, json.JSONDecodeError, TypeError):
                    pass
            achados.append({"fex": mode, "modelo": kind,
                            "partes": sorted(presentes),
                            "acuracia_media": acuracia})
    return achados


def melhor_configuracao(outdir: str) -> dict | None:
    """A configuracao com melhor acuracia medida entre as disponiveis.

    Criterio: primeiro quantas das tres redes existem, depois a acuracia
    media relatada na validacao cruzada. Empate resolve por ordem de
    preferencia (ext antes de histo).
    """
    achados = configuracoes_disponiveis(outdir)
    if not achados:
        return None
    # O SVM binario um-contra-todos tem acuracia mais alta por ser tarefa
    # mais facil que o multiclasse -- nao e comparavel. Fica fora da escolha
    # automatica (continua disponivel como opcao manual); o padrao honesto e
    # o MLP multiclasse.
    multiclasse = [c for c in achados if c["modelo"] != "svm"] or achados
    ordem = {"ext": 0, "histo": 1, "raw": 2}
    return max(multiclasse, key=lambda c: (len(c["partes"]),
                                           c["acuracia_media"] or 0.0,
                                           -ordem.get(c["fex"], 9)))


def load_models(outdir: str, mode: str = "ext", kind: str = "mlp") -> dict:
    """Carrega os modelos gravados por train(). Ausentes viram None.

    Com extensao nova aprovada (comando nova-extensao), usa as redes de
    <outdir>/com_extensoes, que reconhecem as 16 classes e as novas.
    """
    import joblib

    from . import extensoes
    if mode == "ext" and kind == "mlp" and \
            os.path.abspath(outdir) == os.path.abspath(extensoes.MODELOS) and \
            extensoes.redes_ativas():
        outdir = extensoes.MODELOS_EXT
    out = {}
    for part in PARTS:
        path = os.path.join(outdir, f"{part}_{mode}_{kind}.joblib")
        out[part] = joblib.load(path) if os.path.exists(path) else None
    return out

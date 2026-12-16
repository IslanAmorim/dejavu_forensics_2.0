"""O .model exportado tem de dar a mesma resposta no scikit-learn, no libsvm
(o que o detector.c usa) e na leitura em lote; a MLP gravada, a mesma do
scikit-learn. Dados sinteticos: nao depende da base.

    python testes/teste_classe_contraclasse.py
"""
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dejavu_forensics import classe_contraclasse as cc   # noqa: E402
from dejavu_forensics import features, formats           # noqa: E402

r = np.random.default_rng(1)


def classe(baixo, alto, n):
    return features.matrix([r.integers(baixo, alto, 4096, dtype=np.uint8).tobytes()
                            for _ in range(n)], "ext")


nomes = [c for c in formats.CLASSES][:3]
base = {c: {p: classe(20 * i, 140 + 20 * i, 120) for p in cc.POSICOES}
        for i, c in enumerate(nomes)}
div = cc.separar(base)
# nenhum arquivo dos dois lados
for c in nomes:
    tr, te = cc.dividir(120, formats.LABEL[c])
    assert not set(tr) & set(te) and len(tr) + len(te) == 120
res = [cc.treinar_um(div, c, p) for c in nomes for p in cc.POSICOES]
with tempfile.TemporaryDirectory() as t:
    pasta = os.path.join(t, "cxc")
    cc.gravar(res[:4], pasta)
    cc.gravar(res[4:], pasta, acrescentar=True)
    b = cc.Banco(pasta)
    assert b.classes == nomes
    try:
        from libsvm.svmutil import svm_load_model, svm_predict
    except ImportError:
        svm_load_model = None
    for x in res:
        c, p = x["classe"], x["posicao"]
        E = np.concatenate([div[k]["te"][p] for k in nomes])
        H = cc.contagem(E)
        sk = x["_svm"].predict(H)
        lote = np.where(b.svm(c, p, E) > 0, cc.ALVO, cc.CONTRA)
        assert (sk == lote).all(), (c, p)
        if svm_load_model:
            m = svm_load_model(os.path.join(
                pasta, b.manifesto["classes"][c][p]["arquivo"]))
            lib = np.array(svm_predict([0] * len(H), H.tolist(), m, "-q")[0])
            assert (sk == lib).all(), (c, p)
        pr = x["_mlp"].predict_proba(E)[:, 0]
        assert np.abs(pr - b.mlp_prob(c, p, E)).max() < 1e-4, (c, p)
    # tirar uma classe (remover extensao criada): so ela sai
    assert cc.tirar(nomes[2], pasta) and not cc.tirar(nomes[2], pasta)
    b2 = cc.Banco(pasta)
    assert b2.classes == nomes[:2]
    assert not [k for k in b2.mlp if k.split("__")[1] == nomes[2]]
    assert not [f for f in os.listdir(pasta) if f.endswith(f"_{nomes[2]}.model")]
    for x in res[:4]:
        c, p = x["classe"], x["posicao"]
        E = div[c]["te"][p]
        assert (b2.svm(c, p, E) == b.svm(c, p, E)).all()
        assert (b2.mlp_prob(c, p, E) == b.mlp_prob(c, p, E)).all()
print("ok: .model igual no scikit-learn e em lote; MLP igual; tirar classe ok;",
      "libsvm igual" if svm_load_model else "libsvm nao instalado (nao conferido)")

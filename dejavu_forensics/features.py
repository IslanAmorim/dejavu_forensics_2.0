"""
Extracao de atributos do cluster.

O Dejavu 1.0 oferece dois modos (parametro -fex do main.c):

  histo -- histograma de 256 bins com a contagem CRUA dos valores de byte,
           montado em DEJAVU_detector_tst_jpeg_svm_histo(). Mantido aqui
           identico, para que os resultados continuem comparaveis com os
           do mestrado e para que os modelos exportados sirvam ao C.

  raw   -- os proprios bytes do cluster como atributos. No C o vetor e
           NODE features[513], ou seja, so comporta cluster de 512 bytes;
           as imagens FAT32 desta pesquisa usam cluster de 4096. Por isso
           o modo raw aqui trunca explicitamente em RAW_LEN em vez de
           estourar o vetor.

  ext   -- modo desta tese: histograma normalizado + 10 medidas estatisticas.
           A normalizacao torna o vetor independente do tamanho do cluster,
           e as medidas extras separam containers que tem histograma
           parecido (todo OOXML e ZIP desinflado, logo quase uniforme).
"""

from __future__ import annotations

import numpy as np

RAW_LEN = 512
HISTO_LEN = 256
EXT_LEN = 266
MODES = ("histo", "raw", "ext")


def _counts(buf: bytes) -> np.ndarray:
    a = np.frombuffer(buf, dtype=np.uint8)
    return np.bincount(a, minlength=256).astype(np.float64)


def histo(buf: bytes) -> np.ndarray:
    """256 contagens cruas -- igual ao h[] do detector.c."""
    return _counts(buf)


def raw(buf: bytes) -> np.ndarray:
    """Os RAW_LEN primeiros bytes como atributos."""
    v = np.zeros(RAW_LEN, dtype=np.float64)
    a = np.frombuffer(buf[:RAW_LEN], dtype=np.uint8)
    v[:len(a)] = a
    return v


def extended(buf: bytes) -> np.ndarray:
    """Histograma normalizado (256) + 10 medidas. Modo da tese."""
    a = np.frombuffer(buf, dtype=np.uint8)
    n = max(len(a), 1)
    c = _counts(buf)
    p = c / n

    nz = p[p > 0]
    entropy = float(-(nz * np.log2(nz)).sum()) / 8.0      # 0..1
    mean = float(a.mean()) / 255.0 if len(a) else 0.0
    std = float(a.std()) / 128.0 if len(a) else 0.0
    printable = float(((a >= 32) & (a < 127)).sum() + np.isin(a, (9, 10, 13)).sum()) / n
    nulls = float(c[0]) / n
    high = float(c[128:].sum()) / n
    unique = float((c > 0).sum()) / 256.0
    delta = float(np.abs(np.diff(a.astype(np.int16))).mean()) / 255.0 if len(a) > 1 else 0.0

    # Maior sequencia de zeros: separa slack e areas nao usadas de dados reais.
    iszero = (a == 0).astype(np.int8)
    if iszero.any():
        d = np.diff(np.concatenate(([0], iszero, [0])))
        runs = np.flatnonzero(d == -1) - np.flatnonzero(d == 1)
        zrun = float(runs.max()) / n
    else:
        zrun = 0.0
    # Densidade de ASCII imprimivel na cauda: revela slack zerado no rodape.
    tail = a[-256:] if len(a) >= 256 else a
    tail_zero = float((tail == 0).sum()) / max(len(tail), 1)

    return np.concatenate([p, [entropy, mean, std, printable, nulls,
                               high, unique, delta, zrun, tail_zero]])


_FN = {"histo": histo, "raw": raw, "ext": extended}
LENGTH = {"histo": HISTO_LEN, "raw": RAW_LEN, "ext": EXT_LEN}


def vector(buf: bytes, mode: str = "ext") -> np.ndarray:
    """Vetor de atributos de um cluster no modo pedido."""
    return _FN[mode](buf)


def _ext_bloco(A: np.ndarray) -> np.ndarray:
    """extended() de varios clusters de mesmo tamanho de uma vez (n, L) uint8.

    Mesmo resultado de extended() linha a linha (ver testes), sem laco em
    Python: e o gargalo da varredura quando a rede e consultada em sequencia.
    """
    n, L = A.shape
    desl = (np.arange(n, dtype=np.int32) * 256)[:, None]
    c = np.bincount((A.astype(np.int32) + desl).ravel(),
                    minlength=256 * n).reshape(n, 256).astype(np.float64)
    p = c / L
    with np.errstate(divide="ignore", invalid="ignore"):
        ent = -np.nansum(np.where(p > 0, p * np.log2(p), 0.0), axis=1) / 8.0
    v = np.arange(256, dtype=np.float64)
    media = p @ v
    var = np.maximum(p @ (v * v) - media * media, 0.0)
    imprimivel = (c[:, 32:127].sum(1) + c[:, 9] + c[:, 10] + c[:, 13]) / L
    delta = np.abs(np.diff(A.astype(np.int16), axis=1)).mean(1) / 255.0
    # Maior sequencia de zeros: distancia ate o ultimo byte nao nulo.
    pos = np.arange(1, L + 1, dtype=np.int32)
    ult = np.maximum.accumulate(np.where(A != 0, pos, 0), axis=1)
    zrun = (pos - ult).max(1) / L
    cauda = (A[:, -256:] == 0).sum(1) / min(L, 256)
    return np.concatenate([p, np.stack(
        [ent, media / 255.0, np.sqrt(var) / 128.0, imprimivel, p[:, 0],
         c[:, 128:].sum(1) / L, (c > 0).sum(1) / 256.0, delta, zrun, cauda],
        axis=1)], axis=1).astype(np.float32)


def matrix(bufs, mode: str = "ext") -> np.ndarray:
    """Empilha os vetores de varios clusters."""
    bufs = list(bufs)
    out = np.empty((len(bufs), LENGTH[mode]), dtype=np.float32)
    if mode == "ext" and bufs and len(bufs[0]) > 256 and             all(len(b) == len(bufs[0]) for b in bufs):
        for i in range(0, len(bufs), 512):
            lote = bufs[i:i + 512]
            A = np.frombuffer(b"".join(lote), dtype=np.uint8)
            out[i:i + len(lote)] = _ext_bloco(A.reshape(len(lote), -1))
        return out
    for i, b in enumerate(bufs):
        out[i] = _FN[mode](b)
    return out

"""O extrator em lote tem de dar o mesmo que o cluster a cluster."""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dejavu_forensics import features
r = np.random.default_rng(0)
X = [r.integers(0, 256, 4096, dtype=np.uint8) for _ in range(40)]
X += [np.zeros(4096, np.uint8), np.full(4096, 255, np.uint8), np.full(4096, 1, np.uint8)]
for _ in range(60):
    a = r.integers(0, 256, 4096, dtype=np.uint8); i = int(r.integers(0, 4096)); a[i:] = 0
    b = r.integers(0, 4, 4096, dtype=np.uint8) * r.integers(32, 120, dtype=np.uint8); X += [a, b]
bufs = [x.tobytes() for x in X]
a = features.matrix(bufs); b = np.array([features.extended(x) for x in bufs], dtype=np.float32)
assert np.abs(a - b).max() < 1e-5, np.abs(a - b).max()
print("ok: lote == cluster a cluster, diferenca maxima", float(np.abs(a - b).max()))

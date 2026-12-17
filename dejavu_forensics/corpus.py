"""
Montagem do conjunto de treino a partir da base autoral de 16 mil arquivos.

Os arquivos da base estao gravados com o nome trocado pelo hash e SEM
extensao -- exatamente como sairiam de uma particao formatada. A classe de
cada um e recuperada por formats.deep_label(), que le a estrutura interna
do arquivo. E essa a verdade de referencia usada para treinar a rede.

De cada arquivo saem tres tipos de amostra, na mesma granularidade que o
carver enxerga no disco (cluster de 4096 bytes da particao FAT32 usada nos
experimentos):

  cabecalho -- primeiro cluster do arquivo
  rodape    -- ultimo cluster, com o resto preenchido de zero (o dispositivo
               foi esterilizado com wipe antes do experimento, entao o slack
               do ultimo cluster e zero)
  corpo     -- clusters do meio, sorteados

Os clusters ficam gravados em bruto no .npz. Assim a extracao de atributos
(histo/raw/ext) pode ser refeita quantas vezes for preciso sem reler os
2,4 GB da base.
"""

from __future__ import annotations

import csv
import os
import sys

import numpy as np

from . import formats
from .idioma import _

CLUSTER = 4096
MAX_READ = 64 << 20          # teto por arquivo, protege contra base suja
BODY_PER_FILE = 3


def _clusters_of(data: bytes) -> tuple[bytes, bytes, list[bytes]]:
    """(cabecalho, rodape, corpos) de um arquivo, em clusters de CLUSTER."""
    n = len(data)
    head = data[:CLUSTER].ljust(CLUSTER, b"\x00")

    start = (n // CLUSTER) * CLUSTER
    if start >= n:                       # multiplo exato: ultimo cluster cheio
        start = max(n - CLUSTER, 0)
    foot = data[start:start + CLUSTER].ljust(CLUSTER, b"\x00")

    total = n // CLUSTER
    bodies = []
    if total > 2:
        rng = np.random.default_rng(n)   # deterministico por arquivo
        for i in rng.choice(np.arange(1, total), size=min(BODY_PER_FILE, total - 1),
                            replace=False):
            bodies.append(data[i * CLUSTER:(i + 1) * CLUSTER].ljust(CLUSTER, b"\x00"))
    return head, foot, bodies


def label_corpus(base: str, verbose: bool = True):
    """Rotula a base inteira. Devolve (registros, contagem_por_classe)."""
    names = sorted(os.listdir(base))
    rows, tally = [], {}
    for i, name in enumerate(names):
        path = os.path.join(base, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as fh:
                data = fh.read(MAX_READ)
        except OSError:
            continue
        lab = formats.deep_label(data)
        cls, ext = lab if lab else ("DESCONHECIDO", "")
        rows.append({"arquivo": name, "classe": cls, "extensao": ext,
                     "tamanho": len(data)})
        tally[cls] = tally.get(cls, 0) + 1
        if verbose and (i + 1) % 2000 == 0:
            print(_("  {i}/{names} rotulados", i=i + 1, names=len(names)), file=sys.stderr, flush=True)
    return rows, tally


def build(base: str, outdir: str, verbose: bool = True) -> dict:
    """Rotula a base e grava clusters.npz + rotulos.csv em outdir."""
    os.makedirs(outdir, exist_ok=True)
    names = sorted(os.listdir(base))

    heads, foots, bodies = [], [], []
    y_head, y_foot, y_body = [], [], []
    rows, tally = [], {}

    for i, name in enumerate(names):
        path = os.path.join(base, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as fh:
                data = fh.read(MAX_READ)
        except OSError:
            continue
        if len(data) < 64:
            continue

        lab = formats.deep_label(data)
        cls, ext = lab if lab else ("DESCONHECIDO", "")
        rows.append({"arquivo": name, "classe": cls, "extensao": ext,
                     "tamanho": len(data)})
        tally[cls] = tally.get(cls, 0) + 1
        if cls == "DESCONHECIDO":
            continue

        label = formats.LABEL[cls]
        head, foot, mids = _clusters_of(data)
        heads.append(head)
        y_head.append(label)
        foots.append(foot)
        y_foot.append(label)
        for m in mids:
            bodies.append(m)
            y_body.append(label)

        if verbose and (i + 1) % 2000 == 0:
            print(_("  {i}/{names} processados", i=i + 1, names=len(names)), file=sys.stderr, flush=True)

    def stack(bufs):
        if not bufs:
            return np.zeros((0, CLUSTER), dtype=np.uint8)
        return np.frombuffer(b"".join(bufs), dtype=np.uint8).reshape(len(bufs), CLUSTER)

    npz = os.path.join(outdir, "clusters.npz")
    np.savez_compressed(
        npz,
        head=stack(heads), y_head=np.array(y_head, dtype=np.int16),
        foot=stack(foots), y_foot=np.array(y_foot, dtype=np.int16),
        body=stack(bodies), y_body=np.array(y_body, dtype=np.int16),
    )

    csv_path = os.path.join(outdir, "rotulos.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["arquivo", "classe", "extensao", "tamanho"])
        w.writeheader()
        w.writerows(rows)

    return {"npz": npz, "csv": csv_path, "tally": tally,
            "n_head": len(heads), "n_foot": len(foots), "n_body": len(bodies)}


def load(outdir: str) -> dict:
    """Carrega clusters.npz gravado por build()."""
    d = np.load(os.path.join(outdir, "clusters.npz"))
    return {k: d[k] for k in d.files}


def carregar_atributos(outdir: str, mode: str = "ext") -> dict:
    """Atributos (X_head, y_head, X_foot, y_foot, X_body, y_body).

    O clusters.npz guarda os bytes crus de cada cluster -- e a base autoral
    tem e-mails e documentos reais, entao ele NAO pode ser distribuido. O
    atributos_<mode>.npz guarda so o vetor de cada cluster (histograma +
    medidas): basta para treinar e medir as redes, e do histograma nao se
    reconstroi o conteudo. Usa o de atributos se existir; senao, calcula.
    """
    p = os.path.join(outdir, f"atributos_{mode}.npz")
    if os.path.exists(p):
        d = np.load(p)
        return {k: d[k] for k in d.files}
    from . import features
    data = load(outdir)
    out = {}
    for k in ("head", "foot", "body"):
        out["X_" + k] = features.matrix([r.tobytes() for r in data[k]], mode)
        out["y_" + k] = data["y_" + k].astype(np.int16)
    return out


def gravar_atributos(outdir: str, mode: str = "ext") -> str:
    """Grava atributos_<mode>.npz a partir do clusters.npz (ver acima)."""
    from . import features
    data = load(outdir)
    at = {}
    for k in ("head", "foot", "body"):
        at["X_" + k] = features.matrix([r.tobytes() for r in data[k]], mode)
        at["y_" + k] = data["y_" + k].astype(np.int16)
    p = os.path.join(outdir, f"atributos_{mode}.npz")
    np.savez_compressed(p, **at)
    return p


def gravar_atributos_reais(outdir: str) -> str:
    """Grava atributos_ext_real.npz: as 16 classes iniciais com a sobra do
    ultimo cluster como ela e no disco (ver delimitador.repor_slack), e nao
    zerada. E o que as redes com extensoes usam; o atributos_ext.npz (zeros)
    fica como esta, para reproduzir os numeros da tese.
    """
    from . import features
    from .delimitador import repor_slack
    data = load(outdir)
    with open(os.path.join(outdir, "rotulos.csv"), encoding="utf-8") as fh:
        tam = [int(r["tamanho"]) for r in csv.DictReader(fh)
               if r["classe"] != "DESCONHECIDO"]
    if len(tam) != len(data["head"]):
        raise ValueError(_("rotulos.csv e clusters.npz nao sao da mesma base"))
    rng = np.random.default_rng(1)
    usado = {"head": lambda n: min(n, CLUSTER),
             "foot": lambda n: n % CLUSTER or CLUSTER,
             "body": lambda n: CLUSTER}
    at = {}
    for k in ("head", "foot", "body"):
        linhas = [r.tobytes() for r in data[k]]
        if k != "body":
            linhas = [repor_slack(r[:usado[k](n)], rng)
                      for r, n in zip(linhas, tam)]
        at["X_" + k] = features.matrix(linhas, "ext").astype(np.float16)
        at["y_" + k] = data["y_" + k].astype(np.int16)
    p = os.path.join(outdir, "atributos_ext_real.npz")
    np.savez_compressed(p, **at)
    return p

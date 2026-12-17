"""
Camada 3 da cascata: Transformer de bytes.

## Por que um modelo de bytes

O histograma de 256 bins -- atributo do Dejavu 1.0 e do DECA -- descarta a
ORDEM dos bytes. Para separar JPEG de PNG isso basta e sobra. Para separar
ODS de ODT nao basta: os dois sao o mesmo container ZIP, com XML
comprimido dentro, e a distribuicao de frequencia dos dois e quase a
mesma. Medido: ODS 72,7% e ODT 83,7% de F1 com a rede de histograma,
contra 100% em PUB e ACCDB.

O que distingue os dois esta na SEQUENCIA -- nos nomes de entrada, na
ordem dos registros, nos padroes do deflate. Um modelo que le bytes em
ordem enxerga isso; um histograma, por definicao, nao.

## Por que nao substituir a rede atual por ele

Porque seria lento. Um Transformer custa ordens de grandeza mais que um
MLP sobre 266 atributos, e o carving faz milhoes de consultas.

Dai a CASCATA:

    camada 1  estrutura do formato      exata, microssegundos, 14/16 classes
    camada 2  MLP sobre histograma      rapida, ~94%, decide a maioria
    camada 3  Transformer de bytes      cara, so nos casos em duvida

A camada 3 so roda quando a camada 2 fica abaixo do limiar de confianca.
Como a duvida e minoria, o custo medio por cluster quase nao muda -- e a
acuracia sobe onde ela era baixa. E a mesma logica da camada 1 sobre a 2:
usar o metodo caro so onde o barato nao resolve.

## Arquitetura

Cluster de 4096 bytes e sequencia longa demais para atencao direta na CPU.
Um tronco convolucional reduz 4096 -> 256 posicoes antes da atencao, que e
o padrao para sequencias longas de bytes:

    bytes (4096) -> embedding 256x32
                 -> Conv1d 32->64,  k=8 s=4   (1024)
                 -> Conv1d 64->128, k=8 s=4   (256)
                 -> Transformer encoder, 2 camadas, 4 cabecas, d=128
                 -> media -> linear -> classes

Cerca de 350 mil parametros: treina na CPU, sem GPU.
"""

from __future__ import annotations

import os
import time

import numpy as np

try:
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset
    TORCH = True
except ImportError:                                  # pragma: no cover
    TORCH = False

from . import formats
from .idioma import _


class BytesTransformer(nn.Module if TORCH else object):
    """Classificador de cluster que le os bytes em ordem."""

    def __init__(self, n_classes: int, d: int = 96, camadas: int = 2,
                 cabecas: int = 4, comprimento: int = 4096,
                 reducao: int = 64):
        super().__init__()
        self.comprimento = comprimento
        self.reducao = reducao
        self.embed = nn.Embedding(256, 32)

        # Tronco convolucional: quantas reducoes de 4 forem precisas para
        # chegar ao numero de posicoes desejado. O custo da atencao cresce
        # com o quadrado das posicoes, entao e aqui que se compra
        # velocidade -- ver a tabela de variantes no README.
        n_conv = max(1, int(round(np.log(reducao) / np.log(4))))
        canais = [32] + [64] * (n_conv - 1) + [d]
        camadas_conv = []
        for i in range(n_conv):
            camadas_conv += [nn.Conv1d(canais[i], canais[i + 1],
                                       kernel_size=8, stride=4, padding=2),
                             nn.GELU()]
        self.tronco = nn.Sequential(*camadas_conv)
        n_pos = comprimento // reducao + 2
        self.pos = nn.Parameter(torch.zeros(1, n_pos, d))
        nn.init.normal_(self.pos, std=0.02)
        camada = nn.TransformerEncoderLayer(
            d_model=d, nhead=cabecas, dim_feedforward=2 * d,
            dropout=0.1, activation="gelu", batch_first=True,
            norm_first=True)
        self.encoder = nn.TransformerEncoder(camada, num_layers=camadas)
        self.norma = nn.LayerNorm(d)
        self.saida = nn.Linear(d, n_classes)

    def forward(self, x):                            # x: (B, L) uint8
        h = self.embed(x.long()).transpose(1, 2)     # (B, 32, L)
        h = self.tronco(h).transpose(1, 2)           # (B, L/16, d)
        h = h + self.pos[:, :h.size(1)]
        h = self.encoder(h)
        return self.saida(self.norma(h.mean(dim=1)))


def _dispositivo():
    return "cuda" if TORCH and torch.cuda.is_available() else "cpu"


def treinar(X: np.ndarray, y: np.ndarray, n_classes: int,
            epocas: int = 8, lote: int = 64, lr: float = 3e-4,
            validacao: float = 0.15, semente: int = 1, verbose: bool = True):
    """Treina o Transformer. X e (n, 4096) uint8; y sao rotulos 0..n-1."""
    if not TORCH:
        raise RuntimeError(_("PyTorch nao esta instalado"))
    torch.manual_seed(semente)
    dev = _dispositivo()

    rng = np.random.default_rng(semente)
    ordem = rng.permutation(len(X))
    corte = int(len(X) * (1 - validacao))
    tr, va = ordem[:corte], ordem[corte:]

    def carregador(idx, embaralha):
        ds = TensorDataset(torch.from_numpy(X[idx]),
                           torch.from_numpy(y[idx].astype(np.int64)))
        return DataLoader(ds, batch_size=lote, shuffle=embaralha)

    modelo = BytesTransformer(n_classes).to(dev)
    otim = torch.optim.AdamW(modelo.parameters(), lr=lr, weight_decay=0.01)
    perda_fn = nn.CrossEntropyLoss()
    melhor = (0.0, None)

    for ep in range(1, epocas + 1):
        modelo.train()
        t0 = time.time()
        soma = 0.0
        for xb, yb in carregador(tr, True):
            xb, yb = xb.to(dev), yb.to(dev)
            otim.zero_grad()
            perda = perda_fn(modelo(xb), yb)
            perda.backward()
            torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0)
            otim.step()
            soma += float(perda) * len(xb)

        modelo.eval()
        certos = 0
        with torch.no_grad():
            for xb, yb in carregador(va, False):
                pred = modelo(xb.to(dev)).argmax(dim=1).cpu()
                certos += int((pred == yb).sum())
        acc = certos / max(len(va), 1)
        if verbose:
            print(_("      epoca {ep}/{epocas}: perda {soma:.4f}  validacao "
                    "{acc:.2f}%  ({t0:.0f}s)",
                    ep=ep,
                    epocas=epocas,
                    soma=soma / len(tr),
                    acc=acc * 100,
                    t0=time.time() - t0),
                  flush=True)
        if acc > melhor[0]:
            melhor = (acc, {k: v.detach().cpu().clone()
                            for k, v in modelo.state_dict().items()})

    if melhor[1]:
        modelo.load_state_dict(melhor[1])
    return modelo, melhor[0]


@torch.no_grad() if TORCH else (lambda f: f)
def prever(modelo, X: np.ndarray, lote: int = 128) -> np.ndarray:
    """Probabilidades (n, n_classes) para clusters crus."""
    dev = _dispositivo()
    modelo.eval().to(dev)
    saida = []
    for i in range(0, len(X), lote):
        xb = torch.from_numpy(X[i:i + lote]).to(dev)
        saida.append(torch.softmax(modelo(xb), dim=1).cpu().numpy())
    return np.concatenate(saida) if saida else np.zeros((0, 1))


def salvar(modelo, classes, caminho: str):
    torch.save({"state_dict": modelo.state_dict(),
                "classes": list(classes),
                "n_classes": len(classes)}, caminho)


def carregar(caminho: str):
    if not TORCH or not os.path.exists(caminho):
        return None, None
    d = torch.load(caminho, map_location="cpu", weights_only=False)
    modelo = BytesTransformer(d["n_classes"])
    modelo.load_state_dict(d["state_dict"])
    modelo.eval()
    return modelo, d["classes"]


# --- a cascata -------------------------------------------------------------
class Cascata:
    """Camada 2 decide; camada 3 e chamada so onde a 2 ficou em duvida.

    `limiar` e a confianca abaixo da qual vale pagar o custo do
    Transformer. Guardando a fracao escalada, a ferramenta consegue
    reportar quanto custou a decisao -- que e o numero que justifica a
    arquitetura.
    """

    def __init__(self, mlp: dict, transformer=None, classes_tr=None,
                 mode: str = "ext", limiar: float = 0.85):
        self.mlp = mlp
        self.transformer = transformer
        self.classes_tr = classes_tr
        self.mode = mode
        self.limiar = limiar
        self.escalados = 0
        self.total = 0

    def classificar(self, clusters: list[bytes]):
        """(classes, confiancas) para uma lista de clusters."""
        from . import evidencia

        P = evidencia.probabilidade_por_cluster(self.mlp, clusters, self.mode)
        inv = {v: k for k, v in formats.LABEL.items()}
        inv[formats.NEG_LABEL] = formats.NEG
        classes_mlp = [inv.get(int(c), formats.NEG)
                       for c in self.mlp["estimator"].classes_]
        idx = P.argmax(axis=1)
        conf = P[np.arange(len(P)), idx]
        saida = [classes_mlp[i] for i in idx]
        self.total += len(clusters)

        if self.transformer is None:
            return saida, conf

        duvida = np.flatnonzero(conf < self.limiar)
        if len(duvida) == 0:
            return saida, conf
        self.escalados += len(duvida)

        X = np.frombuffer(b"".join(clusters[i] for i in duvida),
                          dtype=np.uint8).reshape(len(duvida), -1)
        Q = prever(self.transformer, X)
        for k, i in enumerate(duvida):
            j = int(Q[k].argmax())
            saida[i] = self.classes_tr[j]
            conf[i] = float(Q[k, j])
        return saida, conf

    @property
    def fracao_escalada(self) -> float:
        return self.escalados / self.total if self.total else 0.0

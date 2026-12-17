"""
Autoteste: mede a ferramenta contra uma resposta conhecida.

Monta uma imagem pericial sintetica com arquivos das 16 classes retirados
de uma base real, recupera e confere byte a byte por SHA-256. Como a
resposta certa e conhecida de antemao, o resultado separa erro de
algoritmo de limitacao dos dados -- coisa que uma medicao em imagem real
nao consegue fazer.

O espaco livre e preenchido com ruido aleatorio, nao com zero, porque e
isso que o comando wipe deixa num dispositivo esterilizado. A diferenca
nao e detalhe: com zeros o resultado sai otimista.

Fica dentro do pacote (e nao em testes/) para que a interface grafica
possa rodar o teste e mostrar o resultado ao perito.
"""

from __future__ import annotations

import hashlib
import os
import random
import shutil
import tempfile

from . import carver, formats
from .idioma import _

CLUSTER = 4096


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def montar_imagem(base: str, por_classe: int, destino: str, seed: int = 7,
                  slack: str = "aleatorio", progresso=None):
    """Grava a imagem sintetica. Devolve (gabarito, contagem_por_classe)."""
    rng = random.Random(seed)
    nomes = sorted(os.listdir(base))
    rng.shuffle(nomes)

    escolhidos: dict[str, list] = {c: [] for c in formats.CLASSES}
    for i, nome in enumerate(nomes):
        if all(len(v) >= por_classe for v in escolhidos.values()):
            break
        caminho = os.path.join(base, nome)
        if not os.path.isfile(caminho):
            continue
        try:
            with open(caminho, "rb") as fh:
                dados = fh.read(64 << 20)
        except OSError:
            continue
        rot = formats.deep_label(dados)
        if not rot:
            continue
        cls = rot[0]
        if len(escolhidos[cls]) < por_classe:
            escolhidos[cls].append((nome, dados))
            if progresso:
                total = sum(len(v) for v in escolhidos.values())
                progresso(_("selecionando amostras: {total}/{classes}",
                            total=total,
                            classes=por_classe * len(formats.CLASSES)))

    def enche(n: int) -> bytes:
        if n <= 0:
            return b""
        if slack == "zero":
            return b"\x00" * n
        return bytes(rng.randrange(256) for _ in range(n))

    gabarito = {}
    with open(destino, "wb") as img:
        img.write(b"\x00" * CLUSTER * 4)              # area de metadados
        itens = [(c, n, d) for c, v in escolhidos.items() for n, d in v]
        rng.shuffle(itens)
        for cls, nome, dados in itens:
            gabarito[_sha(dados)] = (cls, nome, len(dados))
            img.write(dados)
            img.write(enche((-len(dados)) % CLUSTER))          # slack
            img.write(enche(CLUSTER * rng.randint(0, 2)))      # intervalo
    return gabarito, {c: len(v) for c, v in escolhidos.items()}


def executar(base: str, por_classe: int = 5, slack: str = "aleatorio",
             models: dict | None = None, mode: str = "ext",
             progresso=None) -> dict:
    """Roda o autoteste completo e devolve o resultado estruturado."""
    tmp = tempfile.mkdtemp(prefix="df16_autoteste_")
    imagem = os.path.join(tmp, "sintetica.img")
    saida = os.path.join(tmp, "recuperados")
    try:
        if progresso:
            progresso(_("montando imagem sintetica..."))
        gabarito, contagem = montar_imagem(base, por_classe, imagem,
                                           slack=slack, progresso=progresso)
        tamanho_img = os.path.getsize(imagem)

        if progresso:
            progresso(_("recuperando de {tamanho_img:.1f} MB...",
                        tamanho_img=tamanho_img / 1e6))
        c = carver.Carver(imagem, saida, models=models, mode=mode,
                          use_ml=bool(models), verbose=False)
        stats = c.run()

        recuperados = {}
        for nome in os.listdir(saida):
            p = os.path.join(saida, nome)
            if os.path.isfile(p):
                with open(p, "rb") as fh:
                    recuperados[_sha(fh.read())] = nome

        exatos = {c_: 0 for c_ in formats.CLASSES}
        ext_ok = {c_: 0 for c_ in formats.CLASSES}
        for h, (cls, _nome, _tam) in gabarito.items():
            if h in recuperados:
                exatos[cls] += 1
                ext = os.path.splitext(recuperados[h])[1].lstrip(".")
                if ext in (formats.EXT[cls], formats.EXT_OOXML.get(cls, "")):
                    ext_ok[cls] += 1

        linhas = []
        total_esp = total_ok = 0
        for cls in formats.CLASSES:
            esp = contagem.get(cls, 0)
            total_esp += esp
            total_ok += exatos[cls]
            linhas.append({"classe": cls, "esperados": esp,
                           "exatos": exatos[cls],
                           "extensao_correta": ext_ok[cls],
                           "taxa": 100.0 * exatos[cls] / esp if esp else 0.0})
        return {
            "linhas": linhas,
            "total_esperados": total_esp,
            "total_exatos": total_ok,
            "taxa_total": 100.0 * total_ok / total_esp if total_esp else 0.0,
            "gravados": stats["arquivos"],
            "espurios": max(0, len(recuperados) - total_ok),
            "tempo_s": stats["tempo_s"],
            "tamanho_imagem_mb": tamanho_img / 1e6,
            "slack": slack,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

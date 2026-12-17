"""
Motor de carving do DF2 -- porte generalizado do DEJAVU_linear() (DEJAVU.c).

O laco do Dejavu 1.0 e uma maquina de dois estados sobre os clusters da
particao: infile=0 procura o cabecalho (numero magico + SVM), infile=1
procura o rodape (numero magico + SVM) gravando cluster a cluster. O tipo
do arquivo esta escrito no codigo, tanto na assinatura quanto no
sprintf(...,"%llu.jpg",...) que nomeia a saida.

Aqui o mesmo laco atende as 50 extensoes, com tres mudancas:

1. Prefiltro vetorizado. Uma particao de 8 GB tem 2 milhoes de clusters.
   Testar 16 assinaturas em cada um, em Python, seria proibitivo -- entao
   o casamento das assinaturas e feito em bloco com numpy, e so os clusters
   candidatos seguem para a parte cara.

2. Fim exato pela estrutura, quando o formato guarda o proprio tamanho.
   Cobre 13 das 16 iniciais (ver formats.structural_end). O rodape por
   aprendizado de maquina, herdado do Dejavu, continua respondendo pelas
   tres classes que nao guardam tamanho: ACCDB, SQL e EML.

3. Rede neural como arbitro de classe, nao so como veto. No Dejavu o SVM
   responde sim ou nao para uma classe unica. Aqui 11 das 16 classes
   compartilham container (5 em OLE2, 6 em ZIP) e tem os mesmos bytes
   iniciais: o numero magico diz apenas a familia, e quem decide a classe
   e a rede.
"""

from __future__ import annotations

import os
import struct
import time

import numpy as np

from . import evidencia, features, formats
from .idioma import _

CLUSTER = 4096
READ_BLOCK = 8 << 20                  # leitura sequencial de 8 MB

# Teto de tamanho por familia, em bytes. Evita que um cabecalho falso
# consuma a particao inteira.
MAX_SIZE = {
    "JPEG": 64 << 20, "PNG": 64 << 20, "TIFF": 256 << 20,
    "OLE2": 256 << 20, "ZIP": 256 << 20, "TAR": 256 << 20,
    "ONE": 256 << 20, "ACCDB": 512 << 20, "BIFF": 64 << 20,
    "TEXT": 64 << 20,
}
DEFAULT_MAX = 256 << 20

# Classes possiveis dentro de cada familia ambigua. Restringe a decisao da
# rede ao que o container permite.
FAMILY_CLASSES = {
    "OLE2": ("DOC", "XLS", "PPT", "MSG", "PUB"),
    "ZIP": ("DOC", "XLS", "PPT", "ODT", "ODS", "ODP"),
    "TEXT": ("SQL", "EML"),
}

# SQL e EML nao tem numero magico. Estes sao os tokens que so aparecem no
# inicio desses arquivos, e fazem o papel da assinatura.
TEXT_STARTS = [
    b"Delivered-To:", b"Return-Path:", b"Received:", b"X-Received:",
    b"Message-ID:",
    b"MIME-Version:", b"From:", b"X-Mailer:", b"X-Original-To:",
    b"-- MySQL", b"# MySQL", b"-- phpMyAdmin", b"CREATE TABLE",
    b"CREATE DATABASE", b"INSERT INTO", b"DROP TABLE", b"DROP DATABASE",
    b"USE ", b"SET NAMES", b"SET SQL_MODE", b"START TRANSACTION",
    b"DECLARE ", b"ALTER TABLE", b"BEGIN TRANSACTION",
    b"CREATE PROC", b"SET NOCOUNT", b"SET ANSI_", b"SET QUOTED_IDENTIFIER",
]
# SQL nao diferencia maiusculas. So os comandos de duas palavras (ou com @)
# ganham a forma minuscula: "use " e "declare " sozinhos sao ingles comum.
TEXT_STARTS += [t.lower() for t in TEXT_STARTS
                if t.isupper() and b" " in t.strip()] + [b"declare @"]

BOM = np.frombuffer(b"\xef\xbb\xbf", dtype=np.uint8)
CRLF = np.frombuffer(b"\r\n", dtype=np.uint8)

# Familias cujo formato declara o proprio tamanho (ver formats.structural_end).
STRUCTURAL = frozenset({"JPEG", "PNG", "TIFF", "OLE2", "ZIP", "TAR", "ONE",
                        "BIFF"})

# Quantos clusters zerados seguidos encerram um arquivo sem fim estrutural.
# Medido na base autoral: 21% dos ACCDB tem pagina vazia no meio, e a maior
# sequencia interna observada em 200 arquivos foi de 23 clusters. Com limiar
# 2 -- o valor obvio -- 201 dos 1000 ACCDB da imagem sairam cortados. Como os
# zeros do fim sao aparados no fechamento, exagerar no limiar nao custa nada:
# o intervalo entre arquivos e descartado de qualquer jeito.
ZEROS_FIM = 24

# Terminador que precisa aparecer antes de valer a pena tentar o parse.
# Vazio significa que o parse se resolve pelo cabecalho, sem procurar nada.
TERMINATORS = {
    "JPEG": (b"\xff\xd9",), "PNG": (b"IEND",), "ZIP": (b"PK\x05\x06",),
    "TIFF": (), "OLE2": (), "TAR": (), "ONE": (),
}

def sincronizar_extras():
    """Extensoes novas (extensoes.json / catalogo) entram nas mesmas tabelas."""
    global STRUCTURAL
    STRUCTURAL = frozenset(set(STRUCTURAL) | set(formats.EXTRA_ESTRUTURAL))
    TERMINATORS.update(formats.EXTRA_TERMINATORS)
    MAX_SIZE.update(formats.EXTRA_MAX)
    for t in formats.EXTRA_TEXT_STARTS:
        if t not in TEXT_STARTS:
            TEXT_STARTS.append(t)


sincronizar_extras()


def detectar_geometria(path: str) -> dict:
    """Le o setor de boot e descobre o cluster e o inicio da area de dados.

    Sao os dois parametros que o perito mais erra ao preencher a mao, e os
    dois que o proprio dispositivo declara. Errar o cluster desalinha a
    varredura e a ferramenta nao acha nada -- falha silenciosa, das piores.

    Devolve {'cluster', 'offset', 'sistema', 'detectado'}. Quando nao
    reconhece, devolve o padrao com detectado=False, sem inventar.
    """
    padrao = {"cluster": CLUSTER, "offset": 0, "sistema": "desconhecido",
              "detectado": False}
    try:
        with open(path, "rb", buffering=0) as fh:
            b = fh.read(512)
            if len(b) < 512:
                return padrao

            # Tabela de particoes (MBR): o sistema de arquivos comeca adiante.
            base = 0
            if b[510:512] == b"\x55\xaa" and b[11:13] == b"\x00\x00":
                for i in range(4):
                    e = 446 + i * 16
                    tipo = b[e + 4]
                    lba = struct.unpack_from("<I", b, e + 8)[0]
                    if tipo and lba:
                        base = lba * 512
                        fh.seek(base)
                        b = fh.read(512)
                        break

            if b[510:512] != b"\x55\xaa":
                return padrao

            bps = struct.unpack_from("<H", b, 11)[0]
            spc = b[13]
            if bps not in (512, 1024, 2048, 4096) or spc not in (
                    1, 2, 4, 8, 16, 32, 64, 128):
                return padrao

            if b[3:11] == b"NTFS    ":
                return {"cluster": bps * spc, "offset": base,
                        "sistema": "NTFS", "detectado": True}

            reservados = struct.unpack_from("<H", b, 14)[0]
            n_fat = b[16]
            raiz_ent = struct.unpack_from("<H", b, 17)[0]
            fat16 = struct.unpack_from("<H", b, 22)[0]
            fat32 = struct.unpack_from("<I", b, 36)[0]
            fat = fat16 or fat32
            if not (reservados and n_fat and fat):
                return padrao
            setores_raiz = (raiz_ent * 32 + bps - 1) // bps
            dados = (reservados + n_fat * fat + setores_raiz) * bps
            return {"cluster": bps * spc, "offset": base + dados,
                    "sistema": "FAT32" if fat32 else "FAT16",
                    "detectado": True}
    except OSError:
        return padrao


def tamanho_de(path: str) -> int:
    """Tamanho em bytes de uma imagem OU de um dispositivo fisico.

    Pendrive e HD nao sao arquivos: no Windows abrem por \\\\.\\PhysicalDrive1
    ou \\\\.\\E:, e os.path.getsize() nao responde por eles. A pergunta certa
    ali e o IOCTL_DISK_GET_LENGTH_INFO. No Linux, /dev/sdb responde a um
    seek ate o fim.
    """
    try:
        n = os.path.getsize(path)
        if n > 0:
            return n
    except OSError:
        pass

    if os.name == "nt" and path.startswith("\\\\.\\"):
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        GENERIC_READ = 0x80000000
        FILE_SHARE = 0x00000001 | 0x00000002
        OPEN_EXISTING = 3
        IOCTL_DISK_GET_LENGTH_INFO = 0x0007405C
        k32.CreateFileW.restype = wintypes.HANDLE
        h = k32.CreateFileW(path, GENERIC_READ, FILE_SHARE, None,
                            OPEN_EXISTING, 0, None)
        if h and h != wintypes.HANDLE(-1).value:
            try:
                buf = ctypes.c_ulonglong(0)
                devolvido = wintypes.DWORD(0)
                ok = k32.DeviceIoControl(h, IOCTL_DISK_GET_LENGTH_INFO,
                                         None, 0, ctypes.byref(buf),
                                         ctypes.sizeof(buf),
                                         ctypes.byref(devolvido), None)
                if ok and buf.value:
                    return int(buf.value)
            finally:
                k32.CloseHandle(h)

    with open(path, "rb", buffering=0) as fh:      # ultimo recurso
        return fh.seek(0, os.SEEK_END)


class Image:
    """Leitura da particao por cluster, com prefiltro vetorizado.

    Equivale ao bd.c, que faz o mesmo atraves da libtsk. Como as imagens
    desta pesquisa sao copias bit a bit cruas (dd), ler o arquivo direto
    dispensa a dependencia e da o mesmo resultado.
    """

    def __init__(self, path: str, cluster: int = CLUSTER, offset: int = 0):
        self.path = path
        self.cluster = cluster
        self.offset = offset
        self.size = tamanho_de(path)
        self.total = (self.size - offset) // cluster
        self._fh = open(path, "rb", buffering=0)

    def close(self):
        if not self._fh.closed:
            self._fh.close()

    def _aberto(self):
        """Reabre se preciso: o resgate roda depois que o carving fechou."""
        if self._fh.closed:
            self._fh = open(self.path, "rb", buffering=0)
        return self._fh

    def read_at(self, index: int, n_clusters: int = 1) -> bytes:
        fh = self._aberto()
        fh.seek(self.offset + index * self.cluster)
        return fh.read(n_clusters * self.cluster)

    def block_at(self, index: int) -> np.ndarray | None:
        """Bloco de clusters a partir de index, como matriz (n, cluster).

        Reposiciona o descritor a cada chamada de proposito: o carving le
        adiante para delimitar o arquivo, entao nao da para depender da
        posicao corrente do arquivo.
        """
        per = READ_BLOCK // self.cluster
        fh = self._aberto()
        fh.seek(self.offset + index * self.cluster)
        raw = fh.read(per * self.cluster)
        n = len(raw) // self.cluster
        if n == 0:
            return None
        arr = np.frombuffer(raw[:n * self.cluster], dtype=np.uint8)
        return arr.reshape(n, self.cluster)


def candidate_mask(block: np.ndarray) -> np.ndarray:
    """Clusters do bloco que casam alguma assinatura de inicio de arquivo.

    Substitui as cadeias de if (buf[0]=='\\xff' && buf[1]=='\\xd8' && ...)
    do detector.c por comparacao vetorizada -- mesma logica, milhoes de
    clusters por segundo.
    """
    n, width = block.shape
    mask = np.zeros(n, dtype=bool)
    for magic, off, _fam in formats.MAGICS:
        end = off + len(magic)
        if end > width:
            continue
        pat = np.frombuffer(magic, dtype=np.uint8)
        mask |= (block[:, off:end] == pat).all(axis=1)
    crlf = (block[:, :2] == CRLF).all(axis=1)
    for token in TEXT_STARTS:
        pat = np.frombuffer(token, dtype=np.uint8)
        mask |= (block[:, :len(token)] == pat).all(axis=1)
        mask |= crlf & (block[:, 2:2 + len(token)] == pat).all(axis=1)
        # Mesmo token depois do BOM UTF-8.
        mask |= ((block[:, :3] == BOM).all(axis=1) &
                 (block[:, 3:3 + len(token)] == pat).all(axis=1))
    return mask


_IMPRIMIVEL = np.zeros(256, dtype=bool)
_IMPRIMIVEL[[9, 10, 13, *range(32, 127)]] = True


def texto_mask(block: np.ndarray) -> np.ndarray:
    """Clusters cujo primeiro setor e texto (zeros do fim do setor a parte)."""
    s = block[:, :512]
    bons = _IMPRIMIVEL[s].sum(axis=1)
    cheios = (s != 0).sum(axis=1)
    return (bons >= 32) & (bons > 0.85 * cheios)


def _texto_continua(fim: bytes) -> bool:
    """O cluster anterior esta cheio de texto ate o ultimo byte?

    Texto que acaba deixa sobra no cluster (zeros ate o fim do setor, depois
    ruido); so nao deixa se o tamanho for multiplo exato do cluster, 1 em
    4096. Cheio ate o fim, o "inicio" que vem a seguir ("CREATE TABLE",
    "BEGIN:VCARD") e o meio do mesmo arquivo.
    """
    fim = fim[-64:]
    imprimivel = sum(32 <= b < 127 or b in (9, 10, 13) for b in fim)
    return len(fim) == 64 and 0 not in fim and imprimivel >= 48


def _family_at(head: bytes) -> str | None:
    """Familia do arquivo que comeca neste cluster, ou None."""
    fam = formats.family_of(head)
    if fam != "TEXT":
        return fam
    # Texto so abre arquivo se tiver token de inicio: um cluster de texto no
    # meio de um arquivo nao e o comeco de outro.
    s = head[3:] if head[:3] == b"\xef\xbb\xbf" else head
    s = s.lstrip(b"\r\n\t ")
    return "TEXT" if any(s.startswith(t) for t in TEXT_STARTS) else None


def _pagina_access(c: bytes) -> bool:
    """Pagina de banco Access (ACE/Jet 4): tipo conhecido e 0x01, ou vazia."""
    return (c[1] == 1 and c[0] in (0, 1, 2, 3, 4, 5, 8, 9)) or not any(c)


# Paginas invalidas seguidas que encerram um ACCDB (o arquivo todo e feito de
# paginas de 4096 bytes). Uma ou outra destoa: 4 em 147 mil na base.
PAGINAS_RUINS = 8


def _outro_arquivo(cluster: bytes, anterior: bytes, cls: str) -> bool:
    """Um arquivo novo comeca neste cluster, lendo um arquivo da classe cls?

    Como _family_at, com dois cuidados: assinatura curta ("MZ", "BM") so conta
    se o resto do cabecalho conferir, e texto que vinha enchendo o cluster
    continua sendo o mesmo texto ("CREATE TABLE" ou um base64 que, por acaso,
    comeca com "ID3" no inicio do cluster nao e arquivo novo).
    """
    fam = _family_at(cluster[:512])
    if fam is None:
        return False
    valida = formats.EXTRA_VALIDA.get(fam)
    if valida and not valida(cluster):
        return False
    return not (cls in formats.TEXT_CLASSES and _texto_continua(anterior)
                and (fam == "TEXT" or formats._looks_like_text(cluster[:512])))


class Carver:
    """Recupera arquivos das 50 extensoes de uma imagem pericial."""

    def __init__(self, image: str, outdir: str, models: dict | None = None,
                 mode: str = "ext", cluster: int = CLUSTER, offset: int = 0,
                 use_ml: bool = True, min_conf: float = 0.0,
                 types: tuple | None = None, verbose: bool = True,
                 veto_ml: bool = False, rodape: str = "estrutura",
                 svm_bank=None, delimitador=None):
        self.img = Image(image, cluster, offset)
        from . import extensoes
        extensoes.PASSO = self.img.cluster
        self.outdir = outdir
        self.models = models or {}
        self.mode = mode
        # Banco de SVM binarios (a linha do mestrado). Quando presente, confirma
        # o candidato no estilo do detector.c -- alvo-vs-contra-classe sobre o
        # histograma -- e a estrutura (deep_label) fixa a classe exata.
        self.svm_bank = svm_bank
        self.use_ml = (use_ml and bool(models)) or bool(svm_bank)
        self.min_conf = min_conf
        self.veto_ml = veto_ml and self.use_ml
        # Como o fim do arquivo e decidido nas classes sem fim estrutural
        # (ACCDB, SQL, EML):
        #   estrutura -- proximo cabecalho, sequencia de zeros e fim de texto.
        #                Padrao: e a configuracao com o melhor resultado medido.
        #   ml        -- consulta a rede de rodape em cada cluster, que e o
        #                que o DEJAVU_linear faz. Mantido para a comparacao;
        #                mediu 0,30% de acerto em ACCDB (ver RESULTADOS.md).
        #   nenhum    -- equivale ao -nofooter do Dejavu 1.0: so o proximo
        #                cabecalho encerra o arquivo.
        #   sequencial -- segmentacao de Viterbi da sequencia inteira
        #                 (delimitador.py): uma decisao por arquivo, com selo
        #                 de certeza. Cai no "estrutura" se nao ha modelo.
        self.rodape = rodape
        self.delimitador = delimitador
        self.certeza = None          # do ultimo arquivo delimitado em sequencia
        self.selos: list[tuple] = []
        self.types = set(types) if types else None
        self.verbose = verbose
        os.makedirs(outdir, exist_ok=True)
        self.stats = {"arquivos": 0, "bytes": 0, "por_classe": {},
                      "clusters_lidos": 0, "candidatos": 0,
                      "rejeitados_ml": 0, "descartados": 0}
        # Quais clusters ja pertencem a algum arquivo recuperado. E o que
        # sobra dai que o resgate sem cabecalho examina.
        self.ocupado = np.zeros(max(self.img.total, 1), dtype=bool)
        # Cabecalhos cujo parse estrutural nao fechou dentro do trecho
        # contiguo: candidatos a arquivo fragmentado.
        self.fragmentados: list[tuple[int, str, str]] = []

    # --- aprendizado de maquina ------------------------------------------
    def _predict(self, part: str, buf: bytes, allowed=None):
        """(classe, confianca) segundo o modelo da etapa pedida."""
        m = self.models.get(part)
        if not m:
            return None, 0.0
        x = features.vector(buf, self.mode).reshape(1, -1).astype(np.float32)
        est = m["estimator"]
        classes = est.classes_
        if hasattr(est, "predict_proba"):
            p = est.predict_proba(x)[0]
        else:
            pred = int(est.predict(x)[0])
            p = np.array([1.0 if c == pred else 0.0 for c in classes])
        inv = {v: k for k, v in formats.LABEL.items()}
        inv[formats.NEG_LABEL] = formats.NEG
        if allowed:
            keep = [i for i, c in enumerate(classes)
                    if inv.get(int(c)) in allowed]
            if not keep:
                return None, 0.0
            i = keep[int(np.argmax(p[keep]))]
        else:
            i = int(np.argmax(p))
        return inv.get(int(classes[i])), float(p[i])

    def _predict_batch(self, part: str, clusters: list[bytes]):
        """Classifica varios clusters de uma vez.

        No caminho sem estrutura a rede de rodape e consultada em cada
        cluster do arquivo -- num ACCDB de 1,3 MB sao mais de trezentos.
        Uma chamada por cluster levaria o carving a horas; em lote, o custo
        por cluster cai cerca de cinquenta vezes, com o mesmo resultado.
        """
        m = self.models.get(part)
        if not m or not clusters:
            return [], []
        X = features.matrix(clusters, self.mode)
        est = m["estimator"]
        inv = {v: k for k, v in formats.LABEL.items()}
        inv[formats.NEG_LABEL] = formats.NEG
        if hasattr(est, "predict_proba"):
            P = est.predict_proba(X)
            idx = P.argmax(axis=1)
            conf = P[np.arange(len(P)), idx]
            classes = [inv.get(int(est.classes_[i])) for i in idx]
        else:
            pred = est.predict(X)
            classes = [inv.get(int(p)) for p in pred]
            conf = np.ones(len(pred))
        return classes, conf

    def _class_of(self, fam: str, head: bytes) -> tuple[str | None, float]:
        """Classe do arquivo que comeca neste cluster."""
        if fam in formats.UNAMBIGUOUS:
            return formats.UNAMBIGUOUS[fam], 1.0
        # Familias do catalogo com subtipo no proprio cabecalho (RIFF, ftyp,
        # EBML): a estrutura decide, sem rede.
        if fam in formats.EXTRA_SUBCLASS:
            cls = formats.EXTRA_SUBCLASS[fam](head)
            ok = cls in formats.EXTRA_SUB_ATIVAS.get(fam, ())
            return (cls, 1.0) if ok else (None, 0.0)
        if fam == "TEXT" and formats.EXTRA_TEXT_ORDEM:
            cls = formats.text_class(head)
            if cls in formats.EXTRA_TEXT_RULES:
                return cls, 1.0
        allowed = FAMILY_CLASSES.get(fam)
        # Banco SVM (linha do mestrado): o SVM da familia confirma o candidato
        # e da a classe provisoria pela maior margem; deep_label finaliza.
        if self.svm_bank is not None and allowed:
            cls, margem = self.svm_bank.classificar(head, "header", allowed)
            if cls:
                return cls, margem
            return allowed[0], 0.0
        if self.use_ml and self.models:
            cls, conf = self._predict("header", head, allowed)
            if cls and cls != formats.NEG:
                return cls, conf
        # Sem rede treinada, cai no primeiro tipo da familia -- so para
        # permitir a extracao; deep_label corrige depois se der.
        return (allowed[0] if allowed else None), 0.0

    # --- delimitacao do arquivo -------------------------------------------
    def _extent(self, fam: str, start: int, cls: str):
        """(bytes do arquivo, clusters consumidos) a partir do cluster start.

        Dois regimes. Nos formatos que guardam o proprio tamanho, le adiante
        ate o parse fechar e devolve o fim exato. Nos que nao guardam
        (ACCDB, ONE, SQL, EML), avanca cluster a cluster ate esbarrar no
        proximo arquivo ou no rodape apontado pela rede -- que e o caminho
        original do DEJAVU_linear.

        Um parser que nao fecha nao pode custar a imagem inteira: o teto por
        familia limita a leitura e, estourado o teto, o candidato e
        descartado em vez de virar um arquivo gigante e falso.
        """
        cl = self.img.cluster
        cap = MAX_SIZE.get(fam, DEFAULT_MAX)
        max_clusters = min(cap // cl, self.img.total - start)
        if max_clusters <= 0:
            return b"", 0
        chunk = max(1, (1 << 20) // cl)

        if fam not in STRUCTURAL:
            return self._extent_sem_estrutura(start, cls, max_clusters, chunk)

        buf = bytearray()
        n = 0
        terms = TERMINATORS.get(fam, ())
        while n < max_clusters:
            # Passo de 1 MB ate 8 MB; depois, 1/4 do que ja foi lido. Um falso
            # inicio que nunca fecha era reanalisado do zero a cada MB (custo
            # quadratico: 27 minutos num unico candidato de 256 MB).
            take = min(max(chunk, n // 4 if n >= 8 * chunk else 0),
                       max_clusters - n)
            data = self.img.read_at(start + n, take)
            if not data:
                break
            prev = len(buf)
            buf.extend(data)
            n += len(data) // cl

            # OLE2, TAR e TIFF se resolvem pelo cabecalho; os demais so vale
            # tentar quando o terminador ja apareceu no trecho recem-lido.
            if terms:
                janela = bytes(buf[max(0, prev - 16):])
                if not any(t in janela for t in terms):
                    continue
            end = formats.structural_end(fam, bytes(buf))
            if end is not None and end < 0:
                # Estrutura invalida: falso inicio, nao arquivo fragmentado.
                self.stats["descartados"] += 1
                return b"", 0
            if end and end <= len(buf):
                return bytes(buf[:end]), (end + cl - 1) // cl

        # O parse nao fechou dentro do trecho contiguo. Ou o cabecalho e
        # falso, ou o arquivo esta FRAGMENTADO -- o resto dele mora noutro
        # lugar da particao. Fica anotado para a remontagem (resgate.py).
        self.fragmentados.append((start, fam, cls))
        self.stats["descartados"] += 1
        return b"", 0

    def _extent_sem_estrutura(self, start: int, cls: str, max_clusters: int,
                              chunk: int):
        """Delimitacao dos formatos que nao declaram o proprio tamanho."""
        if self.rodape == "evidencia":
            return self._extent_por_evidencia(start, cls, max_clusters, chunk)
        if self.rodape == "sequencial" and self.delimitador is not None:
            return self._extent_sequencial(start, cls, max_clusters, chunk)

        cl = self.img.cluster
        buf = bytearray()
        n = 0
        zeros = 0            # clusters zerados acumulados no fim do buffer
        boas = ruins = 0     # paginas de Access validas e invalidas seguidas
        while n < max_clusters:
            take = min(chunk, max_clusters - n)
            data = self.img.read_at(start + n, take)
            if not data:
                break
            qtd = len(data) // cl
            preds = confs = None
            if self.rodape == "ml" and self.use_ml and self.models.get("footer"):
                preds, confs = self._predict_batch(
                    "footer", [data[k * cl:(k + 1) * cl] for k in range(qtd)])

            for k in range(qtd):
                cluster = data[k * cl:(k + 1) * cl]
                i = n + k
                if i > 0:
                    # Outro arquivo comeca aqui: o anterior terminou antes.
                    if _outro_arquivo(cluster, bytes(buf[-64:]), cls):
                        return self._fecha(buf, cls, cl, zeros)
                    if self.rodape != "nenhum":
                        # Sequencia longa de clusters zerados: fim do dado
                        # util. Poucos nao bastam -- ACCDB tem pagina vazia
                        # no meio.
                        if not any(cluster):
                            zeros += 1
                            if zeros >= ZEROS_FIM:
                                # O cluster corrente ainda nao entrou no
                                # buffer, entao sobra zeros-1 a descartar.
                                return self._fecha(buf, cls, cl, zeros - 1)
                        else:
                            zeros = 0
                    if preds is not None and preds[k] == cls and \
                            confs[k] >= max(self.min_conf, 0.5):
                        buf.extend(cluster)
                        return self._fecha(buf, cls, cl, 0)
                buf.extend(cluster)
                if cls == "ACCDB":
                    boa = _pagina_access(cluster)
                    boas, ruins = boas + boa, 0 if boa else ruins + 1
                    # boas > 1: banco criptografado (RC4/AES) so tem o
                    # cabecalho legivel; quem o fecha e o arquivo seguinte.
                    if ruins >= PAGINAS_RUINS and boas > 1 and \
                            boas >= 0.9 * (i + 1 - ruins):
                        return self._fecha(buf, cls, cl, 0)
            n += len(data) // cl
        return self._fecha(buf, cls, cl, zeros)

    def _extent_sequencial(self, start: int, cls: str, max_clusters: int,
                           chunk: int):
        """Fim pela segmentacao da sequencia inteira (ver delimitador.py)."""
        from . import delimitador
        k, certeza = delimitador.extensao_do_arquivo(
            self.delimitador, self.img, start, cls, max_clusters,
            lambda b, antes: _outro_arquivo(b, antes, cls))
        if not k:                    # classe que o delimitador nao conhece
            return self._extent_sem_estrutura_bruto(start, cls, max_clusters,
                                                    chunk)
        self.certeza = certeza
        buf = bytearray(self.img.read_at(start, k))
        return self._fecha(buf, cls, self.img.cluster, 0)

    def _extent_por_evidencia(self, start: int, cls: str, max_clusters: int,
                              chunk: int):
        """Delimita o arquivo pelo ponto de mudanca da sequencia inteira.

        Em vez de perguntar a rede "este cluster e o ultimo?" uma vez por
        cluster -- o que faz o erro se acumular ate a falha certa (ver
        evidencia.py) -- le uma janela adiante, calcula a probabilidade da
        classe em cada cluster e escolhe DE UMA VEZ o corte que melhor
        explica a sequencia. Uma decisao por arquivo, nao N.
        """
        cl = self.img.cluster
        modelo = self.models.get("body") or self.models.get("footer")
        janela = min(max_clusters, max(chunk * 4, 64))
        dados = self.img.read_at(start, janela)
        if not dados:
            return b"", 0
        qtd = len(dados) // cl
        clusters = [dados[k * cl:(k + 1) * cl] for k in range(qtd)]

        col = evidencia.coluna_da_classe(modelo, cls) if modelo else None
        if col is None:
            # Sem modelo utilizavel, cai no caminho estrutural.
            return self._extent_sem_estrutura_bruto(start, cls, max_clusters,
                                                    chunk)
        P = evidencia.probabilidade_por_cluster(modelo, clusters, self.mode)
        corte, __ = evidencia.ponto_de_mudanca(P[:, col], minimo=1)

        # O proximo cabecalho continua tendo a palavra final: e evidencia
        # deterministica, mais forte que a rede.
        for i in range(1, qtd):
            if _outro_arquivo(clusters[i], clusters[i - 1][-64:], cls):
                corte = min(corte, i)
                break
        corte = max(corte, 1)
        buf = bytearray(b"".join(clusters[:corte]))
        while len(buf) >= cl and not any(buf[-cl:]):
            del buf[len(buf) - cl:]
        return self._fecha(buf, cls, cl, 0)

    def _extent_sem_estrutura_bruto(self, start, cls, max_clusters, chunk):
        """Caminho estrutural, usado quando nao ha modelo para a evidencia."""
        guardado, self.rodape = self.rodape, "estrutura"
        try:
            return self._extent_sem_estrutura(start, cls, max_clusters, chunk)
        finally:
            self.rodape = guardado

    def _fecha(self, buf: bytearray, cls: str, cl: int, zeros: int = 0):
        """Fecha o arquivo, descartando os clusters zerados do fim.

        Descartar e sempre correto para estas classes: em 400 arquivos de
        cada uma da base autoral, NENHUM ACCDB, ONE ou TIFF termina em
        cluster inteiramente zerado. Logo, cluster zerado no fim veio do
        intervalo entre arquivos, nao do arquivo.
        """
        if zeros:
            del buf[len(buf) - zeros * cl:]
        if cls == "ACCDB":
            # O que sobra depois da ultima pagina de Access nao e do arquivo:
            # quase sempre um cluster de diretorio gravado logo em seguida.
            boas = [_pagina_access(buf[k:k + cl]) and buf[k + 1] == 1
                    for k in range(0, len(buf) - 1, cl)]
            ult = max((k + 1 for k, b in enumerate(boas) if b), default=0)
            if ult > 1 and sum(boas[:ult]) >= 0.9 * ult:
                del buf[ult * cl:]
        if not buf:
            return b"", 0
        usados = (len(buf) + cl - 1) // cl
        fim = self._trim(bytes(buf), cls)
        if cls in formats.TEXT_CLASSES:      # o que vem depois do texto e livre
            usados = (fim + cl - 1) // cl
        return bytes(buf[:fim]), usados

    @staticmethod
    def _trim(buf: bytes, cls: str) -> int:
        """Corta o slack do ultimo cluster nos formatos de texto.

        Nao basta remover zeros: o wipe do experimento grava dados
        aleatorios, entao o slack e ruido, nao zero. formats.text_end()
        acha onde o texto valido termina.
        """
        if cls in formats.TEXT_CLASSES:
            exato = formats.fim_do_setor(buf)
            fim = exato or formats.text_end(buf) or len(buf)
            # Texto do catalogo com marcador de fim (</html>, END:VCARD...):
            # o ultimo marcador antes do lixo, mais a quebra de linha.
            marca = formats.EXTRA_TEXT_END.get(cls)
            if callable(marca):                 # ex.: tag raiz do XML
                marca = marca(buf)
            if marca:
                p = buf.rfind(marca, 0, fim)
                if p >= 0:
                    e = p + len(marca)
                    # O fim pelos zeros do setor e exato: vale quando o que
                    # vem depois do marcador e pouco (comentario, linha em
                    # branco); muito e outro texto encostado no arquivo.
                    if exato and exato - e <= 512:
                        return exato
                    while e < fim and e - p - len(marca) < 2 and buf[e] in b"\r\n":
                        e += 1
                    return e
            return fim
        return len(buf)

    # --- laco principal ---------------------------------------------------
    def _texto_sem_inicio(self, idx: int, head: bytes) -> bool:
        """SQL ou EML que nao abre com comando conhecido (comentario, "Bom
        dia..."): o conteudo prova a classe e o cluster anterior nao e o mesmo
        texto, ou seja, aqui comeca um arquivo."""
        if formats.text_class(head) not in FAMILY_CLASSES["TEXT"]:
            return False
        antes = self.img.read_at(idx - 1, 1) if idx else b""
        return not _texto_continua(antes)

    def run(self) -> dict:
        t0 = time.time()
        skip_until = 0
        base = 0
        while base < self.img.total:
            block = self.img.block_at(base)
            if block is None:
                break
            self.stats["clusters_lidos"] += len(block)
            texto = texto_mask(block)
            for j in np.flatnonzero(candidate_mask(block) | texto):
                idx = base + int(j)
                if idx < skip_until:
                    continue
                head = block[j].tobytes()
                fam = _family_at(head[:512])
                if fam is None and texto[j] and self._texto_sem_inicio(idx,
                                                                       head):
                    fam = "TEXT"
                if fam is None:
                    continue
                # Assinatura curta do catalogo ("MZ", "BM"): confere o resto
                # do cabecalho antes de gastar leitura com um falso inicio.
                valida = formats.EXTRA_VALIDA.get(fam)
                if valida and not valida(head):
                    continue
                # ISO: a assinatura fica 32 KB depois do inicio do arquivo.
                recuo = formats.EXTRA_RECUO.get(fam)
                if recuo:
                    ini = idx - recuo // self.img.cluster
                    if ini < max(skip_until, 0) or ini < 0:
                        continue
                    idx = ini
                    head = self.img.read_at(idx, 1)
                self.stats["candidatos"] += 1

                cls, conf = self._class_of(fam, head)
                if cls is None:
                    continue
                # Veto da rede sobre uma assinatura que ja casou. O Dejavu
                # 1.0 faz isso sempre (o SVM decide depois do numero magico).
                # Aqui e opcional e vem desligado: os atributos do modo ext
                # sao estatisticos e nao enxergam os bytes da assinatura,
                # entao um cabecalho PNG e, para a rede, dado comprimido como
                # outro qualquer. Medido na imagem complexa, o veto derrubou
                # 330 PNG validos. Assinatura e evidencia mais forte que
                # classificador estatistico; quem manda e ela.
                if self.veto_ml and fam in formats.UNAMBIGUOUS:
                    pred, pconf = self._predict("header", head)
                    if pred == formats.NEG and pconf >= 0.9:
                        self.stats["rejeitados_ml"] += 1
                        continue
                # EPUB, APK e JAR so se distinguem do ZIP depois de extraidos
                # (pelos nomes internos): nao descarta antes da hora.
                tardio = fam == "ZIP" and formats.EXTRA_ZIP_ORDEM
                if self.types and cls not in self.types and not tardio:
                    continue

                self.certeza = None
                data, used = self._extent(fam, idx, cls)
                if not data or used == 0:
                    continue

                final = formats.deep_label(data)
                if final:
                    cls, ext = final
                else:
                    ext = formats.EXT_OOXML.get(cls, formats.EXT[cls]) \
                        if fam == "ZIP" else formats.EXT[cls]
                if self.types and cls not in self.types:
                    skip_until = idx + used
                    continue

                name = os.path.join(self.outdir, f"{idx}.{ext}")
                with open(name, "wb") as fh:
                    fh.write(data)
                self.ocupado[idx:idx + used] = True
                if self.certeza is not None:
                    self.selos.append((os.path.basename(name), cls, used,
                                       round(self.certeza, 2)))
                self.stats["arquivos"] += 1
                self.stats["bytes"] += len(data)
                self.stats["por_classe"][cls] = \
                    self.stats["por_classe"].get(cls, 0) + 1
                skip_until = idx + used
                if self.verbose and self.stats["arquivos"] % 200 == 0:
                    print(_("   {arquivos} arquivos ({idx}/{total} clusters)",
                            arquivos=self.stats['arquivos'],
                            idx=idx,
                            total=self.img.total), flush=True)
            # Pula de uma vez os clusters ja consumidos por um arquivo grande.
            base = max(base + len(block), skip_until)
        self.img.close()
        self.stats["tempo_s"] = round(time.time() - t0, 1)
        return self.stats

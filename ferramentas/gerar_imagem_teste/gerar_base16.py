"""
Gera amostras SINTETICAS dos formatos iniciais que nao precisam do Office:
JPEG, PNG, TIFF, ODT, ODS, ODP, SQL, EML, MSG e JEX.
Nenhum dado pessoal: texto de vocabulario tecnico fixo, enderecos so em
dominios reservados (example.com/.org, dejavu.teste), IPs de documentacao.

    python gerar_base16.py <pasta_saida> [N]

DOC/XLS/PPT/PUB/ACCDB saem de gerar_office.ps1 (Office do Windows).
Desenvolvido por Islan Amorim Bezerra - Dejavu Forensics 2.0
"""
import base64
import io
import os
import random
import struct
import sys
import tarfile
import time
import uuid
import zipfile

from PIL import Image, ImageDraw

PAL = ("analise recuperacao forense cluster particao imagem disco arquivo "
       "assinatura cabecalho rodape estrutura rede neural histograma classe "
       "amostra teste medicao resultado tabela relatorio extensao pericia "
       "evidencia integridade hash setor bloco dados metodo laudo perito "
       "dispositivo memoria registro sistema acesso pacote protocolo "
       "servidor sessao evento").split()
DOM = ("example.com", "example.org", "dejavu.teste")


def frase(r, n=None):
    s = " ".join(r.choice(PAL) for _ in range(n or r.randint(5, 16)))
    return s[0].upper() + s[1:] + "."


def texto(r, k):
    return "\n".join(frase(r) for _ in range(k))


def email(r):
    return f"{r.choice(PAL)}{r.randint(1, 99)}@{r.choice(DOM)}"


# --- imagens ----------------------------------------------------------------
def imagem(r):
    w, h = r.randint(120, 1600), r.randint(120, 1200)
    im = Image.new("RGB", (w, h), tuple(r.randint(0, 255) for _ in range(3)))
    d = ImageDraw.Draw(im)
    for _ in range(r.randint(5, 60)):
        x, y = r.randint(0, w), r.randint(0, h)
        cor = tuple(r.randint(0, 255) for _ in range(3))
        if r.random() < .5:
            d.ellipse([x, y, x + r.randint(5, w // 2), y + r.randint(5, h // 2)], fill=cor)
        else:
            d.rectangle([x, y, x + r.randint(5, w // 2), y + r.randint(5, h // 2)], fill=cor)
        d.text((r.randint(0, w), r.randint(0, h)), r.choice(PAL), fill=cor)
    if r.random() < .5:                      # ruido: varia a compressibilidade
        ruido = Image.effect_noise((w, h), r.randint(10, 90)).convert("RGB")
        im = Image.blend(im, ruido, r.uniform(.1, .5))
    return im


def g_jpeg(r):
    b = io.BytesIO(); imagem(r).save(b, "JPEG", quality=r.randint(40, 95)); return b.getvalue()


def g_png(r):
    b = io.BytesIO(); imagem(r).save(b, "PNG", compress_level=r.randint(1, 9)); return b.getvalue()


def g_tiff(r):
    b = io.BytesIO()
    imagem(r).save(b, "TIFF", compression=r.choice([None, "tiff_lzw", "tiff_deflate"]))
    return b.getvalue()


# --- OpenDocument -------------------------------------------------------------
NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
      'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
      'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
      'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
      'xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" '
      'xmlns:dc="http://purl.org/dc/elements/1.1/" office:version="1.3"')


def odf(r, tipo):
    mime = "application/vnd.oasis.opendocument." + tipo
    if tipo == "text":
        corpo = "<office:text>" + "".join(
            f"<text:p>{frase(r)}</text:p>" for _ in range(r.randint(5, 3000))) + "</office:text>"
    elif tipo == "spreadsheet":
        linhas = "".join(
            "<table:table-row>" + f'<table:table-cell office:value-type="string"><text:p>{r.choice(PAL)}</text:p></table:table-cell>'
            + "".join(f'<table:table-cell office:value-type="float" office:value="{r.randint(0, 99999)}"><text:p>{r.randint(0, 99999)}</text:p></table:table-cell>' for _ in range(4))
            + "</table:table-row>" for _ in range(r.randint(5, 3000)))
        corpo = f'<office:spreadsheet><table:table table:name="dados">{linhas}</table:table></office:spreadsheet>'
    else:
        corpo = "<office:presentation>" + "".join(
            f'<draw:page draw:name="p{k}"><draw:frame svg:x="2cm" svg:y="2cm" svg:width="20cm" svg:height="12cm">'
            f"<draw:text-box><text:p>{texto(r, r.randint(2, 8))}</text:p></draw:text-box></draw:frame></draw:page>"
            for k in range(r.randint(1, 30))) + "</office:presentation>"
    content = f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {NS}><office:body>{corpo}</office:body></office:document-content>'
    meta = (f'<?xml version="1.0" encoding="UTF-8"?><office:document-meta {NS}><office:meta>'
            f"<meta:generator>Dejavu Forensics</meta:generator><dc:title>{frase(r, 4)}</dc:title></office:meta></office:document-meta>")
    manifest = ('<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
                f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{mime}"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
                '<manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>'
                "</manifest:manifest>")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), mime, compress_type=zipfile.ZIP_STORED)
        z.writestr("content.xml", content, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("meta.xml", meta, compress_type=zipfile.ZIP_DEFLATED)
        if r.random() < .3:
            p = io.BytesIO(); imagem(r).save(p, "PNG")
            z.writestr(f"Pictures/{uuid.UUID(int=r.getrandbits(128)).hex}.png", p.getvalue())
        z.writestr("META-INF/manifest.xml", manifest, compress_type=zipfile.ZIP_DEFLATED)
    return b.getvalue()


# --- texto ------------------------------------------------------------------
def g_sql(r):
    out = ["-- MySQL dump 10.13  Distrib 8.0.36", f"-- Host: localhost    Database: {r.choice(PAL)}",
           "SET NAMES utf8mb4;", ""]
    for t in range(r.randint(1, 8)):
        nome = f"{r.choice(PAL)}_{t}"
        out += [f"DROP TABLE IF EXISTS `{nome}`;", f"CREATE TABLE `{nome}` (",
                "  `id` int NOT NULL AUTO_INCREMENT,", "  `descricao` varchar(255) DEFAULT NULL,",
                "  `valor` int DEFAULT NULL,", "  PRIMARY KEY (`id`)",
                ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;", f"INSERT INTO `{nome}` VALUES "
                + ",".join(f"({i},'{frase(r, 4)}',{r.randint(0, 99999)})" for i in range(r.randint(3, 2500))) + ";", ""]
    return "\n".join(out).encode()


def g_eml(r):
    de, para = email(r), email(r)
    t = time.gmtime(r.randint(1_500_000_000, 1_750_000_000))
    data = (f"{('Mon','Tue','Wed','Thu','Fri','Sat','Sun')[t.tm_wday]}, {t.tm_mday:02d} "
            f"{('Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec')[t.tm_mon - 1]} "
            f"{t.tm_year} {t.tm_hour:02d}:{t.tm_min:02d}:{t.tm_sec:02d} -0300")
    mid = f"<{uuid.UUID(int=r.getrandbits(128))}@{de.split('@')[1]}>"
    cab = [f"Delivered-To: {para}",
           f"Received: from mx{r.randint(1, 9)}.{de.split('@')[1]} (192.0.2.{r.randint(1, 254)}) by "
           f"mail.{para.split('@')[1]} with ESMTPS; {data}",
           f"Return-Path: <{de}>", f"Message-ID: {mid}", f"Date: {data}", f"From: {de}",
           f"To: {para}", f"Subject: {frase(r, r.randint(2, 7))}", "MIME-Version: 1.0"]
    corpo = texto(r, r.randint(2, 60))
    if r.random() < .5:
        bd = "==b" + uuid.UUID(int=r.getrandbits(128)).hex
        anexo = g_png(r) if r.random() < .5 else os.urandom(r.randint(1000, 200000))
        nome = "anexo.png" if anexo[:4] == b"\x89PNG" else "dados.bin"
        b64 = base64.encodebytes(anexo).decode()
        cab.append(f'Content-Type: multipart/mixed; boundary="{bd}"')
        txt = (f"--{bd}\nContent-Type: text/plain; charset=UTF-8\n\n{corpo}\n"
               f"--{bd}\nContent-Type: application/octet-stream; name=\"{nome}\"\n"
               f"Content-Transfer-Encoding: base64\nContent-Disposition: attachment; filename=\"{nome}\"\n\n{b64}--{bd}--\n")
    else:
        cab.append("Content-Type: text/plain; charset=UTF-8")
        txt = corpo + "\n"
    return ("\n".join(cab) + "\n\n" + txt).encode()


# --- Joplin JEX (tar ustar) --------------------------------------------------
def g_jex(r):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for _ in range(r.randint(1, 40)):
            nid = uuid.UUID(int=r.getrandbits(128)).hex
            md = (f"{frase(r, 4)}\n\n{texto(r, r.randint(1, 30))}\n\nid: {nid}\n"
                  f"created_time: 2026-0{r.randint(1, 9)}-1{r.randint(0, 9)}T10:00:00.000Z\ntype_: 1").encode()
            ti = tarfile.TarInfo(nid + ".md"); ti.size = len(md); ti.mtime = 1.7e9
            t.addfile(ti, io.BytesIO(md))
        if r.random() < .4:
            p = g_jpeg(r); ti = tarfile.TarInfo("resources/" + uuid.UUID(int=r.getrandbits(128)).hex + ".jpg")
            ti.size = len(p); ti.mtime = 1.7e9; t.addfile(ti, io.BytesIO(p))
    dados = b.getvalue()
    # o tarfile completa ate 10240 bytes com zeros; o Joplin fecha logo apos
    # os dois blocos zerados de fim
    k = 0
    while dados[k:k + 1] != b"\0":
        k += 512 + (int(dados[k + 124:k + 136].split(b"\0")[0].strip() or b"0", 8) + 511) // 512 * 512
    return dados[:k + 1024]


# --- Outlook MSG: Compound File Binary escrito aqui --------------------------
FREE, END, FATSECT, NOSTREAM = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD, 0xFFFFFFFF


def cfb(arvore):
    """arvore: {nome: bytes (stream) | dict (storage)} -> bytes de um CFB v3."""
    ents = [{"nome": "Root Entry", "tipo": 5, "filhos": [], "dados": None}]

    def add(d, pai):
        for nome, v in d.items():
            e = {"nome": nome, "tipo": 1 if isinstance(v, dict) else 2, "filhos": [],
                 "dados": None if isinstance(v, dict) else v}
            ents.append(e); ents[pai]["filhos"].append(len(ents) - 1)
            if isinstance(v, dict):
                add(v, len(ents) - 1)
    add(arvore, 0)

    mini, minifat = bytearray(), []
    grandes = []
    for e in ents:
        if e["tipo"] != 2:
            continue
        d = e["dados"]
        if len(d) < 4096:
            n = (len(d) + 63) // 64
            e["ini"] = len(minifat) if n else END
            for k in range(n):
                minifat.append(len(minifat) + 1 if k < n - 1 else END)
            mini += d + b"\0" * (n * 64 - len(d))
        else:
            grandes.append(e)
    nsec = lambda n: (n + 511) // 512
    ndir = nsec(len(ents) * 128)
    nmf = nsec(len(minifat) * 4)
    nmini = nsec(len(mini))
    ngr = sum(nsec(len(e["dados"])) for e in grandes)
    n = ndir + nmf + nmini + ngr
    nfat = 1
    while nfat * 128 < nfat + n:
        nfat += 1
    assert nfat <= 109, "arquivo grande demais para este gerador"
    fat = [FATSECT] * nfat
    corpo = bytearray()

    def cadeia(dados):
        k = nsec(len(dados)); ini = len(fat)
        for j in range(k):
            fat.append(len(fat) + 1 if j < k - 1 else END)
        corpo.extend(dados + b"\0" * (k * 512 - len(dados)))
        return ini if k else END

    # diretorio (reservado agora, escrito depois)
    dir_ini = len(fat); fat.extend(range(dir_ini + 1, dir_ini + ndir)); fat.append(END)
    corpo.extend(b"\0" * (ndir * 512))
    mf_ini = cadeia(b"".join(struct.pack("<I", v) for v in minifat)) if minifat else END
    ents[0]["ini"] = cadeia(bytes(mini)) if mini else END
    ents[0]["tam"] = len(mini)
    for e in grandes:
        e["ini"] = cadeia(e["dados"])
    fat += [FREE] * (nfat * 128 - len(fat))

    chave = lambda i: (len(ents[i]["nome"]), ents[i]["nome"].upper())
    for e in ents:
        e["esq"] = e["dir"] = NOSTREAM
        fs = sorted(e["filhos"], key=chave)
        e["filho"] = fs[0] if fs else NOSTREAM
        for a, b in zip(fs, fs[1:]):
            ents[a]["dir"] = b
    dirb = bytearray()
    for e in ents:
        nm = e["nome"].encode("utf-16-le") + b"\0\0"
        tam = e.get("tam", len(e["dados"]) if e["dados"] is not None else 0)
        ini = e.get("ini", END if e["tipo"] == 2 else 0) if e["tipo"] != 1 else 0
        dirb += (nm.ljust(64, b"\0") + struct.pack("<HBB3I", len(nm), e["tipo"], 1,
                 e["esq"], e["dir"], e["filho"]) + b"\0" * 16 + b"\0" * 4 + b"\0" * 16
                 + struct.pack("<IQ", ini, tam))
    for _ in range(ndir * 4 - len(ents)):
        dirb += b"\0" * 64 + struct.pack("<HBB3I", 0, 0, 0, NOSTREAM, NOSTREAM, NOSTREAM) + b"\0" * 48
    corpo[0:len(dirb)] = dirb

    difat = list(range(nfat)) + [FREE] * (109 - nfat)
    cab = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 16 + struct.pack(
        "<HHHHH6sIIIIIIIII", 0x3E, 3, 0xFFFE, 9, 6, b"\0" * 6, 0, nfat, dir_ini, 0, 4096,
        mf_ini, nmf, END, 0) + struct.pack("<109I", *difat))
    fatb = b"".join(struct.pack("<I", v) for v in fat)
    return cab + fatb + bytes(corpo)


def _props(itens, cab):
    out = bytearray(cab)
    for tag, tam in itens:
        out += struct.pack("<IIQ", tag, 6, tam)
    return bytes(out)


def g_msg(r):
    u = lambda s: s.encode("utf-16-le")
    assunto, de, para = frase(r, r.randint(2, 7)), email(r), email(r)
    corpo = texto(r, r.randint(2, 80))
    raiz = {
        "__substg1.0_001A001F": u("IPM.Note"), "__substg1.0_0037001F": u(assunto),
        "__substg1.0_1000001F": u(corpo), "__substg1.0_0C1F001F": u(de),
        "__substg1.0_0C1A001F": u(de.split("@")[0]), "__substg1.0_0E04001F": u(para),
        "__nameid_version1.0": {"__substg1.0_00020102": b"\0" * 16,
                                "__substg1.0_00030102": b"", "__substg1.0_00040102": b""},
        "__recip_version1.0_#00000000": {
            "__substg1.0_3001001F": u(para), "__substg1.0_3003001F": u(para),
            "__properties_version1.0": _props([(0x3001001F, len(u(para)) + 2)], b"\0" * 8)},
    }
    nanexo = 0
    if r.random() < .5:
        nanexo = 1
        dados = g_jpeg(r) if r.random() < .5 else os.urandom(r.randint(2000, 600000))
        raiz["__attach_version1.0_#00000000"] = {
            "__substg1.0_3707001F": u("anexo.jpg" if dados[:2] == b"\xff\xd8" else "dados.bin"),
            "__substg1.0_37010102": dados,
            "__properties_version1.0": _props([(0x37010102, len(dados))], b"\0" * 8)}
    raiz["__properties_version1.0"] = _props(
        [(0x0037001F, len(u(assunto)) + 2), (0x1000001F, len(u(corpo)) + 2)],
        b"\0" * 8 + struct.pack("<IIII", 1, nanexo, 1, nanexo) + b"\0" * 8)
    return cfb(raiz)


GERA = {"JPEG": ("jpg", g_jpeg), "PNG": ("png", g_png), "TIFF": ("tif", g_tiff),
        "ODT": ("odt", lambda r: odf(r, "text")), "ODS": ("ods", lambda r: odf(r, "spreadsheet")),
        "ODP": ("odp", lambda r: odf(r, "presentation")), "SQL": ("sql", g_sql),
        "EML": ("eml", g_eml), "MSG": ("msg", g_msg), "JEX": ("jex", g_jex)}

if __name__ == "__main__":
    saida = sys.argv[1] if len(sys.argv) > 1 else "amostras"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    so = sys.argv[3].split(",") if len(sys.argv) > 3 else list(GERA)
    for cls, (ext, fn) in GERA.items():
        if cls not in so:
            continue
        os.makedirs(os.path.join(saida, cls), exist_ok=True)
        r = random.Random(f"{cls}-2026")
        for i in range(1, n + 1):
            with open(os.path.join(saida, cls, f"{cls.lower()}_{i}.{ext}"), "wb") as fh:
                fh.write(fn(r))
        print(cls, n)

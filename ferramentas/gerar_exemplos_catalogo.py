"""
Gera exemplos SINTETICOS das extensoes do catalogo, para o treinamento
(comando treinar-catalogo). Nenhum dado pessoal: tudo e produzido aqui.

    python3 gerar_exemplos_catalogo.py <pasta_extensoes_novas> [N] [EXT,EXT,...]
        [--pdf <pasta com PDFs prontos>]

Roda no Kali/Linux. Ferramentas: ffmpeg, ImageMagick (magick), ghostscript
(gs), 7z, rar, x86_64-w64-mingw32-gcc, xorriso. O resto e Python puro
(PCAP, PCAPNG, LNK, SQLite, ZIP, EPUB, JAR, APK, GZ, XZ e os de texto sao
escritos seguindo a especificacao de cada formato).

Desenvolvido por Islan Amorim Bezerra - Dejavu Forensics 2.0
"""
import gzip
import lzma
import os
import random
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed

PAL = ("analise recuperacao forense cluster particao imagem disco arquivo "
       "assinatura cabecalho rodape estrutura rede neural histograma classe "
       "amostra teste medicao resultado tabela relatorio extensao pericia "
       "evidencia integridade hash setor bloco dados metodo laudo perito "
       "dispositivo memoria registro sistema usuario acesso rede pacote "
       "protocolo servidor cliente sessao data hora local evento").split()


def frase(r, n=None):
    n = n or r.randint(5, 16)
    s = " ".join(r.choice(PAL) for _ in range(n))
    return s[0].upper() + s[1:] + "."


def texto(r, k=None):
    return "\n".join(frase(r) for _ in range(k or r.randint(3, 40)))


def cmd(args, cwd=None):
    subprocess.run(args, check=True, cwd=cwd, timeout=300,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def conteudo(r):
    """Bytes variados para compactar: texto, tabela, binario, padrao."""
    t = r.random()
    n = r.randint(2_000, 1_500_000)
    if t < 0.35:
        return texto(r, r.randint(20, 3000)).encode()[:n]
    if t < 0.55:
        return "\n".join(",".join(str(r.randint(0, 99999)) for _ in range(8))
                         for _ in range(n // 40)).encode()
    if t < 0.8:
        return r.randbytes(n)
    blocos = [r.randbytes(r.randint(16, 512)) for _ in range(8)]
    return b"".join(r.choice(blocos) for _ in range(n // 256))


def pasta_aleatoria(r, d, k=None):
    for j in range(k or r.randint(1, 6)):
        sub = os.path.join(d, r.choice(["", "docs", "dados", "img/2025"]))
        os.makedirs(sub, exist_ok=True)
        with open(os.path.join(sub, f"arq_{j}_{r.randint(0, 9999)}"
                                    f".{r.choice(['txt', 'bin', 'csv', 'dat'])}"),
                  "wb") as fh:
            fh.write(conteudo(r)[:r.randint(500, 400_000)])


# ------------------------------------------------------------ imagem
def g_gif(i, out, r):
    w, h = r.randint(32, 640), r.randint(32, 480)
    if r.random() < 0.3:
        cmd(["magick", "-seed", str(i), "-delay", "20", "-size", f"{w}x{h}",
             *(["plasma:fractal"] * r.randint(2, 5)), "-loop", "0",
             "-colors", str(r.choice([16, 64, 256])), out])
    else:
        cmd(["magick", "-seed", str(i), "-size", f"{w}x{h}", "plasma:fractal",
             "-colors", str(r.choice([2, 16, 64, 256])), out])


def g_bmp(i, out, r):
    w, h = r.randint(16, 800), r.randint(16, 600)
    tipo = r.choice(["BMP3:", "BMP:", "BMP:"])
    extra = ["-type", "Palette"] if r.random() < 0.3 else []
    cmd(["magick", "-seed", str(i), "-size", f"{w}x{h}", "plasma:fractal",
         *extra, tipo + out])


def g_heic(i, out, r):
    w, h = r.randint(64, 800), r.randint(64, 600)
    cmd(["magick", "-seed", str(i), "-size", f"{w}x{h}", "plasma:fractal",
         "-quality", str(r.randint(30, 95)), out])


FONTES_V = ["testsrc2", "mandelbrot", "cellauto", "life", "rgbtestsrc",
            "smptebars", "testsrc"]


def _video(i, out, r, vcodec, acodec=None, extra=()):
    w, h = r.choice([(160, 120), (176, 144), (320, 240), (352, 288), (240, 160)])
    d = round(r.uniform(0.5, 3.0), 2)
    fps = r.choice([10, 15, 24, 25])
    src = r.choice(FONTES_V)
    entrada = ["-f", "lavfi", "-i", f"{src}=size={w}x{h}:rate={fps}"]
    if src in ("mandelbrot", "cellauto", "life"):
        entrada = ["-f", "lavfi", "-i", f"{src}=size={w}x{h}:rate={fps}"]
    a = []
    if acodec and r.random() < 0.7:
        a = ["-f", "lavfi", "-i", f"sine=frequency={r.randint(100, 2000)}:"
                                   f"sample_rate=44100", *[]]
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *entrada, *a,
            "-t", str(d), "-c:v", *vcodec, "-pix_fmt", "yuv420p"]
    if a:
        args += ["-c:a", *acodec, "-shortest"]
    cmd(args + list(extra) + [out])


def g_mp4(i, out, r):
    _video(i, out, r, r.choice([["libx264", "-preset", "ultrafast"], ["mpeg4"]]),
           ["aac"])


def g_mov(i, out, r):
    _video(i, out, r, r.choice([["libx264", "-preset", "ultrafast"], ["mpeg4"]]),
           ["aac"])


def g_avi(i, out, r):
    _video(i, out, r, r.choice([["mpeg4"], ["mjpeg"]]), ["libmp3lame"])


def g_mkv(i, out, r):
    _video(i, out, r, r.choice([["libx264", "-preset", "ultrafast"], ["mpeg4"]]),
           ["aac"])


def g_webm(i, out, r):
    _video(i, out, r, ["libvpx", "-deadline", "realtime", "-cpu-used", "8",
                       "-b:v", f"{r.randint(100, 600)}k"], ["libopus"])


def g_webp(i, out, r):
    w, h = r.randint(64, 800), r.randint(64, 600)
    src = r.choice(FONTES_V)
    cmd(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", f"{src}=size={w}x{h}", "-frames:v", "1",
         "-quality", str(r.randint(30, 95)), out])


def _audio(i, out, r, codec):
    d = round(r.uniform(0.5, 8.0), 2)
    sr = r.choice([22050, 32000, 44100, 48000])
    if r.random() < 0.5:
        src = f"sine=frequency={r.randint(80, 4000)}:sample_rate={sr}"
    else:
        src = f"anoisesrc=sample_rate={sr}:amplitude={r.uniform(0.05, 0.8):.2f}" \
              f":color={r.choice(['white', 'pink', 'brown'])}"
    cmd(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", src, "-t", str(d), "-ac", str(r.choice([1, 2])), *codec,
         "-metadata", f"title={frase(r, 3)}", out])


def g_wav(i, out, r):
    _audio(i, out, r, ["-c:a", r.choice(["pcm_s16le", "pcm_u8", "pcm_s24le"])])


def g_mp3(i, out, r):
    _audio(i, out, r, ["-c:a", "libmp3lame", "-b:a", f"{r.choice([64, 96, 128, 192])}k"])


def g_m4a(i, out, r):
    _audio(i, out, r, ["-c:a", "aac", "-b:a", f"{r.choice([64, 96, 128])}k"])


# ------------------------------------------------------------ documentos
_PDFS = []


def g_pdf(i, out, r):
    shutil.copy(_PDFS[i % len(_PDFS)], out)


def g_ps(i, out, r):
    cmd(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=ps2write",
         f"-sOutputFile={out}", _PDFS[(i * 7 + 3) % len(_PDFS)]])


def g_html(i, out, r):
    titulo = frase(r, 4)
    corpo = "".join(f"<p>{frase(r)}</p>\n" if r.random() < 0.7 else
                    "<table>" + "".join(f"<tr><td>{r.randint(0, 999)}</td>"
                                        f"<td>{r.choice(PAL)}</td></tr>"
                                        for _ in range(r.randint(1, 20))) + "</table>\n"
                    for _ in range(r.randint(3, 120)))
    doc = r.choice(["<!DOCTYPE html>", "<!doctype html>", ""])
    estilo = f"<style>p{{margin:{r.randint(0, 20)}px}}</style>" if r.random() < 0.5 else ""
    s = ((f"{doc}\n" if doc else "") + "<html lang=\"pt-br\">\n<head>\n"
         "<meta charset=\"utf-8\">\n"
         f"<title>{titulo}</title>{estilo}\n</head>\n<body>\n<h1>{titulo}</h1>\n"
         f"{corpo}</body>\n</html>\n")
    open(out, "w", encoding="utf-8").write(s)


def g_xml(i, out, r):
    raiz = r.choice(["registros", "catalogo", "eventos", "config", "dados"])
    itens = "".join(f"  <item id=\"{k}\" tipo=\"{r.choice(PAL)}\">"
                    f"<valor>{r.randint(0, 99999)}</valor><nota>{frase(r, 5)}</nota>"
                    f"</item>\n" for k in range(r.randint(1, 400)))
    s = (f"<?xml version=\"1.0\" encoding=\"{r.choice(['UTF-8', 'utf-8'])}\"?>\n"
         f"<{raiz}>\n{itens}</{raiz}>\n")
    open(out, "w", encoding="utf-8").write(s)


def g_kml(i, out, r):
    pts = "".join(f"    <Placemark><name>{frase(r, 2)}</name><Point><coordinates>"
                  f"{r.uniform(-75, -34):.6f},{r.uniform(-33, 5):.6f},0"
                  f"</coordinates></Point></Placemark>\n"
                  for _ in range(r.randint(1, 300)))
    s = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
         "<kml xmlns=\"http://www.opengis.net/kml/2.2\">\n  <Document>\n"
         f"    <name>{frase(r, 3)}</name>\n{pts}  </Document>\n</kml>\n")
    open(out, "w", encoding="utf-8").write(s)


def g_rtf(i, out, r):
    pars = "".join("\\par " + frase(r).replace("\\", "") + "\n"
                   for _ in range(r.randint(3, 200)))
    s = ("{\\rtf1\\ansi\\deff0 {\\fonttbl {\\f0 Times New Roman;}{\\f1 Arial;}}\n"
         f"\\f{r.randint(0, 1)}\\fs{r.choice([20, 22, 24])}\n{pars}}}\n")
    open(out, "w", encoding="ascii").write(s)


def g_vcf(i, out, r):
    cards = []
    for k in range(r.randint(1, 60)):
        n = f"Contato {r.randint(1, 99999)}"
        cards.append("BEGIN:VCARD\r\nVERSION:3.0\r\n"
                     f"FN:{n}\r\nN:{n};;;;\r\n"
                     f"TEL;TYPE=CELL:+55 81 9{r.randint(1000, 9999)}-{r.randint(1000, 9999)}\r\n"
                     f"NOTE:{frase(r, 4)}\r\nEND:VCARD\r\n")
    open(out, "w", encoding="utf-8", newline="").write("".join(cards))


def g_ics(i, out, r):
    evs = "".join("BEGIN:VEVENT\r\n"
                  f"UID:{r.randint(0, 10**9)}@dejavu.teste\r\n"
                  f"DTSTART:2026{r.randint(1, 12):02d}{r.randint(1, 28):02d}T"
                  f"{r.randint(0, 23):02d}0000Z\r\n"
                  f"SUMMARY:{frase(r, 3)}\r\nEND:VEVENT\r\n"
                  for _ in range(r.randint(1, 80)))
    s = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Dejavu//Teste//PT\r\n"
         f"{evs}END:VCALENDAR\r\n")
    open(out, "w", encoding="utf-8", newline="").write(s)


# ------------------------------------------------------------ compactados
def g_gz(i, out, r):
    dados = conteudo(r)
    with open(out, "wb") as fh:
        with gzip.GzipFile(filename=f"dados_{i}.{r.choice(['txt', 'bin', 'log'])}"
                           if r.random() < 0.6 else "", mode="wb", fileobj=fh,
                           compresslevel=r.randint(1, 9),
                           mtime=r.randint(1_400_000_000, 1_800_000_000)) as gz:
            gz.write(dados)


def g_xz(i, out, r):
    chk = r.choice([lzma.CHECK_CRC32, lzma.CHECK_CRC64, lzma.CHECK_SHA256])
    open(out, "wb").write(lzma.compress(conteudo(r), preset=r.randint(0, 6), check=chk))


def g_7z(i, out, r):
    with tempfile.TemporaryDirectory() as d:
        pasta_aleatoria(r, d)
        cmd(["7z", "a", "-bd", f"-mx={r.choice([0, 1, 5, 9])}", out, "."], cwd=d)


def g_rar(i, out, r):
    with tempfile.TemporaryDirectory() as d:
        pasta_aleatoria(r, d)
        cmd(["rar", "a", "-idq", "-r", f"-m{r.randint(0, 5)}", out, "."], cwd=d)


def g_zip(i, out, r):
    with zipfile.ZipFile(out, "w") as z:
        for k in range(r.randint(1, 12)):
            nome = f"{r.choice(['docs', 'fotos', 'dados', 'backup'])}/arq_{k}." \
                   f"{r.choice(['txt', 'csv', 'bin', 'log'])}"
            z.writestr(nome, conteudo(r)[:r.randint(100, 300_000)],
                       compress_type=r.choice([zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED,
                                               zipfile.ZIP_DEFLATED]))


def g_epub(i, out, r):
    caps = r.randint(1, 15)
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0"?><container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/content.opf" '
                   'media-type="application/oebps-package+xml"/></rootfiles></container>',
                   compress_type=zipfile.ZIP_DEFLATED)
        man = "".join(f'<item id="c{k}" href="cap{k}.xhtml" '
                      f'media-type="application/xhtml+xml"/>' for k in range(caps))
        z.writestr("OEBPS/content.opf",
                   f'<?xml version="1.0"?><package version="3.0"><metadata>'
                   f'<dc:title>{frase(r, 3)}</dc:title></metadata><manifest>{man}'
                   f'</manifest></package>', compress_type=zipfile.ZIP_DEFLATED)
        for k in range(caps):
            z.writestr(f"OEBPS/cap{k}.xhtml",
                       "<html><body>" + "".join(f"<p>{frase(r)}</p>"
                                                for _ in range(r.randint(5, 200)))
                       + "</body></html>", compress_type=zipfile.ZIP_DEFLATED)


def _classe_java(nome, strings):
    def utf8(s):
        b = s.encode()
        return b"\x01" + struct.pack(">H", len(b)) + b
    cp = [utf8(nome), b"\x07" + struct.pack(">H", 1),
          utf8("java/lang/Object"), b"\x07" + struct.pack(">H", 3)]
    cp += [utf8(s) for s in strings]
    return (b"\xca\xfe\xba\xbe" + struct.pack(">HH", 0, 52)
            + struct.pack(">H", len(cp) + 1) + b"".join(cp)
            + struct.pack(">HHHHHHH", 0x0021, 2, 4, 0, 0, 0, 0))


def g_jar(i, out, r):
    pac = f"br/dejavu/teste{i}"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/MANIFEST.MF",
                   f"Manifest-Version: 1.0\r\nCreated-By: {r.choice(['17', '21'])}"
                   f" (Teste)\r\nMain-Class: {pac.replace('/', '.')}.Principal\r\n\r\n")
        for k in range(r.randint(1, 40)):
            nome = f"{pac}/Classe{k}"
            z.writestr(nome + ".class",
                       _classe_java(nome, [frase(r, 3) for _ in range(r.randint(1, 30))]))
        if r.random() < 0.3:
            z.writestr("config.properties", f"versao={r.randint(1, 9)}\n")


def g_apk(i, out, r):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        axml = struct.pack("<HHI", 0x0003, 0x0008, 0) + r.randbytes(r.randint(400, 4000))
        z.writestr("AndroidManifest.xml", axml)
        z.writestr("classes.dex", b"dex\n035\x00" + r.randbytes(r.randint(2000, 400_000)))
        z.writestr("resources.arsc", struct.pack("<HHI", 0x0002, 0x000C, 0)
                   + r.randbytes(r.randint(500, 50_000)), compress_type=zipfile.ZIP_STORED)
        for k in range(r.randint(1, 20)):
            z.writestr(f"res/drawable/ic_{k}.png", b"\x89PNG\r\n\x1a\n" + r.randbytes(300),
                       compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\n\r\n")
        z.writestr("META-INF/CERT.SF", "Signature-Version: 1.0\r\n\r\n")
        z.writestr("META-INF/CERT.RSA", r.randbytes(1200))


# ------------------------------------------------------------ banco / rede
def g_sqlite(i, out, r):
    con = sqlite3.connect(out)
    con.execute(f"PRAGMA page_size={r.choice([1024, 2048, 4096, 8192, 16384])}")
    for t in range(r.randint(1, 5)):
        cols = r.randint(2, 8)
        con.execute(f"CREATE TABLE t{t} (id INTEGER PRIMARY KEY, "
                    + ", ".join(f"c{c} {r.choice(['TEXT', 'INTEGER', 'REAL', 'BLOB'])}"
                                for c in range(cols)) + ")")
        linhas = [(None, *[r.choice([frase(r, 3), r.randint(0, 10**6), r.random(),
                                     r.randbytes(r.randint(1, 64))])
                           for _ in range(cols)]) for _ in range(r.randint(5, 3000))]
        con.executemany(f"INSERT INTO t{t} VALUES ({','.join('?' * (cols + 1))})", linhas)
        if r.random() < 0.4:
            con.execute(f"CREATE INDEX i{t} ON t{t}(c0)")
    con.commit()
    con.close()


def _pacote(r):
    payload = r.randbytes(r.randint(0, 1400))
    if r.random() < 0.5:
        l4 = struct.pack(">HHIIBBHHH", r.randint(1024, 65535), r.choice([80, 443, 22, 53]),
                         r.getrandbits(32), r.getrandbits(32), 0x50, 0x18,
                         r.randint(1000, 65535), 0, 0)
        proto = 6
    else:
        l4 = struct.pack(">HHHH", r.randint(1024, 65535), r.choice([53, 123, 5353]),
                         8 + len(payload), 0)
        proto = 17
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(l4) + len(payload),
                     r.getrandbits(16), 0, 64, proto, 0,
                     bytes([10, 0, r.randint(0, 255), r.randint(1, 254)]),
                     bytes([r.choice([8, 172, 192]), r.randint(0, 255),
                            r.randint(0, 255), r.randint(1, 254)]))
    eth = r.randbytes(12) + b"\x08\x00"
    return eth + ip + l4 + payload


def g_pcap(i, out, r):
    nano = r.random() < 0.2
    snap = r.choice([65535, 262144])
    ts = r.randint(1_420_000_000, 1_780_000_000)
    with open(out, "wb") as fh:
        fh.write(struct.pack("<IHHiIII", 0xA1B23C4D if nano else 0xA1B2C3D4,
                             2, 4, 0, 0, snap, 1))
        for _ in range(r.randint(2, 800)):
            p = _pacote(r)
            ts += r.randint(0, 3)
            fh.write(struct.pack("<IIII", ts, r.randint(0, 999_999), len(p), len(p)) + p)


def _bloco_ng(tipo, corpo):
    corpo += b"\x00" * ((-len(corpo)) % 4)
    tam = 12 + len(corpo)
    return struct.pack("<II", tipo, tam) + corpo + struct.pack("<I", tam)


def g_pcapng(i, out, r):
    shb = struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1)
    if r.random() < 0.5:
        app = f"Dejavu gerador {r.randint(1, 9)}".encode()
        shb += struct.pack("<HH", 4, len(app)) + app + b"\x00" * ((-len(app)) % 4)
        shb += struct.pack("<HH", 0, 0)
    blocos = [_bloco_ng(0x0A0D0D0A, shb),
              _bloco_ng(1, struct.pack("<HHI", 1, 0, r.choice([65535, 262144])))]
    ts = r.randint(1_420_000_000, 1_780_000_000) * 1_000_000
    for _ in range(r.randint(2, 800)):
        p = _pacote(r)
        ts += r.randint(0, 3_000_000)
        blocos.append(_bloco_ng(6, struct.pack("<IIIII", 0, ts >> 32, ts & 0xFFFFFFFF,
                                               len(p), len(p)) + p))
    open(out, "wb").write(b"".join(blocos))


# ------------------------------------------------------------ executaveis
def g_exe(i, out, r):
    funcs = []
    for k in range(r.randint(1, 60)):
        funcs.append(f"int f{k}(int x){{int s=0;for(int i=0;i<x;i++)s+=i*{r.randint(1, 99)};"
                     f"return s^{r.randint(0, 9999)};}}")
    strs = ",".join('"' + frase(r, 4) + '"' for _ in range(r.randint(1, 200)))
    tab = ",".join(str(r.randint(0, 255)) for _ in range(r.randint(0, 50_000)))
    src = ("#include <stdio.h>\n" + "\n".join(funcs)
           + f"\nconst char*S[]={{{strs}}};\nunsigned char T[]={{{tab or '0'}}};\n"
           "int main(int c,char**v){printf(\"%s %d\\n\",S[c%(sizeof(S)/sizeof(*S))],"
           "T[c%sizeof(T)]+f0(c));return 0;}\n")
    with tempfile.TemporaryDirectory() as d:
        c = os.path.join(d, "p.c")
        open(c, "w").write(src)
        cmd(["x86_64-w64-mingw32-gcc", r.choice(["-O0", "-O1", "-O2", "-Os"]),
             *(["-s"] if r.random() < 0.5 else []), "-o", out, c])


def g_lnk(i, out, r):
    uni = r.random() < 0.85
    bits = {0x01: r.random() < 0.9, 0x02: True, 0x04: r.random() < 0.5,
            0x08: r.random() < 0.8, 0x10: r.random() < 0.7, 0x20: r.random() < 0.3,
            0x40: r.random() < 0.3, 0x80: uni}
    flags = sum(b for b, on in bits.items() if on)
    alvo = (f"C:\\Users\\usuario\\{r.choice(['Documents', 'Desktop', 'Downloads'])}\\"
            f"{r.choice(PAL)}_{r.randint(1, 9999)}.{r.choice(['docx', 'pdf', 'xlsx', 'exe', 'jpg'])}")
    ft = lambda: r.randint(130_000_000_000_000_000, 134_000_000_000_000_000)
    cab = (struct.pack("<I", 0x4C) + bytes.fromhex("0114020000000000c000000000000046")
           + struct.pack("<II", flags, r.choice([0x20, 0x10, 0x80]))
           + struct.pack("<QQQ", ft(), ft(), ft())
           + struct.pack("<IiIH", r.randint(0, 10**8), 0, 1, 0) + b"\x00" * 10)
    partes = [cab]
    if flags & 0x01:
        itens = b"".join(struct.pack("<H", 2 + n) + r.randbytes(n)
                         for n in [r.randint(10, 60) for _ in range(r.randint(1, 6))])
        partes.append(struct.pack("<H", len(itens) + 2) + itens + b"\x00\x00")
    if flags & 0x02:
        vol = struct.pack("<IIII", 0, 3, r.getrandbits(32), 0x10) + b"OS\x00"
        vol = struct.pack("<I", len(vol)) + vol[4:]
        base = alvo.encode("latin1") + b"\x00"
        hdr = 0x1C
        info = (struct.pack("<IIIIIII", 0, hdr, 1, hdr, hdr + len(vol), 0,
                            hdr + len(vol) + len(base)) + vol + base + b"\x00")
        partes.append(struct.pack("<I", len(info)) + info[4:])
    for bit in (0x04, 0x08, 0x10, 0x20, 0x40):
        if flags & bit:
            s = {0x04: frase(r, 3), 0x08: "..\\" + alvo.split("\\")[-1],
                 0x10: "C:\\Users\\usuario", 0x20: f"/p {r.randint(1, 99)}",
                 0x40: "%SystemRoot%\\system32\\shell32.dll"}[bit]
            partes.append(struct.pack("<H", len(s)) +
                          (s.encode("utf-16-le") if uni else s.encode("latin1")))
    if r.random() < 0.6:
        partes.append(struct.pack("<II", 0x60, 0xA0000003) + r.randbytes(0x58))
    partes.append(b"\x00\x00\x00\x00")
    open(out, "wb").write(b"".join(partes))


def g_iso(i, out, r):
    with tempfile.TemporaryDirectory() as d:
        pasta_aleatoria(r, d, r.randint(1, 8))
        cmd(["xorriso", "-as", "mkisofs", "-quiet", "-V", f"DEJAVU_{i}",
             *(["-J", "-R"] if r.random() < 0.7 else []), "-o", out, d])


GERADORES = {
    "pdf": g_pdf, "ps": g_ps, "gif": g_gif, "bmp": g_bmp, "heic": g_heic,
    "webp": g_webp, "wav": g_wav, "mp3": g_mp3, "m4a": g_m4a, "mp4": g_mp4,
    "mov": g_mov, "avi": g_avi, "mkv": g_mkv, "webm": g_webm, "gz": g_gz,
    "xz": g_xz, "7z": g_7z, "rar": g_rar, "zip": g_zip, "epub": g_epub,
    "jar": g_jar, "apk": g_apk, "sqlite": g_sqlite, "pcap": g_pcap,
    "pcapng": g_pcapng, "exe": g_exe, "lnk": g_lnk, "iso": g_iso,
    "html": g_html, "xml": g_xml, "kml": g_kml, "rtf": g_rtf, "vcf": g_vcf,
    "ics": g_ics,
}


def _inicia(pdfs):
    """Cada processo recebe a lista de PDFs (no Python 3.14 o paralelismo
    nao herda as variaveis globais do processo principal)."""
    _PDFS[:] = pdfs


def _um(args):
    ext, i, out = args
    r = random.Random(zlib.crc32(f"{ext}:{i}".encode()))   # reproduzivel
    try:
        GERADORES[ext](i, out, r)
        return os.path.exists(out) and os.path.getsize(out) > 0
    except Exception:                                  # noqa: BLE001
        if os.path.exists(out):
            os.remove(out)
        return False


def main():
    destino = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("-") else 1000
    exts = [e.lower() for e in sys.argv[3].split(",")] \
        if len(sys.argv) > 3 and not sys.argv[3].startswith("-") else list(GERADORES)
    if "--pdf" in sys.argv:
        p = sys.argv[sys.argv.index("--pdf") + 1]
        _PDFS.extend(sorted(os.path.join(p, f) for f in os.listdir(p)
                            if f.lower().endswith(".pdf")))
    # --inicio K: numeracao a partir de K (exemplos novos, fora do treino)
    ini = int(sys.argv[sys.argv.index("--inicio") + 1]) if "--inicio" in sys.argv else 0
    if not _PDFS:
        exts = [e for e in exts if e not in ("pdf", "ps")]
    tarefas = []
    for ext in exts:
        pasta = os.path.join(destino, ext)
        os.makedirs(pasta, exist_ok=True)
        for i in range(ini, ini + n):
            out = os.path.join(pasta, f"{ext}_{i:04d}.{ext}")
            if not os.path.exists(out):
                tarefas.append((ext, i, out))
    feitos = {e: 0 for e in exts}
    falhas = {e: 0 for e in exts}
    with ProcessPoolExecutor(max_workers=os.cpu_count(), initializer=_inicia,
                             initargs=(list(_PDFS),)) as ex:
        futs = {ex.submit(_um, t): t[0] for t in tarefas}
        for k, f in enumerate(as_completed(futs), 1):
            (feitos if f.result() else falhas)[futs[f]] += 1
            if k % 2000 == 0:
                print(f"  {k}/{len(tarefas)}", flush=True)
    for e in exts:
        total = len(os.listdir(os.path.join(destino, e)))
        print(f"{e:<7} {total:>5} arquivos  (falhas nesta rodada: {falhas[e]})")


if __name__ == "__main__":
    main()

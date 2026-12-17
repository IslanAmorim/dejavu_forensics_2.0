"""
Catalogo das 34 extensoes complementares (as 16 iniciais: formats.py).

Cada formato traz o que o motor precisa para recupera-lo:
  assinatura  -- bytes de inicio; em formatos que dividem assinatura, a
                 regra de subtipo (RIFF -> WAV/AVI/WEBP, caixa ftyp ->
                 MP4/MOV/M4A/HEIC, EBML -> MKV/WEBM, ZIP -> EPUB/APK/JAR,
                 texto -> HTML/XML/KML/RTF/VCF/ICS)
  fim         -- o tamanho exato tirado da propria estrutura: caixas do MP4,
                 blocos do RAR, secoes do EXE, registros do PCAP, paginas do
                 SQLite, fluxo comprimido do GZ/XZ ...
  validacao   -- conferencia rapida no primeiro cluster, para assinaturas
                 curtas ("MZ", "BM") que aparecem por acaso no disco.

Protocolo das funcoes de fim: inteiro = fim exato; None = os dados acabaram
antes do fim (o carver le mais); -1 = estrutura invalida (falso inicio).

Um formato do catalogo so passa a valer depois de APROVADO no treinamento
(extensoes.json, regra >= 80% na recuperacao e na rede). Ate la, o motor
continua exatamente com as 16 classes do conjunto inicial.
"""

from __future__ import annotations

import lzma
import struct
import zipfile
import zlib

INVALIDO = -1


def _u16(d, o, e="<"):
    return struct.unpack_from(e + "H", d, o)[0]


def _u32(d, o, e="<"):
    return struct.unpack_from(e + "I", d, o)[0]


def _u64(d, o, e="<"):
    return struct.unpack_from(e + "Q", d, o)[0]


class _Falta(Exception):
    """Os dados acabaram antes do fim do arquivo: o carver precisa ler mais."""


def _passo() -> int:
    from . import extensoes
    return extensoes.PASSO


def _proximo_inicio(d: bytes) -> int:
    from . import extensoes
    return extensoes._proximo_inicio(d)


# ------------------------------------------------------------ PDF / PS
def _fim_eof(d: bytes, ini: int):
    """O ULTIMO %%EOF antes do proximo arquivo (+ quebra de linha): arquivo
    editado tem um %%EOF por revisao."""
    lim = _proximo_inicio(d)
    p = d.rfind(b"%%EOF", ini, lim)
    if p < 0:
        return None
    e = p + 5
    k = 0
    while k < 2 and e < lim and d[e] in b"\r\n":
        if k and d[e] == 13 and d[e - 1] == 10:
            break                               # LF CR nao e quebra: ja e sobra
        e += 1
        k += 1
    return e


def fim_pdf(d):
    return _fim_eof(d, 5) if d[:5] == b"%PDF-" else INVALIDO


def fim_ps(d):
    """Como o PDF, mas o PostScript pode ter %%EOF INTERNO (EPS embutido):
    se depois dele ainda vem texto PostScript, o arquivo nao acabou."""
    if d[:4] != b"%!PS":
        return INVALIDO
    e = _fim_eof(d, 4)
    if e is None:
        # Sem %%EOF (a norma nao obriga): acaba onde o texto acaba, pelos
        # zeros que completam o setor ou pelo arquivo seguinte.
        from . import formats
        z = formats.fim_do_setor(bytes(d))
        lim = _proximo_inicio(d)
        if z and z <= lim:
            return z
        return formats.text_end(bytes(d[:lim])) or None if lim < len(d) else None
    lim = _proximo_inicio(d)
    resto = bytes(d[e:min(e + 256, lim)])
    # Zero logo depois do %%EOF e a sobra do setor (PostScript e texto): o
    # arquivo acabou, mesmo que um texto venha no cluster seguinte.
    if e >= lim or resto[:1] == b"\x00":
        return e
    if len(resto) < 64 and e + 64 > len(d):
        return None                             # nao da para saber: le mais
    imprimivel = sum(32 <= b < 127 or b in (9, 10, 13) for b in resto)
    return None if imprimivel > 0.95 * len(resto) else e


# ------------------------------------------------------------ imagens
def _pula_subblocos(d, p):
    while True:
        if p >= len(d):
            raise _Falta
        n = d[p]
        p += 1
        if n == 0:
            return p
        p += n


def fim_gif(d):
    """Percorre os blocos do GIF ate o terminador 0x3B."""
    if d[:6] not in (b"GIF87a", b"GIF89a"):
        return INVALIDO
    if len(d) < 13:
        return None
    try:
        p = 13
        if d[10] & 0x80:
            p += 3 * (2 ** ((d[10] & 7) + 1))
        while True:
            if p >= len(d):
                raise _Falta
            b = d[p]
            if b == 0x3B:
                return p + 1
            if b == 0x21:                       # extensao
                p = _pula_subblocos(d, p + 2)
            elif b == 0x2C:                     # imagem
                if p + 10 > len(d):
                    raise _Falta
                f = d[p + 9]
                p += 10
                if f & 0x80:
                    p += 3 * (2 ** ((f & 7) + 1))
                p = _pula_subblocos(d, p + 1)   # +1: tamanho minimo do LZW
            else:
                return INVALIDO
    except _Falta:
        return None


def fim_bmp(d):
    if d[:2] != b"BM" or len(d) < 18:
        return INVALIDO
    tam, off, dib = _u32(d, 2), _u32(d, 10), _u32(d, 14)
    if dib not in (12, 40, 52, 56, 64, 108, 124) or not (26 <= off < tam) \
            or tam > (512 << 20):
        return INVALIDO
    return tam


# ------------------------------------------------------------ RIFF
def fim_riff(d):
    if d[:4] != b"RIFF" or len(d) < 12:
        return INVALIDO
    return _u32(d, 4) + 8       # quem grava tamanho impar nao poe byte de pad


def sub_riff(d):
    return {b"WAVE": "WAV", b"AVI ": "AVI", b"WEBP": "WEBP"}.get(bytes(d[8:12]))


# ------------------------------------------------------------ ISO BMFF (MP4 ...)
def _tipo_ok(t: bytes) -> bool:
    return len(t) == 4 and all(32 <= c < 127 or c == 0xA9 for c in t)


# Caixas que a ISO/IEC 14496-12 e o QuickTime permitem no topo do arquivo.
_TOPO = frozenset(b"moov mdat free skip wide uuid meta moof mfra sidx styp "
                  b"pnot udta PICT emsg prft ssix pdin".split())


def fim_caixas(d):
    """Soma as caixas de topo (tamanho + tipo) ate a primeira invalida.

    Depois de vistos o indice (moov/meta) e os dados (mdat) o arquivo ja esta
    completo: dai em diante so continua se a caixa for conhecida. O ruido do
    slack imita uma caixa (quatro letras imprimiveis) em 2% das vezes, e numa
    delas o "tamanho" sorteado engoliu 14 MB de arquivos vizinhos.
    """
    if d[4:8] not in (b"ftyp", b"wide"):        # QuickTime antigo: "wide"
        return INVALIDO
    p = 0
    vistas = set()
    while True:
        completo = b"mdat" in vistas and vistas & {b"moov", b"meta"}
        if p + 8 > len(d):
            return None
        tam, tipo = _u32(d, p, ">"), bytes(d[p + 4:p + 8])
        if p > 0 and tipo == b"ftyp":           # ja e o arquivo seguinte
            return p
        if not _tipo_ok(tipo) or (completo and tipo not in _TOPO):
            return p if p > 0 else INVALIDO
        vistas.add(tipo)
        if tam == 1:
            if p + 16 > len(d):
                return None
            tam = _u64(d, p + 8, ">")
        if tam < 8:
            return p if p > 0 else INVALIDO
        p += tam


def sub_caixas(d):
    marca = bytes(d[8:12])
    if marca == b"qt  " or d[4:8] == b"wide":
        return "MOV"
    if marca in (b"M4A ", b"M4B "):
        return "M4A"
    if marca in (b"heic", b"heix", b"mif1", b"msf1", b"heim", b"heis", b"hevc"):
        return "HEIC"
    return "MP4" if _tipo_ok(marca) else None


# ------------------------------------------------------------ EBML (MKV/WEBM)
def _vint(d, p):
    if p >= len(d):
        raise _Falta
    b = d[p]
    n, m = 1, 0x80
    while n <= 8 and not b & m:
        n += 1
        m >>= 1
    if n > 8:
        raise ValueError
    if p + n > len(d):
        raise _Falta
    v = b & (m - 1)
    for i in range(1, n):
        v = (v << 8) | d[p + i]
    return v, n


def _elemento(d, p):
    _, ni = _vint(d, p)
    tam, nt = _vint(d, p + ni)
    return ni, nt, tam


def fim_ebml(d):
    if d[:4] != b"\x1a\x45\xdf\xa3":
        return INVALIDO
    try:
        ni, nt, tam = _elemento(d, 0)
        p = ni + nt + tam                       # fim do cabecalho EBML
        if p + 4 > len(d):
            return None
        if d[p:p + 4] != b"\x18\x53\x80\x67":   # Segment
            return INVALIDO
        ni, nt, tam = _elemento(d, p)
        if tam == (1 << (7 * nt)) - 1:          # tamanho desconhecido
            return INVALIDO
        return p + ni + nt + tam
    except _Falta:
        return None
    except ValueError:
        return INVALIDO


def sub_ebml(d):
    i = bytes(d[:64]).find(b"\x42\x82", 4)      # DocType
    if i < 0:
        return None
    try:
        tam, n = _vint(d, i + 2)
    except (_Falta, ValueError):
        return None
    return {b"webm": "WEBM", b"matroska": "MKV"}.get(bytes(d[i + 2 + n:i + 2 + n + tam]))


# ------------------------------------------------------------ MP3
_BR1 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_BR2 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
_SR = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def _quadro_mp3(d, p):
    if p + 4 > len(d):
        raise _Falta
    h = _u32(d, p, ">")
    if (h >> 21) & 0x7FF != 0x7FF:
        return 0
    ver, camada = (h >> 19) & 3, (h >> 17) & 3
    bri, sri, pad = (h >> 12) & 15, (h >> 10) & 3, (h >> 9) & 1
    if ver == 1 or camada != 1 or bri in (0, 15) or sri == 3:
        return 0
    sr = _SR[ver][sri]
    if ver == 3:
        return 144000 * _BR1[bri] // sr + pad
    return 72000 * _BR2[bri] // sr + pad


def fim_mp3(d):
    """Tag ID3v2 + quadros MPEG (cada um diz o proprio tamanho) + tag ID3v1."""
    if len(d) < 10:
        return INVALIDO
    p = n = 0
    if d[:3] == b"ID3":
        s = d[6:10]
        p = 10 + ((s[0] << 21) | (s[1] << 14) | (s[2] << 7) | s[3])
        if d[5] & 0x10:
            p += 10
    elif d[0] != 0xFF:
        return INVALIDO
    try:
        while True:
            q = _quadro_mp3(d, p)
            if q == 0:
                break
            p += q
            n += 1
    except _Falta:
        return None
    if n < 2:
        return INVALIDO
    if d[p:p + 3] == b"TAG":
        p += 128
    return p


# ------------------------------------------------------------ compactados
def fim_gz(d):
    if d[:3] != b"\x1f\x8b\x08":
        return INVALIDO
    o = zlib.decompressobj(31)
    try:
        o.decompress(bytes(d))
    except zlib.error:
        return INVALIDO
    return len(d) - len(o.unused_data) if o.eof else None


def fim_xz(d):
    if d[:6] != b"\xfd7zXZ\x00":
        return INVALIDO
    o = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    try:
        o.decompress(bytes(d))
    except lzma.LZMAError:
        return INVALIDO
    return len(d) - len(o.unused_data) if o.eof else None


def fim_7z(d):
    if d[:6] != b"7z\xbc\xaf\x27\x1c":
        return INVALIDO
    if len(d) < 32:
        return None
    return 32 + _u64(d, 12) + _u64(d, 20)


def _vint_rar(d, p):
    v = s = 0
    while True:
        if p >= len(d):
            raise _Falta
        b = d[p]
        v |= (b & 0x7F) << s
        p += 1
        s += 7
        if not b & 0x80:
            return v, p
        if s > 63:
            raise ValueError


def fim_rar(d):
    """Percorre os blocos do RAR (5 ou 4) ate o bloco de fim de arquivo."""
    try:
        if d[:8] == b"Rar!\x1a\x07\x01\x00":           # RAR5
            p = 8
            while True:
                tam, q = _vint_rar(d, p + 4)
                ini = q
                tipo, q = _vint_rar(d, q)
                flags, q = _vint_rar(d, q)
                if flags & 1:
                    _, q = _vint_rar(d, q)
                dados = 0
                if flags & 2:
                    dados, q = _vint_rar(d, q)
                if not 1 <= tipo <= 5 or tam > (2 << 20):
                    return INVALIDO
                fim = ini + tam + dados
                if tipo == 5:
                    return fim
                p = fim
        if d[:7] == b"Rar!\x1a\x07\x00":               # RAR4
            p, n = 7, 0                     # n: arquivos ja vistos
            while True:
                if p + 11 > len(d):
                    return None
                tipo, flags, tam = d[p + 2], _u16(d, p + 3), _u16(d, p + 5)
                # RAR 2 e anteriores nao tem bloco de fim: acaba no primeiro
                # bloco que nao confere.
                if tam < 7 or not 0x72 <= tipo <= 0x7B:
                    return p if n else INVALIDO
                if n and p + tam <= len(d):
                    # comentario dentro do cabecalho: o CRC nao cobre tudo
                    coment = tipo == 0x74 and flags & 8 and tam > 32 and \
                        0x30 <= d[p + 25] <= 0x35
                    crc = zlib.crc32(bytes(d[p + 2:p + tam])) & 0xFFFF
                    if not coment and crc != _u16(d, p):
                        return p
                extra = _u32(d, p + 7) if (flags & 0x8000 or tipo == 0x74) else 0
                if tipo == 0x7B:
                    return p + tam
                n += tipo == 0x74
                p += tam + extra
    except _Falta:
        return None
    except (ValueError, struct.error):
        return INVALIDO
    return INVALIDO


# ------------------------------------------------------------ banco e rede
def fim_sqlite(d):
    if d[:16] != b"SQLite format 3\x00":
        return INVALIDO
    if len(d) < 100:
        return None
    pg = _u16(d, 16, ">")
    pg = 65536 if pg == 1 else pg
    n = _u32(d, 28, ">")
    if pg < 512 or pg & (pg - 1) or n == 0:
        return INVALIDO
    return pg * n


_PCAP = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">",
         b"\x4d\x3c\xb2\xa1": "<", b"\xa1\xb2\x3c\x4d": ">"}


def fim_pcap(d):
    """Registros (cabecalho de 16 bytes + pacote) ate o primeiro implausivel:
    o pcap nao tem marca de fim."""
    e = _PCAP.get(bytes(d[:4]))
    if not e:
        return INVALIDO
    if len(d) < 24:
        return None
    snap = _u32(d, 16, e)
    p, n = 24, 0
    while True:
        if p + 16 > len(d):
            return None
        # A data nao serve de teste: captura anonimizada ou gerada tem 0.
        # Registro todo zerado e a sobra do setor, nao um pacote.
        _, sub, inc, orig = struct.unpack_from(e + "IIII", d, p)
        if not orig or sub >= 1000000000 or inc > max(snap, 65535) \
                or inc > orig or orig > 262144:
            return p if n else INVALIDO
        if p + 16 + inc > len(d):
            return None
        p += 16 + inc
        n += 1


def fim_pcapng(d):
    if d[:4] != b"\x0a\x0d\x0d\x0a":
        return INVALIDO
    if len(d) < 12:
        return None
    bom = bytes(d[8:12])
    e = "<" if bom == b"\x4d\x3c\x2b\x1a" else (">" if bom == b"\x1a\x2b\x3c\x4d" else None)
    if not e:
        return INVALIDO
    p = 0
    while True:
        if p + 8 > len(d):
            return None
        tipo, tam = struct.unpack_from(e + "II", d, p)
        if p > 0 and tipo == 0x0A0D0D0A and p % _passo() == 0:
            return p              # no inicio de um cluster: outro arquivo
        if tam < 12 or tam % 4 or tam > (16 << 20) or tipo == 0:
            return p if p else INVALIDO
        if p + tam > len(d):
            return None
        if _u32(d, p + tam - 4, e) != tam:
            return p if p else INVALIDO
        p += tam


# ------------------------------------------------------------ executaveis
def fim_exe(d):
    """PE: maior fim entre secoes, tabela de simbolos e certificado."""
    if d[:2] != b"MZ" or len(d) < 0x40:
        return INVALIDO
    pe = _u32(d, 0x3C)
    if pe > 0x10000:
        return INVALIDO
    if pe + 24 > len(d):
        return None
    if d[pe:pe + 4] != b"PE\x00\x00":
        return INVALIDO
    coff = pe + 4
    nsec, psym, nsym, opt_tam = (_u16(d, coff + 2), _u32(d, coff + 8),
                                 _u32(d, coff + 12), _u16(d, coff + 16))
    opt = coff + 20
    tabela = opt + opt_tam
    if tabela + 40 * nsec > len(d):
        return None
    fim = tabela + 40 * nsec
    for i in range(nsec):
        s = tabela + 40 * i
        tam_raw, ptr_raw = _u32(d, s + 16), _u32(d, s + 20)
        if tam_raw:
            fim = max(fim, ptr_raw + tam_raw)
    if psym and nsym:
        st = psym + 18 * nsym
        if st + 4 > len(d):
            return None
        fim = max(fim, st + _u32(d, st))
    magia = _u16(d, opt)
    dd = opt + (96 if magia == 0x10B else 112)
    if dd + 40 <= tabela:
        off_c, tam_c = _u32(d, dd + 32), _u32(d, dd + 36)
        if off_c and tam_c:
            fim = max(fim, off_c + tam_c)
    if fim > len(d):
        return fim
    if fim % _passo() and d[fim:fim + 4] == b"PK\x03\x04":        # lancador com ZIP colado
        from . import formats
        return formats.zip_end(bytes(d), fim) or (None if len(d) - fim < 1 << 20 else fim)
    return fim


_LNK = (b"\x4c\x00\x00\x00\x01\x14\x02\x00\x00\x00\x00\x00"
        b"\xc0\x00\x00\x00\x00\x00\x00\x46")


def fim_lnk(d):
    """Atalho do Windows (MS-SHLLINK): partes opcionais + blocos extras ate
    o bloco terminal."""
    if d[:20] != _LNK:
        return INVALIDO
    flags = _u32(d, 20)
    p = 76
    try:
        if flags & 0x01:
            p += 2 + _u16(d, p)
        if flags & 0x02:
            p += _u32(d, p)
        uni = flags & 0x80
        for bit in (0x04, 0x08, 0x10, 0x20, 0x40):
            if flags & bit:
                p += 2 + _u16(d, p) * (2 if uni else 1)
        for _ in range(64):
            t = _u32(d, p)
            if t < 4:
                return p + 4
            if t > (1 << 20):
                return INVALIDO
            p += t
    except struct.error:
        return None
    return INVALIDO


def fim_iso(d):
    """ISO 9660: numero de blocos x tamanho do bloco (descritor no byte 32768)."""
    if len(d) < 32768 + 132:
        return None
    if d[32769:32774] != b"CD001":
        return INVALIDO
    return _u32(d, 32768 + 80) * _u16(d, 32768 + 128)


# ------------------------------------------------------------ validacoes
def val_exe(h):
    if len(h) < 0x40:
        return False
    pe = _u32(h, 0x3C)
    return 0x40 <= pe <= len(h) - 4 and h[pe:pe + 4] == b"PE\x00\x00"


def val_bmp(h):
    return fim_bmp(h) not in (None, INVALIDO)


def val_pcap(h):
    e = _PCAP.get(bytes(h[:4]))
    return bool(e) and len(h) >= 24 and _u16(h, 4, e) == 2 and _u32(h, 16, e) > 0


def val_pcapng(h):
    return bytes(h[8:12]) in (b"\x4d\x3c\x2b\x1a", b"\x1a\x2b\x3c\x4d")


def val_mp3(h):
    if h[:1] == b"\xff":            # sem tag: quatro quadros seguidos
        p = 0
        try:
            for _ in range(4):
                q = _quadro_mp3(h, p)
                if q < 24:
                    return False
                p += q
        except _Falta:
            return p > 0 and p + 4 > len(h) and len(h) >= 4096
        return True
    return len(h) >= 10 and h[3] in (2, 3, 4) and all(b < 0x80 for b in h[6:10])


def val_gz(h):
    return len(h) >= 10 and not h[3] & 0xE0


def val_caixas(h):
    if h[:8] == b"\x00\x00\x00\x08wide":
        return h[12:16] == b"mdat"
    return len(h) >= 16 and 8 <= _u32(h, 0, ">") <= 4096 and _tipo_ok(h[8:12])


def val_riff(h):
    return sub_riff(h) is not None


def val_ebml(h):
    return sub_ebml(h) is not None


# ------------------------------------------------------------ ZIP: subtipos
def _zip_mimetype(z, nomes):
    if "mimetype" not in nomes:
        return ""
    try:
        return z.read("mimetype")[:64].decode("ascii", "ignore").strip()
    except (KeyError, zipfile.BadZipFile, OSError, RuntimeError):
        return ""


def zip_epub(z, nomes):
    return _zip_mimetype(z, nomes) == "application/epub+zip"


def zip_apk(z, nomes):
    if "AndroidManifest.xml" not in nomes:
        return False
    try:                        # compilado (binario); o do AAR e texto
        return z.read("AndroidManifest.xml")[:4] == b"\x03\x00\x08\x00"
    except (KeyError, zipfile.BadZipFile, OSError, RuntimeError):
        return "classes.dex" in nomes


def zip_jar(z, nomes):
    return "META-INF/MANIFEST.MF" in nomes


def zip_qualquer(z, nomes):
    return True


# ------------------------------------------------------------ texto
def _cabeca(s: bytes) -> bytes:
    s = s[3:] if s[:3] == b"\xef\xbb\xbf" else s
    return s.lstrip(b"\r\n\t ")


def fim_utf16(d):
    """XML ou HTML em UTF-16 (Windows): acaba no primeiro caractere nulo, que
    completa o setor; sem ele (tamanho multiplo de 512), na tag que fecha a raiz."""
    lim = _proximo_inicio(d)
    p = d.find(b"\0\0", 2, lim)
    while p >= 0 and (p & 1 or d[p + 2:p + 4] not in (b"\0\0", b"")):
        p = d.find(b"\0\0", p + 1, lim)
    if p > 0 and p % 512 and not any(d[p:-(-p // 512) * 512]):
        return p
    raiz = marca_xml(bytes(d[2:8192]).decode("utf-16-le", "ignore")
                     .encode("ascii", "replace"))
    if raiz is None:
        return INVALIDO
    m = b"".join(bytes((c, 0)) for c in raiz)
    p = bytes(d[:lim]).rfind(m)
    if p < 0:
        return None if lim == len(d) else INVALIDO
    e = p + len(m)
    while d[e:e + 2] in (b"\r\0", b"\n\0") and e - p - len(m) < 4:
        e += 2
    return e


def txt_html(s):
    c = _cabeca(s)[:64].lower()
    return c.startswith(b"<!doctype html") or c.startswith(b"<html")


def txt_kml(s):
    c = _cabeca(s)
    return c.startswith(b"<kml") or (c.startswith(b"<?xml") and b"<kml" in c[:2048])


def txt_xml(s):
    return _cabeca(s).startswith(b"<?xml")


def marca_xml(buf: bytes) -> bytes | None:
    """Fechamento da tag raiz (</registros>), lida do inicio do proprio XML."""
    p = 0
    while True:
        p = buf.find(b"<", p, 4096)
        if p < 0:
            return None
        if buf[p + 1:p + 2] not in (b"?", b"!"):
            break
        p += 1
    q = p + 1
    while q < min(len(buf), p + 128) and buf[q:q + 1] not in b" >/\t\r\n":
        q += 1
    nome = buf[p + 1:q]
    return b"</" + nome + b">" if nome else None


def txt_rtf(s):
    return _cabeca(s).startswith(b"{\\rtf")


def txt_vcf(s):
    return _cabeca(s).upper().startswith(b"BEGIN:VCARD")


def txt_ics(s):
    return _cabeca(s).upper().startswith(b"BEGIN:VCALENDAR")


def _utf16(t: str) -> bytes:
    return b"\xff\xfe" + t.encode("utf-16-le")


# ------------------------------------------------------------ a tabela
# nome: (extensao, assinaturas [(bytes, offset, familia)], fim, extra)
FORMATOS = {
    "PDF":    ("pdf",  [(b"%PDF-", 0, "PDF")], fim_pdf, {"termina": b"%%EOF"}),
    "PS":     ("ps",   [(b"%!PS", 0, "PS")], fim_ps, {}),
    "GIF":    ("gif",  [(b"GIF87a", 0, "GIF"), (b"GIF89a", 0, "GIF")], fim_gif, {}),
    "BMP":    ("bmp",  [(b"BM", 0, "BMP")], fim_bmp, {"valida": val_bmp}),
    "WAV":    ("wav",  [(b"RIFF", 0, "RIFF")], fim_riff, {"sub": sub_riff, "valida": val_riff}),
    "AVI":    ("avi",  [(b"RIFF", 0, "RIFF")], fim_riff, {"sub": sub_riff, "valida": val_riff}),
    "WEBP":   ("webp", [(b"RIFF", 0, "RIFF")], fim_riff, {"sub": sub_riff, "valida": val_riff}),
    "MP4":    ("mp4",  [(b"ftyp", 4, "ISOBMFF")], fim_caixas, {"sub": sub_caixas, "valida": val_caixas}),
    "MOV":    ("mov",  [(b"ftyp", 4, "ISOBMFF"),
                        (b"\x00\x00\x00\x08wide", 0, "ISOBMFF")], fim_caixas, {"sub": sub_caixas, "valida": val_caixas}),
    "M4A":    ("m4a",  [(b"ftyp", 4, "ISOBMFF")], fim_caixas, {"sub": sub_caixas, "valida": val_caixas}),
    "HEIC":   ("heic", [(b"ftyp", 4, "ISOBMFF")], fim_caixas, {"sub": sub_caixas, "valida": val_caixas}),
    "MKV":    ("mkv",  [(b"\x1a\x45\xdf\xa3", 0, "EBML")], fim_ebml, {"sub": sub_ebml, "valida": val_ebml}),
    "WEBM":   ("webm", [(b"\x1a\x45\xdf\xa3", 0, "EBML")], fim_ebml, {"sub": sub_ebml, "valida": val_ebml}),
    "MP3":    ("mp3",  [(m, 0, "MP3") for m in
                        (b"ID3", b"\xff\xfb", b"\xff\xfa", b"\xff\xf3", b"\xff\xf2")], fim_mp3, {"valida": val_mp3}),
    "GZ":     ("gz",   [(b"\x1f\x8b\x08", 0, "GZ")], fim_gz, {"valida": val_gz}),
    "XZ":     ("xz",   [(b"\xfd7zXZ\x00", 0, "XZ")], fim_xz, {}),
    "7Z":     ("7z",   [(b"7z\xbc\xaf\x27\x1c", 0, "7Z")], fim_7z, {}),
    "RAR":    ("rar",  [(b"Rar!\x1a\x07", 0, "RAR")], fim_rar, {}),
    "SQLITE": ("sqlite", [(b"SQLite format 3\x00", 0, "SQLITE")], fim_sqlite, {}),
    "PCAP":   ("pcap", [(m, 0, "PCAP") for m in _PCAP], fim_pcap, {"valida": val_pcap}),
    "PCAPNG": ("pcapng", [(b"\x0a\x0d\x0d\x0a", 0, "PCAPNG")], fim_pcapng, {"valida": val_pcapng}),
    "EXE":    ("exe",  [(b"MZ", 0, "EXE")], fim_exe, {"valida": val_exe}),
    "LNK":    ("lnk",  [(_LNK, 0, "LNK")], fim_lnk, {}),
    "ISO":    ("iso",  [(b"\x01CD001\x01", 0, "ISO")], fim_iso, {"recuo": 32768}),
    "EPUB":   ("epub", [], None, {"zip": zip_epub}),
    "APK":    ("apk",  [], None, {"zip": zip_apk}),
    "JAR":    ("jar",  [], None, {"zip": zip_jar}),
    "ZIP":    ("zip",  [], None, {"zip": zip_qualquer}),
    "HTML":   ("html", [(_utf16(t), 0, "HTML16") for t in ("<html", "<HTML", "<!DOCTYPE h", "<!DOCTYPE H")],
                        fim_utf16, {"texto": txt_html, "marcador": b"</html>",
                                  "inicio": [b"<!DOCTYPE html", b"<!doctype html",
                                             b"<!DOCTYPE HTML", b"<!Doctype html",
                                             b"<html", b"<HTML"]}),
    "KML":    ("kml",  [], None, {"texto": txt_kml, "marcador": b"</kml>",
                                  "inicio": [b"<?xml", b"<kml"]}),
    "XML":    ("xml",  [(_utf16("<?xml"), 0, "XML16")], fim_utf16, {"texto": txt_xml, "marcador": marca_xml,
                                  "inicio": [b"<?xml"]}),
    "RTF":    ("rtf",  [], None, {"texto": txt_rtf, "marcador": b"}",
                                  "inicio": [b"{\\rtf"]}),
    "VCF":    ("vcf",  [], None, {"texto": txt_vcf, "marcador": b"END:VCARD",
                                  "inicio": [b"BEGIN:VCARD", b"BEGIN:vCard",
                                             b"begin:vcard"]}),
    "ICS":    ("ics",  [], None, {"texto": txt_ics, "marcador": b"END:VCALENDAR",
                                  "inicio": [b"BEGIN:VCALENDAR"]}),
}
# Regras de ZIP e de texto: da mais especifica para a mais geral.
ORDEM_ZIP = ("EPUB", "APK", "JAR", "ZIP")
ORDEM_TEXTO = ("HTML", "KML", "XML", "RTF", "VCF", "ICS")
VIDEO = {"RIFF", "ISOBMFF", "EBML"}
NOMES = tuple(FORMATOS)


def ativar(nome: str):
    """Poe o formato do catalogo nas tabelas do motor (formats e carver)."""
    import sys

    from . import formats as f
    ext, sigs, fim, extra = FORMATOS[nome]
    if nome not in f.CLASSES:
        f.CLASSES.append(nome)
        f.LABEL[nome] = max(f.LABEL.values()) + 1   # nunca repete
    f.EXT[nome] = ext
    familias = set()
    for sig, off, fam in sigs:
        if (sig, off, fam) not in f.MAGICS:
            f.MAGICS.append((sig, off, fam))
        familias.add(fam)
    for fam in familias:
        if fim is not None:
            f.EXTRA_END[fam] = fim
            f.EXTRA_ESTRUTURAL.add(fam)
            f.EXTRA_TERMINATORS[fam] = (extra["termina"],) \
                if extra.get("termina") else ()
            f.EXTRA_MAX[fam] = (1024 if fam in VIDEO else 256) << 20
        if "valida" in extra:
            f.EXTRA_VALIDA[fam] = extra["valida"]
        if "recuo" in extra:
            f.EXTRA_RECUO[fam] = extra["recuo"]
        if "sub" in extra:
            f.EXTRA_SUBCLASS[fam] = extra["sub"]
            f.EXTRA_SUB_ATIVAS.setdefault(fam, set()).add(nome)
        elif fim is not None:
            f.UNAMBIGUOUS[fam] = nome
    if "zip" in extra:
        f.EXTRA_ZIP_RULES[nome] = extra["zip"]
        f.EXTRA_ZIP_ORDEM[:] = [n for n in ORDEM_ZIP if n in f.EXTRA_ZIP_RULES]
    if "texto" in extra:
        f.EXTRA_TEXT_RULES[nome] = extra["texto"]
        f.EXTRA_TEXT_ORDEM[:] = [n for n in ORDEM_TEXTO if n in f.EXTRA_TEXT_RULES]
        if extra.get("marcador"):
            f.EXTRA_TEXT_END[nome] = extra["marcador"]
        for t in extra.get("inicio", ()):
            if t not in f.EXTRA_TEXT_STARTS:
                f.EXTRA_TEXT_STARTS.append(t)
        if nome not in f.TEXT_CLASSES:
            f.TEXT_CLASSES = tuple(f.TEXT_CLASSES) + (nome,)
    carver = sys.modules.get(__package__ + ".carver")
    # Se o carver ainda esta sendo importado, ele mesmo sincroniza no fim.
    if hasattr(carver, "sincronizar_extras"):
        carver.sincronizar_extras()

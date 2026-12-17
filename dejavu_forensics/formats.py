"""
Tabela de formatos do Dejavu Forensics 2.0 (DF2).

Generaliza o detector.c do Dejavu original. No Dejavu 1.0 a assinatura de
cabecalho e a de rodape estao escritas byte a byte dentro de
DEJAVU_detector_tst_jpeg_header()/_footer(), e a extensao de saida esta
fixa no sprintf() do DEJAVU.c -- por isso existem dois projetos inteiros
duplicados (dejavu-JPEG e dejavu-PNG). Aqui as 16 classes iniciais ficam
numa tabela unica, consultada pelo mesmo motor de carving.

Tres niveis de identificacao, do mais barato ao mais caro:

  1. familia (family_of)     -- prefixo magico do cluster. Barato, mas
                                ambiguo: 5 classes compartilham OLE2 e
                                6 compartilham ZIP.
  2. rotulo profundo (deep_label) -- le a estrutura interna do arquivo
                                (streams OLE2, entradas do ZIP, tar).
                                Exato, mas exige o arquivo inteiro.
  3. rede neural             -- decide quando 1 e ambiguo e 2 nao e
                                possivel (cabecalho destruido, arquivo
                                truncado, cluster solto). Ver train.py.
"""

from __future__ import annotations

import io
import struct
import zipfile

# --- As 16 classes do conjunto inicial (as outras 34: catalogo.py) ---------
# Rotulos 1..16 no estilo libsvm, como o C original (label 1 = classe alvo).
CLASSES = [
    "JPEG", "PNG", "PUB", "TIFF", "ACCDB", "SQL", "MSG", "EML",
    "ONE", "JEX", "PPT", "ODP", "XLS", "ODS", "DOC", "ODT",
]
LABEL = {c: i + 1 for i, c in enumerate(CLASSES)}
NEG = "NEG"          # cluster que nao e cabecalho/rodape de nenhuma classe
NEG_LABEL = 0

# Extensao gravada na saida. Classes de container duplo (DOC/DOCX, XLS/XLSX,
# PPT/PPTX) guardam as duas variantes; qual sai depende do container detectado.
EXT = {
    "JPEG": "jpg", "PNG": "png", "PUB": "pub", "TIFF": "tif",
    "ACCDB": "accdb", "SQL": "sql", "MSG": "msg", "EML": "eml",
    "ONE": "one", "JEX": "jex", "PPT": "ppt", "ODP": "odp",
    "XLS": "xls", "ODS": "ods", "DOC": "doc", "ODT": "odt",
}
EXT_OOXML = {"DOC": "docx", "XLS": "xlsx", "PPT": "pptx"}

# --- Familias de container --------------------------------------------------
# (prefixo, offset, familia). Uma familia pode conter varias classes.
MAGICS = [
    (b"\xff\xd8\xff", 0, "JPEG"),
    (b"\x89PNG\r\n\x1a\n", 0, "PNG"),
    (b"II*\x00", 0, "TIFF"),
    (b"MM\x00*", 0, "TIFF"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", 0, "OLE2"),
    (b"PK\x03\x04", 0, "ZIP"),
    (b"\xe4R\\\x7b\x8c\xd8\xa7M", 0, "ONE"),
    (b"\x00\x01\x00\x00Standard ", 0, "ACCDB"),
    (b"ustar", 257, "TAR"),
    # Planilha BIFF gravada como stream solto, fora do container OLE2.
    (b"\x09\x04\x06\x00", 0, "BIFF"),
    (b"\x09\x08\x08\x00", 0, "BIFF"),
]

# Familias que ja identificam a classe sozinhas (sem ambiguidade).
UNAMBIGUOUS = {"JPEG": "JPEG", "PNG": "PNG", "TIFF": "TIFF",
               "ONE": "ONE", "ACCDB": "ACCDB", "TAR": "JEX", "BIFF": "XLS"}

# Classes que so existem como texto puro -- nao tem numero magico.
TEXT_CLASSES = ("SQL", "EML")

# Extensoes acrescentadas pelo usuario (comando nova-extensao): preenchidas
# por extensoes.registrar() a partir do extensoes.json, no fim deste modulo.
EXTRA_END: dict = {}             # familia -> funcao de fim
EXTRA_ESTRUTURAL: set = set()    # familias com regra de fim
EXTRA_TERMINATORS: dict = {}     # familia -> marcadores de fim
EXTRA_MAX: dict = {}             # familia -> teto de tamanho, em bytes
# Catalogo de formatos (catalogo.py), preenchido so com os APROVADOS:
EXTRA_SUBCLASS: dict = {}        # familia -> funcao(cabecalho) -> classe
EXTRA_SUB_ATIVAS: dict = {}      # familia -> classes aprovadas dela
EXTRA_ZIP_RULES: dict = {}       # classe -> regra(zip, nomes) -> bool
EXTRA_ZIP_ORDEM: list = []
EXTRA_TEXT_RULES: dict = {}      # classe -> regra(inicio do texto) -> bool
EXTRA_TEXT_ORDEM: list = []
EXTRA_TEXT_END: dict = {}        # classe de texto -> marcador de fim
EXTRA_TEXT_STARTS: list = []     # tokens que abrem arquivo de texto
EXTRA_RECUO: dict = {}           # familia -> bytes entre o inicio e a assinatura
EXTRA_VALIDA: dict = {}          # familia -> funcao(cabecalho) -> bool


def family_of(head: bytes) -> str | None:
    """Familia de container pelo prefixo magico. None se nao casar nenhuma.

    Equivale ao DEJAVU_detector_tst_jpeg_header() do C, porem para as 16
    classes de uma vez.
    """
    for magic, off, fam in MAGICS:
        if head[off:off + len(magic)] == magic:
            return fam
    if _looks_like_text(head[:512]):
        return "TEXT"
    return None


def _looks_like_text(b: bytes) -> bool:
    if not b:
        return False
    if b[:3] == b"\xef\xbb\xbf":          # BOM UTF-8
        return True
    # Arquivo menor que o setor: o sistema completa o setor com zeros, que
    # nao sao do arquivo. Sem isto, todo texto < 512 bytes ficava de fora.
    b = b.rstrip(b"\0")
    if len(b) < 32:
        return False
    printable = sum(1 for x in b if 32 <= x < 127 or x in (9, 10, 13))
    if printable / len(b) > 0.95:
        return True
    # Texto em outro alfabeto: UTF-8 valido e, fora ele, quase nenhum controle.
    t = b.decode("utf-8", "ignore").encode()
    resto = sum(1 for x in t if x >= 0x80) + printable
    return len(t) > 0.97 * len(b) and resto / len(b) > 0.95 and \
        printable > 0.25 * len(b)


# --- OLE2 / Compound File Binary -------------------------------------------
OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
FREESECT, ENDOFCHAIN = 0xFFFFFFFF, 0xFFFFFFFE


def _ole_fat(data: bytes) -> tuple[int, list[int], bool]:
    """(tamanho do setor, vetor FAT, FAT completa) de um arquivo OLE2.

    A terceira posicao importa no carving: com o arquivo lido pela metade a
    FAT sai incompleta e o tamanho calculado sairia menor que o real. Quem
    chama so pode confiar no resultado se ele vier completo.
    """
    ss = 1 << struct.unpack_from("<H", data, 0x1E)[0]
    nfat = struct.unpack_from("<I", data, 0x2C)[0]
    difat = list(struct.unpack_from("<109I", data, 0x4C))
    complete = True
    # Setores DIFAT extras, para arquivos acima de ~6.8 MB.
    nxt = struct.unpack_from("<I", data, 0x44)[0]
    guard = 0
    while nxt < 0xFFFFFFFA and guard < 4096:
        off = 512 + nxt * ss
        if off + ss > len(data):
            complete = False
            break
        blk = struct.unpack_from("<%dI" % (ss // 4), data, off)
        difat.extend(blk[:-1])
        nxt = blk[-1]
        guard += 1
    fat: list[int] = []
    for s in difat[:nfat]:
        if s >= 0xFFFFFFFA:
            break
        off = 512 + s * ss
        if off + ss > len(data):
            complete = False
            break
        fat.extend(struct.unpack_from("<%dI" % (ss // 4), data, off))
    return ss, fat, complete


def ole_streams(data: bytes) -> list[str]:
    """Nomes dos streams/storages do diretorio OLE2."""
    if data[:8] != OLE2_MAGIC:
        return []
    try:
        ss, fat, _ = _ole_fat(data)
        sec = struct.unpack_from("<I", data, 0x30)[0]
    except (struct.error, IndexError):
        return []
    names, seen = [], 0
    while sec < 0xFFFFFFFA and seen < 1024:
        off = 512 + sec * ss
        if off + ss > len(data):
            break
        for i in range(ss // 128):
            e = off + i * 128
            nlen = struct.unpack_from("<H", data, e + 0x40)[0]
            if 2 <= nlen <= 64:
                nm = data[e:e + nlen - 2].decode("utf-16-le", "ignore")
                if nm:
                    names.append(nm)
        seen += 1
        sec = fat[sec] if sec < len(fat) else ENDOFCHAIN
    return names


def ole_class(names: list[str]) -> str | None:
    """Classe de um OLE2 pelos nomes dos seus streams."""
    if "WordDocument" in names:
        return "DOC"
    if "Workbook" in names or "Book" in names:
        return "XLS"
    if "PowerPoint Document" in names:
        return "PPT"
    if any(n.startswith("__substg1.0_") for n in names) or \
       "__properties_version1.0" in names:
        return "MSG"
    # Publisher: Quill/Escher sao os streams proprios do Publisher.
    if any("Quill" in n or "Escher" in n for n in names):
        return "PUB"
    if "Contents" in names:
        return "PUB"
    return None


def ole_end(data: bytes) -> int | None:
    """Tamanho exato de um OLE2: 512 + (ultimo setor alocado + 1) * setor.

    A FAT do proprio arquivo diz quais setores estao em uso; o maior indice
    alocado marca o fim. E o que dispensa a rede neural nesse formato.
    """
    if data[:8] != OLE2_MAGIC:
        return None
    try:
        ss, fat, complete = _ole_fat(data)
    except (struct.error, IndexError):
        return None
    if not complete:
        return None
    last = -1
    for i, v in enumerate(fat):
        if v != FREESECT:
            last = i
    if last < 0:
        return None
    return 512 + (last + 1) * ss


# --- ZIP (OOXML e OpenDocument) --------------------------------------------
EOCD_SIG = b"PK\x05\x06"


def zip_end(data: bytes, start: int = 0) -> int | None:
    """Fim exato de um ZIP: fim do End Of Central Directory.

    Nao basta achar a assinatura PK\\x05\\x06: no carving o buffer costuma
    conter tambem o arquivo seguinte, e pegar a ultima ocorrencia junta os
    dois num arquivo so. Vale a PRIMEIRA ocorrencia coerente -- aquela em
    que o deslocamento e o tamanho do diretorio central declarados batem
    exatamente com a posicao do proprio EOCD.
    """
    pos = data.find(EOCD_SIG, start)
    while pos != -1:
        if pos + 22 <= len(data):
            cd_size, cd_off = struct.unpack_from("<II", data, pos + 12)
            clen = struct.unpack_from("<H", data, pos + 20)[0]
            end = pos + 22 + clen
            if start + cd_off + cd_size == pos and end <= len(data):
                return end
            # ZIP64: o registro estendido (56 bytes) e o localizador (20) ficam
            # entre o diretorio central e o EOCD.
            z = pos - 76
            if z >= start and data[z:z + 4] == b"PK\x06\x06" and \
                    data[pos - 20:pos - 16] == b"PK\x06\x07" and end <= len(data):
                cd_size, cd_off = struct.unpack_from("<QQ", data, z + 40)
                if start + cd_off + cd_size == z:
                    return end
        pos = data.find(EOCD_SIG, pos + 1)
    return None


_ODF_MIME = (("opendocument.spreadsheet", "ODS"),
             ("opendocument.presentation", "ODP"),
             ("opendocument.text", "ODT"))


def _odf_from_mime(text: str) -> str | None:
    for key, cls in _ODF_MIME:
        if key in text:
            return cls
    return None


def _zip_read(z, name: str, limit: int) -> str:
    try:
        with z.open(name) as fh:
            return fh.read(limit).decode("utf-8", "ignore")
    except (OSError, RuntimeError, zipfile.BadZipFile, KeyError):
        return ""


def zip_class(data: bytes) -> str | None:
    """Classe de um ZIP pelas entradas que ele carrega."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
    except (zipfile.BadZipFile, OSError, EOFError):
        return None

    if "mimetype" in names:
        cls = _odf_from_mime(_zip_read(z, "mimetype", 256))
        if cls:
            return cls
    if any(n.startswith("word/") for n in names):
        return "DOC"
    if any(n.startswith("xl/") for n in names):
        return "XLS"
    if any(n.startswith("ppt/") for n in names):
        return "PPT"

    # OpenDocument gravado sem a entrada mimetype (o LibreOffice permite).
    # O manifesto declara o tipo do documento raiz e e pequeno.
    if "META-INF/manifest.xml" in names:
        cls = _odf_from_mime(_zip_read(z, "META-INF/manifest.xml", 65536))
        if cls:
            return cls
    # Sem manifesto, o elemento de corpo do content.xml decide. Ele vem
    # depois das declaracoes de namespace e dos estilos automaticos, entao
    # nao adianta olhar so o inicio: vale o corpo que aparecer primeiro,
    # porque objetos embutidos (planilha dentro de texto) vem depois.
    if "content.xml" in names:
        body = _zip_read(z, "content.xml", 4 << 20)
        found = [(body.find(tag), cls) for tag, cls in
                 (("<office:spreadsheet", "ODS"),
                  ("<office:presentation", "ODP"),
                  ("<office:text", "ODT"))]
        found = [(p, c) for p, c in found if p >= 0]
        if found:
            return min(found)[1]
    # Extensoes aprovadas do catalogo (EPUB, APK, JAR, ZIP generico).
    for cls in EXTRA_ZIP_ORDEM:
        if EXTRA_ZIP_RULES[cls](z, names):
            return cls
    return None


def is_ooxml(data: bytes) -> bool:
    """True se o ZIP e OOXML (docx/xlsx/pptx) e nao OpenDocument."""
    try:
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    except (zipfile.BadZipFile, OSError, EOFError):
        return False
    return any(n.startswith(("word/", "xl/", "ppt/")) for n in names)


# --- TAR (Joplin JEX) -------------------------------------------------------
def tar_end(data: bytes) -> int | None:
    """Fim de um tar: percorre os blocos de 512 usando o campo de tamanho.

    None quando os dados acabaram antes do bloco final -- no carving isso
    significa "ainda falta ler", nao "acabou aqui".
    """
    off = 0
    while off + 512 <= len(data):
        if data[off:off + 1] == b"\x00":            # bloco zerado = fim
            return off + 1024
        if data[off + 257:off + 262] != b"ustar":
            return off if off else None
        try:
            size = int(data[off + 124:off + 136].split(b"\x00")[0].strip() or b"0", 8)
        except ValueError:
            return off if off else None
        off += 512 + (size + 511) // 512 * 512
    return None


# --- JPEG / PNG / TIFF: fim exato pela propria estrutura --------------------
def jpeg_end(data: bytes) -> int | None:
    """Fim de um JPEG percorrendo os marcadores ate o EOI (FFD9).

    Percorrer marcadores evita o falso FFD9 que aparece dentro dos dados
    comprimidos -- causa classica de falso-positivo nos carvers por assinatura.
    """
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    n = len(data)
    # O laco precisa alcancar os dois ultimos bytes: num JPEG intacto o EOI
    # e justamente o fim do arquivo. Parar antes devolveria None para todo
    # arquivo que nao tenha lixo depois do fim.
    while i + 1 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        m = data[i + 1]
        if m == 0xD9:
            return i + 2
        if m in (0x01, 0xFF) or 0xD0 <= m <= 0xD8:
            i += 2
            continue
        if i + 3 >= n:
            return None                    # falta o tamanho do segmento
        seg = struct.unpack_from(">H", data, i + 2)[0]
        if seg < 2:
            return None
        i += 2 + seg
        if m == 0xDA:                      # inicio do scan: dados comprimidos
            while i + 1 < n:
                if data[i] == 0xFF and data[i + 1] not in (0x00,) and \
                   not (0xD0 <= data[i + 1] <= 0xD7):
                    break
                i += 1
    return None


def png_end(data: bytes) -> int | None:
    """Fim de um PNG percorrendo os chunks ate o IEND."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    i, n = 8, len(data)
    while i + 8 <= n:
        ln = struct.unpack_from(">I", data, i)[0]
        typ = data[i + 4:i + 8]
        i += 12 + ln                        # len + type + dados + crc
        if typ == b"IEND":
            return i
        if ln > n:
            return None
    return None


def tiff_end(data: bytes) -> int | None:
    """Fim de um TIFF: maior deslocamento usado nas IFDs, contando as faixas
    e os ladrilhos da imagem (deslocamento + tamanho). Segue a cadeia de IFDs
    e as sub-IFDs (SubIFDs, EXIF, GPS, Interoperabilidade), que podem ficar
    depois da imagem: na base de 50 mil, um TIFF termina na IFD do EXIF."""
    if data[:4] not in (b"II*\x00", b"MM\x00*"):
        return None
    e = "<" if data[:2] == b"II" else ">"
    try:
        off = struct.unpack_from(e + "I", data, 4)[0]
        end = 8
        if off < 8:
            return None
        fila, vistas = [off], set()
        while fila and len(vistas) < 4096:
            off = fila.pop()
            if off < 8 or off in vistas:
                continue
            vistas.add(off)
            if off + 2 > len(data):     # a IFD esta adiante: ler mais
                return None
            cnt = struct.unpack_from(e + "H", data, off)[0]
            end = max(end, off + 2 + cnt * 12 + 4)
            partes = {}                 # deslocamentos e tamanhos dos dados
            for k in range(cnt):
                t = off + 2 + k * 12
                tag, typ, num = struct.unpack_from(e + "HHI", data, t)
                size = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1,
                        8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}.get(typ, 1) * num
                val = t + 8
                if size > 4:
                    val = struct.unpack_from(e + "I", data, t + 8)[0]
                    end = max(end, val + size)
                if tag in (273, 279, 324, 325) and typ in (3, 4) and \
                        num <= 1 << 16:
                    partes[tag] = struct.unpack_from(
                        f"{e}{num}{'H' if typ == 3 else 'I'}", data, val)
                elif tag in (330, 34665, 34853, 40965) and typ in (4, 13) \
                        and num <= 64:
                    # so ponteiro em palavra (TIFF 6.0): lixo fica de fora
                    fila.extend(v for v in struct.unpack_from(f"{e}{num}I", data, val)
                                if not v & 1)
            for o, c in ((273, 279), (324, 325)):
                for a, b in zip(partes.get(o, ()), partes.get(c, ())):
                    end = max(end, a + b)
            fila.append(struct.unpack_from(e + "I", data, off + 2 + cnt * 12)[0])
        # TIFF 6.0 alinha a palavra: um fim impar pode ter um byte de
        # enchimento, que e zero (11 de 1.000 TIFF da base de 50 mil). Byte
        # diferente de zero ja e de fora do arquivo. Um zero segue ambiguo:
        # enchimento ou espaco livre zerado (caso do TIFF_02 dos testes).
        if end & 1 and (end >= len(data) or data[end] == 0):
            end += 1
        return end
    except (struct.error, IndexError):
        return None


_CTRL_OK = frozenset({9, 10, 13})


def fim_do_setor(data: bytes) -> int:
    """Fim exato do texto pelos zeros que completam o ultimo setor; 0 se nao ha."""
    p = data.find(b"\0")
    if p > 0 and p % 512 and not any(data[p:-(-p // 512) * 512]):
        # O controle RichEdit do Windows grava um NUL depois do "}" final.
        if data.startswith(b"{\\rtf") and data[:p].endswith(b"}\r\n") and \
                (b"\\generator Riched" in data[:8192] or
                 b"\\generator Msftedit" in data[:8192]):
            return p + 1
        return p
    return 0


def text_end(data: bytes) -> int:
    """Fim do conteudo de um arquivo de texto dentro do cluster.

    SQL e EML nao tem marcador de fim, e o espaco que sobra no ultimo
    cluster (slack) nao vem zerado: a esterilizacao com wipe grava dados
    ALEATORIOS. Nao da para aparar por zeros -- foi o que derrubou a
    recuperacao exata dessas duas classes na primeira medicao.

    O que separa o arquivo do slack e que o arquivo e texto valido e o
    slack nao. Percorre enquanto for UTF-8 valido sem caractere de
    controle proibido e para numa sequencia de RUIM_MAX bytes ruins --
    um so nao basta, porque byte aleatorio cai em faixa imprimivel em
    cerca de um terco das vezes.

    Ai entra o segundo sinal: arquivo de texto termina em quebra de linha
    (286 de 300 arquivos SQL e 300 de 300 EML da base autoral). Se houver
    uma quebra a poucos bytes do fim aproximado, ela e o fim exato -- os
    bytes seguintes vieram do slack.
    """
    # Sinal exato, quando existe: o sistema operacional completa o ultimo
    # setor de 512 bytes com zeros, e texto nao tem zero. O primeiro zero que
    # se estende ate o fim do setor e o fim do arquivo, byte a byte (9.683 de
    # 9.685 arquivos da imagem real). So falta em quem termina exatamente no
    # fim do setor, 1 em 512: ai vale a heuristica abaixo.
    p = fim_do_setor(data)
    if p:
        return p
    # Calibrados contra a base autoral, com slack aleatorio simulado:
    # SQL 93% e EML 98% de fim exato. Ver README, secao de limitacoes.
    RUIM_MAX = 3
    TOLERANCIA_NL = 256
    n = len(data)
    i = ruim = 0
    ultimo_nl = 0
    while i < n:
        b = data[i]
        passo = 0
        if b < 0x80:
            if not (b >= 32 and b != 127 or b in _CTRL_OK):
                passo = 0
            else:
                passo = 1
        elif 0xC2 <= b <= 0xF4:
            extra = 1 if b <= 0xDF else (2 if b <= 0xEF else 3)
            if i + extra < n and all(0x80 <= data[i + k] <= 0xBF
                                     for k in range(1, extra + 1)):
                passo = extra + 1
        if passo:
            if b == 0x0A:
                ultimo_nl = i + 1
            ruim = 0
            i += passo
        else:
            ruim += 1
            i += 1
            if ruim >= RUIM_MAX:
                break
    fim = i - ruim
    if ultimo_nl and 0 <= fim - ultimo_nl <= TOLERANCIA_NL:
        return ultimo_nl
    return fim


def biff_end(data: bytes) -> int | None:
    """Fim de um Excel 2 a 4 (registros BIFF sem OLE): do BOF ao EOF."""
    p, nivel = 0, 0
    while p + 4 <= len(data):
        rid, n = struct.unpack_from("<HH", data, p)
        bof = rid in (0x0009, 0x0209, 0x0409, 0x0809)
        if nivel == 0 and not bof:
            return p or -1              # acabou (ou nem comecou)
        p += 4 + n
        nivel += bof - (rid == 0x000A)
    return p if nivel == 0 and p == len(data) else None


def one_end(data: bytes) -> int | None:
    """Fim de um OneNote: o campo cbExpectedFileLength do cabecalho.

    O MS-ONESTORE grava o tamanho esperado do arquivo em 0xC4. Confere em
    60 de 60 arquivos .one da base autoral, o que dispensa a rede neural
    tambem nessa classe -- o Dejavu original nao tinha como saber disso
    porque so tratava JPEG e PNG.
    """
    if data[:8] != b"\xe4R\\\x7b\x8c\xd8\xa7M" or len(data) < 200:
        return None
    n = struct.unpack_from("<I", data, 0xC4)[0]
    return n if 0 < n <= (1 << 31) else None


# --- Texto: SQL x EML -------------------------------------------------------
EML_HINTS = (b"Delivered-To:", b"Received:", b"Return-Path:", b"Message-ID:",
             b"MIME-Version:", b"Content-Type:", b"From:", b"Subject:", b"To:")
SQL_HINTS = (b"CREATE TABLE", b"INSERT INTO", b"DROP TABLE", b"MySQL",
             b"ALTER TABLE", b"SELECT ", b"UPDATE ", b"DECLARE ", b"BEGIN ",
             b"SET ", b"USE ", b"PRIMARY KEY", b"VALUES (", b"ENGINE=")


# Tokens que so aparecem no inicio de um e-mail.
EML_START = (b"Delivered-To:", b"Return-Path:", b"Received:", b"Message-ID:",
             b"MIME-Version:", b"From:", b"To:", b"Subject:", b"Date:",
             b"X-Mailer:", b"X-Original-To:", b"Content-Type:")


def text_class(data: bytes) -> str | None:
    """SQL ou EML, ou None quando o texto nao prova ser nem um nem outro.

    Exigir prova e uma decisao de metodo, nao de implementacao: a base tem
    arquivos de texto corrido (trechos de documento, corpo de mensagem sem
    cabecalho) que nenhuma evidencia estrutural liga a uma das 16 classes.
    Rotular esses no chute ensinaria a rede que prosa em portugues e e-mail
    e contaminaria a acuracia relatada. Ficam de fora, e sao contados.
    """
    head = data[:8192]
    s = head[3:] if head[:3] == b"\xef\xbb\xbf" else head
    s = s.lstrip(b"\r\n\t ")
    if s.startswith(EML_START):
        return "EML"
    # Extensoes de texto aprovadas do catalogo: prova pelo inicio do texto,
    # antes da contagem de palavras do SQL (HTML tambem tem "SELECT ").
    for cls in EXTRA_TEXT_ORDEM:
        if EXTRA_TEXT_RULES[cls](head):
            return cls
    upper = head.upper()
    if sum(upper.count(h.upper()) for h in SQL_HINTS) >= 2:
        return "SQL"
    if sum(head.count(h) for h in EML_HINTS) >= 3:
        return "EML"
    return None


# --- Rotulagem profunda (verdade de referencia) -----------------------------
def deep_label(data: bytes) -> tuple[str, str] | None:
    """(classe, extensao) lendo a estrutura interna. None se indeterminado.

    E a funcao que gera a verdade de referencia dos 16 mil arquivos para
    treinar a rede, e que confirma a classe do arquivo ja recuperado.
    """
    # ISO 9660: a assinatura fica a 32 KB do inicio (antes, area de sistema).
    if "ISO" in EXTRA_RECUO and data[32769:32774] == b"CD001":
        return "ISO", EXT["ISO"]
    fam = family_of(data[:512])
    if fam is None:
        return None
    if fam in EXTRA_SUBCLASS:
        cls = EXTRA_SUBCLASS[fam](data)
        return (cls, EXT[cls]) if cls in EXTRA_SUB_ATIVAS.get(fam, ()) else None
    if fam in UNAMBIGUOUS:
        cls = UNAMBIGUOUS[fam]
        return cls, EXT[cls]
    if fam == "OLE2":
        cls = ole_class(ole_streams(data))
        return (cls, EXT[cls]) if cls else None
    if fam == "ZIP":
        cls = zip_class(data)
        if not cls:
            return None
        ext = EXT_OOXML[cls] if cls in EXT_OOXML and is_ooxml(data) else EXT[cls]
        return cls, ext
    if fam == "TEXT":
        cls = text_class(data)
        return (cls, EXT[cls]) if cls else None
    return None


def structural_end(fam: str, data: bytes) -> int | None:
    """Fim exato do arquivo, quando o formato permite calcular.

    Cobre 14 das 16 classes. SQL e EML sao texto corrido e nao guardam
    tamanho; ACCDB tambem nao, mas suas paginas sao de 4096 bytes e o
    arquivo sempre fecha em multiplo de cluster, entao a delimitacao por
    cluster ja sai exata. Nesses tres quem decide o fim e a rede neural de
    rodape, o mesmo caminho do DEJAVU_linear original.
    """
    fn = {
        "JPEG": jpeg_end, "PNG": png_end, "TIFF": tiff_end,
        "OLE2": ole_end, "ZIP": zip_end, "TAR": tar_end, "ONE": one_end,
        "BIFF": biff_end,
    }.get(fam) or EXTRA_END.get(fam)
    return fn(data) if fn else None


# Extensoes novas do usuario (extensoes.json). Fica no fim: precisa das
# tabelas acima ja definidas.
from . import extensoes as _extensoes  # noqa: E402

if hasattr(_extensoes, "carregar_e_registrar"):   # import circular: ver la
    _extensoes.carregar_e_registrar()

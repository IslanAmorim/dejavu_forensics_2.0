"""Defeitos achados na imagem de 50 mil arquivos: cada um com o seu caso."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from dejavu_forensics import carver, catalogo, extensoes  # noqa: E402

FTYP = b"\0\0\0\x1cftypM4A \0\0\2\0M4A isomiso2"


def caixa(tipo, n):
    return (8 + n).to_bytes(4, "big") + tipo + os.urandom(n)


def main():
    # 1. Ruido do slack que imita uma caixa nao pode emendar o arquivo vizinho.
    arq = FTYP + caixa(b"mdat", 5000) + caixa(b"moov", 700)
    ruido = b"\0\xda\x11\x07AbC9" + os.urandom(1 << 16)
    assert catalogo.fim_caixas(arq + ruido) == len(arq)
    assert catalogo.fim_caixas(arq + arq) == len(arq)        # colado no proximo
    livre = caixa(b"free", 100)
    assert catalogo.fim_caixas(arq + livre + bytes(50)) == len(arq + livre)

    # 2. Texto menor que um setor (o resto do setor vem zerado).
    ics = b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n"
    if any(t in b"BEGIN:VCALENDAR" for t in carver.TEXT_STARTS):
        assert carver._family_at(ics.ljust(512, b"\0")) == "TEXT"
    sql = b"# MySQL dump 8.14\n#\n# Host: localhost\n"
    assert carver._family_at(sql.ljust(512, b"\0")) == "TEXT"
    assert carver._family_at(bytes(512)) is None

    # 3. Comando no inicio do cluster, mas com o anterior cheio de texto.
    cheio = b"INSERT INTO t VALUES (1, 'abc');\n" * 4
    assert carver._texto_continua(cheio)
    assert not carver._texto_continua(cheio[:100] + bytes(64))
    assert not any(carver._texto_continua(os.urandom(64)) for _ in range(2000))

    # 4. SQL em minusculas e depois de linha em branco.
    assert carver._family_at(b"\r\ncreate table x (id int)".ljust(64)) == "TEXT"

    # 5. O primeiro inicio conhecido nao depende do tamanho do trecho lido.
    extensoes.PASSO = 512
    d = b"%PDF-1.4" + bytes(6 << 20) + b"\x89PNG\r\n\x1a\n" + bytes(4096)
    d = d[:8] + bytes(-8 % 512) + d[8:]
    p = d.index(b"\x89PNG")
    d = d[:p] + bytes(-p % 512) + d[p:]
    assert extensoes._proximo_inicio(d) == d.index(b"\x89PNG")

    # 6. Perdas achadas no teste cego com arquivos reais (03/12/2026).
    def setor(b, n=512):                # zeros ate o fim do setor, ruido depois
        z = b + bytes(-len(b) % n)
        return z + os.urandom(4096 - len(z) % 4096)
    fecha = carver.Carver._trim
    rtf = b"{\\rtf1\\ansi{\\*\\generator Riched20 10.0}\r\nabc}\r\n\0"
    assert fecha(setor(rtf), "RTF") == len(rtf)
    assert fecha(setor(rtf[:-3]), "RTF") == len(rtf) - 3
    htm = b"<html><body>x</body></html>\r\n<!-- fim -->\n"
    assert fecha(setor(htm), "HTML") == len(htm)
    xml = "<?xml version='1.0'?>\n<a t='\u0634\u0641\u0631\u0629'>\u0634\u0641\u0631\u0629</a>\n".encode() * 2
    assert carver._family_at(xml.ljust(512, b"\0")) == "TEXT"
    assert not any(carver.formats._looks_like_text(os.urandom(512)) for _ in range(5000))
    x16 = ("\ufeff<?xml version='1.0'?>\r\n<root>" + "y" * 900 + "</root>\r\n").encode("utf-16-le")
    assert catalogo.fim_utf16(setor(x16)) == len(x16)
    assert carver.formats.deep_label(x16) == ("XML", "xml")
    pdf = b"%PDF-1.4\nx\n%%EOF"
    for fim in (b"\n", b"\r", b"\r\n"):
        assert catalogo.fim_pdf(pdf + fim + b"\x07" * 99) == len(pdf + fim)
    assert catalogo.fim_pdf(pdf + b"\n\r\x07" + bytes(99)) == len(pdf) + 1
    ps = b"%!PS-Adobe-2.0\n" + b"0 0 moveto\n" * 90 + b"%%Trailer\n"
    assert catalogo.fim_ps(setor(ps)) == len(ps)
    pcap = b"\xd4\xc3\xb2\xa1\2\0\4\0" + bytes(8) + b"\xff\xff\0\0\1\0\0\0"
    pcap += (bytes(8) + b"\x3c\0\0\0\x3c\0\0\0" + os.urandom(60)) * 5
    assert catalogo.fim_pcap(setor(pcap)) == len(pcap)
    wav = b"RIFF" + (4 + 8 + 31).to_bytes(4, "little") + b"WAVEdata\x1f\0\0\0" + bytes(31)
    assert catalogo.fim_riff(wav + os.urandom(99)) == len(wav)
    mp3 = (b"\xff\xfb\x90\x44" + os.urandom(413)) * 12
    assert catalogo.val_mp3(mp3[:4096]) and catalogo.fim_mp3(mp3 + bytes(4096)) == len(mp3)
    assert not any(catalogo.val_mp3(b"\xff\xfb" + os.urandom(4094)) for _ in range(3000))
    import zlib
    def bloco(tipo, flags, corpo, dados=b""):
        h = bytes([tipo]) + flags.to_bytes(2, "little") + (7 + len(corpo)).to_bytes(2, "little") + corpo
        return (zlib.crc32(h) & 0xFFFF).to_bytes(2, "little") + h + dados
    rar2 = b"Rar!\x1a\x07\0" + bloco(0x73, 0, bytes(6))          # sem bloco de fim
    rar2 += bloco(0x74, 0x8000, (50).to_bytes(4, "little") + bytes(21), os.urandom(50))
    assert all(catalogo.fim_rar(rar2 + os.urandom(70000)) == len(rar2) for _ in range(300))
    assert catalogo.fim_rar(setor(rar2)) == len(rar2)
    # EXE que acaba no limite do cluster, seguido de um ZIP: sao dois arquivos.
    import io, struct, zipfile
    z = io.BytesIO(); w = zipfile.ZipFile(z, "w"); w.writestr("a", "b"); w.close(); z = z.getvalue()
    def pe(tam):
        h = bytearray(tam); h[:2] = b"MZ"; struct.pack_into("<I", h, 60, 64); h[64:68] = b"PE".ljust(4, bytes(1))
        struct.pack_into("<HH", h, 68, 0x14C, 1); struct.pack_into("<H", h, 84, 96); struct.pack_into("<H", h, 88, 0x10B)
        struct.pack_into("<II", h, 88 + 96 + 16, tam - 512, 512)
        return bytes(h)
    extensoes.PASSO = 4096
    assert catalogo.fim_exe(pe(8192) + z + bytes(999)) == 8192
    assert catalogo.fim_exe(pe(8704) + z + bytes(999)) == 8704 + len(z)
    print("ok: caixas, texto curto, texto continuo, SQL minusculo, proximo inicio")


if __name__ == "__main__":
    main()

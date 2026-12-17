"""
Auditoria dos arquivos recuperados.

Reune numa passagem so o que os scripts 01 a 05 do mestrado faziam em
cinco: renomear por hash, separar duplicados, apontar falso-positivos e
conferir a correspondencia com o banco de dados original. As metricas
saem no mesmo formato das Tabelas 2 a 5 -- numero de arquivos, tempo,
tamanho, falso-positivo %, duplicados %, recuperados % e base de dados %.

Definicoes usadas, iguais as do mestrado:

  verdadeiro positivo -- o SHA-256 do arquivo recuperado consta na base
                         original. Recuperacao byte a byte, sem margem.
  duplicado           -- segunda ou enesima copia do mesmo hash.
  falso positivo      -- arquivo gravado que nao corresponde a nenhum
                         original.
  base de dados %     -- quanto da base original foi alcancado. E a
                         metrica que separa recuperar muito de recuperar
                         o que interessa.
"""

from __future__ import annotations

import csv
import hashlib
import os

from . import formats
from .idioma import _


def sha256(path: str, bufsize: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for bloco in iter(lambda: fh.read(bufsize), b""):
            h.update(bloco)
    return h.hexdigest()


def indexar_base(base: str, rotulos_csv: str | None = None) -> dict:
    """{sha256: classe} da base original.

    Reaproveita dados/rotulos.csv quando existe, para nao reclassificar
    16 mil arquivos a cada auditoria.
    """
    classe_de = {}
    if rotulos_csv and os.path.exists(rotulos_csv):
        with open(rotulos_csv, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                classe_de[r["arquivo"]] = r["classe"]

    # Base em subpastas (ex.: originais_50000/PDF/...): a subpasta com nome
    # de classe e a classe do arquivo.
    caminhos = []
    for raiz, pastas, arqs in os.walk(base):
        pastas.sort()
        caminhos += [(raiz, nome) for nome in sorted(arqs)]
    indice = {}
    for raiz, nome in caminhos:
        caminho = os.path.join(raiz, nome)
        pasta = os.path.basename(raiz).upper()
        cls = pasta if raiz != base and pasta in formats.CLASSES \
            else classe_de.get(nome)
        if cls is None:
            with open(caminho, "rb") as fh:
                rot = formats.deep_label(fh.read(64 << 20))
            cls = rot[0] if rot else "DESCONHECIDO"
        indice[sha256(caminho)] = cls
    return indice


MAX_VALIDACAO = 64 << 20


def validar(dados: bytes) -> bool:
    """O arquivo recuperado e integro em si mesmo?

    Verificacao que NAO depende da base de referencia: a classe tem de ser
    legivel pela estrutura interna e, nos formatos que declaram o proprio
    tamanho, o fim declarado tem de coincidir com o tamanho do arquivo.

    Isso separa duas coisas que a comparacao por hash confunde: arquivo
    recuperado errado e arquivo recuperado certo cujo original nao esta na
    base de referencia disponivel.
    """
    if formats.deep_label(dados) is None:
        return False
    fam = formats.family_of(dados[:512])
    fim = formats.structural_end(fam, dados) if fam else None
    return fim == len(dados) if fim is not None else True


# Relatorios que o proprio programa grava na pasta de saida: nao sao arquivos
# recuperados (auditar de novo a mesma pasta nao os conta como falso-positivo).
PROPRIOS = ("auditoria.csv", "relatorio.txt")


def auditar(saida: str, indice_base: dict, mover: bool = False) -> dict:
    """Confere a pasta de saida contra a base original."""
    vistos: dict[str, str] = {}
    reg = {"total": 0, "verdadeiros": 0, "duplicados": 0, "falsos": 0,
           "validos": 0, "bytes": 0, "por_classe": {}, "detalhe": []}

    for nome in sorted(os.listdir(saida)):
        caminho = os.path.join(saida, nome)
        if not os.path.isfile(caminho) or nome in PROPRIOS:
            continue
        tam = os.path.getsize(caminho)
        if tam <= MAX_VALIDACAO:
            with open(caminho, "rb") as fh:
                dados = fh.read()
            h = hashlib.sha256(dados).hexdigest()
            valido = validar(dados)
            del dados
        else:
            h, valido = sha256(caminho), True
        reg["total"] += 1
        reg["bytes"] += tam
        reg["validos"] += int(valido)
        ext = os.path.splitext(nome)[1].lstrip(".").lower()

        if h in vistos:
            situacao, cls = "duplicado", indice_base.get(h, "?")
            reg["duplicados"] += 1
        elif h in indice_base:
            situacao, cls = "verdadeiro", indice_base[h]
            reg["verdadeiros"] += 1
            vistos[h] = nome
        else:
            situacao, cls = "falso_positivo", "?"
            reg["falsos"] += 1
            vistos[h] = nome

        if situacao == "verdadeiro":
            d = reg["por_classe"].setdefault(cls, {"recuperados": 0, "bytes": 0})
            d["recuperados"] += 1
            d["bytes"] += tam
        reg["detalhe"].append({"arquivo": nome, "sha256": h, "tamanho": tam,
                               "extensao": ext, "situacao": situacao,
                               "classe": cls, "integro": int(valido)})

        if mover:
            destino = {"duplicado": "Duplicados",
                       "falso_positivo": "Falso_Positivo"}.get(situacao)
            if destino:
                pasta = os.path.join(saida, destino)
                os.makedirs(pasta, exist_ok=True)
                os.replace(caminho, os.path.join(pasta, f"{h}.{ext}"))

    # Cobertura da base original, por classe.
    total_base: dict[str, int] = {}
    for cls in indice_base.values():
        total_base[cls] = total_base.get(cls, 0) + 1
    for cls, n in total_base.items():
        d = reg["por_classe"].setdefault(cls, {"recuperados": 0, "bytes": 0})
        d["na_base"] = n
        d["cobertura"] = 100.0 * d["recuperados"] / n if n else 0.0
    reg["base_total"] = sum(total_base.values())
    reg["cobertura"] = (100.0 * reg["verdadeiros"] / reg["base_total"]
                        if reg["base_total"] else 0.0)
    t = reg["total"] or 1
    reg["falso_positivo_pct"] = 100.0 * reg["falsos"] / t
    reg["duplicado_pct"] = 100.0 * reg["duplicados"] / t
    reg["recuperado_pct"] = 100.0 * reg["verdadeiros"] / t
    return reg


def gravar_csv(reg: dict, destino: str):
    with open(destino, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["arquivo", "sha256", "tamanho",
                                           "extensao", "situacao", "classe",
                                           "integro"])
        w.writeheader()
        w.writerows(reg["detalhe"])


def tabela(reg: dict, tempo_s: float | None = None) -> str:
    """Tabela por classe, no formato das Tabelas 2 a 5 do mestrado."""
    linhas = []
    cab = (f"{'Classe':<8} {'Na base':>8} {'Recuper.':>9} {'Cobertura':>10} "
           f"{'Tamanho(MB)':>12}")
    linhas.append(cab)
    linhas.append("-" * len(cab))
    for cls in formats.CLASSES:
        d = reg["por_classe"].get(cls)
        if not d:
            continue
        linhas.append(f"{cls:<8} {d.get('na_base', 0):>8} "
                      f"{d['recuperados']:>9} {d.get('cobertura', 0.0):>9.2f}% "
                      f"{d['bytes'] / 1e6:>12.1f}")
    linhas.append("-" * len(cab))
    linhas.append(f"{'TOTAL':<8} {reg['base_total']:>8} "
                  f"{reg['verdadeiros']:>9} {reg['cobertura']:>9.2f}% "
                  f"{reg['bytes'] / 1e6:>12.1f}")
    linhas.append("")
    t = reg["total"] or 1
    linhas.append(_("arquivos gravados ....... {total}", total=reg['total']))
    linhas.append(_("estruturalmente integros  {validos} ({validos2:.2f}%)",
                    validos=reg['validos'],
                    validos2=100.0 * reg['validos'] / t))
    linhas.append(_("verdadeiros positivos ... {verdadeiros} "
                    "({recuperado_pct:.2f}%)",
                    verdadeiros=reg['verdadeiros'],
                    recuperado_pct=reg['recuperado_pct']))
    linhas.append(_("falso-positivos ......... {falsos} "
                    "({falso_positivo_pct:.2f}%)",
                    falsos=reg['falsos'],
                    falso_positivo_pct=reg['falso_positivo_pct']))
    linhas.append(_("duplicados .............. {duplicados} "
                    "({duplicado_pct:.2f}%)",
                    duplicados=reg['duplicados'],
                    duplicado_pct=reg['duplicado_pct']))
    if tempo_s is not None:
        h, resto = divmod(int(tempo_s), 3600)
        m, s = divmod(resto, 60)
        linhas.append(_("tempo de execucao ....... {h}:{m:02d}:{s:02d}",
                        h=h, m=m, s=s))
    return "\n".join(linhas)

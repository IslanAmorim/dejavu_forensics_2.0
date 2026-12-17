"""
Organizacao da pasta de saida.

Reune num passo so o que os scripts 01 a 05 do mestrado faziam em cinco,
e resolve o problema pratico que aparece quando a recuperacao passa de duas
para dezesseis extensoes: 15 mil arquivos soltos numa pasta unica sao
impossiveis de periciar.

Cada classe ganha sua pasta, e o que exige atencao fica separado:

    saida/
        JPEG/  PNG/  DOC/  XLS/ ...      uma por classe recuperada
        _Duplicados/                     mesmo SHA-256 ja visto
        _Suspeitos/                      nao passou na validacao estrutural
        _Fragmentados/                   remontados de dois pedacos
        _Sem_Cabecalho/                  achados pela rede, sem assinatura
        _Falso_Positivo/                 so no modo Pesquisa (exige base)
        relatorio.txt

Uma distincao que importa e que costuma ser confundida:

  SUSPEITO      -- da para decidir sozinho. O arquivo nao fecha na propria
                   estrutura: o ZIP nao tem diretorio central coerente, o
                   OLE2 nao tem FAT valida. Isso e detectavel sem nada
                   externo, e sai no modo Recuperacao.

  FALSO-POSITIVO-- NAO da para decidir sozinho. Exige a base original para
                   comparar. Um arquivo pode ser perfeitamente valido e
                   ainda assim nao pertencer ao conjunto procurado. So o
                   modo Pesquisa separa esses.

Chamar de falso-positivo o que so se sabe ser suspeito seria afirmar mais
do que a evidencia permite -- num laudo, isso e um problema.
"""

from __future__ import annotations

import hashlib
import os
import shutil
from collections import Counter

from . import audit, formats
from .idioma import _

DUPLICADOS = "_Duplicados"
SUSPEITOS = "_Suspeitos"
FRAGMENTADOS = "_Fragmentados"
SEM_CABECALHO = "_Sem_Cabecalho"
FALSO_POSITIVO = "_Falso_Positivo"
ESPECIAIS = (DUPLICADOS, SUSPEITOS, FRAGMENTADOS, SEM_CABECALHO,
             FALSO_POSITIVO)

MAX_LEITURA = 64 << 20


def _classe_da_extensao(ext: str) -> str:
    ext = ext.lower().lstrip(".")
    for cls, e in formats.EXT.items():
        if e == ext:
            return cls
    for cls, e in formats.EXT_OOXML.items():
        if e == ext:
            return cls
    return "OUTROS"


def organizar(saida: str, indice_base: dict | None = None,
              renomear_por_hash: bool = True, progresso=None) -> dict:
    """Distribui os arquivos recuperados em pastas. Devolve o resumo.

    `indice_base` e {sha256: classe} da base original. So com ele e possivel
    separar falso-positivo; sem ele, o que da para apontar e suspeito.
    """
    vistos: dict[str, str] = {}
    reg = {"total": 0, "por_classe": Counter(), "duplicados": 0,
           "suspeitos": 0, "fragmentados": 0, "sem_cabecalho": 0,
           "falso_positivo": 0, "verdadeiros": 0, "bytes": 0}

    nomes = [n for n in sorted(os.listdir(saida))
             if os.path.isfile(os.path.join(saida, n))
             and n not in audit.PROPRIOS]

    for i, nome in enumerate(nomes):
        caminho = os.path.join(saida, nome)
        tam = os.path.getsize(caminho)
        try:
            if tam <= MAX_LEITURA:
                with open(caminho, "rb") as fh:
                    dados = fh.read()
                h = hashlib.sha256(dados).hexdigest()
                integro = audit.validar(dados)
                del dados
            else:
                h, integro = audit.sha256(caminho), True
        except OSError:
            continue

        reg["total"] += 1
        reg["bytes"] += tam
        ext = os.path.splitext(nome)[1].lstrip(".").lower()
        cls = _classe_da_extensao(ext)

        # A ordem das perguntas define o destino: duplicado antes de tudo,
        # porque uma copia repetida nao precisa ser analisada de novo.
        if h in vistos:
            destino = DUPLICADOS
            reg["duplicados"] += 1
        elif "_sem_cabecalho." in nome:
            destino = SEM_CABECALHO
            reg["sem_cabecalho"] += 1
        elif "_remontado." in nome:
            destino = FRAGMENTADOS
            reg["fragmentados"] += 1
        elif not integro:
            destino = SUSPEITOS
            reg["suspeitos"] += 1
        elif indice_base is not None and h not in indice_base:
            destino = FALSO_POSITIVO
            reg["falso_positivo"] += 1
        else:
            destino = cls
            reg["por_classe"][cls] += 1
            if indice_base is not None:
                reg["verdadeiros"] += 1

        vistos.setdefault(h, nome)
        pasta = os.path.join(saida, destino)
        os.makedirs(pasta, exist_ok=True)
        # Renomear pelo hash e o script 01 do mestrado: nome estavel,
        # colisao impossivel, e o proprio nome vira prova de integridade.
        alvo = f"{h}.{ext}" if renomear_por_hash and ext else nome
        final = os.path.join(pasta, alvo)
        if os.path.abspath(final) != os.path.abspath(caminho):
            if os.path.exists(final):
                raiz, e2 = os.path.splitext(alvo)
                final = os.path.join(pasta, f"{raiz}_{i}{e2}")
            shutil.move(caminho, final)

        if progresso and (i + 1) % 500 == 0:
            progresso(_("organizando {i}/{nomes}", i=i + 1, nomes=len(nomes)))

    if indice_base is not None:
        reg["na_base"] = len(indice_base)
        reg["cobertura"] = (100.0 * reg["verdadeiros"] / len(indice_base)
                            if indice_base else 0.0)
    return reg


def relatorio(reg: dict, saida: str, origem: str = "", tempo_s: float = 0.0,
              modo: str = "Recuperacao") -> str:
    """Relatorio de texto para acompanhar a pasta de saida."""
    t = reg["total"] or 1
    linhas = [
        _("DEJAVU FORENSICS 2.0 - relatorio de recuperacao"),
        "=" * 58,
        f"modo ................ {modo}",
        f"origem .............. {origem}",
        f"destino ............. {saida}",
        _("tempo de execucao ... {tempo_s}:{tempo_s2:02d}",
          tempo_s=int(tempo_s // 60), tempo_s2=int(tempo_s % 60)),
        "",
        _("ARQUIVOS RECUPERADOS POR CLASSE"),
        "-" * 58,
    ]
    for cls in formats.CLASSES:
        n = reg["por_classe"].get(cls, 0)
        if n:
            linhas.append(f"  {cls:<10} {n:>7}")
    if reg["por_classe"].get("OUTROS"):
        linhas.append(f"  {'OUTROS':<10} {reg['por_classe']['OUTROS']:>7}")

    linhas += [
        "-" * 58,
        f"  {'TOTAL':<10} {sum(reg['por_classe'].values()):>7}",
        "",
        _("SEPARADOS PARA ANALISE"),
        "-" * 58,
        _("  {duplicados:<18} {duplicados2:>7}   ({duplicados3:.2f}%)  mesmo "
          "SHA-256",
          duplicados=DUPLICADOS,
          duplicados2=reg['duplicados'],
          duplicados3=100.0 * reg['duplicados'] / t),
        _("  {suspeitos:<18} {suspeitos2:>7}   ({suspeitos3:.2f}%)  nao fecha "
          "na propria estrutura",
          suspeitos=SUSPEITOS,
          suspeitos2=reg['suspeitos'],
          suspeitos3=100.0 * reg['suspeitos'] / t),
        _("  {fragmentados:<18} {fragmentados2:>7}   remontados de dois "
          "pedacos",
          fragmentados=FRAGMENTADOS, fragmentados2=reg['fragmentados']),
        _("  {sem_cabecalho:<18} {sem_cabecalho2:>7}   achados pela rede, sem "
          "assinatura",
          sem_cabecalho=SEM_CABECALHO, sem_cabecalho2=reg['sem_cabecalho']),
    ]
    if "na_base" in reg:
        linhas += [
            _("  {falso_positivo:<18} {falso_positivo2:>7}   "
              "({falso_positivo3:.2f}%)  nao consta na base",
              falso_positivo=FALSO_POSITIVO,
              falso_positivo2=reg['falso_positivo'],
              falso_positivo3=100.0 * reg['falso_positivo'] / t),
            "",
            _("CONFERENCIA CONTRA A BASE ORIGINAL"),
            "-" * 58,
            _("  arquivos na base ..... {na_base}", na_base=reg['na_base']),
            _("  conferem byte a byte . {verdadeiros} ({cobertura:.2f}% da "
              "base)",
              verdadeiros=reg['verdadeiros'], cobertura=reg['cobertura']),
        ]
    else:
        linhas += [
            "",
            _("Sem base original, nao e possivel apontar falso-positivo:"),
            _("um arquivo pode ser valido e ainda assim nao pertencer ao"),
            _("conjunto procurado. O que se pode afirmar sozinho e que os"),
            _("arquivos em {suspeitos} nao fecham na propria estrutura.",
              suspeitos=SUSPEITOS),
        ]
    linhas += [
        "",
        _("total gravado ......... {total} arquivos, {bytes:.1f} MB",
          total=reg['total'], bytes=reg['bytes'] / 1e6),
        "",
        _("Os arquivos foram renomeados com o proprio SHA-256: o nome e a"),
        _("prova de integridade, e nao ha como haver colisao de nome."),
    ]
    texto = "\n".join(linhas)
    with open(os.path.join(saida, "relatorio.txt"), "w",
              encoding="utf-8") as fh:
        fh.write(texto + "\n")
    return texto

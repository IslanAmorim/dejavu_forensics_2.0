"""
Resgate: os dois casos que o Data Carving por assinatura nao alcanca.

O Dejavu 1.0, o DECA, o Foremost, o Scalpel e o PhotoRec partem todos da
mesma premissa: o arquivo comeca num numero magico e segue contiguo ate o
rodape. Quando qualquer uma das duas metades dessa premissa cai, todos
recuperam zero -- nao por implementacao ruim, mas por construcao.

  (a) CABECALHO DESTRUIDO. Sem os bytes da assinatura nao ha o que
      procurar. O arquivo esta inteiro no disco e nenhuma ferramenta por
      assinatura o encontra.

  (b) ARQUIVO FRAGMENTADO. O carver le adiante e encontra dados de outro
      arquivo; o parse nao fecha e o candidato e descartado.

Nos dois casos sobra um sinal que a assinatura nao usa: o CONTEUDO. A rede
de corpo classifica um cluster solto, sem cabecalho nenhum, em 87,3% dos
casos. Isso nao delimita arquivo sozinho -- a conta do orcamento de erro
(evidencia.py) prova que nao --, mas resolve as duas perguntas certas:
"onde ha dados desta classe?" e "qual pedaco continua este arquivo?".

O que a rede faz aqui e reduzir o espaco de busca. Quem confirma continua
sendo o parse estrutural: a remontagem so e aceita quando o formato fecha
sozinho, com o proprio tamanho declarado batendo. Nao ha remontagem "por
confianca alta" -- ha remontagem verificada.
"""

from __future__ import annotations

import os

import numpy as np

from . import carver as _carver
from . import evidencia, formats
from .idioma import _

# Janela de busca da remontagem, em clusters. O segundo fragmento de um
# arquivo raramente cai longe do primeiro num sistema FAT32.
JANELA_REMONTAGEM = 8192
MIN_CLUSTERS_RESGATE = 3


def intervalos_ocupados(ocupado: np.ndarray, inicio: int, fim: int):
    """Trechos [a, b) ja pertencentes a arquivos recuperados."""
    trecho = ocupado[inicio:fim]
    if not trecho.any():
        return []
    d = np.diff(np.concatenate(([0], trecho.view(np.int8), [0])))
    inicios = np.flatnonzero(d == 1) + inicio
    fins = np.flatnonzero(d == -1) + inicio
    return list(zip(inicios.tolist(), fins.tolist()))


# --- (b) remontagem de arquivo fragmentado ---------------------------------
def remontar(img, ocupado: np.ndarray, start: int, fam: str,
             max_clusters: int = JANELA_REMONTAGEM):
    """Tenta remontar um arquivo fragmentado que comeca em `start`.

    Num sistema de arquivos, um arquivo fragmenta porque OUTRO arquivo
    ocupa os clusters do meio. Isso reduz drasticamente onde procurar: o
    primeiro pedaco vai ate onde o intruso comeca, e o segundo retoma
    onde ele acaba. Cada arquivo ja recuperado na janela vira, assim, um
    par de candidatos (fim do primeiro pedaco, inicio do segundo).

    A hipotese so e aceita se o parse do formato fechar -- o proprio
    arquivo declara o tamanho e ele tem de bater. Devolve (bytes, usados,
    trechos) ou (None, 0, []).
    """
    cl = img.cluster
    limite = min(start + max_clusters, img.total)
    candidatos = intervalos_ocupados(ocupado, start + 1, limite)
    if not candidatos:
        return None, 0, []

    cabeca_max = min(candidatos[-1][0] - start, max_clusters)
    if cabeca_max <= 0:
        return None, 0, []
    cabeca = img.read_at(start, cabeca_max)

    for a, b in candidatos:
        g = a - start                       # clusters antes do intruso
        if g <= 0:
            continue
        primeira = cabeca[:g * cl]
        # O segundo pedaco retoma logo apos o intruso. Le ate o proximo
        # trecho ocupado, ou ate o fim da janela.
        seguinte = next((x for x, _ in candidatos if x >= b), limite)
        disponivel = min(seguinte - b, max_clusters - g)
        if disponivel <= 0:
            continue
        segunda = img.read_at(b, disponivel)

        montado = primeira + segunda
        fim = formats.structural_end(fam, montado)
        if fim and g * cl < fim <= len(montado):
            usados = (fim - g * cl + cl - 1) // cl
            return (montado[:fim], g,
                    [(start, start + g), (b, b + usados)])
    return None, 0, []


def remontar_fragmentados(carv, verbose: bool = True) -> dict:
    """Passa por todos os candidatos a fragmentado anotados pelo carver."""
    reg = {"tentados": 0, "remontados": 0, "bytes": 0, "por_classe": {}}
    img = carv.img
    for start, fam, cls in list(carv.fragmentados):
        if fam not in _carver.STRUCTURAL:
            continue
        reg["tentados"] += 1
        dados, _g, trechos = remontar(img, carv.ocupado, start, fam)
        if not dados:
            continue
        rot = formats.deep_label(dados)
        if rot:
            cls, ext = rot
        else:
            ext = formats.EXT.get(cls, "bin")
        nome = os.path.join(carv.outdir, f"{start}_remontado.{ext}")
        with open(nome, "wb") as fh:
            fh.write(dados)
        for a, b in trechos:
            carv.ocupado[a:b] = True
        reg["remontados"] += 1
        reg["bytes"] += len(dados)
        reg["por_classe"][cls] = reg["por_classe"].get(cls, 0) + 1
        if verbose:
            print(_("   remontado {cls} em {start}: {dados} bytes, {trechos} "
                    "fragmentos",
                    cls=cls,
                    start=start,
                    dados=len(dados),
                    trechos=len(trechos)), flush=True)
    return reg


# --- (a) resgate de arquivo sem cabecalho ----------------------------------
def sem_cabecalho(carv, limiar: float = 0.60,
                  minimo: int = MIN_CLUSTERS_RESGATE,
                  verbose: bool = True) -> dict:
    """Procura arquivos nos clusters que sobraram, sem numero magico.

    Varre o que nao pertence a nenhum arquivo recuperado, classifica cada
    cluster pela rede de corpo e junta trechos contiguos de mesma classe.
    Um trecho longo e coerente e um arquivo cujo cabecalho se perdeu.

    O nome de saida leva o sufixo `_sem_cabecalho` porque a classe vem da
    rede, nao de assinatura: e uma atribuicao estatistica, e o laudo tem
    de poder dizer isso.
    """
    modelo = carv.models.get("body")
    if not modelo:
        return {"resgatados": 0, "erro": _("sem modelo de corpo treinado")}

    img = carv.img
    cl = img.cluster
    classes = []
    inv = {v: k for k, v in formats.LABEL.items()}
    inv[formats.NEG_LABEL] = formats.NEG
    for c in modelo["estimator"].classes_:
        classes.append(inv.get(int(c), formats.NEG))

    reg = {"resgatados": 0, "bytes": 0, "clusters_examinados": 0,
           "por_classe": {}}
    por_bloco = _carver.READ_BLOCK // cl
    base = 0
    while base < img.total:
        livres = np.flatnonzero(~carv.ocupado[base:base + por_bloco])
        if len(livres) < minimo:
            base += por_bloco
            continue
        bloco = img.block_at(base)
        if bloco is None:
            break
        livres = livres[livres < len(bloco)]
        if len(livres) < minimo:
            base += len(bloco)
            continue

        # Clusters zerados nao carregam informacao: fora da conta.
        util = livres[bloco[livres].any(axis=1)]
        if len(util) >= minimo:
            reg["clusters_examinados"] += len(util)
            P = evidencia.probabilidade_por_cluster(
                modelo, [bloco[i].tobytes() for i in util], carv.mode)
            for ini, fim, cls, conf in evidencia.corridas(
                    P, classes, limiar=limiar, minimo=minimo):
                # Exige que o trecho seja contiguo no disco, nao so na lista.
                idx = util[ini:fim]
                if idx[-1] - idx[0] != len(idx) - 1:
                    continue
                a, b = base + int(idx[0]), base + int(idx[-1]) + 1
                dados = img.read_at(a, b - a)
                # Se tiver assinatura, o carving normal ja teria pego: e
                # sinal de que o trecho nao e o que parece.
                if _carver._family_at(dados[:512]) is not None:
                    continue
                ext = formats.EXT.get(cls, "bin")
                nome = os.path.join(carv.outdir,
                                    f"{a}_sem_cabecalho.{ext}")
                with open(nome, "wb") as fh:
                    fh.write(dados)
                carv.ocupado[a:b] = True
                reg["resgatados"] += 1
                reg["bytes"] += len(dados)
                reg["por_classe"][cls] = reg["por_classe"].get(cls, 0) + 1
                if verbose and reg["resgatados"] % 50 == 0:
                    print(_("   {resgatados} resgatados (cluster {a})",
                            resgatados=reg['resgatados'], a=a), flush=True)
        base += len(bloco)
    return reg

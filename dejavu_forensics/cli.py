"""
Linha de comando do DF2.

Os parametros seguem os do Dejavu 1.0 (main.c) onde faz sentido -- -o para
a pasta de saida, -vv para detalhar, -fex para o modo de extracao de
atributos -- e acrescentam o que 16 classes exigem: -t para escolher tipos
e o subcomando de treino, que no Dejavu ficava fora da ferramenta.

Comandos, opcoes e valores tem nome em portugues e em ingles (auditar =
audit, --saida = --output, estrutura = structure); --lang en|pt escolhe o
idioma das mensagens so naquela execucao.

    python -m dejavu_forensics base    <pasta_16mil>            # rotula e monta o treino
    python -m dejavu_forensics treinar --fex ext --modelo mlp   # treina as redes
    python -m dejavu_forensics carve   imagem.img -o saida      # recupera
    python -m dejavu_forensics auditar saida --base <pasta_16mil>
"""

from __future__ import annotations

import argparse
import os
import sys

from . import (audit, carver, delimitador, corpus, extensoes, formats, idioma,
               resgate, train)
from .idioma import _

RAIZ = extensoes._raiz()
DADOS = os.path.join(RAIZ, "dados")
MODELOS = os.path.join(RAIZ, "modelos")


def cmd_base(a):
    r = corpus.build(a.pasta, a.saida)
    print(_("\n=== CENSO DA BASE ==="))
    for cls, n in sorted(r["tally"].items(), key=lambda x: -x[1]):
        print(f"{n:6d}  {cls}")
    print(_("\namostras: cabecalho {n_head}, rodape {n_foot}, corpo {n_body}",
            n_head=r['n_head'], n_foot=r['n_foot'], n_body=r['n_body']))
    print(_("gravado em {npz}", npz=r['npz']))
    return 0


def cmd_treinar(a):
    r = train.train(a.dados, a.modelos, mode=a.fex, kind=a.modelo,
                    folds=a.folds, parts=tuple(a.partes))
    print(_("\n=== RESUMO ==="))
    for parte, info in r.items():
        if "acuracia_media" in info:
            print(_("{parte:<9} acuracia {acuracia_media:6.2f}% (+/- "
                    "{acuracia_desvio:.2f})  {amostras} amostras",
                    parte=parte,
                    acuracia_media=info['acuracia_media'] * 100,
                    acuracia_desvio=info['acuracia_desvio'] * 100,
                    amostras=info['amostras']))
        else:
            print(_("{parte:<9} treinado com {amostras} amostras",
                    parte=parte, amostras=info['amostras']))
    return 0


def cmd_cascata(a):
    r = train.treinar_cascata(a.dados, a.modelos, part=a.parte, mode=a.fex,
                              epocas=a.epocas, limiar=a.limiar)
    print(_("\n=== CASCATA ==="))
    print(_("camada 2 (MLP) .............. {acuracia_camada2:6.2f}%",
            acuracia_camada2=r['acuracia_camada2'] * 100))
    print(_("camada 3 (Transformer) ...... {acuracia_camada3:6.2f}%   "
            "{ms_por_cluster_camada3:.2f} ms/cluster",
            acuracia_camada3=r['acuracia_camada3'] * 100,
            ms_por_cluster_camada3=r['ms_por_cluster_camada3']))
    print(_("cascata ..................... {acuracia_cascata:6.2f}%   "
            "escalando {fracao_escalada:.1f}%",
            acuracia_cascata=r['acuracia_cascata'] * 100,
            fracao_escalada=r['fracao_escalada'] * 100))
    rel = r["relatorio"]
    print(f"\n{_('classe'):<8} {_('camada2'):>9} {_('camada3'):>9} {_('cascata'):>9}")
    for cls in [formats.NEG] + formats.CLASSES:
        if cls not in rel["camada2"]:
            continue
        print(f"{cls:<8} "
              f"{rel['camada2'][cls]['f1-score'] * 100:>8.1f}% "
              f"{rel['camada3'][cls]['f1-score'] * 100:>8.1f}% "
              f"{rel['cascata'][cls]['f1-score'] * 100:>8.1f}%")
    return 0


def carregar_svm(modelos_dir: str):
    """Carrega o banco de 16 SVM (linha do mestrado), ou None se ausente."""
    from . import svm16
    return svm16.carregar_banco(modelos_dir)


def cmd_carve(a):
    modelos = None
    banco_svm = None
    if not a.sem_ml and a.modelo == "svm":
        banco_svm = carregar_svm(a.modelos)
        if banco_svm is None:
            print(_("aviso: SVM nao encontrado; seguindo so com a estrutura"),
                  file=sys.stderr)
    elif not a.sem_ml:
        modelos = train.load_models(a.modelos, a.fex, a.modelo)
        if a.rede_rodape:
            # Rede de rodape podada (subcomando podar) no lugar da completa.
            import joblib
            rede = joblib.load(a.rede_rodape)
            if rede.get("mode") != a.fex:
                print(_("erro: a rede {rede_rodape} usa atributos '{mode}', "
                        "mas --fex e '{fex}'",
                        rede_rodape=a.rede_rodape,
                        mode=rede.get('mode'),
                        fex=a.fex),
                      file=sys.stderr)
                return 2
            modelos["footer"] = rede
            print(_("rede de rodape: {rede_rodape} ({entradas} entradas)",
                    rede_rodape=os.path.basename(a.rede_rodape),
                    entradas=len(rede.get('entradas', []))))
        if not any(modelos.values()):
            print(_("aviso: nenhum modelo encontrado em {modelos}; seguindo "
                    "so com a estrutura", modelos=a.modelos), file=sys.stderr)
            modelos = None
    tipos = tuple(t.strip().upper() for t in a.tipos.split(",")) \
        if a.tipos else None
    if tipos:
        invalidos = [t for t in tipos if t not in formats.CLASSES]
        if invalidos:
            print(_("tipos invalidos: {invalidos}\nvalidos: {classes}",
                    invalidos=invalidos, classes=', '.join(formats.CLASSES)), file=sys.stderr)
            return 2

    delim = None
    if a.rodape == "sequencial":
        delim = delimitador.padrao(a.modelos, a.cluster)
        if delim is None:
            print(_("aviso: sem modelos/delimitador.joblib (ou cluster diferente "
                  "de 4096); usando --rodape estrutura"), file=sys.stderr)
    c = carver.Carver(a.imagem, a.saida, models=modelos, mode=a.fex,
                      cluster=a.cluster, offset=a.offset,
                      use_ml=not a.sem_ml, min_conf=a.confianca,
                      types=tipos, verbose=a.verbose, veto_ml=a.veto_ml,
                      rodape=a.rodape, svm_bank=banco_svm, delimitador=delim)
    st = c.run()
    selos = delimitador.gravar_selos(c.selos, a.saida)
    if selos:
        print(_("selo de certeza: {selos}", selos=selos))

    if a.remontar:
        print(_("\n=== remontagem de arquivos fragmentados ==="), flush=True)
        r = resgate.remontar_fragmentados(c, verbose=a.verbose)
        print(_("{remontados} remontados de {tentados} candidatos "
                "({bytes:.1f} MB)",
                remontados=r['remontados'],
                tentados=r['tentados'],
                bytes=r['bytes'] / 1e6))
        for cls, n in sorted(r["por_classe"].items(), key=lambda x: -x[1]):
            print(f"   {cls:<8} {n}")

    if a.resgatar:
        print(_("\n=== resgate de arquivos sem cabecalho ==="), flush=True)
        r = resgate.sem_cabecalho(c, limiar=a.limiar_resgate,
                                  verbose=a.verbose)
        if r.get("erro"):
            print(_("nao foi possivel: {erro}", erro=r['erro']))
        else:
            print(_("{resgatados} resgatados ({bytes:.1f} MB) de "
                    "{clusters_examinados} clusters livres examinados",
                    resgatados=r['resgatados'],
                    bytes=r['bytes'] / 1e6,
                    clusters_examinados=r['clusters_examinados']))
            for cls, n in sorted(r["por_classe"].items(), key=lambda x: -x[1]):
                print(f"   {cls:<8} {n}")

    print(_("\n{arquivos} arquivos recuperados em {tempo_s} s",
            arquivos=st['arquivos'], tempo_s=st['tempo_s']))
    print(_("{bytes:.1f} MB, {clusters_lidos} clusters lidos, {candidatos} "
            "candidatos, {descartados} descartados, {rejeitados_ml} vetados "
            "pela rede",
            bytes=st['bytes'] / 1e6,
            clusters_lidos=st['clusters_lidos'],
            candidatos=st['candidatos'],
            descartados=st['descartados'],
            rejeitados_ml=st['rejeitados_ml']))
    for cls, n in sorted(st["por_classe"].items(), key=lambda x: -x[1]):
        print(f"   {cls:<8} {n}")
    return 0


def cmd_podar(a):
    from . import poda
    if not a.so_relatorio:
        ks = (8, 32) if a.rapido else tuple(int(x) for x in a.k.split(","))
        poda.executar(a.dados, a.saida, base=a.base, mode=a.fex,
                      folds=3 if a.rapido else a.folds, ks=ks,
                      salvar=os.path.join(a.modelos, "poda") if a.salvar
                      else None,
                      limite=300 if a.rapido else None,
                      log=lambda t: print(t, flush=True))
    from . import poda_relatorio
    print(poda_relatorio.gerar(os.path.join(a.saida, "resultados_poda.json"),
                               a.saida))
    return 0


def cmd_nova_extensao(a):
    from . import extensoes
    if a.listar or not a.extensao:
        defs = extensoes.carregar()
        cat = [n for n, d in defs.items() if d.get("catalogo")]
        criadas = [n for n, d in defs.items() if not d.get("catalogo")]
        base = [c for c in formats.CLASSES if c not in defs]
        print(_("{criadas} extensoes no software:",
                criadas=len(base) + len(cat) + len(criadas)))
        print(_("  base ({base}): {base2}",
                base=len(base), base2=' '.join(base)))
        print(_("  catalogo ({cat}): {cat2}", cat=len(cat), cat2=' '.join(cat)))
        if not criadas:
            print(_("Criadas com nova-extensao: nenhuma. Para criar: coloque "
                    "exemplos em {pasta_exemplos}{sep}<ext> e rode "
                    "'nova-extensao <ext>'.",
                    pasta_exemplos=extensoes.PASTA_EXEMPLOS, sep=os.sep))
        else:
            print(_("Criadas com nova-extensao ({criadas}):",
                    criadas=len(criadas)))
        for nome in criadas:
            d = defs[nome]
            t = d.get("autoteste", {})
            print(_("  {nome:<8} .{extensao:<6} inicio {assinatura:<24} fim: "
                    "{d}  [{identicos}/{exemplos} identicos no teste]",
                    nome=nome,
                    extensao=d['extensao'],
                    assinatura=bytes.fromhex(d['assinatura']).hex(' ').upper(),
                    d=extensoes.descrever(d),
                    identicos=t.get('identicos', '?'),
                    exemplos=t.get('exemplos', '?')))
        return 0
    if a.remover:
        try:
            ok = extensoes.remover(a.extensao)
        except ValueError as e:
            print(_("Nao foi possivel: {e}", e=e), file=sys.stderr)
            return 2
        print(_("{extensao} removida.", extensao=a.extensao.upper()) if ok else
              _("{extensao} nao e uma extensao criada com nova-extensao.",
                extensao=a.extensao.upper()))
        return 0 if ok else 1
    try:
        r = extensoes.aprender(a.extensao, a.amostras, a.assinatura)
    except ValueError as e:
        print(_("\nNao foi possivel: {e}", e=e), file=sys.stderr)
        return 2
    d = r["definicao"]
    rede = r["rede"]
    pct = lambda v: f"{v * 100:.0f}%"
    print("\n" + "=" * 70)
    print(_("EXTENSAO {nome}: {aprovada}  (criterio: >= {limiar})",
            nome=r['nome'],
            aprovada=_('APROVADA') if r['aprovada'] else _('REPROVADA'),
            limiar=pct(extensoes.LIMIAR)))
    print(_("  inicio     : {assinatura}",
            assinatura=bytes.fromhex(d['assinatura']).hex(' ').upper()))
    print(_("  fim        : {d}", d=extensoes.descrever(d)))
    print(_("  recuperacao: {identicos} de {testados} identicos byte a byte "
            "({identicos2}), em exemplos fora do aprendizado",
            identicos=r['identicos'],
            testados=r['testados'],
            identicos2=pct(r['identicos'] / max(r['testados'], 1))))
    for p, q in (("header", "cabecalho"), ("footer", "rodape")):
        c = r["cxc"][p]
        print(_("  {q:<11}: classe x contra-classe  MLP F1 {f1} | SVM F1 "
                "{f12}", q=q, f1=pct(c['mlp']['f1']), f12=pct(c['svm']['f1'])))
    print(_("  rede unica : cabecalho F1 {f1} | rodape F1 {f12} | corpo F1 "
            "{f13}",
            f1=pct(rede['header']['f1']),
            f12=pct(rede['footer']['f1']),
            f13=pct(rede['body']['f1'])))
    print(_("  16 classes : cabecalho {acuracia_16_classes} | rodape "
            "{acuracia_16_classes2} | corpo {acuracia_16_classes3} (continuam "
            "reconhecidas)",
            acuracia_16_classes=pct(rede['header']['acuracia_16_classes']),
            acuracia_16_classes2=pct(rede['footer']['acuracia_16_classes']),
            acuracia_16_classes3=pct(rede['body']['acuracia_16_classes'])))
    if r["aprovada"]:
        print(_("\n  {nome} JA FAZ PARTE DO SOFTWARE: carve, interface e "
                "auditoria a reconhecem sozinhos, com as redes novas.",
                nome=r['nome']))
    else:
        print(_("\n  Nao entrou no software. Motivo: ") + "; ".join(r["motivos"]))
        print(_("  Dica: use {recomendado} exemplos, como cada classe da "
                "tese, e rode de novo.", recomendado=extensoes.RECOMENDADO))
    print(_("\n  Relatorio de treinamento: {relatorio}",
            relatorio=r['relatorio']))
    print("=" * 70)
    return 0 if r["aprovada"] else 3


def cmd_treinar_catalogo(a):
    from . import catalogo, catalogo_treino
    nomes = [x.strip().upper() for x in a.extensoes.split(",")] \
        if a.extensoes else None
    invalidas = [n for n in (nomes or []) if n not in catalogo.FORMATOS]
    if invalidas:
        print(_("fora do catalogo: {invalidas}\ncatalogo: {nomes}",
                invalidas=invalidas, nomes=', '.join(catalogo.NOMES)), file=sys.stderr)
        return 2
    r = catalogo_treino.treinar(nomes, log=lambda t: print(t, flush=True))
    with open(r["relatorio"], encoding="utf-8") as fh:
        print("\n" + fh.read())
    return 0


def cmd_cxc(a):
    from . import classe_contraclasse as cc
    if a.acao == "treinar":
        cc.treinar_banco(log=lambda t: print(t, flush=True))
    elif a.acao == "matriz":
        import numpy as np
        m = cc.matriz(log=lambda t: print(t, flush=True))
        np.savez(a.saida or "classe_x_classe.npz",
                 **{k: np.array(v) for k, v in m.items()})
    elif a.acao == "confirmar":
        if not a.pasta:
            print(_("informe --pasta com os arquivos recuperados"), file=sys.stderr)
            return 2
        pasta = os.path.normpath(a.pasta)
        saida = a.saida or pasta + "_confirmacao.csv"
        cc.confirmar(pasta, saida)
        print(_("gravado: {saida}", saida=saida))
        return 0
    b = cc.Banco()
    print(_("\nCLASSE x CONTRA-CLASSE: {classes} extensoes ({criado}) - F1 em "
            "arquivos fora do treino",
            classes=len(b.classes), criado=b.manifesto['criado']))
    print(f"{_('classe'):<8}{_('MLP cab.'):>10}{_('MLP rod.'):>10}{_('SVM cab.'):>10}"
          f"{_('SVM rod.'):>10}")
    for n, v in b.manifesto["classes"].items():
        print(f"{n:<8}" + "".join(f"{v[p][q]['f1'] * 100:>9.1f}%" for q in
                                  ("mlp", "svm") for p in cc.POSICOES))
    return 0


def cmd_autoteste(a):
    from . import autoteste
    modelos = train.load_models(a.modelos, a.fex, a.modelo)
    if not any(modelos.values()):
        modelos = None
    r = autoteste.executar(a.base, por_classe=a.por_classe, slack=a.slack,
                           models=modelos, mode=a.fex,
                           progresso=lambda t: print(f"   {t}", flush=True))
    print(f"\n{_('Classe'):<10} {_('Na imagem'):>10} {_('Recuperados'):>12} "
          f"{_('Byte a byte'):>12}")
    print("-" * 48)
    for linha in r["linhas"]:
        if linha["esperados"]:
            print(f"{linha['classe']:<10} {linha['esperados']:>10} "
                  f"{linha['exatos']:>12} {linha['taxa']:>11.1f}%")
    print("-" * 48)
    print(f"{_('TOTAL'):<10} {r['total_esperados']:>10} {r['total_exatos']:>12} "
          f"{r['taxa_total']:>11.1f}%")
    print(_("\n{gravados} arquivos gravados de uma imagem de "
            "{tamanho_imagem_mb:.1f} MB em {tempo_s} s",
            gravados=r['gravados'],
            tamanho_imagem_mb=r['tamanho_imagem_mb'],
            tempo_s=r['tempo_s']))
    print(_("{espurios} nao conferem com nenhum original. Espaco livre: "
            "{slack}.", espurios=r['espurios'],
            slack=VALORES_EN.get(r['slack'], r['slack']) if _em_ingles()
            else r['slack']))
    return 0


def cmd_auditar(a):
    print(_("indexando a base original..."), flush=True)
    indice = audit.indexar_base(a.base, os.path.join(a.dados, "rotulos.csv"))
    print(_("   {indice} hashes unicos na base", indice=len(indice)))
    reg = audit.auditar(a.saida, indice, mover=a.mover)
    print()
    print(audit.tabela(reg, a.tempo))
    destino = a.csv or os.path.join(a.saida, "auditoria.csv")
    audit.gravar_csv(reg, destino)
    print(_("\ndetalhamento em {destino}", destino=destino))
    return 0


# Nomes em ingles dos comandos, opcoes e valores; os em portugues continuam
# valendo, e a ajuda mostra primeiro os da lingua escolhida (--lang,
# DEJAVU_LANG, a escolha gravada pela janela ou o idioma do sistema).
COMANDOS_EN = {"base": "dataset", "treinar": "train", "cascata": "cascade",
               "podar": "prune", "nova-extensao": "new-extension",
               "treinar-catalogo": "train-catalog",
               "classe-contraclasse": "class-counterclass",
               "autoteste": "selftest", "auditar": "audit"}
OPCOES_EN = {"--saida": "--output", "--dados": "--data",
             "--modelos": "--models", "--modelo": "--model",
             "--partes": "--parts", "--parte": "--part",
             "--epocas": "--epochs", "--limiar": "--threshold",
             "--tipos": "--types", "--confianca": "--confidence",
             "--sem-ml": "--no-ml", "--rodape": "--footer",
             "--remontar": "--reassemble", "--resgatar": "--rescue",
             "--limiar-resgate": "--rescue-threshold",
             "--veto-ml": "--ml-veto", "--rede-rodape": "--footer-net",
             "--rapido": "--quick", "--salvar": "--save",
             "--so-relatorio": "--report-only", "--amostras": "--samples",
             "--assinatura": "--signature", "--listar": "--list",
             "--remover": "--remove", "--extensoes": "--extensions",
             "--pasta": "--folder", "--por-classe": "--per-class",
             "--tempo": "--time", "--mover": "--move"}
VALORES_EN = {"estrutura": "structure", "sequencial": "sequential",
              "nenhum": "none", "evidencia": "evidence", "aleatorio": "random",
              "listar": "list", "treinar": "train", "matriz": "matrix",
              "confirmar": "confirm"}


def _em_ingles():
    return idioma.atual() != "pt"


def _comando(sub, nome, func, ajuda):
    en = COMANDOS_EN.get(nome)
    nomes = [nome] + ([en] if en else [])
    if _em_ingles():
        nomes.reverse()
    s = sub.add_parser(nomes[0], aliases=nomes[1:], help=ajuda)
    s.set_defaults(func=func)
    return s


def _opcao(p, *nomes, **kw):
    """add_argument com o nome em ingles junto; o destino segue o portugues."""
    longos = [n for n in nomes if n.startswith("--")]
    en = [OPCOES_EN[n] for n in longos if n in OPCOES_EN]
    if en:
        curtos = [n for n in nomes if not n.startswith("--")]
        kw.setdefault("dest", longos[0][2:].replace("-", "_"))
        nomes = curtos + (en + longos if _em_ingles() else longos + en)
        if kw.get("action") is None and "choices" not in kw:
            kw.setdefault("metavar", nomes[len(curtos)][2:].upper())
    if any(v in VALORES_EN for v in kw.get("choices", ())):
        mapa = {VALORES_EN.get(v, v): v for v in kw["choices"]}
        kw["type"] = lambda s: mapa.get(s, s)
        kw["metavar"] = "{%s}" % ",".join(
            VALORES_EN.get(v, v) if _em_ingles() else v for v in kw["choices"])
    return p.add_argument(*nomes, **kw)


def main(argv=None):
    pre = argparse.ArgumentParser(prog="dejavu_forensics", add_help=False,
                                  allow_abbrev=False)
    pre.add_argument("--lang", choices=list(idioma.IDIOMAS))
    lingua, argv = pre.parse_known_args(argv)
    if lingua.lang:
        idioma.definir(lingua.lang)      # so nesta execucao; nao grava
    p = argparse.ArgumentParser(
        prog="dejavu_forensics",
        description=_("Dejavu Forensics 2.0 -- recuperacao de {classes} "
                      "formatos por machine learning",
                      classes=len(formats.CLASSES)))
    p.add_argument("--lang", choices=list(idioma.IDIOMAS),
                   help=_("idioma das mensagens (padrao: o escolhido na "
                          "janela ou o do sistema)"))
    sub = p.add_subparsers(dest="cmd", required=True, metavar=_("comando"))

    b = _comando(sub, "base", cmd_base,
                 _("rotula a base e monta o conjunto de treino"))
    b.add_argument("pasta", metavar=_("pasta"),
                   help=_("pasta com os arquivos da base autoral"))
    _opcao(b, "-o", "--saida", default=DADOS)

    t = _comando(sub, "treinar", cmd_treinar,
                 _("treina as redes de cabecalho, rodape e corpo"))
    _opcao(t, "--dados", default=DADOS)
    _opcao(t, "--modelos", default=MODELOS)
    _opcao(t, "--fex", default="ext", choices=["ext", "histo", "raw"],
           help=_("modo de extracao de atributos (padrao: ext)"))
    _opcao(t, "--modelo", default="mlp", choices=["mlp", "svm"],
           help=_("mlp = rede neural (padrao); svm = igual ao Dejavu 1.0"))
    _opcao(t, "--folds", type=int, default=10,
           help=_("validacao cruzada; 0 desliga"))
    _opcao(t, "--partes", nargs="+", default=list(train.PARTS),
           choices=list(train.PARTS))

    k = _comando(sub, "cascata", cmd_cascata,
                 _("treina a camada 3 (Transformer de bytes) e mede "
                   "o ganho da cascata"))
    _opcao(k, "--dados", default=DADOS)
    _opcao(k, "--modelos", default=MODELOS)
    _opcao(k, "--parte", default="header", choices=list(train.PARTS))
    _opcao(k, "--fex", default="ext", choices=["ext", "histo", "raw"])
    _opcao(k, "--epocas", type=int, default=8)
    _opcao(k, "--limiar", type=float, default=0.85,
           help=_("confianca da camada 2 abaixo da qual vale acionar "
                  "a camada 3 (padrao 0.85)"))

    c = _comando(sub, "carve", cmd_carve,
                 _("recupera arquivos de uma imagem pericial"))
    c.add_argument("imagem", metavar=_("imagem"))
    _opcao(c, "-o", "--saida", required=True)
    _opcao(c, "--modelos", default=MODELOS)
    _opcao(c, "--fex", default="ext", choices=["ext", "histo", "raw"])
    _opcao(c, "--modelo", default="mlp", choices=["mlp", "svm"])
    _opcao(c, "-t", "--tipos",
           help=_("lista separada por virgula, ex: DOC,XLS,JPEG"))
    _opcao(c, "--cluster", type=int, default=carver.CLUSTER)
    _opcao(c, "--offset", type=int, default=0,
           help=_("deslocamento da particao dentro da imagem, em bytes"))
    _opcao(c, "--confianca", type=float, default=0.0,
           help=_("confianca minima da rede para aceitar a decisao"))
    _opcao(c, "--sem-ml", action="store_true",
           help=_("so estrutura e numero magico, sem rede neural"))
    _opcao(c, "--rodape", default="estrutura",
           choices=["estrutura", "sequencial", "ml", "nenhum", "evidencia"],
           help=_("como fechar ACCDB, SQL e EML: estrutura (padrao), "
                  "sequencial (segmentacao da sequencia inteira, com "
                  "selo de certeza), "
                  "ml (rede a cada cluster, como o Dejavu 1.0), "
                  "evidencia (ponto de mudanca da sequencia inteira) "
                  "ou nenhum (equivale ao -nofooter)"))
    _opcao(c, "--remontar", action="store_true",
           help=_("tenta remontar arquivos fragmentados usando os "
                  "arquivos vizinhos ja recuperados como pista"))
    _opcao(c, "--resgatar", action="store_true",
           help=_("procura arquivos sem cabecalho nos clusters livres, "
                  "pela rede de corpo"))
    _opcao(c, "--limiar-resgate", type=float, default=0.60,
           help=_("confianca minima da rede no resgate (padrao 0.60)"))
    _opcao(c, "--veto-ml", action="store_true",
           help=_("deixa a rede vetar assinatura ja casada, como faz o "
                  "Dejavu 1.0 (desligado por padrao; ver README)"))
    _opcao(c, "--rede-rodape",
           help=_("arquivo .joblib de uma rede de rodape podada "
                  "(gerada por 'podar --salvar'); use com --rodape ml"))
    _opcao(c, "-vv", "--verbose", action="store_true")

    po = _comando(sub, "podar", cmd_podar,
                  _("poda das entradas da rede de rodape guiada "
                    "pelo orcamento de erro"))
    _opcao(po, "--dados", default=DADOS)
    _opcao(po, "--modelos", default=MODELOS,
           help=_("com --salvar, as redes podadas vao para "
                  "<modelos>/poda"))
    _opcao(po, "--base",
           help=_("pasta da base original: mede a recuperacao "
                  "arquivo por arquivo, cluster a cluster"))
    _opcao(po, "--fex", default="ext", choices=["ext", "histo"])
    _opcao(po, "--folds", type=int, default=5)
    _opcao(po, "--k", default=",".join(map(str, (4, 8, 16, 32, 64, 128))),
           help=_("numeros de entradas testados (padrao "
                  "4,8,16,32,64,128)"))
    _opcao(po, "--rapido", action="store_true",
           help=_("300 arquivos por classe, 3 folds, k=8,32"))
    _opcao(po, "--salvar", action="store_true",
           help=_("treina e grava as redes podadas finais"))
    _opcao(po, "-o", "--saida", default=os.path.join(RAIZ, "resultados_poda"))
    _opcao(po, "--so-relatorio", action="store_true",
           help=_("refaz o relatorio e os graficos a partir do JSON"))

    nx = _comando(sub, "nova-extensao", cmd_nova_extensao,
                  _("acrescenta uma extensao aprendendo com exemplos "
                    "(pasta extensoes_novas/<ext>)"))
    nx.add_argument("extensao", nargs="?", metavar=_("extensao"),
                    help=_("ex.: psd"))
    _opcao(nx, "--amostras",
           help=_("pasta com os exemplos (padrao: extensoes_novas/<ext>)"))
    _opcao(nx, "--assinatura",
           help=_("bytes do inicio em hex, se os exemplos nao tiverem "
                  "inicio em comum (ex.: '25 50 44 46')"))
    _opcao(nx, "--listar", action="store_true",
           help=_("mostra as extensoes ja acrescentadas"))
    _opcao(nx, "--remover", action="store_true",
           help=_("tira a extensao informada"))

    tc = _comando(sub, "treinar-catalogo", cmd_treinar_catalogo,
                  _("treina JUNTAS as extensoes do catalogo que tem "
                    "exemplos em extensoes_novas/<ext>; entram as "
                    "que passarem de 80%%"))
    _opcao(tc, "--extensoes",
           help=_("lista separada por virgula (padrao: todo o catalogo)"))

    cx = _comando(sub, "classe-contraclasse", cmd_cxc,
                  _("SVM e MLP de cada extensao contra a contra-classe"))
    _opcao(cx, "acao", choices=["listar", "treinar", "matriz", "confirmar"],
           help=_("listar os F1; treinar todas; matriz par a par "
                  "(JPEG x PNG...); confirmar arquivos recuperados"))
    _opcao(cx, "--pasta",
           help=_("pasta com arquivos recuperados (confirmar)"))
    _opcao(cx, "--saida", help=_("arquivo de saida (confirmar, matriz)"))

    t2 = _comando(sub, "autoteste", cmd_autoteste,
                  _("mede a ferramenta contra uma resposta conhecida"))
    t2.add_argument("base", help=_("pasta com a base de arquivos"))
    _opcao(t2, "--por-classe", type=int, default=5)
    _opcao(t2, "--slack", default="aleatorio", choices=["aleatorio", "zero"],
           help=_("conteudo do espaco livre (padrao: aleatorio, "
                  "como o wipe deixa)"))
    _opcao(t2, "--modelos", default=MODELOS)
    _opcao(t2, "--fex", default="ext", choices=["ext", "histo", "raw"])
    _opcao(t2, "--modelo", default="mlp", choices=["mlp", "svm"])

    a = _comando(sub, "auditar", cmd_auditar,
                 _("confere a saida contra a base original"))
    a.add_argument("saida", metavar=_("saida"))
    _opcao(a, "--base", required=True, help=_("pasta da base autoral"))
    _opcao(a, "--dados", default=DADOS)
    _opcao(a, "--csv")
    _opcao(a, "--tempo", type=float,
           help=_("tempo do carving, em segundos"))
    _opcao(a, "--mover", action="store_true",
           help=_("move duplicados e falso-positivos para subpastas"))

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

"""
Linha de comando do DF2.

Os parametros seguem os do Dejavu 1.0 (main.c) onde faz sentido -- -o para
a pasta de saida, -vv para detalhar, -fex para o modo de extracao de
atributos -- e acrescentam o que 16 classes exigem: -t para escolher tipos
e o subcomando de treino, que no Dejavu ficava fora da ferramenta.

    python -m dejavu_forensics base    <pasta_16mil>            # rotula e monta o treino
    python -m dejavu_forensics treinar --fex ext --modelo mlp   # treina as redes
    python -m dejavu_forensics carve   imagem.img -o saida      # recupera
    python -m dejavu_forensics auditar saida --base <pasta_16mil>
"""

from __future__ import annotations

import argparse
import os
import sys

from . import audit, carver, delimitador, corpus, formats, resgate, train

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, "dados")
MODELOS = os.path.join(RAIZ, "modelos")


def cmd_base(a):
    r = corpus.build(a.pasta, a.saida)
    print("\n=== CENSO DA BASE ===")
    for cls, n in sorted(r["tally"].items(), key=lambda x: -x[1]):
        print(f"{n:6d}  {cls}")
    print(f"\namostras: cabecalho {r['n_head']}, rodape {r['n_foot']}, "
          f"corpo {r['n_body']}")
    print(f"gravado em {r['npz']}")
    return 0


def cmd_treinar(a):
    r = train.train(a.dados, a.modelos, mode=a.fex, kind=a.modelo,
                    folds=a.folds, parts=tuple(a.partes))
    print("\n=== RESUMO ===")
    for parte, info in r.items():
        if "acuracia_media" in info:
            print(f"{parte:<9} acuracia {info['acuracia_media'] * 100:6.2f}% "
                  f"(+/- {info['acuracia_desvio'] * 100:.2f})  "
                  f"{info['amostras']} amostras")
        else:
            print(f"{parte:<9} treinado com {info['amostras']} amostras")
    return 0


def cmd_cascata(a):
    r = train.treinar_cascata(a.dados, a.modelos, part=a.parte, mode=a.fex,
                              epocas=a.epocas, limiar=a.limiar)
    print("\n=== CASCATA ===")
    print(f"camada 2 (MLP) .............. {r['acuracia_camada2'] * 100:6.2f}%")
    print(f"camada 3 (Transformer) ...... {r['acuracia_camada3'] * 100:6.2f}%"
          f"   {r['ms_por_cluster_camada3']:.2f} ms/cluster")
    print(f"cascata ..................... {r['acuracia_cascata'] * 100:6.2f}%"
          f"   escalando {r['fracao_escalada'] * 100:.1f}%")
    rel = r["relatorio"]
    print(f"\n{'classe':<8} {'camada2':>9} {'camada3':>9} {'cascata':>9}")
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
            print("aviso: SVM nao encontrado; seguindo so com a estrutura",
                  file=sys.stderr)
    elif not a.sem_ml:
        modelos = train.load_models(a.modelos, a.fex, a.modelo)
        if a.rede_rodape:
            # Rede de rodape podada (subcomando podar) no lugar da completa.
            import joblib
            rede = joblib.load(a.rede_rodape)
            if rede.get("mode") != a.fex:
                print(f"erro: a rede {a.rede_rodape} usa atributos "
                      f"'{rede.get('mode')}', mas --fex e '{a.fex}'",
                      file=sys.stderr)
                return 2
            modelos["footer"] = rede
            print(f"rede de rodape: {os.path.basename(a.rede_rodape)} "
                  f"({len(rede.get('entradas', []))} entradas)")
        if not any(modelos.values()):
            print("aviso: nenhum modelo encontrado em "
                  f"{a.modelos}; seguindo so com a estrutura", file=sys.stderr)
            modelos = None
    tipos = tuple(t.strip().upper() for t in a.tipos.split(",")) \
        if a.tipos else None
    if tipos:
        invalidos = [t for t in tipos if t not in formats.CLASSES]
        if invalidos:
            print(f"tipos invalidos: {invalidos}\nvalidos: "
                  f"{', '.join(formats.CLASSES)}", file=sys.stderr)
            return 2

    delim = None
    if a.rodape == "sequencial":
        delim = delimitador.padrao(a.modelos, a.cluster)
        if delim is None:
            print("aviso: sem modelos/delimitador.joblib (ou cluster diferente "
                  "de 4096); usando --rodape estrutura", file=sys.stderr)
    c = carver.Carver(a.imagem, a.saida, models=modelos, mode=a.fex,
                      cluster=a.cluster, offset=a.offset,
                      use_ml=not a.sem_ml, min_conf=a.confianca,
                      types=tipos, verbose=a.verbose, veto_ml=a.veto_ml,
                      rodape=a.rodape, svm_bank=banco_svm, delimitador=delim)
    st = c.run()
    selos = delimitador.gravar_selos(c.selos, a.saida)
    if selos:
        print(f"selo de certeza: {selos}")

    if a.remontar:
        print("\n=== remontagem de arquivos fragmentados ===", flush=True)
        r = resgate.remontar_fragmentados(c, verbose=a.verbose)
        print(f"{r['remontados']} remontados de {r['tentados']} candidatos "
              f"({r['bytes'] / 1e6:.1f} MB)")
        for cls, n in sorted(r["por_classe"].items(), key=lambda x: -x[1]):
            print(f"   {cls:<8} {n}")

    if a.resgatar:
        print("\n=== resgate de arquivos sem cabecalho ===", flush=True)
        r = resgate.sem_cabecalho(c, limiar=a.limiar_resgate,
                                  verbose=a.verbose)
        if r.get("erro"):
            print(f"nao foi possivel: {r['erro']}")
        else:
            print(f"{r['resgatados']} resgatados "
                  f"({r['bytes'] / 1e6:.1f} MB) de "
                  f"{r['clusters_examinados']} clusters livres examinados")
            for cls, n in sorted(r["por_classe"].items(), key=lambda x: -x[1]):
                print(f"   {cls:<8} {n}")

    print(f"\n{st['arquivos']} arquivos recuperados em {st['tempo_s']} s")
    print(f"{st['bytes'] / 1e6:.1f} MB, {st['clusters_lidos']} clusters lidos, "
          f"{st['candidatos']} candidatos, {st['descartados']} descartados, "
          f"{st['rejeitados_ml']} vetados pela rede")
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
        print(f"{len(base) + len(cat) + len(criadas)} extensoes no software:")
        print(f"  base ({len(base)}): {' '.join(base)}")
        print(f"  catalogo ({len(cat)}): {' '.join(cat)}")
        if not criadas:
            print("Criadas com nova-extensao: nenhuma. Para criar: coloque "
                  f"exemplos em {extensoes.PASTA_EXEMPLOS}{os.sep}<ext> e rode "
                  "'nova-extensao <ext>'.")
        else:
            print(f"Criadas com nova-extensao ({len(criadas)}):")
        for nome in criadas:
            d = defs[nome]
            t = d.get("autoteste", {})
            print(f"  {nome:<8} .{d['extensao']:<6} inicio "
                  f"{bytes.fromhex(d['assinatura']).hex(' ').upper():<24} "
                  f"fim: {extensoes.descrever(d)}  "
                  f"[{t.get('identicos', '?')}/{t.get('exemplos', '?')} "
                  f"identicos no teste]")
        return 0
    if a.remover:
        try:
            ok = extensoes.remover(a.extensao)
        except ValueError as e:
            print(f"Nao foi possivel: {e}", file=sys.stderr)
            return 2
        print(f"{a.extensao.upper()} removida." if ok else
              f"{a.extensao.upper()} nao e uma extensao criada com "
              "nova-extensao.")
        return 0 if ok else 1
    try:
        r = extensoes.aprender(a.extensao, a.amostras, a.assinatura)
    except ValueError as e:
        print(f"\nNao foi possivel: {e}", file=sys.stderr)
        return 2
    d = r["definicao"]
    rede = r["rede"]
    pct = lambda v: f"{v * 100:.0f}%"
    print("\n" + "=" * 70)
    print(f"EXTENSAO {r['nome']}: {'APROVADA' if r['aprovada'] else 'REPROVADA'}"
          f"  (criterio: >= {pct(extensoes.LIMIAR)})")
    print(f"  inicio     : {bytes.fromhex(d['assinatura']).hex(' ').upper()}")
    print(f"  fim        : {extensoes.descrever(d)}")
    print(f"  recuperacao: {r['identicos']} de {r['testados']} identicos byte a "
          f"byte ({pct(r['identicos'] / max(r['testados'], 1))}), em exemplos "
          f"fora do aprendizado")
    for p, q in (("header", "cabecalho"), ("footer", "rodape")):
        c = r["cxc"][p]
        print(f"  {q:<11}: classe x contra-classe  MLP F1 {pct(c['mlp']['f1'])}"
              f" | SVM F1 {pct(c['svm']['f1'])}")
    print(f"  rede unica : cabecalho F1 {pct(rede['header']['f1'])} | rodape F1 "
          f"{pct(rede['footer']['f1'])} | corpo F1 {pct(rede['body']['f1'])}")
    print(f"  16 classes : cabecalho {pct(rede['header']['acuracia_16_classes'])}"
          f" | rodape {pct(rede['footer']['acuracia_16_classes'])} | corpo "
          f"{pct(rede['body']['acuracia_16_classes'])} (continuam reconhecidas)")
    if r["aprovada"]:
        print(f"\n  {r['nome']} JA FAZ PARTE DO SOFTWARE: carve, interface e "
              f"auditoria a reconhecem sozinhos, com as redes novas.")
    else:
        print("\n  Nao entrou no software. Motivo: " + "; ".join(r["motivos"]))
        print(f"  Dica: use {extensoes.RECOMENDADO} exemplos, como cada classe "
              f"da tese, e rode de novo.")
    print(f"\n  Relatorio de treinamento: {r['relatorio']}")
    print("=" * 70)
    return 0 if r["aprovada"] else 3


def cmd_treinar_catalogo(a):
    from . import catalogo, catalogo_treino
    nomes = [x.strip().upper() for x in a.extensoes.split(",")] \
        if a.extensoes else None
    invalidas = [n for n in (nomes or []) if n not in catalogo.FORMATOS]
    if invalidas:
        print(f"fora do catalogo: {invalidas}\ncatalogo: "
              f"{', '.join(catalogo.NOMES)}", file=sys.stderr)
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
            print("informe --pasta com os arquivos recuperados", file=sys.stderr)
            return 2
        pasta = os.path.normpath(a.pasta)
        saida = a.saida or pasta + "_confirmacao.csv"
        cc.confirmar(pasta, saida)
        print(f"gravado: {saida}")
        return 0
    b = cc.Banco()
    print(f"\nCLASSE x CONTRA-CLASSE: {len(b.classes)} extensoes "
          f"({b.manifesto['criado']}) - F1 em arquivos fora do treino")
    print(f"{'classe':<8}{'MLP cab.':>10}{'MLP rod.':>10}{'SVM cab.':>10}"
          f"{'SVM rod.':>10}")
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
    print(f"\n{'Classe':<10} {'Na imagem':>10} {'Recuperados':>12} "
          f"{'Byte a byte':>12}")
    print("-" * 48)
    for linha in r["linhas"]:
        if linha["esperados"]:
            print(f"{linha['classe']:<10} {linha['esperados']:>10} "
                  f"{linha['exatos']:>12} {linha['taxa']:>11.1f}%")
    print("-" * 48)
    print(f"{'TOTAL':<10} {r['total_esperados']:>10} {r['total_exatos']:>12} "
          f"{r['taxa_total']:>11.1f}%")
    print(f"\n{r['gravados']} arquivos gravados de uma imagem de "
          f"{r['tamanho_imagem_mb']:.1f} MB em {r['tempo_s']} s")
    print(f"{r['espurios']} nao conferem com nenhum original. "
          f"Espaco livre: {r['slack']}.")
    return 0


def cmd_auditar(a):
    print("indexando a base original...", flush=True)
    indice = audit.indexar_base(a.base, os.path.join(a.dados, "rotulos.csv"))
    print(f"   {len(indice)} hashes unicos na base")
    reg = audit.auditar(a.saida, indice, mover=a.mover)
    print()
    print(audit.tabela(reg, a.tempo))
    destino = a.csv or os.path.join(a.saida, "auditoria.csv")
    audit.gravar_csv(reg, destino)
    print(f"\ndetalhamento em {destino}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="dejavu_forensics",
        description=f"Dejavu Forensics 2.0 -- recuperacao de "
                    f"{len(formats.CLASSES)} formatos por machine learning")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("base", help="rotula a base e monta o conjunto de treino")
    b.add_argument("pasta", help="pasta com os arquivos da base autoral")
    b.add_argument("-o", "--saida", default=DADOS)
    b.set_defaults(func=cmd_base)

    t = sub.add_parser("treinar", help="treina as redes de cabecalho, rodape e corpo")
    t.add_argument("--dados", default=DADOS)
    t.add_argument("--modelos", default=MODELOS)
    t.add_argument("--fex", default="ext", choices=["ext", "histo", "raw"],
                   help="modo de extracao de atributos (padrao: ext)")
    t.add_argument("--modelo", default="mlp", choices=["mlp", "svm"],
                   help="mlp = rede neural (padrao); svm = igual ao Dejavu 1.0")
    t.add_argument("--folds", type=int, default=10,
                   help="validacao cruzada; 0 desliga")
    t.add_argument("--partes", nargs="+", default=list(train.PARTS),
                   choices=list(train.PARTS))
    t.set_defaults(func=cmd_treinar)

    k = sub.add_parser("cascata",
                       help="treina a camada 3 (Transformer de bytes) e mede "
                            "o ganho da cascata")
    k.add_argument("--dados", default=DADOS)
    k.add_argument("--modelos", default=MODELOS)
    k.add_argument("--parte", default="header", choices=list(train.PARTS))
    k.add_argument("--fex", default="ext", choices=["ext", "histo", "raw"])
    k.add_argument("--epocas", type=int, default=8)
    k.add_argument("--limiar", type=float, default=0.85,
                   help="confianca da camada 2 abaixo da qual vale acionar "
                        "a camada 3 (padrao 0.85)")
    k.set_defaults(func=cmd_cascata)

    c = sub.add_parser("carve", help="recupera arquivos de uma imagem pericial")
    c.add_argument("imagem")
    c.add_argument("-o", "--saida", required=True)
    c.add_argument("--modelos", default=MODELOS)
    c.add_argument("--fex", default="ext", choices=["ext", "histo", "raw"])
    c.add_argument("--modelo", default="mlp", choices=["mlp", "svm"])
    c.add_argument("-t", "--tipos", help="lista separada por virgula, ex: DOC,XLS,JPEG")
    c.add_argument("--cluster", type=int, default=carver.CLUSTER)
    c.add_argument("--offset", type=int, default=0,
                   help="deslocamento da particao dentro da imagem, em bytes")
    c.add_argument("--confianca", type=float, default=0.0,
                   help="confianca minima da rede para aceitar a decisao")
    c.add_argument("--sem-ml", action="store_true",
                   help="so estrutura e numero magico, sem rede neural")
    c.add_argument("--rodape", default="estrutura",
                   choices=["estrutura", "sequencial", "ml", "nenhum",
                            "evidencia"],
                   help="como fechar ACCDB, SQL e EML: estrutura (padrao), "
                        "sequencial (segmentacao da sequencia inteira, com "
                        "selo de certeza), "
                        "ml (rede a cada cluster, como o Dejavu 1.0), "
                        "evidencia (ponto de mudanca da sequencia inteira) "
                        "ou nenhum (equivale ao -nofooter)")
    c.add_argument("--remontar", action="store_true",
                   help="tenta remontar arquivos fragmentados usando os "
                        "arquivos vizinhos ja recuperados como pista")
    c.add_argument("--resgatar", action="store_true",
                   help="procura arquivos sem cabecalho nos clusters livres, "
                        "pela rede de corpo")
    c.add_argument("--limiar-resgate", type=float, default=0.60,
                   help="confianca minima da rede no resgate (padrao 0.60)")
    c.add_argument("--veto-ml", action="store_true",
                   help="deixa a rede vetar assinatura ja casada, como faz o "
                        "Dejavu 1.0 (desligado por padrao; ver README)")
    c.add_argument("--rede-rodape",
                   help="arquivo .joblib de uma rede de rodape podada "
                        "(gerada por 'podar --salvar'); use com --rodape ml")
    c.add_argument("-vv", "--verbose", action="store_true")
    c.set_defaults(func=cmd_carve)

    po = sub.add_parser("podar",
                        help="poda das entradas da rede de rodape guiada "
                             "pelo orcamento de erro")
    po.add_argument("--dados", default=DADOS)
    po.add_argument("--modelos", default=MODELOS,
                    help="com --salvar, as redes podadas vao para "
                         "<modelos>/poda")
    po.add_argument("--base",
                    help="pasta da base original: mede a recuperacao "
                         "arquivo por arquivo, cluster a cluster")
    po.add_argument("--fex", default="ext", choices=["ext", "histo"])
    po.add_argument("--folds", type=int, default=5)
    po.add_argument("--k", default=",".join(map(str, (4, 8, 16, 32, 64, 128))),
                    help="numeros de entradas testados (padrao "
                         "4,8,16,32,64,128)")
    po.add_argument("--rapido", action="store_true",
                    help="300 arquivos por classe, 3 folds, k=8,32")
    po.add_argument("--salvar", action="store_true",
                    help="treina e grava as redes podadas finais")
    po.add_argument("-o", "--saida", default=os.path.join(RAIZ,
                                                          "resultados_poda"))
    po.add_argument("--so-relatorio", action="store_true",
                    help="refaz o relatorio e os graficos a partir do JSON")
    po.set_defaults(func=cmd_podar)

    nx = sub.add_parser("nova-extensao",
                        help="acrescenta uma extensao aprendendo com exemplos "
                             "(pasta extensoes_novas/<ext>)")
    nx.add_argument("extensao", nargs="?", help="ex.: psd")
    nx.add_argument("--amostras",
                    help="pasta com os exemplos (padrao: extensoes_novas/<ext>)")
    nx.add_argument("--assinatura",
                    help="bytes do inicio em hex, se os exemplos nao tiverem "
                         "inicio em comum (ex.: '25 50 44 46')")
    nx.add_argument("--listar", action="store_true",
                    help="mostra as extensoes ja acrescentadas")
    nx.add_argument("--remover", action="store_true",
                    help="tira a extensao informada")
    nx.set_defaults(func=cmd_nova_extensao)

    tc = sub.add_parser("treinar-catalogo",
                        help="treina JUNTAS as extensoes do catalogo que tem "
                             "exemplos em extensoes_novas/<ext>; entram as "
                             "que passarem de 80%%")
    tc.add_argument("--extensoes",
                    help="lista separada por virgula (padrao: todo o catalogo)")
    tc.set_defaults(func=cmd_treinar_catalogo)

    cx = sub.add_parser("classe-contraclasse",
                        help="SVM e MLP de cada extensao contra a contra-classe")
    cx.add_argument("acao", choices=["listar", "treinar", "matriz", "confirmar"],
                    help="listar os F1; treinar todas; matriz par a par "
                         "(JPEG x PNG...); confirmar arquivos recuperados")
    cx.add_argument("--pasta", help="pasta com arquivos recuperados (confirmar)")
    cx.add_argument("--saida", help="arquivo de saida (confirmar, matriz)")
    cx.set_defaults(func=cmd_cxc)

    t2 = sub.add_parser("autoteste",
                        help="mede a ferramenta contra uma resposta conhecida")
    t2.add_argument("base", help="pasta com a base de arquivos")
    t2.add_argument("--por-classe", type=int, default=5)
    t2.add_argument("--slack", default="aleatorio",
                    choices=["aleatorio", "zero"],
                    help="conteudo do espaco livre (padrao: aleatorio, "
                         "como o wipe deixa)")
    t2.add_argument("--modelos", default=MODELOS)
    t2.add_argument("--fex", default="ext", choices=["ext", "histo", "raw"])
    t2.add_argument("--modelo", default="mlp", choices=["mlp", "svm"])
    t2.set_defaults(func=cmd_autoteste)

    a = sub.add_parser("auditar", help="confere a saida contra a base original")
    a.add_argument("saida")
    a.add_argument("--base", required=True, help="pasta da base autoral")
    a.add_argument("--dados", default=DADOS)
    a.add_argument("--csv")
    a.add_argument("--tempo", type=float, help="tempo do carving, em segundos")
    a.add_argument("--mover", action="store_true",
                   help="move duplicados e falso-positivos para subpastas")
    a.set_defaults(func=cmd_auditar)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

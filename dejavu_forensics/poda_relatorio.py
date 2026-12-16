"""
Relatorio e graficos do experimento de poda (poda.py).

Le resultados_poda.json e grava, na mesma pasta:
  RELATORIO_PODA.txt                    tabelas e numeros do experimento
  figura1_acuracia_x_recuperacao.svg    os dois criterios lado a lado
  figura2_previsto_x_medido.svg         teste do orcamento de erro
  figura3_alcance.svg                   alcance de delimitacao por classe

Os graficos sao SVG escrito a mao: nao exigem matplotlib no Kali.
"""

from __future__ import annotations

import json
import math
import os
from html import escape

from . import formats

ORDEM = ("orcamento", "acuracia", "aleatorio")
ROTULO = {"orcamento": "poda pelo orcamento (proposta)",
          "acuracia": "poda pela acuracia (literatura)",
          "aleatorio": "poda aleatoria (linha de base)"}
COR = {"orcamento": "c1", "acuracia": "c2", "aleatorio": "c3"}

# Cores do modo claro gravadas como atributo em cada elemento: assim o SVG
# sai certo em qualquer leitor (LaTeX, Word, MuPDF), mesmo sem CSS. O CSS so
# troca as cores no modo escuro do navegador.
CLARO = {
    "s": {"fill": "#fcfcfb"}, "t1": {"fill": "#0b0b0b"},
    "t2": {"fill": "#52514e"}, "tm": {"fill": "#898781"},
    "g": {"stroke": "#e1e0d9", "stroke-width": "1"},
    "ax": {"stroke": "#c3c2b7", "stroke-width": "1"},
    "c1": {"stroke": "#2a78d6", "fill": "#2a78d6"},
    "c2": {"stroke": "#eb6834", "fill": "#eb6834"},
    "c3": {"stroke": "#1baf7a", "fill": "#1baf7a"},
    "ring": {"stroke": "#fcfcfb", "stroke-width": "2"},
    "ln": {"fill": "none", "stroke-width": "2", "stroke-linejoin": "round",
           "stroke-linecap": "round"},
    "oco": {"fill": "#fcfcfb", "stroke-width": "2"},   # marca vazada
}
ESTILO = """<style>@media (prefers-color-scheme:dark){
.s{fill:#1a1a19}.t1{fill:#f0efec}.t2{fill:#c3c2b7}.g{stroke:#2c2c2a}
.ax{stroke:#383835}.c1{stroke:#3987e5;fill:#3987e5}
.c2{stroke:#d95926;fill:#d95926}.c3{stroke:#199e70;fill:#199e70}
.ln{fill:none}.ring{stroke:#1a1a19}.oco{fill:#1a1a19}}</style>"""


def _com_cores(svg: str) -> str:
    """Acrescenta as cores do modo claro como atributos (ver CLARO)."""
    import re

    def troca(m):
        attrs = {}
        for c in m.group(1).split():
            attrs.update(CLARO.get(c, {}))
        extra = "".join(f' {k}="{v}"' for k, v in attrs.items())
        return f'class="{m.group(1)}"{extra}'
    return re.sub(r'class="([^"]+)"', troca, svg)


# ---------------------------------------------------------------- dados ----
def _rec(item: dict, medida: bool):
    """Recuperacao por arquivo: medida (base varrida) ou prevista."""
    if medida and item.get("recuperacao_medida") is not None:
        return item["recuperacao_medida"]
    return item.get("recuperacao_prevista")


def _curvas(res: dict, D: int, medida: bool):
    """{criterio: [(k, acuracia, recuperacao)]}, com a rede completa no fim."""
    comp = res["completa"][str(D)]
    out = {}
    for cr in ORDEM:
        if cr not in res:
            continue
        pts = [(int(k), v["acuracia_cluster"], _rec(v, medida))
               for k, v in res[cr].items()]
        pts.sort()
        pts.append((D, comp["acuracia_cluster"], _rec(comp, medida)))
        out[cr] = pts
    return out


def _k_que_mantem(curva, ref, tol=0.01):
    """Menor k cuja recuperacao fica a no maximo `tol` da rede completa."""
    for k, _, r in curva:
        if r is not None and r >= ref - tol:
            return k
    return None


def _pct(v, casas=1):
    return "   -  " if v is None else f"{v * 100:6.{casas}f}%"


def _alcance(d, f):
    """d*(1-f)^(N-2) >= 1/2 -> N <= 2 + ln(1/(2d))/ln(1-f). Igual a
    poda.alcance, repetida aqui para o relatorio ler JSON de qualquer versao."""
    if d is None or d < 0.5:
        return 0.0
    if f is None or f <= 0:
        return None
    if f >= 1:
        return 2.0
    return 2.0 + math.log(0.5 / d) / math.log1p(-f)


def _mv(v):
    if v is None:
        return "  sem limite"
    if v < 2:
        return "     d < 50%"
    return f"{v:12,.0f}".replace(",", ".")


# -------------------------------------------------------------- graficos ---
def _svg(w, h, corpo, titulo, sub):
    return _com_cores(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" role="img" aria-label="{escape(titulo)}" '
            f'font-family="system-ui, -apple-system, Segoe UI, Arial, '
            f'sans-serif">'
            f'{ESTILO}<rect class="s" width="{w}" height="{h}"/>'
            f'<text class="t1" x="24" y="32" font-size="18" font-weight="600">'
            f'{escape(titulo)}</text>'
            f'<text class="t2" x="24" y="54" font-size="13">{escape(sub)}</text>'
            f'{corpo}</svg>')


def _legenda(x, y, itens, linha=True):
    out, cx = [], x
    for nome, css in itens:
        if linha:
            out.append(f'<line class="{css} ln" x1="{cx}" y1="{y}" '
                       f'x2="{cx + 18}" y2="{y}"/>')
        out.append(f'<circle class="{css} ring" cx="{cx + 9}" cy="{y}" r="4"/>'
                   f'<text class="t2" x="{cx + 26}" y="{y + 4}" font-size="12">'
                   f'{escape(nome)}</text>')
        cx += 34 + len(nome) * 6.4
    return "".join(out)


def _painel_k(x0, y0, w, h, curvas, idx, titulo, ks):
    """Linhas por criterio; eixo x = numero de entradas (escala log2)."""
    lo, hi = math.log2(min(ks)), math.log2(max(ks))

    def X(k):
        return x0 + (math.log2(k) - lo) / (hi - lo) * w

    def Y(v):
        return y0 + h - v * h

    out = [f'<text class="t1" x="{x0}" y="{y0 - 14}" font-size="14" '
           f'font-weight="600">{escape(titulo)}</text>']
    for v in (0, .25, .5, .75, 1):
        out.append(f'<line class="g" x1="{x0}" x2="{x0 + w}" y1="{Y(v):.1f}" '
                   f'y2="{Y(v):.1f}"/><text class="tm" x="{x0 - 8}" '
                   f'y="{Y(v) + 4:.1f}" font-size="11" text-anchor="end">'
                   f'{int(v * 100)}%</text>')
    out.append(f'<line class="ax" x1="{x0}" x2="{x0 + w}" y1="{Y(0)}" '
               f'y2="{Y(0)}"/>')
    for k in ks:
        out.append(f'<text class="tm" x="{X(k):.1f}" y="{y0 + h + 18}" '
                   f'font-size="11" text-anchor="middle">{k}</text>')
    out.append(f'<text class="t2" x="{x0 + w / 2}" y="{y0 + h + 38}" '
               f'font-size="12" text-anchor="middle">entradas mantidas '
               f'(neuronios de entrada)</text>')
    for cr in reversed(ORDEM):              # a proposta fica por cima
        if cr not in curvas:
            continue
        pts = [(c[0], c[1 + idx]) for c in curvas[cr]
               if c[1 + idx] is not None]
        if not pts:
            continue
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(k):.1f},{Y(v):.1f}"
                     for i, (k, v) in enumerate(pts))
        out.append(f'<path class="{COR[cr]} ln" d="{d}"/>')
        for k, v in pts:
            out.append(f'<circle class="{COR[cr]} ring" cx="{X(k):.1f}" '
                       f'cy="{Y(v):.1f}" r="4"><title>{escape(ROTULO[cr])}, '
                       f'k={k}: {v * 100:.1f}%</title></circle>')
    return "".join(out)


def figura1(curvas, D, medida):
    ks = sorted({p[0] for c in curvas.values() for p in c})
    rec = "medida arquivo por arquivo" if medida else "prevista pelo orcamento"
    corpo = (_legenda(24, 84, [(ROTULO[c], COR[c]) for c in ORDEM
                               if c in curvas])
             + _painel_k(80, 140, 380, 260, curvas, 0,
                         "Acuracia por cluster", ks)
             + _painel_k(560, 140, 380, 260, curvas, 1,
                         f"Recuperacao por arquivo ({rec})", ks))
    return _svg(980, 470, corpo,
                "Mesma poda, duas metricas",
                f"Rede de rodape podada e retreinada; validacao cruzada por "
                f"arquivo. Com todas as {D} entradas, os tres criterios "
                f"coincidem.")


def figura2(res):
    pts = []
    for cr, por_k in res.items():
        for k, v in por_k.items():
            for cls, it in v["por_classe"].items():
                p, m = it.get("recuperacao_prevista_todos"), \
                    it.get("recuperacao_medida")
                if p is not None and m is not None and it["arquivos"] >= 20:
                    pts.append((p, m, cls, cr, k))
    if not pts:
        return None
    x0, y0, s = 90, 90, 420

    def P(v):
        return v * s

    out = []
    for v in (0, .25, .5, .75, 1):
        out.append(f'<line class="g" x1="{x0}" x2="{x0 + s}" '
                   f'y1="{y0 + s - P(v):.1f}" y2="{y0 + s - P(v):.1f}"/>'
                   f'<line class="g" y1="{y0}" y2="{y0 + s}" '
                   f'x1="{x0 + P(v):.1f}" x2="{x0 + P(v):.1f}"/>'
                   f'<text class="tm" x="{x0 - 8}" y="{y0 + s - P(v) + 4:.1f}" '
                   f'font-size="11" text-anchor="end">{int(v * 100)}%</text>'
                   f'<text class="tm" x="{x0 + P(v):.1f}" y="{y0 + s + 18}" '
                   f'font-size="11" text-anchor="middle">{int(v * 100)}%</text>')
    out.append(f'<line class="ax" x1="{x0}" y1="{y0 + s}" x2="{x0 + s}" '
               f'y2="{y0}"/>')
    out.append(f'<text class="tm" x="{x0 + s - 6}" y="{y0 + 16}" '
               f'font-size="11" text-anchor="end">previsto = medido</text>')
    for p, m, cls, cr, k in pts:
        out.append(f'<circle class="c1 ring" cx="{x0 + P(p):.1f}" '
                   f'cy="{y0 + s - P(m):.1f}" r="4"><title>{cls}, {cr} k={k}: '
                   f'previsto {p * 100:.1f}%, medido {m * 100:.1f}%</title>'
                   f'</circle>')
    out.append(f'<text class="t2" x="{x0 + s / 2}" y="{y0 + s + 40}" '
               f'font-size="12" text-anchor="middle">recuperacao prevista: '
               f'd x (1 - f)^(N-2)</text>'
               f'<text class="t2" transform="translate({x0 - 52},'
               f'{y0 + s / 2}) rotate(-90)" font-size="12" '
               f'text-anchor="middle">recuperacao medida (varredura)</text>')
    return _svg(560, 580, "".join(out), "O orcamento de erro preve a recuperacao",
                f"Cada ponto: uma classe numa configuracao de poda "
                f"({len(pts)} pontos, classes com 20+ arquivos).")


def figura3(res, D, n_por_classe, k_sel):
    comp = res["completa"][str(D)]["por_classe"]
    pod = res["orcamento"][str(k_sel)]["por_classe"] if k_sel else None
    campo = "f_todos_clusters" if "f_todos_clusters" in \
        next(iter(comp.values())) else "f"
    classes = sorted([c for c in formats.CLASSES if c in comp],
                     key=lambda c: n_por_classe.get(c, {}).get("mediana", 0))
    x0, y0, w, lin = 110, 110, 560, 26
    lo, hi = 0, 5                          # 10^0 .. 10^5 clusters

    def X(v):
        if v is None:
            return x0 + w
        v = max(v, 1.0)
        return x0 + (min(math.log10(v), hi) - lo) / (hi - lo) * w

    out = []
    for e in range(lo, hi + 1):
        xv = x0 + (e - lo) / (hi - lo) * w
        out.append(f'<line class="g" x1="{xv:.1f}" x2="{xv:.1f}" y1="{y0 - 6}" '
                   f'y2="{y0 + lin * len(classes)}"/><text class="tm" '
                   f'x="{xv:.1f}" y="{y0 + lin * len(classes) + 18}" '
                   f'font-size="11" text-anchor="middle">'
                   f'{10 ** e:,}</text>'.replace(",", "."))
    for i, cls in enumerate(classes):
        y = y0 + i * lin + lin / 2
        med = n_por_classe.get(cls, {}).get("mediana", 0)
        a_comp = _alcance(comp[cls]["d"], comp[cls].get(campo))
        out.append(f'<text class="t1" x="{x0 - 12}" y="{y + 4}" font-size="12" '
                   f'text-anchor="end">{cls}</text>')
        marcas = [(med, "c3", f"mediana dos arquivos: {med} clusters")]
        marcas.append((a_comp, "c2", f"alcance da rede completa: "
                                     f"{_mv(a_comp).strip()} clusters"))
        if pod:
            a_pod = _alcance(pod[cls]["d"], pod[cls].get(campo))
            marcas.append((a_pod, "c1", f"alcance da podada k={k_sel}: "
                                        f"{_mv(a_pod).strip()} clusters"))
        xs = [X(v) for v, _, _ in marcas]
        out.append(f'<line class="ax" x1="{min(xs):.1f}" x2="{max(xs):.1f}" '
                   f'y1="{y}" y2="{y}"/>')
        for v, css, txt in marcas:
            # Vazado: a rede nao reconhece nem metade dos fins (alcance 0) --
            # o ponto fica na borda esquerda, mas nao significa "1 cluster".
            vazado = v is not None and v < 1 and css != "c3"
            classe = f"{css} oco" if vazado else f"{css} ring"
            extra = ""
            out.append(f'<circle class="{classe}" cx="{X(v):.1f}" cy="{y}" '
                       f'r="5"{extra}><title>{cls}: {escape(txt)}</title>'
                       f'</circle>')
    itens = [("mediana do tamanho dos arquivos", "c3"),
             ("alcance da rede completa", "c2")]
    if pod:
        itens.append((f"alcance da podada (orcamento, k={k_sel})", "c1"))
    out.append(_legenda(24, 84, itens, linha=False))
    yb = y0 + lin * len(classes)
    out.append(f'<text class="t2" x="{x0 + w / 2}" y="{yb + 40}" '
               f'font-size="12" text-anchor="middle">clusters de 4 KB '
               f'(escala log)</text>'
               f'<text class="tm" x="24" y="{yb + 64}" font-size="11">'
               f'Circulo vazado: a rede reconhece menos da metade dos fins '
               f'(alcance zero). Ponto na borda direita: nenhum falso fim '
               f'medido (sem limite).</text>')
    h = yb + 80
    return _svg(720, h, "".join(out), "Ate que tamanho a rede delimita o arquivo",
                "Alcance = maior arquivo delimitado em ao menos metade das "
                "vezes. Alcance abaixo da mediana: a maioria falha.")


# --------------------------------------------------------------- texto -----
def gerar(caminho_json: str, saida: str) -> str:
    with open(caminho_json, encoding="utf-8") as fh:
        J = json.load(fh)
    cfg = J["configuracao"]
    res = J["resultados"]
    D = cfg["entradas"]
    medida = bool(cfg.get("base_varrida"))
    curvas = _curvas(res, D, medida)
    comp = res["completa"][str(D)]
    ref = _rec(comp, medida)

    L = []
    w = L.append
    w("=" * 78)
    w("  PODA DOS NEURONIOS DE ENTRADA GUIADA PELO ORCAMENTO DE ERRO")
    w("  Dejavu Forensics 2.0 -- rede de rodape (MLP 256-128, atributos "
      f"{cfg['atributos']})")
    w("=" * 78)
    w(f"Arquivos: {cfg['arquivos']}   folds (por arquivo): {cfg['folds']}   "
      f"entradas: {D}   limiar: {cfg['limiar']}")
    w(f"Recuperacao por arquivo: "
      f"{'MEDIDA varrendo cada arquivo cluster a cluster' if medida else 'PREVISTA pelo orcamento (sem --base)'}")
    w(f"Executado em {J.get('data', '?')}, {J.get('tempo_s', 0) / 60:.0f} min.")
    w("")
    w("Sucesso de um arquivo de N clusters = d * (1 - f)^(N-2)")
    w("  d = rede reconhece o ultimo cluster   f = rede ve fim num cluster do meio")
    w("")
    w("-" * 78)
    w("1. ACURACIA x RECUPERACAO, POR NUMERO DE ENTRADAS")
    w("-" * 78)
    w(f"{'criterio':<11}{'k':>5}{'acuracia':>11}{'recup.prev.':>13}"
      f"{'recup.medida':>14}")
    for cr in ORDEM:
        if cr not in res:
            continue
        for k in sorted(res[cr], key=int):
            v = res[cr][k]
            w(f"{cr:<11}{k:>5}{_pct(v['acuracia_cluster']):>11}"
              f"{_pct(v['recuperacao_prevista']):>13}"
              f"{_pct(v.get('recuperacao_medida')):>14}")
    w(f"{'completa':<11}{D:>5}{_pct(comp['acuracia_cluster']):>11}"
      f"{_pct(comp['recuperacao_prevista']):>13}"
      f"{_pct(comp.get('recuperacao_medida')):>14}")
    w("")
    w("Menor k que mantem a recuperacao da rede completa (tolerancia 1 p.p.):")
    k_sel = None
    for cr in ORDEM:
        if cr in curvas:
            k = _k_que_mantem(curvas[cr], ref)
            if cr == "orcamento":
                k_sel = k if k and k < D else None
            w(f"   {ROTULO[cr]:<36} k = {k if k else '-'}"
              + (f"   ({k / D * 100:.0f}% das entradas)" if k else ""))

    # mesmo k: quem recupera mais
    w("")
    w("No mesmo k, diferenca de recuperacao (orcamento - acuracia):")
    if "orcamento" in res and "acuracia" in res:
        for k in sorted(res["orcamento"], key=int):
            a = _rec(res["orcamento"][k], medida)
            b = _rec(res["acuracia"].get(k, {}), medida) \
                if k in res["acuracia"] else None
            acc_a = res["orcamento"][k]["acuracia_cluster"]
            acc_b = res["acuracia"][k]["acuracia_cluster"]
            if a is not None and b is not None:
                w(f"   k={k:>4}: recuperacao {(a - b) * 100:+6.1f} p.p.   "
                  f"acuracia {(acc_a - acc_b) * 100:+6.1f} p.p.")

    if medida:
        w("")
        w("-" * 78)
        w("2. O ORCAMENTO PREVE A RECUPERACAO? (previsto x medido)")
        w("-" * 78)
        pares = []
        for cr, por_k in res.items():
            for k, v in por_k.items():
                for cls, it in v["por_classe"].items():
                    p, m = it.get("recuperacao_prevista_todos"), \
                        it.get("recuperacao_medida")
                    if p is not None and m is not None and it["arquivos"] >= 20:
                        pares.append((p, m))
        if pares:
            n = len(pares)
            mae = sum(abs(p - m) for p, m in pares) / n
            mp = sum(p for p, _ in pares) / n
            mm = sum(m for _, m in pares) / n
            cov = sum((p - mp) * (m - mm) for p, m in pares)
            vp = sum((p - mp) ** 2 for p, _ in pares)
            vm = sum((m - mm) ** 2 for _, m in pares)
            r = cov / math.sqrt(vp * vm) if vp and vm else float("nan")
            vies = mm - mp
            w(f"{n} pares (classe x configuracao, classes com 20+ arquivos)")
            w(f"   correlacao de Pearson ........ r = {r:.3f}")
            w(f"   erro absoluto medio .......... {mae * 100:.1f} p.p.")
            w(f"   medido - previsto (media) .... {vies * 100:+.1f} p.p.")
            w("   (f medido em TODOS os clusters do meio; d nos rodapes de teste)")

    w("")
    w("-" * 78)
    w("3. POR CLASSE: REDE COMPLETA x REDE PODADA PELO ORCAMENTO"
      + (f" (k={k_sel})" if k_sel else ""))
    w("-" * 78)
    pod = res["orcamento"][str(k_sel)]["por_classe"] if k_sel else None
    campo_f = "f_todos_clusters" if medida else "f"
    w(f"{'classe':<7}{'N med.':>7}{'d':>8}{'f':>9}{'recup.':>9}"
      f"{'alcance':>12}" + (f"{'f pod.':>9}{'recup.pod.':>11}"
                            f"{'alc. pod.':>12}" if pod else ""))
    npc = J.get("clusters_por_arquivo", {})
    # So as classes que estavam no experimento (extensoes novas ficam fora).
    classes_exp = [c for c in formats.CLASSES if c in comp["por_classe"]]
    for cls in classes_exp:
        it = comp["por_classe"][cls]
        linha = (f"{cls:<7}{npc.get(cls, {}).get('mediana', 0):>7}"
                 f"{_pct(it['d']):>8}{_pct(it[campo_f], 2):>9}"
                 f"{_pct(_rec(it, medida)):>9}"
                 f"{_mv(_alcance(it['d'], it[campo_f])):>12}")
        if pod:
            ip = pod[cls]
            linha += (f"{_pct(ip[campo_f], 2):>9}{_pct(_rec(ip, medida)):>11}"
                      f"{_mv(_alcance(ip['d'], ip[campo_f])):>12}")
        w(linha)
    w("N med. = mediana de clusters por arquivo   d = fim reconhecido   "
      "f = falso fim por cluster")
    w("alcance = maior arquivo (clusters) delimitado em ao menos metade das "
      "vezes: d(1-f)^(N-2) >= 1/2")

    w("")
    w("-" * 78)
    w("4. O QUE SOBREVIVE A PODA (ordem de consenso entre os folds)")
    w("-" * 78)
    cons = J.get("ordem_consenso", {})
    for cr in ("orcamento", "acuracia"):
        if cr in cons:
            w(f"{ROTULO[cr]}:")
            top = cons[cr][:16]
            for i in range(0, 16, 4):
                w("   " + "  ".join(f"{j + 1:>2}. {n:<14}"
                                    for j, n in enumerate(top[i:i + 4], i)))
    if "orcamento" in cons and "acuracia" in cons:
        for k in (8, 16, 32):
            a, b = set(cons["orcamento"][:k]), set(cons["acuracia"][:k])
            w(f"   entradas em comum entre os dois criterios no top {k}: "
              f"{len(a & b)} de {k}")

    w("")
    w("-" * 78)
    w("5. LEI DA PODA: MENOR k CUJO ALCANCE COBRE ARQUIVOS DE N CLUSTERS")
    w("-" * 78)
    w("(criterio orcamento; '-' = nenhum k testado, nem a rede completa, "
      "chega la)")
    Ns = (2, 5, 10, 50, 100, 300, 1000)
    w(f"{'classe':<7}" + "".join(f"{'N=' + str(n):>8}" for n in Ns))
    if "orcamento" in res:
        ks = sorted(int(k) for k in res["orcamento"]) + [D]
        for cls in classes_exp:
            cel = []
            for n in Ns:
                kmin = None
                for k in ks:
                    it = (res["orcamento"][str(k)] if k != D else comp
                          )["por_classe"][cls]
                    mv = _alcance(it["d"], it[campo_f])
                    if mv is None or mv >= n:
                        kmin = k
                        break
                cel.append(f"{kmin if kmin else '-':>8}")
            w(f"{cls:<7}" + "".join(cel))

    texto = "\n".join(L)
    with open(os.path.join(saida, "RELATORIO_PODA.txt"), "w",
              encoding="utf-8") as fh:
        fh.write(texto + "\n")

    figs = {"figura1_acuracia_x_recuperacao.svg": figura1(curvas, D, medida),
            "figura3_alcance.svg": figura3(res, D, npc, k_sel)}
    if medida:
        figs["figura2_previsto_x_medido.svg"] = figura2(res)
    for nome, svg in figs.items():
        if svg:
            with open(os.path.join(saida, nome), "w", encoding="utf-8") as fh:
                fh.write(svg)
    return texto + "\n\nGraficos: " + ", ".join(sorted(figs)) + f"\nem {saida}"

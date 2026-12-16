"""
Figura 50 x 50: com que frequencia duas extensoes sao confundidas.

    python -m dejavu_forensics classe-contraclasse matriz --saida m.npz
    python ferramentas/figura_classe_x_classe.py m.npz figura.png

Cada celula e o ERRO (100 - acuracia balanceada) do classificador treinado so
com aquelas duas extensoes, em arquivos fora do treino. Claro = separa sempre.
Grava tambem figura.csv com os numeros (a "vista de tabela").
"""
import csv
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                # noqa: E402
import numpy as np                                             # noqa: E402
from matplotlib.colors import LinearSegmentedColormap          # noqa: E402

RAMPA = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd",
         "#1757ac", "#0e3d7e"]
TINTA, TINTA2 = "#1f2328", "#5b6470"
ORDEM = ("JPEG PNG TIFF GIF BMP WEBP HEIC  MP4 MOV M4A AVI MKV WEBM MP3 WAV  "
         "DOC XLS PPT PUB MSG  ODT ODS ODP EPUB APK JAR ZIP  GZ XZ 7Z RAR ISO  "
         "PDF PS ONE ACCDB SQLITE EXE LNK PCAP PCAPNG JEX  "
         "SQL EML HTML KML XML RTF VCF ICS").split()


def main(npz, saida):
    z = np.load(npz)
    nomes = [str(n) for n in z["nomes"]]
    ordem = [n for n in ORDEM if n in nomes] + [n for n in nomes if n not in ORDEM]
    ix = [nomes.index(n) for n in ordem]
    cm = LinearSegmentedColormap.from_list("azul", RAMPA)
    cm.set_bad("#efefef")
    fig, eixos = plt.subplots(2, 2, figsize=(17, 17.6), constrained_layout=True)
    pares = []
    for lin, (pos, np_) in enumerate((("header", "cabeçalho"), ("footer", "rodapé"))):
        for col, (q, nq) in enumerate((("mlp", "MLP"), ("svm", "SVM"))):
            M = 100 * (1 - z[f"{q}_{pos}"][np.ix_(ix, ix)])
            ax = eixos[lin, col]
            im = ax.imshow(np.clip(M, 0, 40), cmap=cm, vmin=0, vmax=40)
            ax.set_xticks(range(len(ordem)), ordem, rotation=90, fontsize=6.2,
                          color=TINTA2)
            ax.set_yticks(range(len(ordem)), ordem, fontsize=6.2, color=TINTA2)
            ax.tick_params(length=0)
            ax.set_xticks(np.arange(-.5, len(ordem)), minor=True)
            ax.set_yticks(np.arange(-.5, len(ordem)), minor=True)
            ax.grid(which="minor", color="white", linewidth=.7)
            ax.tick_params(which="minor", length=0)
            for s in ax.spines.values():
                s.set_visible(False)
            m = np.nanmean(100 - M)
            ax.set_title(f"{nq}, {np_}: acerto médio "
                         f"{m:.1f}%".replace(".", ","), fontsize=12,
                         color=TINTA, loc="left")
            i, j = np.unravel_index(np.nanargmax(M), M.shape)
            ax.annotate(f"{ordem[i]} × {ordem[j]}: {M[i, j]:.0f}%", (j, i),
                        xytext=(j + (4 if j < 30 else -16), i - 3), fontsize=8,
                        color=TINTA, arrowprops=dict(arrowstyle="-", color=TINTA2,
                                                     lw=.8))
            for a in range(len(ordem)):
                for b in range(a + 1, len(ordem)):
                    pares.append([np_, nq, ordem[a], ordem[b],
                                  round(100 - M[a, b], 2)])
    cb = fig.colorbar(im, ax=eixos, shrink=.35, aspect=30, pad=.01,
                      extend="max")
    cb.set_label("erro ao separar o par (%)", color=TINTA, fontsize=10)
    cb.outline.set_visible(False)
    fig.suptitle("Classe × classe: erro ao separar cada par de extensões "
                 "(arquivos fora do treino)", fontsize=15, color=TINTA, x=.01,
                 ha="left")
    fig.savefig(saida, dpi=170, facecolor="white")
    with open(saida.rsplit(".", 1)[0] + ".csv", "w", newline="",
              encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["posicao", "modelo", "classe_a", "classe_b", "acuracia_%"])
        w.writerows(sorted(pares, key=lambda x: x[4]))
    print("gravado", saida, "e o .csv;", "piores pares:",
          sorted(pares, key=lambda x: x[4])[:8])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

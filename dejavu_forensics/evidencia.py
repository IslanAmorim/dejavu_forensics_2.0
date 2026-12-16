"""
Motor de evidencia acumulada -- a camada de decisao do DF2.

## O problema medido

A rede de rodape acerta 96,52% em validacao cruzada 10-fold e, mesmo
assim, derrubou a recuperacao de ACCDB de 95,60% para 0,30% quando usada
para delimitar arquivos. Nao ha contradicao: a pergunta "este cluster e o
ultimo do arquivo?" e feita em CADA cluster, e um ACCDB tem cerca de 300.

Com erro `e` por cluster e independencia, a chance de atravessar N
clusters sem um unico falso positivo e (1-e)^N:

    N = 300, e = 3,5%   ->   (0,965)^300 = 0,002%

Ou seja: um classificador excelente por amostra e inutil como delimitador,
e nenhum ajuste de limiar conserta isso -- e aritmetica, nao calibracao.

## O orcamento de erro

Invertendo: para que no maximo uma fracao `alvo` dos arquivos de N
clusters saia errada, o erro por cluster precisa ser

    e_max = 1 - (1 - alvo)^(1/N)

Para N=300 e alvo=1%, e_max = 0,0034%. Tres ordens de grandeza abaixo do
que a rede entrega. Essa conta e o argumento central da tese: ela diz, de
antemao, que classificar por cluster nunca vai delimitar arquivo.

## A saida

Parar de decidir por cluster. A sequencia inteira de probabilidades e
avaliada de uma vez, e o fim do arquivo passa a ser o **ponto de mudanca**
que melhor explica a sequencia toda -- uma decisao por arquivo, nao N.
Um cluster mal classificado no meio deixa de ser fatal: ele e apenas um
termo numa soma de centenas.
"""

from __future__ import annotations

import numpy as np

from . import features, formats

EPS = 1e-9


def orcamento_de_erro(n_clusters: int, alvo: float = 0.01) -> float:
    """Erro maximo por cluster para errar no maximo `alvo` dos arquivos.

    >>> round(orcamento_de_erro(300) * 100, 4)
    0.0034
    """
    if n_clusters <= 0:
        return 1.0
    return 1.0 - (1.0 - alvo) ** (1.0 / n_clusters)


def probabilidade_por_cluster(modelo: dict, clusters, mode: str) -> np.ndarray:
    """Matriz (n_clusters, n_classes) de probabilidades da rede."""
    est = modelo["estimator"]
    X = features.matrix(clusters, mode)
    if hasattr(est, "predict_proba"):
        return est.predict_proba(X)
    pred = est.predict(X)
    P = np.zeros((len(pred), len(est.classes_)))
    for i, p in enumerate(pred):
        P[i, int(np.where(est.classes_ == p)[0][0])] = 1.0
    return P


def coluna_da_classe(modelo: dict, classe: str) -> int | None:
    """Indice da coluna de uma classe na saida do modelo."""
    alvo = formats.LABEL.get(classe, formats.NEG_LABEL)
    achados = np.where(modelo["estimator"].classes_ == alvo)[0]
    return int(achados[0]) if len(achados) else None


def ponto_de_mudanca(p: np.ndarray, minimo: int = 1) -> tuple[int, float]:
    """Onde a sequencia deixa de ser da classe. Devolve (corte, evidencia).

    `p[j]` e a probabilidade de o cluster j pertencer a classe. O corte k
    escolhido e o que maximiza

        S(k) = soma(log p[j], j < k) + soma(log(1 - p[j]), j >= k)

    isto e, a hipotese "os k primeiros clusters sao do arquivo e o resto
    nao" que melhor explica a sequencia observada. Uma decisao para o
    arquivo inteiro, no lugar de uma por cluster.
    """
    n = len(p)
    if n == 0:
        return 0, 0.0
    q = np.clip(p, EPS, 1.0 - EPS)
    dentro = np.concatenate(([0.0], np.cumsum(np.log(q))))
    fora_total = np.sum(np.log(1.0 - q))
    fora = fora_total - np.concatenate(([0.0], np.cumsum(np.log(1.0 - q))))
    S = dentro + fora                       # S[k] para k = 0..n
    if minimo > 0:
        S[:min(minimo, n + 1)] = -np.inf
    k = int(np.argmax(S))
    # Evidencia: quanto o melhor corte supera a hipotese "tudo pertence".
    return k, float(S[k] - S[n])


def corridas(P: np.ndarray, classes, limiar: float = 0.60,
             minimo: int = 2, tolerancia: int = 1):
    """Trechos contiguos de mesma classe numa sequencia de clusters.

    Base do resgate de arquivo sem cabecalho: sem numero magico, o que
    sobra e a continuidade -- uma sequencia longa de clusters que a rede
    atribui a mesma classe, com confianca, e um arquivo.

    `tolerancia` permite atravessar clusters isolados mal classificados
    sem partir o trecho em dois.

    Devolve [(inicio, fim_exclusivo, classe, confianca_media)].
    """
    idx = P.argmax(axis=1)
    conf = P[np.arange(len(P)), idx]
    rotulo = np.array([classes[i] for i in idx])
    forte = conf >= limiar

    saida = []
    i = 0
    n = len(P)
    while i < n:
        if not forte[i] or rotulo[i] == formats.NEG:
            i += 1
            continue
        cls = rotulo[i]
        j = i + 1
        falhas = 0
        ultimo_bom = i
        while j < n:
            if forte[j] and rotulo[j] == cls:
                ultimo_bom = j
                falhas = 0
            else:
                falhas += 1
                if falhas > tolerancia:
                    break
            j += 1
        fim = ultimo_bom + 1
        if fim - i >= minimo:
            saida.append((i, fim, cls, float(conf[i:fim].mean())))
        i = max(fim, i + 1)
    return saida

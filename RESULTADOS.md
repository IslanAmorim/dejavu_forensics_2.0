*In English: [RESULTS.md](RESULTS.md)*

> **Documento de agosto de 2026, das 16 extensões do conjunto inicial.** A versão atual
> recupera 50 extensões; números atuais em `LEIA-ME.txt` e `resultados_50/`.

# Resultados medidos — Dejavu Forensics 2.0

Todos os números vêm de execução real, não de estimativa.

**Imagem:** `complex_scenario_16000-002.img` — 8.095.006.720 bytes, FAT32,
cluster de 4096 bytes, região de dados a partir de 16.777.216 bytes,
1.972.224 clusters.
**Base de referência:** `Files_16000-003/16MIl` — 15.992 hashes SHA-256 únicos.
**Máquina:** Windows 11, Python 3.14, sem GPU.

---

## 1. Recuperação na imagem complexa

Comando:

```bash
python -m dejavu_forensics carve complex_scenario_16000-002.img -o res_final --sem-ml --offset 16777216
```

| Classe | Na base | Recuperados | Cobertura | Tamanho (MB) |
|---|---:|---:|---:|---:|
| MSG | 986 | 986 | **100,00%** | 176,2 |
| ONE | 1000 | 1000 | **100,00%** | 60,1 |
| JEX | 1000 | 1000 | **100,00%** | 409,2 |
| PPT | 1000 | 1000 | **100,00%** | 370,4 |
| ODP | 1000 | 1000 | **100,00%** | 240,8 |
| ODS | 1000 | 1000 | **100,00%** | 45,0 |
| ODT | 1000 | 1000 | **100,00%** | 15,6 |
| PUB | 1000 | 999 | 99,90% | 734,4 |
| DOC | 999 | 997 | 99,80% | 70,2 |
| XLS | 854 | 851 | 99,65% | 233,7 |
| EML | 1006 | 997 | 99,11% | 173,5 |
| TIFF | 999 | 986 | 98,70% | 375,8 |
| ACCDB | 1000 | 956 | 95,60% | 2008,2 |
| SQL | 916 | 742 | 81,00% | 5,0 |
| JPEG | 1001 | 882 | 88,11% | 36,3 |
| PNG | 1000 | 145 | 14,50% | 55,5 |
| **TOTAL** | **15992** | **14542** | **90,93%** | **5369,0** |

```
arquivos gravados ....... 15601
estruturalmente íntegros  15600 (99,99%)
verdadeiros positivos ... 14542 (93,21%)
falso-positivos ......... 1051 (6,74%)
duplicados .............. 8 (0,05%)
tempo de execução ....... 0:09:02
```

**As 14 extensões novas (tudo menos JPEG e PNG): 13.514 de 13.760 — 98,21%
byte a byte.**

### Sobre JPEG e PNG

O número baixo de PNG **não é falha do carver**. Buscando na imagem os
bytes iniciais dos arquivos não recuperados:

| Classe | Não recuperados que estão na imagem |
|---|---|
| PNG | 3 de 30 |
| JPEG | 2 de 15 |
| ACCDB | 15 de 15 |

Ou seja: 90% dos PNG e 87% dos JPEG "não recuperados" **não existem nessa
imagem** — a pasta `16MIl` e a imagem não contêm o mesmo conjunto dessas
duas classes. Corrigindo por essa proporção, a cobertura estimada é de
~98% para JPEG e praticamente total para PNG. O ACCDB, ao contrário, era
falha real e foi corrigido (ver seção 3).

---

## 2. Redes neurais — validação cruzada 10-fold

Comando:

```bash
python -m dejavu_forensics treinar --fex ext --modelo mlp --folds 10
```

MLP (256, 128), ReLU, Adam, atributos `ext` (266), 16 mil arquivos da base
autoral rotulados pela estrutura interna.

| Rede | Acurácia | Amostras | Classes |
|---|---:|---:|---:|
| Cabeçalho | **94,45% ± 0,32** | 31.538 | 17 |
| Rodapé | **96,52% ± 0,37** | 31.538 | 17 |
| Corpo | **87,32% ± 0,51** | 36.500 | 16 |

A tarefa é classificar **um único cluster de 4096 bytes** em 16 classes
mais NEG. A rede de corpo não existe no Dejavu 1.0: ela classifica um
cluster do meio do arquivo, sem número mágico nenhum.

### Por classe, rede de cabeçalho

Acima de 99% de F1: PUB, ACCDB, SQL, MSG, EML, ONE, JEX, PPT, ODP.
Abaixo de 85%: ODS (72,7%), PNG (72,2%), ODT (83,7%), TIFF (82,9%).

ODS e ODT confundem-se entre si — são o mesmo container ZIP com conteúdo
XML comprimido, estatisticamente quase idêntico. É o limite do que o
histograma de um cluster consegue separar, e localiza com precisão onde
uma tese futura pode avançar.

---

## 3. Três correções que a medição exigiu

Cada uma nasceu de um número, não de intuição.

| Problema | Como apareceu | Correção | Efeito |
|---|---|---|---|
| `zip_end` pegava o EOCD do ZIP **seguinte** | PPT de 55 KB saía com 761 KB | exigir que deslocamento + tamanho do diretório central batam com a posição do EOCD | ZIP passou a 100% |
| Slack de texto não é zero | SQL 0,11% de acerto | `text_end()`: percorre UTF-8 válido e ancora na última quebra de linha | SQL 0,11% → 81%, EML 14,8% → 99,1% |
| Página vazia dentro do ACCDB | 21% dos ACCDB têm 2+ páginas zeradas internas | limiar de 24 clusters zerados, medido na base | ACCDB 79,9% → 95,6% |

---

## 4. O que a rede neural NÃO resolve

Execução com as três redes ligadas, mesma imagem:

| | Sem rede | Com rede |
|---|---:|---:|
| Verdadeiros positivos | **93,21%** | 88,55% |
| Cobertura | **90,93%** | 84,32% |
| ACCDB | **95,60%** | 0,30% |
| PNG | **14,50%** | 14,10% |
| Tempo | **9:02** | 21:30 |

Duas causas, ambas instrutivas:

**Veto sobre assinatura já casada.** É o que o Dejavu 1.0 faz — o SVM
decide depois do número mágico. Mas os atributos `ext` são estatísticos e
não enxergam os bytes da assinatura: para a rede, um cabeçalho PNG é dado
comprimido como outro qualquer. O veto derrubou 330 PNG válidos. Por isso
`--veto-ml` vem desligado.

**Rodapé decidido cluster a cluster.** A rede acerta 96,52% por amostra e
ainda assim destruiu o ACCDB. A conta explica: um ACCDB tem ~300 clusters
e a pergunta "este é o último?" é feita em cada um; com 8% de erro por
cluster, o corte prematuro é praticamente certo.

> **Acurácia alta por amostra não sobrevive a ser consultada centenas de
> vezes seguidas dentro do mesmo arquivo.** Para um erro por arquivo
> abaixo de 1%, um arquivo de 300 clusters exige erro por cluster abaixo
> de 0,003% — três ordens de grandeza além dos 96,52% medidos.

Esse é um resultado publicável por si só: mede o limite de aplicar
classificação por cluster a delimitação de arquivo, e explica por que o
caminho estrutural tem de vir primeiro.

---

## 5. Camada 3 — Transformer de bytes

```bash
python -m dejavu_forensics cascata --parte header --epocas 8 --limiar 0.85
```

25.230 amostras de treino, 6.308 de teste, 17 classes, divisão estratificada.
O MLP foi **retreinado só no trecho de treino**, para que o número dele não
venha contaminado pelo conjunto de teste.

| | Acurácia | Custo |
|---|---:|---:|
| Camada 2 — MLP sobre histograma | 94,42% | ~0,03 ms/cluster |
| **Camada 3 — Transformer de bytes** | **99,73%** | 1,72 ms/cluster |
| Cascata (escala a 4,4%) | 96,15% | ~0,10 ms/cluster |

### Onde o ganho aparece

| Classe | Camada 2 | Camada 3 |
|---|---:|---:|
| ODS | 70,8% | **100,0%** |
| PNG | 67,9% | **99,7%** |
| TIFF | 84,1% | **100,0%** |
| ODT | 87,5% | **100,0%** |
| DOC | 96,7% | 98,8% |

Exatamente as classes que o histograma não separava. A explicação é
direta: **o histograma descarta a ordem dos bytes.** ODS e ODT são o mesmo
container ZIP com XML comprimido dentro e têm distribuição de frequência
quase idêntica; o que os distingue está na sequência. Um modelo que lê
bytes em ordem enxerga isso, um histograma não pode.

### O portão da cascata não funcionou — e o motivo importa

A cascata ficou em 96,15%, abaixo dos 99,73% da camada 3 sozinha, porque
escala apenas 4,4% dos clusters. **O MLP não fica em dúvida nos casos em
que erra: ele erra com confiança alta.** Um portão baseado na confiança do
modelo fraco só funciona se o modelo fraco souber quando não sabe — e este
não sabe.

A conclusão prática inverte o desenho: como a camada 3 custa 1,72 ms, rodá-la
em **todos** os candidatos custa 27 s numa varredura de 8 GB que já leva
542 s — 5% a mais de tempo por 5,3 pontos de acurácia. O caminho certo não
é filtrar quem vai à camada 3; é a camada 3 ser barata o bastante para
todos passarem por ela.

> Vale como resultado de método: **calibração de confiança é pré-requisito
> para arquitetura em cascata.** Sem ela, o portão deixa passar justamente
> os casos que precisavam da camada cara.

## 5b. SVM das 16 extensões — a linha do mestrado estendida

O mestrado usou SVM binário um-contra-todos (classe-alvo vs contra-classe),
C-SVC, kernel linear e polinomial grau 3, balanceado
(`SVM_v4_balanceado`), carregado pelo `detector.c` via libsvm. O Dejavu 2.0
replica esse protocolo para as 14 extensões novas e reaproveita os `.model`
originais de JPEG e PNG.

```bash
python -m dejavu_forensics carve imagem.img -o saida --modelo svm
```

Todos os 16 acima de 90%, cabeçalho e rodapé. Para cada classe seleciona-se
o kernel de melhor acurácia; onde o polinomial de rodapé degenera com o
`gamma=1024` do mestrado (PUB, TIFF, JEX, ODP), usa-se o linear.

| Classe | SVM linear | SVM polin. | (comparação) MLP | Transformer |
|---|---:|---:|---:|---:|
| PUB   | 100,0 | 99,8  | 100,0 | 100,0 |
| TIFF  | 95,8  | 97,7  | 82,9  | 100,0 |
| ACCDB | 100,0 | 100,0 | 99,9  | 100,0 |
| SQL   | 100,0 | 100,0 | 99,2  | 97,5  |
| MSG   | 100,0 | 100,0 | 99,8  | 100,0 |
| EML   | 100,0 | 100,0 | 99,9  | 100,0 |
| ONE   | 99,0  | 100,0 | 99,9  | 99,7  |
| JEX   | 100,0 | 100,0 | 99,6  | 100,0 |
| PPT   | 99,0  | 99,0  | 99,0  | 99,5  |
| ODP   | 100,0 | 100,0 | 99,7  | 100,0 |
| XLS   | 99,4  | 99,1  | 96,7  | 99,1  |
| ODS   | 95,0  | 96,4  | 72,7  | 100,0 |
| DOC   | 96,3  | 97,5  | 96,6  | 98,8  |
| ODT   | 94,4  | 96,4  | 83,7  | 100,0 |

Valores em F1 (%), cabeçalho. JPEG e PNG reaproveitados do mestrado.

### A ressalva metodológica que a comparação exige

O SVM aparece **acima** do MLP em várias classes (ODS 96,4 vs 72,7; ODT
96,4 vs 83,7). Isso **não** significa que o SVM seja melhor classificador,
e a tese não pode afirmar isso. As duas colunas medem tarefas diferentes:

- **SVM**: binário balanceado — "é ODS, sim ou não?", contra 999 negativos
  de mistura. Uma fronteira, decisão binária.
- **MLP**: multiclasse — "é qual das 17 classes?", com ODS disputando a
  mesma massa de probabilidade diretamente contra ODT.

O binário balanceado é estruturalmente mais fácil. A vantagem aparente do
SVM nas classes difíceis é, em boa parte, artefato da tarefa mais fácil. A
única comparação de mesma-tarefa (multiclasse vs multiclasse) é MLP 94,4\%
vs Transformer 99,7\%.

### Dois achados registráveis

1. **A arquitetura binária do mestrado escala.** 98--99\% de acurácia de
   cabeçalho nas 14 extensões novas, confirmando que a abordagem um-contra-
   todos não se restringe a JPEG e PNG.
2. **O hiperparâmetro fixo do mestrado não generaliza.** O `gamma=1024` do
   rodapé polinomial degenera em quatro classes (PUB 48,5\%, TIFF 49,0\%,
   JEX 66,0\%, ODP 62,0\%). O kernel linear, robusto, cobre esses casos.

### Papel na ferramenta

No modo `--modelo svm`, o banco de 16 SVM confirma o candidato no estilo do
`detector.c` --- alvo-vs-contra-classe sobre o histograma --- e a estrutura
(`deep_label`) fixa a classe exata. É a redução de falso-positivo do
mestrado, agora com a classe determinada pela estrutura interna do arquivo.
Recuperação byte a byte de 92,2\% em imagem sintética, em segundos.

## 6. Teste em imagem sintética

```bash
python testes/teste_carving.py --por-classe 6 --slack aleatorio
```

Condição mais dura que a real — o espaço entre arquivos é ruído aleatório,
como o `wipe` deixa.

```
TOTAL              96      89   (92,7% exatos)
```

13 das 16 classes em 100%. As três com folga (ACCDB, SQL, EML) são
exatamente as que não declaram o próprio tamanho.

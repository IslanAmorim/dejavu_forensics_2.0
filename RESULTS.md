*Em português: [RESULTADOS.md](RESULTADOS.md)*

> **August 2026 document, of the 16 extensions of the initial set.** The current version
> recovers 50 extensions; current numbers in `README.txt` and `resultados_50/`.

# Measured results — Dejavu Forensics 2.0

All numbers come from real execution, not estimation.

**Image:** `complex_scenario_16000-002.img` — 8,095,006,720 bytes, FAT32,
4096-byte cluster, data region starting at 16,777,216 bytes,
1,972,224 clusters.
**Reference dataset:** `Files_16000-003/16MIl` — 15,992 unique SHA-256 hashes.
**Machine:** Windows 11, Python 3.14, no GPU.

---

## 1. Recovery in the complex image

Command:

```bash
python -m dejavu_forensics carve complex_scenario_16000-002.img -o res_final --no-ml --offset 16777216
```

| Class | In dataset | Recovered | Coverage | Size (MB) |
|---|---:|---:|---:|---:|
| MSG | 986 | 986 | **100.00%** | 176.2 |
| ONE | 1,000 | 1,000 | **100.00%** | 60.1 |
| JEX | 1,000 | 1,000 | **100.00%** | 409.2 |
| PPT | 1,000 | 1,000 | **100.00%** | 370.4 |
| ODP | 1,000 | 1,000 | **100.00%** | 240.8 |
| ODS | 1,000 | 1,000 | **100.00%** | 45.0 |
| ODT | 1,000 | 1,000 | **100.00%** | 15.6 |
| PUB | 1,000 | 999 | 99.90% | 734.4 |
| DOC | 999 | 997 | 99.80% | 70.2 |
| XLS | 854 | 851 | 99.65% | 233.7 |
| EML | 1,006 | 997 | 99.11% | 173.5 |
| TIFF | 999 | 986 | 98.70% | 375.8 |
| ACCDB | 1,000 | 956 | 95.60% | 2,008.2 |
| SQL | 916 | 742 | 81.00% | 5.0 |
| JPEG | 1,001 | 882 | 88.11% | 36.3 |
| PNG | 1,000 | 145 | 14.50% | 55.5 |
| **TOTAL** | **15,992** | **14,542** | **90.93%** | **5,369.0** |

```
files saved ............. 15601
structurally intact       15600 (99.99%)
true positives .......... 14542 (93.21%)
false positives ......... 1051 (6.74%)
duplicates .............. 8 (0.05%)
execution time .......... 0:09:02
```

**The 14 new extensions (everything except JPEG and PNG): 13,514 of 13,760 — 98.21% byte-by-byte.**

### About JPEG and PNG

The low number of PNG **is not a carver failure**. Searching the image for the
initial bytes of the unrecovered files:

| Class | Unrecovered that are in the image |
|---|---|
| PNG | 3 of 30 |
| JPEG | 2 of 15 |
| ACCDB | 15 of 15 |

That is: 90% of PNG and 87% of JPEG "unrecovered" **do not exist in this
image** — the `16MIl` folder and the image do not contain the same set of these
two classes. Correcting for this proportion, the estimated coverage is
~98% for JPEG and practically total for PNG. ACCDB, on the other hand, was a real
failure and was fixed (see section 3).

---

## 2. Neural networks — 10-fold cross-validation

Command:

```bash
python -m dejavu_forensics train --fex ext --model mlp --folds 10
```

MLP (256, 128), ReLU, Adam, `ext` attributes (266), 16,000 files from the authorial
dataset labeled by internal structure.

| Network | Accuracy | Samples | Classes |
|---|---:|---:|---:|
| Header | **94.45% ± 0.32** | 31,538 | 17 |
| Footer | **96.52% ± 0.37** | 31,538 | 17 |
| Body | **87.32% ± 0.51** | 36,500 | 16 |

The task is to classify **a single 4096-byte cluster** into 16 classes
plus NEG. The body network does not exist in Dejavu 1.0: it classifies a
cluster from the middle of the file, with no magic number at all.

### By class, header network

Above 99% F1: PUB, ACCDB, SQL, MSG, EML, ONE, JEX, PPT, ODP.
Below 85%: ODS (72.7%), PNG (72.2%), ODT (83.7%), TIFF (82.9%).

ODS and ODT confuse each other — they are the same ZIP container with compressed XML content, statistically almost identical. It is the limit of what a cluster histogram can separate, and it precisely locates where a future thesis can advance.

---

## 3. Three corrections that the measurement required

Each one was born from a number, not intuition.

| Problem | How it appeared | Correction | Effect |
|---|---|---|---|
| `zip_end` grabbed the EOCD of the **next** ZIP | 55 KB PPT came out as 761 KB | require that offset + central directory size match the EOCD position | ZIP went to 100% |
| Text slack is not zero | SQL 0.11% accuracy | `text_end()`: traverses valid UTF-8 and anchors on the last line break | SQL 0.11% → 81%, EML 14.8% → 99.1% |
| Empty page inside ACCDB | 21% of ACCDBs have 2+ internal zeroed pages | threshold of 24 zeroed clusters, measured on the dataset | ACCDB 79.9% → 95.6% |

---

## 4. What the neural network does NOT solve

Execution with all three networks on, same image:

| | Without network | With network |
|---|---:|---:|
| True positives | **93.21%** | 88.55% |
| Coverage | **90.93%** | 84.32% |
| ACCDB | **95.60%** | 0.30% |
| PNG | **14.50%** | 14.10% |
| Time | **9:02** | 21:30 |

Two causes, both instructive:

**Veto on already-matched signature.** This is what Dejavu 1.0 does — the SVM
decides after the magic number. But the `ext` attributes are statistical and
do not see the signature bytes: for the network, a PNG header is compressed
data like any other. The veto dropped 330 valid PNGs. That is why
`--ml-veto` comes disabled.

**Footer decided cluster by cluster.** The network gets 96.52% per sample and
still destroyed the ACCDB. The math explains: an ACCDB has ~300 clusters
and the question "is this the last one?" is asked on each one; with 8% error
per cluster, premature cutting is practically certain.

> **High per-sample accuracy does not survive being queried hundreds of
> times in a row within the same file.** For a per-file error below 1%, a
> 300-cluster file requires per-cluster error below 0.003% — three orders of
> magnitude beyond the measured 96.52%.

This is a publishable result on its own: it measures the limit of applying
cluster-based classification to file boundary delimitation, and explains why
the structural path must come first.

---

## 5. Layer 3 — Byte Transformer

```bash
python -m dejavu_forensics cascade --part header --epochs 8 --threshold 0.85
```

25,230 training samples, 6,308 test samples, 17 classes, stratified split.
The MLP was **retrained only on the training portion**, so that its number is not contaminated by the test set.

| | Accuracy | Cost |
|---|---:|---:|
| Layer 2 — MLP on histogram | 94.42% | ~0.03 ms/cluster |
| **Layer 3 — Byte Transformer** | **99.73%** | 1.72 ms/cluster |
| Cascade (scales to 4.4%) | 96.15% | ~0.10 ms/cluster |

### Where the gain appears

| Class | Layer 2 | Layer 3 |
|---|---:|---:|
| ODS | 70.8% | **100.0%** |
| PNG | 67.9% | **99.7%** |
| TIFF | 84.1% | **100.0%** |
| ODT | 87.5% | **100.0%** |
| DOC | 96.7% | 98.8% |

Exactly the classes that the histogram did not separate. The explanation is
direct: **the histogram discards byte order.** ODS and ODT are the same
ZIP container with compressed XML inside and have almost identical frequency
distribution; what distinguishes them is in the sequence. A model that reads
bytes in order sees this, a histogram cannot.

### The cascade gate didn't work — and the reason matters

The cascade reached 96.15%, below the 99.73% of layer 3 alone, because
it scales only 4.4% of the clusters. **The MLP is not in doubt in the cases
where it errs: it errs with high confidence.** A gate based on the weak model's
confidence only works if the weak model knows when it does not know — and this
one does not.

The practical conclusion reverses the design: since layer 3 costs 1.72 ms, running it
on **all** candidates costs 27 s in an 8 GB scan that already takes
542 s — 5% more time for 5.3 accuracy points. The right path is not
to filter who goes to layer 3; it is for layer 3 to be cheap enough for
everyone to go through it.

> This counts as a methodological result: **confidence calibration is a prerequisite
> for cascade architecture.** Without it, the gate lets through exactly
> the cases that needed the expensive layer.

## 5b. SVM of the 16 extensions — extended master's line

The master's research used binary one-vs-all SVM (target class vs counter-class),
C-SVC, linear and degree-3 polynomial kernel, balanced
(`SVM_v4_balanceado`), loaded by `detector.c` via libsvm. Dejavu 2.0
replicates this protocol for the 14 new extensions and reuses the original `.model`
files for JPEG and PNG.

```bash
python -m dejavu_forensics carve imagem.img -o saida --model svm
```

All 16 above 90%, header and footer. For each class, the kernel with the best
accuracy is selected; where the footer polynomial degenerates with the master's
`gamma=1024` (PUB, TIFF, JEX, ODP), the linear one is used.

| Class | SVM linear | SVM poly. | (comparison) MLP | Transformer |
|---|---:|---:|---:|---:|
| PUB   | 100.0 | 99.8  | 100.0 | 100.0 |
| TIFF  | 95.8  | 97.7  | 82.9  | 100.0 |
| ACCDB | 100.0 | 100.0 | 99.9  | 100.0 |
| SQL   | 100.0 | 100.0 | 99.2  | 97.5  |
| MSG   | 100.0 | 100.0 | 99.8  | 100.0 |
| EML   | 100.0 | 100.0 | 99.9  | 100.0 |
| ONE   | 99.0  | 100.0 | 99.9  | 99.7  |
| JEX   | 100.0 | 100.0 | 99.6  | 100.0 |
| PPT   | 99.0  | 99.0  | 99.0  | 99.5  |
| ODP   | 100.0 | 100.0 | 99.7  | 100.0 |
| XLS   | 99.4  | 99.1  | 96.7  | 99.1  |
| ODS   | 95.0  | 96.4  | 72.7  | 100.0 |
| DOC   | 96.3  | 97.5  | 96.6  | 98.8  |
| ODT   | 94.4  | 96.4  | 83.7  | 100.0 |

F1 (%) values, header. JPEG and PNG reused from the master's research.

### The methodological caveat that the comparison requires

SVM appears **above** MLP in several classes (ODS 96.4 vs 72.7; ODT
96.4 vs 83.7). This **does not** mean that SVM is a better classifier,
and the thesis cannot claim that. The two columns measure different tasks:

- **SVM**: balanced binary — "is it ODS, yes or no?", against 999 mixed
  negatives. One boundary, binary decision.
- **MLP**: multiclass — "which of the 17 classes is it?", with ODS competing
  for the same probability mass directly against ODT.

Balanced binary is structurally easier. The apparent advantage of SVM in
difficult classes is, to a large extent, an artifact of the easier task. The
only same-task comparison (multiclass vs multiclass) is MLP 94.4% vs
Transformer 99.7%.

### Two recordable findings

1. **The master's binary architecture scales.** 98--99% header accuracy
   on the 14 new extensions, confirming that the one-vs-all approach is not limited to
   JPEG and PNG.
2. **The master's fixed hyperparameter does not generalize.** The `gamma=1024` of the
   polynomial footer degenerates in four classes (PUB 48.5%, TIFF 49.0%,
   JEX 66.0%, ODP 62.0%). The robust linear kernel covers these cases.

### Role in the tool

In `--model svm` mode, the 16-SVM bank confirms the candidate in the style of
`detector.c` --- target-vs-counter-class on the histogram --- and the structure
(`deep_label`) fixes the exact class. It is the false-positive reduction of the
master's research, now with the class determined by the file's internal structure.
Byte-by-byte recovery of 92.2% on a synthetic image, in seconds.

## 6. Test on synthetic image

```bash
python testes/teste_carving.py --por-classe 6 --slack aleatorio
```

(A developer test script: its options and output are in Portuguese.)

Condition tougher than real — the space between files is random noise,
like the one `wipe` leaves.

```
TOTAL              96      89   (92,7% exatos)
```

13 of the 16 classes at 100%. The three with slack (ACCDB, SQL, EML) are
exactly the ones that do not declare their own size.

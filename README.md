<p align="center">
  <img src="assets/logo.png" alt="Dejavu Forensics" width="220">
</p>

<h1 align="center">Dejavu Forensics 2.0</h1>

<p align="center">
  <b>Forensic recovery of deleted and formatted files in 50 extensions</b><br>
  Magic number + internal format structure + machine learning
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-2.1.0-1f6feb" alt="version 2.1.0">
  <img src="https://img.shields.io/badge/extensions-50-2ea44f" alt="50 extensions">
  <img src="https://img.shields.io/badge/platform-Kali%20Linux-557C94?logo=kalilinux&logoColor=white" alt="Kali Linux">
  <img src="https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="license MIT">
</p>

<p align="center">
  <a href="#-quick-start">Quick start</a> •
  <a href="#-installation-on-kali-linux">Installation</a> •
  <a href="#-recovering-files">Recover files</a> •
  <a href="#-supported-extensions-50">Extensions</a> •
  <a href="#-creating-a-new-extension">New extension</a> •
  <a href="#-results">Results</a>
</p>

<p align="center">
  <b>English</b> • <a href="README.pt-BR.md">Português</a>
</p>

---

## 📌 About

**Dejavu Forensics** is a *data carving* tool: it recovers files from disks, USB drives, and forensic images **even after deletion or device formatting**, without relying on the file system.

Version 2.0 extends [Dejavu Forensics 1.0](https://github.com/DejavuForensics/version-1.0) (JPEG and PNG only) to **50 extensions** and brings:

- 🧠 **Structure-guided recovery**: each file is opened and closed by its own format rules, and machine learning confirms.
- 🖥️ **Graphical interface** (`dejavu-gui`) in addition to the command line.
- 📦 **Single-command installer** for Kali Linux.
- ➕ **New extensions without coding**: with 1,000 examples the tool learns the new format.
- 🧩 **Rebuild fragmented files** and **rescue headerless files**.

Developed by **Islan Amorim Bezerra**.

---

## 🚀 Quick start

```bash
# 1. install (once only)
bash dejavu_forensics_2.1.0.run

# 2. open a NEW terminal and recover
mkdir -p ~/recovered
dejavu carve evidence.dd -o ~/recovered -vv

# or via the GUI
dejavu-gui
```

---

## 🆚 Version 1.0 × Version 2.0

| | Version 1.0 | **Version 2.0** |
|---|:---:|:---:|
| Extensions | 2 (JPEG, PNG) | **50** |
| Language | C | Python 3 |
| Where the file ends | Footer (magic number) | Footer, **format structure** or neural network |
| Classifier | SVM | MLP (default) or SVM |
| Fragmented files | – | ✅ `--reassemble` |
| Headerless files | – | ✅ `--rescue` |
| Interface | Terminal | Terminal **and** window |
| Installation | Compile manually (`make`) | **One command** |
| New extension | Rewrite the code in C | ✅ `dejavu new-extension` |

---

## 💿 Installation on Kali Linux

> Tested on Kali Linux 2026 (desktop and WSL2). Also works on Debian and Ubuntu.

### What you need

| Item | Required |
|---|---|
| System | Kali Linux, Debian or Ubuntu |
| Space | About 2 GB free in the home folder (1 GB installation + about 600 MB `.run`) |
| Internet | Only on first installation (about 70 MB of Python libraries) |
| Password | Only if a Python package is missing on the system |

### Step 1 – Download

Download **`dejavu_forensics_2.1.0.run`** on the page
**[Releases](https://github.com/IslanAmorim/dejavu_forensics_2.0/releases)** and save to `~/Downloads`.

Or via terminal:

```bash
cd ~/Downloads
wget https://github.com/IslanAmorim/dejavu_forensics_2.0/releases/download/v2.1.0/dejavu_forensics_2.1.0.run
```

The SHA-256 of the file is on the Release page, to verify with `sha256sum dejavu_forensics_2.1.0.run`.
The installer itself also verifies the package before installing.

### Step 2 – Install

Open a terminal (`Ctrl + Alt + T`):

```bash
cd ~/Downloads
bash dejavu_forensics_2.1.0.run
```

> ⚠️ **Do not** use `sudo`. The installer installs for your user and asks for the password by itself, only if needed.

First the installer asks for the language (`1` Portuguese, `2` English); the window and commands
follow the choice. Then it shows four steps on screen:

| Step | What it does |
|---|---|
| **1/4** Programs | Installs `python3`, `python3-venv` and `python3-tk` if missing |
| **2/4** Python Environment | Creates an isolated environment in `~/dejavu.2.0/.venv` |
| **3/4** Icon | Creates the commands `dejavu` and `dejavu-gui`, the icon on the Desktop and in the menu |
| **4/4** Selftest | Recovers a formatted test disk and verifies each file by SHA-256 |

At the end it appears, in green:

```
DONE. Dejavu Forensics 2.1.0 installed: 50 formats.
```

### Step 3 – Open a new terminal

Commands only exist in terminals opened **after** installation. Check:

```bash
dejavu --help
```

### What was installed

```
~/dejavu.2.0/                        the program
~/.local/bin/dejavu                  command line
~/.local/bin/dejavu-gui              graphical interface
~/Desktop/dejavu-forensics.desktop   icon on the Desktop
```

### Alternative: `.deb` package (Kali, Debian and Ubuntu)

Installs for all users on the computer and uses the system's own libraries
(`apt` installs `numpy`, `scipy` and `scikit-learn` if missing):

```bash
cd ~/Downloads
wget https://github.com/IslanAmorim/dejavu_forensics_2.0/releases/download/v2.1.0/dejavu-forensics_2.1.0-0kali1_all.deb
sudo apt install ./dejavu-forensics_2.1.0-0kali1_all.deb
```

In the package, the commands are called `dejavu-forensics` and `dejavu-forensics-gui` (instead of
`dejavu` and `dejavu-gui`); the rest is the same. Quick test with the sample disk included:

```bash
dejavu-forensics carve /usr/share/doc/dejavu-forensics/examples/disco_de_teste.img -o ~/teste_dejavu
dejavu-forensics audit ~/teste_dejavu --base /usr/share/doc/dejavu-forensics/examples/gabarito
```

Extensions you create are stored in `~/.local/share/dejavu-forensics`. Manual: `man dejavu-forensics`.
To remove: `sudo apt remove dejavu-forensics`. The single image with the 50 extensions is in the source code and in the `.run`
(`imagem_dd/imagemdd_50_extensoes.dd`, see "Check it yourself"); the 1,000-file one (326 MB) comes only in the `.run`.

---

## 🔍 Recovering files

> 🛑 **Golden rule of forensics:** never write output to the same disk being examined. Whenever possible, work on an image.

### 1. Identify the device

```bash
lsblk
```

Example: the USB flash drive is `/dev/sdb` and its partition is `/dev/sdb1`.

### 2. Generate the forensic image (recommended)

```bash
sudo dd if=/dev/sdb of=~/evidence.dd bs=4M status=progress
sha256sum ~/evidence.dd > ~/evidence.dd.sha256
```

The `.sha256` file later proves that the image was not altered.

### 3. Recover

**From the window** – double-click the **Dejavu Forensics 2.0** icon (or type `dejavu-gui`),
choose the image, the output folder, and start. The **Automatic recovery** box is already checked
and chooses the technical settings by itself, which are hidden in **Advanced options**: see
[Advanced options, one by one](#-advanced-options-one-by-one).

**From the command line:**

```bash
mkdir -p ~/recovered
dejavu carve ~/evidence.dd -o ~/recovered -vv
```

| Part | Meaning |
|---|---|
| `carve` | Recover files |
| `~/evidence.dd` | Forensic image (`.dd`, `.img`) or device (`/dev/sdb1`) |
| `-o ~/recovered` | Output folder |
| `-vv` | Verbose mode: shows progress on screen |

### Common examples

```bash
# only some extensions
dejavu carve evidence.dd -o output -t JPEG,PNG,PDF,DOC

# only magic number and structure, without neural network (faster)
dejavu carve evidence.dd -o output --no-ml

# try to rebuild fragmented files and rescue headerless files
dejavu carve evidence.dd -o output --reassemble --rescue

# SVM classifier with raw attributes, as in version 1.0
dejavu carve evidence.dd -o output -t PNG --model svm --fex raw -vv

# read directly from device (requires administrator)
sudo ~/.local/bin/dejavu carve /dev/sdb1 -o ~/recovered -vv
```

Recovered files are separated into **one folder per extension** inside the output folder.

### All options of `dejavu carve`

| Option | Description |
|---|---|
| `-o`, `--output` | Output folder (**mandatory**) |
| `-t`, `--types` | Only these extensions, comma-separated: `DOC,XLS,JPEG` |
| `--model mlp\|svm` | Classifier (default `mlp`) |
| `--fex ext\|histo\|raw` | Feature extraction (`histo` and `raw` are from version 1.0) |
| `--no-ml` | Only magic number and format structure |
| `--footer` | How to close files without footer: `structure` (default), `sequential`, `ml`, `evidence`, `none` |
| `--reassemble` | Reassembles fragmented files |
| `--rescue` | Rescues headerless files in free clusters |
| `--rescue-threshold` | Minimum confidence in rescue (default `0.60`) |
| `--confidence` | Minimum network confidence to accept the decision (default `0.0`) |
| `--offset` | Where the first cluster starts inside the image, in bytes (default `0`) |
| `--cluster` | Cluster size, in bytes (default `4096`) |
| `-vv` | Verbose mode |

Each one explained in [Advanced options, one by one](#-advanced-options-one-by-one).

### Other commands

| Command | Description |
|---|---|
| `dejavu-gui` | Opens the graphical interface |
| `dejavu audit <output> --base <originals>` | Compares the recovered files with the originals by SHA-256 (in Portuguese: `auditar`) |
| `dejavu new-extension` | Teaches the tool a new extension (in Portuguese: `nova-extensao`) |
| `dejavu new-extension --list` | Lists the extensions you created |
| `dejavu <command> --help` | Shows all the options of a command |
| `dejavu --lang pt <command>` | Portuguese messages for this run only (`--lang en` for English) |

Every command and every option also has a Portuguese name: `audit` = `auditar`, `selftest` = `autoteste`,
`--output` = `--saida`, `--footer structure` = `--rodape estrutura`, and so on; both
work. The window and the messages use the language chosen at installation (or with the language
button of the window); without a choice, the system language. The variable `DEJAVU_LANG=pt` or `en` overrides both.

---

## 🔧 Advanced options, one by one

In the window, after step 3, only two things appear: the **Automatic recovery (recommended)** box, already checked, and the link **▸ Advanced options (for specialists)**. **You don't need to touch anything:** with the box checked, the program chooses the settings on its own.

- Click the link to **view** each setting, with the explanation next to it. The ones decided by automatic recovery are locked.
- Uncheck the box to **change** the settings manually: the panel opens by itself, with everything unlocked. To go back, check the box again.

This section explains what each setting does and what the equivalent command-line option is.

| In the window | Command line | Default |
|---|---|---|
| Automatic recovery | — (window only) | checked |
| Model | `--model mlp\|svm` | `mlp` |
| Features (-fex) | `--fex ext\|histo\|raw` | `ext` |
| No machine learning | `--no-ml` | off |
| Footer | `--footer structure\|sequential\|ml\|evidence\|none` | `structure` |
| Rescue headerless files | `--rescue` | off |
| Rebuild fragmented files | `--reassemble` | off |
| Confirm with SVM and MLP | `dejavu class-counterclass confirm --folder <output>` | off |
| Cluster | `--cluster` | `4096` |
| Offset | `--offset` | `0` |

### Automatic recovery

Reads the boot sector of the image (or device) and fills in **Cluster** and **Offset**: recognizes NTFS, FAT16 and FAT32 and, if there is a partition table (MBR), uses the first partition. It also chooses, among the trained models, the one with the best accuracy (SVM is excluded from this choice because class × counter-class accuracy is not comparable) and uses the `structure` footer. At the top of the panel, in green, appears what was chosen, for example `Automatic choice: mlp/ext (92.8%)   FAT32, cluster 4096, offset 90112`:

- `mlp/ext`: the model and the extraction mode;
- `92.8%`: the average accuracy of the networks of that model in the training cross-validation;
- `FAT32, cluster 4096, offset 90112`: what was read from the disk.

If the file system is not recognized, *unrecognized geometry: using default* appears (cluster 4096, offset 0). Uncheck the box to adjust manually: the panel opens and these adjustments become editable. The three extra steps (rescue, rebuild and confirm) do not depend on it and remain adjustable in both cases. On the command line there is no such detection: the default is `--cluster 4096 --offset 0`.

### Model (`--model`)

In most formats, the header signature already tells the type (a PNG starts with `\x89PNG`). The model comes into play when it is not enough:

- **OLE2** container: DOC, XLS, PPT, MSG or PUB;
- **ZIP**: Office document (DOCX, XLSX, PPTX) or LibreOffice (ODT, ODS, ODP);
- **text**: SQL or EML.

| Value | What it is |
|---|---|
| `mlp` (default) | Neural network (multilayer perceptron) trained in this thesis |
| `svm` | Dejavu 1.0 SVMs: one per format, which answers "is it this class or the counter-class?" looking at the cluster histogram |

After extraction, the file's internal structure has the final say when it can decide, for example by the stream names inside OLE2 (`WordDocument`, `Workbook`, `PowerPoint Document`).

### Features (`--fex`)

What the `mlp` network reads from each cluster:

| Value | Attributes |
|---|---|
| `ext` (default, created in this thesis) | Normalized histogram of the 256 byte values plus 10 measures: entropy, mean, standard deviation, proportion of printable text, of zeros and of bytes above 127, byte variety, average variation between neighboring bytes, longest zero sequence and zeros in the last 256 bytes. Normalized, the vector does not depend on cluster size. |
| `histo` | The 256 raw counts, identical to Dejavu 1.0: results are comparable with those of the master's research |
| `raw` | The first 512 bytes of the cluster, as in Dejavu 1.0 |

The window only lists the modes that have a trained model in the package (`ext` and `histo`).

### Without machine learning (`--no-ml`)

Turns off the networks: the type comes only from the signature and the internal structure of the file. It is faster and serves to compare results. Without a trained model, automatic recovery enables this option alone. With it, headerless rescue does not run, because it needs the body network.

### Footer (`--footer`)

Decides where the file ends in formats that do not state their own end: **ACCDB** and **text** formats (SQL, EML, HTML, XML…). In others, the format structure says where it ends (declared size or end marker), and this option changes nothing.

| Value | How it decides the end |
|---|---|
| `structure` (default) | Stops at the next header or at a sequence of 24 zeroed clusters; in ACCDB, also when Access pages end. It is the configuration with the best measured result. |
| `sequential` | Looks at the entire sequence of clusters at once (Viterbi segmentation) and chooses a single cut per file, with a certainty seal written to `<folder>_certeza.csv` |
| `ml` | Queries the footer network at each cluster, like Dejavu 1.0. Kept for comparison: cluster-by-cluster decision accumulates error (measured 0.30% accuracy in ACCDB). |
| `evidence` | Calculates class probability at each cluster of a window and cuts at the point where the sequence changes |
| `none` | Equivalent to Dejavu 1.0's `-nofooter`: the file continues until the next header |

Without the model they need, `sequential` and `evidence` fall back to `structure`.

### Rescue headerless files (`--rescue`)

When the beginning of a file is overwritten, the signature disappears, and no signature-searching tool finds it. Rescue examines clusters that were left without any file, classifies each one by the **body network** and joins consecutive chunks of the same type (at least 3 clusters; minimum confidence `--rescue-threshold`, default 0.60). Since the type comes from the network and not from a signature, the filename carries `_sem_cabecalho` and it goes to the `_Sem_Cabecalho` folder. Requires the `mlp` model: it does not run with `--no-ml` nor with `--model svm`.

### Rebuild fragmented files (`--reassemble`)

A file is fragmented when **another file** occupies the middle clusters of it. If the structure of a file does not close in the continuous chunk, Dejavu notes the start and, in this stage, uses as a clue each already recovered file in the following 8,192 clusters: the first piece goes until where the intruder starts and the second restarts right after it ends. Reassembly is only accepted when the format structure closes, with the size that the file itself declares. It does not use a neural network and applies to formats with structure (not for ACCDB and text). Reassembled ones carry `_remontado` in the name and go to the `_Fragmentados` folder.

In the **Developer** mode of the window, rescue and reassembly always run: both boxes appear checked and locked.

### Confirm with SVM and MLP

After recovery, it gives a **second opinion** on each file: for the declared type, an SVM and an MLP network look at the **first** and **last** cluster and answer "is it from this class or the counter-class?". There are 4 votes per file, saved in the spreadsheet `<folder>_confirmacao.csv` (columns `svm_cabecalho`, `mlp_cabecalho`, `svm_rodape`, `mlp_rodape` and `votos`). It does not change recovery: structure continues to rule, and a file with valid structure and 0 out of 4 votes is a case for the expert to look at, not a discard. On the command line, run after recovery: `dejavu class-counterclass confirm --folder <output>`.

### Cluster (`--cluster`)

Cluster size (the file system allocation unit), in bytes. Every file starts at the beginning of a cluster, and scanning only looks for signatures at these points: a value larger than the real one causes files to stop being found, without warning. That is why automatic recovery reads this number from the boot sector. Default: 4096.

### Offset (`--offset`)

Where, in bytes, the first cluster within the image begins. In **NTFS** it is the start of the partition; in **FAT16/FAT32** it is the start of the data area, after reserved sectors, FAT tables, and (in FAT16) the root directory; in an image with a partition table, add the partition position. What comes before the offset is not scanned, and an incorrect offset misaligns the entire search. In the demonstration image (FAT32), automatic recovery finds `cluster 4096, offset 90112`.

Command line only: `--confidence` (minimum network confidence to accept the decision, default `0.0`) and `--rescue-threshold` (default `0.60`).

---

## 📂 Supported extensions (50)

| Category | Extensions | Qty |
|---|---|:---:|
| 🖼️ **Image** | `JPEG` `PNG` `TIFF` `GIF` `BMP` `WEBP` `HEIC` | 7 |
| 📄 **Document** | `PDF` `PS` `DOC` `ODT` `RTF` `EPUB` | 6 |
| 📊 **Spreadsheet** | `XLS` `ODS` | 2 |
| 📽️ **Presentation** | `PPT` `ODP` | 2 |
| 🗂️ **Office (other)** | `PUB` `ONE` | 2 |
| ✉️ **Email, calendar and contact** | `EML` `MSG` `ICS` `VCF` | 4 |
| 🌐 **Markup and text** | `HTML` `XML` `KML` `SQL` | 4 |
| 🗄️ **Database** | `ACCDB` `SQLITE` | 2 |
| 🎵 **Audio** | `WAV` `MP3` `M4A` | 3 |
| 🎬 **Video** | `AVI` `MP4` `MOV` `MKV` `WEBM` | 5 |
| 🗜️ **Compressed** | `ZIP` `GZ` `XZ` `7Z` `RAR` | 5 |
| 📦 **Packages** | `JAR` `APK` `JEX` | 3 |
| 🖧 **Network capture** | `PCAP` `PCAPNG` | 2 |
| ⚙️ **System** | `EXE` `LNK` `ISO` | 3 |
| | **Total** | **50** |

Formats with the same magic number are separated by internal structure:
`DOC` `XLS` `PPT` `PUB` `MSG` are all OLE2 containers, and `ODT` `ODS` `ODP` `EPUB` `JAR` `APK` `ZIP` are all ZIP containers.

## ⚙️ How it works

Dejavu reads the device **cluster by cluster**, ignoring the file system, and asks three questions:

```
 ┌───────────────┐     ┌──────────────────┐     ┌─────────────────┐     ┌──────────────┐
 │  Cluster read │ ──▶ │ 1. Does a file   │ ──▶ │ 2. Which        │ ──▶ │ 3. Where     │
 │  from disk    │     │    start here?   │     │    extension?   │     │    does it   │
 └───────────────┘     │ magic number +   │     │ internal        │     │    end?      │
                       │ header network   │     │ structure       │     │ footer /     │
                       └──────────────────┘     └─────────────────┘     │ structure /  │
                                                                        │ footer       │
                                                                        │ network      │
                                                                        └──────────────┘
```

1. **Does a file start here?** – the header is found by the magic number and confirmed by a neural network.
2. **Which extension exactly?** – formats that share the same magic number are separated by reading the internal structure.
3. **Where does it end?** – by the footer (JPEG, PNG, PDF…), by the size recorded in the structure or, in the few formats without either of these (ACCDB, SQL, EML), by a network trained on footers.

Each recovered file receives a **certainty seal**: `exact` (size known by the structure) or `uncertain` (estimated).

---

## ➕ Creating a new extension

Dejavu 2.0 learns new extensions **without touching the code**.

### Step 1 – Gather examples

Place about **1,000 files** of the new extension in the folder `~/dejavu.2.0/extensoes_novas/<extension>/`.
Example for Photoshop files:

```bash
mkdir -p ~/dejavu.2.0/extensoes_novas/psd
cp /path/to/your/files/*.psd ~/dejavu.2.0/extensoes_novas/psd/
```

### Step 2 – Train

From the **Teach a new format** tab of the window (shown in **Developer** mode), or from the terminal:

```bash
dejavu new-extension psd
```

If the examples do not start with the same bytes, provide the signature in hexadecimal:

```bash
dejavu new-extension psd --signature "38 42 50 53"
```

### Step 3 – Automatic approval

The tool learns the magic number and the end of the format, trains the networks and tests on
**1/3 of the examples left out of training**.

| Result | What happens |
|---|---|
| Recovery **and** header/footer F1 **≥ 80%** | ✅ Approved: the extension enters the program on its own (50 → 51) |
| Below 80% | ❌ Rejected: the program stays as it was and explains the reason |

### Manage your extensions

```bash
dejavu new-extension --list          # lists the ones you created
dejavu new-extension psd --remove     # removes one
```

A complete step-by-step guide, with photos, comes inside the installation, in the folder
**`PASSO A PASSO PARA CRIAR UMA NOVA EXTENSÃO`** (in Portuguese).

---

## 📊 Results

Only **byte-for-byte identical** files to the original count as recovered (SHA-256).

| Test | **Dejavu 2.0** | PhotoRec | Foremost |
|---|:---:|:---:|:---:|
| 50,000 files, 50 extensions | **99.96%** | 77.52% | 29.92% |
| Blind test: 5,080 real files never seen in training | **95.22%** | 66.00% | – |
| 8 GB image (version 1.0 scenario) | **15,751 of 15,758** | – | – |

Each tool was evaluated only on the extensions it declares to support.
The thesis test datasets **are not distributed**, because they contain real personal files.

### 🧪 Check it yourself

The installation includes the folder `imagem_teste_50`: a 326 MB FAT32 image with
**1,000 synthetic files** (20 of each of the 50 extensions, no personal data)
and the reference set with the SHA-256 of each file.

```bash
cd ~/dejavu.2.0
dejavu carve imagem_teste_50/disco_50_extensoes.dd -o ~/rec_50
dejavu audit ~/rec_50 --base imagem_teste_50/originais_50_extensoes
```

Measured result: **999 of 1,000 files identical byte for byte (99.90%)**, all 1,000
structurally intact, 50 of 50 extensions. The only one that doesn't match is an odd-sized TIFF,
which comes out with 1 extra byte (known limit, explained in
`imagem_teste_50/README.txt`). The file generators are in
`ferramentas/gerar_imagem_teste/`.

The installation and source code also bring a single smaller image with the same **50 extensions**:
`imagem_dd/imagemdd_50_extensoes.dd` (36 MB, **150 synthetic files**, 3 of each
extension, on a FAT32 disk formatted after being written), with the originals in
`auditoria/imagemdd_50_extensoes`:

```bash
cd ~/dejavu.2.0
dejavu carve imagem_dd/imagemdd_50_extensoes.dd -o ~/rec_demo
dejavu audit ~/rec_demo --base auditoria/imagemdd_50_extensoes
```

Measured result: **149 of 150 identical byte for byte (99.33%)**, 50 of 50 extensions, in
9 seconds; the one that doesn't match is the same odd-sized TIFF case. With the `.deb` package,
the command is `dejavu-forensics` instead of `dejavu`.

---

## 🗑️ Uninstall

```bash
bash ~/dejavu.2.0/DESINSTALAR.sh
```

Your recovered files are not touched.

---

## 🛠️ Common problems

| Problem | Solution |
|---|---|
| `dejavu: command not found` | Open a **new** terminal, or run `source ~/.bashrc` |
| `The file is incomplete or altered` | The download was interrupted: download the `.run` again |
| `Permission denied` on `/dev/sdb1` | Use `sudo ~/.local/bin/dejavu carve ...` or work on an image |
| The window does not open in WSL | Start the graphical session first: `kex --win -m` |
| Installation failed | Read `~/dejavu.2.0/instalacao.log` and run the installer again |

---

## 📚 How to cite

```
BEZERRA, Islan Amorim. Dejavu Forensics: version 2.0. 2026.
Available at: https://github.com/IslanAmorim/dejavu_forensics_2.0
```

## 📄 License

MIT – see [`LICENSE.txt`](LICENSE.txt).

<p align="center"><sub>Dejavu Forensics © 2026 Islan Amorim Bezerra</sub></p>

<p align="center">
  <img src="assets/logo.png" alt="Dejavu Forensics" width="220">
</p>

<h1 align="center">Dejavu Forensics 2.0</h1>

<p align="center">
  <b>Recuperação forense de arquivos apagados e formatados em 50 extensões</b><br>
  Número mágico + estrutura interna do formato + aprendizado de máquina
</p>

<p align="center">
  <img src="https://img.shields.io/badge/vers%C3%A3o-2.0-1f6feb" alt="versão 2.0">
  <img src="https://img.shields.io/badge/extens%C3%B5es-50-2ea44f" alt="50 extensões">
  <img src="https://img.shields.io/badge/plataforma-Kali%20Linux-557C94?logo=kalilinux&logoColor=white" alt="Kali Linux">
  <img src="https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/licen%C3%A7a-MIT-lightgrey" alt="licença MIT">
</p>

<p align="center">
  <a href="#-início-rápido">Início rápido</a> •
  <a href="#-instalação-no-kali-linux">Instalação</a> •
  <a href="#-recuperando-arquivos">Recuperar arquivos</a> •
  <a href="#-extensões-suportadas-50">Extensões</a> •
  <a href="#-criando-uma-nova-extensão">Nova extensão</a> •
  <a href="#-resultados">Resultados</a>
</p>

---

## 📌 Sobre

O **Dejavu Forensics** é uma ferramenta de *data carving*: recupera arquivos de discos,
pendrives e imagens periciais **mesmo depois de apagados ou com o dispositivo formatado**,
sem depender do sistema de arquivos.

A versão 2.0 estende o [Dejavu Forensics 1.0](https://github.com/DejavuForensics/version-1.0)
(só JPEG e PNG) para **50 extensões** e traz:

- 🧠 **Recuperação guiada pela estrutura**: cada arquivo é aberto e fechado pelas regras do próprio formato, e o aprendizado de máquina confirma.
- 🖥️ **Interface gráfica** (`dejavu-gui`) além da linha de comando.
- 📦 **Instalador de um comando só** para o Kali Linux.
- ➕ **Novas extensões sem programar**: com 1.000 exemplos a ferramenta aprende o formato novo.
- 🧩 **Remontagem de fragmentados** e **resgate de arquivos sem cabeçalho**.

Desenvolvido por **Islan Amorim Bezerra**.

---

## 🚀 Início rápido

```bash
# 1. instalar (uma vez só)
bash dejavu_forensics_2.0.2.run

# 2. abrir um terminal NOVO e recuperar
mkdir -p ~/recuperados
dejavu carve evidencia.dd -o ~/recuperados -vv

# ou pela janela
dejavu-gui
```

---

## 🆚 Versão 1.0 × Versão 2.0

| | Versão 1.0 | **Versão 2.0** |
|---|:---:|:---:|
| Extensões | 2 (JPEG, PNG) | **50** |
| Linguagem | C | Python 3 |
| Onde o arquivo termina | Rodapé (número mágico) | Rodapé, **estrutura do formato** ou rede neural |
| Classificador | SVM | MLP (padrão) ou SVM |
| Arquivos fragmentados | – | ✅ `--remontar` |
| Arquivos sem cabeçalho | – | ✅ `--resgatar` |
| Interface | Terminal | Terminal **e** janela |
| Instalação | Compilar à mão (`make`) | **Um comando** |
| Extensão nova | Reescrever o código em C | ✅ `dejavu nova-extensao` |

---

## 💿 Instalação no Kali Linux

> Testado no Kali Linux 2026 (desktop e WSL2). Funciona também no Debian e no Ubuntu.

### O que você precisa

| Item | Necessário |
|---|---|
| Sistema | Kali Linux, Debian ou Ubuntu |
| Espaço | Cerca de 2 GB livres na pasta pessoal (instalação de 1 GB + o `.run` de cerca de 600 MB) |
| Internet | Só na primeira instalação (cerca de 70 MB de bibliotecas Python) |
| Senha | Só se faltar algum pacote Python no sistema |

### Passo 1 – Baixar

Baixe o **`dejavu_forensics_2.0.2.run`** na página
**[Releases](https://github.com/IslanAmorim/dejavu_forensics_2.0/releases)** e salve em `~/Downloads`.

Ou pelo terminal:

```bash
cd ~/Downloads
wget https://github.com/IslanAmorim/dejavu_forensics_2.0/releases/download/v2.0.2/dejavu_forensics_2.0.2.run
```

O SHA-256 do arquivo está na página do Release, para conferir com `sha256sum dejavu_forensics_2.0.2.run`.
O próprio instalador também confere o pacote antes de instalar.

### Passo 2 – Instalar

Abra um terminal (`Ctrl + Alt + T`):

```bash
cd ~/Downloads
bash dejavu_forensics_2.0.2.run
```

> ⚠️ **Não** use `sudo`. O instalador instala para o seu usuário e pede a senha sozinho, só se precisar.

O instalador mostra quatro etapas na tela:

| Etapa | O que faz |
|---|---|
| **1/4** Programas | Instala `python3`, `python3-venv` e `python3-tk` se faltarem |
| **2/4** Ambiente Python | Cria um ambiente isolado em `~/dejavu.2.0/.venv` |
| **3/4** Ícone | Cria os comandos `dejavu` e `dejavu-gui`, o ícone na Área de Trabalho e no menu |
| **4/4** Autoteste | Recupera um disco de teste formatado e confere cada arquivo por SHA-256 |

No fim aparece, em verde:

```
PRONTO. Dejavu Forensics 2.0 instalado: 50 formatos.
```

### Passo 3 – Abrir um terminal novo

Os comandos só existem nos terminais abertos **depois** da instalação. Confira:

```bash
dejavu --help
```

### O que foi instalado

```
~/dejavu.2.0/                        o programa
~/.local/bin/dejavu                  linha de comando
~/.local/bin/dejavu-gui              interface gráfica
~/Desktop/dejavu-forensics.desktop   ícone na Área de Trabalho
```

### Alternativa: pacote `.deb` (Kali, Debian e Ubuntu)

Instala para todos os usuários do computador e usa as bibliotecas do próprio sistema
(o `apt` instala `numpy`, `scipy` e `scikit-learn` se faltarem):

```bash
cd ~/Downloads
wget https://github.com/IslanAmorim/dejavu_forensics_2.0/releases/download/v2.0.2/dejavu-forensics_2.0.2-0kali1_all.deb
sudo apt install ./dejavu-forensics_2.0.2-0kali1_all.deb
```

No pacote, os comandos se chamam `dejavu-forensics` e `dejavu-forensics-gui` (no lugar de
`dejavu` e `dejavu-gui`); o resto é igual. Teste rápido com o disco de exemplo que vem junto:

```bash
dejavu-forensics carve /usr/share/doc/dejavu-forensics/examples/disco_de_teste.img -o ~/teste_dejavu
dejavu-forensics auditar ~/teste_dejavu --base /usr/share/doc/dejavu-forensics/examples/gabarito
```

As extensões que você criar ficam em `~/.local/share/dejavu-forensics`. Manual: `man dejavu-forensics`.
Para remover: `sudo apt remove dejavu-forensics`. A imagem única com as 50 extensões está no código-fonte e no `.run`
(`imagem_dd/imagemdd_50_extensoes.dd`, veja "Confira você mesmo"); a de 1.000 arquivos (326 MB) vem só no `.run`.

---

## 🔍 Recuperando arquivos

> 🛑 **Regra de ouro da perícia:** nunca grave a saída no mesmo disco que está sendo periciado. Sempre que puder, trabalhe numa imagem.

### 1. Identificar o dispositivo

```bash
lsblk
```

Exemplo: o pendrive é `/dev/sdb` e a partição dele é `/dev/sdb1`.

### 2. Gerar a imagem pericial (recomendado)

```bash
sudo dd if=/dev/sdb of=~/evidencia.dd bs=4M status=progress
sha256sum ~/evidencia.dd > ~/evidencia.dd.sha256
```

O arquivo `.sha256` prova depois que a imagem não foi alterada.

### 3. Recuperar

**Pela janela** – dê dois cliques no ícone **Dejavu Forensics 2.0** (ou digite `dejavu-gui`),
escolha a imagem, a pasta de saída e inicie.

**Pela linha de comando:**

```bash
mkdir -p ~/recuperados
dejavu carve ~/evidencia.dd -o ~/recuperados -vv
```

| Parte | Significado |
|---|---|
| `carve` | Recuperar arquivos |
| `~/evidencia.dd` | Imagem pericial (`.dd`, `.img`) ou dispositivo (`/dev/sdb1`) |
| `-o ~/recuperados` | Pasta de saída |
| `-vv` | Modo detalhado: mostra o progresso na tela |

### Exemplos comuns

```bash
# só algumas extensões
dejavu carve evidencia.dd -o saida -t JPEG,PNG,PDF,DOC

# só número mágico e estrutura, sem rede neural (mais rápido)
dejavu carve evidencia.dd -o saida --sem-ml

# tentar remontar fragmentados e resgatar arquivos sem cabeçalho
dejavu carve evidencia.dd -o saida --remontar --resgatar

# classificador SVM com atributos brutos, como na versão 1.0
dejavu carve evidencia.dd -o saida -t PNG --modelo svm --fex raw -vv

# ler direto do dispositivo (precisa de administrador)
sudo ~/.local/bin/dejavu carve /dev/sdb1 -o ~/recuperados -vv
```

Os arquivos recuperados ficam separados em **uma pasta por extensão** dentro da pasta de saída.

### Todas as opções do `dejavu carve`

| Opção | Descrição |
|---|---|
| `-o`, `--saida` | Pasta de saída (**obrigatória**) |
| `-t`, `--tipos` | Só estas extensões, separadas por vírgula: `DOC,XLS,JPEG` |
| `--modelo mlp\|svm` | Classificador (padrão `mlp`) |
| `--fex ext\|histo\|raw` | Extração de atributos (`histo` e `raw` são os da versão 1.0) |
| `--sem-ml` | Só número mágico e estrutura do formato |
| `--rodape` | Como fechar arquivos sem rodapé: `estrutura` (padrão), `sequencial`, `ml`, `evidencia`, `nenhum` |
| `--remontar` | Remonta arquivos fragmentados |
| `--resgatar` | Resgata arquivos sem cabeçalho nos clusters livres |
| `--limiar-resgate` | Confiança mínima no resgate (padrão `0.60`) |
| `--confianca` | Confiança mínima da rede para aceitar a decisão |
| `--offset` | Deslocamento da partição dentro da imagem, em bytes |
| `--cluster` | Tamanho do cluster, em bytes |
| `-vv` | Modo detalhado |

### Outros comandos

| Comando | Descrição |
|---|---|
| `dejavu-gui` | Abre a interface gráfica |
| `dejavu auditar <saida> --base <originais>` | Compara os recuperados com os originais por SHA-256 |
| `dejavu nova-extensao` | Ensina uma extensão nova à ferramenta |
| `dejavu nova-extensao --listar` | Lista as extensões que você criou |
| `dejavu <comando> --help` | Mostra todas as opções de um comando |

---

## 📂 Extensões suportadas (50)

| Categoria | Extensões | Qtd |
|---|---|:---:|
| 🖼️ **Imagem** | `JPEG` `PNG` `TIFF` `GIF` `BMP` `WEBP` `HEIC` | 7 |
| 📄 **Documento** | `PDF` `PS` `DOC` `ODT` `RTF` `EPUB` | 6 |
| 📊 **Planilha** | `XLS` `ODS` | 2 |
| 📽️ **Apresentação** | `PPT` `ODP` | 2 |
| 🗂️ **Office (outros)** | `PUB` `ONE` | 2 |
| ✉️ **E-mail, agenda e contato** | `EML` `MSG` `ICS` `VCF` | 4 |
| 🌐 **Marcação e texto** | `HTML` `XML` `KML` `SQL` | 4 |
| 🗄️ **Banco de dados** | `ACCDB` `SQLITE` | 2 |
| 🎵 **Áudio** | `WAV` `MP3` `M4A` | 3 |
| 🎬 **Vídeo** | `AVI` `MP4` `MOV` `MKV` `WEBM` | 5 |
| 🗜️ **Compactado** | `ZIP` `GZ` `XZ` `7Z` `RAR` | 5 |
| 📦 **Pacotes** | `JAR` `APK` `JEX` | 3 |
| 🖧 **Captura de rede** | `PCAP` `PCAPNG` | 2 |
| ⚙️ **Sistema** | `EXE` `LNK` `ISO` | 3 |
| | **Total** | **50** |

Formatos com o mesmo número mágico são separados pela estrutura interna:
`DOC` `XLS` `PPT` `PUB` `MSG` são todos contêineres OLE2, e `ODT` `ODS` `ODP` `EPUB` `JAR` `APK` `ZIP` são todos contêineres ZIP.

---

## ⚙️ Como funciona

O Dejavu lê o dispositivo **cluster por cluster**, ignorando o sistema de arquivos, e faz três perguntas:

```
 ┌───────────────┐     ┌──────────────────┐     ┌─────────────────┐     ┌──────────────┐
 │  Cluster lido │ ──▶ │ 1. Começa um     │ ──▶ │ 2. Qual         │ ──▶ │ 3. Onde      │
 │  do disco     │     │    arquivo aqui? │     │    extensão?    │     │    termina?  │
 └───────────────┘     │ número mágico +  │     │ estrutura       │     │ rodapé /     │
                       │ rede de cabeçalho│     │ interna         │     │ estrutura /  │
                       └──────────────────┘     └─────────────────┘     │ rede rodapé  │
                                                                         └──────────────┘
```

1. **Começa um arquivo aqui?** – o cabeçalho é achado pelo número mágico e confirmado por uma rede neural.
2. **Qual extensão exatamente?** – formatos que dividem o mesmo número mágico são separados pela leitura da estrutura interna.
3. **Onde termina?** – pelo rodapé (JPEG, PNG, PDF…), pelo tamanho gravado na estrutura ou, nos poucos formatos sem nenhum dos dois (ACCDB, SQL, EML), por uma rede treinada em rodapés.

Cada arquivo recuperado recebe um **selo de certeza**: `exato` (tamanho conhecido pela estrutura) ou `incerto` (estimado).

---

## ➕ Criando uma nova extensão

O Dejavu 2.0 aprende extensões novas **sem mexer no código**.

### Passo 1 – Reunir exemplos

Coloque cerca de **1.000 arquivos** da extensão nova na pasta `~/dejavu.2.0/extensoes_novas/<extensao>/`.
Exemplo para arquivos do Photoshop:

```bash
mkdir -p ~/dejavu.2.0/extensoes_novas/psd
cp /caminho/dos/seus/arquivos/*.psd ~/dejavu.2.0/extensoes_novas/psd/
```

### Passo 2 – Treinar

Pela aba **Desenvolvedor** da janela, ou pelo terminal:

```bash
dejavu nova-extensao psd
```

Se os exemplos não começarem pelos mesmos bytes, informe a assinatura em hexadecimal:

```bash
dejavu nova-extensao psd --assinatura "38 42 50 53"
```

### Passo 3 – Aprovação automática

A ferramenta aprende o número mágico e o fim do formato, treina as redes e testa em
**1/3 dos exemplos que ficaram fora do treino**.

| Resultado | O que acontece |
|---|---|
| Recuperação **e** F1 de cabeçalho/rodapé **≥ 80%** | ✅ Aprovada: a extensão entra sozinha no programa (50 → 51) |
| Abaixo de 80% | ❌ Reprovada: o programa fica como estava e explica o motivo |

### Gerenciar as suas extensões

```bash
dejavu nova-extensao --listar          # lista as que você criou
dejavu nova-extensao psd --remover     # remove uma
```

Um passo a passo completo, com fotos, vem dentro da instalação, na pasta
**`PASSO A PASSO PARA CRIAR UMA NOVA EXTENSÃO`**.

---

## 📊 Resultados

Só conta como recuperado o arquivo **idêntico byte a byte** ao original (SHA-256).

| Teste | **Dejavu 2.0** | PhotoRec | Foremost |
|---|:---:|:---:|:---:|
| 50.000 arquivos, 50 extensões | **99,96%** | 77,52% | 29,92% |
| Teste cego: 5.080 arquivos reais nunca vistos no treino | **95,22%** | 66,00% | – |
| Imagem de 8 GB (cenário da versão 1.0) | **15.751 de 15.758** | – | – |

Cada ferramenta foi avaliada só nas extensões que ela declara suportar.
As bases de teste da tese **não são distribuídas**, porque contêm arquivos pessoais reais.

### 🧪 Confira você mesmo

A instalação traz a pasta `imagem_teste_50`: uma imagem FAT32 de 326 MB com
**1.000 arquivos sintéticos** (20 de cada uma das 50 extensões, sem nenhum dado pessoal)
e o gabarito com o SHA-256 de cada arquivo.

```bash
cd ~/dejavu.2.0
dejavu carve imagem_teste_50/disco_50_extensoes.dd -o ~/rec_50
dejavu auditar ~/rec_50 --base imagem_teste_50/originais_50_extensoes
```

Resultado medido: **999 de 1.000 arquivos idênticos byte a byte (99,90%)**, os 1.000
estruturalmente íntegros, 50 de 50 extensões. O único que não confere é um TIFF de
tamanho ímpar, que sai com 1 byte a mais (limite conhecido, explicado em
`imagem_teste_50/LEIA-ME.txt`). Os geradores dos arquivos estão em
`ferramentas/gerar_imagem_teste/`.

A instalação e o código-fonte trazem também uma imagem única e menor com as mesmas **50 extensões**:
`imagem_dd/imagemdd_50_extensoes.dd` (36 MB, **150 arquivos sintéticos**, 3 de cada
extensão, num disco FAT32 formatado depois de gravado), com os originais em
`auditoria/imagemdd_50_extensoes`:

```bash
cd ~/dejavu.2.0
dejavu carve imagem_dd/imagemdd_50_extensoes.dd -o ~/rec_demo
dejavu auditar ~/rec_demo --base auditoria/imagemdd_50_extensoes
```

Resultado medido: **149 de 150 idênticos byte a byte (99,33%)**, 50 de 50 extensões, em
9 segundos; o que não confere é o mesmo caso do TIFF de tamanho ímpar. Com o pacote `.deb`,
o comando é `dejavu-forensics` no lugar de `dejavu`.

---

## 🗑️ Desinstalar

```bash
bash ~/dejavu.2.0/DESINSTALAR.sh
```

Os seus arquivos recuperados não são tocados.

---

## 🛠️ Problemas comuns

| Problema | Solução |
|---|---|
| `dejavu: command not found` | Abra um terminal **novo**, ou rode `source ~/.bashrc` |
| `O arquivo chegou incompleto ou alterado` | O download foi interrompido: baixe o `.run` de novo |
| `Permission denied` em `/dev/sdb1` | Use `sudo ~/.local/bin/dejavu carve ...` ou trabalhe numa imagem |
| A janela não abre no WSL | Inicie a sessão gráfica antes: `kex --win -m` |
| Um falso positivo ao repetir um teste | Use uma pasta de saída **vazia** a cada recuperação |
| A instalação falhou | Leia `~/dejavu.2.0/instalacao.log` e rode o instalador de novo |

---

## 📚 Como citar

```
BEZERRA, Islan Amorim. Dejavu Forensics: versão 2.0. 2026.
Disponível em: https://github.com/IslanAmorim/dejavu_forensics_2.0
```

## 📄 Licença

MIT – veja [`LICENSE.txt`](LICENSE.txt).

<p align="center"><sub>Dejavu Forensics © 2026 Islan Amorim Bezerra</sub></p>

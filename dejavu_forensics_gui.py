"""
Dejavu Forensics 2.0 - interface grafica, em ingles e portugues.

A janela segue o caminho da pericia em quatro passos numerados: o que
analisar, que tipos recuperar, onde salvar e recuperar. Cada passo diz numa
frase o que faz; os parametros tecnicos ficam em "Opcoes avancadas",
recolhidas, e cada um se explica num balao ao parar o mouse em cima.

Dois modos, como antes:
  Usuario       -- os quatro passos. Cluster e offset vem do setor de boot
                   do proprio dispositivo; o modelo, do melhor treinado.
  Desenvolvedor -- abre os parametros, a base de referencia (auditoria
                   durante a recuperacao) e a aba de formatos novos.

O idioma segue o sistema e pode ser trocado na janela, que grava a escolha;
--lang en|pt vale so para esta execucao. Ver dejavu_forensics/idioma.py.

Diferenca de fundo em relacao ao dejavu.py da versao 1.0: la a interface
chamava um binario por extensao via subprocess. Aqui ha um motor unico,
chamado direto, e marcar as 50 extensoes custa uma varredura, nao cinquenta.

    python dejavu_forensics_gui.py [--lang en|pt]
"""

from __future__ import annotations

import ctypes
import os
import queue
import subprocess
import sys
import threading
import time
import webbrowser

# Chamado com o Python do sistema (sem numpy)? No Linux, troca para o .venv
# criado pelo INSTALAR.sh, em vez de quebrar com ModuleNotFoundError.
_VENV = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv")
if not getattr(sys, "frozen", False) and \
        os.path.exists(os.path.join(_VENV, "bin", "python")) and \
        os.path.realpath(sys.prefix) != os.path.realpath(_VENV):
    _PY = os.path.join(_VENV, "bin", "python")
    os.execv(_PY, [_PY, os.path.abspath(__file__)] + sys.argv[1:])

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from tkinter import font as tkfont

from dejavu_forensics import (__version__, audit, carver, delimitador,
                              extensoes, formats, idioma, organizar, resgate,
                              train)
from dejavu_forensics.idioma import N_, _

NOME = "Dejavu Forensics 2.0"
AUTOR = "Islan Amorim Bezerra"
CONTATOS = ("iab@ecomp.poli.br", "smll@ecomp.poli.br")
GITHUB = "https://github.com/IslanAmorim/dejavu_forensics_2.0"

if getattr(sys, "frozen", False):                 # empacotado com PyInstaller
    RAIZ = os.path.dirname(sys.executable)
else:
    RAIZ = extensoes._raiz()
PROGRAMA = os.path.dirname(os.path.abspath(__file__))
MODELOS = os.path.join(RAIZ, "modelos")
DADOS = os.path.join(RAIZ, "dados")

# Os 50 formatos por familia, para a escolha do passo 2. Formato aprendido
# depois, na aba de formatos novos, entra em "Outros formatos".
GRUPOS = (
    (N_("Documentos"), ("PDF", "DOC", "XLS", "PPT", "PUB", "ODT", "ODS",
                        "ODP", "RTF", "EPUB", "PS", "ONE")),
    (N_("Imagens"), ("JPEG", "PNG", "GIF", "BMP", "TIFF", "WEBP", "HEIC")),
    (N_("Áudio e vídeo"), ("MP3", "WAV", "M4A", "MP4", "MOV", "AVI", "MKV",
                           "WEBM")),
    (N_("Compactados e programas"), ("ZIP", "RAR", "7Z", "GZ", "XZ", "ISO",
                                     "APK", "JAR", "EXE")),
    (N_("E-mail e contatos"), ("EML", "MSG", "VCF", "ICS")),
    (N_("Dados, web e sistema"), ("SQLITE", "ACCDB", "SQL", "PCAP", "PCAPNG",
                                  "LNK", "HTML", "XML", "KML", "JEX")),
)
POR_LINHA = 5

AJUDA = (
    (N_("O que o Dejavu faz"),
     N_("O Dejavu procura arquivos dentro de uma imagem de disco, ou de um "
        "pendrive/HD, lendo o conteúdo de cada bloco, sem usar o sistema de "
        "arquivos. Por isso encontra arquivos apagados e até arquivos de "
        "discos formatados. Esse método se chama file carving.")),
    (N_("Os quatro passos"),
     N_("1. O que analisar: uma imagem .dd/.img (cópia bit a bit do disco) ou "
        "um dispositivo. O Dejavu só lê a origem; nada é alterado.\n"
        "2. Que tipos: deixe marcados os formatos que interessam. Menos tipos "
        "terminam mais rápido.\n"
        "3. Onde salvar: uma pasta vazia, de preferência em outro disco.\n"
        "4. Recuperar: o andamento aparece na barra. No fim, o resultado "
        "mostra quantos arquivos saíram e de que tipos.")),
    (N_("O que fica na pasta de saída"),
     N_("Uma pasta por tipo (PDF, JPEG...), com os arquivos renomeados pelo "
        "próprio SHA-256: o nome é a prova de integridade.\n"
        "_Duplicados: mesmo conteúdo de outro arquivo já recuperado.\n"
        "_Suspeitos: não fecham na própria estrutura (podem estar "
        "incompletos).\n"
        "_Fragmentados: remontados a partir de dois pedaços.\n"
        "_Sem_Cabecalho: achados pela rede neural, sem a assinatura do "
        "início.\n"
        "relatorio.txt: o resumo da recuperação.")),
    (N_("Conferir com os originais"),
     N_("Se você tem os arquivos originais, clique em “Conferir com os "
        "originais” depois de recuperar. O Dejavu calcula o SHA-256 de cada "
        "original e de cada arquivo recuperado e conta quantos originais "
        "saíram idênticos, byte a byte.")),
    (N_("Teste rápido"),
     N_("Clique em “Usar a demonstração” no passo 1 (quando o programa traz "
        "a imagem de teste) e depois em Recuperar arquivos. Em seguida, em "
        "“Conferir com os originais”, a pasta dos originais já vem sugerida. "
        "Na imagem de 50 formatos (150 arquivos), o esperado é 149 de 150 "
        "idênticos: o único diferente é um TIFF de tamanho ímpar, que sai com "
        "1 byte a mais. No disco de exemplo de 8 arquivos, 8 de 8.")),
    (N_("Opções avançadas"),
     N_("Ficam escondidas enquanto a “Recuperação automática” estiver "
        "marcada: o programa lê no próprio disco o tamanho do cluster e o "
        "offset e escolhe o melhor modelo treinado. Para ver cada ajuste com "
        "a explicação ao lado, clique em “Opções avançadas”; para mudá-los, "
        "desmarque a “Recuperação automática”. Mude à mão só se souber o que "
        "está fazendo: um cluster ou offset errado desalinha a leitura e "
        "arquivos deixam de ser achados, sem aviso.")),
    (N_("Modo Desenvolvedor"),
     N_("Permite conferir com uma base original durante a recuperação "
        "(tabela por formato e planilha auditoria.csv), sempre remonta "
        "fragmentados e resgata sem cabeçalho e abre a aba “Ensinar um "
        "formato novo”.")),
    (N_("Linha de comando"),
     N_("Tudo isto também funciona no terminal: veja dejavu-forensics --help "
        "(ou dejavu --help, na instalação pelo .run).")),
)

COR = {"destaque": "#1d4ed8", "destaque_ativo": "#1e40af", "dica": "#4b5563",
       "ok": "#15803d", "aviso": "#b45309", "erro": "#b91c1c",
       "cartao": "#e8eef7", "balao": "#fffbe6"}


def recurso(nome: str) -> str:
    """Caminho de um arquivo embutido, dentro ou fora do executavel."""
    base = getattr(sys, "_MEIPASS", PROGRAMA)
    caminho = os.path.join(base, nome)
    return caminho if os.path.exists(caminho) else os.path.join(RAIZ, nome)


def eh_administrador() -> bool:
    """Ler pendrive ou HD cru exige privilegio de administrador."""
    if os.name != "nt":
        return os.geteuid() == 0 if hasattr(os, "geteuid") else True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:                                   # noqa: BLE001
        return False


def listar_dispositivos() -> list[tuple[str, str]]:
    """(caminho, descricao) dos discos fisicos ligados na maquina."""
    if os.name != "nt":
        saida = []
        for nome in sorted(os.listdir("/dev")):
            if nome.startswith(("sd", "nvme", "mmcblk")) and not nome[-1].isdigit():
                saida.append((f"/dev/{nome}", nome))
        return saida
    ps = ("Get-CimInstance Win32_DiskDrive | "
          "ForEach-Object { \"$($_.DeviceID)|$($_.Model)|$($_.Size)\" }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=30,
                           creationflags=getattr(subprocess,
                                                 "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return []
    saida = []
    for linha in r.stdout.splitlines():
        partes = linha.strip().split("|")
        if len(partes) >= 3 and partes[0].startswith("\\\\.\\"):
            try:
                gb = int(partes[2]) / (1 << 30)
            except ValueError:
                gb = 0
            saida.append((partes[0], f"{partes[1].strip()}  ({gb:.1f} GB)"))
    return saida


def demonstracao() -> tuple[str, str] | None:
    """A imagem de teste que acompanha o programa e a pasta dos originais."""
    pares = []
    for base in dict.fromkeys((RAIZ, PROGRAMA)):
        pares.append((os.path.join(base, "imagem_dd", "imagemdd_50_extensoes.dd"),
                      os.path.join(base, "auditoria", "imagemdd_50_extensoes")))
    exemplos = "/usr/share/doc/dejavu-forensics/examples"     # pacote .deb
    pares.append((os.path.join(exemplos, "disco_de_teste.img"),
                  os.path.join(exemplos, "gabarito")))
    for base in dict.fromkeys((RAIZ, PROGRAMA)):
        pares.append((os.path.join(base, "disco_de_teste.img"),
                      os.path.join(base, "gabarito")))
    for imagem, originais in pares:
        if os.path.isfile(imagem) and os.path.isdir(originais):
            return imagem, originais
    return None


def pasta_livre(base: str) -> str:
    """base, ou base_2, base_3... a primeira que nao existe ou esta vazia."""
    candidata, n = base, 1
    while os.path.isdir(candidata) and os.listdir(candidata):
        n += 1
        candidata = f"{base}_{n}"
    return candidata


def porcento(valor: float, casas: int = 1) -> str:
    texto = f"{valor:.{casas}f}%"
    return texto.replace(".", ",") if idioma.atual() == "pt" else texto


class Dica:
    """Balao de ajuda que aparece ao parar o mouse sobre um controle."""

    def __init__(self, widget, texto: str):
        self.widget, self.texto, self.janela = widget, texto, None
        widget.bind("<Enter>", self._mostrar, add="+")
        widget.bind("<Leave>", self._esconder, add="+")
        widget.bind("<ButtonPress>", self._esconder, add="+")

    def _mostrar(self, _e=None):
        if self.janela is not None or not self.texto:
            return
        x = self.widget.winfo_rootx() + 12
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.janela = tk.Toplevel(self.widget)
        self.janela.wm_overrideredirect(True)
        self.janela.wm_geometry(f"+{x}+{y}")
        tk.Label(self.janela, text=self.texto, justify="left",
                 background=COR["balao"], relief="solid", borderwidth=1,
                 wraplength=380, padx=8, pady=5).pack()

    def _esconder(self, _e=None):
        if self.janela is not None:
            self.janela.destroy()
            self.janela = None


class PainelRolavel(ttk.Frame):
    """Area com barra de rolagem vertical: nada fica fora de alcance numa
    tela pequena. A roda do mouse e tratada pela App (ver App._rolar)."""

    def __init__(self, pai, fundo: str):
        super().__init__(pai)
        self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0,
                                background=fundo, yscrollincrement=20)
        barra = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.interior = ttk.Frame(self.canvas)
        janela = self.canvas.create_window((0, 0), window=self.interior,
                                           anchor="nw")
        self.interior.bind("<Configure>", lambda _e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            janela, width=e.width))

    def rolar(self, e):
        if self.canvas.yview() == (0.0, 1.0):        # tudo cabe: nao rola
            return
        if getattr(e, "num", None) == 4:
            passos = -3
        elif getattr(e, "num", None) == 5:
            passos = 3
        else:
            passos = -3 if e.delta > 0 else 3
        self.canvas.yview_scroll(passos, "units")

    def ir_ao_fim(self):
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)


class App:
    def __init__(self, root):
        self.root = root
        root.title(NOME)
        root.geometry("1000x800")
        root.minsize(860, 520)
        self._estilos()
        self._icone()

        self.fila = queue.Queue()
        self.rodando = False
        self._carver = None          # varredura em andamento (barra de progresso)
        self._pos = 0
        self._total = 1
        self._fase = ""
        self._resultado = None       # guardados para redesenhar ao trocar o idioma
        self._conferencia = None
        self._status_ext = ("", None)
        self._avancadas_abertas = False
        self._registro_aberto = False
        self._texto_log = ""
        self._demo = demonstracao()
        self._originais = self._demo[1] if self._demo else ""

        self.modo = tk.StringVar(value="recuperacao")
        self.imagem = tk.StringVar()
        self.saida = tk.StringVar()
        self.base = tk.StringVar()
        self.automatico = tk.BooleanVar(value=True)
        self.fex = tk.StringVar(value="ext")
        self.modelo = tk.StringVar(value="mlp")
        self.rodape = tk.StringVar(value="estrutura")
        self.sem_ml = tk.BooleanVar(value=False)
        self.resgatar = tk.BooleanVar(value=False)
        self.remontar = tk.BooleanVar(value=False)
        self.confirmar_cxc = tk.BooleanVar(value=False)
        self.cluster = tk.IntVar(value=carver.CLUSTER)
        self.offset = tk.IntVar(value=0)
        self.tipos: dict[str, tk.BooleanVar] = {}
        self.nova_ext = tk.StringVar()
        self.var_idioma = tk.StringVar(value=idioma.IDIOMAS[idioma.atual()])

        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            root.bind_all(evento, self._rolar, add="+")
        self._montar()
        self._aplicar_modo()
        self.root.after(120, self._drenar)

    # ---------------------------------------------------------------- visual
    def _estilos(self):
        st = ttk.Style(self.root)
        if os.name != "nt" and "clam" in st.theme_names():
            st.theme_use("clam")
        base = tkfont.nametofont("TkDefaultFont")
        base.configure(size=10)
        tkfont.nametofont("TkTextFont").configure(size=10)
        self.f_titulo = base.copy()
        self.f_titulo.configure(size=17, weight="bold")
        self.f_passo = base.copy()
        self.f_passo.configure(size=11, weight="bold")
        self.f_negrito = base.copy()
        self.f_negrito.configure(weight="bold")
        self.f_numero = base.copy()
        self.f_numero.configure(size=18, weight="bold")
        self.f_mono = tkfont.nametofont("TkFixedFont").copy()
        self.f_mono.configure(size=9)
        self.fundo = st.lookup("TFrame", "background") or "#dcdad5"
        st.configure("Titulo.TLabel", font=self.f_titulo)
        st.configure("Passo.TLabel", font=self.f_passo)
        st.configure("Grupo.TLabel", font=self.f_negrito)
        st.configure("Negrito.TCheckbutton", font=self.f_negrito)
        st.configure("Dica.TLabel", foreground=COR["dica"])
        st.configure("Ok.TLabel", foreground=COR["ok"])
        st.configure("TNotebook.Tab", padding=(14, 5))
        st.configure("Link.Toolbutton", foreground=COR["destaque"])
        st.configure("Destaque.TButton", font=self.f_negrito, padding=(18, 7))
        # Botao colorido so nos temas que aceitam cor; nos nativos do Windows
        # e do macOS a cor de fundo e ignorada e o texto branco sumiria.
        if st.theme_use() not in ("vista", "xpnative", "winnative", "aqua"):
            st.configure("Destaque.TButton", foreground="white",
                         background=COR["destaque"])
            st.map("Destaque.TButton",
                   background=[("disabled", "#9ca3af"),
                               ("active", COR["destaque_ativo"])],
                   foreground=[("disabled", "#f3f4f6")])
            # No clam a barra cheia e cinza-claro, quase da cor do fundo:
            # parece vazia mesmo em 100%.
            st.configure("Horizontal.TProgressbar", background=COR["destaque"],
                         lightcolor=COR["destaque"], darkcolor=COR["destaque"],
                         troughcolor="#e5e7eb", bordercolor="#9ca3af")

    def _icone(self):
        self.logo = self.logo_peq = None
        try:
            self.root.iconbitmap(recurso("dejavu.ico"))
        except (tk.TclError, OSError):
            pass
        try:
            self.logo = tk.PhotoImage(file=recurso("logo.png"))
            self.root.iconphoto(True, self.logo)
            fator = max(1, -(-self.logo.width() // 84))
            self.logo_peq = self.logo.subsample(fator) if fator > 1 else self.logo
        except (tk.TclError, OSError):
            self.logo = self.logo_peq = None

    def _montar(self):
        self._cabecalho()
        ttk.Separator(self.root, orient="horizontal").pack(fill="x", padx=10)
        self._montar_registro()          # antes das abas: fica embaixo
        self.abas = ttk.Notebook(self.root)
        self.abas.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self.aba_recuperar = ttk.Frame(self.abas)
        self.aba_ensinar = PainelRolavel(self.abas, self.fundo)
        self.aba_sobre = PainelRolavel(self.abas, self.fundo)
        self.abas.add(self.aba_recuperar, text=_("Recuperar arquivos"))
        self.abas.add(self.aba_ensinar, text=_("Ensinar um formato novo"))
        self.abas.add(self.aba_sobre, text=_("Sobre"))
        self._montar_recuperar(self.aba_recuperar)
        self._montar_ensinar(self.aba_ensinar.interior)
        self._montar_sobre(self.aba_sobre.interior)
        self._aplicar_automatico()
        if self._resultado:
            self._mostrar_resultado(self._resultado)

    def _cabecalho(self):
        topo = ttk.Frame(self.root, padding=(12, 10, 12, 8))
        topo.pack(fill="x")
        if self.logo_peq is not None:
            ttk.Label(topo, image=self.logo_peq).pack(side="left", padx=(0, 12))
        direita = ttk.Frame(topo)
        direita.pack(side="right", anchor="ne")
        titulo = ttk.Frame(topo)
        titulo.pack(side="left", fill="x", expand=True)
        ttk.Label(titulo, text=NOME, style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(titulo, style="Dica.TLabel", wraplength=480, justify="left",
                  text=_("Recupera arquivos apagados de imagens de disco e de "
                         "dispositivos, sem depender do sistema de arquivos.")
                  ).pack(anchor="w")
        ttk.Label(titulo, style="Dica.TLabel",
                  text=_("Desenvolvido por {autor}", autor=AUTOR)).pack(anchor="w")

        linha = ttk.Frame(direita)
        linha.pack(anchor="e")
        ttk.Label(linha, text="Idioma / Language:").pack(side="left")
        self.cb_idioma = ttk.Combobox(linha, textvariable=self.var_idioma,
                                      values=list(idioma.IDIOMAS.values()),
                                      state="readonly", width=11)
        self.cb_idioma.pack(side="left", padx=(6, 8))
        self.cb_idioma.bind("<<ComboboxSelected>>", self._trocar_idioma)
        ttk.Button(linha, text=_("Ajuda"), command=self._ajuda).pack(side="left")
        modos = ttk.Frame(direita)
        modos.pack(anchor="e", pady=(8, 0))
        ttk.Label(modos, text=_("Modo:")).pack(side="left")
        r1 = ttk.Radiobutton(modos, text=_("Usuário"), value="recuperacao",
                             variable=self.modo, command=self._aplicar_modo)
        r1.pack(side="left", padx=(6, 0))
        r2 = ttk.Radiobutton(modos, text=_("Desenvolvedor"), value="pesquisa",
                             variable=self.modo, command=self._aplicar_modo)
        r2.pack(side="left", padx=(8, 0))
        Dica(r1, _("Os quatro passos, com os ajustes automáticos. Para quem "
                   "quer recuperar arquivos."))
        Dica(r2, _("Mostra a conferência com uma base original durante a "
                   "recuperação e a aba para ensinar formatos novos. Remonta "
                   "fragmentados e resgata sem cabeçalho sempre."))

    def _bola(self, pai, numero: int):
        """O numero do passo num circulo azul."""
        bola = tk.Canvas(pai, width=28, height=28, highlightthickness=0, bd=0,
                         background=self.fundo)
        bola.create_oval(2, 2, 26, 26, fill=COR["destaque"], outline="")
        bola.create_text(14, 14, text=str(numero), fill="white",
                         font=self.f_negrito)
        return bola

    def _passo(self, pai, numero: int, titulo: str, dica: str = ""):
        """Quadro de um passo, com o numero num circulo e uma frase de ajuda."""
        quadro = ttk.LabelFrame(pai, padding=(12, 2, 12, 10))
        cab = ttk.Frame(quadro)
        self._bola(cab, numero).pack(side="left")
        ttk.Label(cab, text=titulo, style="Passo.TLabel").pack(side="left",
                                                               padx=(8, 0))
        quadro.configure(labelwidget=cab)
        quadro.pack(fill="x", padx=12, pady=(8, 2))
        if dica:
            self._texto(quadro, dica).pack(fill="x", pady=(2, 8))
        return quadro

    def _texto(self, pai, texto: str, estilo: str = "Dica.TLabel"):
        """Rotulo de varias linhas que acompanha a largura do quadro."""
        rot = ttk.Label(pai, text=texto, style=estilo, justify="left",
                        wraplength=760)
        rot.bind("<Configure>", lambda e: rot.configure(
            wraplength=max(240, e.width - 4)))
        return rot

    # ------------------------------------------------------- aba recuperar
    def _montar_recuperar(self, aba):
        # O passo 4 fica numa barra fixa embaixo da aba: o botao principal e
        # o andamento estao sempre a vista, sem precisar rolar a tela.
        barra = ttk.Frame(aba, padding=(14, 8, 14, 8))
        barra.pack(side="bottom", fill="x")
        ttk.Separator(aba, orient="horizontal").pack(side="bottom", fill="x")
        self.painel = PainelRolavel(aba, self.fundo)
        self.painel.pack(fill="both", expand=True)
        corpo = self.painel.interior

        p = self._passo(corpo, 1, _("O que analisar"), _(
            "Escolha uma imagem de disco (.dd, .img, .raw ou .001: uma cópia "
            "bit a bit do disco) ou um pendrive/HD ligado ao computador. O "
            "Dejavu só lê: nada é alterado na origem."))
        linha = ttk.Frame(p)
        linha.pack(fill="x")
        ttk.Entry(linha, textvariable=self.imagem).pack(side="left", fill="x",
                                                        expand=True)
        ttk.Button(linha, text=_("Imagem de disco…"),
                   command=self._escolher_imagem).pack(side="left", padx=(8, 0))
        b = ttk.Button(linha, text=_("Pendrive / HD…"),
                       command=self._escolher_dispositivo)
        b.pack(side="left", padx=(6, 0))
        Dica(b, _("Lê o dispositivo direto. Exige rodar o programa como "
                  "administrador (root)."))
        if self._demo:
            d = ttk.Frame(p)
            d.pack(fill="x", pady=(8, 0))
            ttk.Label(d, style="Dica.TLabel", text=_(
                "Primeira vez? Teste com a imagem de demonstração que vem com "
                "o programa.")).pack(side="left")
            b = ttk.Button(d, text=_("Usar a demonstração"),
                           command=self._usar_demo)
            b.pack(side="left", padx=(8, 0))
            Dica(b, self._demo[0])

        p = self._passo(corpo, 2, _("Que tipos de arquivo recuperar"), _(
            "Todos vêm marcados. Desmarque o que não interessa: menos tipos "
            "terminam mais rápido."))
        self.quadro_tipos = ttk.Frame(p)
        self.quadro_tipos.pack(fill="x")
        self._montar_tipos()

        p = self._passo(corpo, 3, _("Onde salvar"), _(
            "Escolha uma pasta vazia, de preferência em outro disco. Nunca "
            "salve no disco que está sendo analisado: isso apagaria justamente "
            "o que se quer recuperar."))
        linha = ttk.Frame(p)
        linha.pack(fill="x")
        ttk.Entry(linha, textvariable=self.saida).pack(side="left", fill="x",
                                                       expand=True)
        ttk.Button(linha, text=_("Escolher pasta…"),
                   command=lambda: self._escolher_pasta(self.saida)).pack(
            side="left", padx=(8, 0))
        self.linha_base = ttk.Frame(p)
        ttk.Label(self.linha_base, text=_(
            "Base original para conferir durante a recuperação (opcional):")
        ).pack(anchor="w", pady=(10, 2))
        lb = ttk.Frame(self.linha_base)
        lb.pack(fill="x")
        ttk.Entry(lb, textvariable=self.base).pack(side="left", fill="x",
                                                   expand=True)
        ttk.Button(lb, text=_("Escolher pasta…"),
                   command=lambda: self._escolher_pasta(self.base)).pack(
            side="left", padx=(8, 0))

        q = ttk.Frame(corpo, padding=(14, 12, 12, 0))
        q.pack(fill="x")
        # A vista so ficam a caixa e o link. Desmarcar a caixa abre o painel
        # ja destravado; o link so mostra o painel.
        topo = ttk.Frame(q)
        topo.pack(fill="x")
        self.chk_auto = ttk.Checkbutton(
            topo, text=_("Recuperação automática (recomendado)"),
            style="Negrito.TCheckbutton", variable=self.automatico,
            command=self._clicar_automatico)
        self.chk_auto.pack(side="left")
        self.btn_avancadas = ttk.Button(topo, style="Link.Toolbutton",
                                        command=self._alternar_avancadas)
        self.btn_avancadas.pack(side="left", padx=(28, 0))
        self._texto(q, _(
            "Deixe marcada: o programa lê o disco e escolhe sozinho os ajustes "
            "técnicos. Desmarque só se quiser ajustar à mão.")).pack(
            fill="x", padx=(24, 0))
        # Moldura simples: o LabelFrame sem titulo deixava uma faixa vazia
        # entre o botao e o conteudo.
        self.quadro_params = ttk.Frame(q, padding=(12, 2, 12, 10),
                                       relief="groove", borderwidth=2)
        self._montar_avancadas(self.quadro_params)
        self._ajustar_avancadas()

        self._bola(barra, 4).pack(side="left")
        self.btn = ttk.Button(barra, text="▶  " + _("Recuperar arquivos"),
                              style="Destaque.TButton", command=self._executar)
        self.btn.pack(side="left", padx=(10, 0))
        Dica(self.btn, _("Leva de segundos a horas, conforme o tamanho da "
                         "origem. O andamento aparece na barra."))
        caixa = ttk.Frame(barra)
        caixa.pack(side="left", fill="x", expand=True, padx=(14, 0))
        self.lbl_estado = ttk.Label(caixa, text=_("Pronto para começar."),
                                    style="Dica.TLabel")
        self.lbl_estado.pack(anchor="w")
        self.progresso = ttk.Progressbar(caixa, mode="determinate", maximum=100)
        self.progresso.pack(fill="x", pady=(4, 0))

        self.quadro_resultado = ttk.LabelFrame(corpo, padding=(12, 4, 12, 10))
        cab = ttk.Label(self.quadro_resultado, text="✔  " + _("Resultado"),
                        style="Passo.TLabel")
        self.quadro_resultado.configure(labelwidget=cab)
        ttk.Frame(corpo, height=12).pack(side="bottom")

    def _montar_tipos(self):
        """(Re)cria as caixas de tipo -- inclusive formatos recem-aprovados."""
        q = self.quadro_tipos
        for w in q.winfo_children():
            w.destroy()
        for cls in formats.CLASSES:
            if cls not in self.tipos:
                v = tk.BooleanVar(value=True)
                v.trace_add("write", lambda *_a: self._contar_tipos())
                self.tipos[cls] = v
        vistos, grupos = set(), []
        for nome, tipos in GRUPOS:
            presentes = [t for t in tipos if t in formats.CLASSES]
            vistos.update(presentes)
            if presentes:
                grupos.append((_(nome), presentes))
        outros = [c for c in formats.CLASSES if c not in vistos]
        if outros:
            grupos.append((_("Outros formatos"), outros))
        for i, (nome, tipos) in enumerate(grupos):
            g = ttk.Frame(q, padding=(0, 4, 18, 6))
            g.grid(row=i // 2, column=i % 2, sticky="nw")
            cab = ttk.Frame(g)
            cab.grid(row=0, column=0, columnspan=POR_LINHA, sticky="w")
            ttk.Label(cab, text=f"{nome} ({len(tipos)})",
                      style="Grupo.TLabel").pack(side="left")
            ttk.Button(cab, text=_("todos"), style="Link.Toolbutton",
                       command=lambda t=tipos: self._marcar(True, t)).pack(
                side="left", padx=(8, 0))
            ttk.Button(cab, text=_("nenhum"), style="Link.Toolbutton",
                       command=lambda t=tipos: self._marcar(False, t)).pack(
                side="left")
            for j, cls in enumerate(tipos):
                ttk.Checkbutton(g, text=cls, variable=self.tipos[cls]).grid(
                    row=1 + j // POR_LINHA, column=j % POR_LINHA, sticky="w",
                    padx=(0, 12), pady=1)
        q.columnconfigure(0, weight=1)
        q.columnconfigure(1, weight=1)
        rodape = ttk.Frame(q)
        rodape.grid(row=(len(grupos) + 1) // 2, column=0, columnspan=2,
                    sticky="w", pady=(8, 0))
        ttk.Button(rodape, text=_("Marcar todos"),
                   command=lambda: self._marcar(True)).pack(side="left")
        ttk.Button(rodape, text=_("Desmarcar todos"),
                   command=lambda: self._marcar(False)).pack(side="left",
                                                             padx=(6, 0))
        self.lbl_tipos = ttk.Label(rodape, style="Dica.TLabel")
        self.lbl_tipos.pack(side="left", padx=(12, 0))
        self._contar_tipos()

    def _contar_tipos(self):
        n = sum(1 for c, v in self.tipos.items() if c in formats.CLASSES and v.get())
        try:
            self.lbl_tipos.config(text=_("{n} de {t} tipos marcados", n=n,
                                         t=len(formats.CLASSES)))
        except (AttributeError, tk.TclError):
            pass

    def _montar_avancadas(self, q):
        """Cada ajuste com a explicacao escrita ao lado: quem abre este painel
        quer entender o que cada um faz, nao adivinhar pelo nome."""
        q.columnconfigure(1, weight=1)
        self.manuais = []            # travados enquanto a escolha e automatica
        linha = [0]

        def grupo(titulo):
            ttk.Label(q, text=titulo, style="Grupo.TLabel").grid(
                row=linha[0], column=0, columnspan=2, sticky="w", pady=(14, 2))
            linha[0] += 1

        def item(controle, explicacao):
            controle.grid(row=linha[0], column=0, sticky="nw", padx=(0, 18),
                          pady=4)
            explicacao.grid(row=linha[0], column=1, sticky="ew", pady=4)
            linha[0] += 1

        def campo(rotulo, var, valores=None, largura=10):
            f = ttk.Frame(q)
            ttk.Label(f, text=rotulo).pack(side="left")
            if valores is None:
                w = ttk.Entry(f, textvariable=var, width=largura)
            else:
                w = ttk.Combobox(f, textvariable=var, width=largura,
                                 state="readonly", values=list(valores))
            w.pack(side="left", padx=(6, 0))
            self.manuais.append(w)
            return f, w

        auto = ttk.Frame(q)
        auto.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        linha[0] = 1
        self.lbl_auto = ttk.Label(auto, text="", style="Ok.TLabel")
        self.lbl_auto.pack(anchor="w")
        self._texto(auto, _(
            "Com a “Recuperação automática” marcada, o programa lê no setor de "
            "boot do disco o tamanho do cluster e o offset (reconhece NTFS, "
            "FAT16 e FAT32), escolhe o modelo treinado com a melhor acurácia "
            "(entre parênteses, a acurácia média na validação cruzada) e usa o "
            "rodapé “estrutura”. Esses ajustes ficam travados; para mudá-los, "
            "desmarque a caixa. As etapas extras ficam livres nos dois "
            "casos.")).pack(fill="x")

        disp = train.configuracoes_disponiveis(MODELOS)
        fex_ok = sorted({c["fex"] for c in disp}) or ["ext"]
        mod_ok = sorted({c["modelo"] for c in disp}) or ["mlp"]
        if self.fex.get() not in fex_ok:
            self.fex.set(fex_ok[0])
        if self.modelo.get() not in mod_ok:
            self.modelo.set(mod_ok[0])

        grupo(_("Como o tipo de cada arquivo é reconhecido"))
        f, w = campo(_("Modelo:"), self.modelo, mod_ok, 7)
        # Escolher um modelo implica querer o aprendizado ligado.
        w.bind("<<ComboboxSelected>>", lambda _e: self.sem_ml.set(False))
        item(f, self._texto(q, _(
            "Dá o tipo provável quando a assinatura não basta: um contêiner "
            "OLE2 pode ser DOC, XLS, PPT, MSG ou PUB; um ZIP pode ser "
            "documento do Office ou do LibreOffice; um texto pode ser SQL ou "
            "EML. mlp: rede neural (padrão). svm: os SVM do Dejavu 1.0, classe "
            "× contraclasse sobre o histograma. Depois, a estrutura interna do "
            "arquivo dá a palavra final quando consegue.")))
        f, _w = campo(_("Extração (-fex):"), self.fex, fex_ok, 7)
        item(f, self._texto(q, _(
            "O que a rede mlp lê de cada cluster. ext (padrão, criado nesta "
            "tese): o histograma normalizado dos 256 valores de byte mais 10 "
            "medidas, como entropia, texto imprimível e sequências de zeros. "
            "histo: as 256 contagens cruas, como no Dejavu 1.0. raw: os "
            "primeiros 512 bytes do cluster, como no Dejavu 1.0. Só aparecem "
            "os modos com modelo treinado.")))
        w = ttk.Checkbutton(q, text=_("Sem machine learning"),
                            variable=self.sem_ml)
        self.manuais.append(w)
        item(w, self._texto(q, _(
            "Desliga as redes: o tipo sai só da assinatura e da estrutura "
            "interna do arquivo. Serve para comparar resultados. Sem modelo "
            "treinado, a recuperação automática liga esta opção sozinha.")))

        grupo(_("Onde termina o arquivo, quando o formato não diz"))
        f, _w = campo(_("Rodapé:"), self.rodape, ("estrutura", "sequencial",
                                                   "ml", "evidencia", "nenhum"))
        item(f, self._texto(q, _(
            "Vale para o ACCDB e os formatos de texto, como SQL e EML; nos "
            "outros, a própria estrutura do formato diz onde o arquivo "
            "acaba.\n"
            "estrutura (padrão): para no próximo cabeçalho ou numa sequência "
            "longa de clusters zerados; no ACCDB, também quando as páginas do "
            "Access acabam.\n"
            "sequencial: escolhe o corte olhando a sequência inteira de uma "
            "vez e grava um selo de certeza (<pasta>_certeza.csv).\n"
            "ml: consulta a rede de rodapé a cada cluster, como o Dejavu 1.0; "
            "mantido para comparação.\n"
            "evidencia: corta onde a probabilidade da classe muda ao longo da "
            "sequência.\n"
            "nenhum: o arquivo segue até o próximo cabeçalho (o -nofooter do "
            "Dejavu 1.0).")))

        grupo(_("Etapas extras, depois da varredura"))
        self.chk_sempre = []         # sempre rodam no modo Desenvolvedor
        w = ttk.Checkbutton(q, text=_("Resgatar sem cabeçalho"),
                            variable=self.resgatar)
        self.chk_sempre.append((w, self.resgatar))
        item(w, self._texto(q, _(
            "Examina os clusters que não ficaram com nenhum arquivo, "
            "classifica cada um pela rede de corpo e junta trechos seguidos do "
            "mesmo tipo: são arquivos cujo começo se perdeu. O tipo vem da "
            "rede, não de assinatura. Vão para a pasta _Sem_Cabecalho. Precisa "
            "do modelo mlp. No modo Desenvolvedor, sempre roda.")))
        w = ttk.Checkbutton(q, text=_("Remontar fragmentados"),
                            variable=self.remontar)
        self.chk_sempre.append((w, self.remontar))
        item(w, self._texto(q, _(
            "Para cada arquivo que começa mas fica incompleto (o resto dele "
            "está em outro lugar do disco), procura o pedaço que falta logo "
            "depois dos arquivos vizinhos que ficaram no meio. Só aceita "
            "quando a estrutura do arquivo montado fica completa. Vão para a "
            "pasta _Fragmentados. No modo Desenvolvedor, sempre roda.")))
        item(ttk.Checkbutton(q, text=_("Confirmar com SVM e MLP"),
                             variable=self.confirmar_cxc), self._texto(q, _(
            "Segunda opinião sobre cada arquivo recuperado: o SVM e a rede "
            "MLP, no início e no fim do arquivo, dizem se o conteúdo é mesmo "
            "do tipo declarado (classe × contraclasse, de 0 a 4 votos). Não "
            "muda a recuperação: grava a planilha <pasta>_confirmacao.csv para "
            "o laudo.")))

        grupo(_("Geometria do disco"))
        f, _w = campo(_("Cluster:"), self.cluster, largura=9)
        item(f, self._texto(q, _(
            "Tamanho do cluster (a unidade de alocação do sistema de "
            "arquivos), em bytes. Todo arquivo começa no início de um cluster, "
            "e é só nesses pontos que a varredura procura as assinaturas: um "
            "valor maior que o real faz arquivos deixarem de ser achados. "
            "Padrão: 4096.")))
        f, _w = campo(_("Offset:"), self.offset, largura=12)
        item(f, self._texto(q, _(
            "Onde começa o primeiro cluster dentro da imagem, em bytes: no "
            "NTFS, o início da partição; no FAT, o início da área de dados. O "
            "que vem antes não é varrido, e um offset errado desalinha a "
            "busca.")))

    def _alternar_avancadas(self):
        self._avancadas_abertas = not self._avancadas_abertas
        self._ajustar_avancadas()

    def _ajustar_avancadas(self):
        seta = "▾" if self._avancadas_abertas else "▸"
        self.btn_avancadas.config(
            text=f"{seta}  " + _("Opções avançadas (para especialistas)"))
        if self._avancadas_abertas:
            self.quadro_params.pack(fill="x", pady=(4, 0))
        else:
            self.quadro_params.pack_forget()

    # --------------------------------------------- aba formato novo (dev)
    def _montar_ensinar(self, corpo):
        self._texto(corpo, _(
            "Ensine o Dejavu a recuperar um formato que ele ainda não conhece. "
            "Com os exemplos, ele aprende como o formato começa e termina e "
            "treina as redes neurais (MLP). Se passar no teste, o formato "
            "entra na lista de tipos, nos dois modos."), estilo="TLabel").pack(
            fill="x", padx=14, pady=(12, 0))
        self.botoes_ext = []
        p = self._passo(corpo, 1, _("Nome do formato"), _(
            "Digite a extensão, só letras e números (ex.: psd), e clique em "
            "Criar pasta."))
        linha = ttk.Frame(p)
        linha.pack(fill="x")
        ttk.Label(linha, text=_("Extensão:")).pack(side="left")
        ttk.Entry(linha, textvariable=self.nova_ext, width=12).pack(
            side="left", padx=(6, 8))
        b = ttk.Button(linha, text=_("Criar pasta"), command=self._criar_pasta_ext)
        b.pack(side="left")
        self.botoes_ext.append(b)

        p = self._passo(corpo, 2, _("Exemplos"), _(
            "Abra a pasta e copie para ela arquivos do formato. Recomendado: "
            "{r} arquivos (mínimo {m}). Depois clique em Atualizar para "
            "conferir a contagem.", r=extensoes.RECOMENDADO, m=extensoes.MINIMO))
        linha = ttk.Frame(p)
        linha.pack(fill="x")
        for texto, comando in ((_("Abrir pasta"), self._abrir_pasta_ext),
                               (_("Atualizar"), self._atualizar_ext)):
            b = ttk.Button(linha, text=texto, command=comando)
            b.pack(side="left", padx=(0, 6))
            self.botoes_ext.append(b)
        self.lbl_contagem = ttk.Label(linha, text="", style="Dica.TLabel")
        self.lbl_contagem.pack(side="left", padx=(6, 0))

        p = self._passo(corpo, 3, _("Treinar"), _(
            "Leva alguns minutos: aprende o início e o fim, treina as redes "
            "MLP e mede tudo em 1/3 dos arquivos. O relatório diz se o formato "
            "foi aprovado."))
        linha = ttk.Frame(p)
        linha.pack(fill="x")
        self.btn_treino = ttk.Button(linha, text=_("Iniciar treinamento"),
                                     style="Destaque.TButton",
                                     command=self._treinar_ext)
        self.btn_treino.pack(side="left")
        self.botoes_ext.append(self.btn_treino)
        ttk.Button(linha, text=_("Abrir relatórios"),
                   command=lambda: self._abrir(extensoes.PASTA_RELATORIOS,
                                               criar=True)).pack(side="left",
                                                                 padx=(8, 0))
        self.progresso_ext = ttk.Progressbar(p, mode="indeterminate")
        texto, cor = self._status_ext
        self.lbl_status_ext = self._texto(p, texto, estilo="TLabel")
        if cor:
            self.lbl_status_ext.configure(foreground=cor)
        self.lbl_status_ext.pack(fill="x", pady=(8, 0))
        ttk.Frame(corpo, height=12).pack()

    def _status(self, texto, cor=None):
        self._status_ext = (texto, cor)
        self.lbl_status_ext.config(text=texto, foreground=cor or "")

    def _pasta_ext(self, criar=False):
        ext = self.nova_ext.get().strip().lower().lstrip(".")
        if not ext or not ext.isalnum():
            messagebox.showerror(NOME, _("Digite a extensão, só letras e "
                                         "números (ex.: psd)."))
            return None
        if ext.upper() in formats.CLASSES and \
                ext.upper() not in extensoes.carregar():
            messagebox.showerror(NOME, _("{ext} já é uma das 16 classes "
                                         "iniciais.", ext=ext.upper()))
            return None
        p = os.path.join(extensoes.PASTA_EXEMPLOS, ext)
        if criar:
            os.makedirs(p, exist_ok=True)
        return p

    def _contar(self, pasta):
        if not os.path.isdir(pasta):
            return 0
        return sum(1 for f in os.listdir(pasta)
                   if os.path.isfile(os.path.join(pasta, f))
                   and not f.upper().startswith("LEIA-ME"))

    def _criar_pasta_ext(self):
        p = self._pasta_ext(criar=True)
        if p:
            self._escrever("\n" + _("Pasta criada: {p}", p=p) + "\n" + _(
                "Cole nela os arquivos (recomendado: {r}) e clique em "
                "Atualizar.", r=extensoes.RECOMENDADO) + "\n")
            self._atualizar_ext()

    def _abrir(self, p, criar=False):
        if criar:
            os.makedirs(p, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(p)                     # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", p])
            else:
                subprocess.Popen(["xdg-open", p])
        except OSError as e:
            messagebox.showinfo(NOME, _("Abra manualmente:\n{p}\n\n({e})",
                                        p=p, e=e))

    def _abrir_pasta_ext(self):
        p = self._pasta_ext(criar=True)
        if p:
            self._abrir(p)

    def _atualizar_ext(self):
        p = self._pasta_ext()
        if not p:
            return
        n = self._contar(p)
        cor = COR["erro"] if n < extensoes.MINIMO else (
            COR["aviso"] if n < extensoes.RECOMENDADO else COR["ok"])
        self.lbl_contagem.config(foreground=cor, text=_(
            "{n} arquivos na pasta (recomendado {r})", n=n,
            r=extensoes.RECOMENDADO))

    def _treinar_ext(self):
        if self.rodando:
            return
        p = self._pasta_ext()
        if not p:
            return
        n = self._contar(p)
        if n < extensoes.MINIMO:
            messagebox.showerror(NOME, _(
                "A pasta tem {n} arquivos. Coloque ao menos {m} (recomendado "
                "{r}) em:\n{p}", n=n, m=extensoes.MINIMO,
                r=extensoes.RECOMENDADO, p=p))
            return
        if not messagebox.askyesno(NOME, _(
                "Treinar o formato {ext} com {n} arquivos?\n\nLeva alguns "
                "minutos: aprende o início e o fim, treina as 3 redes MLP e "
                "mede tudo em 1/3 dos arquivos.",
                ext=os.path.basename(p).upper(), n=n)):
            return
        self._ocupar(True)
        self.progresso_ext.pack(fill="x", pady=(8, 0),
                                before=self.lbl_status_ext)
        self.progresso_ext.start(12)
        self._status(_("treinando…"), COR["aviso"])
        threading.Thread(target=self._trabalho_treino,
                         args=(os.path.basename(p),), daemon=True).start()

    def _trabalho_treino(self, ext):
        r = None
        try:
            self.fila.put("\n=== " + _("Treinamento do formato {ext}",
                                       ext=ext.upper()) + " ===\n")
            r = extensoes.aprender(ext, log=lambda t: self.fila.put(t + "\n"))
        except ValueError as e:
            self.fila.put("\n" + _("Não foi possível: {e}", e=e) + "\n")
        except Exception as e:                      # noqa: BLE001
            self.fila.put("\n" + _("ERRO: {tipo}: {msg}", tipo=type(e).__name__,
                                   msg=e) + "\n")
        finally:
            self.fila.put(("fim_treino", r))

    def _fim_treino(self, r):
        self.progresso_ext.stop()
        self.progresso_ext.pack_forget()
        self._ocupar(False)
        if not r:
            self._status(_("não concluído (veja os detalhes)"), COR["erro"])
            return
        c = r["cxc"]
        resumo = _("recuperação {i}/{t}, MLP classe × contraclasse F1 "
                   "cabeçalho {mh}% / rodapé {mf}% (SVM {sh}% / {sf}%)",
                   i=r["identicos"], t=r["testados"],
                   mh=f"{c['header']['mlp']['f1'] * 100:.0f}",
                   mf=f"{c['footer']['mlp']['f1'] * 100:.0f}",
                   sh=f"{c['header']['svm']['f1'] * 100:.0f}",
                   sf=f"{c['footer']['svm']['f1'] * 100:.0f}")
        if r["aprovada"]:
            self._montar_tipos()
            self._status(_("{nome} APROVADO: {resumo}", nome=r["nome"],
                           resumo=resumo), COR["ok"])
            messagebox.showinfo(NOME, _(
                "{nome} APROVADO e adicionado ao software.\n\n{resumo}\n\nJá "
                "aparece no passo 2, “Que tipos de arquivo recuperar”.\n\n"
                "Relatório do treinamento:\n{rel}", nome=r["nome"],
                resumo=resumo, rel=r["relatorio"]))
        else:
            self._status(_("{nome} REPROVADO: {resumo}", nome=r["nome"],
                           resumo=resumo), COR["erro"])
            messagebox.showwarning(NOME, _(
                "{nome} REPROVADO: não entrou no software.\n\n{motivos}\n\n"
                "Use {r} arquivos e treine de novo.\n\nRelatório do "
                "treinamento:\n{rel}", nome=r["nome"],
                motivos="\n".join(r["motivos"]), r=extensoes.RECOMENDADO,
                rel=r["relatorio"]))

    # ----------------------------------------------------------- aba sobre
    def _montar_sobre(self, corpo):
        q = ttk.Frame(corpo, padding=(16, 14))
        q.pack(fill="x")
        ttk.Label(q, text=NOME, style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(q, text=_("Versão {v}", v=__version__),
                  style="Dica.TLabel").pack(anchor="w")
        for texto in (
                _("O Dejavu Forensics recupera 50 formatos de arquivo de "
                  "imagens de disco (dd) e de dispositivos, mesmo depois de "
                  "apagados ou de o disco ser formatado, sem depender do "
                  "sistema de arquivos. Ele acha cada arquivo pela assinatura, "
                  "lê a estrutura interna do formato para saber onde o arquivo "
                  "termina e usa redes neurais (MLP) e SVM como segunda "
                  "opinião."),
                _("Só conta como recuperado o arquivo idêntico ao original, "
                  "byte a byte, conferido pelo SHA-256."),
                _("Pesquisa de doutorado na Universidade de Pernambuco (UPE). "
                  "A versão 1.0, para JPEG e PNG, veio do mestrado.")):
            self._texto(q, texto, estilo="TLabel").pack(fill="x", pady=(10, 0))
        grade = ttk.Frame(q)
        grade.pack(fill="x", pady=(14, 0))
        linhas = ((_("Autor"), AUTOR), (_("Contato"), "   ".join(CONTATOS)),
                  (_("Licença"), "MIT"), (_("Código e downloads"), GITHUB))
        for i, (rotulo, valor) in enumerate(linhas):
            ttk.Label(grade, text=rotulo + ":", style="Grupo.TLabel").grid(
                row=i, column=0, sticky="w", pady=2)
            w = ttk.Label(grade, text=valor)
            w.grid(row=i, column=1, sticky="w", padx=(10, 0), pady=2)
            if valor == GITHUB:
                w.configure(foreground=COR["destaque"], cursor="hand2")
                w.bind("<Button-1>", lambda _e: webbrowser.open(GITHUB))

    # ------------------------------------------------- registro (detalhes)
    def _montar_registro(self):
        q = ttk.Frame(self.root, padding=(10, 2, 10, 8))
        q.pack(side="bottom", fill="x")
        self.btn_registro = ttk.Button(q, style="Link.Toolbutton",
                                       command=self._alternar_registro)
        self.btn_registro.pack(anchor="w")
        self.log = scrolledtext.ScrolledText(q, height=10, font=self.f_mono,
                                             wrap="word")
        self._escrever(self._texto_log or _(
            "Dejavu Forensics 2.0 pronto. Siga os passos de 1 a 4.") + "\n")
        self._ajustar_registro()

    def _alternar_registro(self):
        self._registro_aberto = not self._registro_aberto
        self._ajustar_registro()

    def _ajustar_registro(self):
        seta = "▾" if self._registro_aberto else "▸"
        self.btn_registro.config(text=f"{seta}  " + _(
            "Detalhes (registro de tudo o que o programa fez)"))
        if self._registro_aberto:
            self.log.pack(fill="x", pady=(4, 0))
        else:
            self.log.pack_forget()

    def _escrever(self, txt):
        self.log.insert("end", txt)
        self.log.see("end")

    # ----------------------------------------------------------------- modos
    def _aplicar_modo(self):
        """Usuario mostra o minimo; Desenvolvedor mostra a base de referencia
        e a aba de formatos novos. As opcoes avancadas so abrem no clique, nos
        dois modos."""
        pesquisa = self.modo.get() == "pesquisa"
        if pesquisa:
            self.linha_base.pack(fill="x")
            self.abas.add(self.aba_ensinar)
        else:
            self.linha_base.pack_forget()
            self.abas.hide(self.aba_ensinar)
        # No modo Desenvolvedor a remontagem e o resgate sempre rodam
        # (_trabalho): a caixa aparece marcada e travada, sem trocar o valor
        # que o usuario escolheu, que volta a valer no modo Usuario.
        for w, var in self.chk_sempre:
            w.state(["disabled", "selected"] if pesquisa else
                    ["!disabled", "selected" if var.get() else "!selected"])

    def _clicar_automatico(self):
        """Desmarcar a recuperacao automatica abre o painel, ja destravado."""
        if not self.automatico.get() and not self._avancadas_abertas:
            self._alternar_avancadas()
        self._aplicar_automatico()

    def _aplicar_automatico(self):
        ligado = self.automatico.get()
        for w in getattr(self, "manuais", []):
            try:
                w.state(["disabled"] if ligado else ["!disabled"])
            except tk.TclError:
                pass
        if ligado:
            self._decidir_sozinho()
        else:
            self.lbl_auto.config(text=_(
                "Ajuste manual: mude os ajustes abaixo. Para voltar ao "
                "automático, marque de novo a “Recuperação automática”."),
                foreground=COR["aviso"])

    def _decidir_sozinho(self):
        """Escolhe o melhor modelo e le a geometria do proprio dispositivo.

        Cluster e offset sao os campos que mais se erra a mao, e errar o
        cluster desalinha a varredura: a ferramenta nao acha nada e nao
        avisa. Por isso vem do setor de boot, nao do usuario.
        """
        partes = []
        melhor = train.melhor_configuracao(MODELOS)
        if melhor:
            self.fex.set(melhor["fex"])
            self.modelo.set(melhor["modelo"])
            acc = melhor.get("acuracia_media")
            partes.append(f"{melhor['modelo']}/{melhor['fex']}" +
                          (f" ({porcento(acc * 100)})" if acc else ""))
            self.sem_ml.set(False)
        else:
            self.sem_ml.set(True)
            partes.append(_("sem modelo treinado: só estrutura"))
        self.rodape.set("estrutura")

        origem = self.imagem.get()
        if origem and (os.path.isfile(origem) or origem.startswith(
                ("\\\\.\\", "/dev/"))):
            g = carver.detectar_geometria(origem)
            if g["detectado"]:
                self.cluster.set(g["cluster"])
                self.offset.set(g["offset"])
                partes.append(f"{g['sistema']}, cluster {g['cluster']}, "
                              f"offset {g['offset']}")
            else:
                partes.append(_("geometria não reconhecida: usando o padrão"))
        self.lbl_auto.config(text=_("Escolha automática: {x}",
                                    x="   ".join(partes)), foreground=COR["ok"])

    # --------------------------------------------------------------- comuns
    def _marcar(self, valor, tipos=None):
        for cls in (tipos or list(self.tipos)):
            self.tipos[cls].set(valor)

    def _usar_demo(self):
        imagem, originais = self._demo
        self.imagem.set(imagem)
        self._originais = originais
        if not self.saida.get().strip():
            self.saida.set(pasta_livre(os.path.join(
                os.path.expanduser("~"), _("dejavu_demonstracao"))))
        if self.automatico.get():
            self._decidir_sozinho()

    def _escolher_imagem(self):
        p = filedialog.askopenfilename(
            title=_("Escolha a imagem de disco"),
            filetypes=((_("Imagens de disco"), "*.img *.dd *.raw *.001"),
                       (_("Todos os arquivos"), "*.*")))
        if p:
            self.imagem.set(p)
            if self.automatico.get():
                self._decidir_sozinho()

    def _escolher_dispositivo(self):
        disp = listar_dispositivos()
        if not disp:
            messagebox.showwarning(NOME, _(
                "Nenhum disco físico encontrado.\n\nNo Windows, a leitura "
                "direta de pendrive ou HD exige executar como administrador."))
            return
        topo = tk.Toplevel(self.root)
        topo.title(_("Escolha o pendrive ou HD"))
        topo.geometry("560x300")
        topo.transient(self.root)
        topo.grab_set()
        ttk.Label(topo, text=_("Escolha o dispositivo a periciar:")).pack(
            anchor="w", padx=10, pady=(10, 4))
        lista = tk.Listbox(topo, font=self.f_mono)
        lista.pack(fill="both", expand=True, padx=10)
        for caminho, desc in disp:
            lista.insert("end", f"{caminho}   {desc}")
        if not eh_administrador():
            ttk.Label(topo, foreground=COR["erro"], text=_(
                "Sem privilégio de administrador a leitura vai falhar.\nFeche "
                "e abra o programa como administrador (root).")).pack(
                anchor="w", padx=10, pady=4)

        def confirmar():
            sel = lista.curselection()
            if sel:
                self.imagem.set(disp[sel[0]][0])
                if self.automatico.get():
                    self._decidir_sozinho()
                topo.destroy()

        rodape = ttk.Frame(topo)
        rodape.pack(fill="x", padx=10, pady=8)
        ttk.Button(rodape, text=_("Selecionar"), command=confirmar).pack(
            side="left")
        ttk.Button(rodape, text=_("Cancelar"), command=topo.destroy).pack(
            side="left", padx=6)
        lista.bind("<Double-Button-1>", lambda _e: confirmar())

    def _escolher_pasta(self, var):
        p = filedialog.askdirectory()
        if p:
            var.set(p)

    def _rolar(self, e):
        """Roda do mouse: rola o painel sob o ponteiro (Windows e Linux)."""
        try:
            w = self.root.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):         # popup interno do Tk
            return
        while w is not None:
            if isinstance(w, (tk.Text, tk.Listbox)):
                return                          # tem a propria rolagem
            if isinstance(w, PainelRolavel):
                w.rolar(e)
                return
            w = w.master

    def _ocupar(self, ocupado):
        self.rodando = ocupado
        estado = ["disabled"] if ocupado else ["!disabled"]
        for b in [self.btn, self.cb_idioma] + self.botoes_ext:
            b.state(estado)

    def _drenar(self):
        """Leva para a janela o que a thread de trabalho mandou pela fila."""
        try:
            while True:
                item = self.fila.get_nowait()
                if isinstance(item, str):
                    self._escrever(item)
                    continue
                tipo, dado = item
                if tipo == "estado":
                    self.lbl_estado.config(text=dado)
                elif tipo == "resultado":
                    self._mostrar_resultado(dado)
                    self.painel.ir_ao_fim()
                elif tipo == "conferencia":
                    self._fim_conferencia(dado)
                elif tipo == "erro":
                    self._erro(dado)
                elif tipo == "fim":
                    self._terminar()
                elif tipo == "fim_treino":
                    self._fim_treino(dado)
        except queue.Empty:
            pass
        finally:
            # Agendar de novo mesmo se algo acima falhar: sem isso a janela
            # deixaria de ouvir a thread e ficaria parada para sempre.
            self.root.after(120, self._drenar)
        c = self._carver          # a thread zera isto ao terminar
        if self.rodando and self._fase == "leitura" and c is not None:
            pct = min(100.0, 100.0 * self._pos / self._total)
            self.progresso["value"] = pct
            self.lbl_estado.config(text=_(
                "Lendo a origem: {p}  ·  {n} arquivos encontrados",
                p=porcento(pct, 0), n=c.stats["arquivos"]))

    def _erro(self, texto):
        self.lbl_estado.config(text=_("Parou com erro. Veja os detalhes "
                                      "embaixo."))
        if not self._registro_aberto:
            self._alternar_registro()
        messagebox.showerror(NOME, _("Parou com um erro:\n\n{e}", e=texto))

    # ------------------------------------------------------------- execucao
    def _executar(self):
        if self.rodando:
            return
        origem = self.imagem.get().strip()
        dispositivo = origem.startswith(("\\\\.\\", "/dev/"))
        if not dispositivo and not os.path.isfile(origem):
            messagebox.showerror(NOME, _(
                "Passo 1: escolha uma imagem de disco válida ou um "
                "pendrive/HD."))
            return
        if dispositivo and not eh_administrador():
            messagebox.showerror(NOME, _(
                "Ler um dispositivo físico exige privilégio de administrador "
                "(root).\n\nFeche e abra o programa como administrador."))
            return
        saida = self.saida.get().strip()
        if not saida:
            messagebox.showerror(NOME, _("Passo 3: escolha a pasta onde "
                                         "salvar os arquivos."))
            return
        escolhidos = tuple(c for c in formats.CLASSES
                           if c in self.tipos and self.tipos[c].get())
        if not escolhidos:
            messagebox.showerror(NOME, _("Passo 2: marque ao menos um tipo "
                                         "de arquivo."))
            return
        if not self.automatico.get():
            try:
                self.cluster.get()
                self.offset.get()
            except tk.TclError:
                messagebox.showerror(NOME, _("Cluster e offset precisam ser "
                                             "números inteiros."))
                return
        if os.path.isdir(saida) and os.listdir(saida) and \
                not messagebox.askyesno(NOME, _(
                    "A pasta de saída já tem arquivos:\n{p}\n\nO Dejavu "
                    "organiza tudo o que estiver solto nela em pastas por tipo "
                    "e renomeia pelo SHA-256. O melhor é usar uma pasta "
                    "vazia.\n\nContinuar mesmo assim?", p=saida),
                    icon="warning", default="no"):
            return
        if self.automatico.get():
            self._decidir_sozinho()

        self._resultado = self._conferencia = None
        self.quadro_resultado.pack_forget()
        self._fase, self._pos, self._carver = "leitura", 0, None
        self.progresso.stop()
        self.progresso.configure(mode="determinate", value=0)
        self.lbl_estado.config(text=_("Preparando…"))
        self._ocupar(True)
        threading.Thread(target=self._trabalho, args=(escolhidos, origem, saida),
                         daemon=True).start()

    def _trabalho(self, escolhidos, origem, saida):
        pesquisa = self.modo.get() == "pesquisa"
        t0 = time.time()
        try:
            modelos = None
            banco_svm = None
            if not self.sem_ml.get() and self.modelo.get() == "svm":
                from dejavu_forensics import svm16
                banco_svm = svm16.carregar_banco(MODELOS)
                if banco_svm is None:
                    self.fila.put(_("SVM não encontrado; seguindo só com a "
                                    "estrutura.") + "\n")
            elif not self.sem_ml.get():
                modelos = train.load_models(MODELOS, self.fex.get(),
                                            self.modelo.get())
                if not any(modelos.values()):
                    self.fila.put(_("Nenhum modelo treinado encontrado; "
                                    "seguindo só com a estrutura.") + "\n")
                    modelos = None

            self.fila.put("\n" + _(
                "Recuperando {n} tipos de {img}\n   atributos {fex}, modelo "
                "{mod}, rodapé {rod}\n   cluster {cl}, offset {off}",
                n=len(escolhidos), img=os.path.basename(origem),
                fex=self.fex.get(), mod=self.modelo.get(),
                rod=self.rodape.get(), cl=self.cluster.get(),
                off=self.offset.get()) + "\n")
            todos = len(escolhidos) == len(formats.CLASSES)
            c = carver.Carver(origem, saida, models=modelos,
                              mode=self.fex.get(),
                              cluster=self.cluster.get(),
                              offset=self.offset.get(),
                              use_ml=not self.sem_ml.get(),
                              types=None if todos else escolhidos,
                              verbose=False, rodape=self.rodape.get(),
                              svm_bank=banco_svm,
                              delimitador=delimitador.padrao(
                                  cluster=self.cluster.get())
                              if self.rodape.get() == "sequencial" else None)
            # ponytail: a barra de progresso espia qual bloco o motor pede,
            # sem mexer no motor; um callback no Carver.run seria o caminho
            # limpo se outra tela precisar do mesmo.
            ler_bloco = c.img.block_at

            def bloco(indice, _ler=ler_bloco):
                self._pos = indice
                return _ler(indice)
            c.img.block_at = bloco
            self._total = max(1, c.img.total)
            self._carver = c
            st = c.run()
            self._fase = "depois"
            self.fila.put(("estado", _("Leitura concluída. Terminando…")))

            selos = delimitador.gravar_selos(c.selos, saida)
            if selos:
                self.fila.put(_("selo de certeza: {s}", s=selos) + "\n")
            self.fila.put("\n" + _(
                "{n} arquivos recuperados em {t} s ({mb} MB)\n{cl} clusters "
                "lidos, {cand} candidatos, {desc} descartados",
                n=st["arquivos"], t=st["tempo_s"],
                mb=f"{st['bytes'] / 1e6:.1f}", cl=st["clusters_lidos"],
                cand=st["candidatos"], desc=st["descartados"]) + "\n\n")
            for cls, n in sorted(st["por_classe"].items(), key=lambda x: -x[1]):
                self.fila.put(f"   {cls:<8} {n}\n")

            if self.remontar.get() or pesquisa:
                self.fila.put(("estado", _("Remontando arquivos "
                                           "fragmentados…")))
                r = resgate.remontar_fragmentados(c, verbose=False)
                self.fila.put("\n" + _("Remontados: {a} de {b} candidatos",
                                       a=r["remontados"], b=r["tentados"]) + "\n")
            if self.resgatar.get() or pesquisa:
                self.fila.put(("estado", _("Resgatando arquivos sem "
                                           "cabeçalho…")))
                r = resgate.sem_cabecalho(c, verbose=False)
                if r.get("erro"):
                    self.fila.put(_("Resgate sem cabeçalho não foi possível: "
                                    "{e}", e=r["erro"]) + "\n")
                else:
                    self.fila.put(_("Resgatados sem cabeçalho: {a}, de {b} "
                                    "clusters livres", a=r["resgatados"],
                                    b=r["clusters_examinados"]) + "\n")

            indice = None
            base = self.base.get().strip()
            if pesquisa and base and os.path.isdir(base):
                self.fila.put(("estado", _("Conferindo com a base original…")))
                indice = audit.indexar_base(base, os.path.join(DADOS,
                                                               "rotulos.csv"))
                self.fila.put("\n" + _("{n} hashes únicos na base original",
                                       n=len(indice)) + "\n")
                reg_a = audit.auditar(saida, indice)
                self.fila.put("\n" + audit.tabela(reg_a, st["tempo_s"]) + "\n")
                audit.gravar_csv(reg_a, os.path.join(saida, "auditoria.csv"))

            if self.confirmar_cxc.get() and os.path.exists(os.path.join(
                    MODELOS, "cxc", "manifesto.json")):
                from dejavu_forensics import classe_contraclasse
                csv_cxc = os.path.normpath(saida) + "_confirmacao.csv"
                self.fila.put(("estado", _("Confirmando cada arquivo com SVM "
                                           "e MLP…")))
                classe_contraclasse.confirmar(
                    saida, csv_cxc,
                    classe_contraclasse.Banco(os.path.join(MODELOS, "cxc")),
                    log=lambda x: self.fila.put(x + "\n"))
                self.fila.put(f"   {csv_cxc}\n")

            self.fila.put(("estado", _("Organizando a pasta de saída…")))
            reg = organizar.organizar(
                saida, indice_base=indice,
                progresso=lambda t: self.fila.put(f"   {t}\n"))
            texto = organizar.relatorio(
                reg, saida, origem=origem, tempo_s=st["tempo_s"],
                modo="Pesquisa" if pesquisa else "Recuperacao")
            self.fila.put("\n" + texto + "\n")
            self.fila.put(("resultado", {
                "arquivos": reg["total"],
                "por_classe": {k: v for k, v in reg["por_classe"].items() if v},
                "tempo_s": round(time.time() - t0, 1),
                "mb": reg["bytes"] / 1e6,
                "separados": {organizar.DUPLICADOS: reg["duplicados"],
                              organizar.SUSPEITOS: reg["suspeitos"],
                              organizar.FRAGMENTADOS: reg["fragmentados"],
                              organizar.SEM_CABECALHO: reg["sem_cabecalho"],
                              organizar.FALSO_POSITIVO: reg["falso_positivo"]},
                "na_base": reg.get("na_base"),
                "verdadeiros": reg.get("verdadeiros"),
                "saida": saida,
            }))
        except Exception as e:                      # noqa: BLE001
            self.fila.put("\n" + _("ERRO: {tipo}: {msg}", tipo=type(e).__name__,
                                   msg=e) + "\n")
            self.fila.put(("erro", f"{type(e).__name__}: {e}"))
        finally:
            self._carver = None
            self.fila.put(("fim", None))

    def _terminar(self):
        self._fase = ""
        self._ocupar(False)
        if self._resultado:
            self.progresso.configure(value=100)
            self.lbl_estado.config(text=_(
                "Concluído: {n} arquivos recuperados. Veja o resultado acima.",
                n=self._resultado["arquivos"]))
        else:
            self.progresso.configure(value=0)

    # ------------------------------------------------------------ resultado
    def _mostrar_resultado(self, r):
        self._resultado = r
        q = self.quadro_resultado
        titulo = str(q.cget("labelwidget"))         # o cget devolve o nome
        for w in q.winfo_children():
            if str(w) != titulo:
                w.destroy()
        cartoes = ttk.Frame(q)
        cartoes.pack(fill="x", pady=(4, 0))
        for i, (rotulo, valor) in enumerate((
                (_("Arquivos recuperados"), str(r["arquivos"])),
                (_("Tipos encontrados"), str(len(r["por_classe"]))),
                (_("Tempo"), f"{r['tempo_s']:.1f} s".replace(
                    ".", "," if idioma.atual() == "pt" else ".")),
                (_("Tamanho"), f"{r['mb']:.1f} MB".replace(
                    ".", "," if idioma.atual() == "pt" else ".")))):
            c = tk.Frame(cartoes, background=COR["cartao"], padx=12, pady=8)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            tk.Label(c, text=rotulo, background=COR["cartao"],
                     foreground=COR["dica"]).pack(anchor="w")
            tk.Label(c, text=valor, background=COR["cartao"],
                     font=self.f_numero).pack(anchor="w")
            cartoes.columnconfigure(i, weight=1)
        if r["por_classe"]:
            texto = "   ".join(f"{cls} {n}" for cls, n in sorted(
                r["por_classe"].items(), key=lambda x: (-x[1], x[0])))
            self._texto(q, _("Por tipo:") + "  " + texto, estilo="TLabel").pack(
                fill="x", pady=(10, 0))
        partes = [f"{nome} {n}" for nome, n in r["separados"].items() if n]
        rot = self._texto(q, _("Separados para análise:") + "  " + (
            "   ".join(partes) if partes else _("nenhum")))
        rot.pack(fill="x", pady=(4, 0))
        Dica(rot, _("_Duplicados: mesmo conteúdo de outro já recuperado.\n"
                    "_Suspeitos: não fecham na própria estrutura.\n"
                    "_Fragmentados: remontados de dois pedaços.\n"
                    "_Sem_Cabecalho: achados pela rede, sem assinatura de "
                    "início.\n_Falso_Positivo: não constam na base original "
                    "(modo Desenvolvedor)."))
        if r.get("na_base"):
            self._texto(q, _("Conferência com a base original: {v} de {t} "
                             "arquivos da base recuperados idênticos.",
                             v=r["verdadeiros"], t=r["na_base"]),
                        estilo="Ok.TLabel").pack(fill="x", pady=(4, 0))
        botoes = ttk.Frame(q)
        botoes.pack(fill="x", pady=(10, 0))
        ttk.Button(botoes, text=_("Abrir pasta de saída"),
                   command=lambda: self._abrir(r["saida"])).pack(side="left")
        ttk.Button(botoes, text=_("Abrir relatório"),
                   command=lambda: self._abrir(os.path.join(
                       r["saida"], "relatorio.txt"))).pack(side="left",
                                                           padx=(6, 0))
        b = ttk.Button(botoes, text=_("Conferir com os originais (SHA-256)…"),
                       command=self._conferir)
        b.pack(side="left", padx=(6, 0))
        Dica(b, _("Se você tem os arquivos originais, o Dejavu calcula o "
                  "SHA-256 de cada um e conta quantos foram recuperados "
                  "idênticos, byte a byte."))
        self.lbl_conferencia = self._texto(q, "", estilo="TLabel")
        self.lbl_conferencia.pack(fill="x", pady=(8, 0))
        if self._conferencia:
            self._mostrar_conferencia(self._conferencia)
        q.pack(fill="x", padx=12, pady=(14, 2))

    def _conferir(self):
        if self.rodando or not self._resultado:
            return
        inicial = self._originais if os.path.isdir(self._originais) else \
            os.path.dirname(os.path.abspath(self._resultado["saida"]))
        p = filedialog.askdirectory(
            title=_("Escolha a pasta com os arquivos originais"),
            initialdir=inicial)
        if not p:
            return
        self._originais = p
        self._ocupar(True)
        self.progresso.configure(mode="indeterminate")
        self.progresso.start(12)
        self.lbl_estado.config(text=_("Conferindo com os originais…"))
        threading.Thread(target=self._trabalho_conferir,
                         args=(p, self._resultado["saida"]), daemon=True).start()

    def _trabalho_conferir(self, pasta_originais, saida):
        dados = None
        try:
            originais = {}
            for raiz, _pastas, arquivos in os.walk(pasta_originais):
                for nome in sorted(arquivos):
                    caminho = os.path.join(raiz, nome)
                    originais.setdefault(audit.sha256(caminho),
                                         os.path.relpath(caminho,
                                                         pasta_originais))
            recuperados = set()
            for raiz, _pastas, arquivos in os.walk(saida):
                for nome in arquivos:
                    if nome not in audit.PROPRIOS:
                        recuperados.add(audit.sha256(os.path.join(raiz, nome)))
            faltam = sorted(nome for h, nome in originais.items()
                            if h not in recuperados)
            dados = {"total": len(originais),
                     "identicos": len(originais) - len(faltam),
                     "faltam": faltam}
            self.fila.put("\n" + _(
                "Conferência com os originais em {p}: {i} de {t} idênticos.",
                p=pasta_originais, i=dados["identicos"], t=dados["total"]) + "\n")
            for nome in faltam:
                self.fila.put("   " + _("não encontrado idêntico: {n}",
                                        n=nome) + "\n")
        except Exception as e:                      # noqa: BLE001
            self.fila.put(("erro", f"{type(e).__name__}: {e}"))
        finally:
            self.fila.put(("conferencia", dados))

    def _fim_conferencia(self, dados):
        self.progresso.stop()
        self.progresso.configure(mode="determinate", value=100)
        self._ocupar(False)
        if dados:
            self.lbl_estado.config(text=_("Conferência concluída."))
            self._mostrar_conferencia(dados)
            self.painel.ir_ao_fim()

    def _mostrar_conferencia(self, d):
        self._conferencia = d
        if not d["total"]:
            self.lbl_conferencia.config(foreground=COR["aviso"], text=_(
                "A pasta escolhida não tem arquivos para comparar."))
            return
        pct = 100.0 * d["identicos"] / d["total"]
        texto = _("{i} de {t} originais foram recuperados idênticos, byte a "
                  "byte ({p}).", i=d["identicos"], t=d["total"],
                  p=porcento(pct))
        if d["faltam"]:
            lista = ", ".join(d["faltam"][:8]) + (" …" if len(d["faltam"]) > 8
                                                   else "")
            texto += "\n" + _("Sem cópia idêntica: {lista}", lista=lista)
        self.lbl_conferencia.config(text=texto, foreground=COR["ok"]
                                    if pct >= 99 else COR["aviso"])

    # ------------------------------------------------------- ajuda e idioma
    def _ajuda(self):
        topo = tk.Toplevel(self.root)
        topo.title(_("Ajuda") + " - " + NOME)
        topo.geometry("760x620")
        topo.transient(self.root)
        txt = scrolledtext.ScrolledText(topo, wrap="word", padx=14, pady=10,
                                        font=tkfont.nametofont("TkDefaultFont"))
        txt.pack(fill="both", expand=True)
        txt.tag_configure("titulo", font=self.f_passo, spacing1=12, spacing3=4)
        for titulo, corpo in AJUDA:
            txt.insert("end", _(titulo) + "\n", "titulo")
            txt.insert("end", _(corpo) + "\n")
        txt.configure(state="disabled")
        ttk.Button(topo, text=_("Fechar"), command=topo.destroy).pack(pady=8)

    def _trocar_idioma(self, _e=None):
        codigo = next((c for c, n in idioma.IDIOMAS.items()
                       if n == self.var_idioma.get()), "en")
        if self.rodando or codigo == idioma.atual():
            return
        idioma.definir(codigo, salvar=True)
        self._texto_log = self.log.get("1.0", "end-1c") + "\n"
        aba = self.abas.index("current")
        for w in self.root.winfo_children():
            w.destroy()
        self._montar()
        self._aplicar_modo()
        if self._resultado:
            self._terminar()            # situacao e barra, no idioma novo
        try:
            self.abas.select(aba)
        except tk.TclError:
            pass


if __name__ == "__main__":
    if "--lang" in sys.argv[:-1]:
        idioma.definir(sys.argv[sys.argv.index("--lang") + 1])
    raiz = tk.Tk()
    App(raiz)
    raiz.mainloop()

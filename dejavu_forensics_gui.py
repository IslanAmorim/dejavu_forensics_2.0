"""
Dejavu Forensics 2.0 - interface grafica.

Dois modos, para dois usos que nao se misturam bem na mesma tela:

  Recuperacao -- o perito aponta a origem e a pasta de saida. O resto vem
                 do proprio dispositivo (cluster e offset lidos do setor de
                 boot) e do melhor modelo treinado disponivel.
  Pesquisa    -- acrescenta a base de referencia e abre todos os
                 parametros; roda a auditoria completa contra a base.

Diferenca de fundo em relacao ao dejavu.py da versao 1.0: la a interface
chamava um binario por extensao via subprocess (dejavu-JPEG/dejavu,
dejavu-PNG/dejavu). Aqui ha um motor unico, chamado direto, e marcar as 16
extensoes custa uma varredura, nao dezesseis.

    python dejavu_forensics_gui.py
"""

from __future__ import annotations

import ctypes
import os
import queue
import subprocess
import sys
import threading

# Chamado com o Python do sistema (sem numpy)? No Linux, troca para o .venv
# criado pelo INSTALAR_E_RODAR.sh, em vez de quebrar com ModuleNotFoundError.
_VENV = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv")
if not getattr(sys, "frozen", False) and \
        os.path.exists(os.path.join(_VENV, "bin", "python")) and \
        os.path.realpath(sys.prefix) != os.path.realpath(_VENV):
    _PY = os.path.join(_VENV, "bin", "python")
    os.execv(_PY, [_PY, os.path.abspath(__file__)] + sys.argv[1:])

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from dejavu_forensics import (audit, carver, delimitador, extensoes, formats, organizar,
                              resgate, train)

AUTOR = "Desenvolvido por Islan Amorim Bezerra"

if getattr(sys, "frozen", False):                 # empacotado com PyInstaller
    RAIZ = os.path.dirname(sys.executable)
else:
    RAIZ = os.path.dirname(os.path.abspath(__file__))
MODELOS = os.path.join(RAIZ, "modelos")
DADOS = os.path.join(RAIZ, "dados")

CONTATOS = ("Contato: iab@ecomp.poli.br", "             smll@ecomp.poli.br")


def recurso(nome: str) -> str:
    """Caminho de um arquivo embutido, dentro ou fora do executavel."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    caminho = os.path.join(base, nome)
    return caminho if os.path.exists(caminho) else os.path.join(RAIZ, nome)


def eh_administrador() -> bool:
    """Ler pendrive ou HD cru exige privilegio de administrador no Windows."""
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


class PainelRolavel(ttk.Frame):
    """Area com barra de rolagem vertical.

    A interface do Dejavu 1.0 tinha layout fixo: numa tela menor, o conteudo
    era cortado sem como alcanca-lo. Aqui um Canvas com barra de rolagem
    envolve todo o formulario -- a roda do mouse e a barra deslizam a janela
    inteira, e nada fica inacessivel.
    """

    def __init__(self, pai):
        super().__init__(pai)
        canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0)
        barra = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self.interior = ttk.Frame(canvas)
        janela = canvas.create_window((0, 0), window=self.interior, anchor="nw")

        def _ajusta_regiao(_e):
            canvas.configure(scrollregion=canvas.bbox("all"))
        self.interior.bind("<Configure>", _ajusta_regiao)

        def _ajusta_largura(e):
            canvas.itemconfigure(janela, width=e.width)
        canvas.bind("<Configure>", _ajusta_largura)

        # Roda do mouse ativa so quando o ponteiro esta sobre o painel, para
        # nao brigar com a rolagem propria do log.
        def _roda(e):
            canvas.yview_scroll(int(-e.delta / 120), "units")
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _roda))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))


class App:
    def __init__(self, root):
        self.root = root
        root.title("Dejavu Forensics 2.0")
        root.geometry("980x780")
        root.minsize(640, 400)          # abaixo disso, a barra de rolagem age
        self._icone()

        self.fila = queue.Queue()
        self.rodando = False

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
        self.tipos = {c: tk.BooleanVar(value=True) for c in formats.CLASSES}
        self.nova_ext = tk.StringVar()

        self._montar()
        self.root.after(120, self._drenar)

    def _icone(self):
        self.logo = None
        try:
            self.root.iconbitmap(recurso("dejavu.ico"))
        except (tk.TclError, OSError):
            pass
        try:
            self.logo = tk.PhotoImage(file=recurso("logo.png"))
            self.root.iconphoto(True, self.logo)
        except (tk.TclError, OSError):
            self.logo = None

    # ------------------------------------------------------------------ tela
    def _montar(self):
        pad = {"padx": 6, "pady": 3}

        topo = ttk.Frame(self.root)
        topo.pack(fill="x", padx=10, pady=(10, 4))
        if self.logo is not None:
            ttk.Label(topo, image=self.logo).pack(side="left", padx=(0, 12))
        titulo = ttk.Frame(topo)
        titulo.pack(side="left", anchor="w")
        ttk.Label(titulo, text="Dejavu Forensics 2.0",
                  font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(titulo, text=AUTOR, foreground="#555").pack(anchor="w")
        contato = ttk.Frame(topo)
        contato.pack(side="right", anchor="ne")
        for linha in CONTATOS:
            ttk.Label(contato, text=linha).pack(anchor="w")

        ttk.Separator(self.root, orient="horizontal").pack(fill="x", padx=10,
                                                           pady=4)

        painel = PainelRolavel(self.root)
        painel.pack(fill="both", expand=True, padx=4)
        corpo = painel.interior

        modos = ttk.LabelFrame(corpo, text="Modo de operacao")
        modos.pack(fill="x", **pad)
        ttk.Radiobutton(modos, text="Usuario", value="recuperacao",
                        variable=self.modo, command=self._aplicar_modo).grid(
            row=0, column=0, sticky="w", padx=8, pady=4)
        ttk.Radiobutton(modos, text="Desenvolvedor", value="pesquisa",
                        variable=self.modo, command=self._aplicar_modo).grid(
            row=0, column=1, sticky="w", padx=8, pady=4)
        self.lbl_modo = ttk.Label(modos, text="", foreground="#555")
        self.lbl_modo.grid(row=0, column=2, sticky="w", padx=12)

        cam = ttk.LabelFrame(corpo, text="Origem e destino")
        cam.pack(fill="x", **pad)
        ttk.Label(cam, text="Imagem / dispositivo:").grid(
            row=0, column=0, sticky="w", padx=6, pady=3)
        ttk.Entry(cam, textvariable=self.imagem).grid(
            row=0, column=1, sticky="ew", padx=6, pady=3)
        origem = ttk.Frame(cam)
        origem.grid(row=0, column=2, padx=6, pady=3)
        ttk.Button(origem, text="Imagem .dd/.img", width=15,
                   command=self._escolher_imagem).pack(side="left")
        ttk.Button(origem, text="Pendrive / HD", width=14,
                   command=self._escolher_dispositivo).pack(side="left", padx=4)
        self._linha_caminho(cam, 1, "Pasta de saida:", self.saida,
                            lambda: self._escolher_pasta(self.saida))
        self.linha_base = self._linha_caminho(
            cam, 2, "Base original (auditoria):", self.base,
            lambda: self._escolher_pasta(self.base))
        cam.columnconfigure(1, weight=1)

        tipos = ttk.LabelFrame(corpo, text="Tipos a recuperar")
        tipos.pack(fill="x", **pad)
        self.quadro_tipos = tipos
        self._montar_tipos()

        opc = ttk.LabelFrame(corpo, text="Parametros")
        self.quadro_params = opc
        ttk.Checkbutton(opc, text="Automatico", variable=self.automatico,
                        command=self._aplicar_automatico).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=6, pady=4)
        self.lbl_auto = ttk.Label(opc, text="", foreground="#060")
        self.lbl_auto.grid(row=0, column=2, columnspan=5, sticky="w", padx=6)

        disp = train.configuracoes_disponiveis(MODELOS)
        fex_ok = sorted({c["fex"] for c in disp}) or ["ext"]
        mod_ok = sorted({c["modelo"] for c in disp}) or ["mlp"]
        if self.fex.get() not in fex_ok:
            self.fex.set(fex_ok[0])
        if self.modelo.get() not in mod_ok:
            self.modelo.set(mod_ok[0])

        self.manuais = []
        ttk.Label(opc, text="Extracao (-fex):").grid(row=1, column=0,
                                                     sticky="w", **pad)
        w = ttk.Combobox(opc, textvariable=self.fex, width=7, state="readonly",
                         values=fex_ok)
        w.grid(row=1, column=1, **pad)
        self.manuais.append(w)
        ttk.Label(opc, text="Modelo:").grid(row=1, column=2, sticky="w", **pad)
        w = ttk.Combobox(opc, textvariable=self.modelo, width=7,
                         state="readonly", values=mod_ok)
        w.grid(row=1, column=3, **pad)
        # Escolher um modelo implica querer o aprendizado ligado: desmarca
        # "Sem machine learning" para o svm/mlp valer de fato.
        w.bind("<<ComboboxSelected>>", lambda _e: self.sem_ml.set(False))
        self.manuais.append(w)
        ttk.Label(opc, text="Rodape:").grid(row=1, column=4, sticky="w", **pad)
        w = ttk.Combobox(opc, textvariable=self.rodape, width=10,
                         state="readonly",
                         values=("estrutura", "sequencial", "ml", "nenhum",
                                 "evidencia"))
        w.grid(row=1, column=5, **pad)
        self.manuais.append(w)
        # Mapeamento explicito para os comandos do mestrado (para nao ficar
        # escondido): SVM e a linha do mestrado; 'nenhum' e o -nofooter.
        ttk.Label(
            opc, foreground="#555",
            text="Modelo svm = SVM (histograma, classe x contra-"
                 "classe).   Rodape 'nenhum' = -nofooter.").grid(
            row=4, column=0, columnspan=6, sticky="w", padx=6, pady=(0, 2))

        w = ttk.Checkbutton(opc, text="Sem machine learning",
                            variable=self.sem_ml)
        w.grid(row=2, column=0, columnspan=2, sticky="w", **pad)
        self.manuais.append(w)
        ttk.Checkbutton(opc, text="Resgatar sem cabecalho",
                        variable=self.resgatar).grid(
            row=2, column=2, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(opc, text="Remontar fragmentados",
                        variable=self.remontar).grid(
            row=2, column=4, columnspan=2, sticky="w", **pad)
        ttk.Checkbutton(opc, text="Confirmar cada arquivo com SVM e MLP "
                                  "(classe x contra-classe)",
                        variable=self.confirmar_cxc).grid(
            row=5, column=0, columnspan=6, sticky="w", **pad)

        ttk.Label(opc, text="Cluster:").grid(row=3, column=0, sticky="w", **pad)
        w = ttk.Entry(opc, textvariable=self.cluster, width=9)
        w.grid(row=3, column=1, **pad)
        self.manuais.append(w)
        ttk.Label(opc, text="Offset da particao:").grid(row=3, column=2,
                                                        sticky="w", **pad)
        w = ttk.Entry(opc, textvariable=self.offset, width=12)
        w.grid(row=3, column=3, **pad)
        self.manuais.append(w)

        self._montar_nova_extensao(corpo)

        acao = ttk.Frame(corpo)
        acao.pack(fill="x", **pad)
        self.quadro_acao = acao
        self.btn = ttk.Button(acao, text="Executar Dejavu Forensics 2.0",
                              command=self._executar)
        self.btn.pack(side="left")
        self.progresso = ttk.Progressbar(acao, mode="indeterminate")
        self.progresso.pack(side="left", fill="x", expand=True, padx=10)

        self.log = scrolledtext.ScrolledText(corpo, height=16,
                                             font=("Consolas", 9))
        # Altura fixa: dentro do painel rolavel, o log tem seu proprio scroll
        # e nao deve esticar sem limite (senao a regiao de rolagem some).
        self.log.pack(fill="x", **pad)
        self._escrever("Dejavu Forensics 2.0 pronto.\n"
                       "Selecione a imagem ou o dispositivo e a pasta de "
                       "saida.\n")
        self._aplicar_automatico()
        self._aplicar_modo()

    # ---------------------------------------------------------- tipos
    def _montar_tipos(self):
        """(Re)cria as caixas de tipo -- inclusive extensoes recem-aprovadas."""
        for w in self.quadro_tipos.winfo_children():
            w.destroy()
        for cls in formats.CLASSES:
            self.tipos.setdefault(cls, tk.BooleanVar(value=True))
        for i, cls in enumerate(formats.CLASSES):
            ttk.Checkbutton(self.quadro_tipos, text=cls,
                            variable=self.tipos[cls]).grid(
                row=i // 8, column=i % 8, sticky="w", padx=8, pady=2)
        linhas = (len(formats.CLASSES) + 7) // 8
        botoes = ttk.Frame(self.quadro_tipos)
        botoes.grid(row=linhas, column=0, columnspan=8, sticky="w", padx=6,
                    pady=4)
        ttk.Button(botoes, text="Todos",
                   command=lambda: self._marcar(True)).pack(side="left")
        ttk.Button(botoes, text="Nenhum",
                   command=lambda: self._marcar(False)).pack(side="left", padx=6)

    # ------------------------------------------------ nova extensao (dev)
    def _montar_nova_extensao(self, corpo):
        q = ttk.LabelFrame(corpo, text="Nova extensão (desenvolvedor)")
        self.quadro_ext = q
        pad = {"padx": 6, "pady": 3}
        linha = ttk.Frame(q)
        linha.grid(row=0, column=0, sticky="w")
        ttk.Label(linha, text="Extensão:").pack(side="left", **pad)
        ttk.Entry(linha, textvariable=self.nova_ext, width=10).pack(
            side="left", **pad)
        self.botoes_ext = []
        for txt, cmd in (("Criar pasta", self._criar_pasta_ext),
                         ("Abrir pasta", self._abrir_pasta_ext),
                         ("Atualizar", self._atualizar_ext)):
            b = ttk.Button(linha, text=txt, command=cmd)
            b.pack(side="left", **pad)
            self.botoes_ext.append(b)
        self.lbl_contagem = ttk.Label(linha, text="", foreground="#555")
        self.lbl_contagem.pack(side="left", **pad)

        linha = ttk.Frame(q)
        linha.grid(row=1, column=0, sticky="w")
        self.btn_treino = ttk.Button(linha, text="Iniciar treinamento",
                                     command=self._treinar_ext)
        self.btn_treino.pack(side="left", **pad)
        self.botoes_ext.append(self.btn_treino)
        ttk.Button(linha, text="Abrir relatorios",
                   command=lambda: self._abrir(extensoes.PASTA_RELATORIOS)
                   ).pack(side="left", **pad)
        self.lbl_status_ext = ttk.Label(linha, text="", foreground="#555")
        self.lbl_status_ext.pack(side="left", **pad)
        ttk.Label(q, foreground="#555", justify="left", text=(
            "1) digite a extensão (ex.: psd) e clique Criar pasta\n"
            "2) Abrir pasta e cole os arquivos (Recomendado: adicionar "
            f"{extensoes.RECOMENDADO} arquivos da extensão alvo dentro da "
            "pasta)\n"
            "3) Atualizar para conferir a contagem   4) Iniciar treinamento: "
            "aprende início e fim, treina as redes MLP")).grid(
            row=2, column=0, sticky="w", **pad)

    def _pasta_ext(self, criar=False):
        ext = self.nova_ext.get().strip().lower().lstrip(".")
        if not ext or not ext.isalnum():
            messagebox.showerror("Dejavu Forensics 2.0",
                                 "Digite a extensao, so letras e numeros "
                                 "(ex.: psd).")
            return None
        if ext.upper() in formats.CLASSES and \
                ext.upper() not in extensoes.carregar():
            messagebox.showerror("Dejavu Forensics 2.0",
                                 f"{ext.upper()} ja e uma das 16 classes iniciais.")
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
            self._escrever(f"\nPasta criada: {p}\nCole nela os arquivos "
                           f"(recomendado: {extensoes.RECOMENDADO}) e clique "
                           f"Atualizar.\n")
            self._atualizar_ext()

    def _abrir(self, p):
        os.makedirs(p, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(p)                     # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", p])
            else:
                subprocess.Popen(["xdg-open", p])
        except OSError as e:
            messagebox.showinfo("Dejavu Forensics 2.0",
                                f"Abra a pasta manualmente:\n{p}\n\n({e})")

    def _abrir_pasta_ext(self):
        p = self._pasta_ext(criar=True)
        if p:
            self._abrir(p)

    def _atualizar_ext(self):
        p = self._pasta_ext()
        if not p:
            return
        n = self._contar(p)
        cor = "#a00" if n < extensoes.MINIMO else (
            "#a60" if n < extensoes.RECOMENDADO else "#060")
        self.lbl_contagem.config(
            text=f"{n} arquivos na pasta (recomendado {extensoes.RECOMENDADO})",
            foreground=cor)

    def _treinar_ext(self):
        if self.rodando:
            return
        p = self._pasta_ext()
        if not p:
            return
        n = self._contar(p)
        if n < extensoes.MINIMO:
            messagebox.showerror(
                "Dejavu Forensics 2.0",
                f"A pasta tem {n} arquivos. Coloque ao menos "
                f"{extensoes.MINIMO} (recomendado {extensoes.RECOMENDADO}) em:"
                f"\n{p}")
            return
        if not messagebox.askyesno(
                "Dejavu Forensics 2.0",
                f"Treinar a extensao {os.path.basename(p).upper()} com {n} "
                f"arquivos?\n\nLeva alguns minutos: aprende o inicio e o fim, "
                f"treina as 3 redes MLP e mede tudo em 1/3 dos arquivos."):
            return
        self.rodando = True
        self.btn.state(["disabled"])
        for b in self.botoes_ext:
            b.state(["disabled"])
        self.progresso.start(12)
        self.lbl_status_ext.config(text="treinando...", foreground="#a60")
        threading.Thread(target=self._trabalho_treino,
                         args=(os.path.basename(p),), daemon=True).start()

    def _trabalho_treino(self, ext):
        r = None
        try:
            self.fila.put(f"\n=== Treinamento da extensao {ext.upper()} ===\n")
            r = extensoes.aprender(ext, log=lambda t: self.fila.put(t + "\n"))
        except ValueError as e:
            self.fila.put(f"\nNao foi possivel: {e}\n")
        except Exception as e:                      # noqa: BLE001
            self.fila.put(f"\nERRO: {type(e).__name__}: {e}\n")
        finally:
            self.rodando = False
            self.root.after(0, lambda: self._fim_treino(r))

    def _fim_treino(self, r):
        self.progresso.stop()
        self.btn.state(["!disabled"])
        for b in self.botoes_ext:
            b.state(["!disabled"])
        if not r:
            self.lbl_status_ext.config(text="nao concluido (veja o log)",
                                       foreground="#a00")
            return
        c = r["cxc"]
        resumo = (f"recuperacao {r['identicos']}/{r['testados']}, MLP classe x "
                  f"contra-classe F1 cabecalho "
                  f"{c['header']['mlp']['f1'] * 100:.0f}% / rodape "
                  f"{c['footer']['mlp']['f1'] * 100:.0f}% (SVM "
                  f"{c['header']['svm']['f1'] * 100:.0f}% / "
                  f"{c['footer']['svm']['f1'] * 100:.0f}%)")
        if r["aprovada"]:
            self._montar_tipos()
            self.lbl_status_ext.config(text=f"{r['nome']} APROVADA: {resumo}",
                                       foreground="#060")
            messagebox.showinfo(
                "Dejavu Forensics 2.0",
                f"{r['nome']} APROVADA e adicionada ao software.\n\n{resumo}\n\n"
                f"Ja aparece em 'Tipos a recuperar', nos modos Usuario e "
                f"Desenvolvedor.\n\nRelatorio de treinamento:\n{r['relatorio']}")
        else:
            self.lbl_status_ext.config(text=f"{r['nome']} REPROVADA: {resumo}",
                                       foreground="#a00")
            messagebox.showwarning(
                "Dejavu Forensics 2.0",
                f"{r['nome']} REPROVADA - nao entrou no software.\n\n"
                + "\n".join(r["motivos"]) +
                f"\n\nUse {extensoes.RECOMENDADO} arquivos e treine de novo."
                f"\n\nRelatorio de treinamento:\n{r['relatorio']}")

    # ----------------------------------------------------------------- modos
    def _aplicar_modo(self):
        """Usuario mostra o minimo; Desenvolvedor mostra tudo, mais a area de
        extensoes novas."""
        pesquisa = self.modo.get() == "pesquisa"
        for w in self.linha_base:
            if pesquisa:
                w.grid()
            else:
                w.grid_remove()
        if pesquisa:
            self.quadro_params.pack(fill="x", padx=6, pady=3,
                                    after=self.quadro_tipos)
            self.quadro_ext.pack(fill="x", padx=6, pady=3,
                                 before=self.quadro_acao)
        else:
            self.quadro_params.pack_forget()
            self.quadro_ext.pack_forget()
        self.lbl_modo.config(
            text=("base de referencia, auditoria, parametros abertos e "
                  "criacao de extensoes novas") if pesquisa else
            ("aponte a origem e a pasta de saida"))

    def _aplicar_automatico(self):
        ligado = self.automatico.get()
        for w in getattr(self, "manuais", []):
            try:
                if isinstance(w, ttk.Combobox):
                    w.state(["disabled"] if ligado else ["!disabled",
                                                         "readonly"])
                else:
                    w.state(["disabled"] if ligado else ["!disabled"])
            except tk.TclError:
                pass
        if ligado:
            self._decidir_sozinho()
        else:
            self.lbl_auto.config(text="ajuste manual", foreground="#a60")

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
                          (f" ({acc * 100:.1f}%)" if acc else ""))
            self.sem_ml.set(False)
        else:
            self.sem_ml.set(True)
            partes.append("sem modelo treinado: so estrutura")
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
                partes.append("geometria nao reconhecida: usando o padrao")
        self.lbl_auto.config(text="  ".join(partes), foreground="#060")

    # --------------------------------------------------------------- comuns
    def _linha_caminho(self, pai, linha, rotulo, var, comando):
        w1 = ttk.Label(pai, text=rotulo)
        w1.grid(row=linha, column=0, sticky="w", padx=6, pady=3)
        w2 = ttk.Entry(pai, textvariable=var)
        w2.grid(row=linha, column=1, sticky="ew", padx=6, pady=3)
        w3 = ttk.Button(pai, text="...", width=4, command=comando)
        w3.grid(row=linha, column=2, padx=6, pady=3)
        return (w1, w2, w3)

    def _marcar(self, valor):
        for v in self.tipos.values():
            v.set(valor)

    def _escolher_imagem(self):
        p = filedialog.askopenfilename(
            title="Selecione a imagem pericial",
            filetypes=(("Imagens de disco", "*.img *.dd *.raw *.001"),
                       ("Todos os arquivos", "*.*")))
        if p:
            self.imagem.set(p)
            if self.automatico.get():
                self._decidir_sozinho()

    def _escolher_dispositivo(self):
        disp = listar_dispositivos()
        if not disp:
            messagebox.showwarning(
                "Dejavu Forensics 2.0",
                "Nenhum disco fisico encontrado.\n\n"
                "No Windows a leitura crua de pendrive ou HD exige executar "
                "como administrador.")
            return

        topo = tk.Toplevel(self.root)
        topo.title("Selecionar pendrive ou HD")
        topo.geometry("560x300")
        topo.transient(self.root)
        topo.grab_set()
        ttk.Label(topo, text="Escolha o dispositivo a periciar:").pack(
            anchor="w", padx=10, pady=(10, 4))
        lista = tk.Listbox(topo, font=("Consolas", 9))
        lista.pack(fill="both", expand=True, padx=10)
        for caminho, desc in disp:
            lista.insert("end", f"{caminho}   {desc}")
        if not eh_administrador():
            ttk.Label(topo, foreground="#a00",
                      text="Sem privilegio de administrador: a leitura vai "
                           "falhar.\nFeche e abra como administrador."
                      ).pack(anchor="w", padx=10, pady=4)

        def confirmar():
            sel = lista.curselection()
            if sel:
                self.imagem.set(disp[sel[0]][0])
                if self.automatico.get():
                    self._decidir_sozinho()
                topo.destroy()

        rodape = ttk.Frame(topo)
        rodape.pack(fill="x", padx=10, pady=8)
        ttk.Button(rodape, text="Selecionar", command=confirmar).pack(side="left")
        ttk.Button(rodape, text="Cancelar",
                   command=topo.destroy).pack(side="left", padx=6)
        lista.bind("<Double-Button-1>", lambda _e: confirmar())

    def _escolher_pasta(self, var):
        p = filedialog.askdirectory()
        if p:
            var.set(p)

    def _escrever(self, txt):
        self.log.insert("end", txt)
        self.log.see("end")

    def _drenar(self):
        try:
            while True:
                self._escrever(self.fila.get_nowait())
        except queue.Empty:
            pass
        self.root.after(120, self._drenar)

    # ------------------------------------------------------------- execucao
    def _executar(self):
        if self.rodando:
            return
        origem = self.imagem.get()
        dispositivo = origem.startswith("\\\\.\\") or origem.startswith("/dev/")
        if not dispositivo and not os.path.isfile(origem):
            messagebox.showerror(
                "Dejavu Forensics 2.0",
                "Selecione uma imagem .dd/.img valida, ou um pendrive/HD "
                "pelo botao 'Pendrive / HD'.")
            return
        if dispositivo and not eh_administrador():
            messagebox.showerror(
                "Dejavu Forensics 2.0",
                "Ler um dispositivo fisico exige privilegio de "
                "administrador.\n\nFeche e abra como administrador.")
            return
        if not self.saida.get():
            messagebox.showerror("Dejavu Forensics 2.0",
                                 "Selecione a pasta de saida.")
            return
        escolhidos = tuple(c for c, v in self.tipos.items() if v.get())
        if not escolhidos:
            messagebox.showerror("Dejavu Forensics 2.0",
                                 "Selecione ao menos um tipo.")
            return
        if self.automatico.get():
            self._decidir_sozinho()

        self.rodando = True
        self.btn.state(["disabled"])
        self.progresso.start(12)
        threading.Thread(target=self._trabalho, args=(escolhidos,),
                         daemon=True).start()

    def _trabalho(self, escolhidos):
        pesquisa = self.modo.get() == "pesquisa"
        try:
            modelos = None
            banco_svm = None
            if not self.sem_ml.get() and self.modelo.get() == "svm":
                from dejavu_forensics import svm16
                banco_svm = svm16.carregar_banco(MODELOS)
                if banco_svm is None:
                    self.fila.put("SVM nao encontrado; seguindo so com a "
                                  "estrutura.\n")
            elif not self.sem_ml.get():
                modelos = train.load_models(MODELOS, self.fex.get(),
                                            self.modelo.get())
                if not any(modelos.values()):
                    self.fila.put("Nenhum modelo treinado encontrado; "
                                  "seguindo so com a estrutura.\n")
                    modelos = None

            self.fila.put(
                f"\nRecuperando {len(escolhidos)} tipos de "
                f"{os.path.basename(self.imagem.get())}\n"
                f"   atributos {self.fex.get()}, modelo {self.modelo.get()}, "
                f"rodape {self.rodape.get()}\n"
                f"   cluster {self.cluster.get()}, "
                f"offset {self.offset.get()}\n")
            todos = len(escolhidos) == len(formats.CLASSES)
            c = carver.Carver(self.imagem.get(), self.saida.get(),
                              models=modelos, mode=self.fex.get(),
                              cluster=self.cluster.get(),
                              offset=self.offset.get(),
                              use_ml=not self.sem_ml.get(),
                              types=None if todos else escolhidos,
                              verbose=False, rodape=self.rodape.get(),
                              svm_bank=banco_svm,
                              delimitador=delimitador.padrao(
                                  cluster=self.cluster.get())
                              if self.rodape.get() == "sequencial" else None)
            st = c.run()
            selos = delimitador.gravar_selos(c.selos, self.saida.get())
            if selos:
                self.fila.put(f"selo de certeza: {selos}\n")
            self.fila.put(
                f"\n{st['arquivos']} arquivos recuperados em {st['tempo_s']} s "
                f"({st['bytes'] / 1e6:.1f} MB)\n"
                f"{st['clusters_lidos']} clusters lidos, "
                f"{st['candidatos']} candidatos, "
                f"{st['descartados']} descartados\n\n")
            for cls, n in sorted(st["por_classe"].items(), key=lambda x: -x[1]):
                self.fila.put(f"   {cls:<8} {n}\n")

            if self.remontar.get() or pesquisa:
                self.fila.put("\nRemontando fragmentados ...\n")
                r = resgate.remontar_fragmentados(c, verbose=False)
                self.fila.put(f"   {r['remontados']} remontados de "
                              f"{r['tentados']} candidatos\n")
            if self.resgatar.get() or pesquisa:
                self.fila.put("Resgatando arquivos sem cabecalho ...\n")
                r = resgate.sem_cabecalho(c, verbose=False)
                if r.get("erro"):
                    self.fila.put(f"   nao foi possivel: {r['erro']}\n")
                else:
                    self.fila.put(f"   {r['resgatados']} resgatados de "
                                  f"{r['clusters_examinados']} clusters "
                                  f"livres\n")

            indice = None
            if pesquisa and self.base.get() and os.path.isdir(self.base.get()):
                self.fila.put("\nIndexando a base original ...\n")
                indice = audit.indexar_base(
                    self.base.get(), os.path.join(DADOS, "rotulos.csv"))
                self.fila.put(f"   {len(indice)} hashes unicos na base\n")
                reg_a = audit.auditar(self.saida.get(), indice)
                self.fila.put("\n" + audit.tabela(reg_a, st["tempo_s"]) + "\n")
                audit.gravar_csv(reg_a, os.path.join(self.saida.get(),
                                                     "auditoria.csv"))

            if self.confirmar_cxc.get() and os.path.exists(os.path.join(
                    MODELOS, "cxc", "manifesto.json")):
                from dejavu_forensics import classe_contraclasse
                csv_cxc = os.path.normpath(self.saida.get()) + "_confirmacao.csv"
                self.fila.put("\nClasse x contra-classe (SVM e MLP) ...\n")
                classe_contraclasse.confirmar(
                    self.saida.get(), csv_cxc,
                    classe_contraclasse.Banco(os.path.join(MODELOS, "cxc")),
                    log=lambda x: self.fila.put(x + "\n"))
                self.fila.put(f"   {csv_cxc}\n")

            self.fila.put("\nOrganizando a pasta de saida ...\n")
            reg = organizar.organizar(
                self.saida.get(), indice_base=indice,
                progresso=lambda t: self.fila.put(f"   {t}\n"))
            texto = organizar.relatorio(
                reg, self.saida.get(), origem=self.imagem.get(),
                tempo_s=st["tempo_s"],
                modo="Pesquisa" if pesquisa else "Recuperacao")
            self.fila.put("\n" + texto + "\n")
        except Exception as e:                      # noqa: BLE001
            self.fila.put(f"\nERRO: {type(e).__name__}: {e}\n")
        finally:
            self.rodando = False
            self.root.after(0, self._terminar)

    def _terminar(self):
        self.progresso.stop()
        self.btn.state(["!disabled"])


if __name__ == "__main__":
    raiz = tk.Tk()
    App(raiz)
    raiz.mainloop()

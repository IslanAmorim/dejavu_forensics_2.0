"""
Extensoes novas, aprendidas a partir de exemplos (comando nova-extensao).

O Dejavu 1.0 acrescentava uma extensao treinando um SVM e gerando um
programa C inteiro por extensao. Aqui a extensao vira DADO -- assinatura de
inicio e regra de fim, gravadas em extensoes.json -- e o mesmo motor de
carving passa a tratar a extensao nova como trata as 16 iniciais.

Como a regra e aprendida, a partir de uma pasta com exemplos:

  inicio  o prefixo comum a todos os exemplos (o numero magico). Numero de
          versao no fim do prefixo e descartado: "%PDF-1." vira "%PDF-",
          senao um PDF 2.0 deixaria de ser achado.
  fim     hipoteses tiradas dos proprios exemplos:
            tamanho   o cabecalho grava o tamanho do arquivo (BMP, WAV, AVI)
            marcador  o arquivo termina num marcador fixo (%%EOF do PDF),
                      no primeiro ou no ultimo que aparecer
            nenhum    fecha no proximo cabecalho ou em clusters zerados
          Cada hipotese e testada de verdade: os exemplos sao gravados numa
          imagem dd, com ruido aleatorio entre eles (o que o wipe deixa), o
          carver recupera e o resultado e conferido byte a byte. Fica a
          hipotese que devolve mais arquivos identicos.

Por que nao treinar uma rede: com assinatura propria, o inicio ja decide a
classe, e com regra de fim o tamanho tambem sai exato. E o argumento da
tese -- a estrutura delimita melhor que o classificador (orcamento de erro).
A rede so e indispensavel quando o formato divide container com outro (ZIP,
OLE2): esse caso e recusado aqui, com a explicacao.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import struct
import sys
import tempfile
import time

import numpy as np

from . import formats
from .idioma import _

CLUSTER = 4096
MAX_LEITURA = 64 << 20
MINIMO = 10                        # exemplos minimos para aprender
RECOMENDADO = 1000                 # o mesmo de cada classe da base da tese
SOBRA = b"\r\n\t \x00"             # bytes que costumam vir depois do marcador
LIMIAR = 0.80                      # aprovacao: rede e recuperacao >= 80%


def _raiz() -> str:
    # Pacote do sistema (.deb): dados gravaveis do usuario ficam fora de /usr/share.
    if os.environ.get("DEJAVU_HOME"):
        return os.environ["DEJAVU_HOME"]
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


ARQUIVO = os.path.join(_raiz(), "extensoes.json")
PASTA_EXEMPLOS = os.path.join(_raiz(), "extensoes_novas")
DADOS = os.path.join(_raiz(), "dados")
MODELOS = os.path.join(_raiz(), "modelos")
# Redes com as extensoes novas: pasta propria. Os modelos das 16 classes,
# que sustentam os numeros da tese, nunca sao sobrescritos.
MODELOS_EXT = os.path.join(MODELOS, "com_extensoes")
MODELOS_EXT_ORIGINAL = MODELOS_EXT + "_original"   # as 50, antes da 1a criada


# ------------------------------------------------------------ persistencia
def carregar() -> dict:
    if not os.path.exists(ARQUIVO):
        return {}
    try:
        with open(ARQUIVO, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        print(_("aviso: {arquivo} ilegivel ({e}); extensoes novas ignoradas",
                arquivo=ARQUIVO, e=e),
              file=sys.stderr)
        return {}


def _gravar(defs: dict):
    tmp = ARQUIVO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(defs, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, ARQUIVO)


# ------------------------------------------------------------ registro
# Arquivo so comeca em inicio de cluster. O Carver grava aqui o da imagem; 512
# (o setor) e o valor seguro quando nao se sabe.
PASSO = 512


def _proximo_inicio(data: bytes) -> int:
    """Primeiro cluster (depois do 0) onde comeca um arquivo conhecido."""
    # Janela crescente: o proximo inicio quase sempre esta perto, e sem isso
    # cada assinatura varreria centenas de MB a cada chamada.
    janela = 1 << 20
    while True:
        melhor = _inicio_ate(data, min(janela, len(data)))
        if melhor is not None:
            return melhor
        if janela >= len(data):
            return len(data)
        janela *= 4


def _inicio_ate(data: bytes, limite: int) -> int | None:
    melhor = limite
    for magic, off, fam in formats.MAGICS:
        # Assinatura curta ("BM", "MZ") aparece por acaso dentro de outros
        # arquivos: so conta se o resto do cabecalho tambem conferir.
        valida = formats.EXTRA_VALIDA.get(fam)
        if len(magic) < 3 and not valida:
            continue
        i = data.find(magic, PASSO + off, melhor + off + len(magic))
        while i != -1 and i - off < melhor:
            s = i - off
            if s % PASSO == 0 and (not valida or valida(data[s:s + 4096])):
                melhor = s
                break
            i = data.find(magic, i + 1, melhor + off + len(magic))
    return melhor if melhor < limite else None


def _funcao_fim(d: dict):
    """Funcao data -> fim exato (ou None), segundo a regra aprendida."""
    fim = d["fim"]
    ini = len(bytes.fromhex(d["assinatura"])) + d.get("offset", 0)
    if fim["tipo"] == "tamanho":
        off, fmt, delta = fim["offset"], fim["formato"], fim["delta"]
        n = struct.calcsize(fmt)

        def por_tamanho(data: bytes):
            if len(data) < off + n:
                return None
            v = struct.unpack_from(fmt, data, off)[0] + delta
            return v if v > ini else None
        return por_tamanho

    marca = bytes.fromhex(fim["marcador"])
    sobra = frozenset(bytes.fromhex(fim.get("sobra", "")))
    smax = int(fim.get("sobra_max", 0))
    ultimo = fim.get("modo") == "ultimo"

    def por_marcador(data: bytes):
        if ultimo:
            p = data.rfind(marca, ini, _proximo_inicio(data))
        else:
            p = data.find(marca, ini)
        if p < 0:
            return None
        e = p + len(marca)
        k = 0
        while k < smax and e < len(data) and data[e] in sobra:
            e += 1
            k += 1
        return e
    return por_marcador


def registrar(nome: str, d: dict):
    """Poe (ou atualiza) a extensao nas tabelas do formats e do carver."""
    f = formats
    if nome not in f.CLASSES:
        f.CLASSES.append(nome)
        f.LABEL[nome] = max(f.LABEL.values()) + 1   # nunca repete
    f.EXT[nome] = d["extensao"]
    sig = bytes.fromhex(d["assinatura"])
    f.MAGICS[:] = [m for m in f.MAGICS if m[2] != nome] + \
        [(sig, int(d.get("offset", 0)), nome)]
    f.UNAMBIGUOUS[nome] = nome
    estrutural = d["fim"]["tipo"] != "nenhum"
    if estrutural:
        f.EXTRA_END[nome] = _funcao_fim(d)
        f.EXTRA_ESTRUTURAL.add(nome)
    else:
        f.EXTRA_END.pop(nome, None)
        f.EXTRA_ESTRUTURAL.discard(nome)
    marca = d["fim"].get("marcador")
    f.EXTRA_TERMINATORS[nome] = (bytes.fromhex(marca),) \
        if d["fim"]["tipo"] == "marcador" else ()
    f.EXTRA_MAX[nome] = int(d.get("teto_mb", 256)) << 20

    carver = sys.modules.get(__package__ + ".carver")
    if carver is not None:                 # ja importado: atualiza tambem
        carver.STRUCTURAL = frozenset(
            (set(carver.STRUCTURAL) - {nome}) | ({nome} if estrutural else set()))
        carver.TERMINATORS[nome] = f.EXTRA_TERMINATORS[nome]
        carver.MAX_SIZE[nome] = f.EXTRA_MAX[nome]


_REGISTRADO = False


def ativar_definicao(nome: str, d: dict):
    """Ativa uma extensao: do catalogo (catalogo.py) ou aprendida (regra)."""
    if d.get("catalogo"):
        from . import catalogo
        catalogo.ativar(nome)
    else:
        registrar(nome, d)
    # O numero da classe e o mesmo do treino: as redes gravadas dependem dele.
    if d.get("rotulo"):
        formats.LABEL[nome] = int(d["rotulo"])


def carregar_e_registrar():
    """Registra as extensoes do extensoes.json (uma vez por processo)."""
    global _REGISTRADO
    if _REGISTRADO:
        return
    _REGISTRADO = True
    defs = carregar()
    for nome in sorted(defs, key=lambda n: defs[n].get("rotulo", 10 ** 6)):
        try:
            ativar_definicao(nome, defs[nome])
        except (KeyError, ValueError, struct.error) as e:
            print(_("aviso: extensao {nome} com definicao invalida ({e})",
                    nome=nome, e=e),
                  file=sys.stderr)


# ------------------------------------------------------------ aprendizado
def _ler_exemplos(pasta: str):
    out = []
    for nome in sorted(os.listdir(pasta)):
        p = os.path.join(pasta, nome)
        if not os.path.isfile(p) or nome.upper().startswith("LEIA-ME"):
            continue
        tam = os.path.getsize(p)
        if 64 <= tam <= MAX_LEITURA:
            with open(p, "rb") as fh:
                out.append((nome, fh.read()))
    return out


def _assinatura(dados: list[bytes]) -> bytes:
    """Prefixo comum; tolera ate 10% de exemplos fora do padrao."""
    cont = {}
    for d in dados:
        cont[d[:2]] = cont.get(d[:2], 0) + 1
    dois, n = max(cont.items(), key=lambda x: x[1])
    if n < 0.9 * len(dados):
        return b""
    sig = os.path.commonprefix([d[:16] for d in dados if d[:2] == dois])
    # Numero de versao no fim do prefixo ("%PDF-1.") muda de arquivo para
    # arquivo: corta antes do primeiro digito, se sobrarem 4+ bytes.
    for i, b in enumerate(sig):
        if i >= 4 and 0x30 <= b <= 0x39:
            sig = sig[:i].rstrip(b".")
            break
    return sig


def _hipoteses(dados: list[bytes], ini: int) -> list[dict]:
    hip = []
    # 1) tamanho gravado no cabecalho
    for fmt in ("<I", ">I", "<Q", ">Q"):
        n = struct.calcsize(fmt)
        for off in range(0, 64 - n + 1):
            vals, deltas = [], set()
            for d in dados:
                if len(d) < off + n:
                    break
                v = struct.unpack_from(fmt, d, off)[0]
                vals.append(v)
                deltas.add(len(d) - v)
            else:
                if len(deltas) == 1 and len(set(vals)) > 1:
                    delta = deltas.pop()
                    if abs(delta) <= 1024:
                        hip.append({"tipo": "tamanho", "offset": off,
                                    "formato": fmt, "delta": delta})
                        break
        if hip:
            break
    # 2) marcador fixo no fim
    caudas = [d[-64:] for d in dados]
    limpas = [c.rstrip(SOBRA) for c in caudas]
    marca = os.path.commonprefix([c[::-1] for c in limpas])[::-1][-16:]
    # Quebra de linha antes do marcador ("\n%%EOF") varia entre geradores
    # (\r, \r\n): o marcador fica so com a parte fixa.
    if len(marca.lstrip(SOBRA)) >= 2:
        marca = marca.lstrip(SOBRA)
    if len(marca) >= 2:
        sobras = [c[len(l):] for c, l in zip(caudas, limpas)]
        sobra = sorted(set(b for s in sobras for b in s))
        smax = min(max(len(s) for s in sobras), 4)
        for modo in ("primeiro", "ultimo"):
            hip.append({"tipo": "marcador", "marcador": marca.hex(),
                        "modo": modo, "sobra": bytes(sobra).hex(),
                        "sobra_max": smax})
    # 3) sem regra de fim
    hip.append({"tipo": "nenhum"})
    return hip


def _conflito(sig: bytes, off: int, nome: str) -> str | None:
    for magic, moff, fam in formats.MAGICS:
        if fam == nome or moff != off:
            continue
        if magic.startswith(sig) or sig.startswith(magic):
            return fam
    return None


def autoteste(nome: str, exemplos: list[bytes], semente: int = 7) -> int:
    """Grava os exemplos numa imagem dd, recupera e conta os identicos."""
    from . import carver
    tmp = tempfile.mkdtemp(prefix="dejavu_ext_")
    try:
        img = os.path.join(tmp, "teste.dd")
        rng = random.Random(semente)
        with open(img, "wb") as fh:
            fh.write(b"\x00" * CLUSTER * 4)
            for d in exemplos:
                fh.write(d)
                fh.write(rng.randbytes((-len(d)) % CLUSTER))
                fh.write(rng.randbytes(CLUSTER * rng.randint(0, 2)))
        saida = os.path.join(tmp, "rec")
        carver.Carver(img, saida, models=None, use_ml=False, verbose=False,
                      types=(nome,)).run()
        esperados = {hashlib.sha256(d).hexdigest() for d in exemplos}
        achados = set()
        for a in os.listdir(saida):
            with open(os.path.join(saida, a), "rb") as fh:
                achados.add(hashlib.sha256(fh.read()).hexdigest())
        return len(esperados & achados)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ treino da rede
def _clusters(arquivos: list[bytes]):
    """Atributos (modo ext) do cabecalho, do rodape e de ate 3 corpos de cada
    arquivo -- mesma regra do corpus.build que montou o treino das 16, com a
    sobra do ultimo cluster como ela e no disco (delimitador.repor_slack)."""
    from . import corpus, features
    from .delimitador import repor_slack
    rng = np.random.default_rng(len(arquivos))
    H, F, B = [], [], []
    for d in arquivos:
        _h, _f, bs = corpus._clusters_of(d)
        H.append(repor_slack(d[:CLUSTER], rng))
        F.append(repor_slack(d[(len(d) - 1) // CLUSTER * CLUSTER:], rng))
        B.extend(bs)
    vazio = np.zeros((0, features.EXT_LEN), dtype=np.float32)
    return tuple(features.matrix(lst, "ext") if lst else vazio
                 for lst in (H, F, B))


def _juntar(data: dict, extras) -> dict:
    """Acrescenta atributos de classes novas a um conjunto de treino.

    extras: [(rotulo, cabecalhos, rodapes, corpos, repeticoes)]. Com poucos
    exemplos contra ~1000 por classe antiga, a classe nova sumiria no
    treino; repetir os exemplos (sobreamostragem) equilibra o peso.
    """
    out = dict(data)
    for rot, H, F, B, rep in extras:
        for key, X in (("head", H), ("foot", F), ("body", B)):
            if len(X) == 0:
                continue
            Xr = np.repeat(X, rep, axis=0)
            out["X_" + key] = np.concatenate([out["X_" + key], Xr])
            out["y_" + key] = np.concatenate(
                [out["y_" + key], np.full(len(Xr), rot, dtype=np.int16)])
    return out


def _xy(F: dict, part: str, seed: int):
    """O mesmo que train.build_xy, sobre atributos ja calculados: para
    cabecalho e rodape, corpos sorteados entram como NEG."""
    if part == "body":
        return F["X_body"], F["y_body"]
    key = "head" if part == "header" else "foot"
    pos, ypos = F["X_" + key], F["y_" + key]
    rng = np.random.default_rng(seed)
    n_neg = min(len(F["X_body"]), len(pos))
    idx = rng.choice(len(F["X_body"]), size=n_neg, replace=False)
    return (np.concatenate([pos, F["X_body"][idx]]),
            np.concatenate([ypos, np.full(n_neg, formats.NEG_LABEL,
                                          dtype=np.int16)]))


def _base_atributos() -> dict:
    """Atributos das 16 classes iniciais (ver corpus.carregar_atributos)."""
    from . import corpus
    if os.path.exists(os.path.join(DADOS, "atributos_ext_real.npz")):
        return corpus.carregar_atributos(DADOS, "ext_real")
    if not any(os.path.exists(os.path.join(DADOS, f))
               for f in ("atributos_ext.npz", "clusters.npz")):
        raise ValueError(_("falta dados/atributos_ext.npz (os atributos das 16 "
                         "classes da tese); sem ele a rede nao pode ser "
                         "treinada"))
    return corpus.carregar_atributos(DADOS, "ext")


def _repeticoes(base: dict, n_arquivos: int) -> int:
    por_classe = np.bincount(base["y_head"].astype(np.int64))[1:]
    alvo = float(np.median(por_classe[por_classe > 0]))
    return max(1, int(round(alvo / max(n_arquivos, 1))))


ARQ_ATRIB_EXT = os.path.join(DADOS, "atributos_extensoes.npz")


def carregar_banco_ext() -> dict:
    """{classe: (cabecalhos, rodapes, corpos)} -- atributos das extensoes
    ja aprovadas. Guardar atributos (e nao os arquivos) deixa retreinar as
    redes com TODAS as extensoes sem precisar dos milhares de exemplos."""
    if not os.path.exists(ARQ_ATRIB_EXT):
        return {}
    z = np.load(ARQ_ATRIB_EXT)
    nomes = {k.split("__")[0] for k in z.files}
    return {n: tuple(z[f"{n}__{p}"].astype(np.float32) for p in "hfb")
            for n in nomes}


def gravar_banco_ext(banco: dict):
    arrs = {}
    for n, (H, F, B) in banco.items():
        arrs[f"{n}__h"] = H.astype(np.float16)
        arrs[f"{n}__f"] = F.astype(np.float16)
        arrs[f"{n}__b"] = B.astype(np.float16)
    os.makedirs(DADOS, exist_ok=True)
    tmp = ARQ_ATRIB_EXT + ".tmp.npz"
    np.savez_compressed(tmp, **arrs)
    os.replace(tmp, ARQ_ATRIB_EXT)


def _outras_aprovadas(excluir=()):
    """[(classe, cabecalhos, rodapes, corpos)] das extensoes aprovadas com
    rede, tirados do banco de atributos (excluindo as que vao ser treinadas
    de novo agora)."""
    if isinstance(excluir, str):
        excluir = (excluir,)
    defs = carregar()
    banco = carregar_banco_ext()
    return [(n, *banco[n]) for n in banco
            if n not in excluir and defs.get(n, {}).get("rede")
            and n in formats.LABEL]


def avaliar_rede(nome: str, treino: list[bytes], teste: list[bytes],
                 log=print, info: dict | None = None) -> dict:
    """Treina as 3 redes com a classe nova e mede em arquivos separados.

    As 16 classes antigas: 80% treino / 20% teste. A classe nova: os arquivos
    de teste nunca entram no treino. Mede o F1 da classe nova (acerto que
    pune tanto deixar de reconhecer quanto chamar outra coisa de nova).
    """
    from sklearn.metrics import accuracy_score, f1_score, recall_score

    from . import train
    base = _base_atributos()
    rng = np.random.default_rng(1)
    tr, te = {}, {}
    for key in ("head", "foot", "body"):
        idx = rng.permutation(len(base["X_" + key]))
        c = int(len(idx) * 0.8)
        for k in ("X_", "y_"):
            tr[k + key] = base[k + key][idx[:c]]
            te[k + key] = base[k + key][idx[c:]]
    rot = formats.LABEL[nome]
    rep = _repeticoes(base, len(treino))
    extras = [(rot, *_clusters(treino), rep)]
    outras = _outras_aprovadas(nome)
    for outro, H, F, B in outras:
        extras.append((formats.LABEL[outro], H, F, B,
                       _repeticoes(base, len(H))))
    tr = _juntar(tr, extras)
    te = _juntar(te, [(rot, *_clusters(teste), 1)])
    if info is not None:
        info.update({"repeticoes": rep,
                     "outras_extensoes": [o[0] for o in outras],
                     "amostras_treino": {k: int(len(tr["X_" + k])) for k in
                                         ("head", "foot", "body")},
                     "amostras_teste": {k: int(len(te["X_" + k])) for k in
                                        ("head", "foot", "body")}})

    res = {}
    nomes = {"header": "cabecalho", "footer": "rodape", "body": "corpo"}
    for part in train.PARTS:
        t0 = time.time()
        Xtr, ytr = _xy(tr, part, seed=1)
        Xte, yte = _xy(te, part, seed=2)
        est = train._estimator("mlp", 1).fit(Xtr, ytr)
        p = est.predict(Xte)
        nova = yte == rot
        res[part] = {
            "f1": float(f1_score(yte, p, labels=[rot], average=None,
                                 zero_division=0)[0]),
            "acerto": float(recall_score(yte, p, labels=[rot], average=None,
                                         zero_division=0)[0]),
            "acuracia_16_classes": float(accuracy_score(yte[~nova], p[~nova])),
            "amostras_teste": int(nova.sum()),
        }
        r = res[part]
        log(_("      rede de {nomes:<9} {nome}: F1 {f1:5.1f}%  acerto "
              "{acerto:5.1f}%  ({amostras_teste} clusters de teste)   16 "
              "classes: {acuracia_16_classes:5.1f}%   [{t0:.0f} s]",
              nomes=nomes[part],
              nome=nome,
              f1=r['f1'] * 100,
              acerto=r['acerto'] * 100,
              amostras_teste=r['amostras_teste'],
              acuracia_16_classes=r['acuracia_16_classes'] * 100,
              t0=time.time() - t0))
    return res


def avaliar_cxc(nome: str, treino: list[bytes], teste: list[bytes],
                log=print):
    """SVM e MLP da classe nova contra a contra-classe (todas as outras do
    software, em partes iguais): e esta medida que aprova a extensao."""
    from . import classe_contraclasse as cc
    div = cc.separar(cc.carregar_base(excluir=(nome,)))
    div[nome] = {}
    for parte, arqs in (("tr", treino), ("te", teste)):
        H, F, _B = _clusters(arqs)
        div[nome][parte] = {"header": H, "footer": F}
    res = [cc.treinar_um(div, nome, p) for p in cc.POSICOES]
    for r in res:
        log(_("      {posicao:<9} SVM ({kernel}) F1 {f1:5.1f}%   MLP F1 "
              "{f12:5.1f}%   ({n} clusters de teste)",
              posicao=cc.NOME_POS[r['posicao']],
              kernel=r['kernel'],
              f1=r['svm']['f1'] * 100,
              f12=r['mlp']['f1'] * 100,
              n=r['mlp']['n']))
    return {r["posicao"]: cc._publico(r) for r in res}, res


def treinar_final(nome: str, todos: list[bytes], log=print):
    """Redes finais, com todos os exemplos, em modelos/com_extensoes."""
    base = _base_atributos()
    H, F, B = _clusters(todos)
    extras = [(formats.LABEL[nome], H, F, B, _repeticoes(base, len(todos)))]
    nomes_ext = [nome]
    for outro, Ho, Fo, Bo in _outras_aprovadas(nome):
        extras.append((formats.LABEL[outro], Ho, Fo, Bo,
                       _repeticoes(base, len(Ho))))
        nomes_ext.append(outro)
    data = _juntar(base, extras)
    # Antes da primeira extensao criada, guarda as redes das 50: remover a
    # extensao depois volta a elas exatamente (ver remover).
    if os.path.isdir(MODELOS_EXT) and not os.path.isdir(MODELOS_EXT_ORIGINAL) \
            and all(d.get("catalogo") for d in carregar().values()):
        shutil.copytree(MODELOS_EXT, MODELOS_EXT_ORIGINAL)
    banco = carregar_banco_ext()
    banco[nome] = (H, F, B[:2 * len(todos)])
    gravar_banco_ext(banco)
    _gravar_redes(data, nomes_ext, log)


def _gravar_redes(data: dict, nomes_ext: list, log=print):
    """Treina as 3 redes MLP e troca modelos/com_extensoes so no fim."""
    import joblib

    from . import train
    novo = MODELOS_EXT + ".novo"
    shutil.rmtree(novo, ignore_errors=True)
    os.makedirs(novo)
    for part in train.PARTS:
        X, y = _xy(data, part, seed=1)
        est = train._estimator("mlp", 1).fit(X, y)
        joblib.dump({"estimator": est, "mode": "ext", "part": part,
                     "kind": "mlp", "classes": est.classes_.tolist(),
                     "extensoes": nomes_ext},
                    os.path.join(novo, f"{part}_ext_mlp.joblib"))
        log(_("      rede de {part} gravada", part=part))
    shutil.rmtree(MODELOS_EXT, ignore_errors=True)
    os.replace(novo, MODELOS_EXT)


def mostrar(b: bytes) -> str:
    """Bytes legiveis: texto como texto, o resto como \\xNN."""
    esc = {10: "\\n", 13: "\\r", 9: "\\t"}
    return "".join(chr(c) if 32 <= c < 127 else esc.get(c, f"\\x{c:02x}")
                   for c in b)


def descrever(d: dict) -> str:
    fim = d["fim"]
    if fim["tipo"] == "tamanho":
        return (_("tamanho gravado no cabecalho (byte {offset}, "
                  "{formato}-endian{delta})",
                  offset=fim['offset'],
                  formato=_('little') if fim['formato'][0] == '<' else _('big'),
                  delta=_(", ajuste {d}", d=fim['delta']) if fim['delta'] else ''))
    if fim["tipo"] == "marcador":
        m = bytes.fromhex(fim["marcador"])
        return _("marcador '{mostrar}' ({modo} que aparecer)",
                 mostrar=mostrar(m),
                 modo={"primeiro": _("primeiro"), "ultimo": _("ultimo")}.get(
                     fim['modo'], fim['modo']))
    return _("sem regra: fecha no proximo cabecalho (aproximado)")


def aprender(extensao: str, pasta: str | None = None,
             assinatura: str | None = None, log=print) -> dict:
    ext = extensao.lower().lstrip(".")
    nome = ext.upper()
    if not ext.isalnum():
        raise ValueError(_("use so letras e numeros na extensao (ex.: psd)"))
    existentes = carregar()
    if nome in formats.CLASSES and (nome not in existentes or
                                    existentes[nome].get("catalogo")):
        raise ValueError(_("{nome} ja e uma das extensoes do software (veja "
                           "nova-extensao --listar)", nome=nome))
    pasta = pasta or os.path.join(PASTA_EXEMPLOS, ext)
    if not os.path.isdir(pasta):
        os.makedirs(pasta, exist_ok=True)
        raise ValueError(_("criei a pasta {pasta}: coloque nela {recomendado} "
                           "ou mais arquivos .{ext} e rode de novo",
                           pasta=pasta, recomendado=RECOMENDADO, ext=ext))

    exemplos = _ler_exemplos(pasta)
    log(_("[1/6] {exemplos} exemplos em {pasta}",
          exemplos=len(exemplos), pasta=pasta))
    if len(exemplos) < MINIMO:
        raise ValueError(_("poucos exemplos ({exemplos}); use {recomendado} "
                           "arquivos .{ext}, como cada classe da tese",
                           exemplos=len(exemplos),
                           recomendado=RECOMENDADO,
                           ext=ext))
    if len(exemplos) < RECOMENDADO:
        log(_("      aviso: a tese usa {recomendado} arquivos por classe; com "
              "{exemplos} a rede tende a nao passar de {limiar:.0f}%",
              recomendado=RECOMENDADO,
              exemplos=len(exemplos),
              limiar=LIMIAR * 100))

    dados = [d for _, d in exemplos]
    sig = bytes.fromhex(assinatura.replace(" ", "")) if assinatura \
        else _assinatura(dados)
    if len(sig) < 2:
        raise ValueError(_("os exemplos nao comecam com bytes em comum; informe "
                         "a assinatura com --assinatura (ex.: '25 50 44 46')"))
    fam = _conflito(sig, 0, nome)
    if fam:
        raise ValueError(
            _("a assinatura {sig} e a mesma da familia {fam}: esta extensao e "
              "um {fam} por dentro (ex.: .epub/.apk sao ZIP, .msi e OLE2). "
              "Ela nao se distingue pelo inicio; precisa de regra interna "
              "propria e de retreino da rede", sig=sig.hex(' '), fam=fam))
    fora = [n for n, d in exemplos if not d.startswith(sig)]
    validos = [d for d in dados if d.startswith(sig)]
    log(_("[2/6] assinatura de inicio: {sig}  ('{mostrar}')",
          sig=sig.hex(' ').upper(), mostrar=mostrar(sig))
        + (_("  -- {fora} exemplos fora do padrao, ignorados", fora=len(fora)) if fora else ""))

    # aprende com 2/3; o outro 1/3 so serve para medir (estrutura e rede)
    rng = random.Random(1)
    rng.shuffle(validos)
    corte = max(1, len(validos) * 2 // 3)
    treino, teste = validos[:corte], validos[corte:]
    hip = _hipoteses(treino, len(sig))
    log(_("[3/6] estrutura: testando {hip} regras de fim em {teste} exemplos "
          "separados (imagem dd + conferencia byte a byte)",
          hip=len(hip), teste=len(teste)))

    base = {"extensao": ext, "assinatura": sig.hex(), "offset": 0,
            "teto_mb": max(64, (max(len(d) for d in validos) * 4) >> 20)}
    melhor, hip_res = None, []
    for h in hip:
        d = dict(base, fim=h)
        registrar(nome, d)
        n = autoteste(nome, teste)
        hip_res.append((descrever(d), n))
        log(_("      {descrever:<58} {n}/{teste} identicos",
              descrever=descrever(d), n=n, teste=len(teste)))
        if melhor is None or n > melhor[1]:
            melhor = (d, n)
    d, n = melhor
    registrar(nome, d)
    taxa_estrutura = n / len(teste)

    log(_("[4/6] treinando as redes MLP com a classe {nome} junto com as "
          "demais (alguns minutos)...", nome=nome))
    t_rede = time.time()
    info_rede: dict = {}
    rede = avaliar_rede(nome, treino, teste, log, info_rede)
    log(_("      classe x contra-classe (SVM e MLP)..."))
    cxc, cxc_modelos = avaliar_cxc(nome, treino, teste, log)
    f1_min = min(cxc[p]["mlp"]["f1"] for p in cxc)
    motivos = []
    if taxa_estrutura < LIMIAR:
        motivos.append(_("recuperacao de teste {taxa_estrutura:.0f}% (precisa "
                         ">= {limiar:.0f}%)",
                         taxa_estrutura=taxa_estrutura * 100,
                         limiar=LIMIAR * 100))
    if f1_min < LIMIAR:
        motivos.append(_("MLP classe x contra-classe com F1 {f1_min:.0f}% no "
                         "cabecalho/rodape (precisa >= {limiar:.0f}%)",
                         f1_min=f1_min * 100, limiar=LIMIAR * 100))
    tamanhos = sorted(len(x) for x in validos)
    resultado = {"nome": nome, "definicao": d, "identicos": n,
                 "testados": len(teste), "fora_do_padrao": fora,
                 "rede": rede, "cxc": cxc, "aprovada": not motivos,
                 "motivos": motivos,
                 "pasta": pasta, "n_exemplos": len(exemplos),
                 "n_validos": len(validos), "n_treino": len(treino),
                 "n_teste": len(teste), "hipoteses": hip_res,
                 "info_rede": info_rede,
                 "tamanhos": (tamanhos[0], tamanhos[len(tamanhos) // 2],
                              tamanhos[-1]),
                 "tempo_rede_s": round(time.time() - t_rede)}
    if motivos:
        log(_("[5/6] REPROVADA: ") + "; ".join(motivos))
        log(_("[6/6] nada foi gravado; o software continua como estava"))
        resultado["relatorio"] = escrever_relatorio(resultado)
        log(_("      relatorio de treinamento: {relatorio}",
              relatorio=resultado['relatorio']))
        return resultado

    log(_("[5/6] APROVADA: treinando as redes finais com todos os exemplos..."))
    treinar_final(nome, validos, log)
    from . import classe_contraclasse
    classe_contraclasse.gravar(cxc_modelos, acrescentar=True)
    d["cxc"] = cxc
    d["autoteste"] = {"exemplos": len(teste), "identicos": n,
                      "separados": True}
    d["rede"] = {p: {k: round(v, 4) if isinstance(v, float) else v
                     for k, v in r.items()} for p, r in rede.items()}
    d["rotulo"] = formats.LABEL[nome]
    d["criada"] = time.strftime("%Y-%m-%d %H:%M")
    existentes[nome] = d
    _gravar(existentes)
    log(_("[6/6] {nome} adicionada ao software ({arquivo}; redes em "
          "{modelos_ext})",
          nome=nome, arquivo=ARQUIVO, modelos_ext=MODELOS_EXT))
    resultado["relatorio"] = escrever_relatorio(resultado)
    log(_("      relatorio de treinamento: {relatorio}",
          relatorio=resultado['relatorio']))
    return resultado


AUTOR = "Islan Amorim Bezerra"
PASTA_RELATORIOS = os.path.join(_raiz(), "relatorios_extensoes")


def escrever_relatorio(r: dict) -> str:
    """Relatorio de treinamento com todo o arcabouco do experimento."""
    import platform

    import sklearn

    from . import features, train
    os.makedirs(PASTA_RELATORIOS, exist_ok=True)
    d = r["definicao"]
    sig = bytes.fromhex(d["assinatura"])
    pct = lambda v: f"{v * 100:.1f}%"
    mlp = train._estimator("mlp", 1)[-1]
    info = r.get("info_rede", {})
    L = []
    w = L.append
    w("=" * 78)
    w(_("  DEJAVU FORENSICS 2.0 - RELATORIO DE TREINAMENTO DE EXTENSAO NOVA"))
    w(_("  Extensao: {nome} (.{extensao})    Resultado: {aprovada}",
        nome=r['nome'],
        extensao=d['extensao'],
        aprovada=_('APROVADA') if r['aprovada'] else _('REPROVADA')))
    w(_("  Desenvolvido por {autor}", autor=AUTOR))
    w("=" * 78)
    w(f"Data .............. {time.strftime('%d/%m/%Y %H:%M')}")
    w(_("Ambiente .......... Python {platform} ({platform2}), scikit-learn "
        "{version}, numpy {version2}",
        platform=platform.python_version(),
        platform2=platform.system(),
        version=sklearn.__version__,
        version2=np.__version__))
    w("")
    w("1. DADOS")
    w(_("   pasta de exemplos ....... {pasta}", pasta=r['pasta']))
    w(_("   arquivos lidos .......... {n_exemplos}  (recomendado: "
        "{recomendado}, como cada classe da base da tese)",
        n_exemplos=r['n_exemplos'], recomendado=RECOMENDADO))
    w(_("   com a assinatura ........ {n_validos}  (fora do padrao, "
        "ignorados: {fora_do_padrao})",
        n_validos=r['n_validos'], fora_do_padrao=len(r['fora_do_padrao'])))
    t = r["tamanhos"]
    w(_("   tamanho (min/med/max) ... {t:,} / {t2:,} / {t3:,} bytes",
        t=t[0], t2=t[1], t3=t[2])
      .replace(",", "."))
    w(_("   divisao ................. {n_treino} para aprender (2/3), "
        "{n_teste} so para medir (1/3, nunca vistos no treino)",
        n_treino=r['n_treino'], n_teste=r['n_teste']))
    w("")
    w(_("2. REGRA DE INICIO (numero magico)"))
    w(_("   assinatura .............. {sig}  ('{mostrar}'), no byte {offset}",
        sig=sig.hex(' ').upper(),
        mostrar=mostrar(sig),
        offset=d.get('offset', 0)))
    w(_("   aprendida como o prefixo comum aos exemplos; numero de versao no"))
    w(_("   fim do prefixo e descartado. Conferido contra as assinaturas das"))
    w(_("   extensoes do software: nao colide com nenhuma familia existente."))
    w("")
    w(_("3. REGRA DE FIM - hipoteses testadas numa imagem dd"))
    w(_("   (exemplos de teste gravados em sequencia, ruido aleatorio entre eles"))
    w(_("    como o wipe deixa; recuperados e conferidos por SHA-256)"))
    for desc, n in r["hipoteses"]:
        marca = "  <- escolhida" if desc == descrever(d) else ""
        w(f"   {desc:<58} {n:>4}/{r['n_teste']}{marca}")
    w(_("   recuperacao da regra escolhida: {identicos}/{testados} = "
        "{identicos2}",
        identicos=r['identicos'],
        testados=r['testados'],
        identicos2=pct(r['identicos'] / max(r['testados'], 1))))
    w("")
    w(_("4. REDES NEURAIS (MLP) - treino com a classe nova junto com as demais"))
    w(_("   arquitetura ............. MLP {hidden_layer_sizes}, {activation}, "
        "{solver}, alpha {alpha}, lote {batch_size}, taxa "
        "{learning_rate_init}, ate {max_iter} epocas, parada antecipada "
        "({n_iter_no_change} sem melhora)",
        hidden_layer_sizes=mlp.hidden_layer_sizes,
        activation=mlp.activation,
        solver=mlp.solver,
        alpha=mlp.alpha,
        batch_size=mlp.batch_size,
        learning_rate_init=mlp.learning_rate_init,
        max_iter=mlp.max_iter,
        n_iter_no_change=mlp.n_iter_no_change))
    w(_("   atributos ............... ext: histograma normalizado (256) + 10 "
        "medidas = {ext_len} entradas", ext_len=features.EXT_LEN))
    w(_("   redes ................... cabecalho (inicio de arquivo), rodape "
        "(fim), corpo (meio)"))
    w(_("   16 classes antigas ...... 80% treino / 20% teste "
        "(dados/clusters.npz)"))
    if info:
        w(_("   sobreamostragem ......... exemplos da classe nova repetidos "
            "{repeticoes}x (equilibra contra ~1000 por classe antiga)",
            repeticoes=info.get('repeticoes')))
        if info.get("outras_extensoes"):
            w(_("   outras extensoes ........ {outras_extensoes} "
                "(reaprendidas junto)",
                outras_extensoes=', '.join(info['outras_extensoes'])))
        a, b = info.get("amostras_treino", {}), info.get("amostras_teste", {})
        w(_("   clusters de treino ...... cabecalho {head}, rodape {foot}, "
            "corpo {body}",
            head=a.get('head'), foot=a.get('foot'), body=a.get('body')))
        w(_("   clusters de teste ....... cabecalho {head}, rodape {foot}, "
            "corpo {body}",
            head=b.get('head'), foot=b.get('foot'), body=b.get('body')))
    w("")
    w(f"   {'rede':<10}{'F1 nova':>9}{'acerto nova':>13}{'clusters':>10}"
      f"{'16 classes':>12}")
    nomes = {"header": "cabecalho", "footer": "rodape", "body": "corpo"}
    for p in ("header", "footer", "body"):
        x = r["rede"][p]
        w(f"   {nomes[p]:<10}{pct(x['f1']):>9}{pct(x['acerto']):>13}"
          f"{x['amostras_teste']:>10}{pct(x['acuracia_16_classes']):>12}")
    w(_("   F1 = equilibrio entre achar a classe nova e nao confundir as outras"))
    w(_("   com ela. '16 classes' = acuracia das classes antigas na mesma rede."))
    w(_("   tempo de treino e avaliacao: {tempo_rede_s} s",
        tempo_rede_s=r.get('tempo_rede_s', '?')))
    w("")
    w(_("4b. CLASSE x CONTRA-CLASSE (protocolo do mestrado, balanceado)"))
    w(f"   {'posicao':<12}{'SVM F1':>9}{'kernel':>9}{'MLP F1':>9}{'clusters':>10}")
    for p, x in r["cxc"].items():
        w(f"   {nomes[p]:<12}{pct(x['svm']['f1']):>9}{x['kernel']:>9}"
          f"{pct(x['mlp']['f1']):>9}{x['mlp']['n']:>10}")
    w(_("   contra-classe: as outras extensoes do software em partes iguais;"))
    w(_("   arquivos de teste fora do treino; sobra do cluster como no disco."))
    w("")
    w(_("5. CRITERIO DE APROVACAO"))
    w(_("   recuperacao de teste >= {pct}  E  F1 da MLP classe x "
        "contra-classe >= {pct} no cabecalho e no rodape", pct=pct(LIMIAR)))
    if r["aprovada"]:
        w(_("   DECISAO: APROVADA - a extensao entrou no software."))
        w(f"     regra ............ {ARQUIVO}")
        w(_("     redes finais ..... {modelos_ext}", modelos_ext=MODELOS_EXT))
        w(_("     (treinadas de novo com TODOS os exemplos; carve, interface e"))
        w(_("      auditoria passam a usa-las sozinhos)"))
    else:
        w(_("   DECISAO: REPROVADA - nada foi gravado; o software continua igual."))
        for m in r["motivos"]:
            w(f"     motivo: {m}")
        w(_("     sugestao: use {recomendado} exemplos e treine de novo.",
            recomendado=RECOMENDADO))
    w(_("   Os modelos das 16 classes iniciais (pasta modelos/) nao sao alterados."))
    w("")
    w("6. FUNDAMENTO")
    w(_("   A extensao e reconhecida em dois niveis, como na tese: a ESTRUTURA"))
    w(_("   (inicio e fim) delimita o arquivo byte a byte; a REDE reconhece a"))
    w(_("   classe pelo conteudo do cluster - o que permite confirmar o tipo e"))
    w(_("   resgatar arquivo cujo cabecalho foi destruido. A aprovacao exige os"))
    w(_("   dois, medidos em exemplos que nao participaram do aprendizado."))
    w("")
    w(_("Dejavu Forensics 2.0 - desenvolvido por {autor}", autor=AUTOR))
    texto = "\n".join(L) + "\n"
    nome_arq = f"treino_{r['nome']}_{time.strftime('%Y%m%d_%H%M')}.txt"
    caminho = os.path.join(PASTA_RELATORIOS, nome_arq)
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write(texto)
    return caminho


def remover(extensao: str, log=print) -> bool:
    """Tira uma extensao criada com nova-extensao; as 50 ficam.

    As redes de modelos/com_extensoes conhecem a classe removida e sao
    refeitas sem ela: se nao sobrou extensao criada, volta a copia das 50
    guardada antes da primeira (exata); se sobrou, retreina com o banco de
    atributos. Depois saem os classificadores classe x contra-classe, os
    atributos e a regra dela.
    """
    defs = carregar()
    nome = extensao.lower().lstrip(".").upper()
    if nome not in defs:
        return False
    if defs[nome].get("catalogo"):
        raise ValueError(_("{nome} e uma das 50 extensoes do software; so sai "
                           "extensao criada com nova-extensao", nome=nome))
    resto = {n: d for n, d in defs.items() if n != nome}
    if os.path.isdir(MODELOS_EXT_ORIGINAL) and \
            all(d.get("catalogo") for d in resto.values()):
        novo = MODELOS_EXT + ".novo"
        shutil.rmtree(novo, ignore_errors=True)
        shutil.copytree(MODELOS_EXT_ORIGINAL, novo)
        shutil.rmtree(MODELOS_EXT, ignore_errors=True)
        os.replace(novo, MODELOS_EXT)
        log(_("redes das 50 extensoes restauradas"))
    elif os.path.isdir(MODELOS_EXT):
        # ponytail: retreina com os atributos guardados em float16; as redes
        # ficam proximas, nao identicas, as de antes da extensao removida.
        log(_("refazendo as redes sem a extensao removida (alguns minutos)..."))
        base = _base_atributos()
        outras = _outras_aprovadas(nome)
        _gravar_redes(_juntar(base, [(formats.LABEL[n], H, F, B,
                                      _repeticoes(base, len(H)))
                                     for n, H, F, B in outras]),
                      [n for n, *_ in outras], log)
    from . import classe_contraclasse
    classe_contraclasse.tirar(nome)
    banco = carregar_banco_ext()
    if banco.pop(nome, None) is not None:
        gravar_banco_ext(banco)
    _gravar(resto)
    return True


def redes_ativas() -> bool:
    """Ha extensao aprovada com rede treinada (modelos/com_extensoes)?"""
    return os.path.exists(os.path.join(MODELOS_EXT, "header_ext_mlp.joblib")) \
        and any(d.get("rede") for d in carregar().values())


# O formats importa este modulo no fim dele, e este importa o formats no
# topo. Seja qual for importado primeiro, quem chegar aqui com as tabelas
# prontas registra as extensoes -- uma vez so (ver _REGISTRADO).
carregar_e_registrar()

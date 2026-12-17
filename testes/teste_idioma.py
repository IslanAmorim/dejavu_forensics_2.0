"""Todo texto marcado com _() ou N_() tem traducao inglesa, com os mesmos campos."""
import ast, os, string, sys
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ.pop("DEJAVU_LANG", None)
from dejavu_forensics import idioma                     # noqa: E402
from dejavu_forensics.textos_en import EN               # noqa: E402

ARQUIVOS = [os.path.join(RAIZ, "dejavu_forensics_gui.py")] + [
    os.path.join(RAIZ, "dejavu_forensics", n)
    for n in sorted(os.listdir(os.path.join(RAIZ, "dejavu_forensics")))
    if n.endswith(".py") and n != "textos_en.py"]


def marcados(caminho):
    """(linha, texto, nomes passados a _() ou None se nao passou nenhum)."""
    with open(caminho, encoding="utf-8") as fh:
        arvore = ast.parse(fh.read())
    for no in ast.walk(arvore):
        if isinstance(no, ast.Call) and isinstance(no.func, ast.Name) \
                and no.func.id in ("_", "N_") and no.args \
                and isinstance(no.args[0], ast.Constant) \
                and isinstance(no.args[0].value, str):
            nomes = {k.arg for k in no.keywords} if no.keywords else None
            yield no.lineno, no.args[0].value, nomes


def campos(texto):
    return {c for _t, c, _f, _cv in string.Formatter().parse(texto) if c}


usados, erros = set(), []
for caminho in ARQUIVOS:
    nome = os.path.relpath(caminho, RAIZ)
    for linha, texto, nomes in marcados(caminho):
        usados.add(texto)
        if nomes is not None and nomes != campos(texto):
            erros.append(f"{nome}:{linha} campos do texto != nomes passados: {texto!r}")
        if texto not in EN:
            erros.append(f"{nome}:{linha} sem traducao: {texto!r}")
        elif campos(texto) != campos(EN[texto]):
            erros.append(f"{nome}:{linha} campos diferentes: {texto!r}")
        elif texto.count("%") != EN[texto].count("%"):
            erros.append(f"{nome}:{linha} numero de % diferente: {texto!r}")
assert not erros, "\n".join(erros)

# A troca de idioma e a escolha gravada funcionam (sem tocar a do usuario).
os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = os.path.join(
    RAIZ, "testes", "_config_idioma")
try:
    idioma.definir("en")
    assert idioma._("Recuperar arquivos") == "Recover files"
    assert idioma._("{n} de {t} tipos marcados", n=3, t=50) == "3 of 50 types checked"
    idioma.definir("pt", salvar=True)
    assert idioma._("Recuperar arquivos") == "Recuperar arquivos"
    idioma._atual = None
    assert idioma.atual() == "pt", "a escolha gravada nao foi lida"
    os.environ["DEJAVU_LANG"] = "en"
    idioma._atual = None
    assert idioma.atual() == "en", "DEJAVU_LANG deveria valer mais que a escolha"
finally:
    os.environ.pop("DEJAVU_LANG", None)
    arq = idioma.arquivo_escolha()
    if os.path.exists(arq):
        os.remove(arq)
        os.rmdir(os.path.dirname(arq))
        os.rmdir(os.path.dirname(os.path.dirname(arq)))

sobra = sorted(set(EN) - usados)
print(f"{len(usados)} textos marcados, todos com traducao inglesa")
if sobra:
    print(f"aviso: {len(sobra)} traducoes sem uso (pode apagar):")
    for t in sobra:
        print("  ", repr(t)[:90])

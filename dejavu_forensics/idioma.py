"""
Idioma das mensagens: ingles ou portugues do Brasil.

O texto e escrito em portugues no proprio codigo, dentro de _("..."); a
traducao inglesa fica em textos_en.py, indexada por esse mesmo texto. Texto
sem traducao sai em portugues -- o testes/teste_idioma.py acusa a falta
antes de ela chegar a alguem.

Qual idioma vale, nesta ordem:
  1. a variavel DEJAVU_LANG (en ou pt), que a opcao --lang preenche;
  2. a escolha gravada pela janela ou pelo instalador, no arquivo
     ~/.config/dejavu-forensics/idioma (no Windows, em %APPDATA%);
  3. o idioma do sistema: portugues se comecar com "pt";
  4. ingles.
"""

from __future__ import annotations

import os

IDIOMAS = {"en": "English", "pt": "Português"}
_atual: str | None = None


def arquivo_escolha() -> str:
    """Onde fica gravada a escolha feita na janela ou no instalador."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
            os.path.expanduser("~"), ".config")
    return os.path.join(base, "dejavu-forensics", "idioma")


def _codigo(valor) -> str | None:
    v = str(valor or "").strip().lower()
    if v.startswith(("pt", "portug")):
        return "pt"
    if v.startswith(("en", "engl")):
        return "en"
    return None


def _do_sistema() -> str:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        valor = os.environ.get(var)
        if valor:
            return "pt" if _codigo(valor) == "pt" else "en"
    if os.name == "nt":
        try:
            import ctypes
            # Idioma da interface do Windows; idioma primario 0x16 = portugues.
            if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x16:
                return "pt"
        except (AttributeError, OSError):
            pass
    return "en"


def detectar() -> str:
    escolha = _codigo(os.environ.get("DEJAVU_LANG"))
    if escolha:
        return escolha
    try:
        with open(arquivo_escolha(), encoding="utf-8") as fh:
            escolha = _codigo(fh.read())
    except OSError:
        escolha = None
    return escolha or _do_sistema()


def atual() -> str:
    global _atual
    if _atual is None:
        _atual = detectar()
    return _atual


def definir(codigo: str, salvar: bool = False) -> str:
    """Troca o idioma; com salvar=True a escolha vale nas proximas vezes."""
    global _atual
    _atual = _codigo(codigo) or "en"
    if salvar:
        caminho = arquivo_escolha()
        try:
            os.makedirs(os.path.dirname(caminho), exist_ok=True)
            with open(caminho, "w", encoding="utf-8") as fh:
                fh.write(_atual + "\n")
        except OSError:
            pass                    # sem onde gravar: vale so nesta execucao
    return _atual


def _(texto: str, **campos) -> str:
    """O texto no idioma atual, com os campos {nome} preenchidos."""
    if atual() != "pt":
        from .textos_en import EN
        texto = EN.get(texto, texto)
    return texto.format(**campos) if campos else texto


def N_(texto: str) -> str:
    """Marca um texto para traducao sem traduzir agora (tabelas fixas)."""
    return texto

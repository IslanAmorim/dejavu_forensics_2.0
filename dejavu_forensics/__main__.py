import os
import sys

# Chamado com o Python do sistema (sem numpy)? No Linux, troca para o .venv
# criado pelo INSTALAR_E_RODAR.sh, em vez de quebrar com ModuleNotFoundError.
_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_VENV = os.path.join(_RAIZ, ".venv")
if not getattr(sys, "frozen", False) and \
        os.path.exists(os.path.join(_VENV, "bin", "python")) and \
        os.path.realpath(sys.prefix) != os.path.realpath(_VENV):
    os.environ["PYTHONPATH"] = _RAIZ + os.pathsep + os.environ.get("PYTHONPATH", "")
    _PY = os.path.join(_VENV, "bin", "python")
    os.execv(_PY, [_PY, "-m", "dejavu_forensics"] + sys.argv[1:])

from .cli import main  # noqa: E402

sys.exit(main())

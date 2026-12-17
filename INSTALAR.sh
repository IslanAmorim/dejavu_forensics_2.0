#!/usr/bin/env bash
# ============================================================================
#  Dejavu Forensics 2.0 - instalacao no Kali / Debian / Ubuntu
#  Desenvolvido por Islan Amorim Bezerra
#
#      bash INSTALAR.sh
#
#  Faz tudo: programas que faltam, ambiente Python, icone na area de trabalho
#  e no menu, e um teste no final. Rodar de novo atualiza ou conserta.
#  So pede senha (sudo) se faltar algum programa do sistema.
# ============================================================================
set -u
# com "sudo bash", instala para o usuario, nao para o root
if [ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != root ]; then
  exec sudo -u "$SUDO_USER" -H bash "${BASH_SOURCE[0]}" "$@"
fi
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
DIR="$(pwd)"
LOG="$DIR/instalacao.log"
: > "$LOG"

passo() { printf '\n\033[1m[%s] %s\033[0m\n' "$1" "$2"; }
erro() {
  printf '\n\033[31mNAO DEU CERTO: %s\033[0m\n' "$1"
  echo "Detalhes em: $LOG"
  tail -n 5 "$LOG"
  exit 1
}

echo "=============================================="
echo "  Dejavu Forensics 2.0 - instalacao"
echo "  Desenvolvido por Islan Amorim Bezerra"
echo "=============================================="

passo 1/4 "Programas do sistema"
faltam=()
command -v python3 >/dev/null 2>&1 || faltam+=(python3)
python3 -c 'import venv, ensurepip' >/dev/null 2>&1 || faltam+=(python3-venv)
python3 -c 'import tkinter' >/dev/null 2>&1 || faltam+=(python3-tk)
if [ ${#faltam[@]} -gt 0 ]; then
  echo "Instalando: ${faltam[*]} (vai pedir a sua senha)"
  command -v apt-get >/dev/null 2>&1 || erro "instale ${faltam[*]} e rode de novo"
  sudo apt-get update >> "$LOG" 2>&1 || true
  sudo apt-get install -y "${faltam[@]}" >> "$LOG" 2>&1 || erro "apt-get install ${faltam[*]}"
fi
echo "ok ($(python3 --version))"

passo 2/4 "Ambiente Python (na primeira vez baixa uns 70 MB da internet)"
TESTA='import numpy, scipy, sklearn, joblib, tkinter'
if .venv/bin/python -c "$TESTA" >/dev/null 2>&1; then
  echo "ja instalado"
else
  rm -rf .venv                     # ambiente de outro Python ou pela metade
  python3 -m venv .venv >> "$LOG" 2>&1 || erro "criacao do ambiente Python"
  .venv/bin/pip install --upgrade pip >> "$LOG" 2>&1
  # versoes do treinamento; se nao existirem para este Python, as atuais
  .venv/bin/pip install -r requirements.txt >> "$LOG" 2>&1 ||
    .venv/bin/pip install numpy scipy scikit-learn joblib >> "$LOG" 2>&1 ||
    erro "bibliotecas Python (confira a internet e rode de novo)"
  .venv/bin/python -c "$TESTA" >> "$LOG" 2>&1 || erro "bibliotecas Python"
  echo "ok"
fi

passo 3/4 "Icone na area de trabalho, no menu e comandos"
mkdir -p ~/.local/bin ~/.local/share/applications
cat > ~/.local/bin/dejavu <<EOF
#!/usr/bin/env bash
export PYTHONPATH="$DIR\${PYTHONPATH:+:\$PYTHONPATH}"
export PYTHONSAFEPATH=1   # outra pasta dejavu_forensics no diretorio atual nao entra
exec "$DIR/.venv/bin/python" -m dejavu_forensics "\$@"
EOF
cat > ~/.local/bin/dejavu-gui <<EOF
#!/usr/bin/env bash
cd "$DIR" && exec .venv/bin/python dejavu_forensics_gui.py "\$@"
EOF
chmod 755 ~/.local/bin/dejavu ~/.local/bin/dejavu-gui
# terminal novo ja acha os comandos "dejavu" e "dejavu-gui"
for rc in ~/.bashrc ~/.zshrc; do
  [ -f "$rc" ] && ! grep -q '# dejavu-forensics' "$rc" && printf '%s%s'     'case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) '     'PATH="$HOME/.local/bin:$PATH" ;; esac # dejavu-forensics' >> "$rc" && echo >> "$rc"
done
MESA=$(xdg-user-dir DESKTOP 2>/dev/null || true)
if [ -z "$MESA" ] || [ "$MESA" = "$HOME" ]; then MESA="$HOME/Desktop"; fi
mkdir -p "$MESA"
for destino in ~/.local/share/applications "$MESA"; do
  cat > "$destino/dejavu-forensics.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Dejavu Forensics 2.0
Comment=Recuperacao forense de arquivos em 50 formatos
Exec="$HOME/.local/bin/dejavu-gui"
Path=$DIR
Icon=$DIR/logo.png
Terminal=false
Categories=Utility;System;Security;
EOF
  chmod 755 "$destino/dejavu-forensics.desktop"
done
# marca o icone como confiavel: XFCE (Kali) e GNOME
A="$MESA/dejavu-forensics.desktop"
gio set -t string "$A" metadata::xfce-exe-checksum \
  "$(sha256sum "$A" | cut -d' ' -f1)" >/dev/null 2>&1 || true
gio set "$A" metadata::trusted true >/dev/null 2>&1 || true
update-desktop-database ~/.local/share/applications >/dev/null 2>&1 || true
echo "ok: $A"

passo 4/4 "Teste: recuperar um disco de exemplo formatado"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
.venv/bin/python -m dejavu_forensics carve disco_de_teste.img -o "$T/rec" \
  --sem-ml >> "$LOG" 2>&1 || erro "teste de recuperacao"
soma() { find "$1" -type f -exec sha256sum {} + | cut -d' ' -f1 | sort -u; }
iguais=$(comm -12 <(soma "$T/rec") <(soma gabarito) | wc -l)
total=$(soma gabarito | wc -l)
echo "$iguais de $total arquivos recuperados identicos (SHA-256)"
[ "$iguais" = "$total" ] || erro "o teste recuperou $iguais de $total"
formatos=$(.venv/bin/python -c 'from dejavu_forensics import formats as f; print(len(f.CLASSES))' 2>> "$LOG")

printf '\n\033[32m%s\033[0m\n' "PRONTO. Dejavu Forensics 2.0 instalado: $formatos formatos."
echo "Abra pelo icone na area de trabalho ou, num terminal novo, digite:  dejavu-gui"
echo "Para remover:  bash \"$DIR/DESINSTALAR.sh\""
if [ -z "${DEJAVU_SEM_ABRIR:-}" ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
  (setsid "$HOME/.local/bin/dejavu-gui" >/dev/null 2>&1 &)
fi

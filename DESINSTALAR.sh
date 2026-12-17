#!/usr/bin/env bash
# Remove os atalhos e o ambiente Python do Dejavu Forensics 2.0. As pastas com
# arquivos seus (recuperados, extensoes_novas, imagens) NAO sao apagadas.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
MESA=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
rm -f ~/.local/bin/dejavu ~/.local/bin/dejavu-gui \
      ~/.local/share/applications/dejavu-forensics.desktop \
      "$MESA/dejavu-forensics.desktop"
sed -i '/# dejavu-forensics$/d' ~/.bashrc ~/.zshrc 2>/dev/null
rm -rf .venv
if [ "$(cat "${XDG_CONFIG_HOME:-$HOME/.config}/dejavu-forensics/idioma" 2>/dev/null)" = pt ]; then
  echo "Atalhos e ambiente removidos. Para apagar o resto (inclusive o que voce"
  echo "recuperou), apague a pasta:  $(pwd)"
else
  echo "Shortcuts and environment removed. To delete the rest (including what you"
  echo "recovered), delete the folder:  $(pwd)"
fi

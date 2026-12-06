#!/bin/bash
# Instalador em uma linha:
#   curl -fsSL https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.sh | bash
# Baixa (ou atualiza) o projeto em ~/linkedin-convites-diarios e roda o instalador do Mac.
# Argumentos sao repassados: ... | bash -s -- --login   /   ... | bash -s -- --sem-teste
set -euo pipefail
REPO="https://github.com/giovaniocan/linkedin-convites-diarios"
SRC="$HOME/linkedin-convites-diarios"

[ "$(uname)" = "Darwin" ] || { echo "Por enquanto so funciona no Mac."; exit 1; }
command -v python3 >/dev/null || { echo "Instale o Python 3 primeiro: https://www.python.org/downloads/macos/"; exit 1; }

if command -v git >/dev/null && git --version >/dev/null 2>&1; then
  if [ -d "$SRC/.git" ]; then
    git -C "$SRC" pull -q --ff-only
  else
    rm -rf "$SRC"; git clone -q --depth 1 "$REPO" "$SRC"
  fi
else
  # sem git (Mac sem Command Line Tools): baixa o zip do GitHub
  TMP=$(mktemp -d)
  curl -fsSL "$REPO/archive/refs/heads/main.zip" -o "$TMP/r.zip"
  rm -rf "$SRC"; mkdir -p "$SRC"
  (cd "$TMP" && unzip -q r.zip && cp -R linkedin-convites-diarios-main/. "$SRC/")
  rm -rf "$TMP"
fi

cd "$SRC/scripts"
exec bash instalar_mac.sh "$@"

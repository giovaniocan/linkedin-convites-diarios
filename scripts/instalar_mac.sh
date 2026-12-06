#!/bin/bash
# Mantido por compatibilidade: o instalador agora e o instalar.py (Mac, Windows e Linux).
cd "$(dirname "$0")" && exec python3 instalar.py "$@"

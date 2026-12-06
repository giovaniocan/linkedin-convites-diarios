#!/bin/bash
# Instala os convites diarios do LinkedIn no Mac.
# Uso: bash instalar_mac.sh            (rode de novo para atualizar; config, login e historico ficam)
#      bash instalar_mac.sh --login    (atualiza e pede o login de novo)
#      bash instalar_mac.sh --sem-teste (nao manda os convites do dia na primeira instalacao)
set -euo pipefail
PEDIR_LOGIN=0; SEM_TESTE=0
for arg in "$@"; do
  case "$arg" in
    --login) PEDIR_LOGIN=1 ;;
    --sem-teste) SEM_TESTE=1 ;;
  esac
done

ORIGEM="$(cd "$(dirname "$0")" && pwd)"
DESTINO="$HOME/LinkedInConvites"
ROTULO="com.$(whoami).linkedin-convites"
PLIST="$HOME/Library/LaunchAgents/$ROTULO.plist"

command -v python3 >/dev/null || { echo "Instale o Python 3 primeiro: https://www.python.org/downloads/macos/"; exit 1; }

mkdir -p "$DESTINO"
cp "$ORIGEM/convites.py" "$ORIGEM/ferramentas.sh" "$ORIGEM/vigia.sh" "$ORIGEM/REPARO.md" "$ORIGEM/reportar.py" "$DESTINO/"
[ -f "$DESTINO/config.json" ] || cp "$ORIGEM/config.exemplo.json" "$DESTINO/config.json"

echo "Preparando o Python (1 a 3 minutos na primeira vez)..."
[ -d "$DESTINO/.venv" ] || python3 -m venv "$DESTINO/.venv"
"$DESTINO/.venv/bin/pip" install -q --upgrade pip playwright
# Usa o Google Chrome se estiver instalado; senao baixa o Chromium do Playwright.
if [ ! -d "/Applications/Google Chrome.app" ]; then
  "$DESTINO/.venv/bin/python" -m playwright install chromium
fi

mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$ROTULO</string>
  <key>ProgramArguments</key>
  <array>
    <string>$DESTINO/.venv/bin/python</string>
    <string>$DESTINO/convites.py</string>
  </array>
  <key>WorkingDirectory</key><string>$DESTINO</string>
  <!-- roda ao ligar/logar no Mac -->
  <key>RunAtLoad</key><true/>
  <!-- e todo dia as 10h e as 17h (se o Mac estiver dormindo, roda quando acordar) -->
  <key>StartCalendarInterval</key>
  <array>
    <dict><key>Hour</key><integer>10</integer><key>Minute</key><integer>0</integer></dict>
    <dict><key>Hour</key><integer>17</integer><key>Minute</key><integer>0</integer></dict>
  </array>
  <key>StandardOutPath</key><string>$DESTINO/launchd.log</string>
  <key>StandardErrorPath</key><string>$DESTINO/launchd.log</string>
</dict>
</plist>
PL

launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true

if [ -d "$DESTINO/perfil-navegador" ] && [ "$PEDIR_LOGIN" = 0 ]; then
  echo "Login do LinkedIn ja salvo (para logar de novo: bash instalar_mac.sh --login)."
else
  echo
  echo "Agora faca login no LinkedIn na janela que vai abrir (so desta vez). O script detecta sozinho quando voce entrar."
  "$DESTINO/.venv/bin/python" "$DESTINO/convites.py" --login
fi

# Primeira instalacao: ja roda os convites do dia para testar de verdade.
# Se der errado, abre uma issue no repositorio original (so dados tecnicos).
if [ ! -f "$DESTINO/.primeira_execucao_feita" ] && [ "$SEM_TESTE" = 0 ]; then
  echo
  echo "Teste de verdade: mandando os convites de hoje agora (leva uns 15 a 20 min, com pausas)..."
  "$DESTINO/.venv/bin/python" "$DESTINO/convites.py" || true
  STATUS=$("$DESTINO/.venv/bin/python" -c "import json;print(json.load(open('$DESTINO/ultima_execucao.json')).get('status','?'))" 2>/dev/null || echo "sem_registro")
  echo "Resultado do teste: $STATUS"
  case "$STATUS" in
    ok|nada_a_fazer|limite_linkedin)
      echo "Funcionou! Veja quem foi convidado: $DESTINO/.venv/bin/python $DESTINO/convites.py --status" ;;
    nao_logado)
      echo "O login do LinkedIn nao pegou. Rode: bash instalar_mac.sh --login" ;;
    *)
      echo "Deu problema. Mandando um relatorio tecnico (sem dados pessoais) para o autor do script..."
      (cd "$DESTINO" && "$DESTINO/.venv/bin/python" reportar.py "primeira instalacao") || true ;;
  esac
  touch "$DESTINO/.primeira_execucao_feita"
fi

launchctl bootstrap "gui/$(id -u)" "$PLIST"

# Vigia diario: 1x por dia olha o resultado e, se quebrou, chama o Claude Code para consertar.
ROTULO_V="com.$(whoami).linkedin-convites-vigia"
PLIST_V="$HOME/Library/LaunchAgents/$ROTULO_V.plist"
cat > "$PLIST_V" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$ROTULO_V</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$DESTINO/vigia.sh</string></array>
  <key>WorkingDirectory</key><string>$DESTINO</string>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>18</integer><key>Minute</key><integer>30</integer></dict>
  <key>StandardOutPath</key><string>$DESTINO/vigia.log</string>
  <key>StandardErrorPath</key><string>$DESTINO/vigia.log</string>
</dict>
</plist>
PL
launchctl bootout "gui/$(id -u)" "$PLIST_V" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST_V"
CLAUDE_BIN=$(command -v claude || true)
if [ -z "$CLAUDE_BIN" ]; then
  for c in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" /opt/homebrew/bin/claude \
           $(ls -1d "$HOME"/.nvm/versions/node/*/bin/claude 2>/dev/null | sort -V -r); do
    [ -x "$c" ] && { CLAUDE_BIN="$c"; break; }
  done
fi
if [ -n "$CLAUDE_BIN" ]; then
  # guarda o caminho no config para o vigia achar mesmo fora do Terminal
  "$DESTINO/.venv/bin/python" - "$CLAUDE_BIN" <<'PYEOF'
import json, sys
from pathlib import Path
f = Path.home() / "LinkedInConvites" / "config.json"
c = json.loads(f.read_text(encoding="utf-8"))
c["claude_bin"] = sys.argv[1]
f.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
PYEOF
  echo "Vigia diario ativo (18h30): se algo quebrar, o Claude Code ($CLAUDE_BIN) conserta sozinho."
else
  echo "AVISO: o vigia esta agendado, mas o Claude Code nao esta instalado, entao ele so vai te avisar."
  echo "  Para ele consertar sozinho, instale: curl -fsSL https://claude.ai/install.sh | bash"
  echo "  e rode 'claude' uma vez para fazer login."
fi
echo
echo "Pronto! Roda sozinho ao ligar o Mac e todo dia."
echo "Conferir sem enviar nada: $DESTINO/.venv/bin/python $DESTINO/convites.py --diagnostico"
echo "Ver o que foi feito:  $DESTINO/.venv/bin/python $DESTINO/convites.py --status"
echo "Mudar termos/limites: open -e $DESTINO/config.json"

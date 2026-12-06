#!/bin/bash
# Vigia diario: olha o que o robo de convites fez e, se deu problema, chama uma IA
# (Claude Code por padrao) para consertar sozinha. Chamado pelo launchd 1x por dia.
#   bash vigia.sh           checa e conserta se precisar
#   bash vigia.sh --forcar  chama a IA mesmo se estiver tudo ok (para testar)
set -uo pipefail
PASTA="$(cd "$(dirname "$0")" && pwd)"
PY="$PASTA/.venv/bin/python"
LOGV="$PASTA/vigia.log"
cd "$PASTA"
export USER="${USER:-$(id -un)}" LOGNAME="${LOGNAME:-$(id -un)}"
export PATH="$HOME/.local/bin:$HOME/.claude/local:/opt/homebrew/bin:/usr/local/bin:$PATH"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S')  $*" | tee -a "$LOGV"; }
avisar() {
  [ "$(uname)" = "Darwin" ] && osascript -e "display notification \"${2//\"/\'}\" with title \"$1\"" >/dev/null 2>&1
  true
}

# Espera uma execucao em andamento terminar (ate 2h)
for _ in $(seq 1 120); do [ -f .rodando ] || break; sleep 60; done

# Decide se tem problema (le a ultima execucao que nao foi teste)
DECISAO=$("$PY" - "${1:-}" <<'PYEOF'
import json, sys
from datetime import datetime, timedelta
from pathlib import Path
forcar = sys.argv[1] == "--forcar"
regs = []
if Path("execucoes.jsonl").exists():
    for l in Path("execucoes.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(l)
            if not r.get("teste"):
                regs.append(r)
        except Exception:
            pass
estado_v = json.loads(Path("vigia.json").read_text()) if Path("vigia.json").exists() else {}
if not regs:
    print("PROBLEMA|nenhuma execucao registrada ainda" if forcar else "OK|nenhuma execucao registrada ainda")
    sys.exit()
u = regs[-1]
idade = datetime.now() - datetime.fromisoformat(u["quando"])
if forcar:
    print(f"PROBLEMA|teste forcado (ultima: {u['status']})")
elif u["status"] == "nao_logado":
    print("HUMANO|sessao do LinkedIn expirou: rode bash instalar_mac.sh --login")
elif u["status"] in ("falhou", "erro", "parcial"):
    if estado_v.get("ultimo_tratado") == u["quando"]:
        print(f"OK|{u['status']} de {u['quando']} ja foi tratado")
    else:
        print(f"PROBLEMA|ultima execucao: {u['status']} ({u.get('enviados', 0)} enviados, pulados {u.get('pulados', {})})")
elif idade > timedelta(hours=36):
    print(f"PROBLEMA|o robo nao roda desde {u['quando']}")
else:
    print(f"OK|ultima execucao: {u['status']} ({u.get('enviados', '-')} enviados)")
PYEOF
)
TIPO="${DECISAO%%|*}"; MOTIVO="${DECISAO#*|}"
log "Checagem: $TIPO - $MOTIVO"

marcar_tratado() {
  "$PY" - <<'PYEOF'
import json
from pathlib import Path
u = None
for l in Path("execucoes.jsonl").read_text(encoding="utf-8").splitlines() if Path("execucoes.jsonl").exists() else []:
    r = json.loads(l)
    if not r.get("teste"):
        u = r
Path("vigia.json").write_text(json.dumps({"ultimo_tratado": u and u["quando"]}))
PYEOF
}

if [ "$TIPO" = "OK" ]; then exit 0; fi
if [ "$TIPO" = "HUMANO" ]; then
  avisar "Convites LinkedIn" "$MOTIVO"; exit 0
fi

# Comando da IA: config.json "comando_ia" (use {prompt} onde vai o texto). Padrao: Claude Code.
CMD=$("$PY" -c "import json;print(json.load(open('config.json')).get('comando_ia',''))" 2>/dev/null)
# Acha o Claude Code mesmo fora do PATH do launchd (nvm, Homebrew, instalador nativo)
CLAUDE_BIN=$("$PY" -c "import json;print(json.load(open('config.json')).get('claude_bin',''))" 2>/dev/null)
[ -x "$CLAUDE_BIN" ] || CLAUDE_BIN=$(command -v claude || true)
if [ -z "$CLAUDE_BIN" ]; then
  for c in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" /opt/homebrew/bin/claude /usr/local/bin/claude \
           $(ls -1d "$HOME"/.nvm/versions/node/*/bin/claude 2>/dev/null | sort -V -r) \
           $(ls -1d "$HOME"/.volta/bin/claude "$HOME"/.asdf/shims/claude 2>/dev/null); do
    [ -x "$c" ] && { CLAUDE_BIN="$c"; break; }
  done
fi
# claude instalado via npm/nvm precisa do node da mesma pasta no PATH
[ -n "$CLAUDE_BIN" ] && export PATH="$(dirname "$CLAUDE_BIN"):$PATH"
if [ -z "$CMD" ] && [ -z "$CLAUDE_BIN" ]; then
  log "Sem IA instalada (Claude Code). Avisando a pessoa."
  avisar "Convites LinkedIn" "Deu problema e nao achei o Claude Code para consertar. Veja vigia.log."
  marcar_tratado
  "$PY" reportar.py "falha sem IA para consertar" >> "$LOGV" 2>&1 || true
  exit 1
fi

bash ferramentas.sh backup | tee -a "$LOGV"
PROMPT="$(cat REPARO.md)

Motivo desta chamada: $MOTIVO"
log "Chamando a IA para consertar..."
if [ -n "$CMD" ]; then
  SAIDA=$(PROMPT="$PROMPT" bash -c "${CMD//\{prompt\}/\"\$PROMPT\"}" 2>&1)
else
  SAIDA=$("$CLAUDE_BIN" -p "$PROMPT" \
    --allowedTools "Read" "Edit" "Write" "Glob" "Grep" "Bash(bash ferramentas.sh:*)" "Bash(bash $PASTA/ferramentas.sh:*)" \
    --disallowedTools "WebFetch" "WebSearch" \
    --permission-mode acceptEdits 2>&1 </dev/null)
fi
echo "$SAIDA" >> "$LOGV"
RES=$(echo "$SAIDA" | grep -E "RESULTADO:" | tail -1)
if [ -z "$RES" ] && echo "$SAIDA" | grep -qiE "not logged in|/login|oauth.*expired|authentication"; then
  log "O Claude Code esta deslogado. Precisa da pessoa."
  bash ferramentas.sh restaurar >> "$LOGV" 2>&1
  avisar "Convites LinkedIn" "Deu problema e o Claude Code esta deslogado. Abra o Terminal, rode 'claude' e faca /login."
  exit 1
fi
log "IA terminou: ${RES:-sem linha RESULTADO}"

if bash ferramentas.sh validar >> "$LOGV" 2>&1; then
  marcar_tratado
  if echo "$RES" | grep -q "CONSERTADO"; then
    log "Validado. Rodando os convites pendentes agora."
    avisar "Convites LinkedIn" "Consertei o robo: ${RES#*CONSERTADO - }"
    launchctl kickstart "gui/$(id -u)/com.$(whoami).linkedin-convites" >/dev/null 2>&1 || true
  else
    avisar "Convites LinkedIn" "Vigia olhou: ${RES:-ok}"
  fi
else
  log "Conserto nao validou. Voltando o backup."
  bash ferramentas.sh restaurar >> "$LOGV" 2>&1
  marcar_tratado
  avisar "Convites LinkedIn" "Nao consegui consertar sozinho. ${RES#*RESULTADO: } Veja vigia.log."
  # avisa o autor do script (issue no repositorio original, so dados tecnicos)
  "$PY" reportar.py "vigia nao conseguiu consertar" >> "$LOGV" 2>&1 || true
fi

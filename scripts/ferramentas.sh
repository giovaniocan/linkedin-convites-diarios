#!/bin/bash
# Ferramentas que a IA do vigia pode usar. NENHUMA delas manda convite.
#   bash ferramentas.sh relatorio    ultimas execucoes + fim do log
#   bash ferramentas.sh diagnostico  abre a busca SEM clicar e salva relatorio
#   bash ferramentas.sh validar      compila o script, confere o config e roda o diagnostico
#   bash ferramentas.sh backup       guarda copia do convites.py e config.json
#   bash ferramentas.sh restaurar    volta o ultimo backup
set -uo pipefail
PASTA="$(cd "$(dirname "$0")" && pwd)"
PY="$PASTA/.venv/bin/python"
cd "$PASTA"

esperar_execucao() {
  for _ in $(seq 1 120); do
    [ -f "$PASTA/.rodando" ] || return 0
    sleep 60
  done
}

case "${1:-}" in
  relatorio)
    echo "== ultimas execucoes (execucoes.jsonl) =="; tail -n 10 execucoes.jsonl 2>/dev/null
    echo; echo "== fim do log =="; tail -n 40 convites.log 2>/dev/null
    echo; echo "== ultimo diagnostico =="; cat ultimo_diagnostico.json 2>/dev/null ;;
  diagnostico)
    esperar_execucao
    "$PY" convites.py --diagnostico; r=$?
    echo; cat ultimo_diagnostico.json 2>/dev/null
    d=$(ls -1d diagnostico/*/ 2>/dev/null | tail -1); [ -n "$d" ] && echo "Arquivos: ${d}resumo.json ${d}pagina.html ${d}tela.png"
    exit $r ;;
  validar)
    "$PY" -m py_compile convites.py || { echo "FALHOU: convites.py nao compila"; exit 1; }
    "$PY" -c "import json;json.load(open('config.json'))" || { echo "FALHOU: config.json invalido"; exit 1; }
    esperar_execucao
    rm -f ultimo_diagnostico.json
    "$PY" convites.py --diagnostico >/dev/null 2>&1
    [ -f ultimo_diagnostico.json ] || { echo "FALHOU: diagnostico nao rodou (login expirado ou LinkedIn fora do ar?)"; tail -n 5 convites.log; exit 1; }
    "$PY" - <<'PYEOF'
import json, sys
d = json.load(open("ultimo_diagnostico.json"))
print(json.dumps(d, ensure_ascii=False))
print("VALIDO" if d.get("ok") else "FALHOU: diagnostico nao achou botoes/links/conexoes em comum")
sys.exit(0 if d.get("ok") else 1)
PYEOF
    ;;
  backup)
    b="backups/$(date +%Y-%m-%d_%H%M%S)"; mkdir -p "$b"
    cp convites.py config.json "$b/" && echo "Backup em $b"
    total=$(ls -1d backups/*/ | wc -l)
    ls -1d backups/*/ | awk -v n="$total" 'NR <= n-15' | while read -r velho; do rm -rf "$velho"; done
    true ;;
  restaurar)
    b=$(ls -1d backups/*/ 2>/dev/null | tail -1)
    [ -n "$b" ] || { echo "Sem backup"; exit 1; }
    cp "$b/convites.py" "$b/config.json" . && echo "Restaurado de $b" ;;
  *)
    echo "uso: bash ferramentas.sh relatorio|diagnostico|validar|backup|restaurar"; exit 2 ;;
esac

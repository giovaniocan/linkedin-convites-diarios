"""
Ferramentas que o vigia (e voce) usa para checar e consertar. NENHUMA delas manda convite.
A IA de conserto nao roda nada disto: ela so edita copias na pasta conserto/.

  python ferramentas.py relatorio    ultimas execucoes + fim do log + ultimo diagnostico
  python ferramentas.py diagnostico  abre a busca SEM clicar e salva relatorio
  python ferramentas.py validar      compila o script, confere o config e roda o diagnostico
  python ferramentas.py backup       guarda copia do convites.py e config.json
  python ferramentas.py restaurar    volta o ultimo backup
"""
from __future__ import annotations

import json
import py_compile
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
import plataforma  # noqa: E402

# Sempre o Python do robo (tem o Playwright), mesmo se chamarem com outro python
_venv = plataforma.python_do_venv(PASTA)
PY = str(_venv) if _venv.exists() else sys.executable


def esperar_execucao(max_min: int = 120) -> None:
    """Espera o robo terminar se estiver rodando. Trava de processo morto e ignorada (e apagada)."""
    for _ in range(max_min):
        r = subprocess.run([PY, "-c", "import convites,sys; sys.exit(0 if convites.trava_ativa() else 1)"],
                           cwd=PASTA, capture_output=True)
        if r.returncode != 0:
            return
        time.sleep(60)


def cauda(arquivo: Path, n: int) -> str:
    if not arquivo.exists():
        return ""
    return "\n".join(arquivo.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])


def diagnostico() -> int:
    esperar_execucao()
    (PASTA / "ultimo_diagnostico.json").unlink(missing_ok=True)
    r = subprocess.run([PY, str(PASTA / "convites.py"), "--diagnostico"], cwd=PASTA)
    d = PASTA / "ultimo_diagnostico.json"
    if d.exists():
        print(d.read_text(encoding="utf-8"))
    pastas = sorted((PASTA / "diagnostico").glob("*/"))
    if pastas:
        p = pastas[-1]
        print(f"Arquivos: {p / 'resumo.json'}  {p / 'estrutura.html'}")
    return r.returncode


def validar() -> int:
    try:
        py_compile.compile(str(PASTA / "convites.py"), doraise=True)
    except py_compile.PyCompileError as e:
        print(f"FALHOU: convites.py nao compila: {e}")
        return 1
    try:
        json.loads((PASTA / "config.json").read_text(encoding="utf-8"))
    except Exception as e:
        print(f"FALHOU: config.json invalido: {e}")
        return 1
    esperar_execucao()
    (PASTA / "ultimo_diagnostico.json").unlink(missing_ok=True)
    subprocess.run([PY, str(PASTA / "convites.py"), "--diagnostico"], cwd=PASTA,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = PASTA / "ultimo_diagnostico.json"
    if not d.exists():
        print("FALHOU: diagnostico nao rodou (login expirado ou LinkedIn fora do ar?)")
        print(cauda(PASTA / "convites.log", 5))
        return 1
    res = json.loads(d.read_text(encoding="utf-8"))
    print(json.dumps(res, ensure_ascii=False))
    if res.get("ok"):
        print("VALIDO")
        return 0
    print("FALHOU: diagnostico nao achou botoes/links/conexoes em comum")
    return 1


def backup() -> int:
    destino = PASTA / "backups" / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    destino.mkdir(parents=True, exist_ok=True)
    for nome in ("convites.py", "config.json"):
        if (PASTA / nome).exists():
            shutil.copy2(PASTA / nome, destino / nome)
    print(f"Backup em {destino}")
    for velho in sorted((PASTA / "backups").glob("*/"))[:-15]:
        shutil.rmtree(velho, ignore_errors=True)
    return 0


def restaurar() -> int:
    pastas = sorted((PASTA / "backups").glob("*/"))
    if not pastas:
        print("Sem backup")
        return 1
    for nome in ("convites.py", "config.json"):
        if (pastas[-1] / nome).exists():
            shutil.copy2(pastas[-1] / nome, PASTA / nome)
    print(f"Restaurado de {pastas[-1]}")
    return 0


def relatorio() -> int:
    print("== ultimas execucoes (execucoes.jsonl) ==")
    print(cauda(PASTA / "execucoes.jsonl", 10))
    print("\n== fim do log ==")
    print(cauda(PASTA / "convites.log", 40))
    print("\n== ultimo diagnostico ==")
    d = PASTA / "ultimo_diagnostico.json"
    print(d.read_text(encoding="utf-8") if d.exists() else "(nenhum)")
    return 0


ACOES = {"relatorio": relatorio, "diagnostico": diagnostico, "validar": validar,
         "backup": backup, "restaurar": restaurar}

if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    if acao not in ACOES:
        print("uso: python ferramentas.py " + "|".join(ACOES))
        sys.exit(2)
    sys.exit(ACOES[acao]())

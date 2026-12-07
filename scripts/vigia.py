"""
Vigia diario: olha o que o robo de convites fez e, se deu problema, chama uma IA para consertar.
Roda pelo agendador ao entrar no computador e 1x por dia (padrao 09:00, depois dos convites das 08:00).
Se o robo ainda nao rodou hoje (ex.: o computador estava desligado), o vigia roda ele primeiro e so
depois decide; assim nao chama a IA a toa.

  python vigia.py           checa e conserta se precisar
  python vigia.py --forcar  chama a IA mesmo se estiver tudo ok (para testar)

A IA (Claude Code, Codex, Gemini CLI ou o comando que voce puser em config.json) recebe o
REPARO.md. Antes, o vigia faz backup; depois, valida sem clicar em nada; se nao validar,
volta o backup, te avisa e abre uma issue no repositorio original.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
import plataforma  # noqa: E402

_venv = plataforma.python_do_venv(PASTA)
PY = str(_venv) if _venv.exists() else sys.executable
LOGV = PASTA / "vigia.log"
TITULO = "Convites LinkedIn"


def log(msg: str) -> None:
    linha = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(linha, flush=True)
    with LOGV.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def ferramenta(acao: str) -> tuple[int, str]:
    r = subprocess.run([PY, str(PASTA / "ferramentas.py"), acao], cwd=PASTA, capture_output=True, text=True)
    saida = (r.stdout or "") + (r.stderr or "")
    with LOGV.open("a", encoding="utf-8") as f:
        f.write(saida + "\n")
    return r.returncode, saida


def trava_viva() -> bool:
    """Ha uma execucao do robo rodando de verdade? (trava de processo morto nao conta)"""
    trava = PASTA / ".rodando"
    if not trava.exists():
        return False
    try:
        r = subprocess.run([PY, "-c", "import convites,sys; sys.exit(0 if convites.trava_ativa() else 1)"],
                           cwd=PASTA, capture_output=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


def execucoes() -> list[dict]:
    arq = PASTA / "execucoes.jsonl"
    regs = []
    if arq.exists():
        for l in arq.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(l)
                if not r.get("teste"):
                    regs.append(r)
            except Exception:
                pass
    return regs


def marcar_tratado() -> None:
    regs = execucoes()
    (PASTA / "vigia.json").write_text(json.dumps({"ultimo_tratado": regs[-1]["quando"] if regs else None}))


def decidir(forcar: bool) -> tuple[str, str]:
    regs = execucoes()
    vj = PASTA / "vigia.json"
    estado = json.loads(vj.read_text()) if vj.exists() else {}
    if not regs:
        return ("PROBLEMA", "nenhuma execucao registrada ainda") if forcar else ("OK", "nenhuma execucao registrada ainda")
    u = regs[-1]
    idade = datetime.now() - datetime.fromisoformat(u["quando"])
    if forcar:
        return "PROBLEMA", f"teste forcado (ultima: {u['status']})"
    if u["status"] == "nao_logado":
        return "HUMANO", "sessao do LinkedIn expirou: rode o instalador com --login"
    if u["status"] in ("falhou", "erro", "parcial"):
        if estado.get("ultimo_tratado") == u["quando"]:
            return "OK", f"{u['status']} de {u['quando']} ja foi tratado"
        return "PROBLEMA", f"ultima execucao: {u['status']} ({u.get('enviados', 0)} enviados, pulados {u.get('pulados', {})})"
    if idade > timedelta(hours=36):
        return "PROBLEMA", f"o robo nao roda desde {u['quando']}"
    return "OK", f"ultima execucao: {u['status']} ({u.get('enviados', '-')} enviados)"


def reportar(contexto: str) -> None:
    subprocess.run([PY, str(PASTA / "reportar.py"), contexto], cwd=PASTA, capture_output=True)


DESLOGADO = ("not logged in", "/login", "please login", "please log in", "authentication", "unauthorized",
             "oauth", "api key", "sign in")


def main() -> int:
    forcar = "--forcar" in sys.argv
    trava = PASTA / ".rodando"
    for _ in range(120):  # espera uma execucao em andamento terminar (ate 2h); trava velha nao conta
        if not trava_viva():
            break
        time.sleep(60)

    # Ainda nao rodou hoje? Roda o robo agora (espera se ja estiver rodando) e so depois julga.
    regs = execucoes()
    hoje = datetime.now().date().isoformat()
    if not forcar and (not regs or regs[-1]["quando"][:10] < hoje):
        log("O robo ainda nao rodou hoje. Rodando agora antes de conferir.")
        r = subprocess.run([PY, str(PASTA / "convites.py")], cwd=PASTA, capture_output=True, text=True)
        if r.returncode == 4:  # outra execucao em andamento: espera terminar
            for _ in range(180):
                if not trava_viva():
                    break
                time.sleep(60)

    tipo, motivo = decidir(forcar)
    log(f"Checagem: {tipo} - {motivo}")
    if tipo == "OK":
        return 0
    if tipo == "HUMANO":
        plataforma.avisar(TITULO, motivo)
        return 0

    cfg = plataforma.ler_config(PASTA)
    cmd, nome_ia = plataforma.comando_ia(cfg)
    if not cmd:
        log("Nenhuma IA de conserto instalada (Claude Code, Codex ou Gemini CLI).")
        plataforma.avisar(TITULO, "Deu problema e nao achei uma IA para consertar. Veja vigia.log.")
        marcar_tratado()
        reportar("falha sem IA para consertar")
        return 1

    ferramenta("backup")
    prompt = (PASTA / "REPARO.md").read_text(encoding="utf-8") + f"\n\nMotivo desta chamada: {motivo}\n"
    final = [prompt if p == "{prompt}" else p.replace("{prompt}", prompt) for p in cmd]
    log(f"Chamando a IA de conserto ({nome_ia})...")
    try:
        r = subprocess.run(final, cwd=PASTA, capture_output=True, text=True, timeout=3600,
                           stdin=subprocess.DEVNULL, env=plataforma.ambiente_para(cmd[0]))
        saida = (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        saida = "RESULTADO: FALHOU - a IA passou de 1 hora"
    except Exception as erro:
        saida = f"erro ao chamar a IA: {erro!r}"
    with LOGV.open("a", encoding="utf-8") as f:
        f.write(saida + "\n")
    linhas = [l for l in saida.splitlines() if "RESULTADO:" in l]
    res = linhas[-1].strip() if linhas else ""
    log(f"IA terminou: {res or 'sem linha RESULTADO'}")

    if not res and any(p in saida.lower() for p in DESLOGADO):
        log(f"A IA ({nome_ia}) esta deslogada. Precisa da pessoa.")
        ferramenta("restaurar")
        plataforma.avisar(TITULO, f"Deu problema e a IA ({nome_ia}) esta deslogada. Abra ela no terminal e faca login.")
        return 1

    codigo, _ = ferramenta("validar")
    marcar_tratado()
    if codigo == 0:
        if "CONSERTADO" in res:
            log("Validado. Rodando os convites pendentes agora.")
            plataforma.avisar(TITULO, "Consertei o robo: " + res.split("CONSERTADO", 1)[1].strip(" -"))
            plataforma.rodar_agora_em_segundo_plano("convites")
        else:
            plataforma.avisar(TITULO, f"Vigia olhou: {res or 'ok'}")
        return 0
    log("Conserto nao validou. Voltando o backup.")
    ferramenta("restaurar")
    plataforma.avisar(TITULO, f"Nao consegui consertar sozinho. {res.replace('RESULTADO:', '').strip()} Veja vigia.log.")
    reportar("vigia nao conseguiu consertar")
    return 1


if __name__ == "__main__":
    sys.exit(main())

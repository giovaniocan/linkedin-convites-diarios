"""
Tudo que muda entre sistemas operacionais e entre IAs fica aqui:
pasta de instalacao, Python do ambiente, notificacoes, agendador e o comando da IA de conserto.

Sistemas: macOS (launchd), Linux (systemd --user, ou crontab se nao tiver systemd), Windows (Agendador de Tarefas).
IAs de conserto: Claude Code, Codex, Gemini CLI, ou qualquer comando em config.json "comando_ia".
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SISTEMA = "mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux"
DESTINO = Path(os.environ.get("LINKEDIN_CONVITES_DIR", Path.home() / "LinkedInConvites"))
NOME = "linkedin-convites"


def python_do_venv(pasta: Path = DESTINO) -> Path:
    if SISTEMA == "windows":
        return pasta / ".venv" / "Scripts" / "python.exe"
    return pasta / ".venv" / "bin" / "python"


def pythonw_do_venv(pasta: Path = DESTINO) -> Path:
    """No Windows, pythonw.exe roda sem abrir janela preta."""
    if SISTEMA == "windows":
        w = pasta / ".venv" / "Scripts" / "pythonw.exe"
        return w if w.exists() else python_do_venv(pasta)
    return python_do_venv(pasta)


# --------------------- mascara de texto de outras pessoas ---------------------
# Nome, headline e qualquer texto de perfil sao escritos por terceiros. Se a IA de conserto
# lesse isso, um perfil poderia esconder instrucoes ali (prompt injection). Por isso tudo que
# vai para a IA passa por esta mascara: so ficam numeros e palavras desta lista, o resto vira <x>.
PALAVRAS_OK = sorted({
    "convidar", "convite", "convites", "invite", "invitation", "invitations", "para", "se", "conectar",
    "to", "connect", "seguir", "seguindo", "follow", "following", "mensagem", "message", "enviar",
    "enviado", "send", "sent", "sem", "nota", "without", "a", "an", "note", "now", "agora", "pendente",
    "pending", "mais", "more", "ações", "acoes", "actions", "fechar", "dismiss", "close", "descartar",
    "discard", "conexão", "conexao", "conexões", "conexoes", "em", "comum", "mutual", "connection",
    "connections", "other", "outra", "outras", "outro", "outros", "e", "and", "is", "are", "é", "são",
    "sao", "ver", "view", "perfil", "profile", "de", "do", "da", "of", "the", "o", "os", "as", "um",
    "uma", "adicionar", "add", "limite", "limit", "weekly", "semanal", "próxima", "proxima", "next",
    "anterior", "previous", "página", "pagina", "page", "resultados", "results", "pessoas", "people",
    "grau", "degree", "nd", "rd", "st", "th", "º", "ª", "premium", "verificado", "verified", "salvar",
    "save", "remover", "remove", "ok", "cancelar", "cancel", "sim", "yes", "não", "nao", "no",
})


def mascarar(texto: str, limite: int = 160) -> str:
    def troca(m: re.Match) -> str:
        p = m.group(0)
        return p if p.isdigit() or p.lower() in PALAVRAS_OK else "<x>"
    t = re.sub(r"[^\W_]+", troca, texto or "")
    t = re.sub(r"<x>(?:[\s,.&'-]*<x>)+", "<x>", t)
    t = re.sub(r"[^\w\s<>.,&()'/:+-]", "", t)  # sem simbolos estranhos
    return " ".join(t.split())[:limite]


def limpar_para_ia(texto: str, limite: int = 3000) -> str:
    """Erros do Playwright podem trazer pedacos da pagina (tags, textos entre aspas).
    Passa esses pedacos pela mascara antes de mostrar para a IA."""
    t = re.sub(r"https?://[^\s\"'<>]+", "<url>", texto or "")
    t = re.sub(r"<[^<>]{0,400}>", lambda m: m.group(0) if m.group(0) == "<url>"
               else "<tag " + mascarar(m.group(0)[1:-1], 120) + ">", t)

    def aspas(m: re.Match) -> str:
        q, s = m.group(1), m.group(2)
        if s == "<url>" or re.fullmatch(r"[\w/\\.:~ -]+\.py", s):  # caminho de arquivo do proprio robo
            return q + s + q
        return q + mascarar(s) + q
    t = re.sub(r"([\"'])([^\"'\n]{0,400})\1", aspas, t)
    return t[-limite:]


# ------------------------------- notificacoes -------------------------------

def avisar(titulo: str, texto: str) -> None:
    """Notificacao do sistema. Nunca levanta erro."""
    t = texto.replace('"', "'")
    try:
        if SISTEMA == "mac":
            subprocess.run(["osascript", "-e", f'display notification "{t}" with title "{titulo}"'],
                           capture_output=True, timeout=15)
        elif SISTEMA == "linux":
            if shutil.which("notify-send"):
                subprocess.run(["notify-send", titulo, t], capture_output=True, timeout=15)
        else:
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "$n=New-Object System.Windows.Forms.NotifyIcon;"
                "$n.Icon=[System.Drawing.SystemIcons]::Information;$n.Visible=$true;"
                f"$n.ShowBalloonTip(10000,'{titulo.replace(chr(39), '')}','{t.replace(chr(39), '')}',"
                "[System.Windows.Forms.ToolTipIcon]::Info);Start-Sleep -s 11;$n.Dispose()"
            )
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        pass


# -------------------------------- agendador ---------------------------------
# Dois trabalhos, os dois tambem rodam ao entrar no computador:
#   "convites": manda os convites (padrao 08:00)
#   "vigia": confere se deu certo, roda o que faltou e conserta se quebrou (padrao 09:00)
# Horarios mudam em config.json: "horarios_convites": ["08:00"], "horarios_vigia": ["09:00"].

HORARIOS_PADRAO = {"convites": ["08:00"], "vigia": ["09:00"]}


def horarios(trabalho: str) -> list[str]:
    h = ler_config().get(f"horarios_{trabalho}") or HORARIOS_PADRAO[trabalho]
    return [f"{int(x.split(':')[0]):02d}:{int(x.split(':')[1]):02d}" for x in h]


class _Horarios(dict):
    def __missing__(self, trabalho):
        return horarios(trabalho)


HORARIOS = _Horarios()


def _comando(trabalho: str, agendado: bool = True) -> list[str]:
    """agendado: o robo espera um tempo aleatorio antes de comecar (horario irregular)."""
    if trabalho == "convites":
        extra = ["--agendado"] if agendado else []
        return [str(pythonw_do_venv()), str(DESTINO / "convites.py"), *extra]
    return [str(pythonw_do_venv()), str(DESTINO / "vigia.py")]


def _usuario() -> str:
    try:
        import getpass
        return "".join(c for c in getpass.getuser() if c.isalnum() or c in "-_.") or "usuario"
    except Exception:
        return "usuario"


def _mac_plist(trabalho: str) -> Path:
    sufixo = "" if trabalho == "convites" else "-vigia"
    return Path.home() / "Library" / "LaunchAgents" / f"com.{_usuario()}.{NOME}{sufixo}.plist"


def _mac_instalar(trabalho: str) -> None:
    plist = _mac_plist(trabalho)
    plist.parent.mkdir(parents=True, exist_ok=True)
    horas = "".join(
        f"<dict><key>Hour</key><integer>{int(h[:2])}</integer><key>Minute</key><integer>{int(h[3:])}</integer></dict>"
        for h in HORARIOS[trabalho])
    args = "".join(f"<string>{a}</string>" for a in _comando(trabalho))
    carregar = "<key>RunAtLoad</key><true/>"
    log = DESTINO / ("launchd.log" if trabalho == "convites" else "vigia.log")
    plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{plist.stem}</string>
  <key>ProgramArguments</key><array>{args}</array>
  <key>WorkingDirectory</key><string>{DESTINO}</string>
  {carregar}
  <key>StartCalendarInterval</key><array>{horas}</array>
  <key>StandardOutPath</key><string>{log}</string>
  <key>StandardErrorPath</key><string>{log}</string>
</dict></plist>
""", encoding="utf-8")
    dom = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", dom, str(plist)], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", dom, str(plist)], check=True)


def _mac_remover(trabalho: str) -> None:
    plist = _mac_plist(trabalho)
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(plist)], capture_output=True)
    plist.unlink(missing_ok=True)


def _systemd_ok() -> bool:
    if not shutil.which("systemctl"):
        return False
    r = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True)
    return r.returncode == 0


def _linux_instalar(trabalho: str) -> None:
    unidade = f"{NOME}-{trabalho}"
    if _systemd_ok():
        pasta = Path.home() / ".config" / "systemd" / "user"
        pasta.mkdir(parents=True, exist_ok=True)
        cmd = " ".join(f'"{a}"' for a in _comando(trabalho))
        (pasta / f"{unidade}.service").write_text(
            f"[Unit]\nDescription=LinkedIn convites ({trabalho})\n\n[Service]\nType=oneshot\n"
            f"WorkingDirectory={DESTINO}\nExecStart={cmd}\n", encoding="utf-8")
        cal = "\n".join(f"OnCalendar=*-*-* {h}:00" for h in HORARIOS[trabalho])
        boot = "OnStartupSec=2min\n" if trabalho == "convites" else "OnStartupSec=5min\n"
        (pasta / f"{unidade}.timer").write_text(
            f"[Unit]\nDescription=LinkedIn convites ({trabalho})\n\n[Timer]\n{cal}\n{boot}Persistent=true\n\n"
            "[Install]\nWantedBy=timers.target\n", encoding="utf-8")
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "--user", "enable", "--now", f"{unidade}.timer"], check=True)
        return
    # sem systemd: crontab
    if not shutil.which("crontab"):
        raise RuntimeError("Nao achei systemd (modo usuario) nem crontab para agendar. "
                           "Instale o cron (ex.: sudo apt install cron) e rode o instalador de novo.")
    marca = f"# {unidade}"
    atual = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
    linhas = [l for l in atual.splitlines() if marca not in l]
    cmd = " ".join(f'"{a}"' for a in _comando(trabalho)) + f' >> "{DESTINO}/{trabalho}-cron.log" 2>&1'
    for h in HORARIOS[trabalho]:
        linhas.append(f"{int(h[3:])} {int(h[:2])} * * * cd \"{DESTINO}\" && {cmd} {marca}")
    espera = 120 if trabalho == "convites" else 300
    linhas.append(f"@reboot sleep {espera} && cd \"{DESTINO}\" && {cmd} {marca}")
    subprocess.run(["crontab", "-"], input="\n".join(linhas) + "\n", text=True, check=True)


def _linux_remover(trabalho: str) -> None:
    unidade = f"{NOME}-{trabalho}"
    if shutil.which("systemctl"):
        subprocess.run(["systemctl", "--user", "disable", "--now", f"{unidade}.timer"], capture_output=True)
        for ext in ("timer", "service"):
            (Path.home() / ".config" / "systemd" / "user" / f"{unidade}.{ext}").unlink(missing_ok=True)
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
    if shutil.which("crontab"):
        atual = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
        linhas = [l for l in atual.splitlines() if f"# {unidade}" not in l]
        subprocess.run(["crontab", "-"], input="\n".join(linhas) + ("\n" if linhas else ""), text=True)


def _win_tarefas(trabalho: str) -> list[str]:
    return [f"LinkedInConvites-{trabalho}-{h.replace(':', '')}" for h in HORARIOS[trabalho]]


def _win_inicializar(trabalho: str = "convites") -> Path:
    """Ao entrar no Windows: um .vbs na pasta Inicializar (nao precisa de admin, sem janela)."""
    import os
    appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    nome = "LinkedInConvites.vbs" if trabalho == "convites" else "LinkedInConvites-vigia.vbs"
    return appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / nome


def _win_instalar(trabalho: str) -> None:
    _win_remover(trabalho)
    cmd = " ".join(f'"{a}"' for a in _comando(trabalho))
    for nome in _win_tarefas(trabalho):
        h = nome.rsplit("-", 1)[1]
        subprocess.run(["schtasks", "/create", "/f", "/tn", nome, "/tr", cmd, "/sc", "daily",
                        "/st", f"{h[:2]}:{h[2:]}"], check=True, capture_output=True)
    if True:
        vbs = _win_inicializar(trabalho)
        vbs.parent.mkdir(parents=True, exist_ok=True)
        linha = cmd.replace('"', '""')
        espera = 120000 if trabalho == "convites" else 300000
        vbs.write_text(
            f"WScript.Sleep {espera}\r\n"
            f'CreateObject("WScript.Shell").CurrentDirectory = "{DESTINO}"\r\n'
            f'CreateObject("WScript.Shell").Run "{linha}", 0, False\r\n', encoding="utf-8")


def _win_remover(trabalho: str) -> None:
    for nome in _win_tarefas(trabalho):
        subprocess.run(["schtasks", "/delete", "/f", "/tn", nome], capture_output=True)
    _win_inicializar(trabalho).unlink(missing_ok=True)


def agendar(trabalho: str) -> None:
    {"mac": _mac_instalar, "linux": _linux_instalar, "windows": _win_instalar}[SISTEMA](trabalho)


def desagendar(trabalho: str) -> None:
    {"mac": _mac_remover, "linux": _linux_remover, "windows": _win_remover}[SISTEMA](trabalho)


def rodar_agora_em_segundo_plano(trabalho: str = "convites") -> None:
    """Dispara uma execucao sem esperar (usado pelo vigia depois de consertar)."""
    kw = {"cwd": str(DESTINO), "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if SISTEMA == "windows":
        kw["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        kw["start_new_session"] = True
    subprocess.Popen(_comando(trabalho, agendado=False), **kw)


# ------------------------------ IA de conserto ------------------------------

def _achar(nome: str) -> str | None:
    """Acha um executavel mesmo fora do PATH do agendador (nvm, Homebrew, npm global, etc.)."""
    achado = shutil.which(nome)
    if achado:
        return achado
    casa = Path.home()
    candidatos = [casa / ".local" / "bin" / nome, casa / ".claude" / "local" / nome,
                  Path("/opt/homebrew/bin") / nome, Path("/usr/local/bin") / nome,
                  casa / ".volta" / "bin" / nome, casa / ".bun" / "bin" / nome]
    candidatos += sorted((casa / ".nvm" / "versions" / "node").glob(f"*/bin/{nome}"), reverse=True)
    if SISTEMA == "windows":
        appdata = Path(os.environ.get("APPDATA", casa / "AppData" / "Roaming"))
        candidatos += [appdata / "npm" / f"{nome}.cmd", casa / ".local" / "bin" / f"{nome}.exe"]
    for c in candidatos:
        if c.exists():
            return str(c)
    return None


# Como chamar cada IA em modo automatico. {prompt} vira o texto do REPARO.md.
# A IA roda dentro de LinkedInConvites/conserto, uma pasta com copias e dados ja mascarados.
# Ela so le e edita arquivos ali: nenhum preset deixa rodar comandos de shell. Quem testa,
# aplica e volta o backup e o vigia, nunca a IA.
PRESETS_IA = {
    "claude": lambda b, py: [b, "-p", "{prompt}", "--permission-mode", "acceptEdits",
                             "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep",
                             "--disallowedTools", "Bash", "WebFetch", "WebSearch"],
    "codex": lambda b, py: [b, "exec", "--sandbox", "workspace-write", "--skip-git-repo-check", "{prompt}"],
    "gemini": lambda b, py: [b, "--approval-mode=auto_edit", "-p", "{prompt}"],
}


def comando_ia(cfg: dict) -> tuple[list[str] | None, str]:
    """Devolve (comando, nome). config.json pode ter:
       "ia": "claude" | "codex" | "gemini"  (escolhe um preset)
       "comando_ia": "minha-ia --auto {prompt}" ou ["minha-ia", "{prompt}"]  (comando livre)
       Sem nada, usa a primeira IA instalada, nessa ordem: claude, codex, gemini."""
    livre = cfg.get("comando_ia")
    if livre:
        import shlex
        partes = livre if isinstance(livre, list) else shlex.split(livre, posix=SISTEMA != "windows")
        return partes, "personalizada"
    py = str(python_do_venv())
    ordem = [cfg["ia"]] if cfg.get("ia") else list(PRESETS_IA)
    for nome in ordem:
        caminho = cfg.get(f"{nome}_bin") or _achar(nome)
        if caminho and nome in PRESETS_IA:
            return PRESETS_IA[nome](caminho, py), nome
    return None, ""


def ambiente_para(binario: str) -> dict:
    """PATH com a pasta da IA (ex.: node do nvm) e USER definido, para rodar fora do terminal."""
    env = dict(os.environ)
    env["PATH"] = str(Path(binario).parent) + os.pathsep + env.get("PATH", "")
    if SISTEMA != "windows":
        import getpass
        env.setdefault("USER", getpass.getuser())
        env.setdefault("LOGNAME", env["USER"])
        env.setdefault("HOME", str(Path.home()))
    return env


def ler_config(pasta: Path = DESTINO) -> dict:
    try:
        return json.loads((pasta / "config.json").read_text(encoding="utf-8"))
    except Exception:
        return {}

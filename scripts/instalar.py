"""
Instalador para Mac, Windows e Linux.

  python3 instalar.py               instala/atualiza (config, login e historico ficam)
  python3 instalar.py --login       pede o login do LinkedIn de novo
  python3 instalar.py --sem-teste   nao manda os convites do dia na primeira instalacao
  python3 instalar.py --desinstalar desliga os agendamentos (seus dados ficam na pasta)
  python3 instalar.py --segundo-plano  roda tudo desligado do terminal (log em ~/LinkedInConvites/instalacao.log)

O que faz: copia os arquivos para ~/LinkedInConvites, cria um Python proprio (.venv) com o
Playwright, abre o navegador para voce logar no LinkedIn (uma vez), na primeira vez ja manda
os convites do dia como teste (e abre uma issue no repo original se falhar), e agenda:
convites ao entrar no computador + 08:00, e o vigia ao entrar + 09:00 (horarios no config.json).
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
import subprocess
import sys
from pathlib import Path

ORIGEM = Path(__file__).resolve().parent
sys.path.insert(0, str(ORIGEM))
import plataforma as P  # noqa: E402

ARQUIVOS = ["convites.py", "vigia.py", "ferramentas.py", "reportar.py", "plataforma.py", "REPARO.md"]


def passo(msg: str) -> None:
    print(f"\n==> {msg}", flush=True)


def tem_chrome() -> bool:
    if P.SISTEMA == "mac":
        return Path("/Applications/Google Chrome.app").exists()
    if P.SISTEMA == "windows":
        import os
        locais = [os.environ.get(v, "") for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        return any(Path(l, "Google", "Chrome", "Application", "chrome.exe").exists() for l in locais if l)
    return any(shutil.which(n) for n in ("google-chrome", "google-chrome-stable"))


def preparar_python() -> Path:
    py = P.python_do_venv()
    if not py.exists():
        passo("Criando o Python do robo (1 a 3 minutos na primeira vez)...")
        subprocess.run([sys.executable, "-m", "venv", str(P.DESTINO / ".venv")], check=True)
    subprocess.run([str(py), "-m", "pip", "install", "-q", "--upgrade", "pip", "playwright"], check=True)
    if not tem_chrome():
        passo("Google Chrome nao encontrado: baixando o Chromium do Playwright...")
        extra = ["--with-deps"] if P.SISTEMA == "linux" and shutil.which("apt-get") and _root() else []
        subprocess.run([str(py), "-m", "playwright", "install", *extra, "chromium"], check=True)
    return py


def _root() -> bool:
    try:
        import os
        return os.geteuid() == 0
    except AttributeError:
        return False


def mesclar_config() -> None:
    """Cria o config.json ou completa com chaves novas, sem mexer nos valores da pessoa."""
    exemplo = json.loads((ORIGEM / "config.exemplo.json").read_text(encoding="utf-8"))
    arq = P.DESTINO / "config.json"
    atual = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    # valores padrao antigos viram os novos (quem mudou na mao fica como esta)
    antigos = {"max_num_dia": 30, "max_divida": 45, "horarios_convites": ["08:00"]}
    for k, velho in antigos.items():
        if atual.get(k) == velho:
            atual[k] = exemplo[k]
    for k, v in exemplo.items():
        if k == "seletores" and isinstance(atual.get(k), dict):
            for sk, sv in v.items():
                atual[k].setdefault(sk, sv)
        else:
            atual.setdefault(k, v)
    # guarda onde esta a IA de conserto, para o agendador achar fora do terminal
    for nome in P.PRESETS_IA:
        achado = P._achar(nome)
        if achado:
            atual[f"{nome}_bin"] = achado
    arq.write_text(json.dumps(atual, ensure_ascii=False, indent=2), encoding="utf-8")


def ultima_status() -> str:
    try:
        return json.loads((P.DESTINO / "ultima_execucao.json").read_text(encoding="utf-8")).get("status", "?")
    except Exception:
        return "sem_registro"


def estado_instalacao(etapa: str, **dados) -> None:
    """instalacao.json: em que etapa a instalacao esta (para quem acompanha de fora, ex.: uma IA)."""
    try:
        P.DESTINO.mkdir(parents=True, exist_ok=True)
        (P.DESTINO / "instalacao.json").write_text(json.dumps(
            {"etapa": etapa, "quando": datetime.now().isoformat(timespec="seconds"), **dados},
            ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def ultimo_registro_desde(inicio: str) -> dict | None:
    arq = P.DESTINO / "execucoes.jsonl"
    if not arq.exists():
        return None
    regs = []
    for l in arq.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(l)
        except Exception:
            continue
        if not r.get("teste") and r.get("quando", "") >= inicio:
            regs.append(r)
    return regs[-1] if regs else None


def esperar_robo(py: Path, max_min: int = 60) -> None:
    import time
    for _ in range(max_min * 2):
        r = subprocess.run([str(py), "-c", "import convites,sys; sys.exit(0 if convites.trava_ativa() else 1)"],
                           cwd=P.DESTINO, capture_output=True)
        if r.returncode != 0:
            return
        time.sleep(30)


def em_segundo_plano(args: list[str]) -> int:
    """Roda o instalador desligado deste terminal: nao morre se a janela ou a sessao da IA fechar."""
    P.DESTINO.mkdir(parents=True, exist_ok=True)
    log = P.DESTINO / "instalacao.log"
    resto = [a for a in args if a != "--segundo-plano"]
    kw = {"cwd": str(ORIGEM), "stdin": subprocess.DEVNULL}
    if P.SISTEMA == "windows":
        kw["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        kw["start_new_session"] = True
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n===== instalacao iniciada {datetime.now():%Y-%m-%d %H:%M:%S} =====\n")
        f.flush()
        proc = subprocess.Popen([sys.executable, "-u", str(ORIGEM / "instalar.py"), *resto], stdout=f, stderr=f, **kw)
    estado_instalacao("iniciada", pid=proc.pid)
    print(f"Instalando em segundo plano (pid {proc.pid}). Acompanhe:")
    print(f"  log:   {log}")
    print(f"  etapa: {P.DESTINO / 'instalacao.json'}  (iniciada, login, agendando, teste, teste_feito, pronto)")
    print("Quando a janela do LinkedIn abrir, faca o login.")
    return 0


def desinstalar() -> int:
    for t in ("convites", "vigia"):
        P.desagendar(t)
    # compatibilidade com a versao antiga (so Mac)
    print(f"Agendamentos desligados. Seus dados continuam em {P.DESTINO} (apague a pasta se quiser).")
    return 0


def main() -> int:
    args = set(sys.argv[1:])
    if "--desinstalar" in args:
        return desinstalar()
    if "--segundo-plano" in args:
        return em_segundo_plano(sys.argv[1:])
    if sys.version_info < (3, 9):
        print("Precisa do Python 3.9 ou mais novo: https://www.python.org/downloads/")
        return 1

    passo(f"Instalando em {P.DESTINO} ({P.SISTEMA})")
    P.DESTINO.mkdir(parents=True, exist_ok=True)
    for nome in ARQUIVOS:
        shutil.copy2(ORIGEM / nome, P.DESTINO / nome)
    mesclar_config()
    py = preparar_python()

    # desliga agendamentos antigos enquanto instala (evita rodar no meio da instalacao)
    for t in ("convites", "vigia"):
        try:
            P.desagendar(t)
        except Exception:
            pass

    perfil = P.DESTINO / "perfil-navegador"
    if perfil.exists() and "--login" not in args:
        passo("Login do LinkedIn ja salvo (para logar de novo: --login).")
    else:
        estado_instalacao("login")
        passo("Faca login no LinkedIn na janela que vai abrir (so desta vez). Eu percebo sozinho quando voce entrar.")
        r = subprocess.run([str(py), str(P.DESTINO / "convites.py"), "--login"], cwd=P.DESTINO)
        if r.returncode != 0:
            print("Nao detectei o login em 10 minutos. Rode o instalador de novo quando puder.")
            estado_instalacao("login_nao_feito")
            return 1

    # Agendamentos ligados ANTES do teste: se a instalacao for interrompida daqui pra frente,
    # o robo ja roda sozinho no proximo horario.
    estado_instalacao("agendando")
    passo("Ligando os agendamentos...")
    try:
        P.agendar("convites")
        P.agendar("vigia")
    except Exception as erro:
        print(f"Nao consegui agendar: {erro}")
        print(f"Enquanto isso, rode a mao 1x por dia: \"{py}\" \"{P.DESTINO / 'convites.py'}\"")
        estado_instalacao("erro_agendar", erro=str(erro))
        return 1

    marca = P.DESTINO / ".primeira_execucao_feita"
    if not marca.exists() and "--sem-teste" not in args:
        estado_instalacao("teste")
        passo("Teste de verdade: mandando os convites de hoje agora (15 a 20 min, com pausas)...")
        inicio = datetime.now().isoformat(timespec="seconds")
        r = subprocess.run([str(py), str(P.DESTINO / "convites.py")], cwd=P.DESTINO)
        if r.returncode == 4:
            print("O agendamento ja comecou a mandar os convites de hoje; esperando ele terminar...")
            esperar_robo(py)
        reg = ultimo_registro_desde(inicio)
        st = reg.get("status") if reg else None
        print(f"Resultado do teste: {st or 'sem registro novo'}")
        if st in ("ok", "nada_a_fazer", "limite_linkedin"):
            print(f"Funcionou! Convites enviados agora: {reg.get('enviados', 0)}")
            marca.touch()
        elif st == "nao_logado":
            print("O login do LinkedIn nao pegou. Rode o instalador com --login.")
        elif st in ("falhou", "erro", "parcial"):
            print("Deu problema. Mandando um relatorio tecnico (sem dados pessoais) para o autor do script...")
            subprocess.run([str(py), str(P.DESTINO / "reportar.py"), "primeira instalacao"], cwd=P.DESTINO)
            marca.touch()
        else:
            # sem registro novo: nao da para saber; nao reporta (evita issue falsa) e tenta de novo na proxima instalacao
            print("Nao consegui ver o resultado do teste. O agendamento continua ligado; confira com --status.")
        estado_instalacao("teste_feito", status=st)

    cfg = P.ler_config()
    _, ia = P.comando_ia(cfg)

    estado_instalacao("pronto")
    print(f"\nPronto! Convites ao entrar no computador e as {', '.join(P.horarios('convites'))}. "
          f"Vigia ao entrar e as {', '.join(P.horarios('vigia'))}.")
    if ia:
        print(f"Conserto automatico: vai usar {ia}.")
    else:
        print("Conserto automatico: nenhuma IA encontrada (Claude Code, Codex ou Gemini CLI).")
        print("  Instale uma delas e rode o instalador de novo; sem isso o vigia so te avisa.")
    print(f"Ver o que foi feito:  \"{py}\" \"{P.DESTINO / 'convites.py'}\" --status")
    print(f"Conferir sem enviar:  \"{py}\" \"{P.DESTINO / 'convites.py'}\" --diagnostico")
    print(f"Mudar termos/limites: {P.DESTINO / 'config.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

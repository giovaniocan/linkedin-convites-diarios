"""
Instalador para Mac, Windows e Linux.

  python3 instalar.py               instala/atualiza (config, login e historico ficam)
  python3 instalar.py --login       pede o login do LinkedIn de novo
  python3 instalar.py --sem-teste   nao manda os convites do dia na primeira instalacao
  python3 instalar.py --desinstalar desliga os agendamentos (seus dados ficam na pasta)

O que faz: copia os arquivos para ~/LinkedInConvites, cria um Python proprio (.venv) com o
Playwright, abre o navegador para voce logar no LinkedIn (uma vez), na primeira vez ja manda
os convites do dia como teste (e abre uma issue no repo original se falhar), e agenda:
convites ao entrar no computador + 10h + 17h, e o vigia as 18h30.
"""
from __future__ import annotations

import json
import shutil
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
        passo("Faca login no LinkedIn na janela que vai abrir (so desta vez). Eu percebo sozinho quando voce entrar.")
        r = subprocess.run([str(py), str(P.DESTINO / "convites.py"), "--login"], cwd=P.DESTINO)
        if r.returncode != 0:
            print("Nao detectei o login em 10 minutos. Rode o instalador de novo quando puder.")
            return 1

    marca = P.DESTINO / ".primeira_execucao_feita"
    if not marca.exists() and "--sem-teste" not in args:
        passo("Teste de verdade: mandando os convites de hoje agora (15 a 20 min, com pausas)...")
        subprocess.run([str(py), str(P.DESTINO / "convites.py")], cwd=P.DESTINO)
        st = ultima_status()
        print(f"Resultado do teste: {st}")
        if st in ("ok", "nada_a_fazer", "limite_linkedin"):
            print("Funcionou!")
        elif st == "nao_logado":
            print("O login do LinkedIn nao pegou. Rode o instalador com --login.")
        else:
            print("Deu problema. Mandando um relatorio tecnico (sem dados pessoais) para o autor do script...")
            subprocess.run([str(py), str(P.DESTINO / "reportar.py"), "primeira instalacao"], cwd=P.DESTINO)
        marca.touch()

    passo("Ligando os agendamentos...")
    try:
        P.agendar("convites")
        P.agendar("vigia")
    except Exception as erro:
        print(f"Nao consegui agendar: {erro}")
        print(f"Enquanto isso, rode a mao 1x por dia: \"{py}\" \"{P.DESTINO / 'convites.py'}\"")
        return 1
    cfg = P.ler_config()
    _, ia = P.comando_ia(cfg)

    print("\nPronto! Roda sozinho ao entrar no computador e as 10h e 17h. Vigia as 18h30.")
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

"""
Abre uma issue no repositorio original quando a instalacao ou o conserto falha.

So manda dados tecnicos: status, contagens de pulos, quantos botoes/links cada seletor
achou, versao do script e do macOS. NUNCA manda nomes, links de perfil, HTML, prints,
login ou o seu config pessoal.

Uso: python reportar.py "<contexto>"     (ex.: "primeira instalacao", "vigia nao consertou")
Por padrao abre o navegador com a issue ja preenchida: voce confere e clica em
"Submit new issue" (a issue e publica e fica no seu nome). Para abrir sozinho pelo `gh`,
sem perguntar, ponha "reportar_com_gh": true no config.json.
"""
from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
import webbrowser
from datetime import date
from pathlib import Path
from urllib.parse import quote

PASTA = Path(__file__).resolve().parent
REPO_PADRAO = "giovaniocan/linkedin-convites-diarios"


def ler_json(nome: str) -> dict:
    try:
        return json.loads((PASTA / nome).read_text(encoding="utf-8"))
    except Exception:
        return {}


def ultimo_resumo() -> dict:
    pastas = sorted((PASTA / "diagnostico").glob("*/resumo.json"))
    if not pastas:
        return {}
    r = json.loads(pastas[-1].read_text(encoding="utf-8"))
    # so contagens: nada de aria-labels (tem nomes), url ou texto da pagina
    return {k: r[k] for k in ("motivo", "contagem_por_seletor_css", "contagem_por_texto", "links_de_perfil",
                              "botoes", "jeito", "erro_ao_contar") if k in r}


def limpar(texto: str) -> str:
    texto = re.sub(r"https?://\S+", "<url>", texto)
    casa = str(Path.home())
    if len(casa) > 1:
        texto = texto.replace(casa, "~")
    # pastas de usuario de Mac, Linux e Windows (inclusive quando o caminho vem com \\ escapado)
    texto = re.sub(r"(/Users/|/home/)[^/\s'\"]+", r"\1<usuario>", texto)
    texto = re.sub(r"([A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/))[^\\/\s'\"]+", r"\1<usuario>", texto, flags=re.I)
    texto = re.sub(r"(Convidar|Invite)\s+.+?\s+(para se conectar|to connect)", r"\1 <nome> \2", texto)
    texto = re.sub(r"(aria-label\W{1,4})[^\"']*", r"\1<removido>", texto)
    return texto


def versao_script() -> str:
    try:
        import hashlib
        return hashlib.sha1((PASTA / "convites.py").read_bytes()).hexdigest()[:10]
    except Exception:
        return "?"


def montar(contexto: str) -> tuple[str, str]:
    u = ler_json("ultima_execucao.json")
    d = ler_json("ultimo_diagnostico.json")
    cfg = ler_json("config.json")
    dados = {
        "contexto": contexto,
        "ultima_execucao": {k: u.get(k) for k in ("quando", "status", "meta", "enviados", "pulados", "jeito") if k in u},
        "erro": limpar(u.get("erro", ""))[:500] or None,
        "traceback": limpar(u.get("traceback", ""))[-1500:] or None,
        "ultimo_diagnostico": {k: d.get(k) for k in ("ok", "botoes", "com_link", "com_conexoes_em_comum", "jeito") if k in d},
        "resumo_da_pagina": ultimo_resumo(),
        "seletores_em_uso": cfg.get("seletores"),
        "min_conexoes_em_comum": cfg.get("min_conexoes_em_comum"),
        "versao_convites_py": versao_script(),
        "sistema": platform.mac_ver()[0] or platform.platform(),
        "python": platform.python_version(),
    }
    status = dados["ultima_execucao"].get("status", "?")
    titulo = f"[auto] {contexto}: {status} em {date.today().isoformat()}"
    corpo = ("Issue aberta automaticamente pelo script. Só tem dados técnicos (sem nomes, links ou login).\n\n"
             "```json\n" + json.dumps(dados, ensure_ascii=False, indent=2) + "\n```\n")
    return titulo, corpo


def main() -> int:
    contexto = sys.argv[1] if len(sys.argv) > 1 else "falha"
    repo = ler_json("config.json").get("repo_issues", REPO_PADRAO)
    if not repo:
        print("Relatorio de erro desligado (repo_issues vazio).")
        return 0
    marca = PASTA / ".ultimo_reporte"
    hoje = date.today().isoformat()
    if marca.exists() and marca.read_text().strip() == f"{hoje}|{contexto}":
        print("Ja reportei esse problema hoje.")
        return 0
    titulo, corpo = montar(contexto)
    gh = None
    if ler_json("config.json").get("reportar_com_gh"):  # so com o ok da pessoa: a issue sai publica, no nome dela
        gh = shutil.which("gh") or next((p for p in ("/opt/homebrew/bin/gh", "/usr/local/bin/gh") if Path(p).exists()), None)
    if gh:
        r = subprocess.run([gh, "issue", "create", "-R", repo, "--title", titulo, "--body", corpo, "--label", "auto-report"],
                           capture_output=True, text=True)
        if r.returncode != 0:  # label pode nao existir
            r = subprocess.run([gh, "issue", "create", "-R", repo, "--title", titulo, "--body", corpo],
                               capture_output=True, text=True)
        if r.returncode == 0:
            marca.write_text(f"{hoje}|{contexto}")
            print(f"Issue aberta: {r.stdout.strip()}")
            return 0
        print(f"gh nao conseguiu abrir a issue ({r.stderr.strip()[:200]}). Abrindo no navegador.")
    url = f"https://github.com/{repo}/issues/new?title={quote(titulo)}&body={quote(corpo[:6000])}"
    marca.write_text(f"{hoje}|{contexto}")
    try:
        webbrowser.open(url)
        print("Abri o navegador com a issue preenchida: confira e clique em 'Submit new issue'.")
    except Exception:
        print(f"Abra este link para reportar: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

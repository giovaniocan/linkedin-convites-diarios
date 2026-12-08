"""
Vigia diario: olha o que o robo de convites fez e, se deu problema, chama uma IA para consertar.
Roda pelo agendador ao entrar no computador e 1x por dia (padrao 09:00, depois dos convites das 08:00).
Se o robo ainda nao rodou hoje (ex.: o computador estava desligado), o vigia roda ele primeiro e so
depois decide; assim nao chama a IA a toa.

  python vigia.py           checa e conserta se precisar
  python vigia.py --forcar  chama a IA mesmo se estiver tudo ok (para testar)

A IA (Claude Code, Codex, Gemini CLI ou o comando que voce puser em config.json) recebe o
REPARO.md e trabalha numa pasta separada (LinkedInConvites/conserto) que so tem copias:
seletores.json, convites.py e um relatorio onde todo texto escrito por outras pessoas
(nomes, headlines) ja foi trocado por <x>. A IA nao roda comandos. O vigia le o que ela
mudou, aceita so os seletores (e o convites.py se "permitir_ia_editar_codigo": true),
valida sem clicar em nada e, se nao validar, devolve o resultado para a IA tentar de novo
(ate 3 rodadas). No fim, se nao deu, volta o backup, te avisa e abre uma issue.
"""
from __future__ import annotations

import json
import py_compile
import shutil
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


# ------------------------- pasta isolada para a IA -------------------------
CONSERTO = PASTA / "conserto"
RODADAS = 3
CHAVES_SELETORES = {"botao_conectar_css": list, "botao_conectar_texto": list,
                    "botao_enviar_texto": list, "link_perfil_css": str}


def ler_json(arq: Path) -> dict:
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except Exception:
        return {}


def seletores_atuais() -> dict:
    """Seletores em uso (padrao do script + config.json), lidos num processo a parte."""
    r = subprocess.run([PY, "-c", "import convites,json; print(json.dumps(convites.SEL))"],
                       cwd=PASTA, capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout)
    except Exception:
        return plataforma.ler_config(PASTA).get("seletores", {})


def problema_nos_seletores(s) -> str | None:
    """So aceita o formato esperado: listas de textos curtos e um seletor de link."""
    if not isinstance(s, dict):
        return "seletores.json precisa ser um objeto JSON"
    if set(s) != set(CHAVES_SELETORES):
        return f"seletores.json precisa ter exatamente as chaves {sorted(CHAVES_SELETORES)}"
    for k, tipo in CHAVES_SELETORES.items():
        valores = s[k] if tipo is list else [s[k]]
        if not isinstance(s[k], tipo) or not 1 <= len(valores) <= 20:
            return f"{k} tem formato errado"
        for x in valores:
            if not isinstance(x, str) or not 0 < len(x) <= 200 or "\n" in x:
                return f"{k}: cada item e um texto de 1 a 200 caracteres, sem quebra de linha"
    return None


def resultado_validacao() -> str:
    d = ler_json(PASTA / "ultimo_diagnostico.json")
    campos = {k: d.get(k) for k in ("ok", "botoes", "jeito", "com_link", "com_conexoes_em_comum")}
    return "A validacao falhou com os seletores que voce deixou: " + json.dumps(campos, ensure_ascii=False)


def preparar_pasta(rodada: int, validacao: str, permitir_codigo: bool) -> None:
    """Monta conserto/ so com copias e dados mascarados. Na rodada 1 comeca do zero;
    nas seguintes mantem o que a IA editou e acrescenta o resultado da validacao."""
    if rodada == 1:
        shutil.rmtree(CONSERTO, ignore_errors=True)
        CONSERTO.mkdir(parents=True)
        (CONSERTO / "seletores.json").write_text(
            json.dumps(seletores_atuais(), ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.copy2(PASTA / "convites.py", CONSERTO / "convites.py")

        regs = execucoes()[-10:]
        u = ler_json(PASTA / "ultima_execucao.json")
        relatorio = {
            "ultimas_execucoes": [{k: r.get(k) for k in ("quando", "status", "meta", "enviados", "pulados", "jeito")}
                                  for r in regs],
            "ultima_execucao": {k: u.get(k) for k in ("quando", "status", "meta", "enviados", "pendentes",
                                                      "pulados", "jeito") if k in u},
            "erro": plataforma.limpar_para_ia(u.get("erro", ""), 600) or None,
            "traceback": plataforma.limpar_para_ia(u.get("traceback", ""), 2500) or None,
            "ultimo_diagnostico": {k: v for k, v in ler_json(PASTA / "ultimo_diagnostico.json").items() if k != "pasta"},
        }
        (CONSERTO / "relatorio.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")

        pastas = sorted(p for p in (PASTA / "diagnostico").glob("*/") if (p / "resumo.json").exists())
        if pastas:
            resumo = ler_json(pastas[-1] / "resumo.json")
            resumo.pop("url", None)
            resumo["aria_labels_de_botoes"] = [plataforma.mascarar(str(x)) for x in resumo.get("aria_labels_de_botoes", [])]
            if "erro" in resumo:
                resumo["erro"] = plataforma.limpar_para_ia(str(resumo["erro"]), 800)
            (CONSERTO / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
            if (pastas[-1] / "estrutura.html").exists():  # ja vem sem texto de terceiros
                shutil.copy2(pastas[-1] / "estrutura.html", CONSERTO / "estrutura.html")
    (CONSERTO / "validacao.txt").write_text(validacao or "(primeira rodada)", encoding="utf-8")


def aplicar_mudancas(permitir_codigo: bool) -> str | None:
    """Leva para a pasta do robo so o que e permitido. Devolve None se aplicou algo,
    "" se a IA nao mudou nada, ou o motivo da recusa (nesse caso nada e aplicado)."""
    problemas = []
    copia = CONSERTO / "convites.py"
    codigo_novo = copia.exists() and copia.read_bytes() != (PASTA / "convites.py").read_bytes()
    if codigo_novo and not permitir_codigo:
        shutil.copy2(PASTA / "convites.py", copia)  # devolve a copia original para a proxima rodada
        problemas.append("convites.py nao pode ser editado (permitir_ia_editar_codigo esta desligado), mude so seletores.json")
        codigo_novo = False
    elif codigo_novo:
        try:
            py_compile.compile(str(copia), doraise=True)
        except py_compile.PyCompileError:
            problemas.append("convites.py editado nao compila")
    try:
        novos = json.loads((CONSERTO / "seletores.json").read_text(encoding="utf-8"))
        problema = problema_nos_seletores(novos)
    except Exception as erro:
        novos, problema = None, f"seletores.json nao e JSON valido ({erro.__class__.__name__})"
    if problema:
        problemas.append(problema)
    if problemas:
        return "; ".join(problemas)

    aplicou = False
    if novos != seletores_atuais():
        cfg = ler_json(PASTA / "config.json")
        cfg["seletores"] = novos
        (PASTA / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        aplicou = True
    if codigo_novo:
        shutil.copy2(copia, PASTA / "convites.py")
        aplicou = True
    return None if aplicou else ""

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
    ferramenta("diagnostico")  # foto nova da pagina, sem clicar em nada
    permitir_codigo = bool(cfg.get("permitir_ia_editar_codigo"))
    validacao, res, consertou, mudou = "", "", False, False

    for rodada in range(1, RODADAS + 1):
        preparar_pasta(rodada, validacao, permitir_codigo)
        prompt = ((PASTA / "REPARO.md").read_text(encoding="utf-8")
                  + f"\n\nMotivo desta chamada: {motivo}\nRodada {rodada} de {RODADAS}."
                  + (" Pode editar convites.py." if permitir_codigo else " NAO edite convites.py (so leitura).") + "\n")
        final = [prompt if p == "{prompt}" else p.replace("{prompt}", prompt) for p in cmd]
        log(f"Chamando a IA de conserto ({nome_ia}), rodada {rodada}...")
        try:
            r = subprocess.run(final, cwd=CONSERTO, capture_output=True, text=True, timeout=1800,
                               stdin=subprocess.DEVNULL, env=plataforma.ambiente_para(cmd[0]))
            saida = (r.stdout or "") + (r.stderr or "")
        except subprocess.TimeoutExpired:
            saida = "RESULTADO: FALHOU - a IA passou de 30 minutos"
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
        if "PRECISA_HUMANO" in res:
            ferramenta("restaurar")
            marcar_tratado()
            plataforma.avisar(TITULO, res.replace("RESULTADO:", "").strip())
            return 1
        if "FALHOU" in res:
            break

        erro = aplicar_mudancas(permitir_codigo)
        if erro is None:
            mudou = True
        elif erro:
            log(f"Mudanca da IA recusada: {erro}")
            validacao = f"Sua mudanca foi recusada pelo vigia e NAO foi aplicada: {erro}"
            continue
        codigo, _ = ferramenta("validar")
        if codigo == 0:
            consertou = True
            break
        validacao = resultado_validacao()
        log(f"Rodada {rodada} nao validou.")

    marcar_tratado()
    if consertou:
        if mudou:
            log("Validado. Rodando os convites pendentes agora.")
            texto = res.split("CONSERTADO", 1)[1].strip(" -") if "CONSERTADO" in res else "seletores atualizados"
            plataforma.avisar(TITULO, "Consertei o robo: " + texto)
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

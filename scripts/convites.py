"""
Convites diarios no LinkedIn para recrutadores.

Roda no SEU computador, com um perfil de navegador proprio onde voce
loga no LinkedIn uma unica vez. Cada execucao:
  1. Ve quantos dias passaram desde a ultima vez (arquivo estado.json).
  2. Soma 15 convites por dia "devido" (com teto, para nao virar bola de neve).
  3. Manda os convites respeitando limite por dia e por semana.
  4. Anota quem foi convidado, para nunca repetir.

Uso:
  python convites.py --login    abre o navegador para voce logar (1a vez)
  python convites.py --teste    manda 1 convite com o navegador visivel
  python convites.py            execucao normal (o agendador chama assim)
  python convites.py --status   mostra o que ja foi feito
  python convites.py --diagnostico  abre a busca SEM clicar e salva um relatorio
                                    (use quando o LinkedIn mudar o layout)

Se o LinkedIn mudar o site, quase sempre da para consertar so editando
"seletores" no config.json, sem mexer neste arquivo.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
# mascara: texto escrito por outras pessoas (nomes, headlines) vira <x> antes de ir para a IA de conserto
from plataforma import PALAVRAS_OK, limpar_para_ia, mascarar  # noqa: E402

# ------------- CONFIGURACAO (edite config.json, nao este arquivo) -------------
PADRAO = {
    "convites_por_dia": 15,
    "max_num_dia": 30,          # teto num unico dia, mesmo compensando dias perdidos
    "max_por_semana": 100,      # teto nos ultimos 7 dias (o LinkedIn barra acima disso)
    "max_divida": 45,           # no maximo 3 dias de atraso acumulado
    "dias_que_contam": [0, 1, 2, 3, 4, 5, 6],  # 0=segunda ... 6=domingo
    "termos": ["tech recruiter", "IT recruiter", "LATAM recruiter"],
    "pausa_entre_convites_seg": [25, 70],
    "max_paginas_por_termo": 10,
    "navegador_visivel": False,  # True abre uma janela do Chrome enquanto roda
    "min_conexoes_em_comum": 1,  # so convida quem tem pelo menos N conexoes em comum (0 = qualquer um)
    "avisar_no_mac": True,       # notificacao do sistema (Mac/Windows/Linux) quando algo der errado ou no fim do dia
    # Diagnostico com print e HTML original da pagina (tem nomes e textos de outras pessoas).
    # Desligado por padrao: a IA de conserto so ve a estrutura da pagina sem esses textos.
    "salvar_diagnostico_bruto": False,
    # Execucoes do agendador esperam um tempo aleatorio (0 a N minutos) antes de comecar, para os
    # convites nao sairem sempre no mesmo horario. 0 desliga. Acima de ~100 o vigia das 9h pode
    # cansar de esperar, entao o maximo usado e 110.
    "atraso_aleatorio_min": 90,
    # Jeitos de achar as coisas na pagina. Se o LinkedIn mudar, ajuste aqui.
    "seletores": {
        # CSS dos botoes "Conectar" na busca (tentados em ordem, usa o 1o que achar algo)
        "botao_conectar_css": [
            '[aria-label*="to connect"]',
            '[aria-label*="para se conectar"]',
            '[aria-label^="Convidar"]',
            '[aria-label^="Invite"]',
        ],
        # Texto visivel do botao, usado se nenhum CSS acima achar nada
        "botao_conectar_texto": ["Conectar", "Connect"],
        # Texto do botao que envia o convite na janelinha
        "botao_enviar_texto": ["Enviar sem nota", "Send without a note", "Enviar agora", "Send now", "Enviar", "Send"],
        # Link do perfil dentro do card
        "link_perfil_css": 'a[href*="/in/"]',
    },
}
_cfg_arquivo = PASTA / "config.json"
_cfg_usuario = json.loads(_cfg_arquivo.read_text(encoding="utf-8")) if _cfg_arquivo.exists() else {}
CFG = {**PADRAO, **_cfg_usuario}
CFG["seletores"] = {**PADRAO["seletores"], **_cfg_usuario.get("seletores", {})}
SEL = CFG["seletores"]
CONVITES_POR_DIA = int(CFG["convites_por_dia"])
MAX_NUM_DIA = int(CFG["max_num_dia"])
MAX_POR_SEMANA = int(CFG["max_por_semana"])
MAX_DIVIDA = int(CFG["max_divida"])
DIAS_QUE_CONTAM = set(CFG["dias_que_contam"])
TERMOS = list(CFG["termos"])
PAUSA_ENTRE_CONVITES = tuple(CFG["pausa_entre_convites_seg"])
MAX_PAGINAS_POR_TERMO = int(CFG["max_paginas_por_termo"])
MOSTRAR_NAVEGADOR = bool(CFG["navegador_visivel"])
MIN_EM_COMUM = int(CFG["min_conexoes_em_comum"])
AVISAR = bool(CFG["avisar_no_mac"])
DIAG_BRUTO = bool(CFG["salvar_diagnostico_bruto"])
ATRASO_MAX_MIN = max(0, min(int(CFG["atraso_aleatorio_min"]), 110))
# ---------------------------------------------------------------------------
PERFIL = PASTA / "perfil-navegador"
ESTADO = PASTA / "estado.json"
LOG = PASTA / "convites.log"
TRAVA = PASTA / ".rodando"
RODANDO = 4  # codigo de saida quando outra execucao ja esta rodando


def processo_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        codigo = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(codigo))
        ctypes.windll.kernel32.CloseHandle(h)
        return codigo.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def trava_ativa() -> bool:
    """True se outra execucao esta rodando de verdade. Trava de processo morto e apagada."""
    if not TRAVA.exists():
        return False
    try:
        pid = int(TRAVA.read_text().strip() or 0)
    except (ValueError, OSError):
        pid = 0
    if processo_vivo(pid) and time.time() - TRAVA.stat().st_mtime < 6 * 3600:
        return True
    try:
        TRAVA.unlink()
    except OSError:
        pass
    return False


DIAGNOSTICO = PASTA / "diagnostico"

ENVIAR = re.compile("^(" + "|".join(re.escape(t) for t in SEL["botao_enviar_texto"]) + ")$", re.I)
# Janelinhas que pedem e-mail ou "como voce conhece": pula a pessoa
PEDE_MAIS = re.compile(r"(e-?mail|como voc[eê] conhece|se conhecem|how do you know|know each other)", re.I)
DIALOGO = '[role="dialog"]:visible, [role="alertdialog"]:visible'
CAMPO_EMAIL = 'input[type="email"], input[name*="email" i], input[id*="email" i]'
FECHAR = re.compile(r"^(Fechar|Dismiss|Close|Descartar|Discard)", re.I)
ENVIADO_OK = re.compile(r"(Pendente|Pending|Convite enviado|Invitation sent)", re.I)
LIMITE = re.compile(r"(weekly invitation limit|limite semanal de convites|reached the weekly|atingiu o limite)", re.I)


def log(msg: str) -> None:
    linha = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(linha, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def avisar(titulo: str, texto: str) -> None:
    """Notificacao do sistema (Mac, Windows ou Linux)."""
    if not AVISAR:
        return
    try:
        import plataforma
        plataforma.avisar(titulo, texto)
    except Exception:
        pass


EXECUCOES = PASTA / "execucoes.jsonl"
ULTIMA = PASTA / "ultima_execucao.json"


def registrar(status: str, **dados) -> None:
    """Relatorio estruturado de cada execucao (lido pelo vigia diario).
    status: ok | parcial | nada_a_fazer | falhou | nao_logado | limite_linkedin | erro"""
    r = {"quando": datetime.now().isoformat(timespec="seconds"), "status": status, **dados}
    ULTIMA.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    with EXECUCOES.open("a", encoding="utf-8") as f:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")


def carregar_estado() -> dict:
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"ultimo_dia": None, "divida": 0, "enviados": [], "bloqueado_ate": None}


def salvar_estado(e: dict) -> None:
    tmp = ESTADO.with_suffix(".tmp")
    tmp.write_text(json.dumps(e, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(ESTADO)


def atualizar_divida(e: dict, hoje: date) -> None:
    """Soma 15 por dia que conta desde a ultima execucao (inclusive hoje)."""
    inicio = date.fromisoformat(e["ultimo_dia"]) + timedelta(days=1) if e["ultimo_dia"] else hoje
    d = inicio
    while d <= hoje:
        if d.weekday() in DIAS_QUE_CONTAM:
            e["divida"] += CONVITES_POR_DIA
        d += timedelta(days=1)
    e["divida"] = min(e["divida"], MAX_DIVIDA)
    e["ultimo_dia"] = hoje.isoformat()


def quantos_hoje(e: dict, hoje: date) -> int:
    enviados_hoje = sum(1 for x in e["enviados"] if x["dia"] == hoje.isoformat())
    semana = (hoje - timedelta(days=6)).isoformat()
    enviados_semana = sum(1 for x in e["enviados"] if x["dia"] >= semana)
    return max(0, min(e["divida"], MAX_NUM_DIA - enviados_hoje, MAX_POR_SEMANA - enviados_semana))


def abrir_navegador(p, visivel: bool):
    args = ["--disable-blink-features=AutomationControlled"]
    opcoes = dict(user_data_dir=str(PERFIL), headless=not visivel, args=args,
                  viewport={"width": 1366, "height": 850}, locale="pt-BR")
    try:
        return p.chromium.launch_persistent_context(channel="chrome", **opcoes)
    except Exception:
        return p.chromium.launch_persistent_context(**opcoes)


def esta_logado(page) -> bool:
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    return "/feed" in page.url and "login" not in page.url and "checkpoint" not in page.url


# Card da pessoa: sobe a partir do botao Conectar enquanto o bloco tiver no maximo 1 botao
# Conectar e no maximo 1 linha de "conexoes em comum". Assim pega o card inteiro sem invadir
# o vizinho. (Os nomes das conexoes em comum tambem sao links /in/, entao nao da para parar
# no "mais de 1 perfil".)
CARD_JS = """(el, a) => {
  const nBotoes = n => {
    const s = new Set();
    for (const c of a.css) { try { n.querySelectorAll(c).forEach(x => s.add(x)); } catch (e) {} }
    n.querySelectorAll('button, a').forEach(x => {
      const t = (x.innerText || '').trim().toLowerCase();
      if (a.textos.includes(t)) s.add(x);
    });
    return s.size;
  };
  const nComum = n => ((n.innerText || '').match(/(mutual connection|em comum)/gi) || []).length;
  let n = el, card = null;
  for (let i = 0; i < 25 && n && n !== document.body; i++, n = n.parentElement) {
    if (nBotoes(n) > 1 || nComum(n) > 1) break;
    if (n.querySelector(a.sel)) card = n;
  }
  if (!card) return {link: null, texto: '', nome: ''};
  const links = [...card.querySelectorAll(a.sel)];
  const p = links.find(x => (x.innerText || '').trim()) || links[0];
  const nome = p ? (p.innerText || '').trim().split('\\n')[0] : '';
  return {link: p ? p.href.split('?')[0] : null, texto: card.innerText || '', nome: nome};
}"""


def args_card() -> dict:
    return {"sel": SEL["link_perfil_css"], "css": SEL["botao_conectar_css"],
            "textos": [t.lower() for t in SEL["botao_conectar_texto"]]}


def conexoes_em_comum(texto: str) -> int:
    """Le do card quantas conexoes em comum a pessoa tem (PT e EN).
    Formatos: "5 conexoes em comum", "Ana e mais 3 conexoes em comum",
    "Ana, Bia & 2 other mutual connections", "Ana is a mutual connection"."""
    t = " ".join(texto.split())
    m = re.search(r"([^.\n]{0,80}?)(\d[\d.,]*)\s+(?:outras?\s+)?conex(?:ões|oes|ão|ao)\s+em\s+comum", t, re.I) \
        or re.search(r"([^.\n]{0,80}?)(\d[\d.,]*)\s+(?:other\s+)?mutual\s+connections?", t, re.I)
    if m:
        n = int(re.sub(r"[.,]", "", m.group(2)))
        antes = m.group(1)
        if re.search(r"(e\s+mais|and|&|\+)\s*$", antes.strip() + " ", re.I) or re.search(r"(e\s+mais|and|&)\s*$", antes.strip(), re.I):
            # nomes citados antes do numero: "Ana, Bia & 2 other" = 2 + 2 nomes
            nomes = antes.split("&")[0].split(" and ")[0].split(" e mais")[0]
            n += nomes.count(",") + 1
        return n
    m = re.search(r"(?:and|e)\s+[^,]+?\s+(?:are mutual connections|s[aã]o conex[õo]es em comum)", t, re.I)
    if m:
        return 2
    if re.search(r"(conex(ão|ao)\s+em\s+comum|mutual\s+connection)", t, re.I):
        return 1
    return 0


# Copia o HTML da busca sem nenhum texto de terceiros: textos e rotulos passam pela mascara,
# atributos que podem ter texto livre sao apagados, links de perfil viram /in/<perfil>.
# Fica a estrutura (tags, classes, roles, aria-label mascarado), que e o que serve para
# consertar seletor.
ESTRUTURA_JS = r"""(a) => {
  const ok = new Set(a.ok);
  const mascarar = (s, lim) => {
    let t = (s || '').replace(/[\p{L}\p{N}]+/gu, p => (/^\d+$/.test(p) || ok.has(p.toLowerCase())) ? p : '<x>');
    t = t.replace(/<x>(?:[\s,.&'-]*<x>)+/g, '<x>').replace(/[^\p{L}\p{N}\s<>.,&()'\/:+-]/gu, '');
    return t.split(/\s+/).join(' ').trim().slice(0, lim);
  };
  const raiz = (document.querySelector('main') || document.body).cloneNode(true);
  raiz.querySelectorAll('script,style,svg,img,picture,video,noscript,code,iframe,template').forEach(e => e.remove());
  const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_COMMENT);
  const nos = [];
  while (w.nextNode()) nos.push(w.currentNode);
  for (const n of nos) {
    if (n.nodeType === 8) { n.remove(); continue; }
    n.textContent = n.textContent.trim() ? mascarar(n.textContent, 80) : '';
  }
  for (const el of raiz.querySelectorAll('*')) {
    for (const at of [...el.attributes]) {
      const nome = at.name, v = at.value;
      if (['class', 'role', 'type', 'disabled', 'aria-hidden', 'aria-expanded', 'tabindex'].includes(nome)) {
        el.setAttribute(nome, v.replace(/[^\w\s:-]/g, '').slice(0, 300));
      } else if (nome === 'id' || nome.startsWith('data-')) {
        el.setAttribute(nome, /^[\w:-]{0,60}$/.test(v) ? v : '<x>');
      } else if (nome === 'href') {
        let h = v.split('?')[0].split('#')[0].replace(/\/in\/[^\/]+/, '/in/<perfil>');
        el.setAttribute('href', /^(https:\/\/www\.linkedin\.com)?\/[\w\/<>.-]*$/.test(h) ? h : '<x>');
      } else if (['aria-label', 'title', 'alt', 'placeholder'].includes(nome)) {
        el.setAttribute(nome, mascarar(v, 120));
      } else {
        el.removeAttribute(nome);
      }
    }
  }
  return raiz.outerHTML.slice(0, a.max);
}"""


def estrutura_da_pagina(page) -> str:
    return page.evaluate(ESTRUTURA_JS, {"ok": PALAVRAS_OK, "max": 400_000})


def achar_botoes_conectar(page):
    """Tenta cada jeito de achar os botoes Conectar. Devolve (locator, jeito)."""
    for css in SEL["botao_conectar_css"]:
        loc = page.locator(css)
        if loc.count():
            return loc, f"css {css}"
    for txt in SEL["botao_conectar_texto"]:
        loc = page.locator("button, a").filter(has_text=re.compile(rf"^\s*{re.escape(txt)}\s*$", re.I))
        if loc.count():
            return loc, f"texto {txt}"
    return page.locator("#nada-encontrado-xyz"), "nenhum"


def salvar_diagnostico(page, motivo: str, extra: dict | None = None) -> Path:
    """Salva a estrutura da pagina (sem textos de terceiros) + resumo, para consertar depois.
    Com "salvar_diagnostico_bruto": true no config, salva tambem print e HTML original (so para humanos)."""
    pasta = DIAGNOSTICO / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    pasta.mkdir(parents=True, exist_ok=True)
    try:
        (pasta / "estrutura.html").write_text(estrutura_da_pagina(page), encoding="utf-8")
    except Exception:
        pass
    if DIAG_BRUTO:
        try:
            page.screenshot(path=str(pasta / "tela.png"), full_page=True)
            (pasta / "pagina.html").write_text(page.content(), encoding="utf-8")
        except Exception:
            pass
    resumo = {"motivo": motivo, "url": page.url, **(extra or {})}
    try:
        resumo["contagem_por_seletor_css"] = {c: page.locator(c).count() for c in SEL["botao_conectar_css"]}
        resumo["contagem_por_texto"] = {
            t: page.locator("button, a").filter(has_text=re.compile(rf"^\s*{re.escape(t)}\s*$", re.I)).count()
            for t in SEL["botao_conectar_texto"]}
        resumo["links_de_perfil"] = page.locator(SEL["link_perfil_css"]).count()
        rotulos = page.eval_on_selector_all(
            "button[aria-label], a[aria-label]", "els => els.map(e => e.getAttribute('aria-label')).slice(0, 40)")
        resumo["aria_labels_de_botoes"] = [mascarar(r) for r in rotulos]
    except Exception as erro:
        resumo["erro_ao_contar"] = str(erro)
    (pasta / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    # guarda so os 10 diagnosticos mais recentes
    for velho in sorted(DIAGNOSTICO.iterdir())[:-10]:
        for f in velho.iterdir():
            f.unlink()
        velho.rmdir()
    return pasta


def url_busca(termo: str, pagina: int) -> str:
    rede = "%5B%22S%22%5D" if MIN_EM_COMUM > 0 else "%5B%22S%22%2C%22O%22%5D"
    return ("https://www.linkedin.com/search/results/people/?keywords="
            + quote(termo) + "&network=" + rede + "&page=" + str(pagina))


def dialogos(page):
    return page.locator(DIALOGO)


def esperar_dialogo(page, ms: int = 5000) -> bool:
    try:
        dialogos(page).first.wait_for(state="visible", timeout=ms)
        return True
    except Exception:
        return False


def dialogo_pede_mais(page) -> bool:
    """Janela que pede e-mail ou 'como voce conhece': nao da para enviar sem nota."""
    d = dialogos(page)
    for i in range(d.count()):
        caixa = d.nth(i)
        try:
            if PEDE_MAIS.search(caixa.inner_text() or "") or caixa.locator(CAMPO_EMAIL).count():
                return True
        except Exception:
            pass
    return False


def fechar_dialogos(page) -> bool:
    """Fecha janelas abertas (Esc, depois o X ou 'Descartar'). True se nao sobrou nenhuma."""
    for _ in range(3):
        if dialogos(page).count() == 0:
            return True
        try:
            page.keyboard.press("Escape")
            page.wait_for_timeout(800)
        except Exception:
            pass
        d = dialogos(page)
        if d.count() == 0:
            return True
        try:
            x = d.last.get_by_role("button", name=FECHAR)
            if x.count():
                x.first.click(timeout=3000)
                page.wait_for_timeout(800)
        except Exception:
            pass
    return dialogos(page).count() == 0


def pausa(a: float, b: float) -> None:
    time.sleep(random.uniform(a, b))


def enviar_convites(page, e: dict, meta: int, hoje: date, motivos: dict) -> int:
    ja = {x["url"] for x in e["enviados"]}
    enviados = 0
    termos = TERMOS[:]
    random.shuffle(termos)
    for termo in termos:
        for pagina in range(1, MAX_PAGINAS_POR_TERMO + 1):
            if enviados >= meta:
                return enviados
            page.goto(url_busca(termo, pagina), wait_until="domcontentloaded")
            page.wait_for_timeout(random.randint(3000, 6000))
            page.mouse.wheel(0, random.randint(800, 1600))
            page.wait_for_timeout(1500)

            botoes, jeito = achar_botoes_conectar(page)
            n = botoes.count()
            motivos["paginas"] = motivos.get("paginas", 0) + 1
            if n == 0:
                motivos["paginas_sem_botao"] = motivos.get("paginas_sem_botao", 0) + 1
                if pagina == 1 and not motivos.get("diag_salvo"):
                    motivos["diag_salvo"] = str(salvar_diagnostico(page, "nenhum botao Conectar na busca", {"termo": termo}))
                break
            if jeito != motivos.get("jeito"):
                log(f"Botoes Conectar achados por: {jeito}")
                motivos["jeito"] = jeito
            # O botao Conectar vira "Pendente" depois do convite, entao a lista encolhe:
            # reconta a cada volta e nao avanca o indice quando um convite sai.
            i = -1
            while True:
                i += 1
                if i >= botoes.count():
                    break
                if enviados >= meta:
                    return enviados
                b = botoes.nth(i)
                etapa = "ler card"
                try:
                    rotulo = (b.get_attribute("aria-label") or b.inner_text() or "").strip()
                    card = b.evaluate(CARD_JS, args_card(), timeout=5000) or {}
                    perfil = (card.get("link") or "").split("?")[0] or "nome:" + rotulo
                    if perfil in ja:
                        motivos["ja_convidado"] = motivos.get("ja_convidado", 0) + 1
                        continue
                    texto_card = card.get("texto") or ""
                    if MIN_EM_COMUM > 0 and conexoes_em_comum(texto_card) < MIN_EM_COMUM:
                        motivos["sem_conexoes_em_comum"] = motivos.get("sem_conexoes_em_comum", 0) + 1
                        continue
                    etapa = "clicar Conectar"
                    b.scroll_into_view_if_needed()
                    pausa(1, 3)
                    b.click()
                    page.wait_for_timeout(2000)
                    if page.get_by_text(LIMITE).count():
                        log("LinkedIn avisou limite semanal. Parando ate a semana que vem.")
                        e["bloqueado_ate"] = (hoje + timedelta(days=7)).isoformat()
                        avisar("Convites LinkedIn", "LinkedIn avisou limite semanal. Pausado por 7 dias.")
                        return enviados
                    esperar_dialogo(page)
                    if dialogo_pede_mais(page):
                        motivos["pede_email_ou_como_conhece"] = motivos.get("pede_email_ou_como_conhece", 0) + 1
                        fechar_dialogos(page)
                        continue
                    etapa = "achar botao Enviar"
                    d = dialogos(page)
                    enviar = d.last.get_by_role("button", name=ENVIAR) if d.count() else page.get_by_role("button", name=ENVIAR)
                    if enviar.count() and not enviar.first.is_enabled():
                        # "Enviar sem nota" cinza: o LinkedIn quer e-mail ou nota. Pula a pessoa.
                        motivos["pede_email_ou_como_conhece"] = motivos.get("pede_email_ou_como_conhece", 0) + 1
                        fechar_dialogos(page)
                        continue
                    if enviar.count() == 0:
                        motivos["sem_botao_enviar"] = motivos.get("sem_botao_enviar", 0) + 1
                        if motivos["sem_botao_enviar"] == 3 and not motivos.get("diag_envio"):
                            motivos["diag_envio"] = str(salvar_diagnostico(page, "clicou Conectar mas nao achou o botao de enviar"))
                        fechar_dialogos(page)
                        continue
                    etapa = "clicar Enviar"
                    enviar.first.click(timeout=10000)
                    page.wait_for_timeout(2000)
                    if page.get_by_text(LIMITE).count():
                        log("LinkedIn avisou limite semanal. Parando ate a semana que vem.")
                        e["bloqueado_ate"] = (hoje + timedelta(days=7)).isoformat()
                        avisar("Convites LinkedIn", "LinkedIn avisou limite semanal. Pausado por 7 dias.")
                        return enviados
                    etapa = "confirmar envio"
                    for _ in range(6):  # a janela fecha quando o convite sai
                        if dialogos(page).count() == 0 or dialogo_pede_mais(page):
                            break
                        page.wait_for_timeout(1000)
                    if dialogos(page).count():
                        # janela continua aberta: o convite NAO saiu. Nao conta como enviado.
                        chave = "pede_email_ou_como_conhece" if dialogo_pede_mais(page) else "envio_nao_confirmado"
                        motivos[chave] = motivos.get(chave, 0) + 1
                        if chave == "envio_nao_confirmado" and not motivos.get("diag_confirmacao"):
                            motivos["diag_confirmacao"] = str(salvar_diagnostico(page, "clicou Enviar mas a janela nao fechou"))
                        fechar_dialogos(page)
                        continue
                    nome = re.sub(r"^(Invite|Convidar)\s+|\s+(to connect|para se conectar)$", "", rotulo)
                    if nome == rotulo and card.get("nome"):  # botao sem o nome no rotulo
                        nome = card["nome"]
                    e["enviados"].append({"dia": hoje.isoformat(), "url": perfil, "nome": nome, "termo": termo})
                    e["divida"] = max(0, e["divida"] - 1)
                    ja.add(perfil)
                    salvar_estado(e)
                    enviados += 1
                    i -= 1  # o botao deste perfil sumiu da lista
                    log(f"Convite {enviados}/{meta}: {nome} ({termo})")
                    if "/search/" not in page.url:
                        page.go_back()
                        page.wait_for_timeout(2500)
                    pausa(*PAUSA_ENTRE_CONVITES)
                except Exception as erro:  # um card quebrado nao derruba o resto
                    motivos["erro"] = motivos.get("erro", 0) + 1
                    por_etapa = motivos.setdefault("erros_por_etapa", {})
                    por_etapa[etapa] = por_etapa.get(etapa, 0) + 1
                    log(f"Pulei um perfil: {erro.__class__.__name__} em '{etapa}'")
                    if not motivos.get("diag_erro"):  # guarda a 1a falha para entender depois
                        try:
                            motivos["diag_erro"] = str(salvar_diagnostico(
                                page, f"{erro.__class__.__name__} em '{etapa}'",
                                {"erro": limpar_para_ia(str(erro), 800), "termo": termo, "pagina": pagina}))
                        except Exception:
                            pass
                    try:
                        fechar_dialogos(page)
                    except Exception:
                        pass
    return enviados


def diagnostico(page) -> int:
    """Abre a busca, nao clica em nada e mostra o que o script enxerga."""
    termo = TERMOS[0]
    page.goto(url_busca(termo, 1), wait_until="domcontentloaded")
    page.wait_for_timeout(5000)
    page.mouse.wheel(0, 1200)
    page.wait_for_timeout(1500)
    botoes, jeito = achar_botoes_conectar(page)
    n = botoes.count()
    print(f"Busca: {termo}")
    print(f"Botoes Conectar: {n} (achados por: {jeito})")
    for i in range(min(n, 8)):
        b = botoes.nth(i)
        rotulo = (b.get_attribute("aria-label") or b.inner_text() or "").strip()
        card = b.evaluate(CARD_JS, args_card()) or {}
        link = card.get("link") or "(sem link)"
        comum = conexoes_em_comum(card.get("texto") or "")
        print(f"  - {rotulo} | {link.split('?')[0]} | conexoes em comum: {comum}")
    amostra = []
    for i in range(min(n, 8)):
        card = botoes.nth(i).evaluate(CARD_JS, args_card()) or {}
        amostra.append({"link": card.get("link"), "comum": conexoes_em_comum(card.get("texto") or "")})
    pasta = salvar_diagnostico(page, "diagnostico manual", {"termo": termo, "botoes": n, "jeito": jeito})
    res = {"quando": datetime.now().isoformat(timespec="seconds"), "botoes": n, "jeito": jeito,
           "com_link": sum(1 for x in amostra if x["link"]),
           "com_conexoes_em_comum": sum(1 for x in amostra if x["comum"] > 0),
           "pasta": str(pasta)}
    res["ok"] = n > 0 and res["com_link"] > 0 and (MIN_EM_COMUM == 0 or res["com_conexoes_em_comum"] > 0)
    (PASTA / "ultimo_diagnostico.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Relatorio salvo em: {pasta}")
    print("OK" if res["ok"] else "PROBLEMA: veja ultimo_diagnostico.json e resumo.json; ajuste 'seletores' no config.json.")
    return 0 if res["ok"] else 2


def esperar_horario_aleatorio(e: dict, hoje: date) -> None:
    """Horario irregular: espera de 0 a ATRASO_MAX_MIN minutos, so se tiver convite para mandar hoje."""
    if ATRASO_MAX_MIN == 0 or (e.get("bloqueado_ate") and hoje.isoformat() < e["bloqueado_ate"]):
        return
    simulado = json.loads(json.dumps(e))
    atualizar_divida(simulado, hoje)
    if quantos_hoje(simulado, hoje) == 0:
        return
    minutos = random.uniform(0, ATRASO_MAX_MIN)
    log(f"Horario irregular: comecando daqui a {minutos:.0f} min.")
    time.sleep(minutos * 60)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--teste", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--diagnostico", action="store_true")
    ap.add_argument("--agendado", action="store_true", help="chamado pelo agendador: espera um tempo aleatorio antes")
    a = ap.parse_args()

    e = carregar_estado()
    hoje = date.today()

    if a.status:
        print(f"Ultimo dia que rodou: {e['ultimo_dia']}")
        print(f"Convites pendentes (divida): {e['divida']}")
        print(f"Total enviados: {len(e['enviados'])}")
        for x in e["enviados"][-15:]:
            print(f"  {x['dia']}  {x['nome']}")
        return 0

    if trava_ativa():
        print("Ja tem uma execucao rodando.")
        if not (a.login or a.diagnostico):
            log("Outra execucao ja esta rodando; esta saiu sem fazer nada.")
        return RODANDO
    TRAVA.write_text(str(os.getpid()))  # trava antes de esperar: o vigia ve que tem execucao a caminho
    try:
        if a.agendado and not (a.login or a.teste or a.diagnostico):
            esperar_horario_aleatorio(e, hoje)
        return _rodar(a, e, hoje)
    except Exception as erro:
        import traceback
        log(f"ERRO inesperado: {erro!r}")
        if not (a.login or a.diagnostico):
            registrar("erro", erro=repr(erro), traceback=traceback.format_exc()[-3000:])
        avisar("Convites LinkedIn", f"Erro: {erro.__class__.__name__}. O vigia vai olhar.")
        return 3
    finally:
        TRAVA.unlink(missing_ok=True)


def _rodar(a, e: dict, hoje: date) -> int:
    if True:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            if a.login:
                ctx = abrir_navegador(p, visivel=True)
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto("https://www.linkedin.com/login")
                print("Faca login no LinkedIn na janela que abriu. Espero ate 10 minutos...", flush=True)
                ok = False
                for _ in range(120):
                    page.wait_for_timeout(5000)
                    u = page.url
                    if "/feed" in u or "/mynetwork" in u or "/in/" in u:
                        page.wait_for_timeout(3000)
                        ok = True
                        break
                ctx.close()
                print("Login salvo!" if ok else "Nao detectei o login. Tente de novo.")
                return 0 if ok else 1

            if a.diagnostico:
                ctx = abrir_navegador(p, visivel=MOSTRAR_NAVEGADOR)
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.set_default_timeout(10000)
                page.set_default_navigation_timeout(60000)
                if not esta_logado(page):
                    print("Nao esta logado. Rode: --login")
                    ctx.close()
                    return 1
                r = diagnostico(page)
                ctx.close()
                return r

            if e.get("bloqueado_ate") and hoje.isoformat() < e["bloqueado_ate"]:
                log(f"Pausado por limite do LinkedIn ate {e['bloqueado_ate']}.")
                registrar("limite_linkedin", bloqueado_ate=e["bloqueado_ate"])
                return 0

            if not a.teste:
                atualizar_divida(e, hoje)
                salvar_estado(e)
            meta = 1 if a.teste else quantos_hoje(e, hoje)
            if meta == 0:
                log("Nada a enviar agora (meta do dia ou da semana ja batida).")
                if not a.teste:
                    registrar("nada_a_fazer", pendentes=e["divida"])
                return 0

            ctx = abrir_navegador(p, visivel=MOSTRAR_NAVEGADOR or a.teste)
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(10000)
            page.set_default_navigation_timeout(60000)  # Mac recem-acordado pode ter rede lenta
            logado = False
            for tentativa in range(3):  # rede pode estar lenta logo depois de acordar
                try:
                    logado = esta_logado(page)
                    break
                except Exception as erro:
                    log(f"Falha ao abrir o LinkedIn ({erro.__class__.__name__}), tentando de novo em 1 min")
                    time.sleep(60)
            if not logado:
                log("Nao esta logado. Rode: python convites.py --login")
                avisar("Convites LinkedIn", "Sua sessao do LinkedIn expirou. Rode o login de novo.")
                registrar("nao_logado", teste=a.teste)
                ctx.close()
                return 1
            log(f"Comecando: meta de hoje = {meta}, pendentes = {e['divida']}")
            motivos: dict = {}
            n = enviar_convites(page, e, meta, hoje, motivos)
            salvar_estado(e)
            pulos = {k: v for k, v in motivos.items() if k not in ("jeito", "diag_salvo", "diag_envio", "diag_erro", "paginas")}
            log(f"Fim: {n} convites enviados hoje. Pendentes: {e['divida']}. Pulados: {pulos}")
            if n == 0 and meta > 0:
                pasta = motivos.get("diag_salvo") or motivos.get("diag_envio") or str(salvar_diagnostico(page, "0 convites enviados", motivos))
                log(f"Nenhum convite enviado. Diagnostico salvo em {pasta}")
                avisar("Convites LinkedIn", "Nenhum convite enviado hoje. O LinkedIn pode ter mudado. Rode --diagnostico.")
            elif n:
                avisar("Convites LinkedIn", f"{n} convites enviados hoje.")
            if e.get("bloqueado_ate") and e["bloqueado_ate"] > hoje.isoformat():
                st = "limite_linkedin"
            elif n == 0:
                st = "falhou"
            elif n < meta and (motivos.get("erro", 0) + motivos.get("sem_botao_enviar", 0)) > n:
                st = "parcial"  # mandou alguns mas errou mais do que acertou
            else:
                st = "ok"
            registrar(st, teste=a.teste, meta=meta, enviados=n, pendentes=e["divida"], pulados=pulos,
                      jeito=motivos.get("jeito"),
                      diagnostico=motivos.get("diag_salvo") or motivos.get("diag_envio") or motivos.get("diag_erro"))
            ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

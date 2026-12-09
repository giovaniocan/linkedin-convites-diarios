<h1 align="center">🤝 LinkedIn Convites Diários</h1>

<p align="center">
  <b>Mande convites de conexão para recrutadores todo santo dia, sem lembrar, sem abrir nada.</b><br>
  Roda sozinho no seu computador e, se o LinkedIn mudar o site, uma IA conserta o robô sozinha.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/macOS-suportado-000000?logo=apple&logoColor=white" alt="macOS">
  <img src="https://img.shields.io/badge/Windows-suportado-0078D6?logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/Linux-suportado-FCC624?logo=linux&logoColor=black" alt="Linux">
  <img src="https://img.shields.io/badge/IA-Claude%20%7C%20Codex%20%7C%20Gemini%20%7C%20outras-D97757" alt="Qualquer IA">
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/licença-MIT-22C55E" alt="MIT">
</p>

---

## ✨ O que faz

- 🔎 **Busca** no LinkedIn os termos que você escolher (padrão: `tech recruiter`, `IT recruiter`, `LATAM recruiter`).
- 🤝 **Só convida quem tem conexões em comum** com você (2º grau). Quem não tem, ele pula.
- 📅 **15 convites por dia**, todo dia. Ficou dias sem ligar o computador? Ele compensa o atraso em **lotes de até 15, com pelo menos 2h entre um e outro** (no máximo 40 por dia e 100 nos últimos 7 dias, que é como o LinkedIn conta: o limite não zera na segunda, ele é corrido).
- 🚫 **Nunca repete** ninguém: guarda a lista de quem já foi convidado.
- 🖥️ **Roda sozinho** em **Mac, Windows e Linux**: o agendador do próprio sistema chama o robô às 8h da manhã (e ao ligar o computador, se às 8h ele estava desligado). Às 11h, 14h, 17h e 20h ele só roda se ainda tiver atraso para compensar. Não precisa deixar nenhuma IA aberta.
- 🩺 **Vigia que se conserta sozinho**: às 9h (e ao ligar o computador) ele confere o relatório do dia. Se quebrou, chama a IA que você tiver (Claude Code, Codex, Gemini CLI ou outra) para arrumar, testa sem mandar convite e só mantém a mudança se funcionar.
- 🐞 **Avisa o autor**: se a primeira execução ou o conserto falharem, abre uma issue aqui só com dados técnicos, para a correção chegar para todo mundo.
- 🔔 **Notificação** no sistema com quantos convites saíram, ou avisando se algo precisa de você.
- 🔐 **Seu login fica só no seu computador.** Você loga uma vez numa janela do navegador; nenhuma senha ou cookie vai para lugar nenhum.

## ⚠️ Antes de usar

Automação vai contra os Termos de Uso do LinkedIn e **pode gerar restrição na sua conta**. Os limites
padrão (15/dia, 100/semana, pausas aleatórias de 25 a 70 s, só 2º grau) diminuem o risco, mas não zeram.
Use por sua conta e risco.

## 📦 Instalação

Precisa de **Python 3.9+** ([baixar](https://www.python.org/downloads/); no Windows marque *Add python.exe to PATH*).
Google Chrome é recomendado (sem ele, o instalador baixa o Chromium). No Linux, precisa de interface gráfica para o login.

### Opção 1: pedindo para a sua IA (instala sozinho)

Funciona com qualquer agente que rode comandos no seu computador: Claude (Code ou desktop), Codex, Gemini CLI, Cursor...

- **Claude**: baixe o zip (**Code → Download ZIP**) e suba em **Customize → Skills**, ou no Claude Code:
  `git clone https://github.com/giovaniocan/linkedin-convites-diarios ~/.claude/skills/linkedin-convites-diarios`
- **Outras IAs**: clone o repositório e abra a IA dentro da pasta (ela lê o `AGENTS.md`/`GEMINI.md`), ou cole o link deste repo e peça.

Depois diga: _"instala os convites do LinkedIn"_. A IA explica o que vai fazer, pede seu ok **uma vez** e faz o resto:
baixa tudo, abre o navegador para você logar no LinkedIn, manda os convites do dia como teste, liga os agendamentos e te mostra o resultado.

### Opção 2: um comando

**Mac e Linux** (Terminal):

```bash
curl -fsSL https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.sh | bash
```

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.ps1 | iex
```

Uma janela do navegador abre no LinkedIn: faça o login (inclusive o código de 2 fatores, se tiver).
O robô percebe sozinho quando você entrou e **já manda os convites do dia como teste** (15 a 20 min,
com pausas). No fim ele mostra o resultado e liga os agendamentos. Se der errado, abre uma issue
aqui com dados técnicos (sem nomes, links ou login).

Opções: `--login` (logar de novo) e `--sem-teste` (não manda convites na hora). No Mac/Linux:
`... | bash -s -- --login`. No Windows: baixe o `instalar.ps1` e rode `.\instalar.ps1 --login`.

### Conserto automático (recomendado)

O vigia usa a primeira destas IAs que achar instalada e logada no computador:

| IA | Instalar | Como o vigia chama |
|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/setup) | `curl -fsSL https://claude.ai/install.sh \| bash` e `claude` para logar | `claude -p`, só podendo editar a pasta do robô e rodar `ferramentas.py` |
| [Codex](https://developers.openai.com/codex/cli) | `npm i -g @openai/codex` e `codex` para logar | `codex exec --sandbox workspace-write` |
| [Gemini CLI](https://geminicli.com) | `npm i -g @google/gemini-cli` e `gemini` para logar | `gemini --approval-mode=yolo -p` |
| Outra | — | o que você puser em `comando_ia` no config |

Instalou a IA depois? Rode o instalador de novo para o vigia achar. Sem nenhuma, o vigia só te avisa por notificação.

## ⚙️ Personalizar

Edite `LinkedInConvites/config.json` na sua pasta de usuário:

| Chave | Padrão | O que é |
|---|---|---|
| `termos` | tech/IT/LATAM recruiter | O que buscar no LinkedIn |
| `convites_por_dia` | `15` | Meta diária |
| `max_num_dia` / `max_por_semana` | `30` / `100` | Tetos de segurança |
| `min_conexoes_em_comum` | `1` | `0` libera qualquer um (inclusive 3º grau) |
| `dias_que_contam` | todos | `[0,1,2,3,4]` = só dias úteis |
| `navegador_visivel` | `false` | `true` mostra a janela enquanto roda |
| `ia` | automático | Fixa a IA do conserto: `"claude"`, `"codex"` ou `"gemini"` |
| `comando_ia` | — | Qualquer outra IA, ex. `"aider --yes --message {prompt}"` |
| `repo_issues` | este repo | Onde abrir issue quando der erro. `""` desliga |
| `seletores` | — | Como achar os botões na página (o vigia ajusta aqui quando o LinkedIn muda) |

## 🧰 Comandos úteis

```bash
# Mac/Linux (no Windows: %USERPROFILE%\LinkedInConvites\.venv\Scripts\python.exe ...)
PY="$HOME/LinkedInConvites/.venv/bin/python"
$PY ~/LinkedInConvites/convites.py --status        # o que já foi feito e o que está pendente
$PY ~/LinkedInConvites/convites.py --diagnostico   # olha a busca sem clicar e salva um relatório
$PY ~/LinkedInConvites/convites.py --teste         # manda 1 convite com a janela visível
$PY ~/LinkedInConvites/vigia.py --forcar           # testa o conserto automático
python3 ~/linkedin-convites-diarios/scripts/instalar.py --desinstalar   # desligar
```

Para atualizar: rode o comando de instalação de novo (config, login e histórico ficam).

## 🛠️ Como funciona por dentro

```
 agendador do sistema                     agendador do sistema
 (8h, 11h, 14h, 17h, 20h e ao entrar)     (9h e ao entrar)
            │                                 │
            ▼                                 ▼
      convites.py  ──► execucoes.jsonl ──►  vigia.py
   (busca, filtra,     (status, enviados,     │  ok? não faz nada
    convida, loga)      pulos, diagnóstico)   │  quebrou? backup → sua IA
                                              │     lê REPARO.md, ajusta config/script,
                                              │     valida sem clicar (ferramentas.py)
                                              ▼
                                     validou → manda os pendentes
                                     não validou → volta o backup, te avisa
                                                   e abre uma issue neste repo
```

| Sistema | Agendador | Notificação |
|---|---|---|
| macOS | launchd (`~/Library/LaunchAgents`) | Central de Notificações |
| Windows | Agendador de Tarefas + pasta Inicializar | balão do Windows |
| Linux | systemd `--user` (ou crontab) | `notify-send` |

| Arquivo | Para quê |
|---|---|
| `SKILL.md` | Instruções para a IA (instalar sozinha, ajustar, consertar) |
| `AGENTS.md` / `GEMINI.md` | Ponteiro para o SKILL.md em outros agentes |
| `instalar.sh` / `instalar.ps1` | Instalador de uma linha (Mac/Linux / Windows) |
| `scripts/instalar.py` | Instala, faz o login, primeiro teste e agendamentos |
| `scripts/convites.py` | O robô (Python + Playwright) |
| `scripts/vigia.py` | Checagem diária e conserto automático |
| `scripts/ferramentas.py` | O que a IA de conserto pode rodar (nada manda convite) |
| `scripts/REPARO.md` | Instruções que a IA de conserto recebe |
| `scripts/reportar.py` | Abre issue aqui quando a 1ª execução ou o conserto falham |
| `scripts/plataforma.py` | Diferenças entre sistemas e IAs |
| `scripts/config.exemplo.json` | Configuração padrão |

## 🤔 Problemas comuns

- **"Nao esta logado"** → rode o instalador com `--login`.
- **Notificação "Nenhum convite enviado"** → o vigia tenta consertar sozinho. Para ver na hora: `--diagnostico`.
- **Poucos convites por dia** → no 2º grau aparecem menos botões "Conectar"; adicione mais `termos` ou aumente `max_paginas_por_termo`.
- **Linux sem systemd nem cron** → instale o cron (`sudo apt install cron`) e rode o instalador de novo.
- **A IA do vigia está deslogada** → abra ela no terminal uma vez e faça login.

## 📄 Licença

[MIT](LICENSE). Projeto independente, sem ligação com o LinkedIn.

<h1 align="center">🤝 LinkedIn Convites Diários</h1>

<p align="center">
  <b>Mande convites de conexão para recrutadores todo santo dia, sem lembrar, sem abrir nada.</b><br>
  Roda sozinho no seu Mac e, se o LinkedIn mudar o site, uma IA conserta o script sozinha.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/macOS-suportado-000000?logo=apple&logoColor=white" alt="macOS">
  <img src="https://img.shields.io/badge/Claude-Skill-D97757" alt="Claude Skill">
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Playwright-automação-2EAD33?logo=playwright&logoColor=white" alt="Playwright">
  <img src="https://img.shields.io/badge/licença-MIT-22C55E" alt="MIT">
</p>

---

## ✨ O que faz

- 🔎 **Busca** no LinkedIn os termos que você escolher (padrão: `tech recruiter`, `IT recruiter`, `LATAM recruiter`).
- 🤝 **Só convida quem tem conexões em comum** com você (2º grau). Quem não tem, ele pula.
- 📅 **15 convites por dia**, todo dia. Ficou dias sem ligar o Mac? Ele compensa, com teto de 30 por dia e 100 por semana.
- 🚫 **Nunca repete** ninguém: guarda a lista de quem já foi convidado.
- 🖥️ **Roda sozinho**: o próprio macOS chama o script ao ligar e às 10h e 17h. Não precisa abrir o Claude nem deixar nada aberto.
- 🩺 **Vigia que se conserta sozinho**: às 18h30 ele confere o relatório do dia. Se quebrou, chama o Claude Code no seu Mac para arrumar, testa sem mandar convite e só mantém a mudança se funcionar.
- 🔔 **Notificação no Mac** com quantos convites saíram, ou avisando se algo precisa de você.
- 🔐 **Seu login fica só no seu Mac.** Você loga uma vez numa janela do Chrome; nenhuma senha ou cookie vai para lugar nenhum.

## ⚠️ Antes de usar

Automação vai contra os Termos de Uso do LinkedIn e **pode gerar restrição na sua conta**. Os limites
padrão (15/dia, 100/semana, pausas aleatórias de 25 a 70 s, só 2º grau) diminuem o risco, mas não zeram.
Use por sua conta e risco.

## 📦 Instalação

Você precisa de um **Mac** com **Python 3** (`python3 --version` no Terminal; se não tiver,
[baixe aqui](https://www.python.org/downloads/macos/)). Google Chrome é recomendado.

### Opção 1: pelo Claude (instala sozinho)

1. Clique em **Code → Download ZIP** nesta página.
2. No Claude, vá em **Customize → Skills → Upload** e suba o zip. (No Claude Code:
   `git clone https://github.com/giovaniocan/linkedin-convites-diarios ~/.claude/skills/linkedin-convites-diarios`)
3. Diga: _"instala os convites do LinkedIn"_.

O Claude explica o que vai fazer, pede seu ok **uma vez** e faz o resto sozinho: baixa tudo, abre o
Chrome para você logar no LinkedIn, manda os convites do dia como teste, liga os agendamentos e
te mostra o resultado. Funciona onde o Claude consegue rodar comandos no seu Mac (Claude Code,
Claude desktop ou conectado ao seu computador).

### Opção 2: um comando no Terminal

```bash
curl -fsSL https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.sh | bash
```

Uma janela do Chrome abre no LinkedIn: faça o login (inclusive o código de 2 fatores, se tiver).
O script percebe sozinho quando você entrou e **já manda os convites do dia como teste** (15 a 20 min,
com pausas). No fim ele mostra o resultado. Se der errado, ele abre automaticamente uma issue neste
repositório com dados técnicos (sem nomes, links ou login) para o problema ser corrigido para todo mundo.

Opções: `... | bash -s -- --login` para logar de novo, `... | bash -s -- --sem-teste` para não mandar convites na hora.

### Conserto automático (recomendado)

O vigia usa o [Claude Code](https://code.claude.com/docs/en/setup). Instale e faça login uma vez:

```bash
curl -fsSL https://claude.ai/install.sh | bash
claude   # faça login e feche
```

Depois rode o comando da Opção 2 de novo para o vigia achar o Claude Code. Sem ele, o vigia só te avisa por notificação.

## ⚙️ Personalizar

Edite `~/LinkedInConvites/config.json` (`open -e ~/LinkedInConvites/config.json`):

| Chave | Padrão | O que é |
|---|---|---|
| `termos` | tech/IT/LATAM recruiter | O que buscar no LinkedIn |
| `convites_por_dia` | `15` | Meta diária |
| `max_num_dia` / `max_por_semana` | `30` / `100` | Tetos de segurança |
| `min_conexoes_em_comum` | `1` | `0` libera qualquer um (inclusive 3º grau) |
| `dias_que_contam` | todos | `[0,1,2,3,4]` = só dias úteis |
| `navegador_visivel` | `false` | `true` mostra a janela enquanto roda |
| `seletores` | — | Como achar os botões na página (o vigia ajusta aqui quando o LinkedIn muda) |
| `comando_ia` | Claude Code | Outra IA para o conserto, ex. `"codex exec {prompt}"` |
| `repo_issues` | este repo | Onde abrir issue quando der erro. `""` desliga |

## 🧰 Comandos úteis

```bash
PY="$HOME/LinkedInConvites/.venv/bin/python $HOME/LinkedInConvites/convites.py"
$PY --status        # o que já foi feito e o que está pendente
$PY --diagnostico   # olha a busca sem clicar em nada e salva um relatório
$PY --teste         # manda 1 convite com a janela visível
$PY --login         # logar de novo
tail -50 ~/LinkedInConvites/convites.log   # histórico dos convites
tail -50 ~/LinkedInConvites/vigia.log      # histórico do vigia
bash ~/LinkedInConvites/vigia.sh --forcar  # testa o conserto automático
```

Para desligar: `bash ~/linkedin-convites-diarios/scripts/desinstalar_mac.sh`. Para atualizar: rode o comando da Opção 2 de novo (config, login e histórico ficam).

## 🛠️ Como funciona por dentro

```
 launchd (ao ligar, 10h, 17h)          launchd (18h30)
            │                                 │
            ▼                                 ▼
      convites.py  ──► execucoes.jsonl ──►  vigia.sh
   (busca, filtra,     (status, enviados,     │  ok? não faz nada
    convida, loga)      pulos, diagnóstico)   │  quebrou? backup → Claude Code
                                              │     lê REPARO.md, ajusta config/script,
                                              │     valida sem clicar (ferramentas.sh)
                                              ▼
                                     validou → manda os pendentes
                                     não validou → volta o backup, te avisa
                                                   e abre uma issue neste repo
```

A IA de conserto só pode ler e editar a pasta `~/LinkedInConvites` e rodar `ferramentas.sh`
(relatório, diagnóstico, validar, backup, restaurar). Nada ali envia convite ou mexe no seu login.

| Arquivo | Para quê |
|---|---|
| `SKILL.md` | Instruções da skill para o Claude (instalar sozinho, ajustar, consertar) |
| `instalar.sh` | Instalador de uma linha (baixa o projeto e roda o do Mac) |
| `scripts/convites.py` | O robô (Python + Playwright) |
| `scripts/instalar_mac.sh` / `desinstalar_mac.sh` | Instala/remove os agendamentos |
| `scripts/vigia.sh` | Checagem diária e conserto automático |
| `scripts/ferramentas.sh` | O que a IA de conserto pode rodar |
| `scripts/REPARO.md` | Instruções que a IA de conserto recebe |
| `scripts/reportar.py` | Abre issue aqui quando a 1ª execução ou o conserto falham |
| `scripts/config.exemplo.json` | Configuração padrão |

## 🤔 Problemas comuns

- **"Nao esta logado"** → `curl -fsSL https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.sh | bash -s -- --login`.
- **Notificação "Nenhum convite enviado"** → o vigia tenta consertar às 18h30. Para ver na hora: `$PY --diagnostico`.
- **Poucos convites por dia** → no 2º grau aparecem menos botões "Conectar"; adicione mais `termos` ou aumente `max_paginas_por_termo`.
- **Windows/Linux** → ainda não tem instalador, mas o `convites.py` roda em qualquer sistema com Python e Playwright.

## 📄 Licença

[MIT](LICENSE). Projeto independente, sem ligação com o LinkedIn.

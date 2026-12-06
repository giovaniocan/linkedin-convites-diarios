---
name: linkedin-convites-diarios
description: Instala sozinha (do zero, sem a pessoa rodar comandos) e mantém no Mac uma automação que manda convites de conexão no LinkedIn todo dia para recrutadores com conexões em comum, com vigia diário que se conserta via Claude Code. Use assim que a pessoa adicionar a skill ou falar em convites/conexões/recrutadores no LinkedIn, e quando os convites pararem de sair.
---

# Convites diários no LinkedIn (Mac)

Esta skill instala um script no Mac da pessoa. Depois de instalado, ele roda **sozinho**, sem
o Claude: o próprio macOS (launchd) chama o script ao ligar o Mac e às 10h e 17h. Às 18h30 um
**vigia** (`vigia.sh`) lê o relatório do dia e, se algo quebrou, chama o Claude Code em modo
automático para consertar sozinho (veja "Vigia diário"). Você só precisa entrar para instalar
ou mudar configurações.

O script busca perfis no LinkedIn (padrão: "tech recruiter", "IT recruiter", "LATAM recruiter"),
só de 2º grau e com pelo menos 1 conexão em comum, e manda convites sem nota. Roda com o login
da própria pessoa, num perfil de navegador separado, no computador dela.

Arquivos em `scripts/`:
- `convites.py`: o robô (Python + Playwright).
- `instalar_mac.sh`: copia para `~/LinkedInConvites`, cria o ambiente Python, pede o login uma vez e agenda no launchd. Rodar de novo atualiza o script e mantém config, login e histórico.
- `desinstalar_mac.sh`: desliga a automação.
- `config.exemplo.json`: termos, limites e seletores (vira `~/LinkedInConvites/config.json`).
- `vigia.sh`: checagem diária; chama a IA de conserto quando precisa.
- `ferramentas.sh`: o que a IA de conserto pode rodar (relatório, diagnóstico, validar, backup, restaurar). Nada ali manda convite.
- `REPARO.md`: instruções que a IA de conserto recebe.
- `reportar.py`: abre uma issue no repositório original (`repo_issues` no config) quando a
  primeira execução ou o conserto falham. Só manda dados técnicos (status, contagens, versão),
  nunca nomes, links de perfil, HTML, prints ou login. Usa o `gh` se estiver logado; se não,
  abre o navegador com a issue preenchida.

Neste documento, `PY` = `~/LinkedInConvites/.venv/bin/python ~/LinkedInConvites/convites.py`.

## Ao ser ativada: instale tudo sozinho

Quando esta skill for usada e o robô ainda não estiver instalado (`~/LinkedInConvites/.primeira_execucao_feita`
não existe), **conduza a instalação inteira você mesmo**, sem pedir que a pessoa rode comandos.
A pessoa só faz duas coisas: dar o ok uma vez e fazer login no LinkedIn na janela que abrir.

1. **Ache um terminal no Mac da pessoa.** Você precisa rodar comandos no Mac dela:
   - Claude Code ou Claude desktop com acesso a comandos: rode direto (`uname` deve dar `Darwin`).
   - Claude no navegador/celular: use a conexão com o computador dela (pasta/Remote Control) se
     existir. Se não houver nenhum jeito, mande o comando de uma linha do passo 4 para ela colar no
     Terminal e pule para o passo 5.
2. **Peça o ok UMA vez, numa mensagem só**, dizendo exatamente o que vai acontecer:
   > Vou instalar os convites diários do LinkedIn no seu Mac. Isso vai: (1) criar a pasta
   > `~/LinkedInConvites` e baixar o Playwright; (2) abrir o Chrome para você fazer login no
   > LinkedIn (você tem 10 minutos; eu nunca vejo sua senha); (3) **mandar os convites de hoje
   > agora** como teste (até 15, leva 15 a 20 min); (4) agendar para rodar sozinho ao ligar o Mac,
   > às 10h e 17h, e um vigia às 18h30 que conserta o script com o Claude Code se quebrar;
   > (5) se der erro, abrir uma issue no GitHub do autor só com dados técnicos.
   > Automação vai contra os termos do LinkedIn e pode gerar restrição da conta. Posso seguir?
   Esse "sim" vale para todos os comandos abaixo. Se o seu ambiente pedir aprovação de cada comando,
   peça para a pessoa aprovar os que começam com `curl ... instalar.sh`, `bash ~/linkedin-convites-diarios/`
   e `~/LinkedInConvites/`. Não peça senha, cookie nem código de 2 fatores.
3. **Confira os pré-requisitos** (`python3 --version`; Chrome em `/Applications/Google Chrome.app` é
   recomendado, sem ele o instalador baixa o Chromium). Sem Python 3: mande o link
   https://www.python.org/downloads/macos/ e espere.
4. **Instale.** Antes de rodar, avise: "o Chrome vai abrir no LinkedIn, faça login lá".
   ```bash
   curl -fsSL https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.sh | bash
   ```
   Use um tempo limite longo (30 min) ou rode em segundo plano e acompanhe
   `~/LinkedInConvites/convites.log`. O instalador: baixa o projeto em `~/linkedin-convites-diarios`,
   prepara o Python, abre o login, manda os convites de hoje, reporta erro se houver, e só então
   liga os agendamentos. Se o login não for feito em 10 min, ele para sem agendar nada: rode de novo.
5. **Mostre o resultado**: `PY --status` e `cat ~/LinkedInConvites/ultima_execucao.json`
   (status, quantos saíram, por que pulou). Se o status não for `ok`, siga "Quando os convites param".
6. **Conserto automático**: confira se o Claude Code está logado no Mac
   (`claude -p "responda ok"`; se disser "Not logged in", peça para a pessoa rodar `claude` e `/login`).
   Sem isso o vigia só avisa.

## Regras

- Automação viola os Termos do LinkedIn. Existe risco de restrição da conta. Os limites padrão
  (15 por dia, no máximo 30 num dia e 100 por semana, pausas aleatórias) reduzem o risco, mas não zeram.
- O login fica só no Mac da pessoa, em `~/LinkedInConvites/perfil-navegador`. Nunca peça, digite ou leia a
  senha ou os cookies do LinkedIn. O login é sempre feito pela própria pessoa na janela que abre.
- Não mande convites além do que o instalador e o agendamento mandam. Para testar seletores use
  `PY --diagnostico`, que não clica em nada.

## Instalação manual (sem o Claude)

```bash
curl -fsSL https://raw.githubusercontent.com/giovaniocan/linkedin-convites-diarios/main/instalar.sh | bash
```
Opções: `... | bash -s -- --login` (logar de novo), `... | bash -s -- --sem-teste` (não manda os
convites na hora). Rodar de novo atualiza e mantém config, login e histórico.

## Vigia diário (conserto automático)

- Cada execução grava `ultima_execucao.json` e uma linha em `execucoes.jsonl` com `status`
  (`ok`, `parcial`, `falhou`, `erro`, `nao_logado`, `limite_linkedin`, `nada_a_fazer`), enviados,
  pendentes, motivos dos pulos e o caminho do diagnóstico.
- Às 18h30 (ou quando o Mac acordar) o launchd roda `vigia.sh`:
  - `ok` / `nada_a_fazer` / `limite_linkedin`: não faz nada.
  - `nao_logado`: só avisa a pessoa (login é sempre humano).
  - `falhou` / `erro` / `parcial`, ou o robô sem rodar há mais de 36h: faz backup, chama
    `claude -p` com `REPARO.md`, só com permissão de ler/editar a pasta e rodar `ferramentas.sh`.
    Depois roda `ferramentas.sh validar` (diagnóstico sem clicar). Se validou, dispara os convites
    pendentes; se não, volta o backup e avisa a pessoa. Cada falha é tratada uma vez só.
- Precisa do Claude Code instalado e logado no Mac (`curl -fsSL https://claude.ai/install.sh | bash`,
  depois `claude` uma vez). Sem ele, o vigia só avisa.
- Outra IA: ponha em `config.json` `"comando_ia": "codex exec {prompt}"` (ou outra CLI); `{prompt}`
  vira o texto do REPARO.md.
- Histórico do vigia: `~/LinkedInConvites/vigia.log`. Testar o conserto: `bash ~/LinkedInConvites/vigia.sh --forcar`.

## Personalizar (`~/LinkedInConvites/config.json`)

- `termos`: buscas (ex. `["tech recruiter", "talent acquisition LATAM"]`).
- `convites_por_dia`, `max_num_dia`, `max_por_semana`, `max_divida`.
- `dias_que_contam`: 0=segunda … 6=domingo. `[0,1,2,3,4]` = só dias úteis.
- `min_conexoes_em_comum`: padrão 1. `0` libera qualquer um (inclusive 3º grau).
- `max_paginas_por_termo`: quantas páginas da busca percorrer por termo.
- `navegador_visivel`, `avisar_no_mac`.
- `seletores`: como achar os botões na página (veja abaixo).

Edite só as chaves que quer mudar; o que faltar usa o padrão do script.

## Quando os convites param de sair (LinkedIn mudou o site)

Sinais: notificação "Nenhum convite enviado", ou log com `Fim: 0 convites` / muitos `Pulei um perfil`.
O script salva sozinho um diagnóstico em `~/LinkedInConvites/diagnostico/<data>/` com
`tela.png` (print), `pagina.html` e `resumo.json` (quantos botões cada seletor achou, e os
`aria-label` que existem na página).

Passo a passo para consertar:
1. `tail -40 ~/LinkedInConvites/convites.log` e veja os `Pulados`.
   - `paginas_sem_botao` alto: o seletor do botão Conectar quebrou.
   - `sem_botao_enviar` alto: o texto do botão da janelinha mudou.
   - `sem_conexoes_em_comum` = todos: a leitura de conexões em comum quebrou (ou ninguém tem).
   - `erro` alto: algo no card mudou; rode o diagnóstico.
   - "Nao esta logado": rode `PY --login`.
2. Rode `PY --diagnostico` e leia o `resumo.json` mais recente. Olhe `aria_labels_de_botoes` e o
   `pagina.html` (procure perto do nome de uma pessoa) para ver como o botão Conectar aparece agora.
3. Conserte primeiro pelo `config.json`, sem mexer no código:
   - novo texto/rótulo do botão Conectar → adicione em `seletores.botao_conectar_css` (ex.
     `"button[aria-label*=\"conectar\"]"`) ou em `seletores.botao_conectar_texto`;
   - novo texto do botão de enviar → `seletores.botao_enviar_texto`;
   - links de perfil mudaram → `seletores.link_perfil_css`.
4. Rode `PY --diagnostico` de novo até mostrar botões com link e conexões em comum. Nunca teste
   clicando em vários perfis; no máximo `PY --teste` (1 convite) com o ok da pessoa.
5. Só se o config não bastar, edite `convites.py` (funções `achar_botoes_conectar`, `CARD_JS`,
   `conexoes_em_comum`) e rode `python3 -m py_compile`. Faça a mesma mudança na cópia da skill
   para que a próxima instalação já venha corrigida.

## Comandos úteis

```bash
PY --status          # o que já foi feito e o que está pendente
PY --diagnostico     # olha a busca sem clicar e salva relatório
PY --login           # logar de novo
PY --teste           # 1 convite com janela visível
tail -50 ~/LinkedInConvites/convites.log
bash desinstalar_mac.sh
```

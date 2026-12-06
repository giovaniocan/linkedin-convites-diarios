---
name: linkedin-convites-diarios
description: Instala, ajusta e conserta no Mac uma automação que manda convites de conexão no LinkedIn todo dia (ex. para tech recruiters com conexões em comum), com um vigia diário que chama o Claude Code para consertar sozinho se quebrar. Use também quando os convites pararem de sair ou o LinkedIn mudar o layout.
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

## Antes de instalar, avise a pessoa (uma vez)

- Automação viola os Termos do LinkedIn. Existe risco de restrição da conta. Os limites padrão
  (15 por dia, no máximo 30 num dia e 100 por semana, pausas aleatórias) reduzem o risco, mas não zeram.
- O login fica só no Mac dela, em `~/LinkedInConvites/perfil-navegador`. Nunca peça, digite ou leia a
  senha ou os cookies do LinkedIn. O login é sempre feito pela própria pessoa na janela que abre.

## Instalação

1. Precisa de Python 3 (`python3 --version`). Se não tiver: https://www.python.org/downloads/macos/
2. Google Chrome é recomendado. Sem ele, o instalador baixa o Chromium.
3. Na pasta `scripts` desta skill: `bash instalar_mac.sh`.
   Se você não tem acesso ao Mac (ex. claude.ai sem Remote Control), entregue os arquivos de
   `scripts/` para a pessoa baixar numa pasta e rodar esse comando no Terminal, dentro dela.
4. Abre uma janela do Chrome no LinkedIn. A pessoa faz login (inclusive 2 fatores) e o script
   detecta sozinho (espera até 10 minutos).
5. **Na primeira instalação o instalador já manda os convites do dia** (teste de verdade, leva
   15 a 20 min por causa das pausas) e mostra o resultado. Se falhar, roda `reportar.py` e abre
   uma issue no repositório original. Só depois ativa os agendamentos. Reinstalar não repete isso
   (marca `~/LinkedInConvites/.primeira_execucao_feita`).
6. Para conferir sem enviar nada a qualquer momento: `PY --diagnostico`.

## Como funciona

- Cada execução soma `convites_por_dia` para cada dia desde a última vez (até `max_divida`) e envia
  o mínimo entre essa dívida, o que falta para `max_num_dia` hoje e para `max_por_semana` em 7 dias.
  Rodar várias vezes no mesmo dia é seguro.
- Quem já foi convidado fica em `estado.json` e nunca é repetido.
- Pula quem tem menos de `min_conexoes_em_comum`, e janelinhas que pedem e-mail ou "como você conhece".
- Aviso de limite semanal do LinkedIn: pausa 7 dias.
- Ao final, notificação no Mac ("N convites enviados" ou "Nenhum convite enviado").
- O log de cada dia termina com `Fim: N convites ... Pulados: {...}` dizendo por que pulou cada um.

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

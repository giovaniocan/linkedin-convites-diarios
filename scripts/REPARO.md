# Tarefa: consertar os convites diários do LinkedIn

(No Windows, use `python` em vez de `python3`.)

Você é chamado automaticamente pelo vigia diário porque a última execução do robô de convites
deu problema. Você está na pasta do robô (`~/LinkedInConvites`, ou `%USERPROFILE%\\LinkedInConvites` no Windows). Trabalhe sozinho, sem perguntar
nada: ninguém está olhando agora.

## Regras (obrigatórias)

- NUNCA mande convites. Não rode `convites.py` sem argumentos nem com `--teste`. Para testar use
  só `python3 ferramentas.py diagnostico` ou `python3 ferramentas.py validar`, que não clicam em nada.
- Nunca mexa em `perfil-navegador/`, `estado.json`, `execucoes.jsonl` nem em cookies/senha.
- Não aumente limites (`convites_por_dia`, `max_*`) nem baixe `min_conexoes_em_comum`.
- Edite só `config.json` e, se precisar, `convites.py`. O vigia já fez backup antes de te chamar.
- Se o problema for login expirado (status `nao_logado`) ou bloqueio do LinkedIn
  (checkpoint, verificação, conta restrita), não tente consertar: escreva isso no relatório final.

## Passo a passo

1. `python3 ferramentas.py relatorio` e leia `ultima_execucao.json`. Veja `status` e `pulados`:
   - `paginas_sem_botao` alto → o seletor do botão Conectar quebrou.
   - `sem_botao_enviar` alto → o texto do botão da janelinha de convite mudou.
   - `sem_conexoes_em_comum` igual a todos → a leitura de "conexões em comum" quebrou.
   - `erro` alto ou status `erro` → leia o `traceback` e o log.
2. `python3 ferramentas.py diagnostico`. Leia o `resumo.json` indicado (campos
   `contagem_por_seletor_css`, `contagem_por_texto`, `aria_labels_de_botoes`, `links_de_perfil`)
   e procure no `pagina.html` perto do nome de uma pessoa como o botão Conectar e o link do
   perfil aparecem agora. Se der, veja o `tela.png`.
3. Conserte primeiro pelo `config.json` → `seletores`:
   - `botao_conectar_css`: lista de seletores CSS do botão Conectar (adicione o novo no INÍCIO).
   - `botao_conectar_texto`: textos visíveis do botão.
   - `botao_enviar_texto`: textos do botão que envia o convite sem nota.
   - `link_perfil_css`: seletor do link do perfil dentro do card.
4. Se só o config não resolver, edite `convites.py` (funções `achar_botoes_conectar`, `CARD_JS`,
   `conexoes_em_comum`, `enviar_convites`). Mudança mínima.
5. `python3 ferramentas.py validar`. Repita os passos 2 a 5 até aparecer `VALIDO` (no máximo 5 tentativas).
6. Se não conseguir, rode `python3 ferramentas.py restaurar`.

## Relatório final

Termine com UMA linha começando com `RESULTADO:` seguida de um destes:
`CONSERTADO - <o que mudou>`, `NAO_PRECISA - <por quê>`, `PRECISA_HUMANO - <o que a pessoa deve fazer>`,
`FALHOU - <o que tentou>`.

---
codigo:
  - .claude/hooks/proteger-trabalho.mjs
---
# proteger-trabalho
![Fluxo do proteger-trabalho](proteger-trabalho.svg)

## O que faz
Recusa comandos que apagam trabalho sem commit e, antes de cada agente, guarda tudo o que não tem commit num patch para poder recuperar.

## Fluxo
1. O Claude Code chama o hook (PreToolUse) antes de cada comando de terminal e de cada chamada de agente, passando o texto do pedido.
2. O hook lê o texto inteiro e confere a lista `PERIGOS` (comandos do git que descartam trabalho, apagadores de pasta, deploy e destroy do CDK; a lista completa está em `.claude/rules/comandos.md`). Nada é executado nem interpretado.
3. Se algum perigo está escrito, em qualquer lugar do texto, o hook recusa e explica o motivo; nada é gravado.
4. Se for chamada de agente, o hook grava o que não tem commit em `.git/trabalho-sem-commit/` (`ultimo.patch` é o que o revisor lê). Se não consegue gravar, o agente não é chamado.
5. Sem perigo e com o patch guardado, o hook libera o comando ou o agente.

## Onde se integra
- Quem chama: o Claude Code, pelo `.claude/settings.json`. Os hooks novos só valem numa sessão nova.
- O que chama: o `git` local, para gerar o patch. Nenhum serviço da AWS ou de fora.
- Vizinho: [revisao-obrigatoria](revisao-obrigatoria.md), que roda no fim da resposta. Visão geral: [arquitetura](arquitetura.md).

## Segurança
- Cumpre GATE-01 (recusa pelo texto) e GATE-02 (trabalho guardado) de `docs/seguranca.md`.
- Falha fechada: se algo der errado ao guardar o patch, o agente não roda.
- Limite aceito (ADR-020): comando disfarçado de propósito passa; por isso o patch guardado é a garantia de verdade.

## Se falhar
- Recusou à toa: é de propósito (recusar é barato); reescreva o pedido ou peça ao usuário rodar com `! <comando>`.
- Rodar duas vezes ou ao mesmo tempo: cada patch é regravado, sem efeito além disso.
- Como perceber: a mensagem de recusa aparece na hora; `.git/trabalho-sem-commit/` mostra o último patch.

---
codigo:
  - .claude/hooks/fim-de-resposta.mjs
  - .claude/hooks/foto-criticos.mjs
---
# revisao-obrigatoria
![Fluxo da revisão obrigatória](revisao-obrigatoria.svg)

## O que faz
Exige a revisão de segurança sempre que um arquivo crítico mudou, conferindo o resultado (hash dos arquivos) e não o que foi digitado. A lista do que é crítico está em `criticos.json`.

## Fluxo
1. Na primeira mensagem da sessão (UserPromptSubmit), o `foto-criticos.mjs` tira o hash SHA-256 de cada arquivo crítico e grava a base em `.git/raio-x-fotos/<sessão>.json`.
2. No começo de cada revisão (PreToolUse do agente `seguranca` ou da skill `security-audit`), tira outra foto, guardada pelo id da chamada.
3. No fim de cada resposta (Stop), o `fim-de-resposta.mjs` lê a foto atual e compara com a base, pela diferença de hashes.
4. Se algo crítico mudou e não houve revisão depois da mudança, o hook devolve a resposta pedindo o agente `seguranca` ou a `security-audit`, uma vez por resposta (para não virar laço).
5. Se a revisão deu certo, a base anda para a foto do começo dela. A mensagem nova nunca troca a base.

## Onde se integra
- Quem chama: o Claude Code, pelo `.claude/settings.json`. Os hooks novos só valem numa sessão nova.
- O que lê: `criticos.json` e os arquivos do projeto no disco; grava só em `.git/raio-x-fotos/`. Nenhum serviço de fora.
- Crítico é só o que encosta no mundo de fora ou na AWS, mais `settings*.json`, `.gitignore`, `.gitattributes`, `.git/config`, `.git/hooks/` e `tools/githooks/` (ADR-020).
- Vizinho: [proteger-trabalho](proteger-trabalho.md). Visão geral: [arquitetura](arquitetura.md).

## Segurança
- Cumpre REV-01 de `docs/seguranca.md`.
- Falha fechada: arquivo ilegível aparece como mudança; estado apagado, corrompido ou fora do formato, e qualquer erro do hook, pedem a revisão.
- A gravação da base (`gravarEstado`, no `foto-criticos.mjs`) usa um arquivo temporário de nome imprevisível (`crypto.randomUUID`), criado com a flag `wx` (recusa se já existir, então ninguém o planta antes) e `mode 0o600` (só o dono lê e escreve), e depois renomeado para o nome final. Fecha o alerta `js/insecure-temporary-file` do CodeQL e impede que outro processo troque o conteúdo no meio.
- Limite aceito (ADR-020): a revisão é reconhecida pelo nome do agente ou da skill.

## Se falhar
- Erro do hook: pede a revisão (nunca deixa passar em silêncio), uma vez por resposta.
- Rodar duas vezes: a comparação é a mesma e a base só anda com revisão feita.
- Sessões diferentes têm arquivos de estado diferentes.
- Como perceber: a resposta volta com a marca `[revisao-obrigatoria]`.

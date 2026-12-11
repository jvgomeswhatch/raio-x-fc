# Fluxo de trabalho (obrigatório em toda tarefa)

Vale para toda tarefa, de qualquer tamanho. "Pode ir" sobre uma ideia não é OK de plano: sem plano detalhado mostrado, o primeiro passo é o plano.

## 1. Plano, e para ali

Em poucas linhas: o que muda, **cada arquivo** pelo caminho, os riscos, como vai ser testado (incluindo os IDs de `docs/seguranca.md` que a tarefa toca) e como saber que ficou pronto. **O plano diz o custo:** tempo, quantos agentes, dinheiro na AWS e o que fica mais lento no dia a dia. Decisões em aberto vão numeradas, cada uma com a recomendação. A ordem é a de `docs/roadmap.md`.

- Antes do OK, só leitura. Nada é mudado nem instalado.
- Pesquisa fora do projeto (documentação, PyPI, npm, internet) só depois de dizer o que falta saber. O que não foi pesquisado entra como "falta confirmar".
- **O OK é explícito** e vale só para o plano mostrado. Pergunta, crítica ou silêncio não é OK. Mudou o plano, pede de novo.
- Skill pronta pode ser usada, mas o plano diz qual.

## 2. Execução

- Branch `<tipo>/<assunto>`, nunca a `main` (enquanto o repositório não tiver commit, trabalha-se direto na pasta).
- Seguindo as outras regras de `.claude/rules/`. Interface: `design.md`.

## 3. Testes + segurança

1. `.venv\Scripts\python -m tools.check` verde: ruff, testes com coverage ≥ 90%, testes dos hooks, as três travas e o gitleaks.
2. Teste novo roda 5 vezes seguidas: se falhar uma, é instável e se corrige agora.
3. **Sabotagem em toda proteção** que a tarefa criou ou mexeu: tire a proteção, rode só o teste dela, confira que falha **pelo motivo certo**, e devolva editando de volta. Passou com a proteção tirada: o teste é fraco, refaça. Anote cada sabotagem (proteção, teste, mensagem da falha).
4. Agente `seguranca`, **só** se a mudança tocou algo de `.claude/hooks/criticos.json` (API, interface, PDF de fora, infra e IAM, CI, segredos, dependências, custo, settings do Claude, `.gitignore`, config e hooks do git). Ataca só o diff, com até 15 voltas. Recebe o plano, a lista de arquivos, o resultado do item 1 e a lista de sabotagens. Travas, hooks e documentos não chamam o agente: teste, sabotagem e revisor cobrem (ADR-020).
5. Agente `carga`, se mudou algo do servidor MCP (`mcp/`) ou dos limites.
6. Agente `visual`, se mudou algo em `interface/`. Toda mudança visual é testada com Playwright.

## 4. Revisor

Agente `revisor`, **sempre**: confere a tarefa inteira contra o plano e as regras.

Agentes rodam um de cada vez, direto na pasta, sem cópia (`isolation: worktree`) e sem instalar nada; ninguém edita a pasta enquanto um agente trabalha. Achado confirmado é corrigido **uma vez**, o item 1 roda de novo, e o mesmo agente confere **só a correção**. Reprovou de novo: parar e chamar o usuário.

## 5. Documentação

Agente `documentador`, **sempre**, depois das correções: `.md` + `.svg` de cada peça mexida, o mapa `docs/README.md`, o ADR se houve decisão, e o `docs/roadmap.md`. A trava `tools/travas/docs.py` precisa passar.

## 6. Aviso ao usuário, antes do commit

Em poucas linhas: o que foi feito, arquivo por arquivo; os números (testes, coverage, carga); o que cada agente achou e como foi corrigido; as sabotagens feitas; a documentação criada ou atualizada; o que não foi conferido. **Nenhum commit até o usuário liberar.**

## 7. Commit, PR e merge

Só com o OK do usuário. Mensagem de commit e texto de PR por arquivo (`git commit -F`, `gh pr create --body-file`). A descrição do PR responde às perguntas de `entrega.md`. **O merge é só do usuário.**

## Sem débito

Nada fica para depois: nenhum `TODO`, teste pulado, alerta ignorado ou "corrijo no próximo PR". Problema pequeno achado fora da tarefa: corrige no mesmo trabalho. Grande: para e mostra ao usuário. Exceção só com OK do usuário, registrada num ADR com o motivo e quando sai.

## Onde fica o registro

| O quê | Onde |
|---|---|
| O que vem a seguir e o que está pronto | `docs/roadmap.md` |
| Cada escolha de arquitetura, ferramenta ou versão | `<módulo>/docs/adr/` (do sistema inteiro: `docs/adr/`) |
| Cada ataque, o controle e o teste que garante | `docs/seguranca.md` |
| Resultado de cada teste de carga, como saiu | `docs/carga.md` |
| Como cada peça funciona por dentro | `<módulo>/docs/<peça>.md` e `.svg` |
| Onde achar cada documento | `docs/README.md` |

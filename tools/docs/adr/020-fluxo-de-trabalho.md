# ADR-020: Fluxo de trabalho com travas automáticas

**Data:** 10/12/2026 · **Status:** aceita

## Contexto

O projeto vai ser público e é feito por uma pessoa com o Claude Code. Sem regra, a documentação envelhece, o teste fica para depois e a revisão de segurança "não acha nada". O usuário já usa e aprova o workflow do Casa Martelo.

## Opções

1. Só regras escritas, confiando que o Claude e os agentes sigam.
2. O workflow do Casa Martelo copiado como está (TypeScript, Supabase, Playwright em tudo).
3. O workflow do Casa Martelo adaptado, com as garantias em travas que rodam sozinhas.

## Escolha

A opção 3:

- **Fluxo obrigatório** em toda tarefa: plano → OK → execução → testes + segurança → revisor → documentação → aviso antes do commit (`.claude/rules/fluxo.md`).
- **5 agentes do projeto**, um por arquivo: `seguranca`, `revisor`, `visual`, `documentador`, `carga`.
- **Três travas** em `tools/travas/`, no pre-commit e no CI: documentação (todo código tem `.md` + `.svg`), segurança (todo controle da fase tem teste; Actions por SHA; nenhum ARN com conta) e carga (toda ferramenta MCP tem cenário k6).
- **Coverage ≥ 90%** em tudo, inclusive nas travas e nos hooks.
- **Hooks reaproveitados do Casa Martelo**: o gate de comandos destrutivos (agora funcionando também sem nenhum commit) e a revisão de segurança obrigatória no fim da resposta.
- Testes em `pytest` e `node:test` (sem Playwright fora da interface); k6 para carga.

## Consequências

- Todo commit leva alguns segundos a mais (`python -m tools.check --staged`).
- A garantia não depende de alguém lembrar: falta de documentação, de teste de segurança ou de cenário de carga reprova o commit.
- O `ruff` ignora a regra `S603` só em `tools/` (ela aponta toda chamada de `subprocess`, mesmo com lista fixa e sem shell); o motivo está no `pyproject.toml`.
- ~~Os requisitos ainda não têm hash~~: resolvido em 11/12/2026 (CI-03, ADR-022).

## Limites aceitos (com o OK do usuário em 10/12/2026)

- **O gate só lê o texto do comando, e não vai virar caça a padrões.** Sempre existe outro jeito de escrever o mesmo comando (abreviação, variável, script). Ele é uma primeira barreira contra acidente. Quem garante: a regra de `.claude/rules/comandos.md` ("vale pelo efeito, não pelo texto"), o patch guardado antes de cada agente (GATE-02) e a foto dos arquivos críticos (REV-01). Decisão do usuário em 10/12/2026: parar de adivinhar comando e descrever a proibição nas regras.
- **O fim-de-resposta confia no nome da revisão.** Carregar a skill `security-audit` ou chamar o agente `seguranca` conta como revisão feita, sem conferir o que foi revisado.

## Proteção pelo desenho (10/12/2026)

A revisão de segurança reprovou duas vezes porque as correções eram listas de "jeitos proibidos de escrever", e cada rodada achava outro. Trocou-se por proteções que conferem o resultado:

- **gitleaks do commit e do histórico sem exceção nenhuma** (`tools/gitleaks.toml`, com teste que confere). O gitleaks tem três jeitos de abrir exceção: allowlist na configuração, o arquivo `.gitleaksignore` e o comentário na linha. Os três estão fechados. E o gitleaks não lê binário: só entra no git binário de imagem ou fonte, de uma lista fechada. As pastas geradas ficam de fora só da varredura da pasta de trabalho (`tools/gitleaks-pasta.toml`).
- **Nenhum arquivo que o `.gitignore` tira pode estar no git** (SEC-03): o próprio git lista os arquivos forçados, e a trava reprova. Fecha também `node_modules`, que o gitleaks ignora por padrão sem como desligar. Só vale o `.gitignore` da raiz (um numa pasta poderia liberar o que a raiz tira) e todo `.gitignore` é crítico. No CI, o `.gitignore` da base decide, num repositório vazio, o que não pode estar no git nem ter passado por um commit do push: conferido pelo efeito, pega qualquer afrouxamento. O CI também reprova commit do push com o comentário de exceção do gitleaks. Consequência: versionar algo que antes era ignorado reprova no CI; só com o OK do usuário.
- **Foto dos arquivos críticos** (`foto-criticos.mjs`): hash na primeira mensagem da sessão e no começo de cada revisão; o fim-de-resposta compara. Qualquer mudança, por qualquer caminho (inclusive um agente em segundo plano ou um caminho curto 8.3 do Windows), pede revisão. A base só anda quando uma revisão dá certo; a falta dela, um estado fora do formato ou qualquer erro do hook pedem revisão (falha fechada). Consequência: mudar um arquivo crítico fora do Claude (no editor, ou trocando de branch) também pede revisão na resposta seguinte.

## Revisão de segurança do tamanho da mudança (11/12/2026)

Com `tools/`, `.claude/hooks/` e os documentos de segurança na lista de críticos, mudar uma linha da trava chamava o agente `seguranca` inteiro (até 60 voltas e a skill `security-audit`, mais de 100 mil tokens por rodada). Escolha, com o OK do usuário:

- **Crítico é só o que encosta no mundo de fora ou na conta da AWS:** `mcp/`, `interface/`, `extrator/`, `observabilidade/`, `infra/` e IAM, `.github/`, segredos, dependências, custo e regras de negócio. E os poucos arquivos que desligam proteção: `.claude/settings*.json`, `.gitignore`, `.git/config`, `.git/hooks/` e o pre-commit de verdade (`tools/githooks/`, ligado pelo `core.hooksPath`).
- **Travas, hooks e documentos saem da lista.** Ficam com teste (coverage ≥ 90%), sabotagem de cada proteção e o revisor, que roda sempre.
- **O agente `seguranca` ataca só o diff**, com até 15 voltas; a `security-audit` só no fechamento de fase.

Consequência: uma trava ou um hook enfraquecido não pede mais o agente `seguranca`; quem segura é o teste da proteção (que a sabotagem prova) e o revisor. O que desliga os hooks de vez (`settings*.json`, config e hooks do git) continua crítico.

## Limite aceito: a foto dos arquivos críticos (11/12/2026)

A foto (`.git/raio-x-fotos/`) fica dentro da pasta de trabalho, e a própria sessão do Claude pode editá-la. Ela pega descuido (mudar um arquivo crítico e esquecer a revisão), não ataque. Quem garante de verdade é o CI, que não depende da sessão, e o merge, que é só do usuário. Também passou a ser crítico o `.gitattributes`, porque um atributo `diff` esconderia texto do gitleaks (SEC-01).

## Estrutura (10/12/2026)

O projeto é um monolito modular com uma pasta por parte (`mcp/`, `interface/`, `observabilidade/`, `extrator/`, `diagnostico/`, `infra/`, `tools/`), cada uma com `README.md`, a arquitetura e os seus ADRs em `docs/`. Na raiz fica só o que uma ferramenta exige lá. Este ADR fica em `tools/docs/adr/` porque decide o workflow, que vive em `tools/` e `.claude/`.

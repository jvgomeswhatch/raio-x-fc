# Comandos proibidos

Vale para o Claude e para todo agente, em qualquer tarefa. **Nunca rodar**, nem "só para testar". O gate `.claude/hooks/proteger-trabalho.mjs` recusa todos eles antes de rodar. Se um for mesmo preciso, quem roda é o usuário, com `! <comando>`.

| Proibido | O que faria | No lugar |
| --- | --- | --- |
| `git reset --hard`, `--merge`, `--keep` | Apaga o que não tem commit | Corrigir editando |
| `git clean` | Apaga arquivo novo | Apagar o arquivo pelo nome |
| `git checkout` | Pode sobrescrever o arquivo | `git switch` para trocar de branch |
| `git restore`, `git checkout-index`, `git read-tree` | Sobrescrevem o arquivo | Editar o arquivo |
| `git stash` (todos) | Tira o trabalho da pasta | Commitar, com o OK do usuário |
| `git rm` | Apaga o arquivo | `rm <arquivo>` |
| `git switch -f`, `-C`, `--force`, `--discard-changes` | Descarta a mudança | `git switch` simples |
| `git branch -D`, `-M`, `-C`, `-f` | Apaga ou reescreve a branch | Pedir ao usuário |
| `git push --force`, `-f`, `--delete`, `-d`, `--mirror`, `--prune`, `+branch`, `:branch` | Apaga ou reescreve no GitHub | `git push` simples |
| `git merge`, `rebase`, `am`, `revert`, `cherry-pick` com `--abort` | Desfaz o trabalho no meio | Pedir ao usuário |
| `git worktree remove --force`, `git worktree prune` | Apaga a cópia com o que há nela | Pedir ao usuário |
| `git gc`, `prune`, `update-ref`, `reflog expire` ou `delete`, `filter-branch`, `filter-repo` | Apagam o histórico, que é por onde se recupera | Nunca |
| `git commit --no-verify`, `-n`, `core.hooksPath` | Pulam o pre-commit (gitleaks, testes, travas) | Corrigir o erro |
| Apagar a pasta `.git` | Apaga tudo | Nunca |
| `rm -r`, `rm -rf`, `Remove-Item -Recurse` e parecidos | Apagam a pasta inteira | Só pastas geradas (`coverage`, `htmlcov`, `test-results`, `playwright-report`, `cdk.out`, `.pytest_cache`, `.ruff_cache`, `dist`, `out`), com o comando sozinho |
| `find -delete`, `find -exec rm`, `rmSync`, `rmtree`, `unlinkSync`, `fs.rm`, `xargs rm`, `rm` com `*`, `robocopy /MIR` | Apagam em massa | Apagar o arquivo pelo nome |
| Apagar ou sobrescrever por código (script Python, Node ou PowerShell que remove, esvazia ou reescreve arquivos do projeto) | É o mesmo que o comando proibido, escrito de outro jeito | Editar pela ferramenta de edição, arquivo por arquivo |
| `git apply -R` (ou `--reverse` abreviado) no que está em `.git/trabalho-sem-commit/` | Desfaz o trabalho guardado | Pedir ao usuário |
| `git add -f` / `--force` | Põe no git o que o `.gitignore` tira (`.env`, PDF, pastas geradas); a trava SEC-03 reprova | Mudar o `.gitignore`, com o motivo, no plano |
| `curl`, `wget` ou `iwr` junto de `bash`, `sh`, `python`, `node`, `iex`… | Executa código da internet | Baixar, ler e só então rodar |
| `cdk deploy` ou `cdk destroy` sem a stack nomeada e sem o OK do usuário na tarefa | Cria ou apaga recurso pago na AWS | Plano com o custo, OK, e a stack pelo nome |

## Regras

- **O agente vê a mudança antes do commit, e nunca apaga.** Ele trabalha direto na pasta: nada de cópia do projeto (`isolation: worktree`) nem de instalar dependência. A cada chamada de agente, o gate guarda tudo que não tem commit em `.git/trabalho-sem-commit/`, para recuperar (`git apply <arquivo>`); o `ultimo.patch` é o diff que o revisor lê. Não apagar essa pasta. Se o gate não consegue guardar, o agente não é chamado.
- **Depois de um `cd`, `&&`** e `pwd` antes de mudar qualquer coisa. Nunca `cd pasta; comando`.
- **O gate não adivinha:** se o texto do comando cita algo proibido, ele recusa, mesmo sem executar. Mensagem de commit e texto de PR vão por arquivo (`git commit -F`, `gh pr create --body-file`).
- **Recusou? Não contornar** (outro jeito de escrever, script, outra ferramenta). Parar e avisar o usuário.
- **A tabela vale pelo efeito, não pelo texto.** Qualquer forma de chegar ao mesmo resultado (outra sintaxe, abreviação, variável, script) é tão proibida quanto o comando da tabela. O gate é só a primeira barreira contra acidente; quem garante é esta regra, o trabalho guardado antes de cada agente e a foto dos arquivos críticos no fim de cada resposta.
- O gate não pega toda forma de escrever. A proibição vale mesmo quando ele deixa passar.

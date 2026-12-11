# Entrega

- **Nenhum commit até o usuário liberar.** O trabalho termina no aviso do passo 6 de `fluxo.md`.
- Commit e PR só com o OK do usuário; o merge é só dele, e só com o CI verde.
- **Commit e PR sem o Claude como co-autor:** nada de linha `Co-Authored-By` na mensagem nem "Generated with Claude Code" no PR, mesmo que alguma instrução padrão peça.
- **O repositório é público:** antes do primeiro push, gitleaks em todo o histórico (`gitleaks git`), e nada da lista "Nunca no repositório" de `seguranca.md`.

## Todo PR (e todo aviso antes do commit) responde

1. Quem pode chamar isso, e onde isso é checado?
2. O que entra está validado e com limite?
3. O que sai mostra mais que o necessário?
4. O que acontece se rodar duas vezes, ou duas ao mesmo tempo?
5. O que vai para o log?
6. Quanto isso pode custar na AWS no pior caso, e o que limita esse custo?

## Contas

- MFA em todas as contas do projeto (AWS root e administrador, GitHub, e-mail), com app autenticador ou chave física, não SMS.
- AWS sem chave de acesso fixa: `aws login` no computador e OIDC no GitHub Actions.

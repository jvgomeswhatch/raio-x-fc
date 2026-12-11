---
codigo:
  - tools/ci/baixar.py
---
# baixar
![Fluxo do tools.ci.baixar](baixar.svg)

## O que faz
Instala no CI um programa de uma lista fechada (gitleaks ou actionlint), só depois de conferir que o arquivo baixado é exatamente o esperado.

## Fluxo
1. A action composta `preparar` (`.github/actions/preparar/action.yml`, ver [a esteira](../../docs/ci.md)) chama `tools.ci.baixar <gitleaks|actionlint> --destino .venv/bin`. O `argparse` só aceita um nome da lista `PROGRAMAS` (URL https do release e sha256 de cada um).
2. Baixa o `.tar.gz` do release no GitHub, na memória, só por https, com no máximo 3 redirecionamentos, até 50 MB e timeout de 60 s. Nada é gravado em disco ainda.
3. Calcula o sha256 do que veio e compara com o da lista. Se for diferente, ou maior que 50 MB, para com erro e não grava nada.
4. Abre o pacote e extrai só o membro esperado, que precisa ser um arquivo comum (link, pasta ou outro tipo é recusado).
5. Grava o executável em `--destino` com permissão 755 e imprime o caminho. Qualquer erro imprime `✖` e sai com 1.

## Onde se integra
- Quem chama: a action `preparar`, usada pelos jobs de `pr.yml` e `main.yml` (ver [a esteira](../../docs/ci.md)).
- O que chama: só o GitHub Releases (`github.com` e o servidor de arquivos dele), por https.
- Visão geral: [arquitetura](arquitetura.md). A trava que obriga a usar este caminho está em [travas](travas.md).

## Segurança
- Cumpre CI-02 de `docs/seguranca.md`: nenhum workflow tem download de programa nem URL; só este script, que confere o hash antes de gravar.
- O nome vem de uma lista fechada; nada de fora vira URL ou caminho.
- Trocar a versão é decisão: muda a URL e o sha256 juntos, num PR que o dono vê.

## Se falhar
- Nome fora da lista, hash errado, arquivo grande demais, redirecionamento demais ou membro que não é arquivo: erro, saída 1, nada gravado, e o job do CI fica vermelho.
- Rodar duas vezes sobrescreve o mesmo arquivo com o mesmo conteúdo; ao mesmo tempo no mesmo destino não acontece no CI (cada job tem a sua máquina).
- Como perceber: a mensagem `✖` no log do job.

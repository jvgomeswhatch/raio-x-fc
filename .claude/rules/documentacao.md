# Documentação (obrigatória, sem exceção)

**Toda parte da aplicação tem um `.md` e um `.svg`** que explicam o que ela faz, o fluxo, onde se integra e como se protege. Código sem documentação e SVG não passa: a trava `tools/travas/docs.py` barra o pre-commit e o CI.

## A peça

A unidade é a **peça**: uma ferramenta MCP, uma Lambda, uma stack do CDK, uma página da interface, um grupo de funções do diagnóstico (KPIs, juros, SSF, causas), uma trava ou um hook. Cada peça tem, na pasta `docs/` do seu módulo:

- `<peça>.md`, com cabeçalho que lista o código que ela cobre:

  ```markdown
  ---
  codigo:
    - mcp/ferramentas/raio_x.py
  ---
  # raio_x
  ![Fluxo do raio_x](raio-x.svg)
  ```

  e estas cinco seções, com estes títulos exatos:
  1. `## O que faz`: em uma frase, para quem nunca viu o código.
  2. `## Fluxo`: passos numerados (`1.`, `2.`…), na ordem em que acontecem. Em cada passo: quem chama, o que entra e onde é validado, o que é lido ou gravado, o que volta.
  3. `## Onde se integra`: quem chama esta peça e o que ela chama (outras peças, serviços da AWS, APIs de fora), com link para o `.md` de cada uma.
  4. `## Segurança`: validação, permissão, limites e os IDs de `docs/seguranca.md` que ela cumpre.
  5. `## Se falhar`: o que acontece se falhar, se rodar duas vezes ou ao mesmo tempo, e como perceber.

- `<peça>.svg`, **escrito à mão** como texto SVG (nunca exportado como imagem): cada passo do fluxo é um `<g id="passo-N">` com o número visível, as setas na ordem e os mesmos números do `.md`. Fundo próprio, `<title>` com o nome da peça, contraste legível em tema claro e escuro.

## A trava confere

1. Todo arquivo de código (`.py`, `.js`, `.mjs` não vazio, fora de testes) aparece no `codigo:` de exatamente uma peça.
2. Toda peça tem o `.md` e o `.svg` que ele mostra.
3. O SVG é XML válido, e os passos do SVG são exatamente os passos do `## Fluxo`.
4. As cinco seções existem e todo link relativo aponta para um arquivo que existe.
5. **O código de uma peça mudou e o `.md` ou o `.svg` dela não mudou junto: reprova.**

## Visões gerais

- `<módulo>/docs/arquitetura.md` + `.svg`: o módulo inteiro, peça por peça, com link para cada uma.
- `docs/arquitetura.md` + `.svg`: o sistema inteiro (seção 14 do `docs/projeto.md`), sempre igual ao que existe de verdade.
- `docs/README.md`: o mapa de todo documento. Documento novo ganha uma linha.

## Registro

- `<módulo>/docs/adr/NNN-assunto.md`: toda decisão de arquitetura, ferramenta, serviço ou versão (contexto, opções, escolha, consequências), na pasta da parte que ela decide. Decisão que vale para o sistema inteiro fica em `docs/adr/`. A numeração é uma só no projeto inteiro. Decisão trocada não se apaga: ganha um ADR novo que diz o que mudou.
- `docs/roadmap.md`: o que ficou pronto é marcado no mesmo trabalho.

Em pt-BR simples. Explica o porquê, não só o quê. Não documentar cada linha nem gerar documentação automática: a unidade é a peça.

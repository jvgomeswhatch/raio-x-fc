# Design

Vale para toda tarefa que cria ou muda algo em `interface/`: página, componente, estilo, gráfico ou ícone.

## As skills

- **taste-skill** (`taste-skill:design-taste-frontend`) compõe e constrói.
- **impeccable** (`impeccable:impeccable`) critica e lapida o que foi construído (`critique`, depois `polish`, `audit`, `harden` conforme a crítica).
- **dataviz** nos gráficos (cores, eixos, legendas, semáforo).
- As skills são chamadas pela ferramenta Skill. Ler o arquivo da skill e desenhar por conta própria não conta.
- Quando a skill sugerir algo que bate com as regras abaixo, valem as regras.

## O que esta interface é

Um produto de dados, para ler e comparar números, não uma landing page. Precisão e contenção valem mais que efeito: nada de shader, cena 3D, vídeo ou animação que atrase a leitura de um número. HTML, CSS e JavaScript estáticos, servidos pelo CloudFront. A interface **nunca** chama IA nem API: lê os JSON de `publico/`.

## Regras que não se quebram

- **Todo número mostra a fonte** (documento e página) a um clique ou toque.
- **O aviso da seção 8 do `docs/projeto.md` aparece em toda tela**, legível.
- **Semáforo com texto** (`ok`, `atenção`, `risco`), nunca só cor.
- **Dado ausente aparece como ausente** (`não publicado`, `publicado com atraso`, `não calculável`), nunca como zero ou traço.
- **Linguagem neutra:** "caminhos usados no mercado", nunca "o clube deve". Nada de opinião sobre dirigentes.
- **Escudos e fotos dos clubes e dos times podem ser usados** (decisão do usuário, ADR-023), sempre com `alt`. Toda imagem entra pela verificação de imagens da F7, que refaz o arquivo só com os pixels: nada escondido em metadado nem depois do fim.
- Projeção de juros aparece como cenário, com os limites da seção 10.3 visíveis.
- Pedido de correção: link de e-mail, sem formulário.
- O simulador usa `interface/js/formulas.js`; nada de fórmula dentro de componente.
- Contraste adequado, foco visível, navegação completa por teclado, área de toque de 44 a 48 px.

## Antes do aviso ao usuário

O agente `visual` confere com Playwright (prints em 360, 390 e 1280 px). Os prints vão no aviso de antes do commit; o usuário aprova.

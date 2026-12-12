# ADR-023: Imagens dos clubes e a entrada de arquivos binários

**Data:** 11/12/2026 · **Status:** aceita

## Contexto

A regra de design dizia: sem escudos, logotipos nem fotos de clubes, atletas ou dirigentes (marca registrada, direito de imagem, LGPD). O usuário decidiu tirar essa restrição de propósito: o projeto é de portfólio, sem venda.

Ao mesmo tempo, o repositório é público e o gitleaks só lê texto. Uma imagem é um binário: pode carregar um segredo escondido no metadado ou depois do fim do arquivo, onde nenhum leitor de texto olha. Até aqui a trava de segurança tinha uma lista fechada de binários permitidos (imagem e fonte).

## Opções

1. Manter a proibição e mostrar só o nome dos clubes.
2. Liberar as imagens e deixar o binário entrar como qualquer arquivo.
3. Liberar as imagens, mas sem nenhum binário no repositório até existir uma verificação que refaz cada arquivo só com os pixels.

## Escolha

A opção 3:

- **(a) Liberado, por decisão do usuário:** escudos e fotos dos clubes e dos times, inclusive de atletas e dirigentes. A restrição foi tirada de propósito. Toda imagem leva `alt`. A linguagem neutra e a ausência de opinião sobre dirigentes continuam valendo, porque são outra regra.
- **(b) Nenhum binário até a verificação de imagens da F7:** a lista `BINARIOS_PERMITIDOS` da trava de segurança saiu. Todo arquivo versionável com byte nulo reprova (SEC-01), sem exceção.
- **(c) Como a imagem passa a entrar:** só pela verificação de imagens da F7 (`docs/roadmap.md`), que lê a imagem, descarta tudo menos os pixels e grava um arquivo novo: nada em metadado, nada depois do fim. Só esse arquivo refeito entra no repositório.

## Consequências

- O site pode mostrar escudos e fotos a partir da F7. Até lá, nenhum PNG, JPG ou fonte entra no git.
- A verificação de imagens vira uma peça nova da F7, com documento, SVG e teste de sabotagem próprios.
- **Limite aceito:** dado escondido nos próprios pixels (esteganografia) não é detectável por esse método nem por nenhum leitor de texto. O risco é pequeno, e o repositório tem outras camadas: o CI, o gitleaks e o merge só do usuário.
- A regra `.claude/rules/design.md` e o agente `visual` já levam a decisão.

# Arquitetura dos hooks
![Os hooks do Claude Code](arquitetura.svg)

Os hooks são programas que o Claude Code roda sozinho, ligados em `.claude/settings.json`. Cada peça tem o seu `.md` e `.svg`.

| Peça | Quando roda | O que faz |
|---|---|---|
| [proteger-trabalho](proteger-trabalho.md) | Antes de cada comando e de cada agente | Recusa comando perigoso e guarda o trabalho sem commit |
| [revisao-obrigatoria](revisao-obrigatoria.md) | Primeira mensagem, início de revisão e fim de resposta | Exige revisão de segurança quando algo crítico mudou |

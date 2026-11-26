# Especificação de design — Mina Mágica

## Objetivo

Criar um jogo local de exploração de mina para 2–4 competidores, com cenário 3D escuro e mágico em PyOpenGL. O trabalho deve cobrir a rubrica da disciplina: texturas e iluminação, câmera móvel, cenário, menus gráficos, itens e avatares 3D, regras/placar e encerramento/reinício. O histórico de partidas será persistido localmente.

## Decisões aprovadas

- Arquitetura modular, com Pygame para janela, eventos, texto e menus; PyOpenGL para renderização 3D.
- 2, 3 ou 4 jogadores; menu solicita nome de cada participante.
- Mina visual em matriz 8×8. Para respeitar as jogadas igualmente distribuídas entre 2–4 jogadores, 60 posições são jogáveis e 4 são rochas bloqueadas decorativas. Sem efeitos de rodada perdida, as 60 descobertas se dividem em 30 por pessoa com 2 jogadores, 20 com 3 e 15 com 4. A teia pode reduzir as descobertas efetivas de quem perder uma jogada; a partida continua até as 60 casas jogáveis serem descobertas.
- As porcentagens de itens são as indicadas pelo usuário e substituem as porcentagens-base do PDF. A lamparina permanece em 2% em todas as dificuldades.
- Histórico/ranking persistido em arquivo JSON local, sem serviço externo.
- Ambiente: Python 3.10 ou superior, Pygame, PyOpenGL e pytest.

## Regras e geração da mina

Cada partida sorteia itens nas 60 casas jogáveis, respeitando contagens inteiras. As porcentagens são aproximadas quando não geram uma quantidade inteira; 2% corresponde a uma lamparina (1/60 ≈ 1,67%). As casas restantes ficam vazias.

| Dificuldade | Armadilhas | Dicas | Diamantes | Lamparinas | Vazias |
|---|---:|---:|---:|---:|---:|
| Fácil | 6 | 5 | 18 | 1 | 30 |
| Médio | 9 | 3 | 15 | 1 | 32 |
| Difícil | 12 | 1 | 12 | 1 | 34 |

- Os diamantes valem de 1 a 10 quilates, sorteados individualmente.
- As dicas ocupam casas adjacentes a pelo menos um diamante. Ao descobri-las, exibem uma mensagem que indica que há diamante próximo e concedem +3 quilates, conforme o exemplo do PDF.
- Os tipos de armadilha são: guaxinim ladrão (rouba uma porcentagem aleatória de quilates, sorteada entre 10% e 50%), teia (faz perder a próxima jogada), lava (zera os quilates acumulados) e guaxinim monstruoso (rouba metade dos itens carregados, arredondando para cima quando houver quantidade ímpar). O inventário inclui diamantes coletados e lamparinas.
- Itens ainda não descobertos não são mostrados. Ao entrar em uma casa, o item é revelado e permanece visível.
- Os turnos alternam entre jogadores. Cada nova casa escolhida deve ser adjacente à posição atual; casas já reveladas podem ser atravessadas para alcançar uma fronteira não explorada, evitando bloqueio permanente do movimento. Uma teia consome a próxima oportunidade de jogar; essa oportunidade perdida não revela uma casa nem encerra a partida antes de todas as 60 casas jogáveis serem descobertas.
- Casas visitadas recebem a marca/cor do jogador: jogador 1 vermelho, jogador 2 azul, jogadores 3 e 4 verde e dourado.
- A partida termina após as 60 casas jogáveis serem descobertas, mesmo que teias tenham exigido mais de 60 oportunidades de turno. Vence quem tiver mais quilates; empates são permitidos. O placar é atualizado a cada jogada ou rodada perdida.

## Direção visual e controles

- Caverna 3D em perspectiva, escura, com rochas, teto/estalactites e fundo subterrâneo; texturas de pedra e chão geradas no projeto para não depender de arquivos externos.
- Geometrias low-poly/voxel para avatares distintos, diamantes, armadilhas, dicas, lamparinas, cogumelos e cristais fluorescentes. Vagalumes e partículas luminosas dão pontos de luz adicionais.
- Iluminação ambiente baixa e fontes pontuais coloridas para cristais/cogumelos e lamparinas. Coletar uma lamparina acrescenta luz acompanhando o avatar que a pegou; pistas e itens brilhantes ficam mais legíveis sob essa luz.
- Arrastar o mouse gira a câmera; roda do mouse aproxima/afasta. Clique em uma casa adjacente ou setas do teclado selecionam o próximo movimento; Enter confirma. Esc volta ao menu/abre pausa.
- O HUD mostra jogador da vez, mensagem do evento, progresso, quilates e ranking.

## Menus e persistência

- Menu inicial: Nova partida, Histórico/Ranking e Sair.
- Nova partida: quantidade de jogadores, nomes e dificuldade; valida nomes não vazios e distintos.
- Fim da partida: colocação, pontuação, opção de reiniciar com novas posições sorteadas ou voltar ao menu.
- Cada partida concluída grava data, dificuldade, nomes, quilates e colocação no JSON local. O histórico lista partidas anteriores; o ranking agrega resultados por jogador, ordenando por vitórias, melhor pontuação e total de quilates como desempates.
- Se o JSON estiver ausente ou inválido, o jogo inicia com histórico vazio e informa o problema sem impedir nova partida.

## Arquitetura proposta

- `Main.py`: ponto de entrada e laço principal.
- Módulo de estado/regras: geração do tabuleiro, turnos, movimentos, eventos, inventário, pontuação e condição de vitória; sem dependência do OpenGL para permitir testes automatizados.
- Módulo de renderização: contexto OpenGL, geometrias, texturas, iluminação, câmera, tabuleiro e HUD.
- Módulo de menus/entrada: telas, botões, campos de nome, controles e transição de estados.
- Módulo de histórico: validação, leitura e gravação atômica do JSON.
- Dependências declaradas em `requirements.txt`; instruções de instalação e execução em `README.md`.

## Verificação

- Testes automatizados das quantidades por dificuldade, adjacência das dicas a diamantes, quilates, alternância de turnos, efeitos de cada armadilha, prevenção de descoberta duplicada, ranking e tolerância a histórico ausente/corrompido.
- Validação manual do jogo: menus e entrada para 2–4 nomes, movimentação/câmera, luzes/texturas, placar por turno, conclusão, histórico persistido e reinício.
- Critério de aceite: o jogo inicia com as dependências documentadas, permite terminar uma partida e exibe corretamente o vencedor e o ranking.

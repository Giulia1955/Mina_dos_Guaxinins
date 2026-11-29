# Mina Mágica

Jogo local de exploração em caverna para 2–4 jogadores, implementado com Pygame e PyOpenGL.

## Requisitos

- Python 3.10 ou superior
- Linux com ambiente gráfico
- PIP e virtualenv

## Instalação no Linux

```bash
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

## Executar

```bash
.venv/bin/python Main.py
```

A janela abre no menu principal. Use uma partida nova para informar 2–4 nomes e escolher Fácil, Média ou Difícil.

## Controles

- Clique em uma casa jogável para explorar.
- Setas esquerda/direita ou cima/baixo: escolher o próximo destino.
- Enter: confirmar o destino selecionado.
- Arrastar o mouse: girar a câmera.
- Roda do mouse: aproximar ou afastar.
- Esc: pausar ou voltar ao menu correspondente.

## Regras

O tabuleiro possui 8×8 posições, sendo 60 casas jogáveis e 4 rochas bloqueadas.

| Dificuldade | Armadilhas | Dicas | Diamantes | Lamparinas | Vazias |
|---|---:|---:|---:|---:|---:|
| Fácil | 6 | 5 | 18 | 1 | 30 |
| Média | 9 | 3 | 15 | 1 | 32 |
| Difícil | 12 | 1 | 12 | 1 | 34 |

Cada diamante vale de 1 a 10 quilates. Dicas concedem 3 quilates e ficam próximas a pelo menos um diamante.

As armadilhas são:

- **Ladrão:** perde aleatoriamente entre 10% e 50% dos quilates.
- **Teia:** perde exatamente uma oportunidade de turno seguinte.
- **Lava:** zera os quilates e limpa os diamantes carregados.
- **Guaxinim gigante:** remove metade dos diamantes e lamparinas carregados, arredondada para cima, e desconta os diamantes removidos.

A partida termina depois que todas as 60 casas jogáveis forem descobertas. Empates são permitidos.

## Histórico e ranking

Os resultados concluídos são gravados automaticamente no arquivo `history.json`, criado ao lado de `Main.py`. Arquivos ausentes ou inválidos não impedem o jogo.

## Testes

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q Main.py mina tests
```

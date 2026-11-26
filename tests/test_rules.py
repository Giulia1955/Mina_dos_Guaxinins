from collections import Counter
import random

import pytest

from mina import model, rules


DIFFICULTY_COUNTS = {
    "EASY": {"EMPTY": 30, "DIAMOND": 18, "TRAP": 6, "CLUE": 5, "LANTERN": 1},
    "MEDIUM": {"EMPTY": 32, "DIAMOND": 15, "TRAP": 9, "CLUE": 3, "LANTERN": 1},
    "HARD": {"EMPTY": 34, "DIAMOND": 12, "TRAP": 12, "CLUE": 1, "LANTERN": 1},
}
SEEDS = (0, 1, 7, 23, 99, 2026)
TRAP_KINDS = {"THIEF", "WEB", "LAVA", "GIANT_RACCOON"}
ROCK_COORDINATES = {(2, 2), (2, 5), (5, 2), (5, 5)}


@pytest.mark.parametrize("difficulty_name, expected_counts", DIFFICULTY_COUNTS.items())
@pytest.mark.parametrize("seed", SEEDS)
def test_generated_board_has_exact_counts_and_valid_adjacency(
    difficulty_name: str, expected_counts: dict[str, int], seed: int
) -> None:
    difficulty = getattr(model, "Difficulty")[difficulty_name]
    board = rules.generate_board(difficulty, random.Random(seed))

    assert len(board) == 64
    assert set(board) == {(x, y) for x in range(8) for y in range(8)}
    assert {coordinate for coordinate, cell in board.items() if cell.kind.name == "ROCK"} == ROCK_COORDINATES
    assert sum(cell.kind.name != "ROCK" for cell in board.values()) == 60

    counts = Counter(cell.kind.name for cell in board.values() if cell.kind.name != "ROCK")
    assert counts == expected_counts

    traps = {
        cell.payload.name
        for cell in board.values()
        if cell.kind.name == "TRAP"
    }
    assert traps == TRAP_KINDS

    diamonds = {
        (x, y)
        for (x, y), cell in board.items()
        if cell.kind.name == "DIAMOND"
    }
    for (x, y), cell in board.items():
        if cell.kind.name == "CLUE":
            assert any((x + dx, y + dy) in diamonds for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))

    for cell in board.values():
        if cell.kind.name == "DIAMOND":
            assert 1 <= cell.payload <= 10


@pytest.mark.parametrize("difficulty_name", DIFFICULTY_COUNTS)
def test_board_generation_is_reproducible_for_a_seed(difficulty_name: str) -> None:
    difficulty = getattr(model, "Difficulty")[difficulty_name]

    assert rules.generate_board(difficulty, random.Random(314159)) == rules.generate_board(
        difficulty, random.Random(314159)
    )


@pytest.mark.parametrize(
    "names, expected_colors, expected_positions",
    [
        (["Ada", "Babbage"], [(1.0, 0.0, 0.0), (0.0, 0.0, 1.0)], [(-1, 0), (-1, 7)]),
        (
            ["Ada", "Babbage", "Grace"],
            [(1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)],
            [(-1, 0), (-1, 7), (8, 0)],
        ),
        (
            ["Ada", "Babbage", "Grace", "Katherine"],
            [(1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (1.0, 0.84, 0.0)],
            [(-1, 0), (-1, 7), (8, 0), (8, 7)],
        ),
    ],
)
def test_start_game_initializes_players_and_board(
    names: list[str],
    expected_colors: list[tuple[float, float, float]],
    expected_positions: list[tuple[int, int]],
) -> None:
    state = rules.start_game(names, model.Difficulty.MEDIUM, random.Random(42))

    assert [player.player_id for player in state.players] == list(range(1, len(names) + 1))
    assert [player.name for player in state.players] == names
    assert [player.color for player in state.players] == expected_colors
    assert [player.position for player in state.players] == expected_positions
    assert all(player.score == 0 for player in state.players)
    assert len(state.board) == 64
    assert state.difficulty is model.Difficulty.MEDIUM
    assert state.current_player_index == 0
    assert state.turn_count == 0
    assert state.finished is False


@pytest.mark.parametrize(
    "names",
    [[], ["Ada"], ["Ada", ""], ["Ada", "   "], ["Ada", "Ada"], [" Ada ", "Ada"]],
)
def test_start_game_rejects_invalid_player_names(names: list[str]) -> None:
    with pytest.raises(ValueError):
        rules.start_game(names, model.Difficulty.EASY, random.Random(42))


def test_start_game_trims_accepted_player_names() -> None:
    state = rules.start_game([" Ada ", " Babbage "], model.Difficulty.EASY, random.Random(42))

    assert [player.name for player in state.players] == ["Ada", "Babbage"]


def test_discovered_count_uses_visited_markers_not_revealed_state() -> None:
    board = rules.generate_board(model.Difficulty.EASY, random.Random(42))
    for cell in board.values():
        cell.revealed = True
    board[(0, 0)].visited_by = 1
    board[(0, 1)].visited_by = 2

    state = model.GameState(
        players=[],
        board=board,
        difficulty=model.Difficulty.EASY,
    )

    assert state.discovered_count == 2
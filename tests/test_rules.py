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


def _empty_game(player_count: int = 2) -> model.GameState:
    state = rules.start_game(
        [f"Player {index + 1}" for index in range(player_count)],
        model.Difficulty.EASY,
        random.Random(42),
    )
    state.board = {
        (x, y): model.Cell(
            model.CellKind.ROCK
            if (x, y) in ROCK_COORDINATES
            else model.CellKind.EMPTY
        )
        for x in range(8)
        for y in range(8)
    }
    return state


def test_reachable_moves_are_unexplored_frontier_cells_across_revealed_paths() -> None:
    state = _empty_game()
    state.board[(0, 0)].revealed = True
    state.board[(0, 0)].visited_by = 1
    state.board[(1, 0)].revealed = True
    state.board[(1, 0)].visited_by = 2
    state.board[(2, 0)] = model.Cell(model.CellKind.ROCK)

    assert rules.reachable_moves(state) == {(0, 1), (1, 1)}


def test_play_turn_rejects_non_frontier_and_rock_destinations() -> None:
    state = _empty_game()

    with pytest.raises(ValueError):
        rules.play_turn(state, (1, 1), random.Random(1))
    with pytest.raises(ValueError):
        rules.play_turn(state, (2, 2), random.Random(1))

    assert state.discovered_count == 0


def test_play_turn_marks_one_cell_and_prevents_scoring_it_again() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.DIAMOND, 7)

    result = rules.play_turn(state, (0, 0), random.Random(1))

    assert result.player_id == 1
    assert result.destination == (0, 0)
    assert result.score_delta == 7
    assert state.players[0].score == 7
    assert state.players[0].carried_diamonds == [7]
    assert state.board[(0, 0)].revealed is True
    assert state.board[(0, 0)].visited_by == 1
    assert (0, 0) not in rules.reachable_moves(state)
    with pytest.raises(ValueError):
        rules.play_turn(state, (0, 0), random.Random(1))
    assert state.players[0].score == 7


def test_turns_rotate_in_player_order_after_successful_moves() -> None:
    state = _empty_game()

    first = rules.play_turn(state, (0, 0), random.Random(1))
    second = rules.play_turn(state, (0, 7), random.Random(1))

    assert (first.player_id, second.player_id) == (1, 2)
    assert state.current_player_index == 0
    assert state.turn_count == 2


@pytest.mark.parametrize("player_count, expected_picks", [(2, 30), (3, 20), (4, 15)])
def test_no_web_game_visits_all_cells_with_even_pick_distribution(
    player_count: int, expected_picks: int
) -> None:
    state = _empty_game(player_count)

    while not state.finished:
        destination = min(rules.reachable_moves(state))
        rules.play_turn(state, destination, random.Random(1))

    assert state.discovered_count == 60
    assert [
        sum(cell.visited_by == player.player_id for cell in state.board.values())
        for player in state.players
    ] == [expected_picks] * player_count
    assert state.turn_count == 60


def test_web_opportunity_does_not_prevent_eventual_completion() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.TRAP, model.TrapKind.WEB)

    while not state.finished:
        destination = min(rules.reachable_moves(state))
        rules.play_turn(state, destination, random.Random(1))

    assert state.discovered_count == 60
    assert state.turn_count == 61


def test_clue_adds_three_points_and_reports_a_nearby_diamond() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.CLUE)

    result = rules.play_turn(state, (0, 0), random.Random(1))

    assert result.score_delta == 3
    assert state.players[0].score == 3
    assert "diamond" in result.message.casefold()


def test_thief_uses_injected_percentage_and_floors_the_loss() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.TRAP, model.TrapKind.THIEF)
    state.players[0].score = 37
    percentage = random.Random(23).randint(10, 50)

    result = rules.play_turn(state, (0, 0), random.Random(23))

    loss = 37 * percentage // 100
    assert result.score_delta == -loss
    assert state.players[0].score == 37 - loss
    assert 10 <= percentage <= 50


def test_web_skips_exactly_one_later_opportunity() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.TRAP, model.TrapKind.WEB)

    rules.play_turn(state, (0, 0), random.Random(1))
    assert state.current_player_index == 1
    rules.play_turn(state, (0, 7), random.Random(1))

    assert state.players[0].skip_turns == 0
    assert state.current_player_index == 1
    assert state.turn_count == 3
    assert state.discovered_count == 2


def test_lava_clears_diamonds_and_resets_score_but_keeps_lanterns() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.TRAP, model.TrapKind.LAVA)
    state.players[0].carried_diamonds = [4, 9]
    state.players[0].lanterns = 2
    state.players[0].score = 16

    result = rules.play_turn(state, (0, 0), random.Random(1))

    assert result.score_delta == -16
    assert state.players[0].score == 0
    assert state.players[0].carried_diamonds == []
    assert state.players[0].lanterns == 2


def test_giant_removes_rounded_up_random_inventory_units_and_deducts_diamonds() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(
        model.CellKind.TRAP, model.TrapKind.GIANT_RACCOON
    )
    player = state.players[0]
    player.carried_diamonds = [2, 5, 8]
    player.lanterns = 2
    player.score = 4
    units = [("diamond", value) for value in player.carried_diamonds] + [
        ("lantern", None),
        ("lantern", None),
    ]
    removed = random.Random(7).sample(units, 3)
    removed_diamonds = sum(
        value for kind, value in removed if kind == "diamond" and value is not None
    )

    result = rules.play_turn(state, (0, 0), random.Random(7))

    assert len(player.carried_diamonds) + player.lanterns == 2
    assert removed_diamonds > 4
    assert result.score_delta == -4
    assert f"including {removed_diamonds} carats" in result.message
    assert player.score == 0


def test_lantern_pickup_increments_inventory() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.LANTERN)

    result = rules.play_turn(state, (0, 0), random.Random(1))

    assert state.players[0].lanterns == 1
    assert result.score_delta == 0


@pytest.mark.parametrize(
    "scores, expected_result",
    [([4, 4], "tie"), ([5, 4], "winner: player 1")],
)
def test_last_active_cell_finishes_and_reports_winner_or_tie(
    scores: list[int], expected_result: str
) -> None:
    state = _empty_game()
    for cell in state.board.values():
        if cell.kind is not model.CellKind.ROCK:
            cell.visited_by = 1
            cell.revealed = True
    state.board[(7, 7)].visited_by = None
    state.board[(7, 7)].revealed = False
    state.players[0].score, state.players[1].score = scores

    result = rules.play_turn(state, (7, 7), random.Random(1))

    assert state.finished is True
    assert result.finished is True
    assert state.discovered_count == 60
    assert expected_result in result.message.casefold()
    assert state.event_message == result.message
    assert state.notifications[-1].kind == "finish"
    assert state.notifications[-1].title == "Fim da exploração!"


@pytest.mark.parametrize(
    "cell_factory, expected_title, expected_kind",
    [
        (lambda: model.Cell(model.CellKind.DIAMOND, 4), "4 quilates encontrados!", "diamond"),
        (lambda: model.Cell(model.CellKind.DIAMOND, 1), "1 quilate encontrado!", "diamond"),
        (lambda: model.Cell(model.CellKind.CLUE), "Dica encontrada! (+3 quilates)", "clue"),
        (lambda: model.Cell(model.CellKind.LANTERN), "Lamparina encontrada!", "lantern"),
        (lambda: model.Cell(model.CellKind.TRAP, model.TrapKind.THIEF), "Guaxinins encontrados!", "raccoon"),
        (lambda: model.Cell(model.CellKind.TRAP, model.TrapKind.GIANT_RACCOON), "Guaxinins encontrados!", "raccoon"),
        (lambda: model.Cell(model.CellKind.TRAP, model.TrapKind.WEB), "Teia encontrada!", "trap"),
        (lambda: model.Cell(model.CellKind.TRAP, model.TrapKind.LAVA), "Lava encontrada!", "trap"),
        (lambda: model.Cell(model.CellKind.EMPTY), "Casa vazia explorada", "empty"),
    ],
)
def test_play_turn_emits_portuguese_move_notifications(
    cell_factory, expected_title: str, expected_kind: str
) -> None:
    state = _empty_game()
    state.players[0].score = 10
    state.players[0].carried_diamonds = [4, 6]
    state.board[(0, 0)] = cell_factory()

    result = rules.play_turn(state, (0, 0), random.Random(5))

    assert result.notification is not None
    assert result.notification.title == expected_title
    assert result.notification.kind == expected_kind
    assert state.notifications[-1] == result.notification


def test_web_skip_records_skipped_player_notification() -> None:
    state = _empty_game()
    state.board[(0, 0)] = model.Cell(model.CellKind.TRAP, model.TrapKind.WEB)

    rules.play_turn(state, (0, 0), random.Random(1))
    rules.play_turn(state, (0, 7), random.Random(1))

    assert state.notifications[-1].kind == "trap"
    assert state.notifications[-1].title == "Player 1 perdeu a vez na teia!"
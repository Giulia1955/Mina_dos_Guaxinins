import random
from collections.abc import Sequence

from mina.model import Cell, CellKind, Coordinate, Difficulty, GameState, Player, TrapKind


_ROCK_COORDINATES: frozenset[Coordinate] = frozenset(
	{(2, 2), (2, 5), (5, 2), (5, 5)}
)
_ITEM_COUNTS: dict[Difficulty, dict[CellKind, int]] = {
	Difficulty.EASY: {
		CellKind.EMPTY: 30,
		CellKind.DIAMOND: 18,
		CellKind.TRAP: 6,
		CellKind.CLUE: 5,
		CellKind.LANTERN: 1,
	},
	Difficulty.MEDIUM: {
		CellKind.EMPTY: 32,
		CellKind.DIAMOND: 15,
		CellKind.TRAP: 9,
		CellKind.CLUE: 3,
		CellKind.LANTERN: 1,
	},
	Difficulty.HARD: {
		CellKind.EMPTY: 34,
		CellKind.DIAMOND: 12,
		CellKind.TRAP: 12,
		CellKind.CLUE: 1,
		CellKind.LANTERN: 1,
	},
}
_PLAYER_COLORS = (
	(1.0, 0.0, 0.0),
	(0.0, 0.0, 1.0),
	(0.0, 1.0, 0.0),
	(1.0, 0.84, 0.0),
)
_ENTRANCES: tuple[Coordinate, ...] = ((-1, 0), (-1, 7), (8, 0), (8, 7))
_ORTHOGONAL_OFFSETS: tuple[Coordinate, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))


def generate_board(
	difficulty: Difficulty, rng: random.Random | None = None
) -> dict[Coordinate, Cell]:
	"""Generate a reproducible 8×8 mine with valid diamond-adjacent clues."""
	generator = rng if rng is not None else random.Random()
	counts = _ITEM_COUNTS[difficulty]
	active_coordinates = [
		(x, y)
		for x in range(8)
		for y in range(8)
		if (x, y) not in _ROCK_COORDINATES
	]

	while True:
		shuffled_coordinates = active_coordinates.copy()
		generator.shuffle(shuffled_coordinates)
		diamond_count = counts[CellKind.DIAMOND]
		diamond_coordinates = shuffled_coordinates[:diamond_count]
		available = set(shuffled_coordinates[diamond_count:])
		clue_candidates = {
			(x + dx, y + dy)
			for x, y in diamond_coordinates
			for dx, dy in _ORTHOGONAL_OFFSETS
			if (x + dx, y + dy) in available
		}
		clue_count = counts[CellKind.CLUE]
		if len(clue_candidates) < clue_count:
			continue

		clue_coordinates = set(generator.sample(sorted(clue_candidates), clue_count))
		remaining_coordinates = [
			coordinate
			for coordinate in shuffled_coordinates[diamond_count:]
			if coordinate not in clue_coordinates
		]

		board = {
			(x, y): Cell(
				kind=CellKind.ROCK if (x, y) in _ROCK_COORDINATES else CellKind.EMPTY
			)
			for x in range(8)
			for y in range(8)
		}
		for coordinate in diamond_coordinates:
			board[coordinate] = Cell(CellKind.DIAMOND, generator.randint(1, 10))
		for coordinate in clue_coordinates:
			board[coordinate] = Cell(CellKind.CLUE)

		trap_count = counts[CellKind.TRAP]
		trap_kinds = list(TrapKind)
		generator.shuffle(trap_kinds)
		base_count, remainder = divmod(trap_count, len(trap_kinds))
		trap_payloads = [
			trap_kind
			for index, trap_kind in enumerate(trap_kinds)
			for _ in range(base_count + (index < remainder))
		]
		generator.shuffle(trap_payloads)

		other_cells = [Cell(CellKind.EMPTY) for _ in range(counts[CellKind.EMPTY])]
		other_cells.extend(Cell(CellKind.TRAP, trap_kind) for trap_kind in trap_payloads)
		other_cells.extend(Cell(CellKind.LANTERN) for _ in range(counts[CellKind.LANTERN]))
		generator.shuffle(other_cells)
		for coordinate, cell in zip(remaining_coordinates, other_cells, strict=True):
			board[coordinate] = cell
		return board


def start_game(
	names: Sequence[str],
	difficulty: Difficulty,
	rng: random.Random | None = None,
) -> GameState:
	"""Validate player names and create a fresh game with a generated board."""
	if not 2 <= len(names) <= 4:
		raise ValueError("A game requires between 2 and 4 players.")

	trimmed_names = [name.strip() for name in names]
	if any(not name for name in trimmed_names):
		raise ValueError("Player names must not be empty.")
	if len(set(trimmed_names)) != len(trimmed_names):
		raise ValueError("Player names must be distinct.")

	players = [
		Player(
			player_id=index + 1,
			name=name,
			color=_PLAYER_COLORS[index],
			position=_ENTRANCES[index],
		)
		for index, name in enumerate(trimmed_names)
	]
	return GameState(
		players=players,
		board=generate_board(difficulty, rng),
		difficulty=difficulty,
	)

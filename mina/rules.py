import random
from collections import deque
from collections.abc import Sequence

from mina.model import (
	Cell,
	CellKind,
	Coordinate,
	Difficulty,
	GameState,
	MoveNotification,
	MoveResult,
	Player,
	TrapKind,
)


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


def reachable_moves(state: GameState) -> set[Coordinate]:
	"""Return unexplored active cells reachable through revealed paths."""
	if state.finished or not state.players:
		return set()

	player = state.players[state.current_player_index]
	frontier: set[Coordinate] = set()
	queue: deque[Coordinate] = deque()
	position = player.position

	if position in state.board:
		cell = state.board[position]
		if cell.kind is not CellKind.ROCK and cell.revealed:
			queue.append(position)
	else:
		for dx, dy in _ORTHOGONAL_OFFSETS:
			adjacent = (position[0] + dx, position[1] + dy)
			cell = state.board.get(adjacent)
			if cell is None or cell.kind is CellKind.ROCK:
				continue
			if cell.revealed:
				queue.append(adjacent)
			elif cell.visited_by is None:
				frontier.add(adjacent)

	seen: set[Coordinate] = set()
	while queue:
		coordinate = queue.popleft()
		if coordinate in seen:
			continue
		seen.add(coordinate)
		for dx, dy in _ORTHOGONAL_OFFSETS:
			adjacent = (coordinate[0] + dx, coordinate[1] + dy)
			cell = state.board.get(adjacent)
			if cell is None or cell.kind is CellKind.ROCK:
				continue
			if cell.visited_by is None:
				frontier.add(adjacent)
			if cell.revealed:
				queue.append(adjacent)

	return frontier


def _apply_trap(
	player: Player, trap: TrapKind, rng: random.Random
) -> tuple[str, MoveNotification]:
	if trap is TrapKind.THIEF:
		percentage = rng.randint(10, 50)
		loss = player.score * percentage // 100
		player.score -= loss
		detail = (
			f"{player.name} encontrou um guaxinim ladrão (-{percentage}%, -{loss} quilates)"
			if loss > 0
			else f"{player.name} encontrou um guaxinim ladrão (sem quilates para perder)"
		)
		return (
			f"The thief steals {percentage}% ({loss} carats).",
			MoveNotification(
				player_name=player.name,
				player_color=player.color,
				title="Guaxinins encontrados!",
				detail=detail,
				kind="raccoon",
			),
		)
	if trap is TrapKind.WEB:
		player.skip_turns += 1
		return (
			"A web catches you; you will lose your next turn.",
			MoveNotification(
				player_name=player.name,
				player_color=player.color,
				title="Teia encontrada!",
				detail=f"{player.name} ficou preso e perderá a próxima jogada",
				kind="trap",
			),
		)
	if trap is TrapKind.LAVA:
		player.score = 0
		player.carried_diamonds.clear()
		return (
			"Lava melts your carried diamonds and resets your score.",
			MoveNotification(
				player_name=player.name,
				player_color=player.color,
				title="Lava encontrada!",
				detail=f"{player.name} perdeu os diamantes e zerou a pontuação",
				kind="trap",
			),
		)

	units: list[tuple[str, int | None]] = [
		("diamond", index) for index in range(len(player.carried_diamonds))
	]
	units.extend(("lantern", None) for _ in range(player.lanterns))
	removed_count = (len(units) + 1) // 2
	removed = rng.sample(units, removed_count)
	removed_diamond_indices = {
		index for kind, index in removed if kind == "diamond" and index is not None
	}
	removed_lantern_count = sum(kind == "lantern" for kind, _ in removed)
	removed_diamond_value = sum(
		value
		for index, value in enumerate(player.carried_diamonds)
		if index in removed_diamond_indices
	)
	player.carried_diamonds = [
		value
		for index, value in enumerate(player.carried_diamonds)
		if index not in removed_diamond_indices
	]
	player.lanterns -= removed_lantern_count
	player.score = max(0, player.score - removed_diamond_value)
	detail = (
		f"{player.name} enfrentou o guaxinim gigante: -{removed_count} item(ns) (-{removed_diamond_value} quilates)"
		if removed_count > 0
		else f"{player.name} enfrentou o guaxinim gigante sem itens para perder"
	)
	return (
		f"The giant raccoon takes {removed_count} carried item(s), "
		f"including {removed_diamond_value} carats.",
		MoveNotification(
			player_name=player.name,
			player_color=player.color,
			title="Guaxinins encontrados!",
			detail=detail,
			kind="raccoon",
		),
	)


def _finish_message(state: GameState) -> str:
	best_score = max(player.score for player in state.players)
	winners = [player.name for player in state.players if player.score == best_score]
	if len(winners) > 1:
		return f"Tie: {', '.join(winners)} finish with {best_score} carats."
	return f"Winner: {winners[0]} with {best_score} carats."


def _finish_detail_pt(state: GameState) -> str:
	best_score = max(player.score for player in state.players)
	winners = [player.name for player in state.players if player.score == best_score]
	if len(winners) > 1:
		return f"Empate entre {', '.join(winners)} com {best_score} quilates!"
	return f"Vitória de {winners[0]} com {best_score} quilates!"


def play_turn(
	state: GameState,
	destination: Coordinate,
	rng: random.Random | None = None,
) -> MoveResult:
	"""Reveal one legal cell, apply its effect, then advance scheduled turns."""
	if state.finished:
		raise ValueError("The game is already finished.")
	if not state.players:
		raise ValueError("A game requires at least one player.")
	if destination not in reachable_moves(state):
		raise ValueError("Destination is not a reachable unexplored cell.")

	generator = rng if rng is not None else random.Random()
	player = state.players[state.current_player_index]
	cell = state.board[destination]
	score_before = player.score
	cell.revealed = True
	cell.visited_by = player.player_id
	player.position = destination

	if cell.kind is CellKind.DIAMOND and isinstance(cell.payload, int):
		player.carried_diamonds.append(cell.payload)
		player.score += cell.payload
		message = f"A diamond worth {cell.payload} carats!"
		carat_title = (
			"1 quilate encontrado!"
			if cell.payload == 1
			else f"{cell.payload} quilates encontrados!"
		)
		carat_word = "quilate" if cell.payload == 1 else "quilates"
		notification = MoveNotification(
			player_name=player.name,
			player_color=player.color,
			title=carat_title,
			detail=f"{player.name} coletou um diamante (+{cell.payload} {carat_word})",
			kind="diamond",
		)
	elif cell.kind is CellKind.CLUE:
		player.score += 3
		message = "A clue points to a nearby diamond (+3 carats)."
		notification = MoveNotification(
			player_name=player.name,
			player_color=player.color,
			title="Dica encontrada! (+3 quilates)",
			detail=f"{player.name} descobriu uma pista de diamante próximo",
			kind="clue",
		)
	elif cell.kind is CellKind.LANTERN:
		player.lanterns += 1
		message = "You found a lantern."
		notification = MoveNotification(
			player_name=player.name,
			player_color=player.color,
			title="Lamparina encontrada!",
			detail=f"{player.name} iluminou as casas ao redor",
			kind="lantern",
		)
	elif cell.kind is CellKind.TRAP and isinstance(cell.payload, TrapKind):
		message, notification = _apply_trap(player, cell.payload, generator)
	else:
		message = "The cell is empty."
		notification = MoveNotification(
			player_name=player.name,
			player_color=player.color,
			title="Casa vazia explorada",
			detail=f"{player.name} avançou para ({destination[0] + 1}, {destination[1] + 1})",
			kind="empty",
		)

	state.notifications.append(notification)
	state.turn_count += 1
	state.current_player_index = (state.current_player_index + 1) % len(state.players)
	active_cell_count = sum(
		cell.kind is not CellKind.ROCK for cell in state.board.values()
	)
	visited_active_count = sum(
		cell.kind is not CellKind.ROCK and cell.visited_by is not None
		for cell in state.board.values()
	)
	state.finished = visited_active_count >= active_cell_count

	if not state.finished:
		skipped_players: list[Player] = []
		while state.players[state.current_player_index].skip_turns > 0:
			skipped = state.players[state.current_player_index]
			skipped.skip_turns -= 1
			state.turn_count += 1
			skipped_players.append(skipped)
			state.current_player_index = (
				state.current_player_index + 1
			) % len(state.players)
		if skipped_players:
			message += " " + " ".join(
				f"{skipped.name} loses a turn to the web." for skipped in skipped_players
			)
			for skipped in skipped_players:
				state.notifications.append(
					MoveNotification(
						player_name=skipped.name,
						player_color=skipped.color,
						title=f"{skipped.name} perdeu a vez na teia!",
						detail="Armadilha de teia ativada na rodada anterior",
						kind="trap",
					)
				)

	if state.finished:
		message += " " + _finish_message(state)
		state.notifications.append(
			MoveNotification(
				player_name=player.name,
				player_color=(1.0, 0.84, 0.42),
				title="Fim da exploração!",
				detail=_finish_detail_pt(state),
				kind="finish",
			)
		)
	state.event_message = message
	return MoveResult(
		player_id=player.player_id,
		destination=destination,
		message=message,
		score_delta=player.score - score_before,
		finished=state.finished,
		notification=notification,
	)

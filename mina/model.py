from dataclasses import dataclass, field
from enum import Enum
from typing import TypeAlias


Coordinate: TypeAlias = tuple[int, int]
RGBColor: TypeAlias = tuple[float, float, float]


class Difficulty(str, Enum):
	EASY = "easy"
	MEDIUM = "medium"
	HARD = "hard"


class CellKind(str, Enum):
	EMPTY = "empty"
	DIAMOND = "diamond"
	TRAP = "trap"
	CLUE = "clue"
	LANTERN = "lantern"
	ROCK = "rock"


class TrapKind(str, Enum):
	THIEF = "thief"
	WEB = "web"
	LAVA = "lava"
	GIANT_RACCOON = "giant_raccoon"


@dataclass
class Cell:
	kind: CellKind
	payload: int | TrapKind | None = None
	revealed: bool = False
	visited_by: int | None = None


@dataclass
class Player:
	player_id: int
	name: str
	color: RGBColor
	position: Coordinate
	carried_diamonds: list[int] = field(default_factory=list)
	lanterns: int = 0
	skip_turns: int = 0
	score: int = 0


@dataclass(frozen=True)
class MoveNotification:
	player_name: str
	player_color: RGBColor
	title: str
	detail: str = ""
	kind: str = "info"


@dataclass
class GameState:
	players: list[Player]
	board: dict[Coordinate, Cell]
	difficulty: Difficulty
	current_player_index: int = 0
	turn_count: int = 0
	finished: bool = False
	event_message: str = ""
	notifications: list[MoveNotification] = field(default_factory=list)

	@property
	def discovered_count(self) -> int:
		return sum(cell.visited_by is not None for cell in self.board.values())


@dataclass(frozen=True)
class MoveResult:
	player_id: int
	destination: Coordinate
	message: str
	score_delta: int
	finished: bool
	notification: MoveNotification | None = None

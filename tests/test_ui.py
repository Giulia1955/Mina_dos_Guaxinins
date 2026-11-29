import pygame

from mina.history import load_history
from mina.model import Difficulty
from mina.rules import start_game
from mina.app import _build_match_record, _save_finished_match_once
from mina.ui import UI, UIAction


def click(position: tuple[int, int]) -> pygame.event.Event:
	return pygame.event.Event(
		pygame.MOUSEBUTTONDOWN,
		{"button": 1, "pos": position},
	)


def keydown(key: int) -> pygame.event.Event:
	return pygame.event.Event(pygame.KEYDOWN, {"key": key, "unicode": ""})


def text_input(text: str) -> pygame.event.Event:
	return pygame.event.Event(pygame.TEXTINPUT, {"text": text})


def test_main_menu_opens_history_and_returns_to_menu() -> None:
	ui = UI()

	action = ui.handle_event(click((400, 310)))

	assert action == UIAction("open_history")
	assert ui.screen == "history"

	ui.handle_event(keydown(pygame.K_ESCAPE))
	assert ui.screen == "menu"


def test_new_game_setup_selects_two_to_four_player_fields() -> None:
	ui = UI()
	ui.handle_event(click((400, 250)))

	assert ui.screen == "setup"
	assert len(ui.names) == 2

	ui.handle_event(click((490, 205)))
	assert ui.player_count == 4
	assert len(ui.names) == 4

	ui.handle_event(click((310, 205)))
	assert ui.player_count == 2
	assert len(ui.names) == 2


def test_setup_trims_names_and_rejects_blank_or_duplicate_names() -> None:
	ui = UI()
	ui.handle_event(click((400, 250)))
	ui.handle_event(click((400, 270)))
	ui.handle_event(text_input("  Luna  "))
	ui.handle_event(click((400, 318)))
	ui.handle_event(text_input("Luna"))

	assert ui.handle_event(click((400, 520))) is None
	assert "diferentes" in ui.validation_message.lower()

	ui.handle_event(click((400, 318)))
	for _ in range(4):
		ui.handle_event(keydown(pygame.K_BACKSPACE))

	assert ui.handle_event(click((400, 520))) is None
	assert "preencha" in ui.validation_message.lower()

	ui.handle_event(click((400, 318)))
	ui.handle_event(text_input("Sol"))
	action = ui.handle_event(click((400, 520)))

	assert action == UIAction(
		"start_game",
		{"names": ["Luna", "Sol"], "difficulty": Difficulty.EASY},
	)
	assert ui.screen == "game"


def test_setup_can_select_each_difficulty() -> None:
	ui = UI()
	ui.handle_event(click((400, 250)))

	for position, difficulty in (
		((310, 420), Difficulty.EASY),
		((400, 420), Difficulty.MEDIUM),
		((490, 420), Difficulty.HARD),
	):
		ui.handle_event(click(position))
		assert ui.difficulty is difficulty


def test_game_pause_and_resume_are_reported_as_actions() -> None:
	ui = UI()
	ui.handle_event(click((400, 250)))
	ui.handle_event(click((400, 270)))
	ui.handle_event(text_input("Luna"))
	ui.handle_event(click((400, 318)))
	ui.handle_event(text_input("Sol"))
	assert ui.handle_event(click((400, 520))) == UIAction(
		"start_game",
		{"names": ["Luna", "Sol"], "difficulty": Difficulty.EASY},
	)

	assert ui.handle_event(keydown(pygame.K_ESCAPE)) == UIAction("pause")
	assert ui.screen == "paused"
	assert ui.handle_event(keydown(pygame.K_ESCAPE)) == UIAction("resume")
	assert ui.screen == "game"


def test_destination_selection_cycles_only_through_reachable_moves() -> None:
	ui = UI()
	ui.screen = "game"
	ui.set_reachable_moves({(4, 4), (4, 5)})

	assert ui.handle_event(keydown(pygame.K_RIGHT)) is None
	assert ui.selected_cell == (4, 5)
	assert ui.handle_event(keydown(pygame.K_RETURN)) == UIAction(
		"choose_destination", (4, 5)
	)


def test_game_over_locks_move_input_but_allows_restart_and_menu() -> None:
	ui = UI()
	ui.screen = "game_over"

	assert ui.handle_event(keydown(pygame.K_RETURN)) is None
	assert ui.handle_event(click((310, 520))) == UIAction("restart")
	assert ui.screen == "game"

	ui.screen = "game_over"
	assert ui.handle_event(click((490, 520))) == UIAction("return_to_menu")
	assert ui.screen == "menu"


def test_main_menu_quit_action() -> None:
	ui = UI()

	assert ui.handle_event(click((400, 370))) == UIAction("quit")


def test_match_record_assigns_equal_places_for_tied_scores() -> None:
	state = start_game(["Luna", "Sol", "Estrela"], Difficulty.MEDIUM)
	state.players[0].score = 12
	state.players[1].score = 12
	state.players[2].score = 5

	match = _build_match_record(state)

	assert match["difficulty"] == "medium"
	assert [result["place"] for result in match["results"]] == [1, 1, 3]


def test_completed_match_history_is_saved_only_once(tmp_path) -> None:
	state = start_game(["Luna", "Sol"], Difficulty.EASY)
	state.finished = True
	path = tmp_path / "history.json"

	assert _save_finished_match_once(state, path, False) is True
	assert _save_finished_match_once(state, path, True) is True

	records, warning = load_history(path)
	assert warning is None
	assert len(records) == 1
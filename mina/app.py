"""Pygame application loop integrating UI, rules, renderer, and history."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import random

import pygame

from mina.history import build_ranking, load_history, save_match
from mina.model import Difficulty, GameState
from mina.renderer import CameraState, Renderer, screen_to_cell
from mina.rules import play_turn, reachable_moves, start_game
from mina.ui import UI, UIAction


WINDOW_SIZE = (800, 600)
HISTORY_PATH = Path(__file__).resolve().parents[1] / "history.json"


def _build_match_record(state: GameState, timestamp: datetime | None = None) -> dict:
	"""Build a persisted result with equal placement for equal scores."""
	finished_at = timestamp or datetime.now().astimezone()
	results = [
		{
			"name": player.name,
			"score": player.score,
			"place": 1 + sum(other.score > player.score for other in state.players),
		}
		for player in state.players
	]
	return {
		"timestamp": finished_at.isoformat(timespec="seconds"),
		"difficulty": state.difficulty.value,
		"results": results,
	}


def _save_finished_match_once(
	state: GameState, path: Path, already_saved: bool
) -> bool:
	"""Persist a finished match once and return the updated saved flag."""
	if already_saved or not state.finished:
		return already_saved
	save_match(path, _build_match_record(state))
	return True


def _preview_state() -> GameState:
	return start_game(["Explorador", "Companheiro"], Difficulty.EASY)


def _history_snapshot(path: Path) -> tuple[list[dict], list[dict], str | None]:
	matches, warning = load_history(path)
	return matches, build_ranking(matches), warning


def run() -> None:
	"""Create the window, run the game, and release GL/Pygame resources."""
	renderer: Renderer | None = None
	try:
		pygame.init()
		pygame.display.set_caption("Mina Mágica")
		pygame.display.set_mode(
			WINDOW_SIZE,
			pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE,
		)
		renderer = Renderer(*WINDOW_SIZE)
		clock = pygame.time.Clock()
		ui = UI(*WINDOW_SIZE)
		camera = CameraState(viewport_width=WINDOW_SIZE[0], viewport_height=WINDOW_SIZE[1])
		state = _preview_state()
		history, ranking, _history_warning = _history_snapshot(HISTORY_PATH)
		game_names = [player.name for player in state.players]
		game_difficulty = state.difficulty
		saved_match = False
		hovered_cell = None
		rng = random.Random()
		running = True

		def apply_action(action: UIAction) -> None:
			nonlocal state, history, ranking, game_names, game_difficulty, saved_match, hovered_cell, running
			if action.kind == "quit":
				running = False
			elif action.kind == "open_history":
				history, ranking, _warning = _history_snapshot(HISTORY_PATH)
			elif action.kind == "start_game":
				payload = action.payload
				if not isinstance(payload, dict):
					return
				game_names = list(payload["names"])
				game_difficulty = payload["difficulty"]
				state = start_game(game_names, game_difficulty)
				saved_match = False
				hovered_cell = None
				camera.yaw, camera.pitch, camera.distance = 42.0, 39.0, 14.0
				ui.set_reachable_moves(reachable_moves(state))
			elif action.kind == "choose_destination":
				destination = action.payload
				if destination not in reachable_moves(state):
					return
				play_turn(state, destination, rng)
				hovered_cell = None
				if state.finished:
					ui.screen = "game_over"
					if not saved_match:
						try:
							saved_match = _save_finished_match_once(
								state, HISTORY_PATH, saved_match
							)
						except (OSError, ValueError) as error:
							saved_match = True
							state.event_message += f" Histórico não salvo: {error}"
					history, ranking, _warning = _history_snapshot(HISTORY_PATH)
				else:
					ui.set_reachable_moves(reachable_moves(state))
			elif action.kind == "restart":
				state = start_game(game_names, game_difficulty)
				saved_match = False
				hovered_cell = None
				camera.yaw, camera.pitch, camera.distance = 42.0, 39.0, 14.0
				ui.set_reachable_moves(reachable_moves(state))
			elif action.kind == "return_to_menu":
				hovered_cell = None
				ui.set_reachable_moves(set())

		while running:
			for event in pygame.event.get():
				if event.type == pygame.VIDEORESIZE:
					width, height = max(1, event.w), max(1, event.h)
					pygame.display.set_mode(
						(width, height),
						pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE,
					)
					renderer.resize(width, height, camera)
					ui.resize(width, height)
					continue
				action = ui.handle_event(event)
				if action is not None:
					apply_action(action)
				elif ui.screen == "game":
					destination = renderer.handle_event(event, camera)
					if event.type == pygame.MOUSEMOTION:
						picked = screen_to_cell(*event.pos, camera)
						hovered_cell = picked if picked in ui.reachable_moves else None
					if destination is not None and destination in reachable_moves(state):
						apply_action(UIAction("choose_destination", destination))
				ui.set_reachable_moves(reachable_moves(state) if ui.screen == "game" else set())

			if hasattr(renderer, "set_board_highlights"):
				renderer.set_board_highlights(
					ui.reachable_moves if ui.screen == "game" else set(),
					hovered_cell if ui.screen == "game" else None,
				)
			renderer.render(
				state,
				camera,
				selected_cell=ui.selected_cell if ui.screen == "game" else None,
			)
			ui.draw(renderer, state, history, ranking)
			pygame.display.flip()
			clock.tick(60)
	finally:
		if renderer is not None:
			renderer.close()
		pygame.quit()

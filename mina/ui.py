"""Headless-testable menu, setup, HUD, and game-flow interactions."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from mina.model import Coordinate, Difficulty, GameState


@dataclass(frozen=True)
class UIAction:
	"""A semantic UI event for the application loop to apply."""

	kind: str
	payload: object | None = None


class UI:
	"""Own screen/input state while leaving game rules in the application."""

	def __init__(self, width: int = 800, height: int = 600) -> None:
		self.width = max(1, width)
		self.height = max(1, height)
		self.screen = "menu"
		self.player_count = 2
		self.names = ["", ""]
		self.focused_name = 0
		self.difficulty = Difficulty.EASY
		self.validation_message = ""
		self.reachable_moves: set[Coordinate] = set()
		self.selected_cell: Coordinate | None = None

	def resize(self, width: int, height: int) -> None:
		self.width = max(1, width)
		self.height = max(1, height)

	def set_reachable_moves(self, moves: set[Coordinate]) -> None:
		self.reachable_moves = set(moves)
		if self.selected_cell not in self.reachable_moves:
			self.selected_cell = min(self.reachable_moves) if self.reachable_moves else None

	def handle_event(self, event: pygame.event.Event) -> UIAction | None:
		"""Apply an injected Pygame-style event without requiring a display."""
		if event.type == pygame.QUIT:
			return UIAction("quit")
		if event.type == pygame.TEXTINPUT and self.screen == "setup":
			self._append_text(event.text)
			return None
		if event.type == pygame.KEYDOWN:
			return self._handle_key(event.key)
		if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
			return self._handle_click(event.pos)
		return None

	def _handle_key(self, key: int) -> UIAction | None:
		if self.screen == "menu":
			if key in (pygame.K_n, pygame.K_RETURN, pygame.K_KP_ENTER):
				self._open_setup()
			elif key == pygame.K_h:
				self.screen = "history"
				return UIAction("open_history")
			elif key == pygame.K_ESCAPE or key == pygame.K_q:
				return UIAction("quit")
		elif self.screen == "setup":
			if key == pygame.K_ESCAPE:
				self.screen = "menu"
			elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
				return self._start_game()
			elif key == pygame.K_BACKSPACE:
				if self.names[self.focused_name]:
					self.names[self.focused_name] = self.names[self.focused_name][:-1]
			elif key == pygame.K_TAB:
				self.focused_name = (self.focused_name + 1) % self.player_count
		elif self.screen == "history":
			if key == pygame.K_ESCAPE or key in (pygame.K_RETURN, pygame.K_KP_ENTER):
				self.screen = "menu"
				return UIAction("return_to_menu")
		elif self.screen == "game":
			if key == pygame.K_ESCAPE:
				self.screen = "paused"
				return UIAction("pause")
			if key in (pygame.K_LEFT, pygame.K_UP):
				self._cycle_selection(-1)
			elif key in (pygame.K_RIGHT, pygame.K_DOWN):
				self._cycle_selection(1)
			elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
				if self.selected_cell is not None:
					return UIAction("choose_destination", self.selected_cell)
		elif self.screen == "paused":
			if key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
				self.screen = "game"
				return UIAction("resume")
			if key == pygame.K_m:
				self.screen = "menu"
				return UIAction("return_to_menu")
		elif self.screen == "game_over":
			if key == pygame.K_ESCAPE:
				self.screen = "menu"
				return UIAction("return_to_menu")
		return None

	def _handle_click(self, position: tuple[int, int]) -> UIAction | None:
		x, y = position
		if self.screen == "menu":
			if self._inside(x, y, self._centered_rect(self.width // 2, self.height * 0.42, 280, 46)):
				self._open_setup()
			elif self._inside(x, y, self._centered_rect(self.width // 2, self.height * 0.52, 280, 46)):
				self.screen = "history"
				return UIAction("open_history")
			elif self._inside(x, y, self._centered_rect(self.width // 2, self.height * 0.62, 280, 46)):
				return UIAction("quit")
		elif self.screen == "setup":
			for count, center_x in zip((2, 3, 4), self._count_centers(), strict=True):
				if self._inside(x, y, self._centered_rect(center_x, 205, 76, 38)):
					self._set_player_count(count)
					return None
			for index, center_y in enumerate(self._name_centers()):
				if self._inside(x, y, self._centered_rect(self.width // 2, center_y, 340, 36)):
					self.focused_name = index
					return None
			for difficulty, center_x in zip(
				(Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD),
				self._difficulty_centers(),
				strict=True,
			):
				if self._inside(x, y, self._centered_rect(center_x, 420, 108, 38)):
					self.difficulty = difficulty
					return None
			if self._inside(x, y, self._centered_rect(self.width // 2, 520, 230, 46)):
				return self._start_game()
			if self._inside(x, y, self._centered_rect(self.width // 2, 574, 180, 34)):
				self.screen = "menu"
		elif self.screen == "history":
			if self._inside(x, y, self._centered_rect(self.width // 2, self.height - 38, 190, 38)):
				self.screen = "menu"
				return UIAction("return_to_menu")
		elif self.screen == "game":
			if self._inside(x, y, (self.width - 126, 14, 108, 38)):
				self.screen = "paused"
				return UIAction("pause")
		elif self.screen == "paused":
			for kind, label_y in (("resume", 260), ("restart", 320), ("return_to_menu", 380)):
				if self._inside(x, y, self._centered_rect(self.width // 2, label_y, 250, 46)):
					self.screen = "game" if kind != "return_to_menu" else "menu"
					return UIAction(kind)
		elif self.screen == "game_over":
			if self._inside(x, y, self._centered_rect(self.width * 0.39, 520, 220, 46)):
				self.screen = "game"
				return UIAction("restart")
			if self._inside(x, y, self._centered_rect(self.width * 0.66, 520, 220, 46)):
				self.screen = "menu"
				return UIAction("return_to_menu")
		return None

	def _open_setup(self) -> None:
		self.screen = "setup"
		self.player_count = 2
		self.names = ["", ""]
		self.focused_name = 0
		self.difficulty = Difficulty.EASY
		self.validation_message = ""

	def _set_player_count(self, count: int) -> None:
		if count > self.player_count:
			self.names.extend("" for _ in range(count - self.player_count))
		else:
			self.names = self.names[:count]
		self.player_count = count
		self.focused_name = min(self.focused_name, count - 1)
		self.validation_message = ""

	def _append_text(self, text: str) -> None:
		name = self.names[self.focused_name]
		self.names[self.focused_name] = (name + text.replace("\n", "").replace("\r", ""))[:24]
		self.validation_message = ""

	def _start_game(self) -> UIAction | None:
		names = [name.strip() for name in self.names]
		if any(not name for name in names):
			self.validation_message = "Preencha o nome de todos os jogadores."
			return None
		if len({name.casefold() for name in names}) != len(names):
			self.validation_message = "Escolha nomes diferentes para cada jogador."
			return None
		self.validation_message = ""
		self.names = names
		self.screen = "game"
		return UIAction(
			"start_game",
			{"names": list(names), "difficulty": self.difficulty},
		)

	def _cycle_selection(self, step: int) -> None:
		if not self.reachable_moves:
			self.selected_cell = None
			return
		ordered = sorted(self.reachable_moves)
		if self.selected_cell not in ordered:
			self.selected_cell = ordered[0]
			return
		index = ordered.index(self.selected_cell)
		self.selected_cell = ordered[(index + step) % len(ordered)]

	def _count_centers(self) -> tuple[int, int, int]:
		center = self.width // 2
		return center - 90, center, center + 90

	def _difficulty_centers(self) -> tuple[int, int, int]:
		center = self.width // 2
		return center - 90, center, center + 90

	def _name_centers(self) -> list[int]:
		if self.player_count == 2:
			return [270, 318]
		spacing = 36
		start = 248 if self.player_count == 3 else 242
		return [start + index * spacing for index in range(self.player_count)]

	@staticmethod
	def _centered_rect(center_x: int | float, center_y: int | float, width: int, height: int) -> tuple[int, int, int, int]:
		return (int(center_x - width / 2), int(center_y - height / 2), width, height)

	@staticmethod
	def _inside(x: int, y: int, rect: tuple[int, int, int, int]) -> bool:
		left, top, width, height = rect
		return left <= x <= left + width and top <= y <= top + height

	def draw(self, renderer, state: GameState, history: list[dict], ranking: list[dict]) -> None:
		"""Draw the current screen over the renderer's 3D scene."""
		renderer.begin_overlay()
		try:
			if self.screen == "menu":
				self._draw_menu(renderer)
			elif self.screen == "setup":
				self._draw_setup(renderer)
			elif self.screen == "history":
				self._draw_history(renderer, history, ranking)
			elif self.screen == "game":
				self._draw_hud(renderer, state)
			elif self.screen == "paused":
				self._draw_paused(renderer)
			elif self.screen == "game_over":
				self._draw_game_over(renderer, state)
		finally:
			renderer.end_overlay()

	def _draw_menu(self, renderer) -> None:
		panel = self._centered_rect(self.width // 2, self.height // 2, 430, 390)
		renderer.draw_panel(panel, (0.025, 0.045, 0.09, 0.9))
		renderer.draw_text("MINA MÁGICA", self.width // 2, 155, 40, (0.72, 0.9, 1.0), align="center")
		renderer.draw_text("Explore a caverna. Encontre os tesouros.", self.width // 2, 195, 16, (0.76, 0.81, 0.9), align="center")
		for label, center_y in (("Nova partida", self.height * 0.42), ("Histórico / Ranking", self.height * 0.52), ("Sair", self.height * 0.62)):
			renderer.draw_button(label, self._centered_rect(self.width // 2, center_y, 280, 46))

	def _draw_setup(self, renderer) -> None:
		renderer.draw_panel(self._centered_rect(self.width // 2, self.height // 2, 500, 570), (0.025, 0.045, 0.09, 0.94))
		renderer.draw_text("NOVA PARTIDA", self.width // 2, 35, 29, (0.72, 0.9, 1.0), align="center")
		renderer.draw_text("Quantidade de jogadores", self.width // 2, 171, 15, (0.82, 0.86, 0.94), align="center")
		for count, center_x in zip((2, 3, 4), self._count_centers(), strict=True):
			renderer.draw_button(str(count), self._centered_rect(center_x, 205, 76, 38), selected=count == self.player_count)
		for index, center_y in enumerate(self._name_centers()):
			value = self.names[index] or f"Nome do jogador {index + 1}"
			renderer.draw_button(value, self._centered_rect(self.width // 2, center_y, 340, 36), selected=index == self.focused_name)
		renderer.draw_text("Dificuldade", self.width // 2, 388, 15, (0.82, 0.86, 0.94), align="center")
		for difficulty, center_x, label in zip(
			(Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD),
			self._difficulty_centers(),
			("Fácil", "Média", "Difícil"),
			strict=True,
		):
			renderer.draw_button(label, self._centered_rect(center_x, 420, 108, 38), selected=difficulty is self.difficulty)
		if self.validation_message:
			renderer.draw_text(self.validation_message, self.width // 2, 465, 14, (1.0, 0.52, 0.48), align="center")
		renderer.draw_button("Começar", self._centered_rect(self.width // 2, 520, 230, 46), selected=True)
		renderer.draw_button("Voltar", self._centered_rect(self.width // 2, 574, 180, 34))

	def _draw_hud(self, renderer, state: GameState) -> None:
		if not state.players:
			return
		active = state.players[state.current_player_index]
		renderer.draw_panel((14, 14, 278, 158), (0.025, 0.045, 0.09, 0.88))
		renderer.draw_text(f"Vez de {active.name}", 28, 27, 21, active.color)
		renderer.draw_text(f"Progresso: {state.discovered_count}/60 casas", 28, 56, 15, (0.85, 0.89, 0.96))
		renderer.draw_text(f"Turnos: {state.turn_count}", 28, 80, 14, (0.72, 0.78, 0.88))
		for index, player in enumerate(sorted(state.players, key=lambda item: (-item.score, item.player_id))):
			renderer.draw_text(f"{index + 1}. {player.name}: {player.score} quilates", 28, 104 + index * 19, 13, player.color)
		renderer.draw_button("Pausar", (self.width - 126, 14, 108, 38))
		message = state.event_message or "Escolha uma casa adjacente para explorar."
		renderer.draw_panel((14, self.height - 94, min(self.width - 28, 500), 78), (0.025, 0.045, 0.09, 0.82))
		renderer.draw_text(message[:72], 28, self.height - 80, 14, (0.98, 0.83, 0.53))
		moves = sorted(self.reachable_moves)
		destinations = ", ".join(f"({row + 1},{column + 1})" for row, column in moves[:8]) or "nenhuma"
		if len(moves) > 8:
			destinations += f" e mais {len(moves) - 8}"
		renderer.draw_text(f"Destinos: {destinations}", 28, self.height - 56, 12, (0.78, 0.83, 0.91))
		renderer.draw_text("Setas + Enter: escolher  |  Arrastar: câmera  |  Roda: zoom  |  Esc: pausar", 28, self.height - 34, 12, (0.68, 0.74, 0.84))

	def _draw_paused(self, renderer) -> None:
		renderer.draw_panel(self._centered_rect(self.width // 2, self.height // 2, 390, 310), (0.025, 0.045, 0.09, 0.96))
		renderer.draw_text("JOGO PAUSADO", self.width // 2, 190, 30, (0.72, 0.9, 1.0), align="center")
		for label, center_y in (("Continuar", 260), ("Reiniciar", 320), ("Voltar ao menu", 380)):
			renderer.draw_button(label, self._centered_rect(self.width // 2, center_y, 250, 46))

	def _draw_game_over(self, renderer, state: GameState) -> None:
		winners = self._winners(state)
		title = "Empate!" if len(winners) != 1 else f"Vitória de {winners[0].name}!"
		renderer.draw_panel(self._centered_rect(self.width // 2, self.height // 2, 500, 430), (0.025, 0.045, 0.09, 0.96))
		renderer.draw_text(title, self.width // 2, 145, 30, (1.0, 0.82, 0.42), align="center")
		renderer.draw_text("Resultado final", self.width // 2, 193, 18, (0.82, 0.87, 0.95), align="center")
		for index, player in enumerate(sorted(state.players, key=lambda item: (-item.score, item.player_id))):
			renderer.draw_text(f"{index + 1}. {player.name} — {player.score} quilates", self.width // 2, 230 + index * 28, 17, player.color, align="center")
		renderer.draw_button("Jogar novamente", self._centered_rect(self.width * 0.39, 520, 220, 46))
		renderer.draw_button("Voltar ao menu", self._centered_rect(self.width * 0.66, 520, 220, 46))

	def _draw_history(self, renderer, history: list[dict], ranking: list[dict]) -> None:
		renderer.draw_panel(self._centered_rect(self.width // 2, self.height // 2, min(self.width - 28, 680), min(self.height - 34, 530)), (0.025, 0.045, 0.09, 0.94))
		renderer.draw_text("HISTÓRICO / RANKING", self.width // 2, 55, 28, (0.72, 0.9, 1.0), align="center")
		renderer.draw_text("Ranking acumulado", 95, 105, 18, (1.0, 0.82, 0.42))
		for index, entry in enumerate(ranking[:7]):
			renderer.draw_text(f"{index + 1}. {entry['name']}  ·  {entry['wins']} vitórias  ·  {entry['total_score']} quilates", 95, 138 + index * 24, 14, (0.85, 0.89, 0.96))
		renderer.draw_text("Partidas recentes", 95, 330, 18, (1.0, 0.82, 0.42))
		for index, match in enumerate(reversed(history[-6:])):
			results = ", ".join(f"{result['name']} ({result['score']})" for result in match.get("results", []))
			renderer.draw_text(f"{match.get('timestamp', '')[:10]} · {results}"[:78], 95, 362 + index * 23, 12, (0.78, 0.83, 0.91))
		if not history:
			renderer.draw_text("Ainda não há partidas registradas.", 95, 362, 14, (0.78, 0.83, 0.91))
		renderer.draw_button("Voltar", self._centered_rect(self.width // 2, self.height - 42, 190, 38))

	@staticmethod
	def _winners(state: GameState):
		if not state.players:
			return []
		best = max(player.score for player in state.players)
		return [player for player in state.players if player.score == best]

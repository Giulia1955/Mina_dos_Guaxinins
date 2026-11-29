"""OpenGL cave rendering and context-free camera/picking helpers."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
import time
from typing import ClassVar

import pygame
from OpenGL import GL, GLU

from mina.model import Cell, CellKind, GameState, TrapKind


BOARD_SIZE = 8
CELL_SIZE = 1.0
BOARD_HALF_SIZE = BOARD_SIZE * CELL_SIZE / 2
VIEW_FOV_DEGREES = 45.0
MIN_CAMERA_DISTANCE = 8.0
MAX_CAMERA_DISTANCE = 22.0
MIN_CAMERA_PITCH = 18.0
MAX_CAMERA_PITCH = 78.0
ROCK_COORDINATES = frozenset({(2, 2), (2, 5), (5, 2), (5, 5)})
TEXTURE_SIZE = 64
PointLight = tuple[int, tuple[float, float, float], tuple[float, float, float], float]


@dataclass
class CameraState:
	"""Orbit camera settings and the viewport used for screen-space picking."""

	yaw: float = 42.0
	pitch: float = 39.0
	distance: float = 14.0
	viewport_width: int = 800
	viewport_height: int = 600
	MIN_DISTANCE: ClassVar[float] = MIN_CAMERA_DISTANCE
	MAX_DISTANCE: ClassVar[float] = MAX_CAMERA_DISTANCE
	MIN_PITCH: ClassVar[float] = MIN_CAMERA_PITCH
	MAX_PITCH: ClassVar[float] = MAX_CAMERA_PITCH

	def zoom(self, amount: float) -> None:
		"""Zoom by a wheel-like amount, clamping away from clipping distances."""
		self.distance = min(
			self.MAX_DISTANCE,
			max(self.MIN_DISTANCE, self.distance - amount * 0.8),
		)

	def orbit(self, delta_yaw: float, delta_pitch: float) -> None:
		"""Rotate around the board while keeping the camera above the floor."""
		self.yaw = (self.yaw + delta_yaw * 0.45) % 360.0
		self.pitch = min(
			self.MAX_PITCH,
			max(self.MIN_PITCH, self.pitch + delta_pitch * 0.35),
		)


def _camera_ray(x: int, y: int, camera: CameraState) -> tuple[float, ...] | None:
	if camera.viewport_width <= 0 or camera.viewport_height <= 0:
		return None
	if not (0 <= x < camera.viewport_width and 0 <= y < camera.viewport_height):
		return None

	yaw = math.radians(camera.yaw)
	pitch = math.radians(camera.pitch)
	horizontal = math.cos(pitch)
	position = (
		camera.distance * horizontal * math.sin(yaw),
		camera.distance * math.sin(pitch),
		camera.distance * horizontal * math.cos(yaw),
	)
	forward = tuple(-component for component in position)
	forward_length = math.sqrt(sum(component * component for component in forward))
	forward = tuple(component / forward_length for component in forward)
	right = (math.cos(yaw), 0.0, -math.sin(yaw))
	up = (
		right[1] * forward[2] - right[2] * forward[1],
		right[2] * forward[0] - right[0] * forward[2],
		right[0] * forward[1] - right[1] * forward[0],
	)
	ndc_x = 2.0 * x / camera.viewport_width - 1.0
	ndc_y = 1.0 - 2.0 * y / camera.viewport_height
	aspect = camera.viewport_width / camera.viewport_height
	scale = math.tan(math.radians(VIEW_FOV_DEGREES) / 2.0)
	direction = tuple(
		forward[index]
		+ right[index] * ndc_x * aspect * scale
		+ up[index] * ndc_y * scale
		for index in range(3)
	)
	return position + direction


def screen_to_cell(
	x: int, y: int, camera: CameraState
) -> tuple[int, int] | None:
	"""Return the board cell under a viewport pixel, or ``None`` if not pickable."""
	ray = _camera_ray(x, y, camera)
	if ray is None:
		return None
	origin = ray[:3]
	direction = ray[3:]
	if direction[1] >= -1e-8:
		return None
	distance_to_floor = -origin[1] / direction[1]
	if distance_to_floor <= 0:
		return None
	world_x = origin[0] + distance_to_floor * direction[0]
	world_z = origin[2] + distance_to_floor * direction[2]
	row = math.floor(world_x / CELL_SIZE + BOARD_HALF_SIZE)
	column = math.floor(world_z / CELL_SIZE + BOARD_HALF_SIZE)
	if not (0 <= row < BOARD_SIZE and 0 <= column < BOARD_SIZE):
		return None
	coordinate = (row, column)
	return None if coordinate in ROCK_COORDINATES else coordinate


def _selected_cell_outline(
	state: GameState, selected_cell: tuple[int, int] | None
) -> tuple[tuple[int, int], tuple[float, float, float]] | None:
	if (
		selected_cell is None
		or selected_cell not in state.board
		or state.board[selected_cell].kind == CellKind.ROCK
		or not 0 <= state.current_player_index < len(state.players)
	):
		return None
	return selected_cell, state.players[state.current_player_index].color


def _stone_texture(seed: int) -> bytes:
	"""Generate deterministic mottled RGBA stone pixels without image assets."""
	rng = random.Random(seed)
	pixels = bytearray()
	for y in range(TEXTURE_SIZE):
		for x in range(TEXTURE_SIZE):
			grain = rng.randint(-17, 17)
			mottle = int(8 * math.sin(x * 0.21) * math.cos(y * 0.16))
			base = 76 + grain + mottle
			pixels.extend(
				(
					max(0, min(255, base - 8)),
					max(0, min(255, base - 3)),
					max(0, min(255, base + 5)),
					255,
				)
			)
	return bytes(pixels)


class Renderer:
	"""Draw a lit voxel cave into an already-active Pygame OpenGL context."""

	def __init__(self, width: int, height: int) -> None:
		surface = pygame.display.get_surface()
		if surface is None or not (surface.get_flags() & pygame.OPENGL):
			raise RuntimeError("Create a Pygame OpenGL display before Renderer.")
		self.width = max(1, width)
		self.height = max(1, height)
		self._textures: list[int] = []
		self._overlay_textures: dict[tuple[str, int, tuple[int, int, int]], tuple[int, int, int]] = {}
		self._overlay_matrix_modes: list[int] = []
		self._drag_origin: tuple[int, int] | None = None
		self._drag_last: tuple[int, int] | None = None
		self._dragged = False
		self._started_at = time.monotonic()
		self._fireflies = (
			(-3.3, 1.9, -2.7),
			(3.1, 2.3, -1.5),
			(-2.6, 2.5, 3.0),
			(2.8, 1.7, 2.8),
			(0.0, 3.0, -3.4),
		)
		self._mushrooms = ((-4.3, -2.0), (4.3, 1.8), (-1.6, 4.3))
		self._crystals = ((-4.3, 3.2), (4.3, -3.0), (0.6, -4.3))
		self._initialize_gl()
		self._floor_texture = self._upload_texture(_stone_texture(519))
		self._wall_texture = self._upload_texture(_stone_texture(1207))

	def _initialize_gl(self) -> None:
		GL.glViewport(0, 0, self.width, self.height)
		GL.glEnable(GL.GL_DEPTH_TEST)
		GL.glEnable(GL.GL_TEXTURE_2D)
		GL.glEnable(GL.GL_COLOR_MATERIAL)
		GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)
		GL.glEnable(GL.GL_BLEND)
		GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
		GL.glEnable(GL.GL_LIGHTING)
		GL.glEnable(GL.GL_NORMALIZE)
		GL.glShadeModel(GL.GL_SMOOTH)
		GL.glClearColor(0.012, 0.018, 0.035, 1.0)
		GL.glLightModelfv(GL.GL_LIGHT_MODEL_AMBIENT, (0.035, 0.04, 0.07, 1.0))
		GL.glEnable(GL.GL_LIGHT0)
		GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, (-0.35, 1.0, 0.2, 0.0))
		GL.glLightfv(GL.GL_LIGHT0, GL.GL_DIFFUSE, (0.18, 0.20, 0.28, 1.0))
		GL.glLightfv(GL.GL_LIGHT0, GL.GL_SPECULAR, (0.08, 0.09, 0.14, 1.0))
		self._point_light_count = max(
			0, min(7, int(GL.glGetIntegerv(GL.GL_MAX_LIGHTS)) - 1)
		)
		GL.glMatrixMode(GL.GL_MODELVIEW)
		GL.glLoadIdentity()

	def _upload_texture(self, pixels: bytes) -> int:
		texture = int(GL.glGenTextures(1))
		self._textures.append(texture)
		GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
		GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
		GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
		GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_REPEAT)
		GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_REPEAT)
		GL.glTexImage2D(
			GL.GL_TEXTURE_2D,
			0,
			GL.GL_RGBA,
			TEXTURE_SIZE,
			TEXTURE_SIZE,
			0,
			GL.GL_RGBA,
			GL.GL_UNSIGNED_BYTE,
			pixels,
		)
		return texture

	def resize(self, width: int, height: int, camera: CameraState) -> None:
		self.width = max(1, width)
		self.height = max(1, height)
		camera.viewport_width = self.width
		camera.viewport_height = self.height
		GL.glViewport(0, 0, self.width, self.height)

	def handle_event(self, event: pygame.event.Event, camera: CameraState) -> tuple[int, int] | None:
		"""Apply drag/wheel input; return a cell on an unmoved left-click."""
		if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
			self._drag_origin = event.pos
			self._drag_last = event.pos
			self._dragged = False
		elif event.type == pygame.MOUSEMOTION and self._drag_origin is not None:
			position = event.pos
			if self._drag_last is not None:
				dx = position[0] - self._drag_last[0]
				dy = position[1] - self._drag_last[1]
				if math.dist(position, self._drag_origin) > 3:
					self._dragged = True
				camera.orbit(dx, dy)
			self._drag_last = position
		elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
			position = event.pos
			picked = (
				screen_to_cell(*position, camera)
				if self._drag_origin is not None and not self._dragged
				else None
			)
			self._drag_origin = None
			self._drag_last = None
			self._dragged = False
			return picked
		elif event.type == pygame.MOUSEWHEEL:
			camera.zoom(event.y)
		elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
			camera.zoom(1 if event.button == 4 else -1)
		return None

	def render(
		self,
		state: GameState,
		camera: CameraState,
		selected_cell: tuple[int, int] | None = None,
	) -> None:
		"""Render cave, board, discovered objects, lighting, and avatars."""
		if (camera.viewport_width, camera.viewport_height) != (self.width, self.height):
			camera.viewport_width = self.width
			camera.viewport_height = self.height
		GL.glViewport(0, 0, self.width, self.height)
		GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
		GL.glMatrixMode(GL.GL_PROJECTION)
		GL.glLoadIdentity()
		GLU.gluPerspective(
			VIEW_FOV_DEGREES,
			self.width / self.height,
			0.1,
			70.0,
		)
		GL.glMatrixMode(GL.GL_MODELVIEW)
		GL.glLoadIdentity()
		position = self._camera_position(camera)
		GLU.gluLookAt(*position, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)
		self._configure_point_lights(state)
		self._draw_cave(camera)
		self._draw_board(state, selected_cell)
		self._draw_discovered_items(state)
		self._draw_avatars(state)
		self._draw_fireflies()

	def begin_overlay(self) -> None:
		"""Enter pixel-space drawing while preserving the 3D renderer's GL state."""
		self._overlay_matrix_modes.append(int(GL.glGetIntegerv(GL.GL_MATRIX_MODE)))
		GL.glPushAttrib(GL.GL_ALL_ATTRIB_BITS)
		GL.glDisable(GL.GL_DEPTH_TEST)
		GL.glDisable(GL.GL_LIGHTING)
		GL.glDisable(GL.GL_CULL_FACE)
		GL.glEnable(GL.GL_BLEND)
		GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
		GL.glViewport(0, 0, self.width, self.height)
		GL.glMatrixMode(GL.GL_PROJECTION)
		GL.glPushMatrix()
		GL.glLoadIdentity()
		GL.glOrtho(0, self.width, self.height, 0, -1, 1)
		GL.glMatrixMode(GL.GL_MODELVIEW)
		GL.glPushMatrix()
		GL.glLoadIdentity()

	def end_overlay(self) -> None:
		"""Restore the matrix stacks, matrix mode, and attributes saved by begin."""
		if not self._overlay_matrix_modes:
			return
		previous_mode = self._overlay_matrix_modes.pop()
		GL.glMatrixMode(GL.GL_MODELVIEW)
		GL.glPopMatrix()
		GL.glMatrixMode(GL.GL_PROJECTION)
		GL.glPopMatrix()
		GL.glMatrixMode(previous_mode)
		GL.glPopAttrib()

	def draw_panel(
		self,
		rect: tuple[int, int, int, int],
		color: tuple[float, float, float, float],
	) -> None:
		"""Draw a translucent panel in pixel coordinates during an overlay pass."""
		left, top, width, height = rect
		GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glColor4f(*color)
		GL.glBegin(GL.GL_QUADS)
		GL.glVertex2f(left, top)
		GL.glVertex2f(left + width, top)
		GL.glVertex2f(left + width, top + height)
		GL.glVertex2f(left, top + height)
		GL.glEnd()

	def draw_button(
		self,
		label: str,
		rect: tuple[int, int, int, int],
		selected: bool = False,
		disabled: bool = False,
	) -> None:
		"""Draw a readable menu button with a selected-state border."""
		left, top, width, height = rect
		background = (0.13, 0.21, 0.34, 0.94) if selected else (0.07, 0.11, 0.2, 0.91)
		if disabled:
			background = (0.08, 0.09, 0.12, 0.8)
		self.draw_panel(rect, background)
		GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glColor4f(*(0.46, 0.8, 1.0, 0.95) if selected else (0.31, 0.4, 0.56, 0.8))
		GL.glLineWidth(1.5 if selected else 1.0)
		GL.glBegin(GL.GL_LINE_LOOP)
		GL.glVertex2f(left, top)
		GL.glVertex2f(left + width, top)
		GL.glVertex2f(left + width, top + height)
		GL.glVertex2f(left, top + height)
		GL.glEnd()
		text_color = (0.52, 0.56, 0.62) if disabled else (0.92, 0.95, 1.0)
		self.draw_text(label, left + width / 2, top + height / 2, 16, text_color, align="center")

	def draw_text(
		self,
		text: str,
		x: int | float,
		y: int | float,
		size: int,
		color: tuple[float, float, float],
		align: str = "left",
	) -> None:
		"""Draw cached Pygame text as a textured quad in pixel coordinates."""
		if not text:
			return
		if not pygame.font.get_init():
			pygame.font.init()
		rgb = tuple(max(0, min(255, round(channel * 255))) for channel in color)
		key = (text, size, rgb)
		cached = self._overlay_textures.get(key)
		if cached is None:
			surface = pygame.font.Font(None, size).render(text, True, rgb)
			width, height = surface.get_size()
			texture = int(GL.glGenTextures(1))
			GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
			GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
			GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
			GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
			GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
			GL.glTexImage2D(
				GL.GL_TEXTURE_2D,
				0,
				GL.GL_RGBA,
				width,
				height,
				0,
				GL.GL_RGBA,
				GL.GL_UNSIGNED_BYTE,
				pygame.image.tostring(surface, "RGBA", True),
			)
			cached = (texture, width, height)
			self._overlay_textures[key] = cached
		texture, width, height = cached
		left = x - width / 2 if align == "center" else x - width if align == "right" else x
		top = y
		GL.glEnable(GL.GL_TEXTURE_2D)
		GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
		GL.glColor4f(1.0, 1.0, 1.0, 1.0)
		GL.glBegin(GL.GL_QUADS)
		GL.glTexCoord2f(0.0, 1.0)
		GL.glVertex2f(left, top)
		GL.glTexCoord2f(1.0, 1.0)
		GL.glVertex2f(left + width, top)
		GL.glTexCoord2f(1.0, 0.0)
		GL.glVertex2f(left + width, top + height)
		GL.glTexCoord2f(0.0, 0.0)
		GL.glVertex2f(left, top + height)
		GL.glEnd()

	@staticmethod
	def _camera_position(camera: CameraState) -> tuple[float, float, float]:
		yaw = math.radians(camera.yaw)
		pitch = math.radians(camera.pitch)
		horizontal = camera.distance * math.cos(pitch)
		return (
			horizontal * math.sin(yaw),
			camera.distance * math.sin(pitch),
			horizontal * math.cos(yaw),
		)

	@staticmethod
	def _cell_center(coordinate: tuple[int, int]) -> tuple[float, float]:
		row, column = coordinate
		return (
			(row + 0.5) * CELL_SIZE - BOARD_HALF_SIZE,
			(column + 0.5) * CELL_SIZE - BOARD_HALF_SIZE,
		)

	def _configure_point_lights(self, state: GameState) -> None:
		lantern_lights: list[PointLight] = []
		for player in state.players:
			if player.lanterns <= 0 or player.position not in state.board:
				continue
			center_x, center_z = self._cell_center(player.position)
			lantern_factor = min(1.0 + 0.3 * (player.lanterns - 1), 1.9)
			lantern_lights.append(
				(0, (center_x, 1.0, center_z), (1.0, 0.60, 0.22), lantern_factor)
			)
		crystal_lights: list[PointLight] = []
		for x, z in self._crystals:
			crystal_lights.append((1, (x, 0.75, z), (0.20, 0.65, 1.0), 0.72))
		mushroom_lights: list[PointLight] = []
		for x, z in self._mushrooms:
			mushroom_lights.append((1, (x, 0.65, z), (0.45, 0.22, 1.0), 0.65))
		now = time.monotonic() - self._started_at
		firefly_lights: list[PointLight] = []
		for index, (x, y, z) in enumerate(self._fireflies):
			phase = now * 1.35 + index * 1.7
			firefly_lights.append(
				(
					2,
					(x + math.sin(phase) * 0.4, y + math.sin(phase * 0.7) * 0.22, z + math.cos(phase) * 0.4),
					(0.48, 0.9, 0.52),
					0.45,
				)
			)
		lights = lantern_lights[: self._point_light_count]
		light_groups = (crystal_lights, mushroom_lights, firefly_lights)
		while len(lights) < self._point_light_count and any(light_groups):
			for group in light_groups:
				if group and len(lights) < self._point_light_count:
					lights.append(group.pop(0))
		for index in range(self._point_light_count):
			light_id = GL.GL_LIGHT1 + index
			if index >= len(lights):
				GL.glDisable(light_id)
				continue
			_, (x, y, z), color, intensity = lights[index]
			GL.glEnable(light_id)
			GL.glLightfv(light_id, GL.GL_POSITION, (x, y, z, 1.0))
			GL.glLightfv(
				light_id,
				GL.GL_DIFFUSE,
				(color[0] * intensity, color[1] * intensity, color[2] * intensity, 1.0),
			)
			GL.glLightfv(light_id, GL.GL_SPECULAR, (0.12, 0.12, 0.16, 1.0))
			GL.glLightf(light_id, GL.GL_CONSTANT_ATTENUATION, 1.0)
			GL.glLightf(light_id, GL.GL_LINEAR_ATTENUATION, 0.09 if intensity > 0.6 else 0.14)
			GL.glLightf(light_id, GL.GL_QUADRATIC_ATTENUATION, 0.018)

	def _draw_cave(self, camera: CameraState) -> None:
		GL.glEnable(GL.GL_TEXTURE_2D)
		camera_position = self._camera_position(camera)
		if camera_position[0] >= 0:
			self._draw_box(-4.42, 3.0, 0.0, 0.55, 6.0, 9.2, (0.58, 0.62, 0.72), self._wall_texture)
		else:
			self._draw_box(4.42, 3.0, 0.0, 0.55, 6.0, 9.2, (0.52, 0.58, 0.7), self._wall_texture)
		if camera_position[2] >= 0:
			self._draw_box(0.0, 3.0, -4.42, 8.3, 6.0, 0.55, (0.54, 0.58, 0.68), self._wall_texture)
		else:
			self._draw_box(0.0, 3.0, 4.42, 8.3, 6.0, 0.55, (0.48, 0.55, 0.66), self._wall_texture)
		# Keep a dark stone roof ring but leave the board's orbit-camera sightline open.
		if camera_position[2] >= 0:
			self._draw_box(0.0, 6.0, -4.45, 9.2, 0.45, 0.45, (0.48, 0.53, 0.64), self._wall_texture)
		else:
			self._draw_box(0.0, 6.0, 4.45, 9.2, 0.45, 0.45, (0.48, 0.53, 0.64), self._wall_texture)
		if camera_position[0] >= 0:
			self._draw_box(-4.45, 6.0, 0.0, 0.45, 0.45, 8.5, (0.48, 0.53, 0.64), self._wall_texture)
		else:
			self._draw_box(4.45, 6.0, 0.0, 0.45, 0.45, 8.5, (0.48, 0.53, 0.64), self._wall_texture)
		GL.glDisable(GL.GL_TEXTURE_2D)
		for index, (x, z) in enumerate(
			((-3.3, -3.1), (-1.4, -3.7), (1.9, -3.4), (3.1, 0.2), (-3.5, 1.4), (2.1, 3.4))
		):
			self._draw_stalactite(x, 5.76, z, 0.20 + (index % 3) * 0.055, 0.9 + (index % 2) * 0.45)
		for x, z in self._mushrooms:
			self._draw_mushroom(x, z)
		for x, z in self._crystals:
			self._draw_crystal(x, 0.0, z, 0.45)

	def _draw_board(
		self, state: GameState, selected_cell: tuple[int, int] | None = None
	) -> None:
		GL.glEnable(GL.GL_TEXTURE_2D)
		GL.glBindTexture(GL.GL_TEXTURE_2D, self._floor_texture)
		lantern_positions = [
			player.position
			for player in state.players
			if player.lanterns > 0 and player.position in state.board
		]
		for coordinate, cell in state.board.items():
			center_x, center_z = self._cell_center(coordinate)
			light_bonus = any(
				abs(coordinate[0] - source[0]) + abs(coordinate[1] - source[1]) <= 2
				for source in lantern_positions
			)
			if cell.kind is CellKind.ROCK:
				color = (0.17, 0.19, 0.25)
			else:
				brightness = 1.24 if light_bonus else (0.82 if cell.visited_by else 0.68)
				color = (brightness, brightness * 0.96, brightness * 0.84)
			self._draw_quad(center_x, 0.015, center_z, 0.94, color, self._floor_texture)
			if cell.kind is CellKind.ROCK:
				self._draw_rock(center_x, center_z)
			elif cell.visited_by is not None:
				player = next(
					(player for player in state.players if player.player_id == cell.visited_by),
					None,
				)
				if player is not None:
					self._draw_cell_outline(center_x, center_z, player.color)
		GL.glDisable(GL.GL_TEXTURE_2D)
		selection_outline = _selected_cell_outline(state, selected_cell)
		if selection_outline is not None:
			coordinate, color = selection_outline
			center_x, center_z = self._cell_center(coordinate)
			self._draw_cell_outline(center_x, center_z, color)

	def _draw_discovered_items(self, state: GameState) -> None:
		for coordinate, cell in state.board.items():
			if not cell.revealed or cell.kind in (CellKind.EMPTY, CellKind.ROCK):
				continue
			x, z = self._cell_center(coordinate)
			self._draw_item(cell, x, z)

	def _draw_item(self, cell: Cell, x: float, z: float) -> None:
		GL.glPushMatrix()
		GL.glTranslatef(x, 0.12, z)
		if cell.kind is CellKind.DIAMOND:
			self._draw_octahedron(0.27, (0.15, 0.88, 1.0))
		elif cell.kind is CellKind.CLUE:
			self._draw_box(0.0, 0.17, 0.0, 0.36, 0.34, 0.12, (0.83, 0.44, 1.0))
			self._draw_box(0.0, 0.19, 0.08, 0.22, 0.04, 0.025, (1.0, 0.82, 0.36))
		elif cell.kind is CellKind.LANTERN:
			self._set_emission((0.55, 0.28, 0.04))
			self._draw_box(0.0, 0.21, 0.0, 0.25, 0.31, 0.2, (1.0, 0.68, 0.12))
			self._draw_box(0.0, 0.42, 0.0, 0.28, 0.045, 0.23, (0.38, 0.23, 0.10))
			self._draw_box(0.0, 0.49, 0.0, 0.19, 0.04, 0.17, (0.38, 0.23, 0.10))
			self._set_emission((0.0, 0.0, 0.0))
		elif cell.kind is CellKind.TRAP and isinstance(cell.payload, TrapKind):
			self._draw_trap(cell.payload)
		GL.glPopMatrix()

	def _draw_trap(self, trap: TrapKind) -> None:
		if trap is TrapKind.WEB:
			GL.glDisable(GL.GL_TEXTURE_2D)
			GL.glLineWidth(2.0)
			GL.glColor3f(0.83, 0.78, 0.92)
			GL.glBegin(GL.GL_LINES)
			for offset in (-0.25, -0.13, 0.0, 0.13, 0.25):
				GL.glVertex3f(offset, 0.3, -0.27)
				GL.glVertex3f(-offset, 0.3, 0.27)
				GL.glVertex3f(-0.27, 0.3, offset)
				GL.glVertex3f(0.27, 0.3, -offset)
			GL.glEnd()
			GL.glEnable(GL.GL_TEXTURE_2D)
		elif trap is TrapKind.LAVA:
			self._set_emission((0.45, 0.06, 0.0))
			self._draw_octahedron(0.31, (1.0, 0.22, 0.035))
			self._set_emission((0.0, 0.0, 0.0))
		else:
			color = (0.37, 0.41, 0.47) if trap is TrapKind.THIEF else (0.24, 0.29, 0.36)
			size = 0.31 if trap is TrapKind.THIEF else 0.39
			self._draw_box(0.0, 0.19, 0.0, size, size * 0.72, size * 0.72, color)
			self._draw_box(0.0, 0.39, 0.0, size * 0.58, size * 0.48, size * 0.58, color)
			for ear_x in (-size * 0.24, size * 0.24):
				self._draw_box(ear_x, 0.66 * size + 0.14, 0.0, 0.11, 0.13, 0.11, color)
			self._draw_box(0.0, 0.4, size * 0.3, size * 0.48, 0.12, 0.045, (0.035, 0.04, 0.07))

	def _draw_avatars(self, state: GameState) -> None:
		for player in state.players:
			if player.position not in state.board:
				continue
			cell = state.board[player.position]
			if cell.kind is CellKind.ROCK:
				continue
			x, z = self._cell_center(player.position)
			red, green, blue = player.color
			GL.glPushMatrix()
			GL.glTranslatef(x, 0.08, z)
			self._draw_box(0.0, 0.34, 0.0, 0.34, 0.48, 0.26, (red, green, blue))
			self._draw_box(0.0, 0.69, 0.015, 0.28, 0.27, 0.25, (0.76, 0.62, 0.48))
			self._draw_box(-0.19, 0.34, 0.0, 0.1, 0.38, 0.12, (red * 0.8, green * 0.8, blue * 0.8))
			self._draw_box(0.19, 0.34, 0.0, 0.1, 0.38, 0.12, (red * 0.8, green * 0.8, blue * 0.8))
			self._draw_box(-0.09, 0.08, 0.0, 0.12, 0.18, 0.15, (0.16, 0.12, 0.15))
			self._draw_box(0.09, 0.08, 0.0, 0.12, 0.18, 0.15, (0.16, 0.12, 0.15))
			GL.glPopMatrix()

	def _draw_fireflies(self) -> None:
		GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glDisable(GL.GL_LIGHTING)
		GL.glPointSize(7.0)
		GL.glBegin(GL.GL_POINTS)
		now = time.monotonic() - self._started_at
		for index, (x, y, z) in enumerate(self._fireflies):
			phase = now * 1.35 + index * 1.7
			pulse = 0.65 + 0.35 * math.sin(now * 3.0 + index)
			GL.glColor3f(0.55 * pulse, 1.0 * pulse, 0.54 * pulse)
			GL.glVertex3f(
				x + math.sin(phase) * 0.4,
				y + math.sin(phase * 0.7) * 0.22,
				z + math.cos(phase) * 0.4,
			)
		GL.glEnd()
		GL.glEnable(GL.GL_LIGHTING)
		GL.glEnable(GL.GL_TEXTURE_2D)

	def _draw_mushroom(self, x: float, z: float) -> None:
		GL.glPushMatrix()
		GL.glTranslatef(x, 0.0, z)
		self._draw_box(0.0, 0.25, 0.0, 0.16, 0.48, 0.16, (0.65, 0.58, 0.53))
		self._set_emission((0.18, 0.03, 0.42))
		self._draw_box(0.0, 0.53, 0.0, 0.46, 0.22, 0.42, (0.55, 0.2, 0.88))
		self._draw_box(0.0, 0.42, 0.0, 0.36, 0.06, 0.34, (0.7, 0.33, 1.0))
		self._set_emission((0.0, 0.0, 0.0))
		GL.glPopMatrix()

	def _draw_crystal(self, x: float, y: float, z: float, height: float) -> None:
		GL.glPushMatrix()
		GL.glTranslatef(x, y, z)
		self._set_emission((0.02, 0.16, 0.34))
		self._draw_octahedron(height, (0.12, 0.55, 0.95))
		self._set_emission((0.0, 0.0, 0.0))
		GL.glPopMatrix()

	def _draw_stalactite(self, x: float, top: float, z: float, radius: float, length: float) -> None:
		GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glColor3f(0.32, 0.37, 0.47)
		GL.glBegin(GL.GL_TRIANGLES)
		for index in range(6):
			angle_a = math.tau * index / 6
			angle_b = math.tau * (index + 1) / 6
			a = (x + radius * math.cos(angle_a), top, z + radius * math.sin(angle_a))
			b = (x + radius * math.cos(angle_b), top, z + radius * math.sin(angle_b))
			point = (x + radius * 0.1, top - length, z)
			GL.glVertex3f(*a)
			GL.glVertex3f(*b)
			GL.glVertex3f(*point)
		GL.glEnd()
		GL.glEnable(GL.GL_TEXTURE_2D)

	@staticmethod
	def _draw_cell_outline(x: float, z: float, color: tuple[float, float, float]) -> None:
		GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glDisable(GL.GL_LIGHTING)
		GL.glLineWidth(2.2)
		GL.glColor3f(*color)
		GL.glBegin(GL.GL_LINE_LOOP)
		for dx, dz in ((-0.46, -0.46), (0.46, -0.46), (0.46, 0.46), (-0.46, 0.46)):
			GL.glVertex3f(x + dx, 0.045, z + dz)
		GL.glEnd()
		GL.glEnable(GL.GL_LIGHTING)
		GL.glEnable(GL.GL_TEXTURE_2D)

	@staticmethod
	def _set_emission(color: tuple[float, float, float]) -> None:
		GL.glMaterialfv(GL.GL_FRONT_AND_BACK, GL.GL_EMISSION, (*color, 1.0))

	@staticmethod
	def _draw_quad(
		x: float,
		y: float,
		z: float,
		size: float,
		color: tuple[float, float, float],
		texture: int,
	) -> None:
		half = size / 2
		GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
		GL.glColor3f(*color)
		GL.glBegin(GL.GL_QUADS)
		GL.glNormal3f(0.0, 1.0, 0.0)
		for u, v, px, pz in (
			(0.0, 0.0, -half, -half),
			(1.0, 0.0, half, -half),
			(1.0, 1.0, half, half),
			(0.0, 1.0, -half, half),
		):
			GL.glTexCoord2f(u, v)
			GL.glVertex3f(x + px, y, z + pz)
		GL.glEnd()

	@staticmethod
	def _draw_box(
		x: float,
		y: float,
		z: float,
		size_x: float,
		size_y: float,
		size_z: float,
		color: tuple[float, float, float],
		texture: int | None = None,
	) -> None:
		hx, hy, hz = size_x / 2, size_y / 2, size_z / 2
		faces = (
			((0, 0, 1), ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz))),
			((0, 0, -1), ((hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz))),
			((1, 0, 0), ((hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz))),
			((-1, 0, 0), ((-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz))),
			((0, 1, 0), ((-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz))),
			((0, -1, 0), ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz))),
		)
		if texture is not None:
			GL.glEnable(GL.GL_TEXTURE_2D)
			GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
		else:
			GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glColor3f(*color)
		GL.glBegin(GL.GL_QUADS)
		for normal, vertices in faces:
			GL.glNormal3f(*normal)
			for (u, v), (vx, vy, vz) in zip(
				((0, 0), (1, 0), (1, 1), (0, 1)), vertices, strict=True
			):
				GL.glTexCoord2f(u, v)
				GL.glVertex3f(x + vx, y + vy, z + vz)
		GL.glEnd()
		if texture is None:
			GL.glEnable(GL.GL_TEXTURE_2D)

	@staticmethod
	def _draw_rock(x: float, z: float) -> None:
		GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glColor3f(0.19, 0.22, 0.3)
		GL.glPushMatrix()
		GL.glTranslatef(x, 0.22, z)
		GL.glScalef(1.0, 0.7, 1.0)
		GL.glBegin(GL.GL_QUADS)
		# A stepped, faceted block reads as a blocked boulder at board scale.
		for normal, vertices in (
			((0, 1, 0), ((-0.34, 0.34, -0.28), (0.28, 0.34, -0.34), (0.35, 0.34, 0.25), (-0.24, 0.34, 0.34))),
			((0, 0, 1), ((-0.34, -0.3, 0.28), (-0.24, 0.34, 0.34), (0.35, 0.34, 0.25), (0.3, -0.3, 0.28))),
			((0, 0, -1), ((0.3, -0.3, -0.28), (0.35, 0.34, -0.25), (-0.24, 0.34, -0.34), (-0.34, -0.3, -0.28))),
			((1, 0, 0), ((0.3, -0.3, 0.28), (0.35, 0.34, 0.25), (0.35, 0.34, -0.25), (0.3, -0.3, -0.28))),
			((-1, 0, 0), ((-0.34, -0.3, -0.28), (-0.24, 0.34, -0.34), (-0.24, 0.34, 0.34), (-0.34, -0.3, 0.28))),
		):
			GL.glNormal3f(*normal)
			for vertex in vertices:
				GL.glVertex3f(*vertex)
		GL.glEnd()
		GL.glPopMatrix()
		GL.glEnable(GL.GL_TEXTURE_2D)

	@staticmethod
	def _draw_octahedron(size: float, color: tuple[float, float, float]) -> None:
		GL.glDisable(GL.GL_TEXTURE_2D)
		GL.glColor3f(*color)
		top = (0.0, size, 0.0)
		bottom = (0.0, -size, 0.0)
		ring = ((size * 0.7, 0.0, 0.0), (0.0, 0.0, size * 0.7), (-size * 0.7, 0.0, 0.0), (0.0, 0.0, -size * 0.7))
		GL.glBegin(GL.GL_TRIANGLES)
		for index, first in enumerate(ring):
			second = ring[(index + 1) % len(ring)]
			for tip in (top, bottom):
				GL.glNormal3f(*tip)
				GL.glVertex3f(*tip)
				GL.glVertex3f(*first)
				GL.glVertex3f(*second)
		GL.glEnd()
		GL.glEnable(GL.GL_TEXTURE_2D)

	def close(self) -> None:
		"""Release textures while the owning OpenGL context is still active."""
		textures = [*self._textures, *(texture for texture, _, _ in self._overlay_textures.values())]
		if textures:
			GL.glDeleteTextures(textures)
		self._textures.clear()
		self._overlay_textures.clear()

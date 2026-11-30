from types import SimpleNamespace

import pygame

from mina import renderer as renderer_module
from mina.model import Cell, CellKind, Difficulty, GameState, Player
from mina.renderer import CameraState, Renderer, _selected_cell_outline, _triangle_normal, screen_to_cell


def test_zoom_stays_within_camera_distance_bounds() -> None:
	camera = CameraState()

	camera.zoom(10_000)
	assert camera.distance == camera.MIN_DISTANCE

	camera.zoom(-10_000)
	assert camera.distance == camera.MAX_DISTANCE


def test_orbit_clamps_pitch_without_flipping_camera() -> None:
	camera = CameraState()

	camera.orbit(0, -10_000)
	assert camera.pitch == camera.MIN_PITCH

	camera.orbit(0, 10_000)
	assert camera.pitch == camera.MAX_PITCH


def test_screen_to_cell_rejects_points_outside_viewport() -> None:
	camera = CameraState(viewport_width=800, viewport_height=600)

	assert screen_to_cell(-1, 300, camera) is None
	assert screen_to_cell(800, 300, camera) is None
	assert screen_to_cell(400, -1, camera) is None
	assert screen_to_cell(400, 600, camera) is None


def test_screen_to_cell_maps_view_center_to_board_center() -> None:
	camera = CameraState(viewport_width=800, viewport_height=600)

	assert screen_to_cell(400, 300, camera) == (4, 4)


def test_screen_to_cell_respects_row_axis_under_camera_projection() -> None:
	camera = CameraState(
		yaw=0,
		pitch=45,
		distance=14,
		viewport_width=800,
		viewport_height=600,
	)

	assert screen_to_cell(600, 300, camera) == (7, 4)


def test_screen_to_cell_maps_vertical_positions_in_camera_up_direction() -> None:
	camera = CameraState(
		yaw=0,
		pitch=45,
		distance=14,
		viewport_width=800,
		viewport_height=600,
	)

	assert screen_to_cell(400, 250, camera) == (4, 2)
	assert screen_to_cell(400, 350, camera) == (4, 5)


def test_selected_cell_outline_uses_active_players_color() -> None:
	coordinate = (3, 4)
	players = [
		Player(player_id=1, name="Red", color=(0.9, 0.1, 0.1), position=(1, 1)),
		Player(player_id=2, name="Blue", color=(0.1, 0.3, 0.9), position=coordinate),
	]
	state = GameState(
		players=players,
		board={coordinate: Cell(kind=CellKind.EMPTY)},
		difficulty=Difficulty.EASY,
		current_player_index=1,
	)

	assert _selected_cell_outline(state, coordinate) == (
		coordinate,
		(0.1, 0.3, 0.9),
	)


def test_selected_cell_outline_rejects_coordinates_outside_board() -> None:
	state = GameState(
		players=[Player(player_id=1, name="Red", color=(0.9, 0.1, 0.1), position=(1, 1))],
		board={(1, 1): Cell(kind=CellKind.EMPTY)},
		difficulty=Difficulty.EASY,
	)

	assert _selected_cell_outline(state, (7, 7)) is None


def test_selected_cell_outline_rejects_rock_cells() -> None:
	coordinate = (2, 2)
	state = GameState(
		players=[Player(player_id=1, name="Red", color=(0.9, 0.1, 0.1), position=(1, 1))],
		board={coordinate: Cell(kind=CellKind.ROCK)},
		difficulty=Difficulty.EASY,
	)

	assert _selected_cell_outline(state, coordinate) is None


def test_triangle_normal_returns_unit_vector() -> None:
	nx, ny, nz = _triangle_normal((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
	assert (round(nx, 6), round(ny, 6), round(nz, 6)) == (0.0, 0.0, 1.0)


def test_renderer_renders_skybox_before_scene_and_manages_highlights(monkeypatch) -> None:
	calls: list[tuple[str, object]] = []
	next_tex = [1]

	class FakeGL:
		GL_FALSE = False
		GL_TRUE = True
		GL_DEPTH_TEST = 1
		GL_TEXTURE_2D = 2
		GL_COLOR_MATERIAL = 3
		GL_FRONT_AND_BACK = 4
		GL_AMBIENT_AND_DIFFUSE = 5
		GL_BLEND = 6
		GL_SRC_ALPHA = 7
		GL_ONE_MINUS_SRC_ALPHA = 8
		GL_LIGHTING = 9
		GL_NORMALIZE = 10
		GL_SMOOTH = 11
		GL_LIGHT_MODEL_AMBIENT = 12
		GL_LIGHT_MODEL_LOCAL_VIEWER = 44
		GL_SHININESS = 45
		GL_LIGHT0 = 13
		GL_LIGHT1 = 14
		GL_POSITION = 15
		GL_DIFFUSE = 16
		GL_SPECULAR = 17
		GL_MAX_LIGHTS = 18
		GL_MODELVIEW = 19
		GL_PROJECTION = 20
		GL_TEXTURE_WRAP_S = 21
		GL_TEXTURE_WRAP_T = 22
		GL_CLAMP_TO_EDGE = 23
		GL_REPEAT = 24
		GL_TEXTURE_MAG_FILTER = 25
		GL_TEXTURE_MIN_FILTER = 26
		GL_LINEAR = 27
		GL_LINEAR_MIPMAP_LINEAR = 28
		GL_RGBA = 29
		GL_UNSIGNED_BYTE = 30
		GL_COLOR_BUFFER_BIT = 31
		GL_DEPTH_BUFFER_BIT = 32
		GL_ENABLE_BIT = 33
		GL_CURRENT_BIT = 34
		GL_QUADS = 35
		GL_TRIANGLES = 36
		GL_LINES = 37
		GL_LINE_LOOP = 38
		GL_POINTS = 39
		GL_EMISSION = 40
		GL_CONSTANT_ATTENUATION = 41
		GL_LINEAR_ATTENUATION = 42
		GL_QUADRATIC_ATTENUATION = 43

		def __getattr__(self, name):
			if name == "glGenTextures":
				def _gen(count):
					tex = next_tex[0]
					next_tex[0] += count
					return tex
				return _gen
			if name == "glGetIntegerv":
				return lambda _param: 8
			if name == "glDepthMask":
				return lambda flag: calls.append(("glDepthMask", flag))
			if name == "glBindTexture":
				return lambda _target, tex: calls.append(("glBindTexture", tex))
			return lambda *_args, **_kwargs: None

	class FakeGLU:
		@staticmethod
		def gluPerspective(*_args):
			return None

		@staticmethod
		def gluLookAt(*_args):
			return None

		@staticmethod
		def gluBuild2DMipmaps(*_args):
			return 0

	monkeypatch.setattr(renderer_module, "GL", FakeGL())
	monkeypatch.setattr(renderer_module, "GLU", FakeGLU())
	monkeypatch.setattr(
		pygame.display,
		"get_surface",
		lambda: SimpleNamespace(get_flags=lambda: pygame.OPENGL),
	)

	renderer = Renderer(800, 600)
	assert len(renderer._skybox_textures) == 6
	skybox_ids = set(renderer._skybox_textures.values())

	state = GameState(
		players=[Player(player_id=1, name="Luna", color=(1.0, 0.0, 0.0), position=(0, 0))],
		board={(0, 0): Cell(CellKind.DIAMOND, 4, revealed=True, visited_by=1)},
		difficulty=Difficulty.EASY,
	)
	renderer.set_board_highlights({(0, 1)}, hovered_cell=(0, 1))
	calls.clear()
	renderer.render(state, CameraState(), selected_cell=(0, 1))

	depth_masks = [val for kind, val in calls if kind == "glDepthMask"]
	assert depth_masks[:2] == [False, True]
	bound_textures = [val for kind, val in calls if kind == "glBindTexture"]
	assert skybox_ids.issubset(set(bound_textures[:6]))

	renderer.close()
	assert renderer._textures == []
	assert renderer._skybox_textures == {}
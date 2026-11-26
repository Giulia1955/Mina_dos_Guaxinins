from mina.model import Cell, CellKind, Difficulty, GameState, Player
from mina.renderer import CameraState, _selected_cell_outline, screen_to_cell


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
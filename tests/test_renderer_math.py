from mina.renderer import CameraState, screen_to_cell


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
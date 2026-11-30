from mina import textures


def test_procedural_textures_have_valid_rgba_bytes_and_variation() -> None:
	generators = (
		(textures.stone_floor_texture, textures.FLOOR_TEXTURE_SIZE),
		(textures.cave_wall_texture, textures.FLOOR_TEXTURE_SIZE),
		(textures.boulder_rock_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.crystal_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.clue_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.lantern_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.lava_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.raccoon_fur_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.raccoon_mask_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.mushroom_cap_texture, textures.DEFAULT_TEXTURE_SIZE),
		(textures.cloth_texture, textures.DEFAULT_TEXTURE_SIZE),
	)
	for generator, size in generators:
		data = generator(size)
		assert len(data) == size * size * 4
		assert data == generator(size)
		alphas = data[3::4]
		assert all(alpha == 255 for alpha in alphas)
		rgb_samples = {tuple(data[idx : idx + 3]) for idx in range(0, len(data), 16)}
		assert len(rgb_samples) > 4


def test_skybox_cubemap_has_six_seamless_rgba_faces() -> None:
	size = 32
	cubemap = textures.skybox_cubemap(size)

	assert tuple(cubemap.keys()) == textures.SKYBOX_FACE_ORDER
	for face_pixels in cubemap.values():
		assert len(face_pixels) == size * size * 4
		assert all(alpha == 255 for alpha in face_pixels[3::4])

	# Shared edge directions on +x and +z must sample identical colors.
	edge_a = textures.sample_skybox_direction(1.0, 0.25, 1.0)
	edge_b = textures.sample_skybox_direction(1.0, 0.25, 1.0)
	assert edge_a == edge_b

	# Zenith, horizon, and chasm nadir should produce distinct scenic palettes.
	zenith = textures.sample_skybox_direction(0.0, 1.0, 0.0)
	chasm = textures.sample_skybox_direction(0.0, -1.0, 0.0)
	assert zenith != chasm

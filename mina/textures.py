"""Procedural RGBA textures and seamless cubemap skybox generation."""

from __future__ import annotations

import math

DEFAULT_TEXTURE_SIZE = 128
FLOOR_TEXTURE_SIZE = 256
SKYBOX_TEXTURE_SIZE = 128

SKYBOX_FACE_ORDER: tuple[str, ...] = ("+x", "-x", "+y", "-y", "+z", "-z")


def _clamp_byte(value: float) -> int:
	if value <= 0.0:
		return 0
	if value >= 255.0:
		return 255
	return int(value)


def _hash2(ix: int, iy: int, seed: int) -> float:
	n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
	n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
	return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def _hash3(ix: int, iy: int, iz: int, seed: int) -> float:
	n = (
		ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 1442695041
	) & 0xFFFFFFFF
	n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
	return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def _value_noise_periodic(
	u: float, v: float, period: int, seed: int
) -> float:
	x = u * period
	y = v * period
	x0 = int(math.floor(x))
	y0 = int(math.floor(y))
	fx = x - x0
	fy = y - y0
	sx = fx * fx * (3.0 - 2.0 * fx)
	sy = fy * fy * (3.0 - 2.0 * fy)
	x0m = x0 % period
	y0m = y0 % period
	x1m = (x0m + 1) % period
	y1m = (y0m + 1) % period
	v00 = _hash2(x0m, y0m, seed)
	v10 = _hash2(x1m, y0m, seed)
	v01 = _hash2(x0m, y1m, seed)
	v11 = _hash2(x1m, y1m, seed)
	nx0 = v00 + (v10 - v00) * sx
	nx1 = v01 + (v11 - v01) * sx
	return nx0 + (nx1 - nx0) * sy


def _fbm_periodic(u: float, v: float, base_period: int, seed: int) -> float:
	n1 = _value_noise_periodic(u, v, base_period, seed)
	n2 = _value_noise_periodic(u, v, base_period * 2, seed + 17)
	n3 = _value_noise_periodic(u, v, base_period * 4, seed + 53)
	return n1 * 0.56 + n2 * 0.30 + n3 * 0.14


def stone_floor_texture(size: int = FLOOR_TEXTURE_SIZE, seed: int = 519) -> bytes:
	"""Generate a carved mine-tile stone texture with 3D bevel, cracks, and quartz."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		edge_y = min(v, 1.0 - v)
		for px in range(size):
			u = px * inv
			edge = min(min(u, 1.0 - u), edge_y)
			noise = _fbm_periodic(u, v, 6, seed)
			fine = _hash2(px, py, seed + 101)
			crack_wave = abs(
				math.sin((u * 3.1 + noise * 1.6) * math.pi)
				* math.cos((v * 2.9 - noise * 1.3) * math.pi)
			)
			crack = 1.0 if crack_wave > 0.05 else 0.62
			# Directional bevel lighting: top/left edge catches light, bottom/right shades.
			bevel = 1.0
			if edge < 0.042:
				bevel = 0.40 + 0.55 * (edge / 0.042)
			elif edge < 0.095:
				top_left = (u < 0.1 or v > 0.9)
				bottom_right = (u > 0.9 or v < 0.1)
				if top_left and not bottom_right:
					bevel = 1.24
				elif bottom_right and not top_left:
					bevel = 0.84
				else:
					bevel = 1.10
			mineral_vein = max(0.0, 1.0 - abs(u * 1.4 - v + (noise - 0.5) * 0.4) * 18.0)
			sparkle = 36.0 if fine > 0.991 else 0.0
			base = (94.0 + noise * 64.0 + (fine - 0.5) * 16.0) * crack * bevel + sparkle
			pixels[idx] = _clamp_byte(base - 6.0 + mineral_vein * 14.0)
			pixels[idx + 1] = _clamp_byte(base + 1.0 + mineral_vein * 24.0)
			pixels[idx + 2] = _clamp_byte(base + 16.0 + mineral_vein * 38.0)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def cave_wall_texture(size: int = FLOOR_TEXTURE_SIZE, seed: int = 1207) -> bytes:
	"""Generate stratified cavern rock with deep crevices and subtle glowing ore veins."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		for px in range(size):
			u = px * inv
			fbm = _fbm_periodic(u, v, 5, seed)
			strata = math.sin((v * 9.0 + fbm * 2.4) * math.tau) * 0.5 + 0.5
			crevice = 0.66 + 0.34 * abs(math.sin((u * 4.0 + v * 2.0 + fbm * 1.8) * math.pi))
			ore = max(0.0, 1.0 - abs(math.sin((u * 2.0 + v * 3.0 + fbm * 1.5) * math.pi)) * 20.0)
			mineral = 32.0 if _hash2(px, py, seed + 77) > 0.990 else 0.0
			base = (76.0 + fbm * 62.0 + strata * 28.0) * crevice + mineral
			pixels[idx] = _clamp_byte(base - 4.0 + ore * 18.0)
			pixels[idx + 1] = _clamp_byte(base + 4.0 + ore * 52.0)
			pixels[idx + 2] = _clamp_byte(base + 18.0 + ore * 92.0)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def boulder_rock_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 77) -> bytes:
	"""Generate fractured granite boulder texture with damp moss and mineral flecks."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		for px in range(size):
			u = px * inv
			fbm = _fbm_periodic(u, v, 6, seed)
			ridge = abs(math.sin((u * 3.0 - v * 2.0 + fbm * 1.9) * math.pi))
			moss = max(0.0, _value_noise_periodic(u, v, 4, seed + 99) - 0.52) * 2.4
			speck = 24.0 if _hash2(px, py, seed + 23) > 0.985 else 0.0
			base = (88.0 + fbm * 74.0) * (0.76 + 0.24 * ridge) + speck
			pixels[idx] = _clamp_byte(base - 8.0 - moss * 18.0)
			pixels[idx + 1] = _clamp_byte(base + 4.0 + moss * 42.0)
			pixels[idx + 2] = _clamp_byte(base + 18.0 - moss * 6.0)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def crystal_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 311) -> bytes:
	"""Generate high-contrast faceted gemstone texture with prism highlights."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		for px in range(size):
			u = px * inv
			facet_a = abs(math.sin((u * 3.0 + v * 2.0) * math.pi))
			facet_b = abs(math.cos((u * 2.0 - v * 4.0) * math.pi))
			prism = max(0.0, 1.0 - abs(u - v * 0.8 - 0.1) * 9.0)
			sheen = 0.62 + 0.38 * (facet_a * 0.58 + facet_b * 0.42)
			edge = 1.24 if min(u, 1.0 - u, v, 1.0 - v) <= 0.06 else 1.0
			sparkle = 58.0 if _hash2(px, py, seed) > 0.982 else 0.0
			r = 165.0 * sheen * edge + prism * 55.0 + sparkle
			g = 232.0 * sheen * edge + prism * 42.0 + sparkle
			b = 255.0 * min(1.0, sheen * edge + 0.16)
			pixels[idx] = _clamp_byte(r)
			pixels[idx + 1] = _clamp_byte(g)
			pixels[idx + 2] = _clamp_byte(b)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def clue_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 409) -> bytes:
	"""Generate an arcane rune tablet with gold frame, corner rivets, and gem glyph."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		dy = abs(v - 0.5)
		for px in range(size):
			u = px * inv
			dx = abs(u - 0.5)
			noise = _fbm_periodic(u, v, 5, seed)
			outer_border = max(dx, dy) > 0.41
			inner_line = 0.34 < max(dx, dy) < 0.365
			diamond_glyph = abs(dx + dy - 0.23) < 0.032 or (dx < 0.055 and dy < 0.055)
			cross_hair = (dx < 0.015 and dy < 0.30) or (dy < 0.015 and dx < 0.30)
			if outer_border or diamond_glyph or inner_line:
				r, g, b = 252.0, 212.0, 102.0
			elif cross_hair:
				r, g, b = 195.0, 145.0, 245.0
			else:
				base = 112.0 + noise * 64.0
				r, g, b = base + 46.0, base - 14.0, base + 84.0
			pixels[idx] = _clamp_byte(r)
			pixels[idx + 1] = _clamp_byte(g)
			pixels[idx + 2] = _clamp_byte(b)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def lantern_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 503) -> bytes:
	"""Generate warm glowing lantern glass framed by riveted wrought-iron bars."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		dy = abs(v - 0.5)
		for px in range(size):
			u = px * inv
			dx = abs(u - 0.5)
			frame = max(dx, dy) > 0.39 or dx < 0.04 or dy < 0.04 or abs(dx - dy) < 0.025
			if frame:
				grain = _hash2(px, py, seed) * 24.0
				r, g, b = 56.0 + grain, 46.0 + grain, 48.0 + grain
			else:
				dist = math.hypot(dx, dy)
				glow = max(0.0, 1.0 - dist * 1.75)
				core = max(0.0, 1.0 - dist * 3.8)
				r = 235.0 + glow * 20.0
				g = 152.0 + glow * 85.0 + core * 18.0
				b = 42.0 + glow * 95.0 + core * 85.0
			pixels[idx] = _clamp_byte(r)
			pixels[idx + 1] = _clamp_byte(g)
			pixels[idx + 2] = _clamp_byte(b)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def lava_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 613) -> bytes:
	"""Generate glowing molten magma rivers winding through cracked obsidian crust."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		for px in range(size):
			u = px * inv
			fbm = _fbm_periodic(u, v, 5, seed)
			vein = abs(math.sin((u * 3.0 + fbm * 2.6) * math.pi) * math.cos((v * 3.0 - fbm * 2.3) * math.pi))
			heat = max(0.0, 1.0 - vein * 3.8)
			white_hot = max(0.0, heat - 0.65) / 0.35
			r = 72.0 + heat * 183.0
			g = 18.0 + (heat * heat) * 185.0 + white_hot * 45.0
			b = 12.0 + (white_hot * white_hot) * 115.0
			pixels[idx] = _clamp_byte(r)
			pixels[idx + 1] = _clamp_byte(g)
			pixels[idx + 2] = _clamp_byte(b)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def raccoon_fur_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 719) -> bytes:
	"""Generate banded gray-charcoal fur texture for thief and giant raccoons."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		stripe = 0.78 + 0.22 * math.sin(v * math.tau * 4.0)
		for px in range(size):
			u = px * inv
			streak = _value_noise_periodic(u * 2.0, v * 0.5, 8, seed)
			hair = _hash2(px, py, seed + 19) * 32.0
			base = (148.0 + streak * 64.0 + hair) * stripe
			pixels[idx] = _clamp_byte(base)
			pixels[idx + 1] = _clamp_byte(base * 0.98)
			pixels[idx + 2] = _clamp_byte(base * 1.03)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def raccoon_mask_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 757) -> bytes:
	"""Generate a recognizable raccoon face texture with bandit mask and bright eyes."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	idx = 0
	for py in range(size):
		v = py * inv
		for px in range(size):
			u = px * inv
			hair = (_hash2(px, py, seed) - 0.5) * 18.0
			left_eye_patch = ((u - 0.30) / 0.19) ** 2 + ((v - 0.54) / 0.16) ** 2
			right_eye_patch = ((u - 0.70) / 0.19) ** 2 + ((v - 0.54) / 0.16) ** 2
			left_eye = math.hypot(u - 0.31, v - 0.55)
			right_eye = math.hypot(u - 0.69, v - 0.55)
			nose = math.hypot(u - 0.50, v - 0.28)
			muzzle = math.hypot(u - 0.50, v - 0.31)
			if left_eye < 0.065 or right_eye < 0.065:
				# Bright amber-white glint in dark pupils.
				glint = left_eye < 0.025 or right_eye < 0.025
				r, g, b = (255.0, 240.0, 190.0) if glint else (245.0, 195.0, 75.0)
			elif nose < 0.07:
				r, g, b = 22.0, 22.0, 26.0
			elif left_eye_patch < 1.0 or right_eye_patch < 1.0:
				r, g, b = 26.0 + hair, 28.0 + hair, 34.0 + hair
			elif muzzle < 0.22:
				r, g, b = 228.0 + hair, 226.0 + hair, 222.0 + hair
			else:
				r, g, b = 152.0 + hair, 152.0 + hair, 160.0 + hair
			pixels[idx] = _clamp_byte(r)
			pixels[idx + 1] = _clamp_byte(g)
			pixels[idx + 2] = _clamp_byte(b)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def mushroom_cap_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 821) -> bytes:
	"""Generate bioluminescent violet mushroom cap texture with glowing spots."""
	pixels = bytearray(size * size * 4)
	inv = 1.0 / size
	spots = ((0.22, 0.28, 0.095), (0.72, 0.26, 0.085), (0.48, 0.62, 0.115), (0.24, 0.76, 0.075), (0.78, 0.72, 0.095))
	idx = 0
	for py in range(size):
		v = py * inv
		for px in range(size):
			u = px * inv
			fbm = _fbm_periodic(u, v, 5, seed)
			spot_glow = 0.0
			for sx, sy, sr in spots:
				dist = math.hypot(u - sx, v - sy)
				if dist < sr:
					spot_glow = max(spot_glow, 1.0 - dist / sr)
			r = 152.0 + fbm * 44.0 + spot_glow * 78.0
			g = 66.0 + fbm * 32.0 + spot_glow * 175.0
			b = 214.0 + fbm * 36.0 + spot_glow * 42.0
			pixels[idx] = _clamp_byte(r)
			pixels[idx + 1] = _clamp_byte(g)
			pixels[idx + 2] = _clamp_byte(b)
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def cloth_texture(size: int = DEFAULT_TEXTURE_SIZE, seed: int = 907) -> bytes:
	"""Generate crisp woven tunic cloth texture for explorer avatars."""
	pixels = bytearray(size * size * 4)
	idx = 0
	for py in range(size):
		weft = 0.92 if (py // 4) % 2 == 0 else 1.05
		for px in range(size):
			warp = 0.93 if (px // 4) % 2 == 0 else 1.06
			grain = (_hash2(px, py, seed) - 0.5) * 18.0
			val = _clamp_byte(228.0 * weft * warp + grain)
			pixels[idx] = val
			pixels[idx + 1] = val
			pixels[idx + 2] = val
			pixels[idx + 3] = 255
			idx += 4
	return bytes(pixels)


def sample_skybox_direction(dx: float, dy: float, dz: float) -> tuple[int, int, int]:
	"""Sample a seamless panoramic twilight mountain-cavern sky along direction (dx, dy, dz)."""
	length = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
	nx = dx / length
	ny = dy / length
	nz = dz / length
	azimuth = math.atan2(nz, nx)

	sky_t = max(0.0, min(1.0, ny))
	horizon_glow = math.exp(-abs(ny) * 4.8)
	r = 12.0 + (1.0 - sky_t) * 24.0 + horizon_glow * 30.0
	g = 22.0 + (1.0 - sky_t) * 40.0 + horizon_glow * 58.0
	b = 48.0 + (1.0 - sky_t) * 62.0 + horizon_glow * 78.0

	if ny > -0.05:
		# Layered aurora curtains curving across the night sky.
		aurora_band = math.sin(azimuth * 2.0 + ny * 6.5 + math.cos(azimuth * 3.0) * 0.65)
		aurora_ribbon = math.sin(azimuth * 5.0 - ny * 9.0) * 0.35 + 0.65
		aurora_mask = max(0.0, aurora_band) * aurora_ribbon * math.exp(-((ny - 0.34) ** 2) * 15.0)
		r += aurora_mask * 30.0
		g += aurora_mask * 145.0
		b += aurora_mask * 125.0

		if ny > 0.04:
			sx = int(math.floor(nx * 62.0))
			sy = int(math.floor(ny * 62.0))
			sz = int(math.floor(nz * 62.0))
			star_val = _hash3(sx, sy, sz, 919)
			if star_val > 0.990:
				brightness = (star_val - 0.990) / 0.010
				star_boost = 125.0 + brightness * 130.0
				tint = _hash3(sx, sy, sz, 313)
				r += star_boost * (1.0 if tint > 0.65 else 0.88)
				g += star_boost * 0.96
				b += star_boost * (0.86 if tint > 0.65 else 1.0)

		mx, my, mz = 0.56, 0.47, -0.68
		m_len = math.sqrt(mx * mx + my * my + mz * mz)
		mx, my, mz = mx / m_len, my / m_len, mz / m_len
		dot_moon = nx * mx + ny * my + nz * mz
		if dot_moon > 0.93:
			halo = ((dot_moon - 0.93) / 0.07) ** 2
			r += halo * 68.0
			g += halo * 82.0
			b += halo * 102.0
		if dot_moon > 0.9955:
			cx, cy, cz = mx + 0.032, my + 0.02, mz
			c_len = math.sqrt(cx * cx + cy * cy + cz * cz)
			dot_shadow = nx * (cx / c_len) + ny * (cy / c_len) + nz * (cz / c_len)
			if dot_shadow < 0.9962:
				r, g, b = 242.0, 246.0, 255.0

	far_ridge = (
		0.12
		+ 0.075 * math.sin(azimuth * 3.0 + 0.4)
		+ 0.042 * math.sin(azimuth * 7.0 - 1.1)
		+ 0.026 * math.cos(azimuth * 13.0)
	)
	near_ridge = (
		0.038
		+ 0.058 * math.sin(azimuth * 4.0 + 1.9)
		+ 0.030 * math.cos(azimuth * 9.0 + 0.7)
	)
	treeline = near_ridge - 0.026 + 0.019 * abs(math.sin(azimuth * 40.0))

	if ny < far_ridge and ny >= near_ridge:
		mist = max(0.0, min(1.0, (far_ridge - ny) / 0.16))
		rim = max(0.0, 1.0 - (far_ridge - ny) * 38.0)
		r = 22.0 + mist * 12.0 + rim * 28.0
		g = 36.0 + mist * 22.0 + rim * 38.0
		b = 70.0 + mist * 30.0 + rim * 52.0
	elif ny < near_ridge and ny >= -0.08:
		tree_mask = 1.0 if ny < treeline else 0.78
		r = 14.0 * tree_mask + 6.0
		g = 26.0 * tree_mask + 11.0
		b = 44.0 * tree_mask + 16.0
		lantern_wave = math.sin(azimuth * 5.0 + 0.8)
		if lantern_wave > 0.992 and -0.02 < ny < 0.02:
			r, g, b = 255.0, 190.0, 82.0
	elif ny < -0.08:
		depth = min(1.0, (-0.08 - ny) / 0.85)
		chasm_swirl = 0.5 + 0.5 * math.sin(azimuth * 5.0 + ny * 9.0)
		crystal_mist = max(0.0, math.sin(azimuth * 9.0 - ny * 12.0) - 0.70) * 3.6
		r = 14.0 * (1.0 - depth) + 8.0 + crystal_mist * 18.0
		g = 26.0 * (1.0 - depth) + 15.0 + chasm_swirl * 10.0 + crystal_mist * 54.0
		b = 48.0 * (1.0 - depth) + 26.0 + chasm_swirl * 16.0 + crystal_mist * 95.0

	return _clamp_byte(r), _clamp_byte(g), _clamp_byte(b)


def _skybox_face_direction(face: str, u: float, v: float) -> tuple[float, float, float]:
	if face == "+x":
		return (1.0, v, -u)
	if face == "-x":
		return (-1.0, v, u)
	if face == "+y":
		return (u, 1.0, -v)
	if face == "-y":
		return (u, -1.0, v)
	if face == "+z":
		return (u, v, 1.0)
	if face == "-z":
		return (-u, v, -1.0)
	raise ValueError(f"Unknown skybox face: {face}")


def skybox_cubemap(size: int = SKYBOX_TEXTURE_SIZE) -> dict[str, bytes]:
	"""Generate 6 seamless RGBA skybox faces ordered to match OpenGL cube quads."""
	faces: dict[str, bytes] = {}
	step = 2.0 / size
	for face in SKYBOX_FACE_ORDER:
		pixels = bytearray(size * size * 4)
		idx = 0
		for py in range(size):
			v = -1.0 + (py + 0.5) * step
			for px in range(size):
				u = -1.0 + (px + 0.5) * step
				dx, dy, dz = _skybox_face_direction(face, u, v)
				r, g, b = sample_skybox_direction(dx, dy, dz)
				pixels[idx] = r
				pixels[idx + 1] = g
				pixels[idx + 2] = b
				pixels[idx + 3] = 255
				idx += 4
		faces[face] = bytes(pixels)
	return faces

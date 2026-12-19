import math, random
from world_data import ISLANDS, CAVES, WATER_Y, MAP_HALF, get_ground_height, _island_at
from render import Builder

CELL = 10.0
PATCH = 10  # celulas por lado de cada pedaco do terreno
LIGHT = (0.45, 0.8, 0.35)
_ll = math.sqrt(sum(c * c for c in LIGHT))
LIGHT = tuple(c / _ll for c in LIGHT)

def _rgb_mix(a, b, t):
	return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)

def _ground_color(x, z, h):
	hit = _island_at(x, z)
	isl = hit[1] if hit else None
	if h <= WATER_Y + 0.05:
		return (0.10, 0.36, 0.66)
	if isl and isl["snow"]:
		if h > WATER_Y + 4.0:
			return (0.93, 0.97, 1.0)
		return (0.78, 0.86, 0.94)
	if h < WATER_Y + 1.7:
		return (0.86, 0.80, 0.56)  # areia
	if h > 15.0:
		return (0.46, 0.43, 0.41)  # pedra
	grass = (0.24, 0.60, 0.24)
	if isl and isl["name"] == "Ilha das Cinzas":
		grass = (0.30, 0.30, 0.26)
	v = 0.06 * math.sin(x * 0.13) * math.cos(z * 0.11)
	return (grass[0] + v, grass[1] + v * 1.4, grass[2] + v)

def _shade_from_normal(hL, hR, hD, hU):
	nx, nz = -(hR - hL) / (2 * CELL), -(hU - hD) / (2 * CELL)
	nl = math.sqrt(nx * nx + 1.0 + nz * nz)
	dot = (nx * LIGHT[0] + LIGHT[1] + nz * LIGHT[2]) / nl
	return 0.55 + 0.5 * max(0.0, dot)

def _grass_tuft(b, rng, x, y, z, col_low, col_high):
	h = rng.uniform(0.7, 1.5)
	w = rng.uniform(0.35, 0.7)
	ang = rng.uniform(0, math.pi)
	for k in (0.0, math.pi / 2):
		a = ang + k
		dx, dz = math.cos(a) * w, math.sin(a) * w
		pts = [(x - dx, y, z - dz), (x + dx, y, z + dz), (x + dx * 0.4, y + h, z + dz * 0.4), (x - dx * 0.4, y + h, z - dz * 0.4)]
		b.quadv(pts, [col_low, col_low, col_high, col_high], 1.0)

def build_patch(px, pz):
	"""Um pedaco do mundo: terreno, grama, arvores e pedras."""
	b = Builder()
	rng = random.Random(px * 73856093 ^ pz * 19349663)
	x0 = -MAP_HALF + px * PATCH * CELL
	z0 = -MAP_HALF + pz * PATCH * CELL
	n = PATCH + 1
	H = [[get_ground_height(x0 + i * CELL, z0 + j * CELL) for j in range(n)] for i in range(n)]
	for i in range(PATCH):
		for j in range(PATCH):
			xa, za = x0 + i * CELL, z0 + j * CELL
			xb, zb = xa + CELL, za + CELL
			h00, h10, h11, h01 = H[i][j], H[i + 1][j], H[i + 1][j + 1], H[i][j + 1]
			def sh(ii, jj):
				hl = H[max(0, ii - 1)][jj]; hr = H[min(n - 1, ii + 1)][jj]
				hd = H[ii][max(0, jj - 1)]; hu = H[ii][min(n - 1, jj + 1)]
				return _shade_from_normal(hl, hr, hd, hu)
			cols = [_ground_color(xa, za, h00), _ground_color(xb, za, h10), _ground_color(xb, zb, h11), _ground_color(xa, zb, h01)]
			shades = [sh(i, j), sh(i + 1, j), sh(i + 1, j + 1), sh(i, j + 1)]
			pts = [(xa, h00, za), (xb, h10, za), (xb, h11, zb), (xa, h01, zb)]
			b.quadv(pts, cols, 1.0)
			# sombreamento por vertice: usa media simples
			for k in range(4):
				b.v[-4 * 7 + k * 7 + 6] = shades[k]
			hc = (h00 + h10 + h11 + h01) * 0.25
			if hc > WATER_Y + 0.4:
				for _ in range(2):
					gx = xa + rng.uniform(0.5, CELL - 0.5)
					gz = za + rng.uniform(0.5, CELL - 0.5)
					gy = get_ground_height(gx, gz)
					if gy > WATER_Y + 1.6:
						_grass_tuft(b, rng, gx, gy, gz, (0.12, 0.38, 0.12), (0.42, 0.80, 0.30))
				if rng.random() < 0.05 and hc > WATER_Y + 2.5 and hc < 15.0:
					tx = xa + rng.uniform(1.0, CELL - 1.0)
					tz = za + rng.uniform(1.0, CELL - 1.0)
					ty = get_ground_height(tx, tz)
					th = rng.uniform(4.0, 7.0)
					b.box(tx, ty + th * 0.5, tz, 0.9, th, 0.9, (0.36, 0.24, 0.13), 0.7)
					b.box(tx, ty + th + 1.4, tz, 4.2, 2.8, 4.2, (0.14, 0.52, 0.20), 0.85)
					b.box(tx, ty + th + 3.2, tz, 2.6, 1.8, 2.6, (0.20, 0.62, 0.26), 0.9)
				elif rng.random() < 0.012 and hc > WATER_Y + 0.8:
					rx = xa + rng.uniform(1.0, CELL - 1.0)
					rz = za + rng.uniform(1.0, CELL - 1.0)
					ry = get_ground_height(rx, rz)
					s = rng.uniform(1.0, 2.6)
					b.box(rx, ry + s * 0.4, rz, s, s * 0.8, s * 0.9, (0.50, 0.48, 0.46), 0.72)
	for cv in CAVES:
		if x0 <= cv["x"] < x0 + PATCH * CELL and z0 <= cv["z"] < z0 + PATCH * CELL:
			cx, cz = cv["x"], cv["z"]
			b.box(cx - cv["w"] * 0.5 - 2, 6, cz, 4, 12, cv["d"], (0.40, 0.38, 0.36), 0.7)
			b.box(cx + cv["w"] * 0.5 + 2, 6, cz, 4, 12, cv["d"], (0.40, 0.38, 0.36), 0.7)
			b.box(cx, cv["h"] + 1.5, cz, cv["w"] + 8, 3, cv["d"], (0.38, 0.36, 0.34), 0.75)
			b.quad((cx - cv["w"] * 0.5, 0.2, cz - cv["d"] * 0.5), (cx + cv["w"] * 0.5, 0.2, cz - cv["d"] * 0.5),
				(cx + cv["w"] * 0.5, cv["h"], cz - cv["d"] * 0.5), (cx - cv["w"] * 0.5, cv["h"], cz - cv["d"] * 0.5), (0.02, 0.02, 0.04), 1.0)
	return b.done()

def build_world():
	chunks = []
	per = int(MAP_HALF * 2 / (CELL * PATCH))
	for px in range(per):
		for pz in range(per):
			chunks.extend(build_patch(px, pz))
	return chunks, per

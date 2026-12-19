import math

SKIN = (0.96, 0.80, 0.66)
HAIR = (0.20, 0.13, 0.08)
SUIT = (0.16, 0.30, 0.62)
PANTS = (0.12, 0.14, 0.22)
GLOW = (0.30, 0.90, 1.0)
GUN = (0.20, 0.20, 0.23)
VISOR_OFF = (0.10, 0.12, 0.18)


def _rot_x(p, a):
	x, y, z = p
	c, s = math.cos(a), math.sin(a)
	return (x, y * c - z * s, y * s + z * c)


def _rot_y(p, a):
	x, y, z = p
	c, s = math.cos(a), math.sin(a)
	return (x * c + z * s, y, -x * s + z * c)


def _obox(b, center, size, col, rot, side=0.78):
	"""Caixa orientada. center e rot ja estao em coordenadas do mundo (rot age sobre offsets locais)."""
	hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
	cx, cy, cz = center
	C = {}
	for ix in (-1, 1):
		for iy in (-1, 1):
			for iz in (-1, 1):
				lx, ly, lz = rot((ix * hx, iy * hy, iz * hz))
				C[(ix, iy, iz)] = (cx + lx, cy + ly, cz + lz)
	b.quad(C[(-1, 1, -1)], C[(1, 1, -1)], C[(1, 1, 1)], C[(-1, 1, 1)], col, 1.0)
	b.quad(C[(-1, -1, 1)], C[(1, -1, 1)], C[(1, 1, 1)], C[(-1, 1, 1)], col, side)
	b.quad(C[(1, -1, -1)], C[(-1, -1, -1)], C[(-1, 1, -1)], C[(1, 1, -1)], col, side * 0.6)
	b.quad(C[(-1, -1, -1)], C[(-1, -1, 1)], C[(-1, 1, 1)], C[(-1, 1, -1)], col, side * 0.8)
	b.quad(C[(1, -1, 1)], C[(1, -1, -1)], C[(1, 1, -1)], C[(1, 1, 1)], col, side * 0.85)


def build_character(b, px, py, pz, yaw, pose):
	"""Personagem articulado: quadril, ombros e cabeca. pose: phase, amp, lean, airborne, armed, shoot, flying, glow."""
	suit = pose.get("suit", SUIT)
	cyw, syw = math.cos(yaw), math.sin(yaw)

	def W(lx, ly, lz):
		# local: x = direita, z = frente. yaw gira em torno do eixo Y.
		return (px + lx * cyw + lz * syw, py + ly, pz - lx * syw + lz * cyw)

	ph = pose.get("phase", 0.0)
	amp = pose.get("amp", 0.0)
	lean = pose.get("lean", 0.0)
	air = pose.get("airborne", False)
	shoot = pose.get("shoot", 0.0)
	armed = pose.get("armed", False)
	swing = 0.0 if air else math.sin(ph) * 0.8 * amp

	def limb(pivot, length, width, depth, ang, col, dy_sign=-1.0):
		off = _rot_x((0.0, dy_sign * length * 0.5, 0.0), ang)
		center = W(pivot[0] + off[0], pivot[1] + off[1], pivot[2] + off[2])
		_obox(b, center, (width, length, depth), col, lambda p, a=ang: _rot_x(p, a))

	# pernas (quadril em y = 0.95); lado direito avanca quando swing > 0
	for sx, sg in ((-0.2, 1.0), (0.2, -1.0)):
		limb((sx, 0.95, 0.0), 0.95, 0.34, 0.36, swing * sg * (1.0 if not air else 0.2), PANTS)
	# tronco
	ty = 1.45 + abs(math.sin(ph * 2.0)) * 0.04 * amp
	c = W(0.0, ty, 0.0)
	_obox(b, c, (0.66, 0.9, 0.38), suit, lambda p: _rot_x(p, lean))
	# cabeca, cabelo e visor
	hc = W(0.0, ty + 0.75, 0.02)
	_obox(b, hc, (0.5, 0.5, 0.5), SKIN, lambda p: _rot_x(p, lean * 0.5), 0.85)
	hc2 = W(0.0, ty + 0.98, -0.02)
	_obox(b, hc2, (0.54, 0.16, 0.54), HAIR, lambda p: _rot_x(p, lean * 0.5), 0.6)
	vc = W(0.0, ty + 0.77, 0.27)
	_obox(b, vc, (0.38, 0.12, 0.05), GLOW if pose.get("glow") else VISOR_OFF, lambda p: _rot_x(p, lean * 0.5), 1.0)
	# bracos (ombro em y = ty + 0.35)
	sh_y = ty + 0.35
	for sx, sg in ((-0.5, -1.0), (0.5, 1.0)):
		ang = -swing * sg * 0.9 + lean
		if sx > 0 and armed:
			ang = -1.35 - shoot * 0.35
		if air:
			ang = -2.2 if (sx > 0 and armed) else -1.6
		limb((sx, sh_y, 0.0), 0.8, 0.27, 0.28, ang, suit)
		if sx > 0 and armed:
			off = _rot_x((0.0, -0.8, 0.0), ang)
			hand = (sx + off[0], sh_y + off[1], off[2])
			gdir = _rot_x((0.0, 0.0, 0.3), ang)
			gc = (hand[0] + gdir[0], hand[1] + gdir[1], hand[2] + gdir[2])
			_obox(b, W(gc[0], gc[1], gc[2]), (0.14, 0.18, 0.62), GUN, lambda p, a=ang: _rot_x(p, a), 0.6)
	if pose.get("flying"):
		for sx in (-0.28, 0.28):
			_obox(b, W(sx, ty + 0.1, -0.32), (0.2, 0.5, 0.2), GLOW, lambda p: p, 1.0)

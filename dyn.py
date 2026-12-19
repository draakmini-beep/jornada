import math
from render import Builder
from player import build_character
from world_data import get_ground_height

ENEMY_SUIT = (0.62, 0.16, 0.14)
NPC_SUIT = (0.86, 0.70, 0.26)


def build_dynamic(g):
	"""Constroi tudo que se move: jogador, inimigos, NPCs, caixas e tiros."""
	b = Builder()
	speed_ratio = min(1.0, g.speed / 6.0)
	running = g.speed > 7.0
	build_character(b, g.px, g.py, g.pz, g.heading, {
		"phase": g.phase, "amp": speed_ratio, "lean": 0.16 if running else 0.0,
		"airborne": not g.on_ground and not g.flying, "armed": True,
		"shoot": 1.0 if g.fire_cd > 0.14 or g.melee_t > 0 else 0.0,
		"flying": g.flying, "glow": g.flying})
	for e in g.enemies:
		if not e["alive"]:
			continue
		build_character(b, e["x"], e["y"], e["z"], e["face"], {
			"phase": e["phase"], "amp": 0.9, "suit": ENEMY_SUIT, "glow": True, "armed": False})
	for n in g.npcs:
		face = math.atan2(g.px - n["x"], g.pz - n["z"])
		build_character(b, n["x"], n["y"], n["z"], face, {
			"phase": n["t"] * 2.0, "amp": 0.05, "suit": NPC_SUIT, "glow": False, "armed": False})
	for c in g.crates:
		b.box(c["x"], c["y"], c["z"], 1.2, 1.2, 1.2, c["col"], 0.8)
	for t in g.tracers:
		ax, ay, az = t["a"]
		bx, by, bz = t["b"]
		dx, dz = bz - az, ax - bx
		L = math.hypot(dx, dz) or 1.0
		wx, wz = dx / L * 0.07, dz / L * 0.07
		col = (1.0, 0.95, 0.5)
		b.quad((ax - wx, ay, az - wz), (ax + wx, ay, az + wz), (bx + wx, by, bz + wz), (bx - wx, by, bz - wz), col, 1.6)
	return b.done()

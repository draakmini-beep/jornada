import math, random
import world_data as wd
from world_data import get_ground_height, ISLANDS, SKILL_TREE, WATER_Y, MAP_HALF
from render import Builder
from player import build_character

GRAVITY = -30.0
WALK = 6.0
RUN = 11.0
JUMP = 11.5
FLY_UP = 13.0
FLY_DOWN = -4.0
GRAB_RANGE = 9.0
FIRE_COOLDOWN = 0.28
MELEE_RANGE = 4.2
CRATE_COLORS = [(0.62, 0.42, 0.22), (0.50, 0.50, 0.55), (0.70, 0.55, 0.30)]

NPC_LINES = [
	"Bem-vindo a este mundo, viajante. Cuidado com os sentinelas.",
	"Dizem que a arma gravitacional abre crateras no chao.",
	"Aprenda poderes no menu SKILLS com o seu XP.",
	"As cavernas guardam cristais raros. Explore com cuidado.",
]


class Game:
	def __init__(self, st):
		self.st = st
		self.px, self.py, self.pz = st["px"], st["py"], st["pz"]
		self.vy = 0.0
		self.heading = 0.0
		self.on_ground = True
		self.flying = False
		self.phase = 0.0
		self.speed = 0.0
		self.hp = st.get("hp", 100)
		self.max_hp = st.get("max_hp", 100)
		self.xp = st.get("xp", 0)
		self.skills = list(st.get("skills", []))
		self.karma = st.get("karma", 0)
		self.cam_yaw = 0.0
		self.cam_pitch = 0.35
		self.cam_dist = 9.0
		self.want_jump = False
		self.want_fire = False
		self.want_melee = False
		self.want_talk = False
		self.grav_hold = False
		self.want_fly_toggle = False
		self.fire_cd = 0.0
		self.melee_t = 0.0
		self.tracers = []
		self.held = None
		self.msg = ""
		self.msg_t = 0.0
		self.anim_t = 0.0
		self.enemies = []
		self.crates = []
		self.npcs = []
		self.on_crater = None  # callback(x, z, r) definido pela tela
		self._spawn_world()

	# ---------- mundo ----------
	def _spawn_world(self):
		rng = random.Random(4242)
		for isl in ISLANDS:
			for k in range(3):
				for _ in range(40):
					ex = isl["x"] + rng.uniform(-isl["r"] * 0.6, isl["r"] * 0.6)
					ez = isl["z"] + rng.uniform(-isl["r"] * 0.6, isl["r"] * 0.6)
					if get_ground_height(ex, ez) > WATER_Y + 1.5:
						self.enemies.append(self._new_enemy(ex, ez))
						break
			for k in range(6):
				for _ in range(40):
					cx = isl["x"] + rng.uniform(-isl["r"] * 0.5, isl["r"] * 0.5)
					cz = isl["z"] + rng.uniform(-isl["r"] * 0.5, isl["r"] * 0.5)
					if get_ground_height(cx, cz) > WATER_Y + 1.5:
						self.crates.append({"x": cx, "y": get_ground_height(cx, cz) + 0.6, "z": cz,
							"vx": 0.0, "vy": 0.0, "vz": 0.0, "thrown": False,
							"col": CRATE_COLORS[k % 3]})
						break
			nx, nz = isl["x"] + 8.0, isl["z"] + 6.0
			self.npcs.append({"x": nx, "z": nz, "y": get_ground_height(nx, nz), "i": 0,
				"name": "Guardiao " + isl["name"].split()[-1], "t": 0.0})

	def _new_enemy(self, x, z):
		return {"x": x, "y": get_ground_height(x, z), "z": z, "hp": 40.0, "max_hp": 40.0,
			"alive": True, "respawn": 0.0, "cool": 0.0, "home": (x, z), "phase": 0.0, "face": 0.0}

	# ---------- utilidades ----------
	def set_msg(self, text, t=3.0):
		self.msg = text
		self.msg_t = t

	def fwd_right(self):
		c = self.cam_yaw
		return (-math.sin(c), -math.cos(c)), (math.cos(c), -math.sin(c))

	def look_dir(self):
		cp = math.cos(self.cam_pitch)
		c = self.cam_yaw
		return (-math.sin(c) * cp, -math.sin(self.cam_pitch), -math.cos(c) * cp)

	def camera_eye_target(self):
		tx, ty, tz = self.px, self.py + 1.5, self.pz
		d = self.look_dir()
		ex, ey, ez = tx - d[0] * self.cam_dist, ty - d[1] * self.cam_dist, tz - d[2] * self.cam_dist
		ground = get_ground_height(ex, ez) + 1.0
		if ey < ground:
			ey = ground
		return (ex, ey, ez), (tx, ty, tz)

	# ---------- atualizacao ----------
	def update(self, dt, jx, jy):
		dt = min(dt, 1 / 30.0)
		self.anim_t += dt
		self.msg_t = max(0.0, self.msg_t - dt)
		self.fire_cd = max(0.0, self.fire_cd - dt)
		self.melee_t = max(0.0, self.melee_t - dt)
		self._update_player(dt, jx, jy)
		self._update_crates(dt)
		self._update_enemies(dt)
		self._update_tracers(dt)
		self._update_npcs(dt)
		self._actions()
		self.st["hp"], self.st["xp"] = int(self.hp), self.xp

	def _update_player(self, dt, jx, jy):
		m = min(1.0, math.hypot(jx, jy))
		(fx, fz), (rx, rz) = self.fwd_right()
		dx = fx * jy + rx * jx
		dz = fz * jy + rz * jx
		L = math.hypot(dx, dz)
		if L > 1e-6 and m > 0.05:
			dx, dz = dx / L, dz / L
			top = RUN if m > 0.85 else WALK
			if self.flying:
				top *= 1.9 if "voo_veloz" in self.skills else 1.5
			sp = top * min(1.0, m)
			self.heading = math.atan2(dx, dz)
			self.px += dx * sp * dt
			self.pz += dz * sp * dt
			self.speed = sp
		else:
			self.speed = max(0.0, self.speed - 30.0 * dt)
		self.px = max(-MAP_HALF + 5, min(MAP_HALF - 5, self.px))
		self.pz = max(-MAP_HALF + 5, min(MAP_HALF - 5, self.pz))
		ground = get_ground_height(self.px, self.pz)
		if self.flying:
			self.vy = FLY_UP if self.want_jump else FLY_DOWN
			self.py += self.vy * dt
			self.on_ground = False
			if self.py < ground + 0.2:
				self.py = ground + 0.2
		else:
			if self.on_ground and self.want_jump:
				self.vy = JUMP
				self.on_ground = False
			self.vy += GRAVITY * dt
			self.py += self.vy * dt
			if self.py <= ground:
				self.py = ground
				self.vy = 0.0
				self.on_ground = True
		self.want_jump = False
		if self.phase_inc_ok():
			self.phase += dt * (4.0 + self.speed * 0.9)
		if "aura_glacial" in self.skills and self.hp < self.max_hp:
			self.hp = min(self.max_hp, self.hp + 2.0 * dt)

	def phase_inc_ok(self):
		return True

	def _actions(self):
		if self.want_fly_toggle:
			self.flying = not self.flying
			self.vy = 0.0
			self.set_msg("Voo ligado" if self.flying else "Voo desligado", 1.5)
			self.want_fly_toggle = False
		if self.want_talk:
			self.want_talk = False
			best = None
			for n in self.npcs:
				d = math.hypot(n["x"] - self.px, n["z"] - self.pz)
				if d < 7.0 and (best is None or d < best[0]):
					best = (d, n)
			if best:
				n = best[1]
				self.set_msg(n["name"] + ": " + NPC_LINES[n["i"] % len(NPC_LINES)], 4.5)
				n["i"] += 1
			else:
				self.set_msg("Ninguem por perto para falar.", 1.5)
		if self.want_melee:
			self.want_melee = False
			self.melee_t = 0.35
			for e in self.enemies:
				if not e["alive"]:
					continue
				dx, dz = e["x"] - self.px, e["z"] - self.pz
				d = math.hypot(dx, dz)
				if d < MELEE_RANGE:
					self._hurt_enemy(e, 18.0)
		if self.want_fire:
			self.want_fire = False
			if self.fire_cd <= 0.0:
				self.fire_cd = FIRE_COOLDOWN
				self._fire()
		if self.grav_hold:
			self._grav_grab()
		elif self.held is not None:
			self._grav_release()

	def _hurt_enemy(self, e, dmg):
		e["hp"] -= dmg
		if e["hp"] <= 0 and e["alive"]:
			e["alive"] = False
			e["respawn"] = 20.0
			self.xp += 10
			self.karma += 1
			self.set_msg("Sentinela derrotado! +10 XP", 1.8)

	def _fire(self):
		d = self.look_dir()
		ox, oy, oz = self.px, self.py + 1.5, self.pz
		best = None
		for e in self.enemies:
			if not e["alive"]:
				continue
			cx, cy, cz = e["x"], e["y"] + 1.0, e["z"]
			vx, vy_, vz = cx - ox, cy - oy, cz - oz
			t = vx * d[0] + vy_ * d[1] + vz * d[2]
			if t < 1.0 or t > 120.0:
				continue
			px_, py_, pz_ = ox + d[0] * t, oy + d[1] * t, oz + d[2] * t
			miss = math.sqrt((px_ - cx) ** 2 + (py_ - cy) ** 2 + (pz_ - cz) ** 2)
			if miss < 1.3 and (best is None or t < best[0]):
				best = (t, e)
		if best:
			t, e = best
			self._hurt_enemy(e, 14.0)
			end = (ox + d[0] * t, oy + d[1] * t, oz + d[2] * t)
		else:
			end = (ox + d[0] * 90.0, oy + d[1] * 90.0, oz + d[2] * 90.0)
		self.tracers.append({"a": (ox, oy - 0.2, oz), "b": end, "t": 0.12})

	def _grav_grab(self):
		if self.held is not None:
			return
		best = None
		for c in self.crates:
			if c["thrown"] and c["vy"] != 0.0:
				continue
			d = math.hypot(c["x"] - self.px, c["z"] - self.pz) + abs(c["y"] - self.py) * 0.5
			if d < GRAB_RANGE and (best is None or d < best[0]):
				best = (d, c)
		if best:
			self.held = best[1]
			self.held["thrown"] = False
			self.set_msg("Gravidade: segure e solte para arremessar", 2.0)

	def _grav_release(self):
		c = self.held
		self.held = None
		d = self.look_dir()
		c["vx"], c["vy"], c["vz"] = d[0] * 24.0, d[1] * 24.0 + 6.0, d[2] * 24.0
		c["thrown"] = True

	def _update_crates(self, dt):
		for c in self.crates:
			if c is self.held:
				d = self.look_dir()
				tx = self.px + d[0] * 4.0
				tz = self.pz + d[2] * 4.0
				ty = self.py + 1.6 + d[1] * 4.0
				c["x"] += (tx - c["x"]) * min(1.0, dt * 12.0)
				c["y"] += (ty - c["y"]) * min(1.0, dt * 12.0)
				c["z"] += (tz - c["z"]) * min(1.0, dt * 12.0)
				c["vx"] = c["vy"] = c["vz"] = 0.0
				continue
			c["vy"] += GRAVITY * dt
			c["x"] += c["vx"] * dt
			c["y"] += c["vy"] * dt
			c["z"] += c["vz"] * dt
			c["vx"] *= (1.0 - min(1.0, dt * 1.5))
			c["vz"] *= (1.0 - min(1.0, dt * 1.5))
			g = get_ground_height(c["x"], c["z"]) + 0.6
			if c["y"] <= g:
				if c["thrown"] and c["vy"] < -9.0:
					self._crater(c["x"], c["z"])
				c["y"] = g
				c["vy"] = 0.0
				c["vx"] *= 0.5
				c["vz"] *= 0.5
				c["thrown"] = False

	def _crater(self, x, z):
		r = 5.0 * (1.6 if "onda_arcana" in self.skills else 1.0)
		wd.CRATERS.append([x, z, r, 1.4])
		if self.on_crater:
			self.on_crater(x, z, r)
		self.set_msg("Impacto! Cratera aberta no chao.", 1.6)

	def _update_enemies(self, dt):
		for e in self.enemies:
			if not e["alive"]:
				e["respawn"] -= dt
				if e["respawn"] <= 0:
					e["alive"] = True
					e["hp"] = e["max_hp"]
					e["x"], e["z"] = e["home"]
				continue
			e["phase"] += dt * 5.0
			e["cool"] = max(0.0, e["cool"] - dt)
			dx, dz = self.px - e["x"], self.pz - e["z"]
			d = math.hypot(dx, dz)
			e["face"] = math.atan2(dx, dz)
			if d < 26.0 and d > 1.8:
				sp = 3.4
				e["x"] += dx / d * sp * dt
				e["z"] += dz / d * sp * dt
			elif d <= 1.8 and e["cool"] <= 0.0:
				e["cool"] = 1.0
				self.hp -= 7.0
				if self.hp <= 0:
					self._die()
			e["y"] = get_ground_height(e["x"], e["z"])

	def _die(self):
		self.hp = self.max_hp
		self.px, self.pz = 8.0, 0.0
		self.py = get_ground_height(self.px, self.pz) + 1.0
		self.vy = 0.0
		self.xp = max(0, self.xp - 10)
		self.set_msg("Voce caiu e voltou ao centro. -10 XP", 3.0)

	def _update_tracers(self, dt):
		for t in self.tracers:
			t["t"] -= dt
		self.tracers = [t for t in self.tracers if t["t"] > 0]

	def _update_npcs(self, dt):
		for n in self.npcs:
			n["t"] += dt

	# ---------- habilidades ----------
	def buy_skill(self, key):
		info = SKILL_TREE[key]
		if key in self.skills:
			return "Ja comprado"
		if self.xp < info["custo"]:
			return "XP insuficiente"
		self.xp -= info["custo"]
		self.skills.append(key)
		return "Comprado: " + info["nome"]

	def to_state(self):
		st = dict(self.st)
		st.update({"px": round(self.px, 2), "py": round(self.py, 2), "pz": round(self.pz, 2),
			"hp": int(self.hp), "max_hp": self.max_hp, "xp": self.xp, "skills": self.skills, "karma": self.karma})
		return st

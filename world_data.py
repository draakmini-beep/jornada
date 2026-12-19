import json, math, os
from kivy.app import App

WATER_Y = -0.8
MAP_HALF = 1000.0

def get_save_path():
	try:
		app = App.get_running_app()
		if app and app.user_data_dir:
			os.makedirs(app.user_data_dir, exist_ok=True)
			return os.path.join(app.user_data_dir, "ajornada_save.json")
	except Exception:
		pass
	return "ajornada_save.json"

ISLANDS = [
	{"name": "Ilha Central", "x": 0.0, "z": 0.0, "r": 330.0, "color": (0.22, 0.58, 0.24), "snow": False, "hills": 14.0},
	{"name": "Ilha Glacial", "x": 640.0, "z": 520.0, "r": 280.0, "color": (0.88, 0.94, 1.0), "snow": True, "hills": 22.0},
	{"name": "Ilha das Cinzas", "x": -640.0, "z": 470.0, "r": 260.0, "color": (0.30, 0.27, 0.26), "snow": False, "hills": 18.0},
	{"name": "Arquipelago Sul", "x": 150.0, "z": -680.0, "r": 300.0, "color": (0.26, 0.56, 0.32), "snow": False, "hills": 10.0},
	{"name": "Ilhota Oeste", "x": -720.0, "z": -360.0, "r": 170.0, "color": (0.45, 0.62, 0.30), "snow": False, "hills": 6.0},
	{"name": "Ilhota Norte", "x": 260.0, "z": 760.0, "r": 150.0, "color": (0.40, 0.66, 0.36), "snow": False, "hills": 5.0},
]

CAVES = [
	{"name": "Caverna de Cristal", "x": 140.0, "y": 0.0, "z": 120.0, "w": 45.0, "h": 18.0, "d": 65.0},
	{"name": "Gruta Congelada", "x": 640.0, "y": 0.0, "z": 540.0, "w": 50.0, "h": 20.0, "d": 70.0},
	{"name": "Cova das Cinzas", "x": -640.0, "y": 0.0, "z": 430.0, "w": 40.0, "h": 16.0, "d": 60.0},
]

SKILL_TREE = {
	"voo_veloz": {"nome": "Voo Supersonico", "custo": 100, "desc": "Rompe barreira do som com rastro"},
	"onda_arcana": {"nome": "Cratera Gravitacional", "custo": 150, "desc": "Dobra o raio das crateras no solo"},
	"aura_glacial": {"nome": "Aura da Neve", "custo": 200, "desc": "Regenera vida automaticamente"},
}

# crateras criadas pela arma gravitacional: [x, z, raio, profundidade]
CRATERS = []

def _island_at(x, z):
	best = None
	for isl in ISLANDS:
		d = math.hypot(x - isl["x"], z - isl["z"]) / isl["r"]
		if d < 1.0 and (best is None or d < best[0]):
			best = (d, isl)
	return best

def _hills(x, z, amp):
	return amp * (0.5 * math.sin(x * 0.021 + 1.3) * math.cos(z * 0.017 - 0.4)
		+ 0.3 * math.sin(x * 0.047 - z * 0.033) + 0.2 * math.cos(x * 0.09 + z * 0.07))

def get_ground_height(x, z):
	hit = _island_at(x, z)
	if hit is None:
		h = WATER_Y
	else:
		d, isl = hit
		t = max(0.0, 1.0 - d * d)
		shore = min(1.0, t * 4.0)  # praia suave na borda
		base = WATER_Y + 0.9 + (0.35 + 0.65 * t) * (3.0 + 0.1 * isl["hills"] * shore)
		h = base + _hills(x, z, isl["hills"]) * shore * (0.6 + 0.4 * t)
		if h < WATER_Y + 0.4:
			h = WATER_Y + 0.4
	for cx, cz, cr, depth in CRATERS:
		dd = math.hypot(x - cx, z - cz)
		if dd < cr:
			h -= depth * (1.0 - (dd / cr) ** 2)
	return h

def default_state():
	return {"px": 0.0, "py": 3.0, "pz": 0.0, "hp": 100, "max_hp": 100, "xp": 0, "skills": [], "karma": 0, "settings": {"quality": "Ultra", "sens": 1.0, "fps": 144}}

def save_game(st):
	try:
		open(get_save_path(), "w").write(json.dumps(st))
	except Exception:
		pass

def load_game():
	p = get_save_path()
	if os.path.exists(p):
		try:
			b = default_state()
			b.update(json.loads(open(p).read()))
			if b["settings"].get("quality") == "Baixo":
				b["settings"]["quality"] = "Suave"
			b["py"] = max(b["py"], get_ground_height(b["px"], b["pz"]) + 1.5)
			return b
		except Exception:
			pass
	return default_state()

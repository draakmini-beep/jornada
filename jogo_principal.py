import traceback
from kivy.config import Config
Config.set("graphics", "maxfps", "144")
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Ellipse, Mesh, InstructionGroup, Callback
from kivy.graphics.opengl import glEnable, glClear, GL_DEPTH_TEST, GL_DEPTH_BUFFER_BIT
from kivy.uix.widget import Widget
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager, Screen

from render import Scene, FMT
from world_data import load_game, save_game, default_state, SKILL_TREE, MAP_HALF
from world_data import get_ground_height
from world import build_patch, CELL, PATCH
from game import Game
from dyn import build_dynamic

FOG = (0.55, 0.78, 0.98, 1.0)
NPATCH = int(MAP_HALF * 2 / (CELL * PATCH))


class GameCanvas(Widget):
	"""Area de jogo: cena 3D por baixo, joystick e camera por toque."""

	def __init__(self, app, **kw):
		super().__init__(**kw)
		self.app = app
		self.game = None
		self.scene = Scene()
		self.canvas.add(self.scene.depth_cb)
		self.scene.attach(self.canvas)
		self.patch_meshes = {}
		with self.scene.rc:
			self.dyn = InstructionGroup()
		self.joy_uid = None
		self.joy_c = (0, 0)
		self.jx = 0.0
		self.jy = 0.0
		self.cam_uid = None
		self.built = False
		self.hud = None

	def build_world_once(self):
		if self.built:
			return
		for px in range(NPATCH):
			for pz in range(NPATCH):
				verts, idx = self._patch_mesh_data(px, pz)
				with self.scene.rc:
					m = Mesh(vertices=verts, indices=idx, fmt=FMT, mode="triangles")
				self.patch_meshes[(px, pz)] = m
		self.built = True

	def _patch_mesh_data(self, px, pz):
		chunks = build_patch(px, pz)
		if not chunks:
			return [], []
		v, i = chunks[0]
		return v, i

	def on_crater(self, x, z, r):
		span = r + CELL * PATCH
		for px in range(NPATCH):
			for pz in range(NPATCH):
				cx = -MAP_HALF + (px + 0.5) * CELL * PATCH
				cz = -MAP_HALF + (pz + 0.5) * CELL * PATCH
				if abs(cx - x) < span + CELL * PATCH * 0.5 and abs(cz - z) < span + CELL * PATCH * 0.5:
					v, i = self._patch_mesh_data(px, pz)
					m = self.patch_meshes.get((px, pz))
					if m is not None and v:
						m.vertices = v
						m.indices = i

	def tick(self, dt):
		g = self.game
		if g is None:
			return
		jx, jy = self.jx, self.jy
		g.update(dt, jx, jy)
		eye, target = g.camera_eye_target()
		w, h = self.width, self.height
		self.scene.set_camera(w, h, eye, target)
		self.scene.rc["u_proj"] = self.scene.proj
		self.scene.rc["u_view"] = self.scene.view
		self.dyn.clear()
		for verts, idx in build_dynamic(g):
			if idx:
				self.dyn.add(Mesh(vertices=verts, indices=idx, fmt=FMT, mode="triangles"))
		if self.hud is not None:
			self.hud.update_hud(g)

	def on_touch_down(self, touch):
		if super().on_touch_down(touch):
			return True
		if not self.collide_point(*touch.pos):
			return False
		if touch.x < self.width * 0.45 and self.joy_uid is None:
			self.joy_uid = touch.uid
			self.joy_c = (touch.x, touch.y)
			touch.grab(self)
			return True
		if self.cam_uid is None:
			self.cam_uid = touch.uid
			touch.grab(self)
			return True
		return False

	def on_touch_move(self, touch):
		if touch.grab_current is not self:
			return super().on_touch_move(touch)
		R = dp(70)
		if touch.uid == self.joy_uid:
			dx, dy = touch.x - self.joy_c[0], touch.y - self.joy_c[1]
			d = max(1.0, (dx * dx + dy * dy) ** 0.5)
			k = min(1.0, d / R)
			self.jx = dx / d * k
			self.jy = dy / d * k
		elif touch.uid == self.cam_uid and self.game is not None:
			sens = self.app.sens
			self.game.cam_yaw -= touch.dx * 0.0055 * sens
			self.game.cam_pitch = max(0.12, min(1.2, self.game.cam_pitch + touch.dy * 0.0045 * sens))
		return True

	def on_touch_up(self, touch):
		if touch.grab_current is not self:
			return super().on_touch_up(touch)
		if touch.uid == self.joy_uid:
			self.joy_uid = None
			self.jx = self.jy = 0.0
		if touch.uid == self.cam_uid:
			self.cam_uid = None
		touch.ungrab(self)
		return True

	def draw_joystick(self):
		self.canvas.after.clear()
		if self.joy_uid is None:
			return
		with self.canvas.after:
			Color(1, 1, 1, 0.25)
			r = dp(70)
			Ellipse(pos=(self.joy_c[0] - r, self.joy_c[1] - r), size=(2 * r, 2 * r))
			Color(0.35, 0.85, 1.0, 0.7)
			k = dp(28)
			Ellipse(pos=(self.joy_c[0] + self.jx * r - k, self.joy_c[1] + self.jy * r - k), size=(2 * k, 2 * k))


def _btn(text, rgba, width=118, height=46):
	b = Button(text=text, size_hint=(None, None), size=(dp(width), dp(height)),
		background_normal="", background_color=rgba, bold=True, font_size=dp(13))
	return b


class WorldScreen(Screen):
	def __init__(self, app, **kw):
		super().__init__(**kw)
		self.app = app
		self.layout = FloatLayout()
		self.add_widget(self.layout)
		self.canvas_w = GameCanvas(app)
		self.canvas_w.hud = self
		self.layout.add_widget(self.canvas_w)
		self.hud_top = Label(text="", halign="left", valign="top", font_size=dp(14), bold=True,
			size_hint=(None, None), size=(dp(560), dp(60)), pos_hint={"x": 0.01, "top": 0.99})
		self.hud_top.bind(size=lambda w, s: setattr(w, "text_size", s))
		self.layout.add_widget(self.hud_top)
		self.hud_msg = Label(text="", halign="center", valign="middle", font_size=dp(15), bold=True,
			size_hint=(0.9, None), height=dp(48), pos_hint={"center_x": 0.5, "y": 0.66})
		self.hud_msg.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))
		self.layout.add_widget(self.hud_msg)
		self._make_buttons()
		self.fly = False

	def _make_buttons(self):
		top = [("SKILLS", (0.30, 0.16, 0.50, 0.92), self.open_skills, None),
			("SALVAR", (0.14, 0.42, 0.24, 0.92), self.save, None),
			("MENU", (0.52, 0.16, 0.16, 0.92), self.menu, None)]
		x = 0.66
		for text, col, down, up in top:
			b = _btn(text, col, 96, 40)
			b.pos_hint = {"x": x, "top": 0.985}
			b.bind(on_press=lambda _b, d=down: d())
			self.layout.add_widget(b)
			x += 0.11
		right = [("VOAR", (0.12, 0.25, 0.42, 0.92), "fly", None),
			("PULAR", (0.12, 0.44, 0.26, 0.92), "jump", None),
			("ATACAR", (0.56, 0.16, 0.16, 0.92), "melee", None),
			("ARMA", (0.55, 0.40, 0.16, 0.92), "fire", "fire_up"),
			("FALAR", (0.42, 0.36, 0.14, 0.92), "talk", None),
			("GRAVIDADE", (0.46, 0.20, 0.58, 0.92), "grav", "grav_up")]
		y = 0.80
		for text, col, down, up in right:
			b = _btn(text, col, 128, 44)
			b.pos_hint = {"right": 0.985, "y": y - 0.0}
			b.bind(on_press=lambda _b, d=down: self._press(d))
			if up:
				b.bind(on_release=lambda _b, u=up: self._release(u))
			self.layout.add_widget(b)
			y -= 0.12

	def _press(self, name):
		g = self.canvas_w.game
		if g is None:
			return
		if name == "fly":
			g.want_fly_toggle = True
		elif name == "jump":
			g.want_jump = True
		elif name == "melee":
			g.want_melee = True
		elif name == "fire":
			self.fire_hold = True
		elif name == "talk":
			g.want_talk = True
		elif name == "grav":
			g.grav_hold = True

	def _release(self, name):
		g = self.canvas_w.game
		if name == "fire_up":
			self.fire_hold = False
		elif name == "grav_up" and g is not None:
			g.grav_hold = False

	fire_hold = False

	def open_skills(self):
		g = self.canvas_w.game
		if g is None:
			return
		box = GridLayout(cols=1, spacing=dp(6), padding=dp(8))
		info = Label(text="XP: %d" % g.xp, size_hint_y=None, height=dp(30))
		box.add_widget(info)
		for key, data in SKILL_TREE.items():
			b = Button(text="%s (%d XP)\n%s" % (data["nome"], data["custo"], data["desc"]),
				size_hint_y=None, height=dp(64), font_size=dp(13))
			def buy(_b, k=key):
				res = g.buy_skill(k)
				info.text = "XP: %d - %s" % (g.xp, res)
			b.bind(on_press=buy)
			box.add_widget(b)
		pop = Popup(title="Poderes", content=box, size_hint=(0.7, 0.8))
		pop.open()

	def save(self):
		g = self.canvas_w.game
		if g is not None:
			save_game(g.to_state())
			g.set_msg("Progresso salvo!", 2.0)

	def menu(self):
		self.save()
		self.app.show_menu()

	def update_hud(self, g):
		isl = _island_name(g.px, g.pz)
		fly = " | VOANDO" if g.flying else ""
		self.hud_top.text = "%s | HP %d/%d | XP %d%s\nJoystick esquerdo: andar | Arraste direita: camera" % (
			isl, int(g.hp), g.max_hp, g.xp, fly)
		self.hud_msg.text = g.msg if g.msg_t > 0 else ""
		if self.fire_hold:
			g.want_fire = True

	def on_enter(self):
		self.canvas_w.build_world_once()
		g = self.canvas_w.game
		if g is None:
			g = Game(load_game())
			g.on_crater = self.canvas_w.on_crater
			self.canvas_w.game = g
		Clock.schedule_interval(self._tick, 1 / 60.0)

	def on_leave(self):
		Clock.unschedule(self._tick)

	def _tick(self, dt):
		try:
			self.canvas_w.draw_joystick()
			self.canvas_w.tick(dt)
		except Exception:
			self.hud_msg.text = traceback.format_exc()[-600:]
			Clock.unschedule(self._tick)


def _island_name(x, z):
	from world_data import _island_at
	hit = _island_at(x, z)
	return hit[1]["name"] if hit else "Mar aberto"


class MenuScreen(Screen):
	def __init__(self, app, **kw):
		super().__init__(**kw)
		self.app = app
		lay = BoxLayout(orientation="vertical", padding=dp(30), spacing=dp(12))
		lay.add_widget(Label(text="A Jornada de Jason\nEcos de Yarin", font_size=dp(26), bold=True,
			halign="center", size_hint_y=0.45))
		for text, cb in [("Continuar", lambda *_: app.start_game(False)),
				("Novo jogo", lambda *_: app.start_game(True)),
				("Sair", lambda *_: App.get_running_app().stop())]:
			b = Button(text=text, size_hint_y=None, height=dp(52), font_size=dp(18), bold=True)
			b.bind(on_press=cb)
			lay.add_widget(b)
		self.add_widget(lay)


class AJornadaApp(App):
	def build(self):
		self.sens = 1.0
		self.sm = ScreenManager()
		self.menu_screen = MenuScreen(self, name="menu")
		self.world_screen = WorldScreen(self, name="world")
		self.sm.add_widget(self.menu_screen)
		self.sm.add_widget(self.world_screen)
		return self.sm

	def on_start(self):
		Window.clearcolor = FOG

	def start_game(self, new):
		from world_data import default_state
		canvas = self.world_screen.canvas_w
		if new:
			canvas.game = None
			st = default_state()
			save_game(st)
		self.sm.current = "world"

	def show_menu(self):
		self.sm.current = "menu"



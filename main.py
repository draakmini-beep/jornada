import traceback
from kivy.app import App
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp


def mostrar_erro(texto):
    class ErroApp(App):
        def build(self):
            sv = ScrollView()
            lb = Label(text=texto, size_hint_y=None, halign="left", valign="top", font_size=dp(12))
            lb.bind(width=lambda w, s: setattr(w, "text_size", (s, None)))
            lb.bind(texture_size=lambda w, s: setattr(w, "height", s[1]))
            sv.add_widget(lb)
            return sv
    ErroApp().run()


try:
    import jogo_principal
    jogo_principal.AJornadaApp().run()
except Exception:
    mostrar_erro("ERRO AO ABRIR:\n\n" + traceback.format_exc())

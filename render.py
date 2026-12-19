from kivy.graphics import RenderContext, Mesh, Callback
from kivy.graphics.transformation import Matrix
from kivy.graphics.opengl import glEnable, glDisable, glClear, GL_DEPTH_TEST, GL_DEPTH_BUFFER_BIT

VS = """
#ifdef GL_ES
precision highp float;
#endif
attribute vec3 v_pos;
attribute vec4 v_col;
uniform mat4 u_proj;
uniform mat4 u_view;
varying vec4 frag_color;
varying vec2 tex_coord0;
varying float f_dist;
void main(void){
    vec4 eye = u_view * vec4(v_pos, 1.0);
    f_dist = length(eye.xyz);
    tex_coord0 = vec2(0.0);
    frag_color = vec4(v_col.rgb * v_col.a, 1.0);
    gl_Position = u_proj * eye;
}
"""

FS = """
#ifdef GL_ES
precision highp float;
#endif
uniform vec3 u_fog;
uniform float u_fog_near;
uniform float u_fog_far;
varying vec4 frag_color;
varying vec2 tex_coord0;
varying float f_dist;
void main(void){
    float fog = clamp((f_dist - u_fog_near) / (u_fog_far - u_fog_near), 0.0, 1.0);
    gl_FragColor = vec4(mix(frag_color.rgb, u_fog, fog), 1.0);
}
"""

FMT = [(b'v_pos', 3, 'float'), (b'v_col', 4, 'float')]
MAX_VERTS = 40000  # margem abaixo do limite de 16 bits dos indices


class Scene:
    """Desenha malhas com um shader proprio. Matrizes sao objetos Matrix (nao tuplas)."""

    def __init__(self):
        self.rc = RenderContext()
        self.rc.shader.vs = VS
        self.rc.shader.fs = FS
        self.meshes = []
        self.proj = Matrix()
        self.view = Matrix()
        self.rc['u_proj'] = self.proj
        self.rc['u_view'] = self.view
        self.rc['u_fog'] = (0.55, 0.78, 0.98)
        self.rc['u_fog_near'] = 180.0
        self.rc['u_fog_far'] = 1100.0
        self.depth_cb = Callback(self._depth_on)
        self.depth_off_cb = Callback(self._depth_off)

    def _depth_on(self, ins):
        glEnable(GL_DEPTH_TEST)
        glClear(GL_DEPTH_BUFFER_BIT)

    def _depth_off(self, ins):
        glDisable(GL_DEPTH_TEST)

    def attach(self, canvas):
        canvas.add(self.rc)
        canvas.add(self.depth_off_cb)

    def set_camera(self, w, h, eye, target):
        p = Matrix()
        p.perspective(65.0, max(0.1, w / float(max(1, h))), 0.3, 1400.0)
        v = Matrix().look_at(eye[0], eye[1], eye[2], target[0], target[1], target[2], 0.0, 1.0, 0.0)
        self.proj = p
        self.view = v
        self.rc['u_proj'] = p
        self.rc['u_view'] = v

    def set_fog(self, color, near, far):
        self.rc['u_fog'] = color
        self.rc['u_fog_near'] = near
        self.rc['u_fog_far'] = far

    def add_chunks(self, chunks):
        """chunks: lista de (vertices, indices). Cada um vira uma Mesh."""
        with self.rc:
            for verts, idx in chunks:
                if idx:
                    self.meshes.append(Mesh(vertices=verts, indices=idx, fmt=FMT, mode='triangles'))


class Builder:
    """Acumula triangulos com cor por vertice. cor = (r, g, b) e sombra s (0..1.2)."""

    def __init__(self):
        self.v = []
        self.i = []
        self.n = 0
        self.chunks = []

    def _flush_if_full(self):
        if self.n >= MAX_VERTS:
            self.chunks.append((self.v, self.i))
            self.v, self.i, self.n = [], [], 0

    def tri(self, a, b, c, col, s=1.0):
        self._flush_if_full()
        base = self.n
        for x, y, z in (a, b, c):
            self.v.extend((x, y, z, col[0], col[1], col[2], s))
        self.i.extend((base, base + 1, base + 2))
        self.n += 3

    def quad(self, a, b, c, d, col, s=1.0):
        self._flush_if_full()
        base = self.n
        for x, y, z in (a, b, c, d):
            self.v.extend((x, y, z, col[0], col[1], col[2], s))
        self.i.extend((base, base + 1, base + 2, base, base + 2, base + 3))
        self.n += 4

    def box(self, cx, cy, cz, sx, sy, sz, col, side=0.78):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        x0, x1, y0, y1, z0, z1 = cx - hx, cx + hx, cy - hy, cy + hy, cz - hz, cz + hz
        self.quad((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1), col, 1.0)      # topo
        self.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), col, side)     # frente
        self.quad((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), col, side * 0.6)  # tras
        self.quad((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), col, side * 0.8)  # esquerda
        self.quad((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), col, side * 0.85)  # direita

    def quadv(self, pts, cols, s=1.0):
        """quad com cor diferente em cada vertice (cols: 4 tuplas rgb)."""
        self._flush_if_full()
        base = self.n
        for (x, y, z), c in zip(pts, cols):
            self.v.extend((x, y, z, c[0], c[1], c[2], s))
        self.i.extend((base, base + 1, base + 2, base, base + 2, base + 3))
        self.n += 4

    def done(self):
        if self.n:
            self.chunks.append((self.v, self.i))
            self.v, self.i, self.n = [], [], 0
        return self.chunks

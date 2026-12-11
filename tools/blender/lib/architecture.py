"""
Kit de construções: peças prontas (base, estrutura, paredes, piso, escada, telhado) que já emitem a
malha visível E a colisão. Uma construção é um `Building`; `finish()` salva o .blend, exporta o .glb
(malha `<nome>` + colisão `<nome>_col`), renderiza a prévia padrão e imprime o relatório.

Espaço do jogo: x = direita, y = cima, z = frente (a fachada principal olha para +z). Metros.
Origem no centro da base, no chão. Pontos de planta são (x, z).

Texturas: cada face usa um material de lib/arch_style.py; as que se repetem são mapeadas em metros
(uma repetição a cada TILE_M), então qualquer peça nova fica na mesma densidade de pixels.

A colisão é feita de sólidos convexos (caixas, prismas, rampas, troncos de telhado). Cada um
recebe um número, gravado no UV da malha `<nome>_col`, e o jogo cria um colisor convexo por sólido
(world/building-collision.ts). Não escreva direto em `self.col`: use col_box, col_prism, col_ramp
ou o `col=True` das peças. (Com um colisor de triângulos soltos a Nagi travava no ar ao pular contra
bordas de 1,7 a 2,3 m.)

Colisão e a Nagi (cápsula de 0,35 m de raio e 1,80 m de altura):
  - anda em rampas de até ~40 graus e sobe degraus de até 0,38 m;
  - pula 1,40 m e agarra bordas de topo plano entre 1,3 e 2,1 m acima dos pés;
  - por isso todo telhado de telha tem uma "aba" plana de colisão no beiral (ver `roof`);
  - debaixo de um beiral baixo ela não consegue subir degrau sozinha (falta espaço sobre a cabeça):
    onde ela deve subir num piso, use `steps` (a colisão é uma rampa).
"""
import fcntl
import math
import os
import tempfile

import bpy
from mathutils import Vector

from . import arch_style as S
from . import export, preview
from .mesh import MeshBuilder, in_rect, to_bl

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TEXTURES = os.path.join(ROOT, 'frontend', 'public', 'assets', 'textures')
T = S.TILE_M
AXIS = {'x': 0, 'y': 1, 'z': 2}
FASCIA = 0.45  # altura da face vertical de colisão no beiral (onde o "peito" da Nagi encosta ao pendurar)


def _emit(mb, pts, uvs, out=None):
    """Uma face em `mb`. Pontos repetidos são descartados; `out` diz para que lado a face olha."""
    P, U = [], []
    for p, uv in zip(pts, uvs):
        p = Vector(p)
        if P and (p - P[-1]).length < 1e-4:
            continue
        P.append(p)
        U.append(tuple(uv))
    while len(P) > 1 and (P[0] - P[-1]).length < 1e-4:
        P.pop()
        U.pop()
    if len(P) < 3:
        return
    if out is not None:
        n = Vector()
        for i in range(1, len(P) - 1):
            n += (P[i] - P[0]).cross(P[i + 1] - P[0])
        if n.dot(Vector(out)) < 0:
            P.reverse()
            U.reverse()
    base = len(mb.verts)
    mb.verts += P
    mb.weights += [{} for _ in P]
    mb.faces.append(tuple(range(base, base + len(P))))
    mb.uvs.append(U)
    mb.smooth.append(False)


def _box(mb, lo, hi, along='y', faces='xXyYzZ'):
    """Caixa alinhada aos eixos. `faces`: minúscula = face do lado negativo, maiúscula = positivo."""
    lo, hi = list(lo), list(hi)
    for k in range(3):
        if lo[k] > hi[k]:
            lo[k], hi[k] = hi[k], lo[k]
    a = AXIS[along]
    for k in range(3):
        i, j = [n for n in range(3) if n != k]
        v_ax = a if a in (i, j) else (1 if 1 in (i, j) else 2)
        u_ax = j if v_ax == i else i
        for sign, key in ((-1, 'xyz'[k]), (1, 'XYZ'[k])):
            if key not in faces:
                continue
            pts = []
            for ci, cj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                p = [0.0, 0.0, 0.0]
                p[k] = hi[k] if sign > 0 else lo[k]
                p[i] = hi[i] if ci else lo[i]
                p[j] = hi[j] if cj else lo[j]
                pts.append(p)
            out = [0, 0, 0]
            out[k] = sign
            _emit(mb, pts, [(p[u_ax] / T, p[v_ax] / T) for p in pts], out)


def _beam(mb, a, b, w, h, ends=True, bottom=True):
    """Caixa orientada de `a` até `b`, com seção w (lado) x h (altura). O veio segue o comprimento."""
    a, b = Vector(a), Vector(b)
    d = b - a
    length = d.length
    if length < 1e-4:
        return
    d.normalize()
    side = Vector((0, 1, 0)).cross(d)
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    up = d.cross(side)

    def c(su, sv, end):
        return (b if end else a) + side * (su * w / 2) + up * (sv * h / 2)

    v0, v1 = 0.0, length / T
    quads = [
        ((c(-1, 1, 0), c(1, 1, 0), c(1, 1, 1), c(-1, 1, 1)), up, w),
        ((c(1, -1, 0), c(1, 1, 0), c(1, 1, 1), c(1, -1, 1)), side, h),
        ((c(-1, -1, 0), c(-1, 1, 0), c(-1, 1, 1), c(-1, -1, 1)), -side, h),
    ]
    if bottom:
        quads.append(((c(-1, -1, 0), c(1, -1, 0), c(1, -1, 1), c(-1, -1, 1)), -up, w))
    for pts, out, width in quads:
        _emit(mb, pts, [(0, v0), (width / T, v0), (width / T, v1), (0, v1)], out)
    if ends:
        for end, out in ((0, -d), (1, d)):
            pts = (c(-1, -1, end), c(1, -1, end), c(1, 1, end), c(-1, 1, end))
            _emit(mb, pts, [(0, 0), (w / T, 0), (w / T, h / T), (0, h / T)], out)


def spaced(a, b, step):
    """Pontos de `a` a `b`, igualmente espaçados, com passo de no máximo `step`."""
    n = max(1, math.ceil((b - a) / step - 1e-6))
    return [a + (b - a) * i / n for i in range(n + 1)]


class Building:
    def __init__(self, name, center=(0.0, 0.0)):
        self.name = name
        self.center = center  # um ponto de dentro: as paredes olham para longe dele
        self.parts = {}       # material -> MeshBuilder
        self.col = MeshBuilder()
        self.col_parts = 0    # quantos sólidos convexos a colisão já tem
        self.roofs = []       # medidas de cada telhado, para o relatório

    def mb(self, mat):
        if mat not in S.MATERIALS:
            raise ValueError(f'material desconhecido: {mat} (use os nomes de lib/arch_style.py)')
        return self.parts.setdefault(mat, MeshBuilder())

    @property
    def triangles(self):
        return sum(m.triangles for m in self.parts.values())

    # =================== peças básicas ===================
    def quad(self, mat, pts, uvs=None, out=None, rect=None):
        """
        Face livre (3 ou 4 pontos). Sem `uvs`, a textura é projetada em metros pela direção da face.
        `rect`: retângulo do atlas de painéis (S.PANEL[...]); aí `uvs` vão de 0 a 1 dentro dele.
        """
        pts = [Vector(p) for p in pts]
        if uvs is None:
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
            if abs(n.y) > 0.7:
                uvs = [(p.x / T, p.z / T) for p in pts]
            else:
                t = Vector((0, 1, 0)).cross(n).normalized()
                uvs = [(p.dot(t) / T, p.y / T) for p in pts]
        if rect is not None:
            uvs = [in_rect(rect, u, v) for u, v in uvs]
        _emit(self.mb(mat), pts, uvs, out)

    def box(self, mat, lo, hi, along='y', faces='xXyYzZ', col=False):
        """
        Caixa de `lo` (x, y, z) a `hi`. `along`: eixo que o veio da madeira segue ('x', 'y' ou 'z').
        `faces`: quais faces desenhar; minúscula = lado negativo do eixo, maiúscula = positivo
        (ex.: 'xXzZY' = tudo menos o fundo). Tire as faces que ninguém vê.
        """
        _box(self.mb(mat), lo, hi, along, faces)
        if col:
            self.col_box(lo, hi)

    def beam(self, mat, a, b, w=S.BEAM, h=S.BEAM, ends=True, bottom=True, col=False):
        """Viga em qualquer direção, do ponto `a` ao ponto `b` (pelo eixo), seção w x h."""
        _beam(self.mb(mat), a, b, w, h, ends, bottom)
        if col:
            start = len(self.col.faces)
            _beam(self.col, a, b, w, h)
            self._solid(start)

    def post(self, x, z, y0, y1, size=S.POST, mat=S.DARK, col=True):
        """Pilar solto de seção quadrada. Pilares de parede saem de `frame`."""
        s = size / 2
        self.box(mat, (x - s, y0, z - s), (x + s, y1, z + s), faces='xXzZ')
        if col:
            self.col_box((x - s, y0, z - s), (x + s, y1, z + s))

    # =================== colisão ===================
    def _solid(self, start):
        """Marca as faces de colisão criadas desde `start` como um sólido convexo (número no UV)."""
        if len(self.col.faces) == start:
            return
        self.col_parts += 1
        for i in range(start, len(self.col.faces)):
            self.col.uvs[i] = [(self.col_parts + 0.5, 0.5)] * len(self.col.faces[i])

    def col_box(self, lo, hi):
        start = len(self.col.faces)
        _box(self.col, lo, hi)
        self._solid(start)

    def col_prism(self, plan, y0, y1):
        """Sólido de colisão: polígono convexo de planta [(x, z), ...] levantado de y0 a y1."""
        start = len(self.col.faces)
        cx = sum(p[0] for p in plan) / len(plan)
        cz = sum(p[1] for p in plan) / len(plan)
        zero = [(0, 0)] * 4
        for (ax, az), (bx, bz) in zip(plan, plan[1:] + plan[:1]):
            mid = Vector(((ax + bx) / 2 - cx, 0, (az + bz) / 2 - cz))
            _emit(self.col, [(ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az)], zero, mid)
        _emit(self.col, [(x, y1, z) for x, z in plan], [(0, 0)] * len(plan), (0, 1, 0))
        _emit(self.col, [(x, y0, z) for x, z in plan], [(0, 0)] * len(plan), (0, -1, 0))
        self._solid(start)

    def col_ramp(self, top, direction, width, length, bottom_y=0.0):
        """Rampa de colisão: desce de `top` (x, y, z, meio da borda de cima) até `bottom_y`."""
        start = len(self.col.faces)
        d, s, top = self._dir(direction, top)
        half = s * (width / 2)
        far = top + d * length
        far.y = bottom_y
        foot = Vector((top.x, bottom_y, top.z))
        zero = [(0, 0)] * 4
        _emit(self.col, [top - half, top + half, far + half, far - half], zero, d + Vector((0, 1, 0)))
        _emit(self.col, [top - half, top + half, foot + half, foot - half], zero, -d)
        _emit(self.col, [foot - half, foot + half, far + half, far - half], zero, (0, -1, 0))
        for sign in (1, -1):
            _emit(self.col, [top + half * sign, foot + half * sign, far + half * sign], zero[:3], s * sign)
        self._solid(start)

    @staticmethod
    def _dir(direction, top):
        d = {'+x': (1, 0, 0), '-x': (-1, 0, 0), '+z': (0, 0, 1), '-z': (0, 0, -1)}[direction]
        d = Vector(d)
        return d, Vector((0, 1, 0)).cross(d), Vector(top)

    # =================== base, piso, escada ===================
    def base(self, rect, h=0.3, mat=S.STONE, col=True):
        """Base de pedra sob a construção. rect = (x0, z0, x1, z1)."""
        x0, z0, x1, z1 = rect
        self.box(mat, (x0, 0, z0), (x1, h, z1), faces='xXzZY', col=col)

    def deck(self, rect, y=S.FLOOR_H, thickness=0.1, mat=S.WOOD, along='x', supports=True, col=True):
        """
        Piso elevado de tábuas (serve de varanda: ponha um deck maior que as paredes).
        `along`: direção das tábuas. A colisão é um bloco maciço do chão até o piso.
        """
        x0, z0, x1, z1 = rect
        self.box(mat, (x0, y - thickness, z0), (x1, y, z1), along=along)
        if supports and y - thickness > 0.05:
            s = 0.07
            xs, zs = spaced(x0 + 0.12, x1 - 0.12, S.KEN), spaced(z0 + 0.12, z1 - 0.12, S.KEN)
            edge = [(x, z) for x in xs for z in (zs[0], zs[-1])] + [(x, z) for z in zs[1:-1] for x in (xs[0], xs[-1])]
            for x, z in edge:
                self.box(S.DARK, (x - s, 0, z - s), (x + s, y - thickness, z + s), faces='xXzZ')
        if col:
            self.col_box((x0, 0, z0), (x1, y, z1))

    def steps(self, top, direction, width, bottom_y=0.0, rise=0.19, run=0.3, mat=S.WOOD, col=True):
        """
        Escada que desce de `top` = (x, y, z), o meio da borda do piso de cima, na direção dada
        ('+x', '-x', '+z' ou '-z'), até `bottom_y`. A colisão é uma rampa (a Nagi sobe andando).
        """
        d, s, top = self._dir(direction, top)
        height = top.y - bottom_y
        n = max(1, math.ceil(height / rise - 1e-6))
        step = height / n
        mb = self.mb(mat)
        half = s * (width / 2)
        for i in range(1, n):
            y = top.y - i * step
            near, far = top + d * ((i - 1) * run), top + d * (i * run)
            a, b = Vector((near.x, y, near.z)), Vector((far.x, y, far.z))
            a0, b0 = Vector((near.x, bottom_y, near.z)), Vector((far.x, bottom_y, far.z))
            w = width / T
            _emit(mb, [a - half, a + half, b + half, b - half], [(0, 0), (w, 0), (w, run / T), (0, run / T)], (0, 1, 0))
            _emit(mb, [b0 - half, b0 + half, b + half, b - half], [(0, 0), (w, 0), (w, step / T), (0, step / T)], d)
            for sign in (1, -1):
                pts = [a0 + half * sign, b0 + half * sign, b + half * sign, a + half * sign]
                _emit(mb, pts, [(0, 0), (run / T, 0), (run / T, y / T), (0, y / T)], s * sign)
        if col:
            self.col_ramp(top, direction, width, n * run, bottom_y)

    def railing(self, a, b, y, height=0.8, mat=S.DARK, col=True):
        """Guarda-corpo do ponto de planta `a` ao `b`, apoiado na altura `y`."""
        a, b = Vector((a[0], 0, a[1])), Vector((b[0], 0, b[1]))
        n = max(1, math.ceil((b - a).length / S.KEN - 1e-6))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            self.post(p.x, p.z, y, y + height + 0.06, size=0.09, mat=mat, col=False)
        for h, sec in ((height, 0.08), (height * 0.45, 0.05)):
            up = Vector((0, y + h, 0))
            self.beam(mat, a + up, b + up, sec, sec)
        if col:
            n_out = Vector((0, 1, 0)).cross(b - a).normalized() * 0.06
            plan = [(p.x, p.z) for p in (a + n_out, b + n_out, b - n_out, a - n_out)]
            self.col_prism(plan, y, y + height)

    # =================== estrutura e paredes ===================
    def frame(self, rect, y0, y1, nx, nz, mat=S.DARK, post=S.POST, beam=S.BEAM, sill=True, rail=None, col=True):
        """
        Estrutura aparente em volta de um retângulo (x0, z0, x1, z1): pilares a cada vão, viga no
        topo, soleira em baixo e, se `rail` (altura sobre y0) for dado, uma travessa no meio.
        Devolve os vãos de cada lado: {'front'|'back'|'left'|'right': [((x, z), (x, z)), ...]},
        da esquerda para a direita de quem olha de fora. Passe cada vão para `wall`.
        Colisão: um bloco só para o corpo inteiro (a Nagi não entra). Para um corpo aberto (portão,
        pavilhão), passe col=False e dê colisão aos pilares e paredes que existirem.
        """
        x0, z0, x1, z1 = rect
        xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
        zs = [z0 + (z1 - z0) * i / nz for i in range(nz + 1)]
        s = post / 2
        ring = [(x, z) for x in xs for z in (z0, z1)] + [(x, z) for z in zs[1:-1] for x in (x0, x1)]
        for x, z in ring:
            self.box(mat, (x - s, y0, z - s), (x + s, y1, z + s), faces='xXzZ')
        h = beam / 2
        levels = [(y1 - beam * 1.3, y1)]
        if sill:
            levels.append((y0, y0 + beam))
        if rail is not None:
            levels.append((y0 + rail - h, y0 + rail + h))
        for ya, yb in levels:
            self.box(mat, (x0 - s, ya, z1 - h), (x1 + s, yb, z1 + h), along='x', faces='ZyY')
            self.box(mat, (x0 - s, ya, z0 - h), (x1 + s, yb, z0 + h), along='x', faces='zyY')
            self.box(mat, (x1 - h, ya, z0 - s), (x1 + h, yb, z1 + s), along='z', faces='XyY')
            self.box(mat, (x0 - h, ya, z0 - s), (x0 + h, yb, z1 + s), along='z', faces='xyY')
        if col:
            self.col_box((x0, y0, z0), (x1, y1, z1))
        return {
            'front': [((xs[i], z1), (xs[i + 1], z1)) for i in range(nx)],
            'back': [((xs[i + 1], z0), (xs[i], z0)) for i in reversed(range(nx))],
            'right': [((x1, zs[i + 1]), (x1, zs[i])) for i in reversed(range(nz))],
            'left': [((x0, zs[i]), (x0, zs[i + 1])) for i in range(nz)],
        }

    def wall(self, a, b, y0, y1, kind=S.PLASTER, col=False, offset=0.0, panels=1, thickness=0.2):
        """
        Um pano de parede entre os pontos de planta `a` e `b`, de y0 a y1, visto só por fora
        (o lado de fora é o oposto a `self.center`).
        `kind`: um material que se repete (S.PLASTER, S.EARTH, S.WOOD, S.DARK, S.LACQUER, S.STONE)
        ou um painel do atlas ('shoji', 'door', 'lattice', 'shrine-door'); o painel é esticado no
        pano inteiro, ou repetido `panels` vezes lado a lado.
        Sem colisão por padrão (a de `frame` já fecha o corpo); numa parede solta, col=True cria
        uma placa de `thickness` para dentro.
        """
        a3, b3 = Vector((a[0], 0, a[1])), Vector((b[0], 0, b[1]))
        mid = (a3 + b3) / 2 - Vector((self.center[0], 0, self.center[1]))
        n = Vector((0, 1, 0)).cross(b3 - a3).normalized()
        if n.dot(mid) < 0:
            n = -n
        right = Vector((0, 1, 0)).cross(n)
        if (b3 - a3).dot(right) < 0:
            a3, b3 = b3, a3
        a3, b3 = a3 + n * offset, b3 + n * offset
        up0, up1 = Vector((0, y0, 0)), Vector((0, y1, 0))
        if kind in S.PANEL:
            mb = self.mb(S.PANELS)
            for i in range(panels):
                p, q = a3.lerp(b3, i / panels), a3.lerp(b3, (i + 1) / panels)
                uvs = [in_rect(S.PANEL[kind], u, v) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                _emit(mb, [p + up0, q + up0, q + up1, p + up1], uvs, n)
        else:
            u0, u1 = a3.dot(right) / T, b3.dot(right) / T
            uvs = [(u0, y0 / T), (u1, y0 / T), (u1, y1 / T), (u0, y1 / T)]
            _emit(self.mb(kind), [a3 + up0, b3 + up0, b3 + up1, a3 + up1], uvs, n)
        if col:
            back = n * thickness
            plan = [(p.x, p.z) for p in (a3, b3, b3 - back, a3 - back)]
            self.col_prism(plan, y0, y1)

    def panel(self, a, b, y0, y1, kind, panels=1, offset=0.03):
        """Painel aplicado sobre uma parede (janela, porta), um pouco para fora dela, sem colisão."""
        self.wall(a, b, y0, y1, kind, offset=offset, panels=panels)

    # =================== telhado ===================
    def roof(self, rect, plate_y, preset=S.ROOF_TILED, hip=0.0, axis=None, gable_mat=S.PLASTER,
             cut=None, col=True, **over):
        """
        Telhado sobre o retângulo das paredes `rect` = (x0, z0, x1, z1), cujo topo está em `plate_y`.
          hip    0 = duas águas (kirizuma) · 1 = quatro águas (yosemune; em planta quadrada vira
                 pirâmide, hogyo) · entre 0 e 1 = irimoya: quatro águas até essa fração da subida,
                 empena daí para cima (0,4 a 0,6 fica bom)
          axis   direção da cumeeira, 'x' ou 'z' (padrão: o lado maior)
          preset S.ROOF_TILED, S.ROOF_THATCH ou S.ROOF_BOARD; qualquer chave pode ser trocada por
                 argumento (pitch, sag, lift, overhang, thickness, verge = beiral do lado da empena,
                 gable_inset, hip_ridges, corner_span, lip...)
          gable_mat  material do triângulo da empena
          cut    corta o telhado nessa fração da subida (0 a 1): use quando há um andar em cima
                 (telhado em saia, como nos andares de um pagode)
        Colisão: sólido simples que acompanha o telhado, com uma aba plana de `lip` metros no
        beiral. É nela que a Nagi se pendura e sobe; as medidas ficam em `self.roofs` e saem no
        relatório. Devolve um dict com eave_y (topo do beiral), lip_y (aba de colisão) e ridge_y.
        """
        o = dict(preset)
        o.update(over)
        x0, z0, x1, z1 = rect
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        sx, sz = (x1 - x0) / 2, (z1 - z0) / 2
        if axis is None:
            axis = 'x' if sx >= sz else 'z'
        wx, wz = (sx, sz) if axis == 'x' else (sz, sx)  # local: X ao longo da cumeeira

        def W(lx, y, lz):
            return Vector((cx + lx, y, cz + lz)) if axis == 'x' else Vector((cx + lz, y, cz + lx))

        def D(lx, ly, lz):
            return Vector((lx, ly, lz)) if axis == 'x' else Vector((lz, ly, lx))

        mat, th, ov = o['mat'], o['thickness'], o['overhang']
        verge = o.get('verge', ov * 0.6)
        sag, lift = o['sag'], o['lift']
        ez = wz + ov
        ex = wx + (ov if hip > 0 else verge)
        rise = math.tan(o['pitch']) * ez
        tw = ov / ez  # fração da subida em que o telhado passa sobre a parede
        t_end = 1.0 if cut is None else cut
        if 0 < hip < tw or t_end <= tw:
            raise ValueError('hip e cut precisam passar da linha da parede (maiores que overhang / meia largura)')
        if ex - ez * min(hip, t_end) < -1e-6:
            raise ValueError('com hip > 0 a cumeeira tem de ficar no lado maior (troque axis ou reduza hip)')

        def hx(t):
            return ex - ez * min(t, hip)

        def hz(t):
            return ez * (1 - t)

        def prof(t):
            return rise * ((1 - sag) * t + sag * t * t)

        eave_y = plate_y + th - prof(tw)

        def y(t):
            return eave_y + prof(t)

        # Fiadas da subida: beiral, linha da parede, quebra do irimoya, cumeeira (+ divisões se curvo)
        marks = sorted({0.0, tw, t_end} | ({hip} if tw < hip < t_end else set()))
        curved = abs(sag) > 1e-6
        ts = [0.0]
        for a, b in zip(marks, marks[1:]):
            n = max(1, math.ceil((b - a) / 0.3 - 1e-6)) if curved and a >= tw - 1e-9 else 1
            ts += [a + (b - a) * (i + 1) / n for i in range(n)]
        arc = [0.0]
        for a, b in zip(ts, ts[1:]):
            arc.append(arc[-1] + math.hypot(ez * (b - a), prof(b) - prof(a)))
        rows = list(zip(range(len(ts) - 1), ts, ts[1:]))

        # Colunas ao longo do beiral: só a fiada do beiral precisa delas, para o canto levantar em curva
        span = o.get('corner_span', 1.6)

        def columns(half):
            if lift <= 0:
                return [-1.0, 1.0], 1.0
            k = min(span, half * 0.8) / half
            return [-1.0, -(1 - k / 2), -(1 - k), (1 - k), (1 - k / 2), 1.0], k

        cols_z, kz = columns(ex)
        cols_x, kx = columns(ez)

        def curl(f, k, t):
            if lift <= 0 or t >= tw:
                return 0.0
            c = max(0.0, (abs(f) - (1 - k)) / k)
            return lift * c * c * (1 - t / tw) ** 2

        def PZ(sgn, f, t, drop=0.0):  # ponto das águas da frente (+z) e de trás (-z)
            return W(f * hx(t), y(t) + curl(f, kz, t) - drop, sgn * hz(t))

        def PX(sgn, f, t, drop=0.0):  # ponto das águas das pontas (+x e -x)
            return W(sgn * hx(t), y(t) + curl(f, kx, t) - drop, f * hz(t))

        def cols_of(i, cols):
            return cols if i == 0 else [-1.0, 1.0]

        top, soffit = self.mb(mat), self.mb(o['soffit_mat'])
        edge = self.mb(o.get('edge_mat', mat))
        has_gable = hip < t_end - 1e-9
        ends = hip > 0  # há águas nas pontas

        # --- águas ---
        for sgn in (1, -1):
            for i, t0, t1 in rows:
                for f0, f1 in zip(cols_of(i, cols_z), cols_of(i, cols_z)[1:]):
                    pts = [PZ(sgn, f0, t0), PZ(sgn, f1, t0), PZ(sgn, f1, t1), PZ(sgn, f0, t1)]
                    uvs = [(f0 * hx(t0) / T, arc[i] / T), (f1 * hx(t0) / T, arc[i] / T),
                           (f1 * hx(t1) / T, arc[i + 1] / T), (f0 * hx(t1) / T, arc[i + 1] / T)]
                    _emit(top, pts, uvs, D(0, 1, sgn * 0.3))
                    if t1 <= tw + 1e-9:  # forro do beiral
                        low = [PZ(sgn, f0, t0, th), PZ(sgn, f1, t0, th), PZ(sgn, f1, t1, th), PZ(sgn, f0, t1, th)]
                        _emit(soffit, low, [(u, v) for u, v in uvs], (0, -1, 0))
                    if i == 0:  # borda do beiral
                        pts = [PZ(sgn, f0, 0), PZ(sgn, f1, 0), PZ(sgn, f1, 0, th), PZ(sgn, f0, 0, th)]
                        u0, u1 = f0 * ex / T, f1 * ex / T
                        _emit(edge, pts, [(u0, th / T), (u1, th / T), (u1, 0), (u0, 0)], D(0, 0, sgn))
        if ends:
            for sgn in (1, -1):
                for i, t0, t1 in rows:
                    if t1 > hip + 1e-9:
                        continue
                    for f0, f1 in zip(cols_of(i, cols_x), cols_of(i, cols_x)[1:]):
                        pts = [PX(sgn, f0, t0), PX(sgn, f1, t0), PX(sgn, f1, t1), PX(sgn, f0, t1)]
                        uvs = [(f0 * hz(t0) / T, arc[i] / T), (f1 * hz(t0) / T, arc[i] / T),
                               (f1 * hz(t1) / T, arc[i + 1] / T), (f0 * hz(t1) / T, arc[i + 1] / T)]
                        _emit(top, pts, uvs, D(sgn * 0.3, 1, 0))
                        if t1 <= tw + 1e-9:
                            low = [PX(sgn, f0, t0, th), PX(sgn, f1, t0, th), PX(sgn, f1, t1, th), PX(sgn, f0, t1, th)]
                            _emit(soffit, low, uvs, (0, -1, 0))
                        if i == 0:
                            pts = [PX(sgn, f0, 0), PX(sgn, f1, 0), PX(sgn, f1, 0, th), PX(sgn, f0, 0, th)]
                            u0, u1 = f0 * ez / T, f1 * ez / T
                            _emit(edge, pts, [(u0, th / T), (u1, th / T), (u1, 0), (u0, 0)], D(sgn, 0, 0))

        # --- empena: triângulo de parede, borda (tábua de empena) e forro do beiral lateral ---
        if has_gable:
            g0 = hip if ends else tw       # onde a empena começa
            v0 = hip if ends else 0.0      # onde a borda lateral começa
            xg = hx(hip) - (o.get('gable_inset', 0.4) if ends else verge)
            gable, barge = self.mb(gable_mat), self.mb(o.get('verge_mat', o['ridge_mat']))

            def gy(t):
                return plate_y if (not ends and abs(t - tw) < 1e-9) else y(t) - 0.03

            for sgn in (1, -1):
                for i, t0, t1 in rows:
                    if t0 >= g0 - 1e-9:
                        pts = [W(sgn * xg, gy(t0), -hz(t0)), W(sgn * xg, gy(t0), hz(t0)),
                               W(sgn * xg, gy(t1), hz(t1)), W(sgn * xg, gy(t1), -hz(t1))]
                        uvs = [(-hz(t0) / T, gy(t0) / T), (hz(t0) / T, gy(t0) / T),
                               (hz(t1) / T, gy(t1) / T), (-hz(t1) / T, gy(t1) / T)]
                        _emit(gable, pts, uvs, D(sgn, 0, 0))
                    for zs in (1, -1):
                        if t0 >= v0 - 1e-9:
                            pts = [PZ(zs, sgn, t0), PZ(zs, sgn, t1), PZ(zs, sgn, t1, th), PZ(zs, sgn, t0, th)]
                            uvs = [(0, arc[i] / T), (0, arc[i + 1] / T), (th / T, arc[i + 1] / T), (th / T, arc[i] / T)]
                            _emit(barge, pts, uvs, D(sgn, 0, 0))
                        if t0 >= g0 - 1e-9:
                            fa, fb = sgn * xg / hx(t0), sgn * xg / hx(t1)
                            low = [PZ(zs, fa, t0, th), PZ(zs, sgn, t0, th), PZ(zs, sgn, t1, th), PZ(zs, fb, t1, th)]
                            uvs = [(xg / T, arc[i] / T), (hx(t0) / T, arc[i] / T),
                                   (hx(t1) / T, arc[i + 1] / T), (xg / T, arc[i + 1] / T)]
                            _emit(soffit, low, uvs, (0, -1, 0))
                if ends:  # degrau entre a água da ponta e a empena recuada
                    pts = [W(sgn * xg, y(hip), -hz(hip)), W(sgn * xg, y(hip), hz(hip)),
                           W(sgn * hx(hip), y(hip), hz(hip)), W(sgn * hx(hip), y(hip), -hz(hip))]
                    _emit(top, pts, [(p.x / T, p.z / T) for p in pts], (0, 1, 0))

        # --- cumeeira e espigões ---
        rw, rh = o['ridge']
        ridge_y = y(t_end)
        if cut is None and hx(1) > 0.15:
            ext = 0.12 if ends else 0.0
            lo, hi = W(-hx(1) - ext, ridge_y - 0.06, -rw / 2), W(hx(1) + ext, ridge_y + rh, rw / 2)
            self.box(o['ridge_mat'], lo, hi, along=axis, faces='xXzZY')
            ridge_y += rh
        if ends and o.get('hip_ridges', mat == S.KAWARA):
            for sx_ in (1, -1):
                for sz_ in (1, -1):
                    for i, t0, t1 in rows:
                        if t1 > hip + 1e-9:
                            continue
                        lift_ = Vector((0, 0.03, 0))
                        self.beam(o['ridge_mat'], PZ(sz_, sx_, t0) + lift_, PZ(sz_, sx_, t1) + lift_, 0.24, 0.14,
                                  ends=(i == 0), bottom=False)

        # --- colisão: aba plana no beiral + sólido que acompanha as águas ---
        lip = min(o.get('lip', 0.9), ez * 0.6)
        tl = lip / ez
        lip_y = y(tl / 2)
        if col:
            plan = [(p.x, p.z) for p in (W(-ex, 0, -ez), W(ex, 0, -ez), W(ex, 0, ez), W(-ex, 0, ez))]
            self.col_prism(plan, lip_y - (FASCIA if lip > 0 else th), lip_y)
            extra = {hip} if ends else set()
            if curved:
                extra.add((tl + t_end) / 2)
            tc = sorted({tl, t_end} | {t for t in extra if tl + 0.08 < t < t_end - 0.08})
            zero = [(0, 0)] * 4

            def yc(t):
                return lip_y if t == tl else y(t)

            for t0, t1 in zip(tc, tc[1:]):
                start = len(self.col.faces)
                for sgn in (1, -1):
                    _emit(self.col, [W(-hx(t0), yc(t0), sgn * hz(t0)), W(hx(t0), yc(t0), sgn * hz(t0)),
                                     W(hx(t1), yc(t1), sgn * hz(t1)), W(-hx(t1), yc(t1), sgn * hz(t1))],
                          zero, D(0, 0.5, sgn))
                    _emit(self.col, [W(sgn * hx(t0), yc(t0), -hz(t0)), W(sgn * hx(t0), yc(t0), hz(t0)),
                                     W(sgn * hx(t1), yc(t1), hz(t1)), W(sgn * hx(t1), yc(t1), -hz(t1))],
                          zero, D(sgn, 0.5, 0))
                if cut is not None and t1 == tc[-1]:
                    _emit(self.col, [W(-hx(t1), y(t1), -hz(t1)), W(hx(t1), y(t1), -hz(t1)),
                                     W(hx(t1), y(t1), hz(t1)), W(-hx(t1), y(t1), hz(t1))], zero, (0, 1, 0))
                self._solid(start)  # cada tronco entre duas fiadas é convexo

        info = dict(eave_y=y(0), lip_y=lip_y, ridge_y=ridge_y, plate_y=plate_y,
                    half=(ex, ez) if axis == 'x' else (ez, ex), axis=axis)
        self.roofs.append(info)
        return info


# =================== fechar, exportar e mostrar ===================
def _bounds(buildings, offsets):
    lo, hi = Vector((1e9, 1e9, 1e9)), Vector((-1e9, -1e9, -1e9))
    for b, off in zip(buildings, offsets):
        for mb in list(b.parts.values()) + [b.col]:
            for v in mb.verts:
                p = v + off
                lo = Vector((min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)))
                hi = Vector((max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)))
    return lo, hi


def _visual_object(building, materials):
    verts, faces, uvs, index = [], [], [], []
    names = [m for m in S.MATERIALS if m in building.parts]
    for mi, name in enumerate(names):
        mb = building.parts[name]
        base = len(verts)
        verts += [to_bl(v) for v in mb.verts]
        faces += [tuple(i + base for i in f) for f in mb.faces]
        uvs += mb.uvs
        index += [mi] * len(mb.faces)
    mesh = bpy.data.meshes.new(building.name)
    mesh.from_pydata(verts, [], faces)
    layer = mesh.uv_layers.new(name='UVMap')
    for poly in mesh.polygons:
        for loop_index, uv in zip(poly.loop_indices, uvs[poly.index]):
            layer.data[loop_index].uv = uv
    mesh.polygons.foreach_set('material_index', index)
    for name in names:
        mesh.materials.append(materials[name])
    mesh.update()
    obj = bpy.data.objects.new(building.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _scale_figure(material):
    """Boneco de 1,60 m, só para dar escala na prévia (não é exportado)."""
    mb = MeshBuilder()
    _box(mb, (-0.2, 0, -0.12), (0.2, 1.36, 0.12))
    _box(mb, (-0.11, 1.38, -0.11), (0.11, 1.6, 0.11))
    return mb.to_object('scale-figure', material)


def finish(buildings, name=None, budget=1500, cols=None, gap=2.0, res=(640, 540), models_dir=None, sunk=()):
    """
    Fecha uma construção (ou uma lista de peças que vão no mesmo .glb, cada uma com a sua origem):
      assets-src/<name>.blend · frontend/public/assets/models/<name>.glb · docs/previews/<name>.png
    A prévia tem seis quadros: 3/4 de frente, 3/4 de trás, frente, lado, topo e a colisão (laranja),
    com um boneco de 1,60 m. `budget`: limite de triângulos por peça (avisa se passar).
    `models_dir`: outra pasta para o .glb (a folha de teste do kit não vai para o jogo).
    `sunk`: nomes das peças que podem descer abaixo do chão (estacas de píer, roda de moinho).
    """
    buildings = list(buildings) if isinstance(buildings, (list, tuple)) else [buildings]
    name = name or buildings[0].name
    export.reset_scene()
    bpy.context.preferences.filepaths.save_version = 0  # sem .blend1

    materials = {}
    for mat in S.MATERIALS:
        if any(mat in b.parts for b in buildings):
            materials[mat] = preview.make_material(mat, bpy.data.images.load(os.path.join(TEXTURES, f'{mat}.png')))
    col_mat = preview.flat_material('col', (0.9, 0.42, 0.08))

    visuals, colliders = [], []
    for b in buildings:
        visuals.append(_visual_object(b, materials))
        colliders.append(b.col.to_object(f'{b.name}_col', col_mat))
    glb = os.path.join(models_dir or os.path.join(ROOT, 'frontend', 'public', 'assets', 'models'), f'{name}.glb')
    size = export.export_glb(glb, visuals + colliders, images=False)

    # Peças lado a lado (só no .blend e na prévia; no .glb cada uma fica na própria origem)
    cols = cols or len(buildings)
    offsets, x, z, row_depth = [], 0.0, 0.0, 0.0
    for i, b in enumerate(buildings):
        lo, hi = _bounds([b], [Vector()])
        if i and i % cols == 0:
            x, z, row_depth = 0.0, z - row_depth - gap, 0.0
        offsets.append(Vector((x - lo.x, 0, z - hi.z)))
        x += hi.x - lo.x + gap
        row_depth = max(row_depth, hi.z - lo.z)
    lo, hi = _bounds(buildings, offsets)
    shift = Vector(((lo.x + hi.x) / 2, 0, (lo.z + hi.z) / 2))
    offsets = [o - shift for o in offsets]
    for obj_v, obj_c, off in zip(visuals, colliders, offsets):
        obj_v.location = obj_c.location = to_bl(off)
    lo, hi = lo - shift, hi - shift

    figure = _scale_figure(preview.flat_material('scale-figure', (0.1, 0.75, 0.9)))
    figure.location = to_bl((hi.x + 0.7, 0, hi.z + 0.3))
    hi = Vector((hi.x + 1.0, hi.y, hi.z + 0.5))

    preview.setup_scene()
    center = to_bl(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2))
    wide, deep, tall = hi.x - lo.x, hi.z - lo.z, hi.y - lo.y
    aspect = res[0] / res[1]
    diag = math.hypot(wide, deep)

    def fit(width, height):
        return max(width, height * aspect) * 1.08

    tiles = [
        dict(az=35, el=24, size=fit(diag * 0.9, tall + diag * 0.35), hide=colliders),
        dict(az=215, el=24, size=fit(diag * 0.9, tall + diag * 0.35), hide=colliders),
        dict(az=0, el=4, size=fit(wide, tall), hide=colliders),
        dict(az=90, el=4, size=fit(deep, tall), hide=colliders),
        dict(az=0, el=89.9, size=fit(wide, deep), hide=colliders),
        dict(az=35, el=24, size=fit(diag * 0.9, tall + diag * 0.35), hide=visuals),
    ]
    for tile in tiles:
        tile['center'] = center
    png = os.path.join(ROOT, 'docs', 'previews', f'{name}.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    # Um render de cada vez na máquina, mesmo com vários Blenders rodando em paralelo
    with open(os.path.join(tempfile.gettempdir(), 'minasoko-blender-render.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        preview.render_grid(png, tiles, cols=3, res=res)
    export.save_blend(os.path.join(ROOT, 'assets-src', f'{name}.blend'))

    tag = name.upper().replace('-', '_')
    for b in buildings:
        lo_b, hi_b = _bounds([b], [Vector()])
        per = ' '.join(f'{m.replace("arch-", "")}={b.parts[m].triangles}' for m in S.MATERIALS if m in b.parts)
        print(f'{tag} peca={b.name} triangulos={b.triangles} ({per}) colisao={b.col.triangles} em {b.col_parts} solidos '
              f'tamanho={hi_b.x - lo_b.x:.2f}x{hi_b.y:.2f}x{hi_b.z - lo_b.z:.2f} m')
        for r in b.roofs:
            print(f'{tag} peca={b.name} telhado: placa={r["plate_y"]:.2f} beiral={r["eave_y"]:.2f} '
                  f'aba_de_colisao={r["lip_y"]:.2f} cumeeira={r["ridge_y"]:.2f} m')
        if b.triangles > budget:
            print(f'{tag} AVISO peca={b.name} passou do orcamento: {b.triangles} > {budget} triangulos')
        loose = sum(1 for uv in b.col.uvs if uv[0][0] < 1)
        if loose:
            print(f'{tag} AVISO peca={b.name} tem {loose} faces de colisao fora de um solido convexo '
                  f'(escritas direto em b.col): use col_box, col_prism ou col_ramp')
        if b.col.triangles > 160:
            print(f'{tag} AVISO peca={b.name} colisao pesada: {b.col.triangles} triangulos (ideal ate 150)')
        if lo_b.y < -0.01 and b.name not in sunk:
            print(f'{tag} AVISO peca={b.name} tem geometria abaixo do chao (y={lo_b.y:.2f})')
    print(f'{tag}_OK pecas={len(buildings)} glb={size / 1024:.0f} KB previa=docs/previews/{name}.png')

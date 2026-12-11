"""
Tralha da vila: seis objetos leves, espalhados às dezenas pelo mapa. Vão no mesmo .glb, cada um com a
origem no centro da própria base e a frente para +z.

  cart          carroça de mão de duas rodas (daihachi-guruma), inclinada, com os varais no chão e
                uma carga amarrada (dois fardos de palha e uma caixa)
  barrels       três barris de saquê/missô (taru): dois em pé, um deles com a tampa embrulhada em
                palha e corda, e um deitado na frente, calçado
  rice-bales    pilha de seis fardos de arroz (tawara), 3 + 2 + 1
  rice-rack     varal de secar arroz (hasa): dois cavaletes de bambu e uma vara comprida coberta de
                feixes pendurados
  haystack      monte de feno em volta de um mastro, com corda
  notice-board  quadro de avisos oficial (kōsatsu): dois postes sobre base de pedra, telhadinho de
                tábuas e três tábuas de aviso penduradas

Jogo: a Nagi esbarra em todos. Sobe pulando na carroça (estrado em rampa e carga), nos barris e nos
fardos (em dois degraus); o varal tem uma placa fina mais baixa que os feixes, que ela pula correndo como a
cerca; o monte de feno é um prisma a prumo mais alto que o pulo, fechado em ponta, e o telhadinho do
quadro de avisos é um sólido de quatro águas fora do alcance dos pés: nenhum tem topo plano onde se
pendurar.

Rodar:  blender -b -P tools/blender/build-village-props.py   (ou: npm run assets:build -- village-props)
Gera:   assets-src/village-props.blend, frontend/public/assets/models/village-props.glb,
        docs/previews/village-props.png
"""
import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M
CANE = 1 / 16             # largura de uma vara na textura de bambu
BUDGET = {'cart': 350, 'barrels': 300, 'rice-bales': 250, 'rice-rack': 250, 'haystack': 150, 'notice-board': 250}

# ---------- carroça ----------
WHEEL_R = 0.55            # roda de 1,10 m
WHEEL_X = 0.66            # eixo da roda (o estrado tem 1,10 m de largura)
WHEEL_HALF = 0.035        # meia espessura do aro
DECK_Z = (-1.0, 1.2)      # estrado de 2,20 m (antes de inclinar; z = 0 é o eixo das rodas)
DECK_Y = (0.70, 0.74)     # tábuas do estrado
RAIL_Y = (0.60, 0.70)     # longarinas, que continuam para a frente como varais
SHAFT_Z = 2.6             # ponta dos varais
LOAD_TOP = 1.15           # topo da colisão da carga

# ---------- barris ----------
BARREL_COL = (0.66, 0.58)  # topo das colisões: os dois em pé, o deitado

# ---------- fardos ----------
BALE_A = 0.2              # apótema do fardo (0,40 m de face a face)
BALE_L = 0.78             # comprimento
BALE_DX = 0.41            # distância entre fardos vizinhos
BALE_DY = 0.36            # subida de uma fiada para a outra

# ---------- varal de arroz ----------
RACK_Y = 1.32             # eixo da vara comprida (com os feixes, 1,42 m: o pulo dela chega a 1,40 m)
RACK_HALF = 1.8           # meia vara (3,60 m)
TRESTLE_X = 1.45          # onde ficam os cavaletes
RACK_COL = (1.5, 0.08, 1.2)   # colisão: meio comprimento, meia espessura, topo (ela pula 1,40 m)

# ---------- monte de feno ----------
HAY_PROFILE = [(1.0, 0.0), (1.02, 0.36), (0.9, 0.95), (0.64, 1.45), (0.2, 1.8)]   # (raio, altura)
HAY_SIDES = 10
HAY_MAST = 2.5            # topo do mastro
# Colisão: um prisma de oito lados a prumo e, por cima, uma ponta de quatro águas até o topo do mastro.
# Medido com o controle dela: num tronco afunilado desde o chão ela encostava no ar e ficava parada na
# face inclinada (o controle a dá por apoiada em qualquer rampa, até a 78 graus); com o prisma até
# 1,60 m a cápsula pegava na quina e ela subia andando pela ponta de 44 graus. Por isso o prisma vai a
# 1,85 m (o pulo leva os pés a 1,45 m e a cápsula tem 0,35 m de raio) e a ponta tem 51 graus: não há
# topo plano onde se pendurar nem rampa que os pés alcancem.
HAY_COL_R = 0.52          # apótema do prisma e meio lado da ponta
HAY_COL_Y = (1.85, HAY_MAST)

# ---------- quadro de avisos ----------
NB_PLINTH = (1.0, 0.38, 0.22)   # base de pedra: meia largura, meia profundidade, altura
NB_POST_X = 0.75
NB_PLATE = 2.28
NB_ROOF = dict(S.ROOF_BOARD, pitch=math.radians(42), overhang=0.3, verge=0.15, ridge=(0.14, 0.09))


# =================== auxiliares (peças redondas que o kit não tem) ===================
def basis(d):
    """Dois eixos perpendiculares a `d` (o mesmo critério das vigas do kit)."""
    side = Vector((0, 1, 0)).cross(d)
    if side.length < 1e-4:
        side = Vector((1, 0, 0))
    side.normalize()
    return side, d.cross(side)


def ring(c, d, r, sides, phase=0.5):
    side, up = basis(d)
    return [c + side * (r * math.cos(2 * math.pi * (i + phase) / sides)) + up * (r * math.sin(2 * math.pi * (i + phase) / sides))
            for i in range(sides)]


def tube(b, mat, p0, p1, r0, r1=None, sides=8, u=None, v=None, swap=False, cap0=None, cap1=None, tip=0.0,
         only=None, skip=(), phase=0.5):
    """
    Tronco de `sides` lados do ponto `p0` ao `p1`, com raio r0 e r1 (do centro aos vértices).
      u      (início, passo por face) da textura em volta; padrão: em metros
      v      (início, fim) da textura ao longo do comprimento; padrão: em metros
      swap   troca u e v (a textura deita: aros de bambu, voltas de corda)
      cap0/cap1  material da tampa em cada ponta; `tip` = quanto o centro da tampa avança (ponta
                 amarrada de fardo), com a palha em raios
      only/skip  quais faces do corpo desenhar (0 = a primeira a partir do eixo lateral)
      phase  0,5 = uma face virada para o eixo lateral; 0 = um vértice
    """
    p0, p1 = Vector(p0), Vector(p1)
    r1 = r0 if r1 is None else r1
    d = (p1 - p0).normalized()
    length = (p1 - p0).length
    A, B = ring(p0, d, r0, sides, phase), ring(p1, d, r1, sides, phase)
    chord = 2 * max(r0, r1) * math.sin(math.pi / sides)
    ua, du = u if u else (0.0, chord / T)
    v0, v1 = v if v else (0.0, length / T)
    mid = (p0 + p1) / 2
    for i in range(sides):
        if i in skip or (only is not None and i not in only):
            continue
        j = (i + 1) % sides
        uvs = [(ua + i * du, v0), (ua + (i + 1) * du, v0), (ua + (i + 1) * du, v1), (ua + i * du, v1)]
        if swap:
            uvs = [(q, p) for p, q in uvs]
        b.quad(mat, [A[i], A[j], B[j], B[i]], uvs, out=(A[i] + A[j]) / 2 - mid + (B[i] + B[j]) / 2 - mid)
    side, up = basis(d)
    for cap, pts, c, out in ((cap0, A, p0, -d), (cap1, B, p1, d)):
        if not cap:
            continue
        if tip:
            for i in range(sides):  # palha em raios, fechando no nó do centro
                j = (i + 1) % sides
                b.quad(cap, [pts[i], pts[j], c + out * tip], [(i * du, 0.02), ((i + 1) * du, 0.02), ((i + 0.5) * du, 0.115)],
                       out=out)
        else:
            b.quad(cap, pts, [((p - c).dot(side) / T + 0.25, (p - c).dot(up) / T + 0.25) for p in pts], out=out)


def col_frustum(b, half0, y0, half1, y1, half_x=None):
    """
    Colisão em tronco de pirâmide: meio lado half0 em y0 e half1 em y1 (half1 = 0 fecha em ponta).
    A planta é quadrada ou, com `half_x` (maior que half0), um retângulo comprido em x, que fecha numa
    aresta com as pontas também inclinadas (quatro águas). O kit só tem sólido inclinado no telhado,
    então isto pede a colisão de um telhado de quatro águas a `roof` e joga fora a malha visível
    dele. Chame ANTES de desenhar a peça (apaga tudo o que já foi desenhado).
    """
    assert not b.parts, 'col_frustum vem antes da malha visível'
    th, tw = 0.02, 0.1
    t_end = 1 - half1 / half0
    rise = (y1 - y0 - th) / t_end
    preset = dict(mat=S.THATCH, pitch=math.atan(rise / half0), sag=0.0, lift=0.0, overhang=half0 * tw, thickness=th,
                  lip=0.0, ridge=(0.1, 0.0), ridge_mat=S.THATCH, soffit_mat=S.THATCH, hip_ridges=False)
    w = half0 * (1 - tw)
    wx = w if half_x is None else half_x - half0 * tw
    b.roof((-wx, -w, wx, w), y0 + rise * tw, preset, hip=1.0, axis='x', cut=None if half1 < 1e-6 else t_end)
    b.roofs.pop()      # não é telhado: fica fora do relatório
    b.parts.clear()


# =================== carroça ===================
def wheel(b, x, sign):
    """Roda de madeira: aro de 10 lados (seção em cunha), três travessas que fazem os 6 raios e o cubo."""
    n, h, r, r_in = 10, WHEEL_HALF, WHEEL_R, WHEEL_R - 0.1
    arc = 2 * r * math.sin(math.pi / n) / T

    def P(xo, rr, a):
        return (xo, WHEEL_R + rr * math.sin(a), rr * math.cos(a))

    for i in range(n):
        a0, a1 = 2 * math.pi * (i + 0.5) / n, 2 * math.pi * (i + 1.5) / n
        am = (a0 + a1) / 2
        b.quad(S.DARK, [P(x - h, r, a0), P(x - h, r, a1), P(x + h, r, a1), P(x + h, r, a0)],
               [(0, i * arc), (0, (i + 1) * arc), (2 * h / T, (i + 1) * arc), (2 * h / T, i * arc)],
               out=(0, math.sin(am), math.cos(am)))
        for sx in (1, -1):
            b.quad(S.WOOD, [P(x + sx * h, r, a0), P(x + sx * h, r, a1), P(x, r_in, a1), P(x, r_in, a0)],
                   [(0.1, i * arc), (0.1, (i + 1) * arc), (0.16, (i + 1) * arc), (0.16, i * arc)], out=(sx, 0, 0))
    for k in range(3):  # espessuras diferentes: as travessas se cruzam no centro sem faces coplanares
        a = math.pi * k / 3 + math.pi / 6
        b.beam(S.WOOD, P(x, r_in + 0.03, a), P(x, r_in + 0.03, a + math.pi), 0.05 - 0.008 * k, 0.07, ends=False)
    tube(b, S.DARK, (x - sign * 0.05, WHEEL_R, 0), (x + sign * 0.1, WHEEL_R, 0), 0.11, 0.09, sides=6, cap1=S.DARK)


def build_cart():
    b = Building('cart')
    for sign in (1, -1):
        wheel(b, sign * WHEEL_X, sign)
        x0, x1 = sorted((sign * 0.42, sign * 0.5))
        b.box(S.DARK, (x0, RAIL_Y[0], DECK_Z[0] - 0.06), (x1, RAIL_Y[1], SHAFT_Z), along='z')   # longarina + varal
    b.beam(S.DARK, (-WHEEL_X, WHEEL_R, 0), (WHEEL_X, WHEEL_R, 0), 0.09, 0.09, ends=False)        # eixo
    b.box(S.WOOD, (-0.55, DECK_Y[0], DECK_Z[0]), (0.55, DECK_Y[1], DECK_Z[1]), along='x')         # estrado
    b.box(S.DARK, (-0.42, RAIL_Y[0] + 0.02, SHAFT_Z - 0.16), (0.42, RAIL_Y[1] - 0.02, SHAFT_Z - 0.09), along='x',
          faces='yYzZ')                                                                          # travessa de puxar

    # Carga: dois fardos de palha atravessados, uma caixa na frente e duas cordas por cima
    top = DECK_Y[1]
    for z in (0.12, 0.54):
        tube(b, S.THATCH, (-0.43, top + 0.2, z), (0.43, top + 0.2, z), 0.2 / math.cos(math.pi / 6), sides=6,
             cap0=S.THATCH, cap1=S.THATCH, tip=0.04, skip=(4,), phase=0.0)
    b.box(S.WOOD, (-0.32, top, 0.78), (0.2, top + 0.36, 1.16), along='x', faces='xXzZ')
    b.box(S.DARK, (-0.34, top + 0.36, 0.76), (0.22, top + 0.4, 1.18), along='x', faces='xXzZY')   # tampa da caixa
    for x in (-0.24, 0.24):
        path = [(x, top, -0.16), (x, top + 0.435, 0.02), (x, top + 0.435, 0.64), (x, top, 0.75)]
        for p, q in zip(path, path[1:]):
            b.beam(S.THATCH, p, q, 0.035, 0.03, ends=False, bottom=False)

    # Inclina tudo em volta do eixo das rodas até a ponta dos varais encostar no chão, e centra em z
    dy = WHEEL_R - RAIL_Y[0]
    tilt = math.asin(WHEEL_R / math.hypot(dy, SHAFT_Z)) - math.atan2(dy, SHAFT_Z)
    c, s = math.cos(tilt), math.sin(tilt)

    def tilted(p):
        y, z = p[1] - WHEEL_R, p[2]
        return Vector((p[0], WHEEL_R + y * c - z * s, y * s + z * c))

    zs = [tilted(v).z for mb in b.parts.values() for v in mb.verts]
    shift = (min(zs) + max(zs)) / 2

    def W(p):
        q = tilted(p)
        q.z -= shift
        return q

    for mb in b.parts.values():
        mb.verts = [W(v) for v in mb.verts]

    # Colisão: caixa sob o estrado, uma rampa que acompanha o estrado inclinado e a caixa da carga
    rear, front = W((0, top, DECK_Z[0])), W((0, top, DECK_Z[1]))
    half = WHEEL_X + WHEEL_HALF
    b.col_box((-half, 0, rear.z), (half, front.y, front.z))
    b.col_ramp((0, rear.y, rear.z), '+z', 2 * half, front.z - rear.z, bottom_y=front.y)
    b.col_box((-0.45, 0, W((0, top, -0.1)).z), (0.45, LOAD_TOP, W((0, top, 1.18)).z))
    return b


# =================== barris ===================
def barrel(b, base, axis, r0, r1, h, hoops, lid0=False, straw=False):
    """Barril de aduelas de `base` (centro do fundo) na direção `axis`, com aros de bambu trançado."""
    base, axis = Vector(base), Vector(axis)
    top = base + axis * h
    tube(b, S.WOOD, base, top, r0, r1, cap0=S.WOOD if lid0 else None, cap1=None if straw else S.WOOD)
    for k, f in enumerate(hoops):
        ra, rb = r0 + (r1 - r0) * f + 0.014, r0 + (r1 - r0) * (f + 0.09) + 0.014
        tube(b, S.BAMBOO, base + axis * (f * h), base + axis * ((f + 0.09) * h), ra, rb, swap=True, v=(k * 3 * CANE, (k * 3 + 1) * CANE))
    if straw:  # tampa embrulhada em esteira de palha, presa por uma volta de corda
        tube(b, S.THATCH, base + axis * (0.66 * h), top + axis * 0.03, r0 + (r1 - r0) * 0.66 + 0.03, r1 + 0.035,
             cap1=S.THATCH, tip=0.035, v=(0.02, 0.115))
        y = 0.8 * h
        tube(b, S.DARK, base + axis * y, base + axis * (y + 0.035), r1 + 0.045, swap=True, v=(0.3, 0.32))


def build_barrels():
    b = Building('barrels')
    barrel(b, (-0.36, 0, -0.2), (0, 1, 0), 0.27, 0.31, 0.62, (0.1, 0.45, 0.8))
    barrel(b, (0.34, 0, -0.24), (0, 1, 0), 0.29, 0.33, 0.7, (0.1, 0.42), straw=True)
    # O deitado, na frente, encostado nos outros dois e calçado com duas cunhas
    r1, z = 0.3, 0.42
    y = r1 * math.cos(math.pi / 8)
    barrel(b, (-0.36, y, z), (1, 0, 0), 0.26, r1, 0.6, (0.1, 0.45, 0.8), lid0=True)
    for x in (-0.22, 0.12):
        b.quad(S.DARK, [(x, 0, z + 0.34), (x + 0.1, 0, z + 0.34), (x + 0.1, 0.1, z + 0.2), (x, 0.1, z + 0.2)], out=(0, 1, 1))
        for sx, xx in ((-1, x), (1, x + 0.1)):
            b.quad(S.DARK, [(xx, 0, z + 0.34), (xx, 0.1, z + 0.2), (xx, 0, z + 0.2)], out=(sx, 0, 0))
    b.col_box((-0.68, 0, -0.56), (0.68, BARREL_COL[0], 0.12))
    b.col_box((-0.36, 0, 0.12), (0.24, BARREL_COL[1], 0.72))
    return b


# =================== fardos de arroz ===================
def build_bales():
    b = Building('rice-bales')
    r = BALE_A / math.cos(math.pi / 8)
    rows = [
        [(-BALE_DX, 0.02), (0.0, -0.03), (BALE_DX, 0.01)],
        [(-BALE_DX / 2, -0.02), (BALE_DX / 2, 0.03)],
        [(0.0, 0.0)],
    ]
    for level, row in enumerate(rows):
        y = BALE_A + level * BALE_DY
        for x, dz in row:
            tube(b, S.THATCH, (x, y, dz - BALE_L / 2), (x, y, dz + BALE_L / 2), r, cap0=S.THATCH, cap1=S.THATCH, tip=0.05,
                 skip=(5,) if level == 0 else ())
            # Duas voltas de corda, só nas faces que aparecem
            if level == 2:
                seen = (7, 0, 1, 2, 3)
            elif level == 1:
                seen = (1, 2, 3) if x < 0 else (7, 0, 1)
            else:
                seen = (2, 3) if x < 0 else (7, 0) if x > 0 else ()
            for z in (-0.2, 0.2):
                if seen:
                    tube(b, S.DARK, (x, y, dz + z - 0.018), (x, y, dz + z + 0.018), r + 0.012, swap=True, v=(0.3, 0.32),
                         only=seen)
    # Colisão em dois degraus: a fiada de baixo (0,40 m) e o miolo até o topo (1,12 m). Três degraus de
    # 0,20 m de largura eram estreitos para a cápsula: ela ficava equilibrada nas quinas
    half = BALE_L / 2
    b.col_box((-1.5 * BALE_DX, 0, -half), (1.5 * BALE_DX, 2 * BALE_A, half))
    b.col_box((-0.3, 0, -half), (0.3, 2 * BALE_A + 2 * BALE_DY, half))
    return b


# =================== varal de arroz ===================
def build_rack():
    b = Building('rice-rack')
    rng = random.Random(7)
    cross = RACK_Y - 0.12     # onde as varas do cavalete se cruzam
    for sign in (1, -1):
        x = sign * TRESTLE_X
        for k, s in enumerate((1, -1)):  # duas varas cruzadas, uma na frente da outra
            xo = x + (0.04 if k else -0.04)
            foot, top = Vector((xo, 0, s * 0.5)), Vector((xo, cross + 0.34, -s * 0.5 * 0.34 / cross))
            tube(b, S.BAMBOO, foot, top, 0.036, 0.03, sides=4, u=(k * 4 * CANE, CANE), cap1=S.BAMBOO)
        # terceira vara, de escora, para fora
        tube(b, S.BAMBOO, (x + sign * 0.5, 0, 0.03), (x - sign * 0.06, cross + 0.2, -0.02), 0.034, 0.028, sides=4,
             u=(9 * CANE, CANE), cap1=S.BAMBOO)
        b.box(S.THATCH, (x - 0.09, cross - 0.07, -0.06), (x + 0.09, cross + 0.05, 0.06), along='x')   # amarração
    tube(b, S.BAMBOO, (-RACK_HALF, RACK_Y, 0), (RACK_HALF, RACK_Y, 0), 0.04, sides=5, u=(0, CANE), cap0=S.BAMBOO,
         cap1=S.BAMBOO)

    # Feixes pendurados a cavalo na vara: placas em V invertido, com a barra irregular
    ridge = RACK_Y + 0.06
    xs = [-1.32 + 2.64 * i / 10 for i in range(11)]
    ends = {}
    for i, (xa, xb) in enumerate(zip(xs, xs[1:])):
        for s in (1, -1):
            la, lb = rng.uniform(0.6, 0.82), rng.uniform(0.6, 0.82)
            za, zb = s * rng.uniform(0.15, 0.21), s * rng.uniform(0.15, 0.21)
            lo_a, lo_b = (xa, ridge - la, za), (xb, ridge - lb, zb)
            b.quad(S.THATCH, [lo_a, lo_b, (xb, ridge, 0), (xa, ridge, 0)],
                   [(xa / T, 0.5 - la / T), (xb / T, 0.5 - lb / T), (xb / T, 0.5), (xa / T, 0.5)], out=(0, 0.3, s))
            if i == 0:
                ends[(-1, s)] = lo_a
            if i == len(xs) - 2:
                ends[(1, s)] = lo_b
    # Por cima, as pontas dos talos dobradas sobre a vara: uma fiada curta, mais aberta
    xs2 = [-1.36 + 2.72 * i / 8 for i in range(9)]
    for xa, xb in zip(xs2, xs2[1:]):
        for s in (1, -1):
            la, lb = rng.uniform(0.2, 0.32), rng.uniform(0.2, 0.32)
            b.quad(S.THATCH, [(xa, ridge + 0.035 - la, s * (0.1 + la * 0.25)), (xb, ridge + 0.035 - lb, s * (0.1 + lb * 0.25)),
                              (xb, ridge + 0.035, 0), (xa, ridge + 0.035, 0)],
                   [(xa / T + 0.37, 0.25 - la / T), (xb / T + 0.37, 0.25 - lb / T), (xb / T + 0.37, 0.25), (xa / T + 0.37, 0.25)],
                   out=(0, 0.3, s))
    for sign, x in ((-1, xs[0]), (1, xs[-1])):  # fecha as duas pontas do V
        b.quad(S.THATCH, [ends[(sign, 1)], ends[(sign, -1)], (x, ridge, 0)], out=(sign, 0, 0))

    half, thick, top = RACK_COL
    b.col_box((-half, 0, -thick), (half, top, thick))
    return b


# =================== monte de feno ===================
def build_haystack():
    b = Building('haystack')
    col_frustum(b, HAY_COL_R, HAY_COL_Y[0], 0.0, HAY_COL_Y[1])
    r = HAY_COL_R / math.cos(math.pi / 8)
    b.col_prism([(r * math.cos(math.pi * (i + 0.5) / 4), r * math.sin(math.pi * (i + 0.5) / 4)) for i in range(8)], 0, HAY_COL_Y[0])

    rng = random.Random(3)
    n = HAY_SIDES
    rings, arc = [], [0.0]
    for k, (r, y) in enumerate(HAY_PROFILE):
        wobble = 0.07 if k < 2 else 0.03   # a saia é mais desgrenhada
        rings.append([Vector((r * (1 + rng.uniform(-wobble, wobble)) * math.cos(2 * math.pi * i / n),
                              y + (rng.uniform(-0.04, 0.04) if 0 < k < 4 else 0.0),
                              r * (1 + rng.uniform(-wobble, wobble)) * math.sin(2 * math.pi * i / n))) for i in range(n)])
        if k:
            (ra, ya), (rb, yb) = HAY_PROFILE[k - 1], HAY_PROFILE[k]
            arc.append(arc[-1] + math.hypot(rb - ra, yb - ya))
    for k in range(len(rings) - 1):
        lo, hi = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            u0, u1 = i * 0.3, (i + 1) * 0.3
            b.quad(S.THATCH, [lo[i], lo[j], hi[j], hi[i]],
                   [(u0, arc[k] / T), (u1, arc[k] / T), (u1, arc[k + 1] / T), (u0, arc[k + 1] / T)],
                   out=(lo[i].x + lo[j].x, 0.4, lo[i].z + lo[j].z))
    top, tip = rings[-1], Vector((0, HAY_PROFILE[-1][1] + 0.08, 0))
    for i in range(n):
        j = (i + 1) % n
        b.quad(S.THATCH, [top[i], top[j], tip], [(i * 0.3, 0.02), ((i + 1) * 0.3, 0.02), ((i + 0.5) * 0.3, 0.115)],
               out=(0, 1, 0))
    tube(b, S.DARK, (0, 1.76, 0), (0.02, HAY_MAST, -0.015), 0.05, 0.04, sides=4, cap1=S.DARK)     # mastro

    # Corda: uma volta na quebra de cima do monte e três pontas que sobem por ele até o mastro
    def out(p, d=0.022):
        return p + Vector((p.x, 0, p.z)).normalized() * d

    belt, above, below = rings[3], rings[4], rings[2]
    for i in range(n):
        j = (i + 1) % n
        lo_i, lo_j = out(belt[i].lerp(below[i], 0.07)), out(belt[j].lerp(below[j], 0.07))
        hi_i, hi_j = out(belt[i].lerp(above[i], 0.07)), out(belt[j].lerp(above[j], 0.07))
        b.quad(S.DARK, [lo_i, lo_j, hi_j, hi_i], [(0.3, i * 0.2), (0.3, (i + 1) * 0.2), (0.32, (i + 1) * 0.2), (0.32, i * 0.2)],
               out=(lo_i.x + lo_j.x, 0.3, lo_i.z + lo_j.z))
    for i in (0, 3, 7):
        b.beam(S.DARK, out(above[i], 0.012), out(belt[i], 0.012), 0.035, 0.03, ends=False, bottom=False)
    return b


# =================== quadro de avisos ===================
def notice(b, x0, x1, y0, y1, z, columns, rng):
    """Tábua de aviso com o topo em bico, manchas escuras em colunas (sem texto) e a alça que a pendura."""
    xm, peak, t = (x0 + x1) / 2, y1 + 0.07, 0.03
    outline = [(x0, y0), (x1, y0), (x1, y1), (xm, peak), (x0, y1)]
    b.quad(S.WOOD, [(x, y, z + t) for x, y in outline], out=(0, 0, 1))
    b.quad(S.WOOD, [(x, y, z) for x, y in outline], out=(0, 0, -1))
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        b.quad(S.DARK, [(ax, ay, z), (bx, by, z), (bx, by, z + t), (ax, ay, z + t)], out=(ax + bx - 2 * xm, ay + by - y0 - y1, 0))
    step = (x1 - x0 - 0.1) / columns
    for k in range(columns):  # colunas de "escrita": tiras escuras de comprimentos diferentes
        xa = x0 + 0.05 + k * step + step * 0.22
        ya, yb = y1 - 0.04 - rng.uniform(0, 0.03), y0 + 0.05 + rng.uniform(0, 0.5) * (y1 - y0) * (0.2 if k else 1)
        b.quad(S.DARK, [(xa, yb, z + t + 0.004), (xa + step * 0.5, yb, z + t + 0.004), (xa + step * 0.5, ya, z + t + 0.004),
                        (xa, ya, z + t + 0.004)], out=(0, 0, 1))
    b.box(S.DARK, (xm - 0.02, peak - 0.03, z + 0.005), (xm + 0.02, NB_PLATE - 0.13, z + 0.025), faces='xXZ')


def build_notice_board():
    b = Building('notice-board')
    rng = random.Random(11)
    px, pz, ph = NB_PLINTH
    rect = (-NB_POST_X - 0.07, -0.1, NB_POST_X + 0.07, 0.1)

    # Colisão do telhadinho: um sólido de quatro águas, íngreme, com as pontas inclinadas e mais curto
    # que o telhado. Não há topo plano nem aresta ao alcance de quem vem pela ponta: os pés não chegam
    # lá e ela não se pendura. (Vem antes da malha: ver col_frustum.)
    slope = math.tan(NB_ROOF['pitch'])
    half_z = rect[3] + NB_ROOF['overhang']
    eave = NB_PLATE + NB_ROOF['thickness'] - slope * NB_ROOF['overhang']
    low = eave - NB_ROOF['thickness']
    ridge = eave + slope * half_z + NB_ROOF['ridge'][1]
    col_frustum(b, half_z, low, 0.0, ridge, half_x=rect[2])

    b.box(S.STONE, (-px, 0, -pz), (px, ph, pz), faces='xXzZY', col=True)
    for sign in (1, -1):
        b.post(sign * NB_POST_X, 0, ph, NB_PLATE, size=0.14, col=False)
    x = NB_POST_X + 0.16
    b.box(S.DARK, (-x, NB_PLATE - 0.13, -0.06), (x, NB_PLATE, 0.06), along='x')                 # viga de cima
    b.box(S.DARK, (-NB_POST_X, 0.86, -0.04), (NB_POST_X, 0.96, 0.04), along='x', faces='yYzZ')   # travessa de baixo
    b.box(S.WOOD, (-NB_POST_X, 0.96, -0.012), (NB_POST_X, NB_PLATE - 0.13, 0.0), along='x', faces='zZ')  # fundo de tábuas

    roof = b.roof(rect, NB_PLATE, NB_ROOF, axis='x', gable_mat=S.WOOD, col=False)
    b.roofs.pop()   # sem aba de colisão: ninguém se pendura aqui
    assert abs(roof['ridge_y'] - ridge) < 0.01 and abs(roof['eave_y'] - eave) < 0.01
    peak = roof['ridge_y'] - NB_ROOF['ridge'][1] - NB_ROOF['thickness']
    for z in (rect[1], rect[3]):  # forro por dentro
        b.quad(S.WOOD, [(rect[0], NB_PLATE, z), (rect[2], NB_PLATE, z), (rect[2], peak, 0), (rect[0], peak, 0)], out=(0, -1, 0))

    notice(b, -0.6, -0.2, 1.28, 1.78, 0.03, 3, rng)
    notice(b, -0.26, 0.3, 1.42, 1.98, 0.07, 4, rng)
    notice(b, 0.24, 0.6, 1.12, 1.66, 0.03, 3, rng)

    # Colisão: os dois postes e as tábuas numa placa fina (a base de pedra já tem a dela)
    b.col_box((rect[0], ph, -0.1), (rect[2], low, 0.1))
    return b


if __name__ == '__main__':
    pieces = [build_cart(), build_barrels(), build_bales(), build_rack(), build_haystack(), build_notice_board()]
    finish(pieces, name='village-props', budget=max(BUDGET.values()), cols=3)
    for piece in pieces:  # cada peça tem o seu orçamento (finish só confere o maior)
        if piece.triangles > BUDGET[piece.name]:
            print(f'VILLAGE_PROPS AVISO peca={piece.name} passou do orcamento: {piece.triangles} > {BUDGET[piece.name]} triangulos')

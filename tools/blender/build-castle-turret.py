"""
Torre de canto de castelo (sumi-yagura): base alta de pedra com as faces inclinadas (ishigaki) e
os cantos de pedra lavrada, um bloco branco e fechado de dois andares (o de baixo com a metade
inferior revestida de tábuas escuras deitadas, seteiras e uma janela de treliça com a tampa de
madeira aberta para cima), telhado de telha em saia entre os andares e, em cima, um irimoya de
telha com cumeeira alta, telhões nas pontas e um frontão triangular (chidori-hafu) na água da
frente. Na face de dentro do forte (-z), uma porta de tábuas no nível do topo da base, com um
patamar e uma escada de madeira que desce encostada na base.

Caminho da Nagi (simulado com o controle real): sobe a escada andando (32 graus) até o patamar
(3,0 m) e a porta; do patamar, do lado de fora do beiral, pula e se pendura na aba do telhado em
saia (5,8 m); de pé nessa aba, pendura no beiral de cima (8,6 m) e anda até a cumeeira (10,2 m),
pelas águas da frente e de trás (a empena e o frontão seguram; ela contorna). A parede da base
não se sobe pelo meio das faces (a saliência de cima é estreita para ela se içar); nos quatro
cantos, onde a saliência é mais funda, ela alcança o topo (3,0 m) pendurando-se.

Rodar:  blender -b -P tools/blender/build-castle-turret.py   (ou: npm run assets:build -- castle-turret)
Gera:   assets-src/castle-turret.blend, frontend/public/assets/models/castle-turret.glb,
        docs/previews/castle-turret.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
BASE_H = 3.0                    # altura da base de pedra
FOOT, TOP = 3.8, 3.2            # meia largura da base no pé e no topo (7,6 m afinando para 6,4 m)
COL = 3.45                      # meia largura da colisão da base (prisma reto)
H1, H2 = 1.5 * K, K             # meia largura do 1º andar (3 ken) e do 2º (2 ken)
PLATE1 = 5.86                   # topo das paredes do 1º andar (a aba do telhado em saia fica a ~5,8 m)
BOARDS = BASE_H + 1.4           # topo do revestimento de tábuas
OV1 = 0.9                       # beiral do telhado em saia
PITCH1 = math.radians(28)
STEP = 2.8                      # da aba do telhado em saia à aba do telhado de cima
OV2 = OV1 + (H1 - H2) - 0.9     # o beiral de cima fica 0,9 m para dentro do de baixo (ela pula de fora dele)
PITCH2, SAG2, HIP2, LIP2 = math.radians(32), 0.3, 0.55, 0.6
# Escada: porta e patamar no vão esquerdo da face de trás (de quem olha de dentro do forte: x < 0)
DOOR_X, DOOR_W, DOOR_H = -K, 1.1, 1.95
LAND_X0, LAND_X1 = DOOR_X - 0.8, DOOR_X + 0.8
STAIR_Z0, STAIR_Z1 = -4.95, -3.85      # a escada desce para +x, rente ao pé da base
RISE, RUN, NSTEPS = 0.1875, 0.3, 16     # 32 graus

AXES = {  # lado -> (eixo ao longo da parede, sinal para fora, face escondida de uma caixa encostada)
    'front': ('x', 1, 'z'), 'back': ('x', -1, 'Z'), 'right': ('z', 1, 'x'), 'left': ('z', -1, 'X'),
}


def P(side, half, s, y, d=0.0):
    """Ponto na parede `side` de um corpo de meia largura `half`: `s` ao longo dela, `d` para fora."""
    axis, sign, _ = AXES[side]
    return (s, y, sign * (half + d)) if axis == 'x' else (sign * (half + d), y, s)


def normal(side):
    axis, sign, _ = AXES[side]
    return (0, 0, sign) if axis == 'x' else (sign, 0, 0)


def side_box(b, mat, side, half, s0, s1, y0, y1, depth, along=None, back=0.0, faces=None):
    """Caixa encostada na parede, saindo `depth` para fora (sem a face de trás)."""
    axis, _, hidden = AXES[side]
    lo, hi = P(side, half, s0, y0, back), P(side, half, s1, y1, depth)
    b.box(mat, lo, hi, along=along or axis, faces=(faces or 'xXyYzZ').replace(hidden, ''))


def span(side, half, s0, s1):
    """Dois pontos de planta sobre a parede (para b.panel)."""
    a, c = P(side, half, s0, 0), P(side, half, s1, 0)
    return (a[0], a[2]), (c[0], c[2])


def stone_base(b):
    """Base em tronco de pirâmide, com fiadas alternadas de pedra lavrada nos cantos (sangi-zumi)."""
    def half(y):
        return FOOT + (TOP - FOOT) * y / BASE_H

    courses = 5
    ch = BASE_H / courses
    for side in AXES:
        n = normal(side)
        b.quad(S.STONE, [P(side, FOOT, -FOOT, 0), P(side, FOOT, FOOT, 0), P(side, TOP, TOP, BASE_H), P(side, TOP, -TOP, BASE_H)],
               out=n)
        # capa de pedra lavrada: a saliência plana em volta do 1º andar
        b.quad(S.GRANITE, [P(side, TOP, -TOP, BASE_H), P(side, TOP, TOP, BASE_H), P(side, H1, H1, BASE_H), P(side, H1, -H1, BASE_H)],
               out=(0, 1, 0))
        parity = 0 if AXES[side][0] == 'x' else 1
        for i in range(courses):
            y0, y1 = i * ch, (i + 1) * ch
            w = 1.0 if (i + parity) % 2 == 0 else 0.52
            for e in (1, -1):
                pts = [P(side, half(y0), e * half(y0), y0, 0.03), P(side, half(y0), e * (half(y0) - w), y0, 0.03),
                       P(side, half(y1), e * (half(y1) - w), y1, 0.03), P(side, half(y1), e * half(y1), y1, 0.03)]
                b.quad(S.GRANITE, pts, out=n)
    # Colisão: um prisma reto a meio caminho entre o pé e o topo. (Cunhas acompanhando a face
    # não servem: o controle dá a Nagi por "no chão" encostada numa face de 77 graus, e ela
    # ficava parada no meio da parede depois de pular contra ela.)
    b.col_prism([(-COL, -COL), (COL, -COL), (COL, COL), (-COL, COL)], 0.0, BASE_H)


def clapboards(b, side, y0, y1, rows=5):
    """Tábuas escuras deitadas e sobrepostas (shitami-ita): cada uma sai 4 cm em baixo."""
    axis, _, _ = AXES[side]
    n = normal(side)
    h = (y1 - y0) / rows
    for i in range(rows):
        ya, yb = y0 + i * h, y0 + (i + 1) * h
        pts = [P(side, H1, -H1, ya, 0.05), P(side, H1, H1, ya, 0.05), P(side, H1, H1, yb, 0.01), P(side, H1, -H1, yb, 0.01)]
        uvs = [(ya / T, -H1 / T), (ya / T, H1 / T), (yb / T, H1 / T), (yb / T, -H1 / T)]  # veio deitado
        b.quad(S.DARK, pts, uvs, out=n)
        if i:  # a face de baixo de cada tábua (vista de quem olha de baixo)
            b.quad(S.DARK, [P(side, H1, -H1, ya, 0.05), P(side, H1, H1, ya, 0.05), P(side, H1, H1, ya, 0.0), P(side, H1, -H1, ya, 0.0)],
                   out=(0, -1, 0))
    for e in (1, -1):  # fecha as pontas no canto
        s = e * H1
        b.quad(S.DARK, [P(side, H1, s, y0, 0.0), P(side, H1, s, y0, 0.05), P(side, H1, s, y1, 0.05), P(side, H1, s, y1, 0.0)],
               out=(e, 0, 0) if axis == 'x' else (0, 0, e))
    side_box(b, S.DARK, side, H1, -H1 - 0.06, H1 + 0.06, y1 - 0.02, y1 + 0.1, 0.06)   # régua sobre as tábuas


def loophole(b, side, half, s, y, w=0.2, h=0.32):
    """Seteira: moldura grossa de reboco com o vão escuro no fundo."""
    side_box(b, S.PLASTER, side, half, s - w / 2 - 0.1, s + w / 2 + 0.1, y - 0.1, y + h + 0.1, 0.07)
    b.quad(S.DARK, [P(side, half, s - w / 2, y, 0.082), P(side, half, s + w / 2, y, 0.082),
                    P(side, half, s + w / 2, y + h, 0.082), P(side, half, s - w / 2, y + h, 0.082)], out=normal(side))


def window(b, side, half, s, y0, w, h, flap=False):
    """Janela de treliça numa moldura escura; `flap`: tampa de tábuas aberta para cima, em duas escoras."""
    s0, s1, y1 = s - w / 2, s + w / 2, y0 + h
    side_box(b, S.DARK, side, half, s0 - 0.09, s1 + 0.09, y0 - 0.09, y1 + 0.09, 0.08)
    b.panel(*span(side, half, s0, s1), y0, y1, 'lattice', offset=0.092)
    if not flap:
        return
    hinge, tip = P(side, half, s, y1 + 0.1, 0.1), P(side, half, s, y1 - 0.3, 0.92)
    b.beam(S.WOOD, hinge, tip, w + 0.24, 0.045)
    for e in (-1, 1):
        sp = s + e * (w / 2 + 0.02)
        b.beam(S.DARK, P(side, half, sp, y0 - 0.05, 0.08), P(side, half, sp, y1 - 0.34, 0.84), 0.04, 0.04, ends=False)


def door(b):
    """Porta de tábuas na face de trás, com batente escuro e soleira."""
    s0, s1, top = DOOR_X - DOOR_W / 2, DOOR_X + DOOR_W / 2, BASE_H + DOOR_H
    b.panel(*span('back', H1, s0, s1), BASE_H + 0.06, top, 'door', offset=0.075)
    for a, c in ((s0 - 0.14, s0), (s1, s1 + 0.14)):
        side_box(b, S.DARK, 'back', H1, a, c, BASE_H, top, 0.12, along='y', faces='xXzZ')
    side_box(b, S.DARK, 'back', H1, s0 - 0.2, s1 + 0.2, top, top + 0.16, 0.15)
    side_box(b, S.GRANITE, 'back', H1, s0 - 0.14, s1 + 0.14, BASE_H, BASE_H + 0.06, 0.3, faces='xXYzZ')


def stairs(b):
    """Patamar em pilares diante da porta e escada aberta (banzos e degraus) descendo para +x."""
    y, zc, width = BASE_H, (STAIR_Z0 + STAIR_Z1) / 2, STAIR_Z1 - STAIR_Z0
    # patamar: tábuas sobre duas vigas, do topo da base até a linha de fora da escada
    b.box(S.WOOD, (LAND_X0, y - 0.08, STAIR_Z0), (LAND_X1, y, -TOP), along='z', faces='xXyYz')
    for x in (LAND_X0 + 0.08, LAND_X1 - 0.08):
        b.box(S.DARK, (x - 0.07, y - 0.26, STAIR_Z0), (x + 0.07, y - 0.08, -TOP - 0.05), along='z', faces='xXyz')
        for z in (STAIR_Z0 + 0.09, STAIR_Z1 + 0.05):
            b.post(x, z, 0, y - 0.26, col=False)
    for z in (STAIR_Z0 + 0.09, STAIR_Z1 + 0.05):   # travessas entre os pilares
        b.box(S.DARK, (LAND_X0 + 0.08, 1.3, z - 0.05), (LAND_X1 - 0.08, 1.44, z + 0.05), along='x', faces='yYzZ')
    b.col_box((LAND_X0, y - 0.4, STAIR_Z0), (LAND_X1, y, -COL + 0.05))

    # degraus e banzos
    slope = RISE / RUN
    for i in range(1, NSTEPS):
        x0, ty = LAND_X1 + (i - 1) * RUN, y - i * RISE
        b.box(S.WOOD, (x0 - 0.02, ty - 0.05, STAIR_Z0 + 0.03), (x0 + RUN + 0.02, ty, STAIR_Z1 - 0.03), along='z', faces='xXyY')
    length = NSTEPS * RUN
    x_end = LAND_X1 + length - 0.78
    for z in (STAIR_Z0 + 0.04, STAIR_Z1 - 0.04):
        b.beam(S.DARK, (LAND_X1, y - 0.3, z), (x_end, y - 0.3 - (x_end - LAND_X1) * slope, z), 0.08, 0.24)
    # cavalete no meio do vão e pedra de apoio no pé
    xm = LAND_X1 + length * 0.5
    ym = y - 0.3 - (xm - LAND_X1) * slope - 0.14
    for z in (STAIR_Z0 + 0.04, STAIR_Z1 - 0.04):
        b.post(xm, z, 0, ym, size=0.12, col=False)
    b.box(S.DARK, (xm - 0.05, ym - 0.3, STAIR_Z0 + 0.04), (xm + 0.05, ym - 0.18, STAIR_Z1 - 0.04), along='z', faces='xXyY')
    b.box(S.GRANITE, (LAND_X1 + length - 0.75, 0, STAIR_Z0 - 0.1), (LAND_X1 + length + 0.25, 0.07, STAIR_Z1 + 0.1), faces='xXzZY')
    b.col_ramp((LAND_X1, y, zc), '+x', width, length, 0.0)

    # corrimão do lado de fora (enfeite, sem colisão): patamar e lance
    zr, hr = STAIR_Z0 + 0.04, 0.85
    posts = [(LAND_X0 + 0.05, y), (LAND_X1, y)] + [(LAND_X1 + f * length, y - f * length * slope) for f in (0.5, 0.94)]
    for x, py in posts:
        b.box(S.DARK, (x - 0.045, py - 0.1, zr - 0.045), (x + 0.045, py + hr + 0.06, zr + 0.045), faces='xXzZY')
    for h in (hr, hr * 0.5):
        b.beam(S.DARK, (LAND_X0 + 0.05, y + h, zr), (LAND_X1, y + h, zr), 0.06, 0.06, ends=False)
        b.beam(S.DARK, (LAND_X1, y + h, zr), (posts[-1][0] + 0.12, posts[-1][1] + h - 0.12 * slope, zr), 0.06, 0.06)
    xr = LAND_X0 + 0.05   # guarda na ponta do patamar
    b.box(S.DARK, (xr - 0.045, y - 0.1, -TOP - 0.55), (xr + 0.045, y + hr + 0.06, -TOP - 0.46), faces='xXzZY')
    for h in (hr, hr * 0.5):
        b.beam(S.DARK, (xr, y + h, zr), (xr, y + h, -TOP - 0.5), 0.06, 0.06, ends=False)


def chidori_hafu(b, roof, ez, rise):
    """Frontão triangular na água da frente do telhado de cima: duas aguinhas e a empena de reboco."""
    def y(t):
        return roof['eave_y'] + rise * ((1 - SAG2) * t + SAG2 * t * t)

    tf, w, height, out = 0.34, 1.0, 0.72, 0.16
    zf, yb = ez * (1 - tf), y(tf) - 0.04
    ya = yb + height
    tb = tf
    while y(tb) < ya + 0.05:   # onde a cumeeirinha encontra a água
        tb += 0.01
    zb = ez * (1 - tb)
    th = 0.12
    for e in (1, -1):
        top = [(0, ya, zf + out), (e * w, yb, zf + out), (e * w, yb, zf), (0, ya, zb)]
        run = math.hypot(w, height)
        b.quad(S.KAWARA, top, [(zf + out, run), (zf + out, 0), (zf, 0), (zb, run)], out=(e * 0.5, 1, 0))
        low = [(0, ya - th, zf + out), (e * w, yb - th, zf + out), (e * w, yb - th, zf), (0, ya - th, zf)]
        b.quad(S.DARK, low, out=(-e * 0.5, -1, 0))
        b.quad(S.KAWARA, [(0, ya, zf + out), (e * w, yb, zf + out), (e * w, yb - th, zf + out), (0, ya - th, zf + out)], out=(0, 0, 1))
        b.quad(S.KAWARA, [(e * w, yb, zf + out), (e * w, yb, zf), (e * w, yb - th, zf), (e * w, yb - th, zf + out)], out=(e, 0, 0))
    b.quad(S.PLASTER, [(-w, yb - th, zf), (w, yb - th, zf), (0, ya - th, zf)], out=(0, 0, 1))
    b.box(S.DARK, (-0.14, yb + 0.12, zf), (0.14, yb + 0.34, zf + 0.03), faces='xXyYZ')   # respiro da empena
    b.box(S.KAWARA, (-0.11, ya - 0.04, zb - 0.1), (0.11, ya + 0.12, zf + out + 0.04), along='z', faces='xXYZ')
    b.box(S.KAWARA, (-0.15, ya - 0.2, zf + out + 0.04), (0.15, ya + 0.2, zf + out + 0.12), faces='xXyYzZ')   # telhão
    # Colisão: um prisma baixo de planta triangular (ela contorna o frontão, não o atravessa)
    b.col_prism([(-w * 0.8, zf), (w * 0.8, zf), (0, zb + 0.2)], yb - 0.3, ya - 0.3)


def build():
    b = Building('castle-turret')
    stone_base(b)

    # ---------- 1º andar: tábuas deitadas em baixo, reboco em cima ----------
    for side in AXES:
        clapboards(b, side, BASE_H, BOARDS)
        n = normal(side)
        b.quad(S.PLASTER, [P(side, H1, -H1, BOARDS), P(side, H1, H1, BOARDS), P(side, H1, H1, PLATE1), P(side, H1, -H1, PLATE1)], out=n)
    b.col_box((-H1, BASE_H, -H1), (H1, PLATE1, H1))
    slit_y = BOARDS + 0.5
    for side, places in (('front', (-K, K)), ('right', (-K, 0, K)), ('left', (-K, 0, K)), ('back', (0, K))):
        for s in places:
            loophole(b, side, H1, s, slit_y)
    window(b, 'front', H1, 0.0, BOARDS + 0.3, 1.3, 0.72, flap=True)
    door(b)
    stairs(b)

    # ---------- telhado em saia ----------
    rect1, rect2 = (-H1, -H1, H1, H1), (-H2, -H2, H2, H2)
    ez1 = H1 + OV1
    roof1 = b.roof(rect1, PLATE1, S.ROOF_TILED, hip=1.0, cut=1 - H2 / ez1, overhang=OV1, pitch=PITCH1, sag=0.0,
                   lift=0.4, corner_span=ez1 * 0.42)
    y2 = roof1['ridge_y']

    # ---------- 2º andar ----------
    ez2 = H2 + OV2
    rise2 = math.tan(PITCH2) * ez2
    # topo da parede de cima calculado para a aba do beiral ficar STEP acima da aba de baixo
    tl = LIP2 / ez2 / 2
    tw = OV2 / ez2

    def prof(t):
        return rise2 * ((1 - SAG2) * t + SAG2 * t * t)

    plate2 = roof1['lip_y'] + STEP - S.ROOF_TILED['thickness'] + prof(tw) - prof(tl)
    for side in AXES:
        n = normal(side)
        b.quad(S.PLASTER, [P(side, H2, -H2, y2 - 0.1), P(side, H2, H2, y2 - 0.1), P(side, H2, H2, plate2), P(side, H2, -H2, plate2)],
               out=n)
        side_box(b, S.DARK, side, H2, -H2 - 0.1, H2 + 0.1, y2 - 0.08, y2 + 0.16, 0.1, faces='xXYzZ')   # rodapé sobre a saia
        window(b, side, H2, 0.0, y2 + 0.75, 1.2, 0.7)
        for s in (-1.3, 1.3):
            loophole(b, side, H2, s, y2 + 0.85)
    b.col_box((-H2, y2, -H2), (H2, plate2, H2))

    # ---------- telhado de cima: irimoya com a cumeeira em x ----------
    roof2 = b.roof(rect2, plate2, S.ROOF_TILED, hip=HIP2, axis='x', overhang=OV2, pitch=PITCH2, sag=SAG2, lift=0.4,
                   lip=LIP2, corner_span=ez2 * 0.42, ridge=(0.36, 0.36), gable_inset=0.35)
    ry = roof2['ridge_y']
    rx = ez2 * (1 - HIP2) + 0.12
    b.box(S.KAWARA, (-rx - 0.04, ry, -0.1), (rx + 0.04, ry + 0.09, 0.1), along='x', faces='xXzZY')   # capa da cumeeira
    for e in (1, -1):   # telhões de ponta
        x0, x1 = sorted((e * rx, e * (rx + 0.12)))
        b.box(S.KAWARA, (x0, ry - 0.62, -0.3), (x1, ry + 0.02, 0.3), faces='xXyYzZ')
        b.box(S.KAWARA, (x0, ry + 0.02, -0.17), (x1, ry + 0.3, 0.17), faces='xXYzZ')
    chidori_hafu(b, roof2, ez2, rise2)
    return b


finish(build(), budget=2000)

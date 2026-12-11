"""
Portão e muro modular: portão de madeira de quatro pilares com telhadinho de telha, módulo de muro
de reboco com base de pedra e capa de telha, e pilar de canto. São três peças no mesmo .glb, cada uma
com a própria origem; o jogo monta os muros repetindo as peças.

Encaixe: o muro corre no eixo x, centrado em z = 0. O módulo vai de x = -1,82 a +1,82 (2 vãos) e o
portão de -2,73 a +2,73 (3 vãos); as pontas são retas e abertas, para encostar uma na outra. O pilar
de canto fica na origem e os módulos entram nele por qualquer lado (é ele que fecha a ponta de um muro).

Jogo: o topo do muro é plano na colisão (2,30 m, 0,9 m de largura): a Nagi se pendura nele vinda do
chão, anda em cima e passa sobre o pilar de canto (degrau de 0,32 m). Do topo do muro ela alcança o
telhado do portão pela empena (aba 1,8 m acima); do chão, não.

Rodar:  blender -b -P tools/blender/build-gate-wall.py   (ou: npm run assets:build -- gate-wall)
Gera:   assets-src/gate-wall.blend, frontend/public/assets/models/gate-wall.glb,
        docs/previews/gate-wall.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN

# ---------- seção do muro (igual nas três peças) ----------
FOOT = 0.4            # topo da base de pedra
PLASTER_TOP = 2.0     # topo do reboco
CAP_Y = 2.1           # topo do filete de madeira, onde a capa de telha assenta
EAVE_Y = 2.08         # topo do beiral da capa
CAP_PITCH = math.radians(30)
CAP_T = 0.08          # espessura da capa na borda
RIDGE = (0.16, 0.1)   # largura e altura da cumeeira da capa
BASE_HALF = 0.32      # meia espessura da base de pedra
WALL_HALF = 0.25      # meia espessura do reboco
FILLET_HALF = 0.28    # meia espessura do filete
CAP_HALF = 0.42       # meia largura da capa de telha
COL_HALF = 0.45       # meia largura da colisão: 0,9 m de topo plano para a Nagi se pendurar e andar
COL_TOP = 2.3         # topo plano da colisão, na altura em que as águas da capa se encontram
STUD = 0.07           # meia largura dos montantes de madeira aparentes no reboco
T = S.TILE_M

# ---------- portão ----------
GATE_HALF = 1.5 * K   # 3 vãos
WALL_LEN = K          # meio comprimento do módulo de muro (2 vãos)
PASS_HALF = 1.3       # meia largura livre da passagem, entre as folhas abertas
LEAF_T = 0.06         # espessura da folha
MAIN = 0.3            # lado do pilar principal
REAR = 0.2            # lado do pilar de apoio
POST_X = PASS_HALF + LEAF_T + MAIN / 2   # eixo dos pilares
REAR_Z = -1.6         # linha dos pilares de apoio (para dentro): a folha aberta chega até eles
LINTEL_Y = 3.25       # altura livre da passagem (base da viga principal)
LINTEL_H, ARM_H, PURLIN_H = 0.33, 0.22, 0.25   # viga principal, vigas que avançam e terças
# Onde o telhado assenta. A aba de colisão fica ~1,8 m acima do topo do muro (S.LEDGE_STEP): a Nagi
# se pendura nela vinda de cima do muro, e do chão não alcança
PLATE = LINTEL_Y + LINTEL_H + ARM_H + PURLIN_H
ROOF_X = 1.85         # empenas
# O telhado assenta do pilar de apoio até o eixo do muro. Assim a aba plana da frente (0,9 m a partir
# do beiral) cobre a linha do muro, e a Nagi alcança o telhado pela empena, vinda do topo do muro
ROOF_Z = (REAR_Z - 0.15, 0.0)
GATE_ROOF = dict(S.ROOF_TILED, pitch=math.radians(25), sag=0.0, overhang=0.7, verge=0.6)

# ---------- pilar de canto ----------
PILLAR_HALF = 0.43
PILLAR_PLASTER = 2.32
PILLAR_CAP_Y = 2.43
PILLAR_COL_TOP = 2.62  # degrau de 0,32 m a partir do topo do muro: a Nagi passa por cima andando


def wall_section(b, x0, x1, u0, ends=''):
    """
    Trecho de muro de x0 a x1: pedra, reboco, filete e capa de telha, vistos dos dois lados.
    As texturas dão uma volta por vão a partir de `u0` (uma ponta de módulo), então os módulos
    encostam sem emenda. As pontas ficam abertas; `ends` ('x', 'X') fecha a ponta pedida.
    (roof() do kit não serve aqui: fecha as duas pontas e não deixa escolher a repetição da telha.)
    """
    ua, ub = (x0 - u0) / K, (x1 - u0) / K

    def strip(mat, p, q, out, t=(0.0, 0.0), grain=False):
        """Faixa ao longo de x entre dois pontos (z, y) da seção; `grain`: veio ao longo de x."""
        (za, ya), (zb, yb) = p, q
        pts = [(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)]
        uvs = [(ua, t[0]), (ub, t[0]), (ub, t[1]), (ua, t[1])]
        b.quad(mat, pts, [(v, u) for u, v in uvs] if grain else uvs, out=out)

    rw, rh = RIDGE
    peak = EAVE_Y + math.tan(CAP_PITCH) * CAP_HALF          # onde as águas se encontrariam
    ridge_y = peak - math.tan(CAP_PITCH) * rw / 2           # onde a água entra na cumeeira
    top = peak + rh
    slope = math.hypot(CAP_HALF - rw / 2, ridge_y - EAVE_Y)
    for s in (1, -1):
        side, up, down = (0, 0, s), (0, 1, 0), (0, -1, 0)
        strip(S.STONE, (s * BASE_HALF, 0), (s * BASE_HALF, FOOT), side, (0, FOOT / T))
        strip(S.STONE, (s * BASE_HALF, FOOT), (s * WALL_HALF, FOOT), up, (FOOT / T, (FOOT + 0.07) / T))
        strip(S.PLASTER, (s * WALL_HALF, FOOT), (s * WALL_HALF, PLASTER_TOP), side, (FOOT / T, PLASTER_TOP / T))
        strip(S.DARK, (s * WALL_HALF, PLASTER_TOP), (s * FILLET_HALF, PLASTER_TOP), down, (0, 0.02), grain=True)
        strip(S.DARK, (s * FILLET_HALF, PLASTER_TOP), (s * FILLET_HALF, CAP_Y), side, (0.02, 0.07), grain=True)
        strip(S.DARK, (s * FILLET_HALF, CAP_Y), (s * CAP_HALF, EAVE_Y - CAP_T), down, (0.07, 0.15), grain=True)
        strip(S.KAWARA, (s * CAP_HALF, EAVE_Y - CAP_T), (s * CAP_HALF, EAVE_Y), side, (0, CAP_T / T))
        strip(S.KAWARA, (s * CAP_HALF, EAVE_Y), (s * rw / 2, ridge_y), (0, 1, s * 0.3), (0, slope / T))
        strip(S.KAWARA, (s * rw / 2, ridge_y), (s * rw / 2, top), side, (0, (top - ridge_y) / T), grain=True)
    strip(S.KAWARA, (rw / 2, top), (-rw / 2, top), (0, 1, 0), (0, rw / T), grain=True)

    for key in ends:
        x, out = (x0, (-1, 0, 0)) if key == 'x' else (x1, (1, 0, 0))
        b.quad(S.STONE, [(x, 0, -BASE_HALF), (x, 0, BASE_HALF), (x, FOOT, BASE_HALF), (x, FOOT, -BASE_HALF)], out=out)
        b.quad(S.PLASTER, [(x, FOOT, -WALL_HALF), (x, FOOT, WALL_HALF), (x, PLASTER_TOP, WALL_HALF),
                           (x, PLASTER_TOP, -WALL_HALF)], out=out)
        # Ponta da capa: filete, perfil de telha, cumeeira e um triângulo de reboco por cima
        eb = EAVE_Y - CAP_T
        b.quad(S.DARK, [(x, PLASTER_TOP, -FILLET_HALF), (x, PLASTER_TOP, FILLET_HALF), (x, CAP_Y, FILLET_HALF),
                        (x, CAP_Y, -FILLET_HALF)], out=out)
        for s in (1, -1):
            b.quad(S.KAWARA, [(x, eb, s * CAP_HALF), (x, EAVE_Y, s * CAP_HALF), (x, peak, 0), (x, CAP_Y, 0)], out=out)
        b.quad(S.KAWARA, [(x, ridge_y, -rw / 2), (x, ridge_y, rw / 2), (x, top, rw / 2), (x, top, -rw / 2)], out=out)
        xf = x + out[0] * 0.005
        b.quad(S.PLASTER, [(xf, CAP_Y, -FILLET_HALF), (xf, CAP_Y, FILLET_HALF), (xf, peak - 0.06, 0)], out=out)


def stud(b, x0, x1, faces):
    """Montante de madeira que aparece dos dois lados do reboco."""
    z = WALL_HALF + 0.015
    b.box(S.DARK, (x0, FOOT, -z), (x1, PLASTER_TOP, z), faces=faces)


def build_wall():
    b = Building('wall')
    wall_section(b, -WALL_LEN, WALL_LEN, -WALL_LEN)
    # Um montante a cada vão; os das pontas são metades que fecham com o módulo vizinho
    stud(b, -STUD, STUD, 'xXzZ')
    stud(b, -WALL_LEN, -WALL_LEN + STUD, 'XzZ')
    stud(b, WALL_LEN - STUD, WALL_LEN, 'xzZ')
    b.col_box((-WALL_LEN, 0, -COL_HALF), (WALL_LEN, COL_TOP, COL_HALF))
    return b


def build_corner():
    b = Building('wall-corner')
    h = PILLAR_HALF
    b.box(S.STONE, (-h - 0.04, 0, -h - 0.04), (h + 0.04, FOOT, h + 0.04), faces='xXzZY')
    b.box(S.PLASTER, (-h, FOOT, -h), (h, PILLAR_PLASTER, h), faces='xXzZ')
    b.box(S.DARK, (-h - 0.03, PILLAR_PLASTER, -h - 0.03), (h + 0.03, PILLAR_CAP_Y, h + 0.03), along='x',
          faces='xXzZy')
    # Capa em pirâmide: o beiral fica acima da cumeeira do muro, que entra por baixo dela
    roof = b.roof((-h, -h, h, h), PILLAR_CAP_Y, S.ROOF_TILED, hip=1.0, pitch=math.radians(24), sag=0.0, lift=0.0,
                  overhang=0.12, thickness=CAP_T, hip_ridges=False, col=False)
    e, apex = roof['half'][0], roof['ridge_y']
    for sx in (1, -1):  # espigões finos (os do kit são para telhados grandes) e um remate no topo
        for sz in (1, -1):
            b.beam(S.KAWARA, (sx * e, roof['eave_y'] + 0.02, sz * e), (0, apex + 0.02, 0), 0.12, 0.07, bottom=False)
    b.box(S.KAWARA, (-0.09, apex - 0.04, -0.09), (0.09, apex + 0.09, 0.09), faces='xXzZY')
    b.col_box((-COL_HALF, 0, -COL_HALF), (COL_HALF, PILLAR_COL_TOP, COL_HALF))
    return b


def door_leaf(b, sign):
    """Folha de tábuas aberta para dentro, encostada entre o pilar principal e o de apoio."""
    x_in, x_out = sign * PASS_HALF, sign * (PASS_HALF + LEAF_T)
    z0, z1 = -MAIN / 2, -MAIN / 2 - (PASS_HALF + LEAF_T)
    y0, y1 = 0.1, LINTEL_Y - 0.1
    ym = (y0 + y1) / 2
    for x, out in ((x_in, -sign), (x_out, sign)):
        for ya, yb in ((y0, ym), (ym, y1)):  # dois painéis empilhados: as ferragens não esticam
            b.quad(S.PANELS, [(x, ya, z0), (x, ya, z1), (x, yb, z1), (x, yb, z0)],
                   uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], out=(out, 0, 0), rect=S.PANEL['door'])
    b.box(S.DARK, (x_in, y0, z1), (x_out, y1, z0), faces='zZ')


def ridge_end(b, x, sign, ridge, zc):
    """Remate de telha na ponta da cumeeira: uma placa em bico, rente à borda da empena."""
    xa, xb = x - sign * 0.14, x + sign * 0.02
    prof = [(-0.25, ridge - 0.4), (0.25, ridge - 0.4), (0.25, ridge - 0.04), (0, ridge + 0.14), (-0.25, ridge - 0.04)]
    for xf, out in ((xa, -sign), (xb, sign)):
        b.quad(S.KAWARA, [(xf, y, zc + z) for z, y in prof], out=(out, 0, 0))
    for (za, ya), (zb, yb) in zip(prof[1:], prof[2:] + prof[:1]):
        mid = (0, (ya + yb) / 2 - (ridge - 0.2), (za + zb) / 2)
        b.quad(S.KAWARA, [(xa, ya, zc + za), (xb, ya, zc + za), (xb, yb, zc + zb), (xa, yb, zc + zb)], out=mid)


def build_gate():
    b = Building('gate')
    z0, z1 = ROOF_Z
    arm_y = LINTEL_Y + LINTEL_H   # topo da viga principal
    purlin_y = arm_y + ARM_H      # base das terças

    # Chão de pedra na passagem (sem colisão: 4 cm)
    b.box(S.STONE, (-PASS_HALF, 0, z0 - 0.1), (PASS_HALF, 0.04, MAIN / 2 + 0.2), faces='zZY')

    for sign in (1, -1):
        x = sign * POST_X
        # Pilares principais (na linha do muro) e de apoio (atrás), sobre pedras de base
        b.post(x, 0, 0, LINTEL_Y, size=MAIN, col=False)
        b.post(x, REAR_Z, 0, arm_y, size=REAR, col=False)
        b.box(S.STONE, (x - 0.2, 0, -0.2), (x + 0.2, 0.14, 0.2), faces='xXzZY')
        b.box(S.STONE, (x - 0.16, 0, REAR_Z - 0.16), (x + 0.16, 0.14, REAR_Z + 0.16), faces='xXzZY')
        # Travessa entre os dois pilares e viga que avança sob os beirais
        b.box(S.DARK, (x - 0.05, 2.4, REAR_Z + REAR / 2), (x + 0.05, 2.56, -MAIN / 2), along='z', faces='xXyY')
        b.box(S.DARK, (x - 0.1, arm_y, z0 - 0.3), (x + 0.1, purlin_y, z1 + 0.35), along='z',
              faces='xXyzZ')
        # Viga sob a empena
        gx = sign * (ROOF_X - 0.08)
        b.box(S.DARK, (gx - 0.08, purlin_y, z0 + 0.16), (gx + 0.08, PLATE, z1 - 0.16), along='z', faces='xXy')
        door_leaf(b, sign)

        # Trecho de muro até a ponta do portão (fechado só do lado do pilar)
        xa, xb = sign * (POST_X + MAIN / 2), sign * GATE_HALF
        wall_section(b, min(xa, xb), max(xa, xb), xb, ends='x' if sign > 0 else 'X')
        stud(b, min(xb, xb - sign * STUD), max(xb, xb - sign * STUD), 'xzZ' if sign > 0 else 'XzZ')

        # Colisão: pilares + folha num bloco, e o trecho de muro
        xi = sign * PASS_HALF
        b.col_box((min(xi, xa), 0, REAR_Z - REAR / 2), (max(xi, xa), LINTEL_Y, MAIN / 2))
        b.col_box((min(xa, xb), 0, -COL_HALF), (max(xa, xb), COL_TOP, COL_HALF))

    # Viga principal sobre os pilares, viga de trás e as terças que levam o telhado
    b.box(S.DARK, (-ROOF_X - 0.1, LINTEL_Y, -MAIN / 2), (ROOF_X + 0.1, arm_y, MAIN / 2), along='x',
          faces='xXyzZ', col=True)
    b.box(S.DARK, (-POST_X, LINTEL_Y + 0.1, REAR_Z - 0.07), (POST_X, arm_y, REAR_Z + 0.07), along='x',
          faces='yzZ')
    for z in (z1 - 0.08, z0 + 0.08):
        b.box(S.DARK, (-ROOF_X - 0.4, purlin_y, z - 0.08), (ROOF_X + 0.4, PLATE, z + 0.08), along='x',
              faces='xXyzZ')
    # Calço no meio da viga principal, sob a terça da frente
    b.box(S.DARK, (-0.3, arm_y, z1 - 0.14), (0.3, purlin_y, z1 - 0.02), along='x', faces='xXzZ')

    # Telhado de duas águas com empena de tábuas. Águas retas: num telhado deste tamanho a curva
    # deixaria a colisão íngreme demais para a Nagi andar da aba até a cumeeira
    roof = b.roof((-ROOF_X, z0, ROOF_X, z1), PLATE, GATE_ROOF, axis='x', gable_mat=S.WOOD)
    zc = (z0 + z1) / 2
    ridge = roof['ridge_y']
    # Forro de tábuas por baixo das águas e a empena vista por dentro (o kit só fecha os beirais)
    peak = ridge - GATE_ROOF['ridge'][1] - GATE_ROOF['thickness']
    for z in (z0, z1):
        b.quad(S.WOOD, [(-ROOF_X, PLATE, z), (ROOF_X, PLATE, z), (ROOF_X, peak, zc), (-ROOF_X, peak, zc)],
               out=(0, -1, 0))
    for sign in (1, -1):
        x = sign * (ROOF_X - 0.01)
        b.quad(S.WOOD, [(x, PLATE, z0), (x, PLATE, z1), (x, peak, zc)], out=(-sign, 0, 0))
        ridge_end(b, sign * roof['half'][0], sign, ridge, zc)
    return b


if __name__ == '__main__':
    finish([build_gate(), build_wall(), build_corner()], name='gate-wall', budget=900)

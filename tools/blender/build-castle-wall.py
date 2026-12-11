"""
Muralha de castelo com portão: base de pedra inclinada (ishigaki), muro de reboco branco com
seteiras e capa de telha, canto em L com cunhal e portão pesado de madeira (kōraimon). São três
peças no mesmo .glb, cada uma com a própria origem; o jogo monta a muralha repetindo as peças.

Encaixe: a muralha corre no eixo x, com o eixo do muro de reboco em z = 0 e o lado de FORA em +z.
  castle-wall         x de -1,82 a +1,82 (2 ken); pontas retas e abertas.
  castle-gate         x de -1,82 a +1,82 (2 ken); as pontas têm a mesma seção do módulo.
  castle-wall-corner  origem no cruzamento dos eixos dos dois muros; um braço vai até x = -1,82
                      (fora = +z) e o outro até z = -1,82 (fora = +x). O módulo vizinho fica com o
                      centro a 3,64 m (2 ken) da origem do canto.
Seção (z): pé da base em +1,35, quina de cima da base em +1,05 (a 1,80 m), reboco de -0,175 a
+0,175, face de dentro da base em -0,22, passadiço de tábuas por dentro até -1,20 (a 2,95 m).

Jogo: do chão a Nagi se pendura no topo da base (1,80 m), fica em pé na saliência, dali se pendura
no topo da capa (4,12 m na colisão) e passa para dentro (cai no passadiço). A face inclinada da
base (~80 graus) é vertical na colisão: não se sobe andando. Pelo portão ela passa andando
(2,30 x 3,20 m livres).

Rodar:  blender -b -P tools/blender/build-castle-wall.py   (ou: npm run assets:build -- castle-wall)
Gera:   assets-src/castle-wall.blend, frontend/public/assets/models/castle-wall.glb,
        docs/previews/castle-wall.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
HALF = K              # meio comprimento do módulo e do portão; comprimento de cada braço do canto

# ---------- seção da muralha (igual nas três peças); d = distância ao eixo do muro, + = fora ----------
BASE_H = 1.8          # topo da base de pedra: a Nagi se pendura aqui vinda do chão
BASE_FOOT = 1.35      # pé da base, do lado de fora
BASE_TOP = 1.05       # quina de cima da base, do lado de fora
# Colisão da base: um bloco de face VERTICAL, 5 cm à frente da quina de cima (e 25 cm atrás do pé).
# Com a face inclinada na colisão o controle não funciona: ou a Nagi é levada para cima da quina
# durante o pulo, ou fica parada na rampa íngreme, alta demais para a mão achar a borda
COL_EDGE = 1.1
# quebra da face inclinada, um pouco para dentro da reta (a base "abre" embaixo, em curva)
BASE_MID = (BASE_TOP + (BASE_FOOT - BASE_TOP) * 0.55 - 0.05, BASE_H * 0.45)
BASE_IN = -0.22       # face de dentro da base (reta)
WALL_HALF = 0.175     # meia espessura do reboco (0,35 m)
SKIRT_HALF = 0.2      # rodapé de tábuas escuras, por fora
SKIRT_Y = BASE_H + 0.55
PLASTER_TOP = BASE_H + 2.1   # 2,1 m de muro sobre a base
FILLET_HALF, FILLET_Y = 0.22, PLASTER_TOP + 0.08   # filete de madeira onde a capa assenta
CAP_HALF = 0.40       # meia largura da capa de telha
EAVE_Y = PLASTER_TOP + 0.06  # topo do beiral da capa
CAP_T = 0.07
CAP_PITCH = math.radians(25)
RIDGE = (0.16, 0.09)  # largura e altura da cumeeira da capa
PEAK = EAVE_Y + math.tan(CAP_PITCH) * CAP_HALF           # onde as águas se encontrariam
RIDGE_Y = PEAK - math.tan(CAP_PITCH) * RIDGE[0] / 2      # onde a água entra na cumeeira
CAP_TOP = PEAK + RIDGE[1]
# Colisão: muro e capa são um bloco só, de 0,6 m, com topo plano na altura em que as águas se
# encontram. Sem ressalto de beiral na colisão, ela pula encostada no muro sem bater a cabeça.
# A face de fora fica a 0,85 m da quina da base: é o espaço que o controle exige para ela subir
# na saliência (menos que ~0,82 m e ela não agarra a borda)
COL_OUT, COL_IN = 0.25, -0.35
COL_TOP = PLASTER_TOP + 0.22
# Passadiço (banqueta) por dentro
DECK_Y = min(COL_TOP - 1.17, 3.0)
DECK_T = 0.08
DECK_FASCIA = 0.45    # altura da face de colisão na borda do passadiço, para ela agarrar vinda do chão
DECK_IN = -1.2        # borda de dentro do passadiço
POST_D = -1.08        # linha dos pés-direitos do passadiço
LOOP_Y = PLASTER_TOP - 0.7   # base das seteiras

# ---------- portão ----------
PASS_HALF = 1.15      # meia largura livre da passagem, entre as folhas abertas
LEAF_T = 0.06
MAIN = 0.4            # lado do pilar principal
REAR = 0.24           # lado do pilar de escora
POST_X = PASS_HALF + LEAF_T + MAIN / 2
CHEEK_X = 1.5         # onde a muralha (base + muro) termina, de cada lado do portão
REAR_Z = -1.55        # linha dos pilares de escora (para dentro)
CLEAR = EAVE_Y - 0.76          # altura livre da passagem (base da viga principal)
LINTEL_TOP = CLEAR + 0.5     # viga principal (kabuki) de 0,5 m
ARM_TOP = EAVE_Y + 0.02       # vigas que avançam sobre a viga principal
PLATE = CAP_TOP + 0.015         # onde o telhado assenta: as terças passam por cima da capa do muro
GATE_ROOF = dict(S.ROOF_TILED, pitch=math.radians(28), sag=0.0, lift=0.0, overhang=0.55, verge=0.3)
SMALL_PLATE = CLEAR + 0.1    # telhadinhos sobre as folhas abertas (pilar principal -> pilar de escora)
SMALL_ROOF = dict(S.ROOF_TILED, pitch=math.radians(28), sag=0.0, lift=0.0, overhang=0.18, verge=0.1,
                  thickness=0.1, ridge=(0.16, 0.09))

# ---------- cunhal do canto ----------
QUOIN_H = 2.0                 # 0,2 m acima do resto da base: ela passa por cima andando
QUOIN_BOTTOM = (0.5, BASE_FOOT + 0.17)   # planta do cunhal no chão (em x e em z)
QUOIN_TOP = (0.6, BASE_TOP + 0.2)     # e no topo


class Run:
    """Um trecho reto da muralha em planta: a(d) e b(d) dão as duas pontas da linha à distância d
    do eixo; n é o lado de fora; u(x, z) é a coordenada de textura ao longo do trecho (1 por ken)."""

    def __init__(self, a, b, n, u):
        self.a, self.b, self.n, self.u = a, b, n, u


def straight(x0, x1, u0):
    return Run(lambda d: (x0, d), lambda d: (x1, d), (0, 1), lambda x, z: (x - u0) / K)


def section(inside=True):
    """Perfil da muralha: lista de (nome, material, (d, y), (d, y), lado para onde olha (d, y), veio)."""
    rw = RIDGE[0] / 2
    eb = EAVE_Y - CAP_T
    segs = [
        ('base', S.STONE, (BASE_FOOT, 0), BASE_MID, (1, 0.3), False),
        ('base', S.STONE, BASE_MID, (BASE_TOP, BASE_H), (1, 0.15), False),
        ('ledge', S.STONE, (BASE_TOP, BASE_H), (SKIRT_HALF, BASE_H), (0, 1), False),
        ('skirt', S.DARK, (SKIRT_HALF, BASE_H), (SKIRT_HALF, SKIRT_Y), (1, 0), True),
        ('skirt', S.DARK, (SKIRT_HALF, SKIRT_Y), (WALL_HALF, SKIRT_Y), (0, 1), True),
        ('plaster-out', S.PLASTER, (WALL_HALF, SKIRT_Y), (WALL_HALF, PLASTER_TOP), (1, 0), False),
        ('base-in', S.STONE, (BASE_IN, 0), (BASE_IN, BASE_H), (-1, 0), False),
        ('base-in', S.STONE, (BASE_IN, BASE_H), (-WALL_HALF, BASE_H), (0, 1), False),
        ('plaster-in', S.PLASTER, (-WALL_HALF, BASE_H), (-WALL_HALF, PLASTER_TOP), (-1, 0), False),
        ('cap', S.KAWARA, (rw, CAP_TOP), (-rw, CAP_TOP), (0, 1), True),
    ]
    for s in (1, -1):
        segs += [
            ('cap', S.DARK, (s * WALL_HALF, PLASTER_TOP), (s * FILLET_HALF, PLASTER_TOP), (0, -1), True),
            ('cap', S.DARK, (s * FILLET_HALF, PLASTER_TOP), (s * FILLET_HALF, FILLET_Y), (s, 0), True),
            ('cap', S.DARK, (s * FILLET_HALF, FILLET_Y), (s * CAP_HALF, eb), (0, -1), True),
            ('cap', S.KAWARA, (s * CAP_HALF, eb), (s * CAP_HALF, EAVE_Y), (s, 0), False),
            ('cap', S.KAWARA, (s * CAP_HALF, EAVE_Y), (s * rw, RIDGE_Y), (s * 0.3, 1), False),
            ('cap', S.KAWARA, (s * rw, RIDGE_Y), (s * rw, CAP_TOP), (s, 0), True),
        ]
    return segs


def sweep(b, run, skip=()):
    """Estende o perfil ao longo de um trecho. As pontas ficam abertas (o vizinho encosta)."""
    for name, mat, (da, ya), (db, yb), (od, oy), grain in section():
        if name in skip:
            continue
        a0, b0, a1, b1 = run.a(da), run.b(da), run.a(db), run.b(db)
        pts = [(a0[0], ya, a0[1]), (b0[0], ya, b0[1]), (b1[0], yb, b1[1]), (a1[0], yb, a1[1])]
        va = (ya if abs(yb - ya) > abs(db - da) else da) / T
        vb = va + math.hypot(db - da, yb - ya) / T
        uvs = [(run.u(*a0), va), (run.u(*b0), va), (run.u(*b1), vb), (run.u(*a1), vb)]
        if grain:
            uvs = [(v, u) for u, v in uvs]
        b.quad(mat, pts, uvs, out=(run.n[0] * od, oy, run.n[1] * od))


def section_end(b, x, sign):
    """Fecha a ponta da muralha no plano x (face olhando para `sign` em x): pedra, muro e capa."""
    out = (sign, 0, 0)

    def face(mat, prof, dx=0.0):
        b.quad(mat, [(x + sign * dx, y, d) for d, y in prof], out=out)

    my = BASE_MID[1]
    face(S.STONE, [(BASE_IN, 0), (BASE_FOOT, 0), BASE_MID, (BASE_IN, my)])
    face(S.STONE, [(BASE_IN, my), BASE_MID, (BASE_TOP, BASE_H), (BASE_IN, BASE_H)])
    face(S.DARK, [(WALL_HALF, BASE_H), (SKIRT_HALF, BASE_H), (SKIRT_HALF, SKIRT_Y), (WALL_HALF, SKIRT_Y)])
    face(S.PLASTER, [(-WALL_HALF, BASE_H), (WALL_HALF, BASE_H), (WALL_HALF, PLASTER_TOP), (-WALL_HALF, PLASTER_TOP)])
    face(S.DARK, [(-FILLET_HALF, PLASTER_TOP), (FILLET_HALF, PLASTER_TOP), (FILLET_HALF, FILLET_Y),
                  (-FILLET_HALF, FILLET_Y)])
    eb = EAVE_Y - CAP_T
    for s in (1, -1):
        face(S.KAWARA, [(s * CAP_HALF, eb), (s * CAP_HALF, EAVE_Y), (s * FILLET_HALF, FILLET_Y)])
        face(S.KAWARA, [(s * CAP_HALF, EAVE_Y), (0, PEAK), (0, FILLET_Y), (s * FILLET_HALF, FILLET_Y)])
    rw = RIDGE[0] / 2
    face(S.KAWARA, [(-rw, RIDGE_Y), (rw, RIDGE_Y), (rw, CAP_TOP), (-rw, CAP_TOP)], dx=0.006)


def plaster_with_loopholes(b):
    """Face de fora do reboco do módulo, com duas seteiras de verdade (recuadas): uma retangular
    e uma triangular, na altura de quem está no passadiço."""
    z, zr = WALL_HALF, WALL_HALF - 0.11
    y0, y1 = SKIRT_Y, PLASTER_TOP
    out = (0, 0, 1)

    def wall(x0, xa, ya, yb, x1=None):
        pts = [(x0, ya, z), (xa, ya, z), (xa, yb, z), (x0, yb, z)] if x1 is None else x1
        b.quad(S.PLASTER, pts, [((p[0] + HALF) / K, p[1] / T) for p in pts], out=out)

    def recess(prof):
        """Fundo escuro e laterais de reboco de um furo de perfil [(x, y), ...] (convexo)."""
        cx = sum(p[0] for p in prof) / len(prof)
        cy = sum(p[1] for p in prof) / len(prof)
        b.quad(S.DARK, [(x, y, zr) for x, y in prof], out=out)
        for (xa, ya), (xb, yb) in zip(prof, prof[1:] + prof[:1]):
            inward = (cx - (xa + xb) / 2, cy - (ya + yb) / 2, 0)
            b.quad(S.DARK, [(xa, ya, z), (xb, ya if ya == yb else yb, z), (xb, yb, zr), (xa, ya, zr)], out=inward)

    # Retangular (para arco) no meio do primeiro vão; triangular (para arcabuz) no meio do segundo
    rx0, rx1, ry0, ry1 = -K / 2 - 0.09, -K / 2 + 0.09, LOOP_Y, LOOP_Y + 0.46
    tx0, tx1, txm, ty0, ty1 = K / 2 - 0.19, K / 2 + 0.19, K / 2, LOOP_Y + 0.04, LOOP_Y + 0.4
    wall(-HALF, rx0, y0, y1)
    wall(rx0, rx1, y0, ry0)
    wall(rx0, rx1, ry1, y1)
    wall(rx1, tx0, y0, y1)
    wall(tx0, tx1, y0, ty0)
    wall(tx0, tx1, ty1, y1)
    wall(0, 0, 0, 0, x1=[(tx0, ty0, z), (txm, ty1, z), (tx0, ty1, z)])
    wall(0, 0, 0, 0, x1=[(tx1, ty0, z), (tx1, ty1, z), (txm, ty1, z)])
    wall(tx1, HALF, y0, y1)
    recess([(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)])
    recess([(tx0, ty0), (tx1, ty0), (txm, ty1)])
    # Por dentro, as mesmas seteiras como quadrinhos escuros rentes ao reboco
    zi = -WALL_HALF - 0.008
    b.quad(S.DARK, [(rx0, ry0, zi), (rx1, ry0, zi), (rx1, ry1, zi), (rx0, ry1, zi)], out=(0, 0, -1))
    b.quad(S.DARK, [(tx0, ty0, zi), (tx1, ty0, zi), (txm, ty1, zi)], out=(0, 0, -1))


def trestle(b, x):
    """Cavalete do passadiço: pé-direito, travessa presa no muro e mão-francesa."""
    under = DECK_Y - DECK_T
    b.post(x, POST_D, 0, under - 0.14, size=0.14)
    b.box(S.DARK, (x - 0.06, under - 0.14, DECK_IN + 0.03), (x + 0.06, under, -WALL_HALF), along='z', faces='xXyz')
    b.beam(S.DARK, (x, under - 0.2, POST_D + 0.07), (x, under - 0.85, -WALL_HALF - 0.02), 0.09, 0.09, ends=False)


def build_wall():
    b = Building('castle-wall')
    sweep(b, straight(-HALF, HALF, -HALF), skip=('plaster-out',))
    plaster_with_loopholes(b)
    # Passadiço de tábuas por dentro, sobre dois cavaletes e uma longarina
    b.box(S.WOOD, (-HALF, DECK_Y - DECK_T, DECK_IN), (HALF, DECK_Y, -WALL_HALF), along='x', faces='xXzyY')
    b.box(S.DARK, (-HALF, DECK_Y - DECK_T - 0.14, POST_D - 0.05), (HALF, DECK_Y - DECK_T, POST_D + 0.05), along='x',
          faces='zZy')
    for x in (-K / 2, K / 2):
        trestle(b, x)

    # Colisão: base (bloco), muro com a capa de topo plano e o passadiço
    b.col_box((-HALF, 0, COL_IN), (HALF, BASE_H, COL_EDGE))
    b.col_box((-HALF, BASE_H, COL_IN), (HALF, COL_TOP, COL_OUT))
    b.col_box((-HALF, DECK_Y - DECK_FASCIA, DECK_IN), (HALF, DECK_Y, COL_IN))
    return b


def build_corner():
    b = Building('castle-wall-corner')
    # Dois braços em esquadria: um ao longo de x (fora = +z), outro ao longo de z (fora = +x)
    sweep(b, Run(lambda d: (-HALF, d), lambda d: (d, d), (0, 1), lambda x, z: x / K))
    sweep(b, Run(lambda d: (d, d), lambda d: (d, -HALF), (1, 0), lambda x, z: -z / K))

    # Cunhal: bloco de pedra mais largo e 0,2 m mais alto, na quina de fora
    (b0, b1), (t0, t1) = QUOIN_BOTTOM, QUOIN_TOP
    low = [(b0, b0), (b1, b0), (b1, b1), (b0, b1)]
    top = [(t0, t0), (t1, t0), (t1, t1), (t0, t1)]
    for i in range(4):
        j = (i + 1) % 4
        mid = ((low[i][0] + low[j][0]) / 2 - (b0 + b1) / 2, 0.2, (low[i][1] + low[j][1]) / 2 - (b0 + b1) / 2)
        b.quad(S.STONE, [(low[i][0], 0, low[i][1]), (low[j][0], 0, low[j][1]),
                         (top[j][0], QUOIN_H, top[j][1]), (top[i][0], QUOIN_H, top[i][1])], out=mid)
    b.quad(S.GRANITE, [(x, QUOIN_H, z) for x, z in top], out=(0, 1, 0))

    # Passadiço em L por dentro, com um pé-direito na quina
    under = DECK_Y - DECK_T
    b.box(S.WOOD, (-HALF, under, DECK_IN), (-WALL_HALF, DECK_Y, -WALL_HALF), along='x', faces='xzyY')
    b.box(S.WOOD, (DECK_IN, under, -HALF), (-WALL_HALF, DECK_Y, DECK_IN), along='z', faces='xzyY')
    b.box(S.DARK, (-HALF, under - 0.14, POST_D - 0.05), (POST_D + 0.05, under, POST_D + 0.05), along='x', faces='zZy')
    b.box(S.DARK, (POST_D - 0.05, under - 0.14, -HALF), (POST_D + 0.05, under, POST_D - 0.05), along='z', faces='xXy')
    b.post(POST_D, POST_D, 0, under - 0.14, size=0.14)
    b.beam(S.DARK, (POST_D + 0.05, under - 0.2, POST_D + 0.05), (-WALL_HALF - 0.02, under - 0.85, -WALL_HALF - 0.02),
           0.09, 0.09, ends=False)

    # Colisão: cada braço com base + muro + passadiço; o cunhal é um bloco 0,2 m mais alto na quina
    ci, co, e = COL_IN, COL_OUT, COL_EDGE
    fascia = DECK_Y - DECK_FASCIA
    b.col_box((-HALF, 0, ci), (e, BASE_H, e))
    b.col_box((ci, 0, -HALF), (e, BASE_H, ci))
    b.col_box((t0, 0, t0), (e + 0.15, QUOIN_H, e + 0.15))
    b.col_box((-HALF, BASE_H, ci), (co, COL_TOP, co))
    b.col_box((ci, BASE_H, -HALF), (co, COL_TOP, ci))
    b.col_box((-HALF, fascia, DECK_IN), (ci, DECK_Y, ci))
    b.col_box((DECK_IN, fascia, -HALF), (ci, DECK_Y, DECK_IN))
    return b


def stud(b, x, y, z, sign, r=0.04, h=0.03):
    """Prego de bronze de cabeça em pirâmide, numa face que olha para `sign` em x."""
    tip = (x + sign * h, y, z)
    ring = [(x, y - r, z - r), (x, y - r, z + r), (x, y + r, z + r), (x, y + r, z - r)]
    for p, q in zip(ring, ring[1:] + ring[:1]):
        mid = (sign * 0.5, (p[1] + q[1]) / 2 - y, (p[2] + q[2]) / 2 - z)
        b.quad(S.BRONZE, [p, q, tip], out=mid)


def door_leaf(b, sign):
    """Folha de tábuas aberta para dentro, encostada entre o pilar principal e o de escora. A face
    de fora da folha (com as ferragens) fica virada para a passagem."""
    x_in, x_out = sign * PASS_HALF, sign * (PASS_HALF + LEAF_T)
    z0, z1 = -MAIN / 2, -MAIN / 2 - PASS_HALF
    y0, y1 = 0.08, CLEAR - 0.1
    for x, out in ((x_in, -sign), (x_out, sign)):
        pts = [(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)]
        b.quad(S.WOOD, pts, [(p[2] / T, p[1] / T) for p in pts], out=(out, 0, 0))
    b.box(S.DARK, (x_in, y0, z1), (x_out, y1, z0), faces='zyY')
    # Três cintas de bronze com pregos, e uma tranca escura, na face da passagem
    hidden = 'X' if sign > 0 else 'x'
    for y in (0.5, 1.6, 2.7):
        b.box(S.BRONZE, (x_in - sign * 0.015, y - 0.07, z1 + 0.02), (x_in, y + 0.07, z0), along='z',
              faces='xXyYz'.replace(hidden, ''))
        for i in range(4):
            stud(b, x_in - sign * 0.015, y, z0 - 0.16 - i * 0.28, -sign)
    # Travessas escuras por trás (lado do muro)
    hidden = 'x' if sign > 0 else 'X'
    for y in (1.05, 2.15):
        b.box(S.DARK, (x_out, y - 0.06, z1), (x_out + sign * 0.04, y + 0.06, z0), along='z',
              faces='xXyY'.replace(hidden, ''))


def ridge_end(b, x, sign, ridge, zc=0.0):
    """Remate de telha na ponta da cumeeira: uma placa em bico, rente à borda da empena."""
    xa, xb = x - sign * 0.14, x + sign * 0.02
    prof = [(-0.22, ridge - 0.36), (0.22, ridge - 0.36), (0.22, ridge - 0.04), (0, ridge + 0.13), (-0.22, ridge - 0.04)]
    for xf, out in ((xa, -sign), (xb, sign)):
        b.quad(S.KAWARA, [(xf, y, zc + z) for z, y in prof], out=(out, 0, 0))
    for (za, ya), (zb, yb) in zip(prof[1:], prof[2:] + prof[:1]):
        mid = (0, (ya + yb) / 2 - (ridge - 0.2), (za + zb) / 2)
        b.quad(S.KAWARA, [(xa, ya, zc + za), (xb, ya, zc + za), (xb, yb, zc + zb), (xa, yb, zc + zb)], out=mid)


def build_gate():
    b = Building('castle-gate')
    hm = MAIN / 2

    # Soleira de pedra lavrada no nível do chão (5 cm, sem colisão), da boca da base até os pilares de escora
    b.box(S.GRANITE, (-CHEEK_X, 0, REAR_Z - 0.3), (CHEEK_X, 0.05, BASE_FOOT), faces='zZY')

    for sign in (1, -1):
        x = sign * POST_X
        # Ponta da muralha de cada lado: mesma seção do módulo, fechada do lado da passagem
        xa, xb = sign * CHEEK_X, sign * HALF
        sweep(b, straight(min(xa, xb), max(xa, xb), xb))
        section_end(b, xa, -sign)

        # Pilar principal com sapata e cinta de bronze; pilar de escora atrás, sobre pedra
        b.post(x, 0, 0, CLEAR, size=MAIN, col=False)
        b.box(S.BRONZE, (x - hm - 0.02, 0, -hm - 0.02), (x + hm + 0.02, 0.32, hm + 0.02), faces='xXzZY')
        b.box(S.BRONZE, (x - hm - 0.015, CLEAR - 0.5, -hm - 0.015), (x + hm + 0.015, CLEAR - 0.34, hm + 0.015),
              faces='xXzZyY')
        b.post(x, REAR_Z, 0.12, SMALL_PLATE, size=REAR, col=False)
        b.box(S.STONE, (x - 0.2, 0, REAR_Z - 0.2), (x + 0.2, 0.14, REAR_Z + 0.2), faces='xXzZY')
        # Travessa do pilar principal ao de escora (leva o telhadinho) e viga que avança sobre a principal
        b.box(S.DARK, (x - 0.07, SMALL_PLATE - 0.16, REAR_Z - 0.3), (x + 0.07, SMALL_PLATE, -hm), along='z',
              faces='xXyz')
        ax = sign * 1.25
        b.box(S.DARK, (ax - 0.09, LINTEL_TOP, -0.85), (ax + 0.09, ARM_TOP, 0.85), along='z', faces='xXyzZ')
        door_leaf(b, sign)

        # Telhadinho de duas águas sobre a folha aberta, da viga principal até depois do pilar de escora
        b.roof((x - 0.22, REAR_Z - 0.15, x + 0.22, -hm - 0.12), SMALL_PLATE, SMALL_ROOF, axis='z',
               gable_mat=S.WOOD, col=False)
        b.col_box((x - 0.4, SMALL_PLATE - 0.12, REAR_Z - 0.25), (x + 0.4, SMALL_PLATE + 0.2, -hm))

        # Colisão: pilares + folha num bloco; ponta da muralha (base, muro)
        xi, xo = sign * PASS_HALF, x + sign * hm
        b.col_box((min(xi, xo), 0, REAR_Z - REAR / 2), (max(xi, xo), CLEAR, hm))
        b.col_box((min(xa, xb), 0, COL_IN), (max(xa, xb), BASE_H, COL_EDGE))
        b.col_box((min(xa, xb), BASE_H, COL_IN), (max(xa, xb), COL_TOP, COL_OUT))

    # Viga principal (kabuki) entre as pontas da muralha, com cobre-pregos de bronze
    b.box(S.DARK, (-CHEEK_X, CLEAR, -hm), (CHEEK_X, LINTEL_TOP, hm), along='x', faces='yYzZ', col=True)
    for sx in (-0.9, -0.3, 0.3, 0.9):
        for z, out in ((hm + 0.006, 1), (-hm - 0.006, -1)):
            y = (CLEAR + LINTEL_TOP) / 2
            b.quad(S.BRONZE, [(sx - 0.07, y, z), (sx, y - 0.07, z), (sx + 0.07, y, z), (sx, y + 0.07, z)], out=(0, 0, out))
    # Terças que levam o telhado: passam por fora da capa do muro e por cima dela
    for z in (-0.44, 0.44):
        b.box(S.DARK, (-CHEEK_X - 0.22, ARM_TOP, z - 0.07), (CHEEK_X + 0.22, PLATE, z + 0.07), along='x',
              faces='xXyzZ')
    # Fecho de tábuas entre a viga principal e o telhado
    for out in (1, -1):
        b.quad(S.WOOD, [(-CHEEK_X, LINTEL_TOP, out * 0.03), (CHEEK_X, LINTEL_TOP, out * 0.03),
                        (CHEEK_X, PLATE + 0.3, out * 0.03), (-CHEEK_X, PLATE + 0.3, out * 0.03)], out=(0, 0, out))

    # Telhado principal de duas águas, cumeeira ao longo da muralha
    roof = b.roof((-CHEEK_X, -0.5, CHEEK_X, 0.5), PLATE, GATE_ROOF, axis='x', gable_mat=S.WOOD)
    ridge = roof['ridge_y']
    peak = ridge - GATE_ROOF['ridge'][1] - GATE_ROOF['thickness']
    for z in (-0.5, 0.5):  # forro de tábuas por baixo das águas
        b.quad(S.WOOD, [(-CHEEK_X, PLATE, z), (CHEEK_X, PLATE, z), (CHEEK_X, peak, 0), (-CHEEK_X, peak, 0)],
               out=(0, -1, 0))
    for sign in (1, -1):
        ridge_end(b, sign * roof['half'][0], sign, ridge)
    return b


BUDGETS = {'castle-wall': 350, 'castle-wall-corner': 450, 'castle-gate': 1000}

if __name__ == '__main__':
    pieces = [build_wall(), build_corner(), build_gate()]
    finish(pieces, name='castle-wall', budget=1000)
    for piece in pieces:
        if piece.triangles > BUDGETS[piece.name]:
            print(f'CASTLE_WALL AVISO peca={piece.name} passou do orcamento da tarefa: '
                  f'{piece.triangles} > {BUDGETS[piece.name]} triangulos')

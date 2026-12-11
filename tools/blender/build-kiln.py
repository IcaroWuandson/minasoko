"""
Forno de cerâmica em degraus (noborigama), ao lado da oficina do oleiro: três câmaras abobadadas de
barro em sequência, cada uma um degrau acima da outra sobre uma rampa de pedra, com a fornalha baixa
na frente (+z) e a chaminé de pedra no fundo (-z). Por cima, um telheiro aberto de tábuas com pedras,
em dois lances (o de trás mais alto, acompanhando a subida), sobre seis pilares.

Lateral direita: portinholas em arco fechadas com pedras e um respiro por câmara. Lateral esquerda,
sob o beiral: lenha em fiadas, torno de oleiro, tina de barro molhado e um estrado com potes e
tigelas crus (alguns esmaltados). Na frente, à direita, o monte de cacos.

Jogo: é um telheiro aberto, a Nagi ANDA por baixo dele. A colisão do telhado é oca (uma laje por
água e uma aba plana em cada beiral do lance da frente), para ela andar no corredor da esquerda e
subir pulando da fornalha para as câmaras, de degrau em degrau, até a chaminé. De fora, ela se
pendura no beiral do lance da frente (aba a ~2,8 m), anda até a cumeeira e pula para o lance de trás.

Rodar:  blender -b -P tools/blender/build-kiln.py   (ou: npm run assets:build -- kiln)
Gera:   assets-src/kiln.blend, frontend/public/assets/models/kiln.glb, docs/previews/kiln.png
"""
import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import FASCIA, Building, finish  # noqa: E402

T = S.TILE_M
XP = 2.5                            # eixo dos pilares (meia largura do telheiro)
POST = 0.18
Z_FRONT, Z_MID, Z_BACK = 3.9, 0.9, -3.3   # fileiras de pilares
PLATE_F, PLATE_B = 2.8, 3.45        # topo das vigas do lance da frente e do de trás
ROOF = dict(S.ROOF_BOARD, overhang=0.7, verge=0.4)
LIP = 0.9                           # largura da aba plana de colisão no beiral do lance da frente
SLAB = 0.16                         # espessura das lajes inclinadas de colisão
RAFTER = 0.09

# Forno: fornalha e três câmaras de 2,0 m, cada uma 0,45 m acima da anterior
KX = 1.2                            # meia largura das câmaras
PLINTH_X = 1.28                     # meia largura da rampa de pedra
VAULT_H = 1.0                       # raio vertical da abóbada (o topo plano fica a 0,95)
TOP_H = VAULT_H * math.sin(math.radians(72))
FIRE = (-0.8, 2.9, 0.8, 3.9)        # fornalha: x0, z0, x1, z1
FIRE_H = 0.75
CHAMBERS = [(2.9, 0.9, 0.2), (0.9, -1.1, 0.65), (-1.1, -3.1, 1.1)]   # z da frente, z de trás, base
FLUE_H = 3.2                        # coletor de fumaça de barro, entre a última câmara e a chaminé
CHIMNEY = (-0.4, -4.55, 0.4, -3.75)
CHIMNEY_H = 4.75

# Lateral esquerda (entre os pilares e a borda do beiral)
SIDE_X0, SIDE_X1 = -2.95, -2.33
WOOD_Z = (2.0, 3.98)                # lenha (a caixa de colisão engole o pilar do canto da frente)
WOOD_H = 1.15
WORK_Z = (-3.38, -0.2)              # estrado, tina e torno (a caixa engole o pilar do canto de trás)
WORK_H = 0.85
RACK_Z = (-3.38, -1.75)


def turned(b, mat, x, z, prof, sides=6, cap=None, cap_drop=0.0, phase=0.5):
    """
    Peça torneada de `sides` lados: `prof` = [(raio, y), ...] de baixo para cima. `cap`: material da
    tampa no último anel, `cap_drop` abaixo da borda (boca de pote, barro dentro da tina).
    """
    def ring(r, y):
        return [(x + r * math.cos(2 * math.pi * (i + phase) / sides), y, z + r * math.sin(2 * math.pi * (i + phase) / sides))
                for i in range(sides)]

    rings = [ring(r, y) for r, y in prof]
    for lo, hi in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            out = ((lo[i][0] + lo[j][0]) / 2 - x, 0.0, (lo[i][2] + lo[j][2]) / 2 - z)
            b.quad(mat, [lo[i], lo[j], hi[j], hi[i]], out=out)
    if cap:
        r, y = prof[-1]
        top = ring(r * (0.9 if cap_drop else 1.0), y - cap_drop)
        b.quad(cap, top, [(p[0] / T, p[2] / T) for p in top], (0, 1, 0))


def col_slab(b, lo, hi, width, thick=SLAB):
    """
    Laje inclinada só de colisão: a face de cima vai do ponto `lo` ao `hi` (meio de cada borda) e tem
    `width` de largura. Usa beam(col=True) do kit, que cria o sólido convexo, e descarta a malha
    visível que vem junto (o kit não tem um sólido inclinado sem malha).
    """
    lo, hi = Vector(lo), Vector(hi)
    d = (hi - lo).normalized()
    up = d.cross(Vector((0, 1, 0)).cross(d).normalized())
    mb = b.mb(S.DARK)
    nv, nf = len(mb.verts), len(mb.faces)
    b.beam(S.DARK, lo - up * (thick / 2), hi - up * (thick / 2), width, thick, col=True)
    del mb.verts[nv:], mb.weights[nv:], mb.faces[nf:], mb.uvs[nf:], mb.smooth[nf:]


def rafter(b, z, sign, eave, peak, w=0.08, d=RAFTER):
    """Caibro sob as tábuas, do beiral (x, y) à cumeeira (0, y): fundo, dois lados e o topo no beiral."""
    (xa, ya), yb = eave, peak
    xa *= sign
    length = math.hypot(xa, yb - ya) / T
    h = w / 2
    b.quad(S.DARK, [(xa, ya - d, z - h), (xa, ya - d, z + h), (0, yb - d, z + h), (0, yb - d, z - h)],
           [(0, 0), (w / T, 0), (w / T, length), (0, length)], (0, -1, 0))
    for side in (-1, 1):
        zs = z + side * h
        b.quad(S.DARK, [(xa, ya - d, zs), (xa, ya, zs), (0, yb, zs), (0, yb - d, zs)],
               [(0, 0), (d / T, 0), (d / T, length), (0, length)], (0, 0, side))
    b.quad(S.DARK, [(xa, ya - d, z - h), (xa, ya - d, z + h), (xa, ya, z + h), (xa, ya, z - h)],
           [(0, 0), (w / T, 0), (w / T, d / T), (0, d / T)], (sign, 0, 0))


def rock(b, rng, x, z, roof_y):
    """Pedra sobre o telhado: tronco de pirâmide torto, com a base acompanhando a água."""
    rx, rz, h = rng.uniform(0.13, 0.19), rng.uniform(0.17, 0.25), rng.uniform(0.11, 0.16)
    yaw = rng.uniform(-0.5, 0.5)
    c, s = math.cos(yaw), math.sin(yaw)

    def corner(sx, sz, k):
        px, pz = sx * rx * k, sz * rz * k
        return x + px * c - pz * s, z + px * s + pz * c

    signs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    base = [(px, roof_y(px) - 0.02, pz) for px, pz in (corner(sx, sz, 1.0) for sx, sz in signs)]
    top = [(px, roof_y(x) + h * rng.uniform(0.8, 1.0), pz)
           for px, pz in (corner(sx, sz, rng.uniform(0.5, 0.7)) for sx, sz in signs)]
    for i in range(4):
        j = (i + 1) % 4
        mid = ((base[i][0] + base[j][0]) / 2 - x, 0.3, (base[i][2] + base[j][2]) / 2 - z)
        b.quad(S.STONE, [base[i], base[j], top[j], top[i]], out=mid)
    b.quad(S.STONE, top, [(p[0] / T, p[2] / T) for p in top], (0, 1, 0))


def lance(b, rng, rect, plate, lip, rafters, rocks):
    """
    Um lance do telheiro: telhado de tábuas (cumeeira em z), forro, empenas por dentro, caibros,
    cumeeira, ripas e pedras. Colisão oca: uma laje por água e, se `lip`, a aba plana nos beirais.
    """
    x0, z0, x1, z1 = rect
    roof = b.roof(rect, plate, ROOF, axis='z', gable_mat=S.WOOD, col=False)
    ex = roof['half'][0]                    # borda do beiral em x
    th, tan = ROOF['thickness'], math.tan(ROOF['pitch'])
    crest = roof['eave_y'] + tan * ex       # topo das tábuas na cumeeira
    peak = crest - th
    za, zb = z0 - ROOF['verge'], z1 + ROOF['verge']

    def roof_y(x):
        return roof['eave_y'] + tan * (ex - abs(x))

    for sign in (-1, 1):
        if lip:
            xa, xb = sorted((sign * (ex - LIP), sign * ex))
            b.col_box((xa, roof['lip_y'] - FASCIA, za), (xb, roof['lip_y'], zb))
            col_slab(b, (sign * (ex - LIP), roof['lip_y'], (za + zb) / 2), (0, crest, (za + zb) / 2), zb - za)
        else:
            col_slab(b, (sign * ex, roof['eave_y'], (za + zb) / 2), (0, crest, (za + zb) / 2), zb - za)
        # Forro (o kit só fecha os beirais)
        b.quad(S.WOOD, [(sign * XP, plate, z0), (sign * XP, plate, z1), (0, peak, z1), (0, peak, z0)], out=(0, -1, 0))
        for z in rafters:
            rafter(b, z, sign, (ex - 0.05, roof['eave_y'] - th), peak)
        # Ripas ao comprido e pedras segurando as tábuas (enfeite, sem colisão)
        for k, x in enumerate((1.75,)):
            y = roof_y(x) + 0.035
            b.beam(S.DARK, (sign * x, y, za + 0.1), (sign * x, y, zb - 0.1), 0.1, 0.07, bottom=False)
            n = rocks[k]
            for i in range(n):
                z = za + 0.5 + (zb - za - 1.0) * (i + 0.5) / n + rng.uniform(-0.3, 0.3)
                rock(b, rng, sign * x + rng.uniform(-0.03, 0.03), z, roof_y)
    # Empenas vistas por dentro (o kit só desenha por fora)
    for z, out in ((z0 + 0.02, 1), (z1 - 0.02, -1)):
        b.quad(S.WOOD, [(-XP, plate, z), (XP, plate, z), (0, peak, z)], out=(0, 0, out))
    b.box(S.DARK, (-0.08, peak - 0.24, za + 0.1), (0.08, peak - 0.07, zb - 0.1), along='z', faces='xXyzZ')
    return roof, crest


def structure(b):
    """Seis pilares, vigas do topo, travessas das empenas e mãos-francesas."""
    s = POST / 2
    for sign in (-1, 1):
        x = sign * XP
        b.post(x, Z_FRONT, 0, PLATE_F, size=POST, col=False)
        b.post(x, Z_MID, 0, PLATE_B, size=POST, col=False)
        b.post(x, Z_BACK, 0, PLATE_B, size=POST, col=False)
        b.box(S.DARK, (x - 0.08, PLATE_F - 0.2, Z_MID + s), (x + 0.08, PLATE_F, Z_FRONT + 0.3), along='z', faces='xXyZ')
        b.box(S.DARK, (x - 0.08, PLATE_B - 0.2, Z_BACK - 0.3), (x + 0.08, PLATE_B, Z_MID + 0.3), along='z', faces='xXyzZ')
        for z, dz, plate in ((Z_FRONT, -1, PLATE_F), (Z_MID, 1, PLATE_F), (Z_MID, -1, PLATE_B), (Z_BACK, 1, PLATE_B)):
            b.beam(S.DARK, (x, plate - 0.8, z + dz * s), (x, plate - 0.2, z + dz * 0.65), 0.09, 0.09, ends=False)
    # Travessas sob as empenas da frente e do fundo (no meio não há: ela passa em pé por cima das câmaras)
    b.box(S.DARK, (-XP + s, PLATE_F - 0.2, Z_FRONT - 0.07), (XP - s, PLATE_F, Z_FRONT + 0.07), along='x', faces='yzZ')
    b.box(S.DARK, (-XP + s, PLATE_B - 0.2, Z_BACK - 0.07), (XP - s, PLATE_B, Z_BACK + 0.07), along='x', faces='yzZ')


def vault_profile(base):
    """Meio barril de 5 faces: pontos (x, y) da direita para a esquerda, com o topo plano."""
    return [(KX * math.cos(math.radians(a)), base + VAULT_H * math.sin(math.radians(a))) for a in range(0, 181, 36)]


def kiln(b):
    """Rampa de pedra em degraus, fornalha, três câmaras com portinhola e respiro, duto e chaminé."""
    # Fornalha: bloco de pedra com a boca escura, ombreiras, verga e brasas
    x0, z0, x1, z1 = FIRE
    b.box(S.STONE, (x0, 0, z0), (x1, FIRE_H, z1), faces='xXZY', col=True)
    b.quad(S.DARK, [(-0.27, 0, z1 + 0.02), (0.27, 0, z1 + 0.02), (0.27, 0.44, z1 + 0.02), (-0.27, 0.44, z1 + 0.02)], out=(0, 0, 1))
    b.quad(S.LACQUER, [(-0.18, 0.02, z1 + 0.03), (0.18, 0.02, z1 + 0.03), (0.1, 0.14, z1 + 0.03), (-0.12, 0.12, z1 + 0.03)], out=(0, 0, 1))
    for sign in (-1, 1):
        xa, xb = sorted((sign * 0.27, sign * 0.45))
        b.box(S.GRANITE, (xa, 0, z1), (xb, 0.44, z1 + 0.1), faces='xXZ')
    b.box(S.GRANITE, (-0.52, 0.44, z1), (0.52, 0.58, z1 + 0.13), along='x', faces='xXyYZ')
    # Soleira de cinzas na frente da boca
    b.box(S.EARTH, (-0.5, 0, z1 + 0.13), (0.5, 0.04, z1 + 0.6), faces='xXZY')

    for i, (zf, zb, base) in enumerate(CHAMBERS):
        zc = (zf + zb) / 2
        # Degrau da rampa de pedra
        b.box(S.STONE, (-PLINTH_X, 0, zb), (PLINTH_X, base, zf), faces='xXYZ' + ('z' if i == 2 else ''))
        prof = vault_profile(base)
        for (xa, ya), (xb, yb) in zip(prof, prof[1:]):
            out = ((xa + xb) / 2, (ya + yb) / 2 - base, 0)
            b.quad(S.EARTH, [(xa, ya, zf), (xb, yb, zf), (xb, yb, zb), (xa, ya, zb)], out=out)
        b.quad(S.EARTH, [(x, y, zf) for x, y in prof], out=(0, 0, 1))
        if i == 2:
            b.quad(S.EARTH, [(x, y, zb) for x, y in prof], out=(0, 0, -1))
        # Portinhola em arco, fechada com pedras, na lateral direita
        xi, xo = 0.95, PLINTH_X - 0.02
        arch = [(-0.32, 0.0), (0.32, 0.0), (0.32, 0.38), (0.16, 0.6), (-0.16, 0.6), (-0.32, 0.38)]
        pts = [(zc + dz, base + dy) for dz, dy in arch]
        b.quad(S.STONE, [(xo, y, z) for z, y in pts], [(z / T, y / T) for z, y in pts], (1, 0, 0))
        for (za, ya), (zb_, yb), out in ((pts[1], pts[2], (0, 0, 1)), (pts[2], pts[3], (0, 0.6, 1)), (pts[3], pts[4], (0, 1, 0)),
                                        (pts[4], pts[5], (0, 0.6, -1)), (pts[5], pts[0], (0, 0, -1))):
            b.quad(S.GRANITE, [(xi, ya, za), (xo, ya, za), (xo, yb, zb_), (xi, yb, zb_)], out=out)
        # Respiro: um toco de pedra com a boca escura, no ombro da abóbada
        vz = zc - 0.62
        b.box(S.GRANITE, (0.5, base + 0.72, vz - 0.1), (0.72, base + 1.0, vz + 0.1), faces='xXzZ')
        b.box(S.DARK, (0.5, base + 0.99, vz - 0.1), (0.72, base + 1.0, vz + 0.1), faces='Y')
        # Colisão: uma caixa baixa por câmara, com o topo na altura do topo plano da abóbada
        b.col_box((-0.95, 0, zb), (0.95, base + TOP_H, zf))

    # Coletor de barro e chaminé de pedra, com colarinho e boca escura (uma caixa de colisão para os dois)
    zb = CHAMBERS[-1][1]
    cx0, cz0, cx1, cz1 = CHIMNEY
    b.box(S.EARTH, (-0.5, 0, cz1), (0.5, FLUE_H, zb), faces='xXYZ')
    b.box(S.STONE, (cx0, 0, cz0), (cx1, CHIMNEY_H, cz1), faces='xXzZ')
    b.col_box((-0.5, 0, cz0), (0.5, CHIMNEY_H, zb))
    b.box(S.DARK, (cx0, CHIMNEY_H - 0.02, cz0), (cx1, CHIMNEY_H, cz1), faces='Y')
    b.box(S.GRANITE, (cx0 - 0.07, CHIMNEY_H - 0.24, cz0 - 0.07), (cx1 + 0.07, CHIMNEY_H - 0.1, cz1 + 0.07))
    b.box(S.STONE, (cx0 - 0.12, 0, cz0 - 0.12), (cx1 + 0.12, 0.5, cz1 + 0.12), faces='xXzZY')


def firewood(b):
    """Lenha em quatro fiadas desencontradas entre duas estacas, com umas achas soltas por cima."""
    rng = random.Random(4)
    z0, z1 = WOOD_Z[0], WOOD_Z[1] - 0.22
    h = WOOD_H / 4
    for i in range(4):
        dx, dz = 0.0, rng.uniform(0.0, 0.1)
        b.box(S.DARK if i % 2 else S.WOOD, (SIDE_X0 + 0.03 + dx, i * h, z0 + 0.05 + dz), (SIDE_X1 - 0.03 + dx, (i + 1) * h, z1 - dz),
              along='x', faces='xXzZ' + ('Y' if i == 3 else ''))
    b.post(SIDE_X1 - 0.12, z0, 0, WOOD_H + 0.25, size=0.07, mat=S.DARK, col=False)
    b.post(SIDE_X0 + 0.12, z0, 0, WOOD_H + 0.25, size=0.07, mat=S.DARK, col=False)
    for z, tilt in ((z0 + 0.5, 0.05), (z0 + 0.95, -0.04), (z0 + 1.3, 0.02)):
        b.beam(S.WOOD, (SIDE_X0 + 0.02, WOOD_H + 0.06, z), (SIDE_X1 + 0.05, WOOD_H + 0.06 + tilt, z + tilt), 0.13, 0.12)
    # Machado cravado num toco, ao lado
    turned(b, S.WOOD, SIDE_X1 - 0.25, z0 - 0.42, [(0.2, 0), (0.19, 0.36)], cap=S.WOOD)
    b.col_box((SIDE_X0, 0, WOOD_Z[0]), (SIDE_X1, WOOD_H, WOOD_Z[1]))


def workplace(b):
    """Estrado com potes e tigelas crus, tina de barro molhado e torno de oleiro (uma caixa de colisão)."""
    z0, z1 = RACK_Z
    top = 0.34
    b.box(S.WOOD, (SIDE_X0, top - 0.06, z0), (SIDE_X1, top, z1), along='z')
    for z in (z0 + 0.35, (z0 + z1) / 2 + 0.1, z1 - 0.15):
        b.box(S.DARK, (SIDE_X0 + 0.04, 0, z - 0.06), (SIDE_X1 - 0.04, top - 0.06, z + 0.06), along='x', faces='xXzZ')
    xa, xb = SIDE_X0 + 0.17, SIDE_X1 - 0.16
    jar = [(0.09, 0), (0.17, 0.17), (0.1, 0.34)]
    tall = [(0.08, 0), (0.13, 0.26), (0.07, 0.44)]
    bowl = [(0.06, 0), (0.15, 0.1)]
    cup = [(0.05, 0), (0.08, 0.11)]

    def put(prof, mat, x, z, y=top, cap=S.DARK, drop=0.03):
        turned(b, mat, x, z, [(r, y + h) for r, h in prof], cap=cap, cap_drop=drop, phase=(x * 7 + z * 3) % 1)

    put(jar, S.EARTH, xa, z1 - 0.2)
    put(tall, S.GRANITE, xb, z1 - 0.22)
    put(bowl, S.EARTH, xa + 0.03, z1 - 0.6, cap=S.EARTH)
    put(bowl, S.BRONZE, xb, z1 - 0.62, cap=S.BRONZE)
    put(jar, S.EARTH, xb - 0.02, z1 - 1.0)
    put(cup, S.EARTH, xa - 0.04, z1 - 0.9, cap=None)
    put(cup, S.GRANITE, xa + 0.1, z1 - 1.08, cap=None)
    # Pilha de três tigelas
    put([(0.06, 0), (0.15, 0.1), (0.15, 0.2)], S.EARTH, xa + 0.02, z1 - 1.38, cap=S.EARTH)
    # Tina de barro molhado e torno (disco sobre toco) com um pote começado
    tz = z1 + 0.5
    turned(b, S.WOOD, (SIDE_X0 + SIDE_X1) / 2, tz, [(0.27, 0), (0.3, 0.6)], sides=8)
    turned(b, S.EARTH, (SIDE_X0 + SIDE_X1) / 2, tz, [(0.3, 0.6)], sides=8, cap=S.EARTH, cap_drop=0.07)
    wz = z1 + 1.2
    wx = SIDE_X1 - 0.3
    turned(b, S.DARK, wx, wz, [(0.13, 0), (0.11, 0.46)])
    turned(b, S.WOOD, wx, wz, [(0.3, 0.46), (0.3, 0.52)], sides=8, cap=S.WOOD)
    turned(b, S.EARTH, wx, wz, [(0.07, 0.52), (0.11, 0.62), (0.08, 0.72)], cap=S.DARK, cap_drop=0.02)
    b.col_box((SIDE_X0, 0, WORK_Z[0]), (SIDE_X1 + 0.03, WORK_H, WORK_Z[1]))


def shards(b):
    """Monte de cacos na frente, à direita: um monte baixo, cacos soltos e um pote rachado."""
    cx, cz = 1.75, 4.25
    ring = [(cx + 0.62 * math.cos(a), 0.0, cz + 0.5 * math.sin(a)) for a in (0.3, 1.5, 2.7, 3.9, 5.2)]
    apex = (cx + 0.05, 0.34, cz - 0.03)
    for p, q in zip(ring, ring[1:] + ring[:1]):
        b.quad(S.EARTH, [p, q, apex], out=((p[0] + q[0]) / 2 - cx, 0.6, (p[2] + q[2]) / 2 - cz))
    rng = random.Random(9)
    for k in range(7):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.15, 0.6)
        x, z = cx + r * math.cos(a), cz + r * 0.8 * math.sin(a)
        y = 0.34 * max(0.0, 1 - r / 0.62) + 0.035
        s = rng.uniform(0.09, 0.15)
        pts = [(x - s, y, z - s * 0.6), (x + s, y + rng.uniform(0, 0.07), z - s * 0.2), (x + s * 0.2, y + rng.uniform(0.02, 0.1), z + s)]
        b.quad((S.GRANITE, S.EARTH, S.BRONZE, S.EARTH)[k % 4], pts, out=(0, 1, 0))
    turned(b, S.EARTH, cx - 0.72, cz + 0.2, [(0.1, 0), (0.18, 0.16), (0.13, 0.27)], cap=S.DARK, cap_drop=0.05)


def build():
    b = Building('kiln')
    rng = random.Random(31)
    # Chão de terra batida sob o telheiro (3 cm: sem colisão)
    b.box(S.EARTH, (-XP - 0.45, 0, Z_BACK - 0.3), (XP + 0.3, 0.03, Z_FRONT + 0.3), faces='xXzZY')
    structure(b)
    front, crest_f = lance(b, rng, (-XP, Z_MID + ROOF['verge'] + 0.05, XP, Z_FRONT), PLATE_F, True, (2.1, 3.3), (2,))
    back, crest_b = lance(b, rng, (-XP, Z_BACK, XP, Z_MID), PLATE_B, False, (-2.4, -1.2, 0.1), (3,))
    kiln(b)
    firewood(b)
    workplace(b)
    shards(b)

    # Conferência das medidas de jogo
    cos = math.cos(ROOF['pitch'])
    under_f, under_b = crest_f - SLAB / cos, crest_b - SLAB / cos
    tops = [base + TOP_H for _, _, base in CHAMBERS]
    assert S.EAVE_GRAB[0] <= front['lip_y'] <= S.EAVE_GRAB[1], f'aba de colisão fora do alcance: {front["lip_y"]:.2f}'
    assert front['lip_y'] - FASCIA >= S.OPENING_MIN[1], 'beiral baixo demais para passar por baixo'
    assert under_f - tops[1] >= 1.9 and under_b - tops[2] >= 1.9, 'falta altura livre sobre as câmaras'
    corridor = -PLINTH_X - SIDE_X1
    assert corridor >= S.OPENING_MIN[0]
    print(f'KILN passagem: corredor_esquerdo={corridor:.2f} sob_aba={front["lip_y"] - FASCIA:.2f} '
          f'topos_das_camaras={tops[0]:.2f}/{tops[1]:.2f}/{tops[2]:.2f} laje_na_cumeeira={under_f:.2f}/{under_b:.2f} '
          f'cumeeiras={crest_f:.2f}/{crest_b:.2f} m')
    return b


finish(build(), budget=1200)

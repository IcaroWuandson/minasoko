"""
Pontes de madeira: duas peças no mesmo .glb, cada uma com a origem no centro, no nível das margens
(y = 0). O comprimento corre em z: atravessa-se andando de -z para +z (ou o contrário).

  bridge-arched  ponte arqueada de santuário (taiko-bashi suave): vão de 8 m, 2,2 m de largura,
                 tabuleiro de tábuas em arco de círculo que sobe até 1,0 m acima das margens,
                 guarda-corpos de laca vermelha com pilaretes a cada 1,33 m e remates de bronze em
                 cebola (giboshi) nos quatro pilares das pontas, duas vigas-arco e dois cavaletes
                 de pilares redondos que descem até 2,0 m abaixo das margens. Em cada ponta, uma
                 soleira de pedra lavrada de 0,6 m (a peça inteira vai de z = -4,6 a +4,6).
  bridge-flat    pinguela reta de tábuas desencontradas: 6 m x 1,5 m, tabuleiro a 0,25 m das
                 margens, uma tábua-rampa em cada ponta (até z = +-3,6), dois cavaletes de troncos
                 descendo até 2,0 m abaixo das margens e uma corda-corrimão baixa só do lado +x.

Encaixe no mapa: as margens ficam em y = 0. Na arqueada o riacho cabe entre z = -4 e +4 (as
soleiras assentam na margem, de |z| = 4,0 a 4,6). Na pinguela o tabuleiro vai até |z| = 3,0 e as
rampas pousam na margem em |z| = 3,6: o riacho tem de caber em |z| < 3,0.

Jogo: a Nagi atravessa andando, correndo e em disparada. A colisão do arco são seis rampas
encadeadas (cordas do arco; a mais inclinada tem ~22 graus, a tangente na ponta ~26 graus) mais uma
rampinha sobre cada soleira; os guarda-corpos são três caixas finas por lado. Na pinguela, o
tabuleiro e as duas rampas. Pilares dos cavaletes, corda e estacas não têm colisão.

Rodar:  blender -b -P tools/blender/build-bridge.py   (ou: npm run assets:build -- bridge)
Gera:   assets-src/bridge.blend, frontend/public/assets/models/bridge.glb, docs/previews/bridge.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M
DEPTH = 2.0                  # quanto os cavaletes descem abaixo das margens (leito do riacho)
BUDGET = {'bridge-arched': 900, 'bridge-flat': 350}

# ---------- ponte arqueada ----------
SPAN = 4.0                   # meio vão (o arco vai de z = -4 a +4)
SILL = 0.06                  # topo da soleira de pedra sobre a margem
SILL_L = 0.6                 # comprimento da soleira
RISE = 0.94                  # flecha do arco sobre a soleira: o meio fica a 1,00 m das margens
RADIUS = (SPAN * SPAN + RISE * RISE) / (2 * RISE)
HALF_W = 1.1                 # meia largura do tabuleiro
DECK_T = 0.07                # espessura das tábuas
GIRDER_X, GIRDER_W, GIRDER_H = 0.96, 0.2, 0.26    # vigas-arco, sob as bordas do tabuleiro
SEGS = 12                    # trechos retos do arco visível
COL_SEGS = 6                 # rampas de colisão
RAIL_X = 1.01                # eixo dos guarda-corpos
BALUSTER, BALUSTER_H = 0.11, 0.96
RAIL_TOP, RAIL_MID = 0.82, 0.42       # eixo das duas travessas, acima do tabuleiro
NEWEL_Z = SPAN + 0.1         # pilares das pontas, em cima da soleira
NEWEL, NEWEL_H = 0.19, 1.14
POSTS_Z = [-NEWEL_Z, -SPAN * 2 / 3, -SPAN / 3, 0.0, SPAN / 3, SPAN * 2 / 3, NEWEL_Z]
RAIL_COL_H = 0.85            # altura da colisão do guarda-corpo acima do tabuleiro
BENT_Z = 1.55                # cavaletes
BENT_X = 0.86

# ---------- pinguela ----------
F_HALF = 3.0                 # meio comprimento do tabuleiro
F_W = 0.75                   # meia largura
F_Y = 0.25                   # topo do tabuleiro
F_T = 0.06                   # espessura das tábuas
F_RAMP = 0.6                 # comprimento (em planta) de cada tábua-rampa
F_BENT_Z = 1.6
F_POST_X = 0.9               # troncos dos cavaletes, por fora do tabuleiro
ROPE_Y = 0.62                # altura da corda acima do tabuleiro, nos troncos


def deck_y(z):
    """Altura do topo do tabuleiro da ponte arqueada em z (arco de círculo; plano sobre as soleiras)."""
    if abs(z) >= SPAN:
        return SILL
    return SILL + math.sqrt(RADIUS * RADIUS - z * z) - (RADIUS - RISE)


def ring(c, r, n, turn=0.5):
    """Pontos de um polígono regular horizontal de `n` lados: centro c = (x, y, z), apótema r."""
    x, y, z = c
    rc = r / math.cos(math.pi / n)
    step = 2 * math.pi / n
    return [(x + rc * math.sin((i + turn) * step), y, z + rc * math.cos((i + turn) * step)) for i in range(n)]


def prism(b, mat, c0, c1, r0, r1=None, n=6, caps=''):
    """
    Tronco de prisma de `n` lados em pé (o kit não tem cilindro): do anel de centro c0 e apótema r0
    ao de centro c1 e apótema r1. Os centros podem estar desalinhados (pilar inclinado); r1 = 0 fecha
    em bico. `caps`: 'y' fecha embaixo, 'Y' fecha em cima.
    """
    r1 = r0 if r1 is None else r1
    lo, hi = ring(c0, r0, n), ring(c1, max(r1, 1e-6), n)
    side = (r0 + r1) * math.tan(math.pi / n)
    dy = c1[1] - c0[1]
    v0 = c0[1] / T
    v1 = v0 + math.hypot(dy, r1 - r0) / T
    step = 2 * math.pi / n
    for i in range(n):
        j = (i + 1) % n
        a = (i + 1.0) * step
        out = (math.sin(a) * dy, r0 - r1, math.cos(a) * dy)
        u0, u1 = i * side / T, (i + 1) * side / T
        pts = [lo[i], lo[j], hi[j], hi[i]] if r1 > 1e-6 else [lo[i], lo[j], c1]
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)] if r1 > 1e-6 else [(u0, v0), (u1, v0), ((u0 + u1) / 2, v1)]
        b.quad(mat, pts, uvs, out=out)
    if 'Y' in caps:
        b.quad(mat, hi, out=(0, 1, 0))
    if 'y' in caps:
        b.quad(mat, lo, out=(0, -1, 0))


def log_x(b, mat, x0, x1, y, z, r, n=6, caps=True):
    """Tronco deitado ao longo de x, de x0 a x1, com o eixo em (y, z) e apótema r."""
    rc = r / math.cos(math.pi / n)
    step = 2 * math.pi / n
    pts = [(y + rc * math.cos((i + 0.5) * step), z + rc * math.sin((i + 0.5) * step)) for i in range(n)]
    side = 2 * r * math.tan(math.pi / n)
    for i in range(n):
        j = (i + 1) % n
        (ya, za), (yb, zb) = pts[i], pts[j]
        a = (i + 1.0) * step
        u0, u1 = i * side / T, (i + 1) * side / T
        b.quad(mat, [(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)],
               [(u0, x0 / T), (u0, x1 / T), (u1, x1 / T), (u1, x0 / T)], out=(0, math.cos(a), math.sin(a)))
    if caps:
        for x, s in ((x0, -1), (x1, 1)):
            b.quad(mat, [(x, ya, za) for ya, za in pts], [(ya / T, za / T) for ya, za in pts], out=(s, 0, 0))


# =================== ponte arqueada ===================
def arch_deck(b):
    """Tabuleiro de tábuas atravessadas (o veio corre em x) e as duas vigas-arco debaixo das bordas."""
    zs = [-SPAN + 2 * SPAN * i / SEGS for i in range(SEGS + 1)]
    s = [0.0]
    for za, zb in zip(zs, zs[1:]):
        s.append(s[-1] + math.hypot(zb - za, deck_y(zb) - deck_y(za)))
    for i, (za, zb) in enumerate(zip(zs, zs[1:])):
        ya, yb = deck_y(za), deck_y(zb)
        ua, ub = s[i] / T, s[i + 1] / T
        w = HALF_W
        # Tábuas: face de cima, face de baixo (entre as vigas) e os dois cantos
        b.quad(S.WOOD, [(-w, ya, za), (w, ya, za), (w, yb, zb), (-w, yb, zb)],
               [(ua, -w / T), (ua, w / T), (ub, w / T), (ub, -w / T)], out=(0, 1, 0))
        gi = GIRDER_X - GIRDER_W / 2
        b.quad(S.WOOD, [(-gi, ya - DECK_T, za), (gi, ya - DECK_T, za), (gi, yb - DECK_T, zb), (-gi, yb - DECK_T, zb)],
               [(ua + 0.37, -gi / T), (ua + 0.37, gi / T), (ub + 0.37, gi / T), (ub + 0.37, -gi / T)], out=(0, -1, 0))
        for sx in (1, -1):
            x = sx * w
            b.quad(S.WOOD, [(x, ya - DECK_T, za), (x, ya, za), (x, yb, zb), (x, yb - DECK_T, zb)],
                   [(ua, 0), (ua, DECK_T / T), (ub, DECK_T / T), (ub, 0)], out=(sx, 0, 0))
            # Viga-arco: lado de fora, lado de dentro e fundo (o topo fica sob as tábuas)
            ta, tb = ya - DECK_T, yb - DECK_T
            ba, bb = ta - GIRDER_H, tb - GIRDER_H
            xo, xi = sx * (GIRDER_X + GIRDER_W / 2), sx * (GIRDER_X - GIRDER_W / 2)
            h = GIRDER_H / T
            for x, out in ((xo, sx), (xi, -sx)):
                b.quad(S.DARK, [(x, ba, za), (x, ta, za), (x, tb, zb), (x, bb, zb)],
                       [(0, ua), (h, ua), (h, ub), (0, ub)], out=(out, 0, 0))
            g = GIRDER_W / T
            b.quad(S.DARK, [(xi, ba, za), (xo, ba, za), (xo, bb, zb), (xi, bb, zb)],
                   [(0.5, ua), (0.5 + g, ua), (0.5 + g, ub), (0.5, ub)], out=(0, -1, 0))


def giboshi(b, x, y, z):
    """Remate de bronze em cebola sobre o pilar da ponta: cinta, colo, bojo e bico."""
    c = NEWEL / 2 + 0.015
    b.box(S.BRONZE, (x - c, y - 0.1, z - c), (x + c, y + 0.012, z + c), faces='xXzZY')
    y += 0.012
    prism(b, S.BRONZE, (x, y, z), (x, y + 0.07, z), 0.045, 0.045)
    prism(b, S.BRONZE, (x, y + 0.07, z), (x, y + 0.15, z), 0.05, 0.1)
    prism(b, S.BRONZE, (x, y + 0.15, z), (x, y + 0.24, z), 0.1, 0.07)
    prism(b, S.BRONZE, (x, y + 0.24, z), (x, y + 0.36, z), 0.07, 0.0)


def arch_railings(b):
    """Guarda-corpos de laca: pilares das pontas com giboshi, pilaretes e duas travessas no arco."""
    for sx in (1, -1):
        x = sx * RAIL_X
        for z in POSTS_Z:
            if abs(z) > SPAN:   # pilar da ponta, em cima da soleira
                h = NEWEL / 2
                b.box(S.LACQUER, (x - h, SILL, z - h), (x + h, SILL + NEWEL_H, z + h), faces='xXzZ')
                giboshi(b, x, SILL + NEWEL_H, z)
            else:
                h = BALUSTER / 2
                y = deck_y(z)
                b.box(S.LACQUER, (x - h, y - 0.06, z - h), (x + h, y + BALUSTER_H, z + h), faces='xXzZY')
        for za, zb in zip(POSTS_Z, POSTS_Z[1:]):
            for up, w, h, bottom in ((RAIL_TOP, 0.09, 0.09, True), (RAIL_MID, 0.06, 0.08, False)):
                b.beam(S.LACQUER, (x, deck_y(za) + up, za), (x, deck_y(zb) + up, zb), w, h, ends=False, bottom=bottom)


def arch_bent(b, z):
    """Cavalete: dois pilares redondos um pouco abertos, travessão sob as vigas-arco e uma travessa."""
    cap_top = deck_y(abs(z) + 0.1) - DECK_T - GIRDER_H
    cap_h = 0.2
    for sx in (1, -1):
        prism(b, S.DARK, (sx * (BENT_X + 0.16), -DEPTH, z), (sx * BENT_X, cap_top - cap_h, z), 0.13, 0.11)
    b.box(S.DARK, (-1.28, cap_top - cap_h, z - 0.1), (1.28, cap_top, z + 0.1), along='x')
    y = -0.72
    b.box(S.DARK, (-1.22, y - 0.08, z - 0.05), (1.22, y + 0.08, z + 0.05), along='x')


def build_arched():
    b = Building('bridge-arched')
    arch_deck(b)
    arch_railings(b)
    for z in (-BENT_Z, BENT_Z):
        arch_bent(b, z)

    # Soleiras de pedra lavrada, assentadas na margem (descem um pouco, para fechar o barranco)
    for sz in (1, -1):
        z0, z1 = sorted((sz * SPAN, sz * (SPAN + SILL_L)))
        b.box(S.GRANITE, (-1.3, -0.55, z0), (1.3, SILL, z1), along='x', faces='xXzZY')

    # Colisão do piso: rampinha sobre cada soleira + seis rampas (cordas do arco), cada uma começando
    # exatamente onde a outra acaba
    zs = [-SPAN + 2 * SPAN * i / COL_SEGS for i in range(COL_SEGS + 1)]
    for za, zb in zip(zs, zs[1:]):
        ya, yb = deck_y(za), deck_y(zb)
        if ya < yb:
            b.col_ramp((0, yb, zb), '-z', 2 * HALF_W, zb - za, bottom_y=ya)
        else:
            b.col_ramp((0, ya, za), '+z', 2 * HALF_W, zb - za, bottom_y=yb)
    for sz, d in ((1, '+z'), (-1, '-z')):
        b.col_ramp((0, SILL, sz * SPAN), d, 2.6, SILL_L, bottom_y=0.0)

    # Colisão dos guarda-corpos: três caixas finas por lado, até 0,85 m acima do meio de cada trecho
    cuts = [-NEWEL_Z - NEWEL / 2, -SPAN / 3, SPAN / 3, NEWEL_Z + NEWEL / 2]
    for sx in (1, -1):
        for za, zb in zip(cuts, cuts[1:]):
            lo = min(deck_y(za), deck_y(zb))
            top = deck_y((za + zb) / 2) + RAIL_COL_H
            b.col_box((sx * RAIL_X - 0.06, lo - 0.05 if lo > 0.1 else 0.0, za), (sx * RAIL_X + 0.06, top, zb))
    return b


# =================== pinguela ===================
def flat_bent(b, z):
    """Cavalete de troncos: dois troncos em pé por fora do tabuleiro, um deitado sob ele e uma travessa."""
    under = F_Y - F_T - 0.1            # topo das longarinas = fundo das tábuas; o tronco deitado fica sob elas
    for sx in (1, -1):
        top = F_Y + (ROPE_Y + 0.1 if sx > 0 else 0.16)   # os do lado +x seguram a corda
        prism(b, S.DARK, (sx * (F_POST_X + 0.12), -DEPTH, z), (sx * F_POST_X, top, z), 0.1, 0.08, caps='Y')
    log_x(b, S.DARK, -F_POST_X - 0.22, F_POST_X + 0.22, under - 0.09, z + 0.17, 0.09)
    b.beam(S.DARK, (-F_POST_X - 0.08, -1.15, z - 0.13), (F_POST_X + 0.05, -0.45, z - 0.13), 0.06, 0.12)


def build_flat():
    b = Building('bridge-flat')
    top, bot = F_Y, F_Y - F_T
    # Três fiadas de tábuas ao comprido, cada uma emendada num ponto diferente e com as pontas
    # desencontradas (o topo é um plano só: a colisão é uma caixa)
    rows = [(-F_W, -0.27, -0.14, 0.9, 0.0), (-0.25, 0.23, 0.0, -1.2, 0.1), (0.25, F_W, -0.08, 0.4, -0.12)]
    for x0, x1, end_a, joint, end_b in rows:
        za, zb = -F_HALF + end_a, F_HALF + end_b
        b.box(S.WOOD, (x0, bot, za), (x1, top, joint - 0.012), along='z')
        b.box(S.WOOD, (x0, bot, joint + 0.012), (x1, top, zb), along='z')
    # Duas longarinas sob as tábuas, de cavalete a cavalete e um pouco além
    for sx in (1, -1):
        b.box(S.DARK, (sx * 0.5 - 0.06, bot - 0.1, -F_HALF + 0.25), (sx * 0.5 + 0.06, bot, F_HALF - 0.25),
              along='z', faces='xXyzZ')
    for z in (-F_BENT_Z, F_BENT_Z):
        flat_bent(b, z)

    # Tábua-rampa em cada ponta: duas tábuas largas, uma mais comprida que a outra
    for sz in (1, -1):
        for x0, x1, extra in ((-0.7, -0.02, 0.0), (0.02, 0.66, 0.07)):
            a = (((x0 + x1) / 2), top - 0.022, sz * (F_HALF - 0.1))
            c = (((x0 + x1) / 2), -0.01, sz * (F_HALF + F_RAMP + extra))
            b.beam(S.WOOD, a, c, x1 - x0, 0.05)

    # Corda-corrimão baixa do lado +x: dos troncos dos cavaletes a duas estacas nas pontas
    x = F_POST_X
    stakes = [-F_HALF + 0.12, F_HALF - 0.12]
    for z in stakes:
        prism(b, S.DARK, (x, 0.0, z), (x - 0.03, F_Y + 0.5, z), 0.06, 0.05, n=5, caps='Y')
    knots = [(stakes[0], F_Y + 0.42), (-F_BENT_Z, F_Y + ROPE_Y), (F_BENT_Z, F_Y + ROPE_Y), (stakes[1], F_Y + 0.42)]
    for (za, ya), (zb, yb) in zip(knots, knots[1:]):
        zm, ym = (za + zb) / 2, (ya + yb) / 2 - 0.035 * (zb - za)   # a corda faz barriga
        for p, q in (((za, ya), (zm, ym)), ((zm, ym), (zb, yb))):
            b.beam(S.THATCH, (x - 0.03, p[1], p[0]), (x - 0.03, q[1], q[0]), 0.035, 0.035, ends=False)

    # Colisão: o tabuleiro e uma rampa em cada ponta
    b.col_box((-F_W, 0.0, -F_HALF), (F_W, F_Y, F_HALF))
    for sz, d in ((1, '+z'), (-1, '-z')):
        b.col_ramp((0, F_Y, sz * F_HALF), d, 2 * F_W, F_RAMP, bottom_y=0.0)
    return b


if __name__ == '__main__':
    pieces = [build_arched(), build_flat()]
    finish(pieces, name='bridge', budget=max(BUDGET.values()), gap=1.5, sunk=('bridge-arched', 'bridge-flat'))
    for piece in pieces:   # cada peça tem o seu orçamento (finish só confere o maior)
        if piece.triangles > BUDGET[piece.name]:
            print(f'BRIDGE AVISO peca={piece.name} passou do orcamento: {piece.triangles} > {BUDGET[piece.name]} triangulos')

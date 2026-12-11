"""
Cerca modular de bambu: módulo reto, mourão de ponta/canto e módulo com porteira. São três peças no
mesmo .glb, cada uma com a própria origem; o jogo monta as cercas repetindo as peças.

Encaixe: a cerca corre no eixo x, centrada em z = 0. O módulo e a porteira vão de x = -1,82 a +1,82
(2 vãos); as pontas são retas e abertas, com meio mourão em cada uma (dois módulos encostados formam
um mourão inteiro). O mourão de ponta/canto fica na origem e os módulos entram nele por qualquer lado
(é ele que fecha a ponta de uma cerca e faz os cantos). As texturas dão uma volta por vão a partir
da ponta do módulo, então a repetição não deixa emenda.

Jogo: a colisão é uma placa fina da altura da cerca (1,20 m). A Nagi não atravessa, mas pula por
cima (pulo de 1,40 m). Na porteira, o vão entre os pilares (1,48 m) fica livre, sem travessa em cima;
as folhas baixas ficam abertas para trás (-z), cada uma atrás do seu pilar.

Rodar:  blender -b -P tools/blender/build-fence.py   (ou: npm run assets:build -- fence)
Gera:   assets-src/fence.blend, frontend/public/assets/models/fence.glb, docs/previews/fence.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
HALF = K                  # meio comprimento do módulo (2 vãos)

# ---------- seção da cerca (igual no módulo e na porteira) ----------
STALKS = 16               # varas por vão: a textura de bambu (16 varas) dá uma volta por vão
STALK = K / STALKS        # 11,4 cm por vara
LEVELS = (1.2, 1.15, 1.1, 1.04)   # alturas em que as varas são cortadas
# Recorte da borda de cima ao longo do módulo: (quantas varas seguidas, nível). 32 varas = 2 vãos
RUNS = [(2, 0), (1, 2), (3, 1), (1, 3), (2, 0), (2, 2), (1, 1), (3, 0), (1, 3),
        (1, 1), (3, 0), (2, 2), (1, 0), (2, 3), (3, 1), (1, 0), (2, 2), (1, 1)]
PANEL_HALF = 0.014        # meia espessura do pano de varas (duas faces, uma para cada lado)
POST = 0.12               # lado do mourão do módulo
POST_H = 1.28
RAILS = (0.3, 0.92)       # altura do eixo das duas travessas
RAIL_H, RAIL_HALF = 0.07, 0.04
COL_HALF = 0.08           # meia espessura da placa de colisão
COL_TOP = LEVELS[0]       # a colisão acompanha a vara mais alta

# ---------- mourão de ponta/canto ----------
END_POST = 0.2
END_POST_H = 1.42

# ---------- porteira ----------
GATE_POST_X = 0.82        # eixo dos pilares da porteira
GATE_POST = 0.16
GATE_POST_H = 1.68
LEAF_W = 0.72             # comprimento de cada folha (aberta para -z)
LEAF_Y = (0.1, 1.05)      # de onde a onde vai a folha
LEAF_COL_HALF = 0.04

BUDGET = {'fence': 250, 'fence-post': 60, 'fence-gate': 300}


def u_of(x):
    """Coordenada de textura ao longo da cerca: uma volta por vão, inteira nas pontas do módulo."""
    return (x + HALF) / K


def bamboo_panel(b, x0, x1):
    """Pano de varas de x0 a x1, com a borda de cima recortada vara a vara, visto dos dois lados."""
    i = 0
    for count, level in RUNS:
        xa, xb = -HALF + i * STALK, -HALF + (i + count) * STALK
        i += count
        xa, xb = max(xa, x0), min(xb, x1)
        if xb - xa < 1e-4:
            continue
        top = LEVELS[level]
        uvs = [(u_of(xa), 0), (u_of(xb), 0), (u_of(xb), top / T), (u_of(xa), top / T)]
        for s in (1, -1):
            z = s * PANEL_HALF
            b.quad(S.BAMBOO, [(xa, 0, z), (xb, 0, z), (xb, top, z), (xa, top, z)], uvs, out=(0, 0, s))


def rail(b, x0, x1, y, under=True):
    """Travessa de madeira ao longo de x, dos dois lados do pano. O veio segue o comprimento."""
    va, vb = u_of(x0), u_of(x1)
    ya, yb, h = y - RAIL_H / 2, y + RAIL_H / 2, RAIL_HALF
    strips = [((ya, h), (yb, h), (0, 0, 1)), ((ya, -h), (yb, -h), (0, 0, -1)), ((yb, -h), (yb, h), (0, 1, 0))]
    if under:
        strips.append(((ya, -h), (ya, h), (0, -1, 0)))
    for n, ((y0, z0), (y1, z1), out) in enumerate(strips):
        u = 0.13 * n + y  # cada face (e cada travessa) pega uma faixa diferente da textura
        w = max(abs(y1 - y0), abs(z1 - z0)) / T
        b.quad(S.DARK, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)],
               [(u, va), (u, vb), (u + w, vb), (u + w, va)], out=out)


def half_post(b, x_end, inward):
    """
    Meio mourão na ponta do módulo (`inward` = +1 se o módulo fica para +x). A face da ponta fica
    aberta e a textura é medida a partir da ponta: com o módulo vizinho, vira um mourão inteiro.
    """
    h = POST / 2
    xa, xb = x_end, x_end + inward * h
    ua, ub = 0.0, inward * h / T
    for s in (1, -1):
        b.quad(S.DARK, [(xa, 0, s * h), (xb, 0, s * h), (xb, POST_H, s * h), (xa, POST_H, s * h)],
               [(ua, 0), (ub, 0), (ub, POST_H / T), (ua, POST_H / T)], out=(0, 0, s))
    b.quad(S.DARK, [(xb, 0, -h), (xb, 0, h), (xb, POST_H, h), (xb, POST_H, -h)],
           [(0.3, 0), (0.3 + POST / T, 0), (0.3 + POST / T, POST_H / T), (0.3, POST_H / T)], out=(inward, 0, 0))
    b.quad(S.DARK, [(xa, POST_H, -h), (xb, POST_H, -h), (xb, POST_H, h), (xa, POST_H, h)],
           [(ua, 0.6), (ub, 0.6), (ub, 0.6 + POST / T), (ua, 0.6 + POST / T)], out=(0, 1, 0))


def capped_post(b, x, size, height):
    """Mourão grosso com capa de bronze em bico (o de ponta/canto e os pilares da porteira)."""
    h = size / 2
    b.box(S.DARK, (x - h, 0, -h), (x + h, height, h), faces='xXzZ')
    c = h + 0.018                      # a capa veste o topo do mourão
    skirt, peak = height - 0.05, height + 0.01 + size * 0.4
    b.box(S.BRONZE, (x - c, skirt, -c), (x + c, height + 0.01, c), faces='xXzZ')
    corners = [(x - c, -c), (x + c, -c), (x + c, c), (x - c, c)]
    for (ax, az), (bx, bz) in zip(corners, corners[1:] + corners[:1]):
        b.quad(S.BRONZE, [(ax, height + 0.01, az), (bx, height + 0.01, bz), (x, peak, 0)],
               out=((ax + bx) / 2 - x, 0.5, (az + bz) / 2))
    return peak


def leaf(b, sign):
    """Folha baixa da porteira, aberta para trás: varas de bambu num quadro de madeira com escora."""
    x = sign * (GATE_POST_X - GATE_POST / 4)   # atrás do pilar, na metade de dentro
    z0, z1 = -GATE_POST / 2, -GATE_POST / 2 - LEAF_W
    y0, y1 = LEAF_Y
    uvs = [(0, y0 / T), (LEAF_W / K, y0 / T), (LEAF_W / K, y1 / T), (0, y1 / T)]
    for s in (1, -1):
        xf = x + s * PANEL_HALF
        b.quad(S.BAMBOO, [(xf, y0 + 0.03, z0), (xf, y0 + 0.03, z1), (xf, y1 - 0.03, z1), (xf, y1 - 0.03, z0)],
               uvs, out=(s, 0, 0))
    r = 0.03
    for y in (y0 + 0.1, y1 - 0.1):  # travessas do quadro
        b.box(S.DARK, (x - r, y - 0.035, z1), (x + r, y + 0.035, z0), along='z', faces='xXyY')
    b.box(S.DARK, (x - r, y0, z1 - 0.05), (x + r, y1, z1), faces='xXzZY')   # montante da ponta solta
    b.beam(S.DARK, (x, y0 + 0.16, z0 - 0.03), (x, y1 - 0.16, z1 + 0.02), 0.05, 0.05, ends=False)  # escora


def build_fence():
    b = Building('fence')
    bamboo_panel(b, -HALF, HALF)
    rail(b, -HALF, HALF, RAILS[0], under=False)
    rail(b, -HALF, HALF, RAILS[1])
    h = POST / 2
    b.box(S.DARK, (-h, 0, -h), (h, POST_H, h), faces='xXzZY')
    half_post(b, -HALF, 1)
    half_post(b, HALF, -1)
    b.col_box((-HALF, 0, -COL_HALF), (HALF, COL_TOP, COL_HALF))
    return b


def build_post():
    b = Building('fence-post')
    capped_post(b, 0.0, END_POST, END_POST_H)
    h = END_POST / 2
    b.col_box((-h, 0, -h), (h, END_POST_H, h))
    return b


def build_gate():
    b = Building('fence-gate')
    g = GATE_POST / 2
    for sign in (1, -1):
        # Trecho de cerca da ponta do módulo até o pilar da porteira
        x0, x1 = sorted((sign * (GATE_POST_X + g), sign * HALF))
        bamboo_panel(b, x0, x1)
        rail(b, x0, x1, RAILS[0], under=False)
        rail(b, x0, x1, RAILS[1])
        half_post(b, sign * HALF, -sign)
        capped_post(b, sign * GATE_POST_X, GATE_POST, GATE_POST_H)
        leaf(b, sign)

        # Colisão: o trecho de cerca, o pilar e a folha aberta; o vão entre os pilares fica livre
        b.col_box((x0, 0, -COL_HALF), (x1, COL_TOP, COL_HALF))
        xa, xb = sorted((sign * (GATE_POST_X - g), sign * (GATE_POST_X + g)))
        b.col_box((xa, 0, -g), (xb, GATE_POST_H, g))
        xl = sign * (GATE_POST_X - GATE_POST / 4)
        b.col_box((xl - LEAF_COL_HALF, 0, -g - LEAF_W - 0.05), (xl + LEAF_COL_HALF, LEAF_Y[1], -g))
    return b


if __name__ == '__main__':
    pieces = [build_fence(), build_post(), build_gate()]
    finish(pieces, name='fence', budget=max(BUDGET.values()), gap=0.8)
    for piece in pieces:  # cada peça tem o seu orçamento (finish só confere o maior)
        if piece.triangles > BUDGET[piece.name]:
            print(f'FENCE AVISO peca={piece.name} passou do orcamento: {piece.triangles} > {BUDGET[piece.name]} triangulos')

"""
Salão de treino (dojo): onde os guerreiros da vila treinam. Largo, baixo e sóbrio: estrutura de
madeira escura, reboco branco, um telhado grande de telha em irimoya com a cumeeira bem marcada e,
na frente, uma varanda de um vão de fundo debaixo do próprio telhado, com escada central de pedra.

São três peças no mesmo .glb, cada uma com a própria origem:
  dojo           o salão (planta de 6 x 4 vãos: 3 de corpo fechado + 1 de varanda na frente)
  training-post  poste de treino (makiwara) fincado no chão, com corda de palha e pedras na base
  weapon-rack    cavalete com bastões e espadas de madeira

Jogo: a Nagi não entra no salão. Sobe a escada andando, anda pela varanda inteira (as duas pontas
são fechadas por um pano de parede; no canto direito fica o tambor) e, do chão, pendura na aba do
beiral (2,90 m) por qualquer lado e sobe até a cumeeira; pelas laterais ela para no pé da empena e
contorna pela água da frente ou dos fundos. O poste e o cavalete seguram quem anda; pulando contra
eles ela passa por cima, como na cerca (nenhum dos dois é borda de pendurar).

Rodar:  blender -b -P tools/blender/build-dojo.py   (ou: npm run assets:build -- dojo)
Gera:   assets-src/dojo.blend, frontend/public/assets/models/dojo.glb, docs/previews/dojo.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M

# ---------- salão ----------
NX = 6                             # vãos de frente
X1 = NX * K / 2                    # meia largura
ZB, ZW, ZF = -2 * K, K, 2 * K      # fundos, fachada (recuada um vão) e linha dos pilares da varanda
FLOOR = 0.5                        # piso e varanda
PLATE = 2.95                       # topo das paredes (a aba de colisão do beiral fica a ~2,9 m do chão)
RAIL = FLOOR + 2.0                 # travessa acima dos shoji
SKIRT = FLOOR + 0.85               # topo do rodapé de tábuas
DECK_Z = ZF + 0.3                  # borda da frente da varanda
OVER = 1.0                         # beiral além da linha dos pilares
HIP = 0.5                          # irimoya: quatro águas até a metade da subida
PITCH = math.radians(29)
STAIR = 3.3                        # largura da escada (cabe entre os dois pilares do meio)
VPOST = 0.18                       # lado dos pilares da varanda

BUDGET = {'dojo': 1800, 'training-post': 150, 'weapon-rack': 250}


def closed_bay(b, a, c, window=False):
    """Vão fechado: rodapé de tábuas, reboco branco e, se pedido, janela de treliça alta."""
    b.wall(a, c, FLOOR, SKIRT, S.WOOD)
    b.wall(a, c, SKIRT, PLATE, S.PLASTER)
    if window:
        b.panel(a, c, RAIL - 0.78, RAIL - 0.07, 'lattice', panels=2)


def shoji_bay(b, a, c):
    """Vão com duas folhas de shoji até a travessa e reboco em cima."""
    b.wall(a, c, FLOOR, RAIL, 'shoji', panels=2)
    b.wall(a, c, RAIL, PLATE, S.PLASTER)


def glyphs(b, pts, n, vertical=False, lift=0.012):
    """
    Manchas escuras que sugerem letras pintadas numa placa. `pts` = os quatro cantos da face da
    placa (baixo-esq., baixo-dir., cima-dir., cima-esq.); `n` letras em fila (ou em coluna).
    """
    from mathutils import Vector
    p0, p1, p2, p3 = (Vector(p) for p in pts)
    normal = (p1 - p0).cross(p3 - p0).normalized() * lift

    def at(u, v):
        return p0.lerp(p1, u).lerp(p3.lerp(p2, u), v) + normal

    for i in range(n):
        a, c = (i + 0.2) / n, (i + 0.8) / n
        if vertical:
            quad = [at(0.22, 1 - c), at(0.78, 1 - c), at(0.78, 1 - a), at(0.22, 1 - a)]
        else:
            quad = [at(a, 0.2), at(c, 0.2), at(c, 0.8), at(a, 0.8)]
        b.quad(S.DARK, quad, out=normal)


def onigawara(b, x, sx, ridge, thick=0.14):
    """Remate da ponta da cumeeira: placa de telha em pé, de ombros largos e topo em bico."""
    xa, xb = x, x + sx * thick
    outline = [(-0.36, ridge - 0.52), (0.36, ridge - 0.52), (0.33, ridge + 0.02), (0.1, ridge + 0.24),
               (-0.1, ridge + 0.24), (-0.33, ridge + 0.02)]            # (z, y), em volta
    for xf, out in ((xb, sx), (xa, -sx)):
        pts = [(xf, y, z) for z, y in outline]
        b.quad(S.KAWARA, [pts[0], pts[1], pts[2], pts[5]], out=(out, 0, 0))
        b.quad(S.KAWARA, [pts[5], pts[2], pts[3], pts[4]], out=(out, 0, 0))
    for (z0, y0), (z1, y1) in zip(outline[1:], outline[2:] + outline[:1]):   # borda (menos a de baixo)
        b.quad(S.KAWARA, [(xa, y0, z0), (xb, y0, z0), (xb, y1, z1), (xa, y1, z1)], out=(0, y0 + y1 - 2 * ridge + 0.6, z0 + z1))


def lying_drum(b, cx, cy, z0, z1, r, n=8):
    """Tambor deitado (eixo em z): corpo de madeira escura e as duas peles claras."""
    ring = [(cx + r * math.sin(2 * math.pi * (i + 0.5) / n), cy + r * math.cos(2 * math.pi * (i + 0.5) / n)) for i in range(n)]
    side = 2 * r * math.sin(math.pi / n)
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        b.quad(S.DARK, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)],
               uvs=[(i * side / T, z0 / T), ((i + 1) * side / T, z0 / T), ((i + 1) * side / T, z1 / T), (i * side / T, z1 / T)],
               out=((ax + bx) / 2 - cx, (ay + by) / 2 - cy, 0))
    for z, out in ((z1, 1), (z0, -1)):
        pts = [(x, y, z) for x, y in ring]
        for i in range(n // 2 - 1):
            b.quad(S.PLASTER, [pts[i], pts[i + 1], pts[n - 2 - i], pts[n - 1 - i]], out=(0, 0, out))


def build_dojo():
    b = Building('dojo', center=(0.0, (ZB + ZW) / 2))
    body = (-X1, ZB, X1, ZW)

    # Soco de pedra sob o corpo (a varanda fica sobre pilaretes, com o vão de baixo aberto)
    b.box(S.STONE, (-X1 - 0.12, 0, ZB - 0.12), (X1 + 0.12, FLOOR - 0.02, ZW), faces='xXzZY')

    # Corpo: estrutura escura, pilares a cada vão
    bays = b.frame(body, FLOOR, PLATE, NX, 3, rail=RAIL - FLOOR, col=False)
    front = bays['front']
    closed_bay(b, *front[0])
    for a, c in front[1:5]:
        shoji_bay(b, a, c)
    closed_bay(b, *front[5])
    for side in ('left', 'right'):
        for a, c in bays[side]:
            closed_bay(b, a, c, window=True)
    for a, c in bays['back']:
        closed_bay(b, a, c)
    b.col_box((-X1, 0, ZB), (X1, PLATE, ZW))

    # Varanda: piso de tábuas, saia escura na borda e pilaretes de pedra sob os pilares
    dx = X1 + 0.12
    b.deck((-dx, ZW, dx, DECK_Z), y=FLOOR, thickness=0.1, along='x', supports=False)
    b.box(S.DARK, (-dx + 0.02, FLOOR - 0.28, DECK_Z - 0.1), (dx - 0.02, FLOOR - 0.1, DECK_Z - 0.02), along='x', faces='Zy')
    for sx in (1, -1):
        xa, xb = sorted((sx * (dx - 0.1), sx * (dx - 0.02)))
        b.box(S.DARK, (xa, FLOOR - 0.28, ZW), (xb, FLOOR - 0.1, DECK_Z - 0.02), along='z', faces='xX'[sx > 0] + 'y')
    posts_x = [-X1, -2 * K, -K, K, 2 * K, X1]      # o vão do meio (2 ken) fica livre para a entrada
    for x in posts_x:
        b.box(S.GRANITE, (x - 0.17, 0, ZF - 0.17), (x + 0.17, FLOOR - 0.1, ZF + 0.17), faces='xXzZ')

    # Pilares da varanda, viga da frente e tirantes até a fachada; forro de tábuas por baixo do telhado
    for x in posts_x:
        b.post(x, ZF, FLOOR, PLATE, size=VPOST, col=abs(x) < X1 - 0.1)
    b.box(S.DARK, (-X1, PLATE - 0.24, ZF - 0.07), (X1, PLATE, ZF + 0.07), along='x', faces='zZy')
    for x in posts_x[1:-1]:
        b.box(S.DARK, (x - 0.07, PLATE - 0.2, ZW + 0.07), (x + 0.07, PLATE - 0.03, ZF - 0.07), along='z', faces='xXy')
    cy = PLATE - 0.03
    b.quad(S.WOOD, [(-X1, cy, ZW), (X1, cy, ZW), (X1, cy, ZF), (-X1, cy, ZF)], out=(0, -1, 0))

    # Pontas da varanda fechadas por um pano de parede (visto dos dois lados), que segura a Nagi
    for sx in (1, -1):
        x = sx * X1
        a, c = (x, ZW), (x, ZF)
        b.wall(a, c, FLOOR, SKIRT, S.WOOD)
        b.wall(a, c, SKIRT, PLATE, S.PLASTER)
        keep = b.center
        b.center = (sx * 40.0, 0.0)             # "fora" passa a ser o lado da varanda
        ai, ci = (x, ZW + 0.08), (x, ZF)
        b.wall(ai, ci, FLOOR, SKIRT, S.WOOD, offset=0.08)
        b.wall(ai, ci, SKIRT, PLATE - 0.03, S.PLASTER, offset=0.08)
        b.center = keep
        xa, xb = x - 0.07, x + 0.07
        b.box(S.DARK, (xa, PLATE - 0.19, ZW + 0.08), (xb, PLATE, ZF - 0.09), along='z', faces='xXy')
        b.box(S.DARK, (xa, FLOOR, ZW + 0.08), (xb, FLOOR + 0.14, ZF - 0.09), along='z', faces='xXY')
        b.col_box((x - sx * 0.2, FLOOR, ZW), (x + sx * 0.09, PLATE, ZF + 0.09))

    # Escada central de pedra (a colisão é uma rampa)
    b.steps((0, FLOOR, DECK_Z), '+z', STAIR, rise=0.17, run=0.34, mat=S.GRANITE)

    # Telhado de telha em irimoya sobre o corpo e a varanda, com a cumeeira ao longo de x
    roof = b.roof((-X1, ZB, X1, ZF), PLATE, S.ROOF_TILED, hip=HIP, axis='x', gable_mat=S.PLASTER,
                  overhang=OVER, pitch=PITCH, sag=0.38, lift=0.3, corner_span=2.0, ridge=(0.44, 0.36))
    ridge = roof['ridge_y']
    half = roof['half'][0] - (roof['half'][1]) * HIP      # meia cumeeira
    # Fiada de cima da cumeeira e os remates das pontas (onigawara)
    b.box(S.KAWARA, (-half - 0.04, ridge, -0.11), (half + 0.04, ridge + 0.1, 0.11), along='x', faces='xXzZY')
    for sx in (1, -1):
        onigawara(b, sx * (half + 0.12), sx, ridge)
        # Empena: respiro de treliça e tábua pendente
        gx = sx * (half - 0.4)
        b.panel((gx, -0.7), (gx, 0.7), ridge - 1.72, ridge - 1.14, 'lattice', panels=2)
        ga, gb = sorted((sx * (half - 0.03), sx * (half + 0.06)))
        b.box(S.DARK, (ga, ridge - 1.0, -0.14), (gb, ridge - 0.45, 0.14), faces='xXzZy')

    # Placa de madeira sobre a entrada, pendurada na viga da frente e inclinada para quem chega
    w, y0, y1, z0, z1 = 0.85, 2.32, 2.76, ZF + 0.085, ZF + 0.2
    face = [(-w, y0, z0), (w, y0, z0), (w, y1, z1), (-w, y1, z1)]
    b.quad(S.DARK, face, out=(0, 0, 1))
    b.quad(S.DARK, [(-w, y1, ZF + 0.07), (w, y1, ZF + 0.07), (w, y1, z1), (-w, y1, z1)], out=(0, 1, 0))
    for sx in (1, -1):
        b.quad(S.DARK, [(sx * w, y0, z0), (sx * w, y1, z1), (sx * w, y1, ZF + 0.07)], out=(sx, 0, 0))
    m, dz = 0.06, 0.012
    k = (z1 - z0) / (y1 - y0)
    inner = [(-w + m, y0 + m, z0 + k * m + dz), (w - m, y0 + m, z0 + k * m + dz),
             (w - m, y1 - m, z1 - k * m + dz), (-w + m, y1 - m, z1 - k * m + dz)]
    b.quad(S.WOOD, inner, uvs=[(0, 0), (0, (2 * w - 2 * m) / T), (0.16, (2 * w - 2 * m) / T), (0.16, 0)], out=(0, 0, 1))
    glyphs(b, inner, 3)

    # Tabuleta em pé no pilar à esquerda da entrada
    kx, ka, kb, kz = -K, 1.2, 2.25, ZF + VPOST / 2
    b.box(S.WOOD, (kx - 0.13, ka, kz), (kx + 0.13, kb, kz + 0.035), faces='xXyYZ')
    glyphs(b, [(kx - 0.13, ka, kz + 0.035), (kx + 0.13, ka, kz + 0.035), (kx + 0.13, kb, kz + 0.035), (kx - 0.13, kb, kz + 0.035)],
           4, vertical=True, lift=0.008)

    # Na parede da ponta direita: quadro com as plaquinhas de nome dos alunos
    nx = 2.5 * K - 0.2
    b.box(S.DARK, (nx - 0.62, 1.62, ZW + 0.01), (nx + 0.62, 2.28, ZW + 0.05), along='x', faces='xXyYZ')
    for ya in (1.68, 1.98):
        b.quad(S.WOOD, [(nx - 0.55, ya, ZW + 0.06), (nx + 0.55, ya, ZW + 0.06), (nx + 0.55, ya + 0.24, ZW + 0.06), (nx - 0.55, ya + 0.24, ZW + 0.06)],
               out=(0, 0, 1))
    # Na parede da ponta esquerda: espadas de madeira deitadas em dois suportes
    wx = -2.5 * K
    for sx in (1, -1):
        b.box(S.DARK, (wx + sx * 0.38 - 0.03, 1.48, ZW + 0.01), (wx + sx * 0.38 + 0.03, 2.1, ZW + 0.09), faces='xXyYZ')
    for i, ya in enumerate((1.58, 1.78, 1.98)):
        off = (-0.04, 0.05, 0.0)[i]
        b.box(S.WOOD, (wx - 0.56 + off, ya, ZW + 0.09), (wx + 0.52 + off, ya + 0.045, ZW + 0.12), along='x', faces='xXyYZ')
    # Tambor de chamada num berço, encostado no canto direito da varanda (não fecha passagem)
    tx, tz0, tz1, tr = X1 - 0.56, ZW + 0.3, ZW + 1.0, 0.36
    ty = FLOOR + 0.3 + tr
    lying_drum(b, tx, ty, tz0, tz1, tr)
    for z in (tz0 + 0.14, tz1 - 0.14):
        b.box(S.DARK, (tx - 0.4, FLOOR, z - 0.04), (tx + 0.4, ty - tr * 0.62, z + 0.04), along='x', faces='xXzZY')
    b.col_box((tx - 0.4, FLOOR, tz0), (tx + 0.4, ty + tr, tz1))
    return b


# ---------- poste de treino ----------
def prism(b, mat, cx, cz, r, y0, y1, n=8, top=True, bottom=True):
    """Prisma de n lados (n par) em pé: rolo de corda."""
    ring = [(cx + r * math.sin(2 * math.pi * (i + 0.5) / n), cz + r * math.cos(2 * math.pi * (i + 0.5) / n)) for i in range(n)]
    side = 2 * r * math.sin(math.pi / n)
    for i in range(n):
        (ax, az), (bx, bz) = ring[i], ring[(i + 1) % n]
        u0, u1 = i * side / T, (i + 1) * side / T
        b.quad(mat, [(ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az)],
               uvs=[(u0, y0 / T), (u1, y0 / T), (u1, y1 / T), (u0, y1 / T)], out=((ax + bx) / 2 - cx, 0, (az + bz) / 2 - cz))
    for on, y, out in ((top, y1, 1), (bottom, y0, -1)):
        if on:  # tampa em tiras de quatro pontos
            pts = [(x, y, z) for x, z in ring]
            for i in range(n // 2 - 1):
                b.quad(mat, [pts[i], pts[i + 1], pts[n - 2 - i], pts[n - 1 - i]], out=(0, out, 0))


def stone(b, cx, cz, rx, rz, h, rot, mat=S.GRANITE, top=0.6, lean=(0.0, 0.0)):
    """Pedra solta: tronco de pirâmide baixo, girado `rot` graus."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def at(u, v, k, y):
        x, z = u * rx * k + lean[0] * (k < 1), v * rz * k + lean[1] * (k < 1)
        return (cx + x * c - z * s, y, cz + x * s + z * c)

    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for (u0, v0), (u1, v1) in zip(corners, corners[1:] + corners[:1]):
        mid = at((u0 + u1) / 2, (v0 + v1) / 2, 1, 0)
        b.quad(mat, [at(u0, v0, 1, 0), at(u1, v1, 1, 0), at(u1, v1, top, h), at(u0, v0, top, h)],
               out=(mid[0] - cx, 0.4, mid[2] - cz))
    b.quad(mat, [at(u, v, top, h) for u, v in corners], out=(0, 1, 0))


def build_post():
    b = Building('training-post')
    h = 0.065
    b.box(S.DARK, (-h, 0, -h), (h, 1.7, h), faces='xXzZY')
    # Corda de palha enrolada na parte de cima, com um remate mais grosso nas duas pontas do rolo
    prism(b, S.THATCH, 0, 0, 0.105, 1.14, 1.6, bottom=True)
    prism(b, S.THATCH, 0, 0, 0.125, 1.08, 1.14, top=True, bottom=True)
    b.box(S.THATCH, (0.09, 0.86, -0.02), (0.125, 1.1, 0.02), faces='xXzZy')   # ponta solta da corda
    # Pedras calçando o pé do poste
    for cx, cz, rx, rz, hh, rot in ((0.2, 0.06, 0.15, 0.12, 0.2, 15), (-0.17, 0.14, 0.13, 0.11, 0.16, -30),
                                    (-0.1, -0.2, 0.16, 0.12, 0.22, 70), (0.14, -0.19, 0.11, 0.1, 0.14, 40),
                                    (0.02, 0.26, 0.1, 0.09, 0.12, 5)):
        stone(b, cx, cz, rx, rz, hh, rot)
    # Colisão: só o poste (as pedras ficam dentro do raio da Nagi), cortada em 1,55 m: com 1,7 m o topo
    # virava borda de pendurar e ela ficava agarrada no poste
    b.col_box((-0.13, 0, -0.13), (0.13, 1.55, 0.13))
    return b


# ---------- cavalete de armas ----------
HOOKS = (0.56, 0.84, 1.1)         # altura dos três pares de ganchos do cavalete


def build_rack():
    b = Building('weapon-rack')
    ux, top = 0.8, 1.3
    for sx in (1, -1):
        x = sx * ux
        b.box(S.DARK, (x - 0.04, 0.08, -0.04), (x + 0.04, top, 0.04), faces='xXzZY')           # montante
        b.box(S.DARK, (x - 0.05, 0, -0.3), (x + 0.05, 0.09, 0.3), along='z', faces='xXzZY')     # pé
        for sz in (1, -1):                                                                     # escoras
            b.beam(S.DARK, (x, 0.07, sz * 0.25), (x, 0.42, sz * 0.03), 0.05, 0.05, ends=False, bottom=False)
        for y in HOOKS:                                                                        # ganchos da frente, inclinados
            b.beam(S.DARK, (x, y, 0.03), (x, y + 0.06, 0.19), 0.045, 0.045, bottom=False)
    for y in (0.24, 1.24):                                                                     # travessas
        b.box(S.DARK, (-ux, y - 0.035, -0.03), (ux, y + 0.035, 0.03), along='x', faces='zZyY')
    # Deitados nos ganchos: um bastão comprido e duas espadas de madeira
    rest = 0.046                                                                               # onde a arma assenta no gancho
    b.box(S.WOOD, (-0.9, HOOKS[2] + rest, 0.05), (0.9, HOOKS[2] + rest + 0.04, 0.09), along='x', faces='xXyYzZ')
    for y, x0, x1 in ((HOOKS[1] + rest, -0.87, 0.2), (HOOKS[0] + rest, -0.28, 0.87)):
        b.box(S.WOOD, (x0, y, 0.055), (x1, y + 0.05, 0.085), along='x', faces='xXyYzZ')
        gx = x0 + 0.26 if x0 < -0.5 else x1 - 0.26                                             # guarda da espada
        b.box(S.DARK, (gx - 0.012, y - 0.02, 0.04), (gx + 0.012, y + 0.07, 0.105), faces='xXyYZ')
    # Encostados na travessa de cima, por trás: três bastões de bambu
    for x, lean, yt in ((-0.45, 0.03, 1.5), (-0.05, -0.02, 1.62), (0.38, 0.04, 1.44)):
        k = (yt - 0.012) / (1.24 - 0.012)
        b.beam(S.BAMBOO, (x, 0.012, -0.27), (x + lean, yt, -0.27 + (0.27 - 0.052) * k), 0.04, 0.04, bottom=True)
    b.col_box((-0.9, 0, -0.3), (0.9, top, 0.3))
    return b


if __name__ == '__main__':
    pieces = [build_dojo(), build_post(), build_rack()]
    finish(pieces, name='dojo', budget=max(BUDGET.values()), gap=1.2)
    for piece in pieces:  # cada peça tem o seu orçamento (finish só confere o maior)
        if piece.triangles > BUDGET[piece.name]:
            print(f'DOJO AVISO peca={piece.name} passou do orcamento: {piece.triangles} > {BUDGET[piece.name]} triangulos')

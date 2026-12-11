"""
Torre de vigia de madeira (yagura de aldeia): quatro pernas grossas inclinadas para dentro, três
anéis de travessas, contraventamento em X, plataforma em balanço com guarda-corpo e um telhadinho
de palha em quatro águas. Uma escada de mão (só enfeite) encosta na frente.

Subida da Nagi, por dentro, pendurando-se em bordas (os patamares alternam de lado):
  chão (metade leste) -> patamar 1 a 2,70 m (metade oeste, borda em x = 0, olhando para -x)
  patamar 1 -> patamar 2 a 4,45 m (canto da frente à direita, borda em x = 0, olhando para +x)
  patamar 2 -> plataforma a 6,20 m, pelo vão do piso (borda em x = 0 ou em z = NOTCH_Z)
A colisão é só de sólidos convexos do kit: pernas (beam), patamares, piso em L, guarda-corpo e
uma tampa no telhado. Travessas, contraventamento, escoras e a escada de mão não têm colisão.

Rodar:  blender -b -P tools/blender/build-watchtower.py   (ou: npm run assets:build -- watchtower)
Gera:   assets-src/watchtower.blend, frontend/public/assets/models/watchtower.glb,
        docs/previews/watchtower.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

BASE = 1.5                    # do centro ao eixo de cada perna, no chão (base de 3,0 x 3,0 m)
LEAN = 0.05                   # quanto a perna entra por metro de altura (2,4 x 2,4 m na plataforma)
L1, L2, DECK = 2.7, 4.45, 6.2  # topo dos dois patamares e da plataforma (degraus de 2,7 e 1,75 m)
PLATE = 8.1                   # topo das pernas, onde o telhado apoia (1,9 m livres sobre a plataforma)
HALF = 1.6                    # meia largura da plataforma (0,4 m em balanço)
NOTCH_Z = -0.4                # o vão do piso vai de x = 0 a +HALF e de NOTCH_Z até a frente
GRAB = 0.55                   # face vertical de colisão sob cada borda agarrável
GIRT = 0.14                   # altura das travessas
RAIL_H = 0.85                 # guarda-corpo


def off(y):
    """Distância do centro ao eixo das pernas na altura y."""
    return BASE - LEAN * y


def leg(b, sx, sz, size=0.24):
    """
    Perna inteiriça do chão ao telhado, sobre uma pedra de apoio. `beam` gira a seção de uma viga
    inclinada nas duas direções: a perna fica com a quina para fora, como um tronco falquejado.
    """
    x, z, p = sx * BASE, sz * BASE, off(PLATE)
    b.beam(S.DARK, (x, 0.01, z), (sx * p, PLATE, sz * p), size, size, ends=False, col=True)
    b.box(S.STONE, (x - 0.24, 0, z - 0.24), (x + 0.24, 0.12, z + 0.24), faces='xXzZY')


def girts(b, top, reach=None, w=0.12):
    """Anel de travessas com o topo em `top`. `reach`: pontas passando das pernas (balanço)."""
    o = off(top - GIRT / 2)
    r = reach or o
    ends = 'xX' if reach else ''
    for s in (1, -1):
        b.box(S.DARK, (-r, top - GIRT, s * o - w / 2), (r, top, s * o + w / 2), along='x', faces='zZyY' + ends)
        b.box(S.DARK, (s * o - w / 2, top - GIRT, -r), (s * o + w / 2, top, r), along='z',
              faces='xXyY' + ends.replace('x', 'z').replace('X', 'Z'))


def x_braces(b, y0, y1):
    """Contraventamento em X nas quatro faces, entre dois anéis de travessas. Sem colisão."""
    o0, o1 = off(y0), off(y1)
    for s in (1, -1):
        for k, (ua, ub) in enumerate(((-1, 1), (1, -1))):
            p0, p1 = s * (o0 + 0.07 * k - 0.035), s * (o1 + 0.07 * k - 0.035)  # uma tábua por fora da outra
            b.beam(S.DARK, (ua * o0, y0, p0), (ub * o1, y1, p1), 0.06, 0.1, ends=False)
            b.beam(S.DARK, (p0, y0, ua * o0), (p1, y1, ub * o1), 0.06, 0.1, ends=False)


def knee_braces(b, y0, y1, run=0.7):
    """Mãos-francesas nos cantos do vão do chão (deixam a passagem livre)."""
    o0, o1 = off(y0), off(y1)
    for s in (1, -1):
        for u in (1, -1):
            b.beam(S.DARK, (u * o0, y0, s * o0), (u * (o1 - run), y1, s * o1), 0.07, 0.1, ends=False)
            b.beam(S.DARK, (s * o0, y0, u * o0), (s * o1, y1, u * (o1 - run)), 0.07, 0.1, ends=False)


def deck_struts(b, y0, y1, reach):
    """Escoras das pernas até as pontas das travessas que seguram o balanço da plataforma."""
    o0, o1 = off(y0), off(y1)
    for s in (1, -1):
        for u in (1, -1):
            b.beam(S.DARK, (u * o0, y0, s * o0), (u * reach, y1, s * o1), 0.07, 0.09, ends=False)
            b.beam(S.DARK, (s * o0, y0, u * o0), (s * o1, y1, u * reach), 0.07, 0.09, ends=False)


def railing(b, runs, posts, y):
    """Guarda-corpo: pilaretes com tampa, corrimão e uma régua no meio; colisão fina por trecho."""
    for x, z in posts:
        b.box(S.DARK, (x - 0.05, y, z - 0.05), (x + 0.05, y + RAIL_H + 0.07, z + 0.05), faces='xXzZY')
    for (ax, az), (bx, bz) in runs:
        for h, sec in ((RAIL_H, 0.08), (RAIL_H * 0.5, 0.05)):
            b.beam(S.DARK, (ax, y + h, az), (bx, y + h, bz), sec, sec, ends=False)
        # Colisão: prisma de planta triangular (8 triângulos), com a face plana para dentro
        nx, nz = (bz - az), -(bx - ax)
        k = 0.06 / math.hypot(nx, nz) * (1 if nx * (ax + bx) + nz * (az + bz) > 0 else -1)
        nx, nz = nx * k, nz * k   # 6 cm para fora da plataforma
        b.col_prism([(ax - nx, az - nz), (bx - nx, bz - nz), ((ax + bx) / 2 + nx, (az + bz) / 2 + nz)], y, y + RAIL_H)


def ladder(b, x, foot_z, rest, top_y, half=0.22, step=0.45):
    """Escada de mão encostada no ponto `rest` = (y, z). Só enfeite: sem colisão."""
    slope = (foot_z - rest[1]) / rest[0]

    def z(y):
        return foot_z - slope * y

    for s in (1, -1):
        b.beam(S.WOOD, (x + s * half, 0.02, z(0.02)), (x + s * half, top_y, z(top_y)), 0.06, 0.08)
    y = 0.4
    while y < top_y - 0.2:
        b.beam(S.WOOD, (x - half, y, z(y)), (x + half, y, z(y)), 0.05, 0.04, ends=False, bottom=False)
        y += step


def build():
    b = Building('watchtower')

    # --- estrutura: pernas, travessas, contraventamento ---
    for sx in (1, -1):
        for sz in (1, -1):
            leg(b, sx, sz)
    floor1, floor2, floor3 = L1 - 0.08, L2 - 0.08, DECK - 0.1   # face de baixo das tábuas
    girts(b, floor1)
    girts(b, floor2)
    girts(b, floor3, reach=HALF)
    knee_braces(b, 1.7, floor1 - GIRT)
    x_braces(b, floor1, floor2 - GIRT)
    x_braces(b, floor2, floor3 - GIRT)
    deck_struts(b, floor3 - 0.75, floor3 - GIRT / 2, HALF - 0.08)

    # --- patamar 1: metade oeste; borda agarrável em x = 0 ---
    o = off(L1) + 0.06
    b.box(S.WOOD, (-o, floor1, -o), (0, L1, o), along='x')
    b.box(S.DARK, (-0.06, floor1 - 0.22, -o), (0.06, floor1, o), along='z', faces='xXy')
    b.col_box((-o, L1 - 0.45, -o), (0, L1, o))   # 0,45: sobram 2,25 m para passar por baixo

    # --- patamar 2: frente à direita, debaixo do vão da plataforma; bordas em x = 0 e z = NOTCH_Z ---
    o = off(L2) + 0.06
    b.box(S.WOOD, (0, floor2, NOTCH_Z), (o, L2, o), along='x')
    b.box(S.DARK, (-0.06, floor2 - 0.22, -o), (0.06, floor2, o), along='z', faces='xXyY')
    b.box(S.DARK, (0.06, floor2 - 0.22, NOTCH_Z - 0.06), (o, floor2, NOTCH_Z + 0.06), along='x', faces='zZyY')
    b.col_box((0, L2 - GRAB, NOTCH_Z), (o, L2, o))

    # --- plataforma em L (o canto da frente à direita é o vão por onde se sobe) ---
    b.box(S.WOOD, (-HALF, floor3, -HALF), (0, DECK, HALF), along='x')
    b.box(S.WOOD, (0, floor3, -HALF), (HALF, DECK, NOTCH_Z), along='x', faces='XyYzZ')
    b.box(S.DARK, (-0.06, floor3 - 0.22, -HALF), (0.06, floor3, HALF), along='z', faces='xXyzZ')
    b.box(S.DARK, (0.06, floor3 - 0.22, NOTCH_Z - 0.06), (HALF, floor3, NOTCH_Z + 0.06), along='x', faces='zZyX')
    # Colisão em dois sólidos, ambos com a face de GRAB: as duas bordas do vão são agarráveis
    b.col_box((-HALF, DECK - GRAB, -HALF), (0, DECK, HALF))
    b.col_box((0, DECK - GRAB, -HALF), (HALF, DECK, NOTCH_Z))

    r = HALF - 0.06
    railing(b, y=DECK,
            runs=[((-r, -r), (-r, r)), ((-r, r), (-0.05, r)), ((-r, -r), (r, -r)), ((r, -r), (r, NOTCH_Z - 0.05))],
            posts=[(-r, -r), (-r, 0), (-r, r), (-0.05, r), (0, -r), (r, -r), (r, NOTCH_Z - 0.05)])

    # --- telhado de palha em quatro águas sobre as pernas ---
    p = off(PLATE)
    for s in (1, -1):
        b.box(S.DARK, (-p, PLATE - GIRT, s * p - 0.06), (p, PLATE, s * p + 0.06), along='x', faces='zZy')
        b.box(S.DARK, (s * p - 0.06, PLATE - GIRT, -p), (s * p + 0.06, PLATE, p), along='z', faces='xXy')
    b.quad(S.WOOD, [(-p, PLATE - 0.01, -p), (p, PLATE - 0.01, -p), (p, PLATE - 0.01, p), (-p, PLATE - 0.01, p)],
           out=(0, -1, 0))   # forro: de baixo não se vê o céu
    roof = b.roof((-p, -p, p, p), PLATE, S.ROOF_THATCH, hip=1.0, pitch=math.radians(33), overhang=0.5,
                  thickness=0.26, col=False)
    # Colisão do telhado: uma tampa na altura do topo das pernas (o kit poria uma laje no beiral,
    # mais baixa que a cabeça de quem está na plataforma)
    e = roof['half'][0]
    b.col_box((-e, PLATE, -e), (e, PLATE + 0.4, e))
    top = roof['ridge_y']
    b.box(S.DARK, (-0.09, top - 0.12, -0.09), (0.09, top + 0.2, 0.09), faces='xXzZY')

    # Tábua de alarme pendurada na viga de trás
    b.box(S.WOOD, (-0.28, PLATE - 0.58, -p + 0.2), (0.28, PLATE - 0.28, -p + 0.25), along='x')
    for x in (-0.2, 0.2):
        b.box(S.DARK, (x - 0.015, PLATE - 0.28, -p + 0.21), (x + 0.015, PLATE - 0.01, -p + 0.24), faces='zZ')

    # --- escada de mão encostada na travessa da frente, subindo pelo vão ---
    rest_y = floor3 - GIRT / 2
    ladder(b, 0.62, 2.75, (rest_y, off(rest_y) + 0.12), DECK + 0.8)
    return b


finish(build(), budget=1200)

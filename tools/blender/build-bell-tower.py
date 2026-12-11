"""
Torre do sino (shoro): pavilhão aberto ao lado do santuário. Pódio de pedra com patamar e escada na
frente, quatro pilares grossos de laca vermelha levemente inclinados para dentro, dois anéis de
travessas (nuki) com as pontas passando dos pilares, e um telhado pesado de telha em irimoya, curvo
e de beiral largo. No meio pende o sino de bronze, de oito lados; ao lado, o tronco de bater
(shumoku), pendurado por duas cordas na ponta em balanço da viga do sino.

Por onde a Nagi anda:
  - sobe a escada (rampa de colisão), anda no pódio por baixo do telhado, entre os pilares e em
    volta do sino (o sino e o tronco seguram; por baixo do tronco ela só passa agachada);
  - o patamar da frente passa 0,63 m da linha do beiral: dali ela pula, se pendura na aba do beiral
    (2,87 m acima do patamar) e sobe no telhado; pela frente e pelos fundos anda até a cumeeira.
    Parada, agarra de qualquer ponto do patamar; subindo a escada sem parar, o pulo tem de sair do
    topo da escada (0,7 a 1,1 m antes do beiral) ou ser duplo. Do chão a aba fica alta demais (3,77 m).

Rodar:  blender -b -P tools/blender/build-bell-tower.py   (ou: npm run assets:build -- bell-tower)
Gera:   assets-src/bell-tower.blend, frontend/public/assets/models/bell-tower.glb,
        docs/previews/bell-tower.png
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M
POD = 0.9                      # altura do pódio
POD_HALF = 2.25                # pódio de 4,5 x 4,5 m
LAND_HALF, LAND_Z = 1.3, 3.25  # patamar da frente: meia largura e até onde vai (0,63 m além do beiral)
STAIR_W = 2.0
BASE, TOP = 1.5, 1.32          # do centro ao eixo dos pilares: no pódio e no topo (inclinação para dentro)
PILLAR = 0.3                   # lado do pilar
PLATE = POD + 3.1              # topo da estrutura, onde o telhado apoia
OVER = 1.3                     # beiral além dos pilares
LIP = 0.9                      # aba plana de colisão no beiral (onde ela se pendura)
EZ = TOP + OVER                # meia largura do telhado
# Quebra do irimoya na mesma fiada em que o kit divide a colisão: dois troncos só, e nenhum trecho
# da colisão passa de 40 graus (com a quebra em 0,5 o primeiro trecho depois da aba ficava com 48)
HIP = (LIP / EZ + 1.0) / 2
NUKI = POD + 2.3               # face de baixo das travessas (passagem livre de 2,3 m)
BEAM_Y0, BEAM_Y1 = NUKI + 0.23, NUKI + 0.45   # viga do sino, apoiada nas travessas
MOUTH = POD + 1.12             # boca do sino
BELL_H = 1.2                   # corpo do sino (com a alça e o estribo: 1,41 m até a viga)
LOG_Y = MOUTH + 0.41           # eixo do tronco, na faixa de bater


def off(y):
    """Distância do centro ao eixo dos pilares na altura y."""
    return BASE + (TOP - BASE) * (y - POD) / (PLATE - POD)


def lathe(b, mat, center, axis, profile, n=8, flip=False):
    """
    Sólido de revolução facetado (o kit não tem cilindro). `profile` = [(posição no eixo, distância
    do eixo até a face), ...]; `axis` = 'y' (em pé) ou 'x' (deitado). As faces ficam viradas para
    os eixos (n = 8: uma face para cada lado e uma em cada diagonal). `flip`: faces para dentro.
    Devolve o primeiro e o último anel de pontos, para tampar com `b.quad`.
    """
    cx, cy, cz = center
    unit = Vector((0, 1, 0)) if axis == 'y' else Vector((1, 0, 0))

    def spoke(angle, r):
        u, v = r * math.cos(angle), r * math.sin(angle)
        return Vector((u, 0, v)) if axis == 'y' else Vector((0, u, v))

    def ring(pos, a):
        r = a / math.cos(math.pi / n)
        origin = Vector((cx, pos, cz)) if axis == 'y' else Vector((pos, cy, cz))
        return [origin + spoke(2 * math.pi * (k + 0.5) / n, r) for k in range(n)]

    rings = [ring(pos, a) for pos, a in profile]
    run = 0.0
    for (p0, a0), (p1, a1), r0, r1 in zip(profile, profile[1:], rings, rings[1:]):
        length = math.hypot(p1 - p0, a1 - a0)
        s0, s1 = 2 * a0 * math.tan(math.pi / n), 2 * a1 * math.tan(math.pi / n)
        for k in range(n):
            j = (k + 1) % n
            out = spoke(2 * math.pi * (k + 1) / n, 1.0) * (p1 - p0) - unit * (a1 - a0)
            uvs = [(k * s0 / T, run / T), ((k + 1) * s0 / T, run / T),
                   ((k + 1) * s1 / T, (run + length) / T), (k * s1 / T, (run + length) / T)]
            b.quad(mat, [r0[k], r0[j], r1[j], r1[k]], uvs=uvs, out=-out if flip else out)
        run += length
    return rings[0], rings[-1]


def pillar(b, sx, sz):
    """
    Pilar de seção quadrada, com as faces viradas para os eixos, inclinado para o centro, sobre uma
    pedra de apoio. (`beam` giraria a seção 45 graus numa peça inclinada nas duas direções.)
    Colisão: caixa em pé, na posição do pilar a 1 m do pódio (erra menos de 6 cm até a cabeça dela).
    """
    s = PILLAR / 2
    y0, y1 = POD + 0.08, PLATE - 0.08
    x0, z0, x1, z1 = sx * off(y0), sz * off(y0), sx * off(y1), sz * off(y1)
    for (ax, az), (bx, bz), out in (((-1, 1), (1, 1), (0, 0, 1)), ((1, -1), (-1, -1), (0, 0, -1)),
                                    ((1, 1), (1, -1), (1, 0, 0)), ((-1, -1), (-1, 1), (-1, 0, 0))):
        b.quad(S.LACQUER, [(x0 + ax * s, y0, z0 + az * s), (x0 + bx * s, y0, z0 + bz * s),
                           (x1 + bx * s, y1, z1 + bz * s), (x1 + ax * s, y1, z1 + az * s)], out=out)
    bx, bz = sx * BASE, sz * BASE
    b.box(S.GRANITE, (bx - 0.24, POD, bz - 0.24), (bx + 0.24, POD + 0.08, bz + 0.24), faces='xXzZY')
    cx, cz = sx * off(POD + 1.0), sz * off(POD + 1.0)
    b.col_box((cx - s, POD, cz - s), (cx + s, PLATE, cz + s))


def tie_ring(b, y0, y1, w, ext, mat=S.LACQUER, top=True, step=0.03):
    """
    Anel de travessas entre os pilares, com as pontas passando `ext` do eixo deles. As que correm em
    z ficam `step` acima das que correm em x (como nuki de verdade, e as faces não coincidem).
    """
    o = off((y0 + y1) / 2)
    r = o + ext
    lid = 'Y' if top else ''
    for s in (1, -1):
        b.box(mat, (-r, y0, s * o - w / 2), (r, y1, s * o + w / 2), along='x', faces='xXzZy' + lid)
        b.box(mat, (s * o - w / 2, y0 + step, -r), (s * o + w / 2, y1 + step, r), along='z', faces='xXzZy' + lid)


def bell(b):
    """Sino de bronze de oito lados: aba da boca, duas faixas em relevo, ombro, alça e estribo."""
    c = (0.0, 0.0, 0.0)
    m = MOUTH
    profile = [(m, 0.455), (m + 0.09, 0.455), (m + 0.11, 0.415), (m + 0.34, 0.405), (m + 0.36, 0.425),
               (m + 0.46, 0.425), (m + 0.48, 0.4), (m + 0.93, 0.365), (m + 0.95, 0.385), (m + 1.02, 0.385),
               (m + 1.12, 0.31), (m + BELL_H, 0.12)]
    rim, crown = lathe(b, S.BRONZE, c, 'y', profile)
    b.quad(S.BRONZE, crown, out=(0, 1, 0))
    # Por dentro: a espessura da boca, um trecho da parede e o fundo (de baixo o sino é oco)
    _, inner = lathe(b, S.BRONZE, c, 'y', [(m, 0.455), (m, 0.385), (m + 0.3, 0.35)], flip=True)
    b.quad(S.BRONZE, inner, out=(0, -1, 0))
    # Pontos de bater, na faixa de baixo, dos dois lados
    for s in (1, -1):
        b.box(S.BRONZE, (s * 0.425, m + 0.34, -0.07), (s * 0.45, m + 0.48, 0.07), faces='yYzZ' + ('X' if s > 0 else 'x'))
    # Alça (duas pernas e a travessa) e o estribo que abraça a viga
    top = m + BELL_H
    for s in (1, -1):
        b.box(S.BRONZE, (s * 0.1 - 0.03, top - 0.03, -0.035), (s * 0.1 + 0.03, top + 0.12, 0.035), faces='xXzZ')
    b.box(S.BRONZE, (-0.15, top + 0.12, -0.04), (0.15, top + 0.17, 0.04), along='x')
    b.box(S.BRONZE, (-0.035, top + 0.1, -0.115), (0.035, BEAM_Y1 + 0.01, 0.115), faces='xXzZy')
    # Colisão: prisma de oito lados do tamanho da boca (ela dá a volta, não atravessa). Desce 0,3 m
    # abaixo da boca: senão, agachada (1,1 m), ela entalava a cabeça debaixo da aba do sino
    b.col_prism([(p.x, p.z) for p in rim], m - 0.3, top)


def striker(b, x0, x1, ropes):
    """Tronco de bater (shumoku), deitado em x, apontando para o sino, pendurado por duas cordas."""
    r = 0.085
    a, z = lathe(b, S.WOOD, (0.0, LOG_Y, 0.0), 'x', [(x0, r), (x1, r)], n=6)
    b.quad(S.WOOD, a, out=(-1, 0, 0))
    b.quad(S.WOOD, z, out=(1, 0, 0))
    for x in ropes:
        b.beam(S.THATCH, (x, BEAM_Y0, 0), (x, LOG_Y + r - 0.01, 0), 0.035, 0.035, ends=False)
        b.box(S.THATCH, (x - 0.03, LOG_Y - r - 0.012, -r - 0.012), (x + 0.03, LOG_Y + r + 0.012, r + 0.012), faces='zZyY')
    # Corda de puxar, solta na ponta de fora
    b.beam(S.THATCH, (x0 + 0.12, LOG_Y - r, 0), (x0 + 0.12, LOG_Y - 0.75, 0), 0.035, 0.035, ends=False)
    # Colisão: ela não atravessa o tronco (passa agachada por baixo, ou dá a volta pelo outro lado)
    b.col_box((x0, LOG_Y - r, -r), (x1, LOG_Y + r, r))


def build():
    b = Building('bell-tower')
    h = POD_HALF

    # --- pódio de blocos com capa de pedra lavrada; patamar e escada na frente ---
    cap = 0.12
    b.box(S.STONE, (-h + 0.06, 0, -h + 0.06), (h - 0.06, POD - cap, h - 0.06), faces='xXzZ')
    b.box(S.GRANITE, (-h, POD - cap, -h), (h, POD, h), along='x')
    b.col_box((-h, 0, -h), (h, POD, h))
    b.box(S.STONE, (-LAND_HALF + 0.06, 0, h - 0.06), (LAND_HALF - 0.06, POD - cap, LAND_Z - 0.06), faces='xXZ')
    b.box(S.GRANITE, (-LAND_HALF, POD - cap, h), (LAND_HALF, POD, LAND_Z), along='x', faces='xXZYy')
    b.col_box((-LAND_HALF, 0, h), (LAND_HALF, POD, LAND_Z))
    b.steps((0, POD, LAND_Z), '+z', STAIR_W, rise=0.18, run=0.25, mat=S.GRANITE)

    # --- estrutura: pilares, travessas (nuki), anel do topo e tábua de apoio do telhado ---
    for sx in (1, -1):
        for sz in (1, -1):
            pillar(b, sx, sz)
    tie_ring(b, NUKI, NUKI + 0.2, 0.14, 0.34)
    tie_ring(b, PLATE - 0.36, PLATE - 0.11, 0.18, 0.4, top=False)
    tie_ring(b, PLATE - 0.08, PLATE - 0.02, 0.36, 0.3, top=False, step=0.02)
    p = TOP
    b.quad(S.WOOD, [(-p, PLATE - 0.01, -p), (p, PLATE - 0.01, -p), (p, PLATE - 0.01, p), (-p, PLATE - 0.01, p)],
           out=(0, -1, 0))   # forro: de baixo não se vê o céu

    # --- viga do sino, apoiada nas travessas; a ponta em balanço (-x) segura o tronco de bater ---
    o = off(NUKI)
    b.box(S.DARK, (-2.0, BEAM_Y0, -0.1), (o + 0.3, BEAM_Y1, 0.1), along='x')
    bell(b)
    striker(b, -2.06, -0.56, ropes=(-1.85, -0.9))

    # --- telhado de telha em irimoya, curvo, de beiral largo ---
    roof = b.roof((-p, -p, p, p), PLATE, S.ROOF_TILED, hip=HIP, axis='x', gable_mat=S.PLASTER, overhang=OVER,
                  pitch=math.radians(30), sag=0.5, lift=0.4, lip=LIP, gable_inset=0.22, ridge=(0.34, 0.32))
    ridge = roof['ridge_y']
    half = roof['half'][0] - EZ * HIP      # meia cumeeira
    for s in (1, -1):
        # telha de ponta da cumeeira (onigawara) e tábua vermelha pendurada na empena
        x = s * (half + 0.15)
        b.box(S.KAWARA, (x - 0.05, ridge - 0.42, -0.23), (x + 0.05, ridge + 0.07, 0.23), faces='xXzZY')
        b.box(S.LACQUER, (s * half - 0.03, ridge - 0.8, -0.09), (s * half + 0.03, ridge - 0.42, 0.09), faces='xXzZy')
    return b


finish(build(), budget=1200)

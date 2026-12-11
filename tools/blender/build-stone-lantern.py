"""
Lanterna de pedra (tōrō, do tipo de pedestal que ladeia o caminho dos santuários): toda de pedra
lavrada, de planta hexagonal. De baixo para cima: base em dois degraus, fuste, plataforma, caixa de
fogo com seis janelinhas de papel recuadas na pedra, chapéu largo com as quinas viradas para cima e
a joia no topo. Tem 2,05 m de altura.

Jogo: é um obstáculo. A colisão é um prisma do tamanho da base, do chão ao topo do chapéu (a Nagi
esbarra e contorna; não alcança o topo com um pulo), e outro fino no lugar da joia, que impede que
ela se pendure no chapéu. Só com o pulo duplo ela consegue pousar em cima.

Rodar:  blender -b -P tools/blender/build-stone-lantern.py   (ou: npm run assets:build -- stone-lantern)
Gera:   assets-src/stone-lantern.blend, frontend/public/assets/models/stone-lantern.glb,
        docs/previews/stone-lantern.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M
N = 6                            # planta hexagonal, com uma face olhando para a frente

# Apótemas (meia distância entre faces opostas) e alturas, de baixo para cima
BASE1_R, BASE1_Y = 0.44, 0.14    # degrau de baixo da base
BASE2_R, BASE2_Y = 0.31, 0.30    # degrau de cima
SHAFT_R, SHAFT_Y = 0.12, 1.00    # fuste (topo)
PLAT_R, PLAT_Y0, PLAT_Y = 0.33, 1.12, 1.22   # plataforma: abre até PLAT_Y0, borda reta até PLAT_Y
BOX_R, BOX_Y = 0.215, 1.58       # caixa de fogo (topo)
WIN_W, WIN_H, WIN_IN = 0.15, 0.24, 0.03      # janelinha: largura, altura e recuo na pedra
EAVE_R, EAVE_Y, EAVE_T = 0.47, 1.61, 0.05    # beiral do chapéu: meio de cada lado (topo) e espessura
CURL, CURL_OUT = 0.09, 0.03      # quanto as quinas do chapéu sobem e avançam
ROOF_MID = (0.17, 1.75)          # onde o chapéu muda de inclinação (apótema, altura)
ROOF_TOP = (0.05, 1.86)          # pescoço, onde a joia assenta
JEWEL = [(0.105, 1.93), (0.07, 1.99), (0.0, 2.05)]   # bojo, ombro e ponta da joia
COL_JEWEL = 0.11                 # colisão: apótema do prisma da joia (menos de 0,25 m de face a face)
# Só o miolo do painel 'shoji' (papel com uma cruz de ripas), sem a moldura nem a saia de madeira
PAPER = (0.26, 0.345, 0.74, 0.655)


def ring(c, r, n, turn=0.5):
    """
    Pontos de um polígono regular horizontal de `n` lados: centro c = (x, y, z), apótema r (meia
    distância entre faces opostas). `turn`: giro em frações de lado; com 0,5 uma face olha para +z.
    """
    x, y, z = c
    rc = r / math.cos(math.pi / n)
    step = 2 * math.pi / n
    return [(x + rc * math.sin((i + turn) * step), y, z + rc * math.cos((i + turn) * step)) for i in range(n)]


def prism(b, mat, c0, c1, r0, r1=None, n=8, turn=0.5, caps=''):
    """
    Tronco de prisma de `n` lados (o kit não tem cilindro): do anel de centro c0 e apótema r0 ao de
    centro c1 e apótema r1. Os centros podem estar desalinhados (pilar inclinado) e os apótemas
    podem diferir (peça que afina ou abre). `caps`: 'y' fecha embaixo, 'Y' fecha em cima.
    A textura dá a volta na peça em metros, como no resto do kit.
    """
    r1 = r0 if r1 is None else r1
    lo, hi = ring(c0, r0, n, turn), ring(c1, r1, n, turn)
    side = (r0 + r1) * math.tan(math.pi / n)   # largura média de uma face
    dy = c1[1] - c0[1]
    v0 = c0[1] / T
    v1 = v0 + math.hypot(dy, r1 - r0) / T
    step = 2 * math.pi / n
    for i in range(n):
        j = (i + 1) % n
        a = (i + 0.5 + turn) * step            # direção para onde a face olha
        out = (math.sin(a) * dy, r0 - r1, math.cos(a) * dy)
        u0, u1 = i * side / T, (i + 1) * side / T
        b.quad(mat, [lo[i], lo[j], hi[j], hi[i]], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], out=out)
    if 'Y' in caps:
        b.quad(mat, hi, out=(0, 1, 0))
    if 'y' in caps:
        b.quad(mat, lo, out=(0, -1, 0))


def at(y):
    return (0.0, y, 0.0)


def firebox(b):
    """
    Caixa de fogo: em cada face, uma moldura de pedra (dois montantes e duas travessas), o vão
    recuado e o papel no fundo.
    """
    side = 2 * BOX_R * math.tan(math.pi / N)
    half, w = side / 2, WIN_W / 2
    y0, y1 = PLAT_Y, BOX_Y
    wy0 = (y0 + y1 - WIN_H) / 2
    wy1 = wy0 + WIN_H
    step = 2 * math.pi / N
    for i in range(N):
        a = (i + 1) * step                       # direção para onde a face olha
        nx, nz = math.sin(a), math.cos(a)        # para fora
        dx, dz = math.cos(a), -math.sin(a)       # ao longo da face

        def p(u, y, depth=0.0):
            r = BOX_R - depth
            return (nx * r + dx * u, y, nz * r + dz * u)

        def stone(pts, out, us, vs):
            b.quad(S.GRANITE, pts, [((i * side + half + u) / T, v / T) for u, v in zip(us, vs)], out=out)

        front = (nx, 0, nz)
        for ua, ub, ya, yb in ((-half, -w, y0, y1), (w, half, y0, y1), (-w, w, y0, wy0), (-w, w, wy1, y1)):
            stone([p(ua, ya), p(ub, ya), p(ub, yb), p(ua, yb)], front, (ua, ub, ub, ua), (ya, ya, yb, yb))
        d = WIN_IN
        for u, sign in ((-w, 1), (w, -1)):       # laterais do vão
            stone([p(u, wy0), p(u, wy0, d), p(u, wy1, d), p(u, wy1)], (sign * dx, 0, sign * dz),
                  (u, u + sign * d, u + sign * d, u), (wy0, wy0, wy1, wy1))
        for y, sign in ((wy0, 1), (wy1, -1)):    # peitoril e verga
            stone([p(-w, y), p(w, y), p(w, y, d), p(-w, y, d)], (0, sign, 0),
                  (-w, w, w, -w), (y, y, y + sign * d, y + sign * d))
        u0, v0, u1, v1 = PAPER
        b.quad(S.PANELS, [p(-w, wy0, d), p(w, wy0, d), p(w, wy1, d), p(-w, wy1, d)],
               [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], out=front, rect=S.PANEL['shoji'])


def hat(b):
    """
    Chapéu (kasa): beiral de doze pontos (as seis quinas mais altas e mais para fora que o meio de
    cada lado), uma saia rasa até ROOF_MID e um cone mais íngreme até o pescoço da joia.
    """
    corner = ring(at(EAVE_Y + CURL), EAVE_R + CURL_OUT, N)
    flat = ring(at(EAVE_Y), EAVE_R, N)
    mid = ring(at(ROOF_MID[1]), ROOF_MID[0], N)
    box = ring(at(BOX_Y), BOX_R, N)
    step = 2 * math.pi / N

    def low(pt):
        return (pt[0], pt[1] - EAVE_T, pt[2])

    for i in range(N):
        j = (i + 1) % N
        a = (i + 1) * step
        face = (math.sin(a), 0, math.cos(a))
        up = (face[0], 2.0, face[2])
        e = ((flat[i][0] + flat[j][0]) / 2, EAVE_Y, (flat[i][2] + flat[j][2]) / 2)   # meio do lado
        ci, cj = corner[i], corner[j]
        # Saia de cima: três triângulos por lado, para a quina poder subir
        b.quad(S.GRANITE, [mid[i], ci, e], out=up)
        b.quad(S.GRANITE, [mid[i], e, mid[j]], out=up)
        b.quad(S.GRANITE, [mid[j], e, cj], out=up)
        # Borda do beiral
        b.quad(S.GRANITE, [low(ci), low(e), e, ci], out=face)
        b.quad(S.GRANITE, [low(e), low(cj), cj, e], out=face)
        # Face de baixo, do beiral até o topo da caixa de fogo
        down = (0, -1, 0)
        b.quad(S.GRANITE, [box[i], low(ci), low(e)], out=down)
        b.quad(S.GRANITE, [box[i], low(e), box[j]], out=down)
        b.quad(S.GRANITE, [box[j], low(e), low(cj)], out=down)
    prism(b, S.GRANITE, at(ROOF_MID[1]), at(ROOF_TOP[1]), ROOF_MID[0], ROOF_TOP[0], n=N)
    # Joia (hōju): bojo, ombro e ponta
    r, y = ROOF_TOP
    for r1, y1 in JEWEL:
        prism(b, S.GRANITE, at(y), at(y1), r, r1, n=N)
        r, y = r1, y1


def build():
    b = Building('stone-lantern')
    # Base em dois degraus, fuste e plataforma
    prism(b, S.GRANITE, at(0), at(BASE1_Y), BASE1_R, BASE1_R - 0.015, n=N, caps='Y')
    prism(b, S.GRANITE, at(BASE1_Y), at(BASE2_Y), BASE2_R + 0.02, BASE2_R - 0.02, n=N, caps='Y')
    prism(b, S.GRANITE, at(BASE2_Y), at(SHAFT_Y), SHAFT_R + 0.01, SHAFT_R - 0.005, n=N)
    prism(b, S.GRANITE, at(SHAFT_Y), at(PLAT_Y0), SHAFT_R + 0.01, PLAT_R - 0.015, n=N)
    prism(b, S.GRANITE, at(PLAT_Y0), at(PLAT_Y), PLAT_R - 0.015, PLAT_R, n=N, caps='Y')
    firebox(b)
    hat(b)

    # Colisão: dois prismas. O de baixo tem o tamanho da base e vai até o topo do chapéu: é nele
    # que a Nagi esbarra, e é alto demais para ela subir pulando (o pulo dela, mais o degrau que
    # ela vence no ar, chega a 1,77 m). O de cima é a joia: fina demais para servir de borda, ela
    # ocupa o lugar onde a Nagi ficaria de pé depois de subir, e por isso ela não se pendura no
    # chapéu. (Com um prisma só, de topo plano, ela se pendurava e subia.)
    b.col_prism([(x, z) for x, _, z in ring(at(0), BASE1_R, N)], 0, ROOF_TOP[1])
    b.col_prism([(x, z) for x, _, z in ring(at(0), COL_JEWEL, N)], ROOF_TOP[1], JEWEL[-1][1])
    return b


finish(build(), budget=350)

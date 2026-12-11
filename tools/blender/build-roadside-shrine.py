"""
Coisas sagradas de beira de caminho: quatro peças pequenas no mesmo .glb, cada uma com a origem no
centro da própria base e a fachada para +z.

  hokora     oratório de madeira (1,9 m): pedestal de pedra bruta, casinha escura com portinhas de
             santuário, escadinha, telhado de lascas com o beiral da frente mais fundo (apoiado em
             dois pilaretes), corda de palha com tiras de papel e, no chão, a laje de oferendas com
             tigela e garrafinha.
  jizo       estátua de pedra (1,0 m com a base): corpo em coluna afunilada, cabeça redonda, mãos
             juntas, babador vermelho; base com musgo e pedrinhas empilhadas ao lado.
  jizo-row   cinco jizō menores e desiguais (0,50 a 0,75 m) numa laje comprida, debaixo de um
             abrigo baixo de madeira com telhadinho de uma água.
  komainu    cão-leão guardião sentado num pedestal em degraus (1,58 m): peito largo, cabeça grande
             com juba em blocos, patas da frente retas, cauda erguida. Serve dos dois lados do caminho.

Jogo: são obstáculos; a Nagi esbarra e contorna, e não se pendura em nenhum (ver NO_HANG). Pulando
ela sobe na cabeça do jizō, no telhadinho da fileira, na mesa do pedestal do komainu e no telhado
do oratório (cunhas de 42°, anda nelas). Na cabeça do komainu (cunhas de 53°) ela escorrega.

Rodar:  blender -b -P tools/blender/build-roadside-shrine.py   (ou: npm run assets:build -- roadside-shrine)
Gera:   assets-src/roadside-shrine.blend, frontend/public/assets/models/roadside-shrine.glb,
        docs/previews/roadside-shrine.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mathutils import Vector  # noqa: E402

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

# NO_LOW_STEP: nenhuma colisão tem degrau baixo (laje, base, soco) com outra parede logo atrás. Num
# degrau de menos de 0,38 m sem lugar para ficar em pé em cima, o controle tenta subir, não cabe e
# a Nagi afunda alguns centímetros no chão enquanto desliza (medido na simulação; o poço tem o
# mesmo defeito). Por isso cada peça tem um bloco só do chão para cima, do tamanho do degrau.
# NO_HANG: a Nagi se pendura em qualquer topo plano que fique de 1,3 a 2,1 m acima dos pés dela
# durante o pulo (no pulo curto, até num topo a 1,58 m do chão). Por isso o que passa de 1,3 m
# termina em duas cunhas de mais de 37° (o controle só agarra topo com normal quase vertical; ela
# fica em pé nas de até 45° e escorrega nas de mais de 50°). Sobra a aresta de cima das cunhas: vindo pela ponta, alinhada com a
# aresta (a menos de 2 cm), o raio do controle cai em cima dela, lê um topo plano e ela se
# pendurava ali. `ridge_block` fecha isso: um calço pequeno logo acima do meio da aresta, no
# lugar onde ela ficaria de pé depois de subir (o controle só agarra se esse lugar estiver livre).
# O calço tem menos de 0,25 m em planta e fica 7 cm acima da aresta, para não virar borda também.
BUDGET = {'hokora': 450, 'jizo': 300, 'jizo-row': 500, 'komainu': 450}
MOSS = S.BRONZE   # o kit não tem musgo: a pátina verde-parda do bronze faz as manchas


# =================== auxiliares de forma (o kit só tem caixas e vigas) ===================
def ngon(c, rx, rz=None, n=8, turn=0.5):
    """
    Anel horizontal de `n` cantos em volta de c = (x, y, z): raio rx para os lados e rz para a
    frente (medidos até o canto). Com turn = 0,5 uma face olha para +z.
    """
    x, y, z = c
    rz = rx if rz is None else rz
    step = 2 * math.pi / n
    return [(x + rx * math.sin((i + turn) * step), y, z + rz * math.cos((i + turn) * step)) for i in range(n)]


def rect_ring(y, x0, x1, z0, z1):
    """Anel retangular horizontal na altura y."""
    return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]


def _mean(pts):
    c = Vector()
    for p in pts:
        c += Vector(p)
    return c / len(pts)


def loft(b, mat, rings, caps=''):
    """
    Liga anéis com o mesmo número de pontos, de baixo para cima, por faces planas voltadas para
    fora. `caps`: 'y' fecha o primeiro anel, 'Y' fecha o último.
    """
    cents = [_mean(r) for r in rings]
    for k in range(len(rings) - 1):
        lo, hi = rings[k], rings[k + 1]
        mid = (cents[k] + cents[k + 1]) / 2
        n = len(lo)
        for i in range(n):
            j = (i + 1) % n
            pts = [lo[i], lo[j], hi[j], hi[i]]
            b.quad(mat, pts, out=_mean(pts) - mid)
    if 'Y' in caps:
        b.quad(mat, rings[-1], out=cents[-1] - cents[-2])
    if 'y' in caps:
        b.quad(mat, rings[0], out=cents[0] - cents[1])


def facet(b, mat, profile, cx=0.0, skip=(), sides=True):
    """
    Bloco facetado: um polígono convexo desenhado de lado, pontos (z, y, meia largura), estendido
    em x em volta de `cx`. A largura muda de ponto para ponto, e é isso que dá as facetas.
    `skip`: arestas (pelo índice do primeiro ponto) cuja face fica escondida.
    """
    n = len(profile)
    cz = sum(p[0] for p in profile) / n
    cy = sum(p[1] for p in profile) / n
    for i in range(n):
        if i in skip:
            continue
        (z0, y0, w0), (z1, y1, w1) = profile[i], profile[(i + 1) % n]
        out = ((0, (y0 + y1) / 2 - cy, (z0 + z1) / 2 - cz))
        b.quad(mat, [(cx - w0, y0, z0), (cx + w0, y0, z0), (cx + w1, y1, z1), (cx - w1, y1, z1)], out=out)
    if sides:
        for s in (1, -1):
            b.quad(mat, [(cx + s * w, y, z) for z, y, w in profile], out=(s, 0, 0))


def ridge_block(b, x, y, z):
    """Calço de colisão sobre o meio de uma aresta de cunhas na altura y (ver NO_HANG)."""
    b.col_box((x - 0.11, y + 0.07, z - 0.11), (x + 0.11, y + 0.15, z + 0.11))


def pebbles(b, x, z, y, sizes):
    """Pedrinhas empilhadas: cada uma é um prisma torto de cinco lados, (raio, altura)."""
    for k, (r, h) in enumerate(sizes):
        dx, dz = 0.012 * math.sin(k * 2.1), 0.012 * math.cos(k * 1.7)
        lo = ngon((x + dx, y, z + dz), r, r * 0.85, n=5, turn=0.3 * k)
        hi = ngon((x + dx, y + h, z + dz), r * 0.78, r * 0.7, n=5, turn=0.3 * k + 0.15)
        loft(b, S.GRANITE, [lo, hi], caps='Y')
        y += h


# =================== jizō (o grande e os da fileira) ===================
# Perfil do corpo, em frações da altura: (altura, raio para os lados, raio para a frente)
JIZO_HEM = (0.06, 0.19, 0.152)
JIZO_BODY = [(0.0, 0.2, 0.16), (0.38, 0.192, 0.148), (0.63, 0.19, 0.133), (0.70, 0.076, 0.07),
             (0.74, 0.092, 0.09), (0.835, 0.135, 0.128), (0.95, 0.108, 0.106), (1.0, 0.05, 0.05)]
SHOULDER, NECK = 2, 3   # posição em JIZO_BODY
BIB_PAD = 0.012


def jizo_figure(b, x, y0, z, h, n=6, wide=1.0, detail=False):
    """
    Um jizō de altura `h`, de pé em (x, y0, z), olhando para +z. `n` lados; `wide` engorda ou
    afina; `detail` acrescenta a barra do manto, os braços e as mãos juntas.
    """
    table = list(JIZO_BODY)
    if detail:
        table.insert(1, JIZO_HEM)
    else:
        table.pop(1)                    # os pequenos dispensam o anel dos cotovelos...
        table[-1] = (0.995, 0.0, 0.0)   # ...e fecham o topo da cabeça num ponto
    rings = [ngon((x, y0 + fy * h, z), rx * h * wide, rz * h * wide, n=n) for fy, rx, rz in table]
    loft(b, S.GRANITE, rings, caps='Y' if detail else '')

    # Babador: veste as faces da frente, do pescoço ao peito, um pouco afastado da pedra
    step = 2 * math.pi / n
    a1, a2 = 0.5 * step, 1.5 * step

    def pt(a, fy, rx, rz):
        return (x + (rx * h * wide + BIB_PAD) * math.sin(a), y0 + fy * h, z + (rz * h * wide + BIB_PAD) * math.cos(a))

    _, nrx, nrz = JIZO_BODY[NECK]
    sy, srx, srz = JIZO_BODY[SHOULDER]
    ey, erx, erz = JIZO_BODY[1]
    k = 0.5                                             # até onde o babador desce, entre ombro e cotovelo
    by, brx, brz = sy + (ey - sy) * k, srx + (erx - srx) * k, srz + (erz - srz) * k
    top = [pt(a, 0.705, nrx, nrz) for a in (-a2, -a1, a1, a2)]
    mid = [pt(a, sy, srx, srz) for a in (-a2, -a1, a1, a2)]
    low = [pt(a, by, brx, brz) for a in (-a1, a1)]
    for i in range(3):
        m = _mean([top[i], top[i + 1], mid[i], mid[i + 1]])
        b.quad(S.LACQUER, [mid[i], mid[i + 1], top[i + 1], top[i]], out=m - Vector((x, m.y - 0.1, z)))
    b.quad(S.LACQUER, [low[0], low[1], mid[2], mid[1]], out=(0, 0.1, 1))
    side_y = sy + (by - sy) * 0.45
    for s, i_mid, i_low in ((-1, 0, 0), (1, 3, 1)):       # pontas laterais, que sobem para os ombros
        tip = pt(s * a2, side_y, srx, srz)
        b.quad(S.LACQUER, [mid[i_mid], tip, low[i_low], mid[1 if s < 0 else 2]], out=(s, 0.1, 0.6))

    if detail:
        hy = y0 + 0.50 * h                                # mãos juntas diante do peito
        hz = z + 0.158 * h * wide + 0.035
        for s in (1, -1):
            b.beam(S.GRANITE, (x + s * 0.165 * h, y0 + 0.57 * h, z + 0.02), (x + s * 0.035, hy - 0.02, hz - 0.01),
                   0.062, 0.07, ends=False)
        facet(b, S.GRANITE, [(hz - 0.045, hy - 0.05, 0.04), (hz + 0.03, hy - 0.045, 0.036),
                             (hz + 0.012, hy + 0.075, 0.014), (hz - 0.045, hy + 0.06, 0.02)], cx=x, skip=(3,))


def build_jizo():
    b = Building('jizo')
    base_h = 0.2
    # Base: bloco bruto de seis lados, mais largo embaixo, com um degrau baixo em cima
    loft(b, S.GRANITE, [ngon((0, 0, 0), 0.36, 0.31, n=6), ngon((0.01, 0.13, 0), 0.33, 0.28, n=6, turn=0.53)], caps='Y')
    loft(b, S.GRANITE, [ngon((0, 0.13, 0), 0.25, 0.21, n=6), ngon((0, base_h, 0), 0.235, 0.2, n=6)], caps='Y')
    # Musgo: almofadas baixas que transbordam da borda da base e uma no chão, ao pé dela
    for (x, y, z), r, h, n in (((-0.22, 0.1, -0.17), 0.1, 0.055, 5), ((0.25, 0.09, 0.1), 0.085, 0.06, 5),
                               ((-0.27, 0.0, 0.22), 0.12, 0.045, 4)):
        loft(b, MOSS, [ngon((x, y, z), r, r * 0.8, n=n, turn=0.2), ngon((x, y + h, z), r * 0.55, r * 0.45, n=n, turn=0.35)], caps='Y')

    jizo_figure(b, 0, base_h, 0, 0.8, n=8, detail=True)
    pebbles(b, 0.47, 0.12, 0.0, [(0.1, 0.075), (0.075, 0.055), (0.05, 0.045)])
    pebbles(b, -0.46, -0.05, 0.0, [(0.07, 0.05)])

    # Colisão: um prisma só, do chão ao topo da cabeça, entre a base e o corpo (as pedrinhas não
    # seguram ninguém). Sem o degrau baixo da base: ver NO_LOW_STEP
    b.col_prism([(p[0], p[2]) for p in ngon((0, 0, 0), 0.3, 0.26, n=6)], 0, base_h + 0.8)
    return b


# =================== fileira de jizō ===================
ROW = [(-0.86, 0.62, 1.0), (-0.44, 0.5, 1.12), (0.0, 0.75, 0.95), (0.43, 0.56, 1.05), (0.85, 0.68, 1.0)]  # (x, altura, largura)
SLAB = (1.3, 0.18, -0.46, 0.46)    # meia largura, altura, fundo e frente da laje
SHED_X, SHED_Z0, SHED_Z1 = 1.1, -0.33, 0.2   # eixo dos pilaretes do abrigo
SHED_ROOF = (-0.45, 1.32, 0.35, 1.08)        # telhadinho: (z, y) do fundo e da frente (face de cima)


def build_jizo_row():
    b = Building('jizo-row')
    sx, sh, sz0, sz1 = SLAB
    loft(b, S.GRANITE, [rect_ring(0, -sx, sx, sz0, sz1), rect_ring(sh, -sx + 0.03, sx - 0.03, sz0 + 0.03, sz1 - 0.03)], caps='Y')
    for i, (x, h, wide) in enumerate(ROW):
        jizo_figure(b, x, sh, -0.02 + 0.02 * (i % 2), h, n=6, wide=wide)

    # Abrigo: tábuas no fundo, quatro pilaretes, duas travessas inclinadas e o telhadinho de uma água
    zb, yb, zf, yf = SHED_ROOF
    slope = (yf - yb) / (zf - zb)

    def under(z):                     # altura da face de baixo do telhado em z
        return yb + slope * (z - zb) - 0.05

    b.box(S.WOOD, (-SHED_X, sh, SHED_Z0 - 0.02), (SHED_X, 1.02, SHED_Z0 + 0.02), faces='zZY')
    for s in (1, -1):
        for z in (SHED_Z0, SHED_Z1):
            b.post(s * SHED_X, z, sh, under(z) + 0.01, size=0.08, col=False)
        b.beam(S.DARK, (s * SHED_X, under(zb + 0.06) - 0.03, zb + 0.06), (s * SHED_X, under(zf - 0.06) - 0.03, zf - 0.06), 0.06, 0.06, bottom=False)
    rx = SHED_X + 0.16
    facet(b, S.SHINGLE, [(zb, yb, rx), (zf, yf, rx), (zf, yf - 0.05, rx), (zb, yb - 0.05, rx)], skip=(2,))
    b.quad(S.DARK, [(-rx, yb - 0.05, zb), (rx, yb - 0.05, zb), (rx, yf - 0.05, zf), (-rx, yf - 0.05, zf)], out=(0, -1, 0))

    # Colisão: um bloco do tamanho da laje, do chão ao beiral, e a cunha do telhadinho em cima
    # (ela sobe pulando no telhado, a 1,1 m). Sem o degrau baixo da laje: ver NO_LOW_STEP
    b.col_box((-sx, 0, sz0), (sx, yf, sz1))
    b.col_ramp((0, yb, sz0), '+z', 2 * sx, zf - sz0, bottom_y=yf)
    return b


# =================== hokora ===================
PED_H = 0.5                      # pedestal de pedra bruta
FLOOR_Y = 0.57                   # topo do estrado de madeira
BODY = (-0.3, -0.27, 0.3, 0.13)  # casinha (x0, z0, x1, z1)
PORCH_Z = 0.34                   # eixo dos pilaretes da frente
PLATE_Y = 1.45                   # topo das paredes
ROOF_PITCH = 38
OFFER_Z = 0.64                   # frente da laje de oferendas


def shide(b, x, y, z):
    """Tira de papel dobrada em zigue-zague, pendurada da corda (vista dos dois lados)."""
    for k, dx in enumerate((-0.012, 0.012)):
        y1 = y - 0.075 * k
        for s in (1, -1):
            b.quad(S.PLASTER, [(x + dx - 0.028, y1 - 0.075, z), (x + dx + 0.028, y1 - 0.075, z),
                               (x + dx + 0.028, y1, z), (x + dx - 0.028, y1, z)], out=(0, 0, s))


def build_hokora():
    b = Building('hokora')
    x0, z0, x1, z1 = BODY
    # Pedestal: bloco de pedras, mais largo embaixo e meio torto
    loft(b, S.STONE, [rect_ring(0, -0.5, 0.5, -0.46, 0.47), rect_ring(0.24, -0.46, 0.47, -0.43, 0.44),
                      rect_ring(PED_H, -0.41, 0.41, -0.37, 0.4)], caps='Y')
    # Estrado, casinha e cunhais
    b.box(S.DARK, (-0.44, PED_H, -0.4), (0.44, FLOOR_Y, 0.43), along='x', faces='xXzZY')
    b.box(S.WOOD, (x0, FLOOR_Y, z0), (x1, PLATE_Y, z1), faces='xXzZ')
    for x in (x0, x1):
        for z in (z0, z1):
            b.post(x, z, FLOOR_Y, PLATE_Y, size=0.06, col=False)
        b.post(x, PORCH_Z, FLOOR_Y, PLATE_Y - 0.06, size=0.05, col=False)
        # Viga lateral que leva o telhado até os pilaretes da frente
        b.box(S.DARK, (x - 0.03, PLATE_Y - 0.07, z0 - 0.04), (x + 0.03, PLATE_Y, PORCH_Z + 0.04), along='z', faces='xXyzZ')
        b.panel((x, z0 + 0.1), (x, z1 - 0.1), FLOOR_Y + 0.3, PLATE_Y - 0.2, 'lattice', offset=0.012)
    b.box(S.DARK, (x0, PLATE_Y - 0.07, PORCH_Z - 0.025), (x1, PLATE_Y, PORCH_Z + 0.025), along='x', faces='yzZ')
    b.quad(S.DARK, [(x0, PLATE_Y - 0.005, z1), (x1, PLATE_Y - 0.005, z1), (x1, PLATE_Y - 0.005, PORCH_Z),
                    (x0, PLATE_Y - 0.005, PORCH_Z)], out=(0, -1, 0))   # forro do alpendre
    # Escadinha e portinhas
    b.box(S.WOOD, (-0.18, FLOOR_Y, z1), (0.18, FLOOR_Y + 0.06, z1 + 0.17), along='x', faces='xXYZ')
    b.box(S.WOOD, (-0.18, FLOOR_Y + 0.06, z1), (0.18, FLOOR_Y + 0.12, z1 + 0.085), along='x', faces='xXYZ')
    b.panel((-0.22, z1), (0.22, z1), FLOOR_Y + 0.12, PLATE_Y - 0.13, 'shrine-door', offset=0.012)

    roof = b.roof((x0, z0, x1, PORCH_Z), PLATE_Y, S.ROOF_SHINGLE, axis='x', pitch=math.radians(ROOF_PITCH), sag=0.22,
                  lift=0.05, overhang=0.22, verge=0.17, thickness=0.07, ridge=(0.12, 0.08), gable_mat=S.DARK,
                  lip=0.0, col=False)

    # Corda de palha entre os pilaretes, com três tiras de papel
    ry, rz = PLATE_Y - 0.15, PORCH_Z + 0.045
    pts = [(-0.29, ry + 0.02), (-0.1, ry - 0.035), (0.1, ry - 0.035), (0.29, ry + 0.02)]
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        b.beam(S.THATCH, (xa, ya, rz), (xb, yb, rz), 0.04, 0.04, ends=False)
    for x, y in ((-0.19, ry - 0.025), (0.0, ry - 0.055), (0.19, ry - 0.025)):
        shide(b, x, y, rz + 0.005)

    # Laje de oferendas no chão, com tigela e garrafinha
    b.box(S.GRANITE, (-0.32, 0, 0.44), (0.32, 0.13, OFFER_Z), faces='xXYZ')
    loft(b, S.PLASTER, [ngon((-0.1, 0.13, 0.555), 0.05, n=6), ngon((-0.1, 0.19, 0.555), 0.085, n=6)], caps='Y')
    loft(b, S.PLASTER, [ngon((0.14, 0.13, 0.55), 0.045, n=5), ngon((0.14, 0.22, 0.55), 0.04, n=5),
                        ngon((0.14, 0.27, 0.55), 0.018, n=5)], caps='Y')

    # Colisão: um bloco do chão ao beiral, que na frente cobre a laje de oferendas (sem degrau
    # baixo: NO_LOW_STEP), duas cunhas de 42° no lugar do telhado, cobrindo o bloco todo, e o
    # calço sobre a cumeeira (ver NO_HANG)
    eave, ridge = roof['eave_y'], roof['ridge_y']
    back = (z0 + PORCH_Z) / 2 - roof['half'][1] + 0.03
    cz = (back + OFFER_Z) / 2
    b.col_box((-0.5, 0, back), (0.5, eave, OFFER_Z))
    for d in ('+z', '-z'):
        b.col_ramp((0, ridge, cz), d, 1.0, OFFER_Z - cz, bottom_y=eave)
    ridge_block(b, 0, ridge, cz)
    return b


# =================== komainu ===================
PED = 0.66      # topo do pedestal
DOG_HALF = 0.27       # colisão do cão: meia largura
DOG_SHOULDER = 1.2    # colisão do cão: até onde vai o bloco (acima disso, cunhas)
DOG_RIDGE = 1.56      # colisão do cão: aresta das cunhas, pouco abaixo do topo da juba (1,60)
DOG_Z = 0.035   # o cão fica um pouco à frente do centro (a cauda sobra para trás)


def build_komainu():
    b = Building('komainu')
    # Pedestal: degrau, fuste afunilado e mesa
    b.box(S.GRANITE, (-0.5, 0, -0.68), (0.5, 0.16, 0.68), faces='xXzZY')
    loft(b, S.GRANITE, [rect_ring(0.16, -0.36, 0.36, -0.54, 0.54), rect_ring(0.56, -0.32, 0.32, -0.5, 0.5)])
    b.box(S.GRANITE, (-0.39, 0.56, -0.58), (0.39, PED, 0.58), along='x')

    def part(profile, cx=0.0, skip=(), mirror=False):
        pts = [(z + DOG_Z, y + PED, w) for z, y, w in profile]
        for s in ((1, -1) if mirror else (1,)):
            facet(b, S.GRANITE, pts, cx=s * cx, skip=skip)

    # Tronco sentado: garupa baixa atrás, peito largo e alto na frente
    part([(-0.36, 0.0, 0.2), (-0.04, 0.0, 0.17), (0.13, 0.3, 0.2), (0.19, 0.56, 0.23), (-0.04, 0.66, 0.19), (-0.31, 0.34, 0.19)], skip=(0,))
    # Coxas e patas de trás, dobradas ao lado do corpo
    part([(-0.34, 0.0, 0.07), (0.01, 0.0, 0.07), (0.07, 0.12, 0.065), (-0.07, 0.31, 0.055), (-0.3, 0.27, 0.055)], cx=0.215, skip=(0,), mirror=True)
    part([(-0.02, 0.0, 0.05), (0.2, 0.0, 0.05), (0.2, 0.055, 0.045), (-0.02, 0.08, 0.05)], cx=0.25, skip=(0,), mirror=True)
    # Patas da frente, retas, com os pés para a frente
    part([(0.13, 0.0, 0.06), (0.25, 0.0, 0.06), (0.26, 0.44, 0.065), (0.13, 0.44, 0.065)], cx=0.14, skip=(0,), mirror=True)
    part([(0.22, 0.0, 0.07), (0.37, 0.0, 0.065), (0.36, 0.06, 0.06), (0.22, 0.09, 0.065)], cx=0.14, skip=(0,), mirror=True)
    # Juba: um colar largo que emoldura a cara, a barba no peito e blocos descendo pela nuca e pelos ombros
    part([(-0.24, 0.46, 0.22), (0.02, 0.42, 0.29), (0.07, 0.7, 0.3), (0.03, 0.94, 0.22), (-0.16, 0.92, 0.19), (-0.28, 0.7, 0.2)])
    part([(0.15, 0.4, 0.13), (0.29, 0.47, 0.1), (0.33, 0.585, 0.11), (0.15, 0.59, 0.14)])
    part([(-0.37, 0.4, 0.13), (-0.2, 0.34, 0.16), (-0.19, 0.6, 0.16), (-0.35, 0.62, 0.12)])
    part([(-0.12, 0.3, 0.05), (0.08, 0.28, 0.05), (0.1, 0.46, 0.045), (-0.12, 0.48, 0.045)], cx=0.26, mirror=True)
    # Cabeça grande: crânio, focinho, nariz, sobrancelha pesada e orelhas caídas
    part([(-0.02, 0.58, 0.17), (0.27, 0.58, 0.16), (0.31, 0.8, 0.15), (0.22, 0.9, 0.13), (-0.02, 0.9, 0.15)])
    part([(0.26, 0.585, 0.12), (0.46, 0.6, 0.1), (0.47, 0.74, 0.09), (0.3, 0.8, 0.1)], skip=(3,))
    part([(0.44, 0.72, 0.04), (0.49, 0.72, 0.04), (0.48, 0.775, 0.03), (0.43, 0.78, 0.035)])
    part([(0.22, 0.8, 0.17), (0.345, 0.8, 0.165), (0.33, 0.865, 0.15), (0.2, 0.905, 0.15)])
    part([(0.04, 0.74, 0.03), (0.16, 0.77, 0.03), (0.15, 0.9, 0.025), (0.05, 0.92, 0.025)], cx=0.185, mirror=True)
    # Cauda erguida: um leque fino com duas pontas de chama
    part([(-0.5, 0.04, 0.05), (-0.36, 0.04, 0.06), (-0.37, 0.5, 0.09), (-0.56, 0.56, 0.08)], skip=(0,))
    part([(-0.56, 0.52, 0.07), (-0.44, 0.5, 0.08), (-0.47, 0.8, 0.025), (-0.53, 0.8, 0.025)])
    part([(-0.46, 0.48, 0.07), (-0.36, 0.46, 0.08), (-0.37, 0.66, 0.02), (-0.42, 0.68, 0.02)])

    # Colisão: o pedestal num bloco só, entre o degrau e a mesa (ela sobe pulando; sem o degrau
    # baixo: NO_LOW_STEP), o corpo do cão até os ombros e, daí para cima, duas cunhas de 53° com
    # a aresta ao comprido (ela escorrega: não fica em pé na cabeça) e o calço sobre ela (NO_HANG)
    b.col_box((-0.45, 0, -0.63), (0.45, PED, 0.63))
    z_back, z_front = -0.5 + DOG_Z, 0.44 + DOG_Z
    cz = (z_back + z_front) / 2
    b.col_box((-DOG_HALF, PED, z_back), (DOG_HALF, DOG_SHOULDER, z_front))
    for d in ('+x', '-x'):
        b.col_ramp((0, DOG_RIDGE, cz), d, z_front - z_back, DOG_HALF, bottom_y=DOG_SHOULDER)
    ridge_block(b, 0, DOG_RIDGE, cz)
    return b


if __name__ == '__main__':
    pieces = [build_hokora(), build_jizo(), build_jizo_row(), build_komainu()]
    finish(pieces, name='roadside-shrine', budget=max(BUDGET.values()), cols=2, gap=0.9)
    for piece in pieces:  # cada peça tem o seu orçamento (finish só confere o maior)
        if piece.triangles > BUDGET[piece.name]:
            print(f'ROADSIDE_SHRINE AVISO peca={piece.name} passou do orcamento: {piece.triangles} > {BUDGET[piece.name]} triangulos')

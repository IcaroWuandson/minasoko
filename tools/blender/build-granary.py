"""
Celeiro de arroz sobre estacas (takakura): o depósito da aldeia, erguido do chão em seis estacas
grossas para fugir da umidade e dos ratos. Em cima de cada estaca, a tábua guarda-rato; sobre elas
as vigas, o piso com uma galeria em volta, o corpo de tábuas horizontais que abre para cima e um
telhado de palha pesado, maior que o corpo. Uma escada de tronco entalhado encosta na frente e,
embaixo, ficam os fardos de arroz (tawara), dois barris e feixes de palha.

Por onde a Nagi anda:
  - passa andando por baixo, entre as estacas (1,90 m livres; o vão da direita fica desimpedido);
  - de fora, pula e se pendura na borda da galeria (topo a 2,20 m), sobe e dá a volta nela, debaixo
    do beiral de palha (1,88 m livres);
  - a palha escorrega de propósito; a escada de tronco é enfeite (sem colisão).

Rodar:  blender -b -P tools/blender/build-granary.py   (ou: npm run assets:build -- granary)
Gera:   assets-src/granary.blend, frontend/public/assets/models/granary.glb,
        docs/previews/granary.png
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

T = S.TILE_M
B = S.KEN                     # meia largura do corpo no piso (planta de 2 x 2 ken)
GALLERY = 0.88                # largura da galeria: com menos de ~0,82 m a Nagi não cabe em pé ao subir
G = B + GALLERY               # meia largura do piso
UNDER = 1.9                   # altura livre embaixo: face de baixo das tábuas guarda-rato
FLOOR = 2.2                   # topo do piso e da galeria
HEAD = 1.88                   # altura livre na galeria, do piso até a palha do beiral
STAKE = 0.3                   # lado das estacas
SX, SZ = (-1.72, 0.0, 1.72), (-1.72, 1.72)   # eixos das seis estacas
EAVE = G + 0.12               # meia largura do telhado no beiral (cobre a galeria)
TOP = B + 0.26                # meia largura do corpo no topo das paredes (abre para cima)
PITCH = math.radians(46)
HIP = 0.82                    # quatro águas até 4/5 da subida; em cima, uma cumeeira curta

# Topo das paredes: o que falta para o beiral de palha ficar HEAD acima da galeria (a conta é a
# mesma de Building.roof: quanto o telhado desce da linha da parede até a borda)
_tw = (EAVE - TOP) / EAVE
_sag = S.ROOF_THATCH['sag']
PLATE = FLOOR + HEAD + math.tan(PITCH) * EAVE * ((1 - _sag) * _tw + _sag * _tw * _tw)


def half_at(y):
    """Meia largura do corpo na altura y (as paredes abrem para cima)."""
    return B + (TOP - B) * (y - FLOOR) / (PLATE - FLOOR)


def stake(b, x, z):
    """Estaca sobre uma pedra de base, com a tábua guarda-rato no topo. Um sólido de colisão."""
    s = STAKE / 2
    b.box(S.GRANITE, (x - 0.27, 0, z - 0.27), (x + 0.27, 0.12, z + 0.27), faces='xXzZY')
    b.box(S.DARK, (x - s, 0.1, z - s), (x + s, UNDER, z + s), faces='xXzZ')
    b.box(S.WOOD, (x - 0.4, UNDER, z - 0.4), (x + 0.4, UNDER + 0.06, z + 0.4), along='x')
    b.col_box((x - s, 0, z - s), (x + s, UNDER, z + s))


def body(b):
    """Corpo: quatro panos de tábuas horizontais, cantos de madeira escura e soleira."""
    for sx, sz in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        def p(side, y):  # ponto do pano: `side` = -1 ou +1 ao longo dele
            h = half_at(y)
            return (side * h, y, sz * h) if sz else (sx * h, y, side * h)
        pts = [p(-1, FLOOR), p(1, FLOOR), p(1, PLATE), p(-1, PLATE)]
        k = 0 if sz else 2   # coordenada horizontal do pano: o veio das tábuas corre nela
        b.quad(S.WOOD, pts, uvs=[(q[1] / T, q[k] / T) for q in pts], out=(sx, 0, sz))
        # Soleira escura, entre os cantos
        a, c, y1 = B - 0.12, B + 0.035, FLOOR + 0.13
        if sz:
            b.box(S.DARK, (-a, FLOOR, sz * B), (a, y1, sz * c), along='x', faces='Y' + ('Z' if sz > 0 else 'z'))
        else:
            b.box(S.DARK, (sx * B, FLOOR, -a), (sx * c, y1, a), along='z', faces='Y' + ('X' if sx > 0 else 'x'))
    # Cantos: pilares que acompanham a abertura das paredes (seção quadrada, alinhada aos eixos)
    s, inset = 0.09, 0.035
    for sx in (1, -1):
        for sz in (1, -1):
            lo = Vector((sx * (B - inset), FLOOR, sz * (B - inset)))
            hi = Vector((sx * (TOP - inset), PLATE, sz * (TOP - inset)))
            for nx, nz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = Vector((nx, 0, nz))
                side = Vector((nz, 0, nx)) * s
                pts = [lo + n * s - side, lo + n * s + side, hi + n * s + side, hi + n * s - side]
                b.quad(S.DARK, pts, uvs=[(q.dot(side) / s / T, q.y / T) for q in pts], out=n)
    # A Nagi não entra: um bloco só, na largura do piso (em cima as paredes passam um pouco dele)
    b.col_box((-B, FLOOR, -B), (B, PLATE, B))


def door(b, half=0.48, y0=FLOOR + 0.13, y1=FLOOR + 1.5):
    """Portinha de tábuas na frente, com batentes, verga e tranca."""
    def w(x, y, off=0.0):
        return (x, y, half_at(y) + off)

    b.quad(S.PANELS, [w(-half, y0, 0.02), w(half, y0, 0.02), w(half, y1, 0.02), w(-half, y1, 0.02)],
           uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], out=(0, 0, 1), rect=S.PANEL['door'])
    for s in (1, -1):
        b.beam(S.DARK, w(s * (half + 0.06), y0, 0.02), w(s * (half + 0.06), y1, 0.02), 0.12, 0.12, ends=False)
    z = half_at(y1)
    b.box(S.DARK, (-half - 0.24, y1, z - 0.02), (half + 0.24, y1 + 0.14, z + 0.11), along='x', faces='xXyYZ')
    ym = (y0 + y1) / 2 + 0.05
    z = half_at(ym) + 0.035
    b.box(S.WOOD, (-half - 0.2, ym - 0.055, z), (half + 0.2, ym + 0.055, z + 0.07), along='x', faces='xXyYZ')


def log_ladder(b, x, rest, angle=math.radians(61), w=0.28, h=0.14, steps=7, above=0.32):
    """
    Escada de tronco entalhado: um tronco inclinado, encostado na quina `rest` = (y, z), com os
    degraus cortados na face de cima (dentes de serra: piso horizontal e espelho vertical).
    Só enfeite: sem colisão.
    """
    d = Vector((0, math.sin(angle), -math.cos(angle)))    # sobe para trás (-z)
    up = Vector((0, math.cos(angle), math.sin(angle)))    # normal da face dos degraus
    c = Vector((x, rest[0], rest[1])) + up * (h / 2)      # eixo do tronco na altura da quina
    foot = c - d * ((c.y - 0.05) / d.y)
    head = c + d * above
    b.beam(S.WOOD, foot, head, w, h)
    a, e = foot + up * (h / 2), head + up * (h / 2)
    side = Vector((w / 2, 0, 0))
    for i in range(steps):
        p, q = a.lerp(e, i / steps), a.lerp(e, (i + 1) / steps)
        k = Vector((x, q.y, p.z))   # quina do degrau
        b.quad(S.WOOD, [p - side, p + side, k + side, k - side], out=(0, 0, 1))    # espelho
        b.quad(S.WOOD, [k - side, k + side, q + side, q - side], out=(0, 1, 0))    # piso
        for s in (1, -1):
            b.quad(S.DARK, [p + side * s, k + side * s, q + side * s], out=(s, 0, 0))


def lathe(b, mat, p0, p1, profile, n, phase=0.0, caps='end'):
    """
    Sólido de revolução de `n` lados em volta do eixo p0 -> p1. `profile` = [(fração do eixo, raio)].
    A textura dá a volta em u e segue o eixo em v. `caps`: 'end', 'both' ou ''.
    """
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    length = d.length
    d.normalize()
    ref = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 0, 1))
    u = d.cross(ref).normalized()
    v = d.cross(u)
    girth = 2 * math.pi * max(r for _, r in profile) / n

    def ring(f, r):
        return [p0 + d * (f * length) + (u * math.cos(a) + v * math.sin(a)) * r
                for a in (phase + 2 * math.pi * i / n for i in range(n))]

    rings = [ring(f, r) for f, r in profile]
    for (f0, _), (f1, _), r0, r1 in zip(profile, profile[1:], rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            mid = (r0[i] + r0[j] + r1[i] + r1[j]) / 4
            axis_pt = p0 + d * (mid - p0).dot(d)
            b.quad(mat, [r0[i], r0[j], r1[j], r1[i]],
                   uvs=[(i * girth / T, f0 * length / T), ((i + 1) * girth / T, f0 * length / T),
                        ((i + 1) * girth / T, f1 * length / T), (i * girth / T, f1 * length / T)],
                   out=mid - axis_pt)
    if caps in ('end', 'both'):
        b.quad(mat, rings[-1], out=d)
    if caps == 'both':
        b.quad(mat, rings[0], out=-d)


BALE_R = 0.23
BALE_H = BALE_R * math.cos(math.radians(22.5))   # do eixo do fardo até uma face


def bale(b, x, y, z, length=0.72):
    """Fardo de arroz (tawara): cilindro de palha deitado, de oito lados, com o eixo em z."""
    lathe(b, S.THATCH, (x, y, z - length / 2), (x, y, z + length / 2), [(0, BALE_R), (1, BALE_R)], 8,
          phase=math.radians(22.5), caps='both')


def barrel(b, x, z, r=0.27, h=0.64):
    """Barril de aduelas, um pouco mais largo em cima, com a tampa rebaixada."""
    lathe(b, S.WOOD, (x, 0, z), (x, h, z), [(0, r * 0.86), (1, r)], 8, phase=math.radians(22.5), caps='')
    lathe(b, S.DARK, (x, h - 0.05, z), (x, h - 0.04, z), [(0, r * 0.98), (1, r * 0.98)], 8,
          phase=math.radians(22.5), caps='end')
    for f in (0.22, 0.74):   # arcos de bambu
        rr = r * (0.86 + 0.14 * f) + 0.012
        lathe(b, S.BAMBOO, (x, h * f, z), (x, h * f + 0.05, z), [(0, rr), (1, rr)], 8, phase=math.radians(22.5), caps='')


def sheaf(b, foot, top):
    """Feixe de palha de arroz em pé: largo na base, amarrado perto do topo, abrindo na ponta."""
    lathe(b, S.THATCH, foot, top, [(0, 0.2), (0.7, 0.07), (1, 0.16)], 5)


def build():
    b = Building('granary')

    # --- estacas, guarda-ratos e vigas do piso ---
    for x in SX:
        for z in SZ:
            stake(b, x, z)
    e = G - 0.05                    # as pontas das vigas aparecem sob a borda da galeria
    under = FLOOR - 0.08            # face de baixo das tábuas do piso
    for x in SX:                    # vigas mestras, cada uma sobre um par de estacas
        b.box(S.DARK, (x - 0.11, UNDER + 0.045, -e), (x + 0.11, under, e), along='z', faces='xXyzZ')
    for z in SZ:                    # travessas sobre as fileiras da frente e de trás
        b.box(S.DARK, (-e, UNDER + 0.075, z - 0.09), (e, under, z + 0.09), along='x', faces='zZyxX')

    # --- piso com a galeria em volta: colisão fina, para sobrar altura embaixo ---
    b.box(S.WOOD, (-G, under, -G), (G, FLOOR, G), along='x')
    b.col_box((-G, UNDER, -G), (G, FLOOR, G))

    body(b)
    door(b)

    # --- telhado de palha, de quatro águas com uma cumeeira curta ---
    roof = b.roof((-TOP, -TOP, TOP, TOP), PLATE, S.ROOF_THATCH, hip=HIP, pitch=PITCH, overhang=EAVE - TOP,
                  gable_mat=S.DARK, gable_inset=0.3, ridge=(0.56, 0.2))
    ridge = roof['ridge_y']
    half = EAVE * (1 - HIP)
    for x in (-half + 0.14, 0.0, half - 0.14):   # travessas que seguram a capa da cumeeira
        b.box(S.DARK, (x - 0.06, ridge - 0.3, -0.5), (x + 0.06, ridge + 0.06, 0.5), along='z', faces='xXzZY')
    # Feixe de bambu amarrado por cima das travessas
    b.box(S.BAMBOO, (-half - 0.3, ridge + 0.06, -0.09), (half + 0.3, ridge + 0.17, 0.09), along='x', faces='xXzZY')

    # --- escada de tronco, encostada na galeria em frente à porta ---
    log_ladder(b, 0.0, (FLOOR, G))

    # --- embaixo, no vão da esquerda: fardos de arroz e feixes de palha atrás, barris na frente ---
    for i in range(3):
        bale(b, -1.3 + 0.43 * i, BALE_H, -0.9)
    for i in range(2):
        bale(b, -1.085 + 0.43 * i, BALE_H + 0.41, -0.9)
    for x, lean in ((-1.3, 0.05), (-0.87, -0.04), (-0.45, 0.06)):
        sheaf(b, (x, 0.04, -1.52), (x + lean, 0.97, -1.34))
    b.col_box((-1.53, 0, -1.72), (-0.21, 0.83, -0.54))
    barrel(b, -1.2, 0.98)
    barrel(b, -0.6, 1.1)
    b.col_box((-1.47, 0, 0.71), (-0.33, 0.64, 1.37))

    # Conferência: altura livre embaixo do piso e na galeria
    eave_under = roof['eave_y'] - S.ROOF_THATCH['thickness']
    print(f'GRANARY piso={FLOOR:.2f} livre_embaixo={UNDER:.2f} galeria={GALLERY:.2f} '
          f'livre_na_galeria={eave_under - FLOOR:.2f} topo_das_paredes={PLATE:.2f} m')
    return b


finish(build(), budget=1000)

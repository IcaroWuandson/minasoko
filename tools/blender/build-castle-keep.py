"""
Torre principal de castelo (tenshu pequeno): base alta de pedra com as faces inclinadas (ishigaki)
e cantos de pedra lavrada; três andares brancos que diminuem para cima (6 x 5, 4 x 3 e 2 x 2 ken),
com saia de tábuas escuras deitadas, seteiras e janelas de treliça com tampa; um telhado de telha
em saia, de cantos levantados, em volta do 1º e do 2º andar (o do 1º com um frontão triangular,
chidori-hafu, no meio de cada face comprida); o 3º andar é um mirante com sacada e guarda-corpo a
toda a volta, erguido num tambor de tábuas, sob um irimoya de cumeeira marcada e telhões nas
pontas. Na face da frente (+z) uma escadaria larga de pedra sobe até a porta dupla de tábuas com
ferragens de bronze, no nível do topo da base (fechada: a Nagi não entra).

Caminho da Nagi (cada patamar de 2,3 a 2,9 m acima do anterior):
  escadaria -> patamar da porta (3,6 m) -> aba da 1ª saia -> aba da 2ª saia -> sacada do mirante
  -> aba do telhado de cima -> cumeeira.
Em cada patamar ela fica do lado de fora da borda de cima, pula, agarra e sobe (da 1ª aba para
cima, por qualquer um dos quatro lados). A base (3,6 m, faces a 80 graus) não se sobe; do patamar
ela anda pela saliência de pedra em volta do 1º andar, debaixo do beiral.

Colisão (limite de 160 triângulos): a base é um prisma reto e cada andar uma caixa; os
telhados usam os sólidos do kit, mas pela função `tiled` daqui, que desenha o telhado curvo sem
colisão e pede ao kit só a colisão de um telhado reto equivalente (aba + um tronco nas saias, dois
no irimoya), que gasta menos. Frontões, guarda-corpo e enfeites não têm colisão.

Rodar:  blender -b -P tools/blender/build-castle-keep.py   (ou: npm run assets:build -- castle-keep)
Gera:   assets-src/castle-keep.blend, frontend/public/assets/models/castle-keep.glb,
        docs/previews/castle-keep.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN
T = S.TILE_M
TH = S.ROOF_TILED['thickness']

BASE_H = 3.6                          # altura da base de pedra (e nível da porta)
LEDGE = 0.3                           # saliência plana de pedra lavrada em volta do 1º andar, no topo da base
BATTER = 0.6                          # quanto cada face da base recua do pé ao topo (80 graus)
# Colisão da base: prisma de faces VERTICAIS, 0,2 m além da quina de cima (e 0,4 m atrás do pé). Com a
# face inclinada na colisão, o controle dá a Nagi por "no chão" encostada nela: pulando contra a base
# ela ficava parada no meio da parede e subia aos pulos (simulado).
COL_OUT = 0.5
BODY1 = (3 * K, 2.5 * K)              # 1º andar, 6 x 5 ken, alinhado ao topo da base
BODY2 = (2 * K, 1.5 * K)              # 2º andar, 4 x 3 ken
BODY3 = (K, K)                        # mirante, 2 x 2 ken
CROWN = (BODY1[0] + LEDGE, BODY1[1] + LEDGE)                      # base no topo: 11,5 x 9,7 m
FOOT = (CROWN[0] + BATTER, CROWN[1] + BATTER)                     # base no pé: 12,7 x 10,9 m
BOARDS1 = 1.1                         # altura da saia de tábuas do 1º andar
BOARDS2 = 0.62                        # idem, 2º andar

# Beirais. De pé numa aba (0,9 m de largura) a Nagi precisa estar do lado de fora da borda de cima.
OV1, OV2, OV3 = 1.0, 1.3, 0.8
BALCONY = 1.4                         # largura da sacada: 0,6 m além do beiral de cima (ela pula dali)
LIP3 = 0.5                            # aba do telhado de cima (mais curta: o telhado é pequeno)
# Degraus da subida: patamar -> aba 1 -> aba 2 -> sacada -> aba 3
STEP1, STEP2, STEP3, STEP4 = 2.75, 2.9, 2.3, 2.75
PITCH = math.radians(28)              # saias
PITCH3 = math.radians(28)             # telhado de cima (mais que isso e a colisão passa de 40 graus depois da aba)
SAG, SAG3 = 0.35, 0.3
HIP3 = 0.5                            # irimoya: quatro águas até metade da subida, empena daí para cima

# Entrada
DOOR_W, DOOR_H = 2.4, 2.1
LAND_W = 3.6                          # largura do patamar e da escadaria
LAND_Z = BODY1[1] + OV1 + 0.95        # o patamar passa do beiral: é dali que ela pula para a 1ª aba
RISE, RUN, NSTEPS = 0.2, 0.28, 18     # 35,5 graus

AXES = {  # lado -> (eixo ao longo da parede, sinal para fora, face escondida de uma caixa encostada)
    'front': ('x', 1, 'z'), 'back': ('x', -1, 'Z'), 'right': ('z', 1, 'x'), 'left': ('z', -1, 'X'),
}


def P(side, body, s, y, d=0.0):
    """Ponto na parede `side` de um corpo de meias medidas `body` = (hx, hz): `s` ao longo, `d` para fora."""
    axis, sign, _ = AXES[side]
    return (s, y, sign * (body[1] + d)) if axis == 'x' else (sign * (body[0] + d), y, s)


def length(side, body):
    """Meio comprimento da parede `side`."""
    return body[0] if AXES[side][0] == 'x' else body[1]


def normal(side):
    axis, sign, _ = AXES[side]
    return (0, 0, sign) if axis == 'x' else (sign, 0, 0)


def side_box(b, mat, side, body, s0, s1, y0, y1, depth, along=None, back=0.0, faces=None):
    """Caixa encostada na parede, saindo `depth` para fora (sem a face de trás)."""
    axis, _, hidden = AXES[side]
    b.box(mat, P(side, body, s0, y0, back), P(side, body, s1, y1, depth), along=along or axis,
          faces=(faces or 'xXyYzZ').replace(hidden, ''))


def span(side, body, s0, s1):
    """Dois pontos de planta sobre a parede (para b.panel)."""
    a, c = P(side, body, s0, 0), P(side, body, s1, 0)
    return (a[0], a[2]), (c[0], c[2])


def plaster(b, side, body, y0, y1):
    """Pano de reboco da parede inteira."""
    h = length(side, body)
    b.quad(S.PLASTER, [P(side, body, -h, y0), P(side, body, h, y0), P(side, body, h, y1), P(side, body, -h, y1)],
           out=normal(side))


def clapboards(b, side, body, y0, y1, rows, s0=None, s1=None, cap=True):
    """Tábuas escuras deitadas e sobrepostas (shitami-ita), de s0 a s1; cada uma sai 4 cm em baixo."""
    h = length(side, body)
    s0, s1 = -h if s0 is None else s0, h if s1 is None else s1
    axis = AXES[side][0]
    n = normal(side)
    rh = (y1 - y0) / rows
    for i in range(rows):
        ya, yb = y0 + i * rh, y0 + (i + 1) * rh
        pts = [P(side, body, s0, ya, 0.05), P(side, body, s1, ya, 0.05), P(side, body, s1, yb, 0.01), P(side, body, s0, yb, 0.01)]
        uvs = [(ya / T, s0 / T), (ya / T, s1 / T), (yb / T, s1 / T), (yb / T, s0 / T)]  # veio deitado
        b.quad(S.DARK, pts, uvs, out=n)
    for s, e in ((s0, -1), (s1, 1)):  # fecha as pontas
        b.quad(S.DARK, [P(side, body, s, y0, 0.0), P(side, body, s, y0, 0.05), P(side, body, s, y1, 0.05), P(side, body, s, y1, 0.0)],
               out=(e, 0, 0) if axis == 'x' else (0, 0, e))
    if cap:  # régua sobre as tábuas
        side_box(b, S.DARK, side, body, s0 - 0.06, s1 + 0.06, y1 - 0.02, y1 + 0.1, 0.07)


def loophole(b, side, body, s, y, w=0.2, h=0.34):
    """Seteira: moldura grossa de reboco com o vão escuro recuado."""
    side_box(b, S.PLASTER, side, body, s - w / 2 - 0.1, s + w / 2 + 0.1, y - 0.1, y + h + 0.1, 0.07)
    b.quad(S.DARK, [P(side, body, s - w / 2, y, 0.082), P(side, body, s + w / 2, y, 0.082),
                    P(side, body, s + w / 2, y + h, 0.082), P(side, body, s - w / 2, y + h, 0.082)], out=normal(side))


def window(b, side, body, s, y0, w, h, flap=True):
    """Janela de treliça numa moldura escura; `flap`: tampa de tábuas aberta para cima, em duas escoras."""
    s0, s1, y1 = s - w / 2, s + w / 2, y0 + h
    side_box(b, S.DARK, side, body, s0 - 0.09, s1 + 0.09, y0 - 0.09, y1 + 0.09, 0.08)
    b.panel(*span(side, body, s0, s1), y0, y1, 'lattice', offset=0.092)
    if not flap:
        return
    reach = min(0.8, h + 0.1)
    b.beam(S.WOOD, P(side, body, s, y1 + 0.1, 0.1), P(side, body, s, y1 - 0.28, 0.1 + reach), w + 0.24, 0.045)
    for e in (-1, 1):
        sp = s + e * (w / 2 + 0.02)
        b.beam(S.DARK, P(side, body, sp, y0 - 0.05, 0.08), P(side, body, sp, y1 - 0.32, reach), 0.04, 0.04, ends=False, bottom=False)


def roof_collision(b, rect, plate_y, **over):
    """
    Só a colisão de um telhado do kit (aba + troncos convexos): chama `b.roof` com a malha desviada
    para fora da construção. Nada é escrito direto em `b.col`, e o telhado não entra no relatório.
    """
    parts, roofs = b.parts, b.roofs
    b.parts, b.roofs = {}, []
    try:
        return b.roof(rect, plate_y, S.ROOF_TILED, sag=0.0, lift=0.0, **over)
    finally:
        b.parts, b.roofs = parts, roofs


def tiled(b, rect, lip_y, overhang, pitch, sag, hip=1.0, cut=None, lip=0.9, hip_col=1.0, **over):
    """
    Telhado de telha do kit com a aba de colisão na altura `lip_y` (o topo da parede sai daí).
    A malha é a do kit, curva (`sag`), sem colisão. A colisão também é a do kit (`roof`), mas a de
    um telhado RETO e sem corte que passa pela aba e pelo fim do telhado curvo (`roof_collision`):
    aba + um tronco só nas saias (18 triângulos em vez de 30) e dois no irimoya.
    `hip_col`: hip do telhado de colisão (1 = quatro águas, um tronco só; num irimoya, o mesmo
    `hip` do desenho dá dois troncos, com as águas das pontas e a cumeeira no lugar).
    Devolve o dict de `roof` com lip_y = aba de colisão, mais `y(t)` (perfil desenhado) e `slope`.
    """
    x0, z0, x1, z1 = rect
    ez = min(x1 - x0, z1 - z0) / 2 + overhang
    rise = math.tan(pitch) * ez
    tw = overhang / ez
    tl = min(lip, ez * 0.6) / ez

    def prof(t):
        return rise * ((1 - sag) * t + sag * t * t)

    plate = lip_y - TH + prof(tw) - prof(tl / 2)
    info = b.roof(rect, plate, S.ROOF_TILED, hip=hip, cut=cut, overhang=overhang, pitch=pitch, sag=sag, lip=lip,
                  col=False, **over)

    # Telhado reto de colisão: mesma aba, e a água chega à altura do telhado desenhado em t_fit
    t_fit = 1.0 if cut is None else cut
    if tl + 0.08 < hip_col < 0.92:     # irimoya: dois troncos, que seguem a reta do telhado de colisão
        rise_col = (info['eave_y'] + prof(t_fit) - lip_y) / (t_fit - tl / 2)
        grade = rise_col * (hip_col - tl / 2) / (hip_col - tl)   # o 1º tronco nasce na aba, mais baixa
    else:                              # um tronco só, da aba ao fim
        grade = (info['eave_y'] + prof(t_fit) - lip_y) / (t_fit - tl)
        rise_col = grade * (1 - tl) / (1 - tl / 2)
    plate_col = lip_y - rise_col * tl / 2 - TH + rise_col * tw
    col = roof_collision(b, rect, plate_col, hip=hip_col, overhang=overhang, pitch=math.atan(rise_col / ez), lip=lip,
                         axis=info['axis'])
    info['lip_y'] = col['lip_y']
    info['y'] = lambda t: info['eave_y'] + prof(t)
    info['ez'] = ez
    info['slope'] = math.degrees(math.atan(grade / ez))
    return info


def stone_base(b):
    """Base em tronco de pirâmide, com fiadas alternadas de pedra lavrada nos cantos (sangi-zumi)."""
    def body(y):
        f = y / BASE_H
        return (FOOT[0] + (CROWN[0] - FOOT[0]) * f, FOOT[1] + (CROWN[1] - FOOT[1]) * f)

    courses = 5
    ch = BASE_H / courses
    for side in AXES:
        n = normal(side)
        lf, lt, lb = length(side, FOOT), length(side, CROWN), length(side, BODY1)
        b.quad(S.STONE, [P(side, FOOT, -lf, 0), P(side, FOOT, lf, 0), P(side, CROWN, lt, BASE_H), P(side, CROWN, -lt, BASE_H)],
               out=n)
        # capa de pedra lavrada: a saliência plana em volta do 1º andar
        b.quad(S.GRANITE, [P(side, CROWN, -lt, BASE_H), P(side, CROWN, lt, BASE_H), P(side, BODY1, lb, BASE_H), P(side, BODY1, -lb, BASE_H)],
               out=(0, 1, 0))
        parity = 0 if AXES[side][0] == 'x' else 1
        for i in range(courses):
            y0, y1 = i * ch, (i + 1) * ch
            w = 1.15 if (i + parity) % 2 == 0 else 0.6
            b0, b1 = body(y0), body(y1)
            l0, l1 = length(side, b0), length(side, b1)
            for e in (1, -1):
                pts = [P(side, b0, e * l0, y0, 0.03), P(side, b0, e * (l0 - w), y0, 0.03),
                       P(side, b1, e * (l1 - w), y1, 0.03), P(side, b1, e * l1, y1, 0.03)]
                b.quad(S.GRANITE, pts, out=n)
    hx, hz = BODY1[0] + COL_OUT, BODY1[1] + COL_OUT
    b.col_prism([(-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz)], 0.0, BASE_H)


def entrance(b):
    """Escadaria de pedra com patamar, e a porta dupla de tábuas com ferragens de bronze."""
    hz, y = BODY1[1], BASE_H
    w = LAND_W / 2
    # patamar (as laterais nascem dentro da face inclinada da base) e escadaria
    z0 = CROWN[1]
    b.box(S.STONE, (-w, 0, z0), (w, y - 0.14, LAND_Z), faces='xXZ')
    b.box(S.GRANITE, (-w - 0.06, y - 0.14, z0), (w + 0.06, y, LAND_Z + 0.04), along='x', faces='xXyYZ')
    b.col_box((-w, 0, z0), (w, y, LAND_Z))
    b.steps((0, y - 0.0, LAND_Z), '+z', LAND_W, rise=RISE, run=RUN, mat=S.STONE)
    run = NSTEPS * RUN
    for e in (-1, 1):   # guias de pedra lavrada ao longo da escadaria
        x = e * (w + 0.08)
        b.beam(S.GRANITE, (x, y - 0.02, LAND_Z), (x, RISE - 0.02, LAND_Z + run - RUN), 0.3, 0.36, bottom=False)
        b.box(S.GRANITE, (x - 0.2, 0, LAND_Z + run - RUN - 0.1), (x + 0.2, 0.55, LAND_Z + run + 0.3), faces='xXzZY')

    # porta: duas folhas de tábuas, batente escuro, verga com ponteiras de bronze, soleira de pedra
    d, top = DOOR_W / 2, y + DOOR_H
    b.panel((-d, hz), (d, hz), y + 0.06, top, 'door', panels=2, offset=0.06)
    for e in (-1, 1):
        x0, x1 = sorted((e * d, e * (d + 0.2)))
        b.box(S.DARK, (x0, y, hz), (x1, top, hz + 0.14), faces='xXZ')
    b.box(S.DARK, (-d - 0.34, top, hz), (d + 0.34, top + 0.22, hz + 0.18), along='x', faces='xXyYZ')
    for e in (-1, 1):
        x0, x1 = sorted((e * (d + 0.3), e * (d + 0.42)))
        b.box(S.BRONZE, (x0, top - 0.03, hz), (x1, top + 0.25, hz + 0.21), faces='xXyYZ')     # ponteira da verga
        x0, x1 = sorted((e * 0.07, e * 0.25))
        b.box(S.BRONZE, (x0, y + 0.95, hz + 0.06), (x1, y + 1.17, hz + 0.11), faces='xXyYZ')  # espelho da argola
        for yy in (y + 0.32, y + 1.72):                                                       # cravos grandes
            b.box(S.BRONZE, (e * 0.7 - 0.06, yy, hz + 0.06), (e * 0.7 + 0.06, yy + 0.12, hz + 0.1), faces='xXyYZ')
    b.box(S.BRONZE, (-0.035, y + 0.06, hz + 0.06), (0.035, top, hz + 0.095), faces='xXZ')     # batedor central
    b.box(S.GRANITE, (-d - 0.2, y, hz), (d + 0.2, y + 0.06, hz + 0.3), along='x', faces='xXYZ')


def chidori_hafu(b, roof, sign):
    """
    Frontão triangular (chidori-hafu) no meio da água `sign` (+1 frente, -1 fundos) da 1ª saia:
    duas aguinhas, a empena de reboco com respiro e a cumeeirinha, que morre na parede do 2º andar.
    Sem colisão (a Nagi atravessa andando pela saia). Fica atrás da aba, que continua livre.
    """
    ez, y = roof['ez'], roof['y']
    tf, w, height, out, th = 0.2, 1.7, 1.0, 0.18, 0.12
    zf, yb = ez * (1 - tf), y(tf) - 0.05
    ya = yb + height
    tb = tf
    while tb < roof['cut'] and y(tb) < ya + 0.04:   # onde a cumeeirinha encontra a água (ou a parede)
        tb += 0.01
    zb = ez * (1 - tb)

    def Q(x, yy, z):
        return (x, yy, sign * z)

    front = (0, 0, sign)
    for e in (1, -1):
        slope = math.hypot(w, height)
        b.quad(S.KAWARA, [Q(0, ya, zf + out), Q(e * w, yb, zf + out), Q(e * w, yb, zf - 0.25), Q(0, ya, zb)],
               [(zf + out, slope), (zf + out, 0), (zf - 0.25, 0), (zb, slope)], out=(e * 0.5, 1, 0))
        b.quad(S.DARK, [Q(0, ya - th, zf + out), Q(e * w, yb - th, zf + out), Q(e * w, yb - th, zf), Q(0, ya - th, zf)],
               out=(-e * 0.5, -1, 0))
        b.quad(S.KAWARA, [Q(0, ya, zf + out), Q(e * w, yb, zf + out), Q(e * w, yb - th, zf + out), Q(0, ya - th, zf + out)],
               out=front)
    b.quad(S.PLASTER, [Q(-w, yb - th, zf), Q(w, yb - th, zf), Q(0, ya - th, zf)], out=front)
    z0, z1 = sorted((sign * zf, sign * (zf + 0.03)))
    b.box(S.DARK, (-0.2, yb + 0.16, z0), (0.2, yb + 0.48, z1), faces='xXyYzZ')            # respiro da empena
    z0, z1 = sorted((sign * (zb - 0.05), sign * (zf + out + 0.04)))
    b.box(S.KAWARA, (-0.11, ya - 0.04, z0), (0.11, ya + 0.12, z1), along='z', faces='xXYzZ')   # cumeeirinha
    z0, z1 = sorted((sign * (zf + out + 0.04), sign * (zf + out + 0.13)))
    b.box(S.KAWARA, (-0.16, ya - 0.22, z0), (0.16, ya + 0.22, z1), faces='xXyYzZ')         # telhão


def balcony(b, y):
    """Sacada do mirante: mísulas em degrau, laje de tábuas e guarda-corpo (enfeite, sem colisão)."""
    h = BODY3[0]
    r = h + BALCONY
    for half, y0, y1 in ((h + 0.3, y - 0.56, y - 0.34), (h + 0.75, y - 0.34, y - 0.12)):
        b.box(S.DARK, (-half, y0, -half), (half, y1, half), along='x', faces='xXzZy')
    b.box(S.WOOD, (-r, y - 0.12, -r), (r, y, r), along='x', faces='xXzZyY')
    b.col_box((-r, y - 0.34, -r), (r, y, r))
    # guarda-corpo: pilaretes nos cantos e a cada ~2 m, corrimão e travessa que passam dos cantos
    e, top = r - 0.07, 0.85
    mids = [e * f for f in (-0.34, 0.34)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.post(sx * e, sz * e, y, y + top + 0.08, size=0.1, col=False)
        for m in mids:
            b.post(m, sx * e, y, y + top, size=0.07, col=False)
            b.post(sx * e, m, y, y + top, size=0.07, col=False)
        for hgt, sec in ((top, 0.08), (top * 0.45, 0.05)):
            b.beam(S.DARK, (-e - 0.14, y + hgt, sx * e), (e + 0.14, y + hgt, sx * e), sec, sec)
            b.beam(S.DARK, (sx * e, y + hgt, -e - 0.14), (sx * e, y + hgt, e + 0.14), sec, sec)


def build():
    b = Building('castle-keep')
    stone_base(b)
    entrance(b)

    # ---------- alturas: cada aba fica um degrau de subida acima do patamar anterior ----------
    lip1 = BASE_H + STEP1
    lip2 = lip1 + STEP2
    deck = lip2 + STEP3
    lip3 = deck + STEP4

    # ---------- 1ª saia (com os frontões) e 1º andar ----------
    rect1 = (-BODY1[0], -BODY1[1], BODY1[0], BODY1[1])
    ez1 = BODY1[1] + OV1
    cut1 = 1 - BODY2[1] / ez1
    roof1 = tiled(b, rect1, lip1, OV1, PITCH, SAG, cut=cut1, lift=0.45, corner_span=2.2)
    roof1['cut'] = cut1
    plate1, y2 = roof1['plate_y'], roof1['ridge_y']
    for sign in (1, -1):
        chidori_hafu(b, roof1, sign)

    boards = BASE_H + BOARDS1
    door = DOOR_W / 2 + 0.2
    for side in AXES:
        if side == 'front':   # as tábuas param no batente da porta
            clapboards(b, side, BODY1, BASE_H, boards, 4, s1=-door)
            clapboards(b, side, BODY1, BASE_H, boards, 4, s0=door)
        else:
            clapboards(b, side, BODY1, BASE_H, boards, 4)
        plaster(b, side, BODY1, boards, plate1)
    b.col_box((-BODY1[0], BASE_H, -BODY1[1]), (BODY1[0], plate1, BODY1[1]))
    slit = boards + 0.42
    win = boards + 0.34
    for side, slits, wins in (('front', (-4.55, -2.2, 2.2, 4.55), (-3.4, 3.4)),
                              ('back', (-4.55, -1.82, 1.82, 4.55), (-3.2, 0.0, 3.2)),
                              ('right', (-3.64, 3.64), (-1.82, 1.82)),
                              ('left', (-3.64, 3.64), (-1.82, 1.82))):
        for s in slits:
            loophole(b, side, BODY1, s, slit)
        for s in wins:
            window(b, side, BODY1, s, win, 1.3, 0.72)

    # ---------- 2ª saia e 2º andar ----------
    rect2 = (-BODY2[0], -BODY2[1], BODY2[0], BODY2[1])
    ez2 = BODY2[1] + OV2
    cut2 = 1 - BODY3[1] / ez2
    roof2 = tiled(b, rect2, lip2, OV2, PITCH, SAG, cut=cut2, lift=0.45, corner_span=1.9)
    plate2, y3 = roof2['plate_y'], roof2['ridge_y']
    boards = y2 + BOARDS2
    for side in AXES:
        clapboards(b, side, BODY2, y2 - 0.08, boards, 3)
        plaster(b, side, BODY2, boards, plate2)
        long = AXES[side][0] == 'x'
        for s in ((-2.6, 2.6) if long else (-1.9, 1.9)):
            loophole(b, side, BODY2, s, boards + 0.3)
        for s in ((-1.2, 1.2) if long else (0.0,)):
            window(b, side, BODY2, s, boards + 0.26, 1.1, 0.56, flap=False)
    b.col_box((-BODY2[0], y2, -BODY2[1]), (BODY2[0], plate2, BODY2[1]))

    # ---------- tambor de tábuas sob a sacada ----------
    h3 = BODY3[0]
    for side in AXES:
        clapboards(b, side, BODY3, y3 - 0.08, deck - 0.5, 3, cap=False)
    # a saia de 4 x 3 ken acaba mais larga (em x) que o tambor: duas aguinhas fecham a sobra
    hx_cut = BODY2[0] + OV2 - ez2 * cut2
    for e in (1, -1):
        b.quad(S.KAWARA, [(e * hx_cut, y3, -h3), (e * hx_cut, y3, h3), (e * h3, y3 + 0.5, h3), (e * h3, y3 + 0.5, -h3)],
               out=(e * 0.5, 1, 0))
        for zs in (1, -1):
            b.quad(S.DARK, [(e * hx_cut, y3, zs * h3), (e * h3, y3, zs * h3), (e * h3, y3 + 0.5, zs * h3)], out=(0, 0, zs))

    # ---------- mirante: sacada, estrutura aparente, treliças ----------
    balcony(b, deck)
    rect3 = (-h3, -h3, h3, h3)
    roof3 = tiled(b, rect3, lip3, OV3, PITCH3, SAG3, hip=HIP3, lip=LIP3, hip_col=HIP3,
                  axis='x', lift=0.4, corner_span=(h3 + OV3) * 0.42, ridge=(0.36, 0.36), gable_inset=0.35)
    plate3 = roof3['plate_y']
    bays = b.frame(rect3, deck, plate3, 2, 2, col=False)
    b.col_box((-h3, y3, -h3), (h3, plate3, h3))   # tambor + mirante
    for side in bays.values():
        for a, c in side:
            b.wall(a, c, deck + S.BEAM, plate3 - S.BEAM * 1.3, S.PLASTER)
            inset = (c[0] - a[0]) * 0.16, (c[1] - a[1]) * 0.16
            b.panel((a[0] + inset[0], a[1] + inset[1]), (c[0] - inset[0], c[1] - inset[1]), deck + 0.85, deck + 1.95, 'lattice')

    # ---------- cumeeira: capa e telhões nas pontas ----------
    ry = roof3['ridge_y']
    rx = (h3 + OV3) * (1 - HIP3) + 0.12
    b.box(S.KAWARA, (-rx - 0.04, ry, -0.1), (rx + 0.04, ry + 0.09, 0.1), along='x', faces='xXzZY')
    for e in (1, -1):
        x0, x1 = sorted((e * rx, e * (rx + 0.14)))
        b.box(S.KAWARA, (x0, ry - 0.66, -0.32), (x1, ry + 0.02, 0.32), faces='xXyYzZ')
        b.box(S.KAWARA, (x0, ry + 0.02, -0.18), (x1, ry + 0.34, 0.18), faces='xXYzZ')
        gx = e * (rx - 0.12 - 0.35)   # respiro de treliça na empena
        b.panel((gx, -0.3), (gx, 0.3), ry - 1.0, ry - 0.5, 'lattice')

    print(f'CASTLE_KEEP patamares: porta={BASE_H:.2f} aba1={roof1["lip_y"]:.2f} aba2={roof2["lip_y"]:.2f} '
          f'sacada={deck:.2f} aba3={roof3["lip_y"]:.2f} cumeeira={ry:.2f} m | topo das paredes: {plate1:.2f} {plate2:.2f} '
          f'{plate3:.2f} | pisos: {y2:.2f} {y3:.2f} | colisao dos telhados: {roof1["slope"]:.1f} {roof2["slope"]:.1f} '
          f'{roof3["slope"]:.1f} graus')
    return b


finish(build(), budget=2500)

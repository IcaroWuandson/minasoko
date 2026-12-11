"""
Quiosque à beira do lago (azumaya): abrigo aberto de descanso, de 2 x 2 ken. Piso de tábuas sobre
uma base de pedra, quatro pilares de madeira escura, vigas cruzadas com mísulas nos cantos, banco
corrido com encosto de ripas em três faces (a da frente, +z, é a entrada) e um telhado em pirâmide
de lascas de madeira, de beiral largo e cantos levantados, com um remate de bronze no topo.
Detalhes: lanterna de papel pendurada na viga da direita, mesinha baixa com tabuleiro de jogo e
duas tigelas de pedras no centro, pedra de degrau na entrada.

Por onde a Nagi anda:
  - entra andando pela frente (a pedra de degrau tem colisão em rampa, porque fica debaixo do
    beiral), anda no piso e passa por cima da mesinha (0,25 m);
  - sobe nos bancos pulando (0,45 m): dá para ficar em pé neles porque a colisão do telhado é oca
    (ver `roof_collision`); o encosto e o beiral seguram quem está em pé no banco;
  - de fora, por qualquer lado, pula, se pendura na aba do beiral, sobe e anda até o remate.

Rodar:  blender -b -P tools/blender/build-pavilion.py   (ou: npm run assets:build -- pavilion)
Gera:   assets-src/pavilion.blend, frontend/public/assets/models/pavilion.glb,
        docs/previews/pavilion.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import FASCIA, Building, finish  # noqa: E402

T = S.TILE_M
K = S.KEN                    # do centro ao eixo dos pilares (planta de 2 x 2 ken)
FLOOR = S.FLOOR_H            # topo do piso
DECK = K + 0.13              # meia largura do piso (passa um pouco dos pilares)
POST = 0.18
PLATE = 3.01                 # topo das vigas: a aba do beiral fica a 2,95 m (ela alcança até 3,0 m) e,
                             # por dentro, sobra altura para pular para cima do banco
BEAM_H = 0.2                 # altura das vigas do topo
BEAM_EXT = 0.34              # quanto as pontas das vigas passam do eixo dos pilares
LIP = 0.9                    # largura da aba plana de colisão no beiral: vem até a linha dos pilares, e é
                             # ela que segura quem está em pé no banco (o encosto não tem colisão própria)
ROOF = dict(S.ROOF_SHINGLE, pitch=math.radians(28), overhang=0.9, lift=0.42, lip=LIP)

SEAT = FLOOR + 0.45          # topo do assento
SEAT_IN = K - 0.56           # frente do assento (distância do centro)
SEAT_OUT = K - 0.04          # fundo do assento, encostado nas ripas
RAIL = FLOOR + 0.88          # topo do encosto
STEP_W, STEP_D, STEP_H = 2.6, 0.45, 0.18   # pedra de degrau da entrada
TABLE = (0.24, 0.38, 0.25)   # mesinha: meia largura (x), meio comprimento (z) e altura
LANTERN = (K, 0.95)          # lanterna, pendurada na viga da direita, sobre o banco


def lathe(b, mat, x, z, profile, sides=6):
    """Sólido de revolução facetado em torno do eixo vertical em (x, z). `profile` = [(raio, y), ...]."""
    def ring(r, y):
        return [(x + r * math.cos(2 * math.pi * (i + 0.5) / sides), y, z + r * math.sin(2 * math.pi * (i + 0.5) / sides))
                for i in range(sides)]

    v = 0.0
    for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
        lo, hi = ring(r0, y0), ring(r1, y1)
        slant = math.hypot(r1 - r0, y1 - y0)
        w = 2 * max(r0, r1) * math.sin(math.pi / sides) / T
        for i in range(sides):
            j = (i + 1) % sides
            mid = 2 * math.pi * (i + 1) / sides
            out = (math.cos(mid) * (y1 - y0), r0 - r1, math.sin(mid) * (y1 - y0))
            uvs = [(i * w, v / T), ((i + 1) * w, v / T), ((i + 1) * w, (v + slant) / T), (i * w, (v + slant) / T)]
            b.quad(mat, [lo[i], lo[j], hi[j], hi[i]], uvs, out)
        v += slant


def col_only(b, make):
    """
    Roda `make()` (uma peça do kit que emite malha visível e colisão) e fica só com a colisão:
    a malha visível criada por ela é descartada. (O kit não tem um sólido de colisão em pirâmide.)
    """
    before = {mat: (len(mb.verts), len(mb.faces)) for mat, mb in b.parts.items()}
    roofs = len(b.roofs)
    make()
    for mat in list(b.parts):
        if mat not in before:
            del b.parts[mat]
            continue
        mb = b.parts[mat]
        nv, nf = before[mat]
        del mb.verts[nv:], mb.weights[nv:], mb.faces[nf:], mb.uvs[nf:], mb.smooth[nf:]
    del b.roofs[roofs:]


def base_and_floor(b):
    """Base de pedra recuada, piso de tábuas e a pedra de degrau da entrada (colisão em rampa)."""
    r = K + 0.02
    b.box(S.STONE, (-r, 0, -r), (r, FLOOR - 0.1, r), faces='xXzZ')
    b.deck((-DECK, -DECK, DECK, DECK), y=FLOOR, along='z', supports=False)
    b.box(S.GRANITE, (-STEP_W / 2, 0, DECK), (STEP_W / 2, STEP_H, DECK + STEP_D), along='x', faces='xXZY')
    # Debaixo do beiral ela não sobe degrau sozinha: rampa em toda a largura da entrada
    b.col_ramp((0, FLOOR, DECK), '+z', STEP_W + 0.4, 0.75)


def structure(b):
    """Pilares de canto, vigas cruzadas no topo (as pontas passam dos pilares) e mísulas."""
    s = POST / 2
    for sx in (1, -1):
        for sz in (1, -1):
            b.post(sx * K, sz * K, FLOOR, PLATE - BEAM_H, size=POST, col=False)
    # Colisão só nos pilares da frente: os de trás ficam atrás do banco e debaixo da aba do beiral
    for sx in (1, -1):
        b.col_box((sx * K - s, 0, K - s), (sx * K + s, PLATE, K + s))
    y0, e, w, drop = PLATE - BEAM_H, K + BEAM_EXT, 0.07, 0.03
    for sgn in (1, -1):
        # as que correm em z ficam 3 cm abaixo das que correm em x (encaixe; as faces não coincidem)
        b.box(S.DARK, (-e, y0, sgn * K - w), (e, PLATE, sgn * K + w), along='x', faces='xXzZy')
        b.box(S.DARK, (sgn * K - w, y0 - drop, -e), (sgn * K + w, PLATE - drop, e), along='z', faces='xXzZy')
    # Mísulas: um braço curto debaixo de cada viga, de cada lado do canto
    arm, h, t = 0.46, 0.1, 0.05
    for sx in (1, -1):
        for sz in (1, -1):
            xa, xb = sorted((sx * (K - s), sx * (K - s - arm)))
            b.box(S.DARK, (xa, y0 - h, sz * K - t), (xb, y0, sz * K + t), along='x',
                  faces='zZy' + ('x' if sx > 0 else 'X'))
            za, zb = sorted((sz * (K - s), sz * (K - s - arm)))
            b.box(S.DARK, (sx * K - t, y0 - drop - h, za), (sx * K + t, y0 - drop, zb), along='z',
                  faces='xXy' + ('z' if sz > 0 else 'Z'))


def benches(b):
    """Banco corrido em três faces (trás e lados), com encosto baixo de ripas entre os pilares."""
    th = 0.06
    a, o, front = SEAT_IN, SEAT_OUT, K - POST / 2
    # Assentos: o de trás vai de lado a lado; os dos lados vêm dele até os pilares da frente
    b.box(S.WOOD, (-o, SEAT - th, -o), (o, SEAT, -a), along='x', faces='yYZ')
    for sx in (1, -1):
        xa, xb = sorted((sx * a, sx * o))
        b.box(S.WOOD, (xa, SEAT - th, -a), (xb, SEAT, front), along='z', faces='yYZ' + ('x' if sx > 0 else 'X'))
    # Pés em tábua
    for x in (-0.95, 0.95):
        b.box(S.DARK, (x - 0.03, FLOOR, -o + 0.04), (x + 0.03, SEAT - th, -a - 0.05), faces='xXZ')
    for sx in (1, -1):
        xa, xb = sorted((sx * (a + 0.05), sx * (o - 0.04)))
        for z in (-0.55, 0.55, front - 0.1):
            b.box(S.DARK, (xa, FLOOR, z - 0.03), (xb, SEAT - th, z + 0.03), faces='zZ' + ('x' if sx > 0 else 'X'))
    # Encosto: travessa de cima e ripas em pé (vistas dos dois lados), do assento para cima
    r = K - POST / 2
    slats = [-r + (2 * r) * (i + 0.5) / 9 for i in range(9)]
    y_low = SEAT - th
    for axis, sgn in (('z', -1), ('x', 1), ('x', -1)):
        def P(u, y, d):
            """Ponto na face: u ao longo dela, d para fora do eixo dos pilares."""
            return (u, y, sgn * (K + d)) if axis == 'z' else (sgn * (K + d), y, u)

        def bar(u0, u1, y0, y1, half, faces):
            lo, hi = P(u0, y0, -half), P(u1, y1, half)
            b.box(S.DARK, lo, hi, along='x' if axis == 'z' else 'z', faces=faces)

        side = 'zZ' if axis == 'z' else 'xX'
        bar(-r, r, RAIL - 0.07, RAIL, 0.035, side + 'yY')
        for u in slats:
            bar(u - 0.035, u + 0.035, y_low, RAIL - 0.07, 0.012, side)
    # Colisão: um bloco por banco, do piso ao assento, até a face de fora do encosto
    b.col_box((-K - 0.04, FLOOR - 0.1, -K - 0.04), (K + 0.04, SEAT, -a))
    for sx in (1, -1):
        xa, xb = sorted((sx * a, sx * (K + 0.04)))
        b.col_box((xa, FLOOR - 0.1, -a), (xb, SEAT, front))


def roof_collision(b, roof):
    """
    Colisão oca do telhado. A do kit é uma laje do tamanho da planta inteira, com 0,45 m de altura:
    debaixo dela a Nagi não caberia em pé em cima do banco. Aqui a aba plana do beiral é um anel de
    quatro caixas (mesma altura e mesmo topo da aba do kit) e, do anel para cima, uma pirâmide.
    """
    ex = roof['half'][0]
    lip, inner = roof['lip_y'], roof['half'][0] - LIP
    b.col_box((-ex, lip - FASCIA, inner), (ex, lip, ex))
    b.col_box((-ex, lip - FASCIA, -ex), (ex, lip, -inner))
    b.col_box((inner, lip - FASCIA, -inner), (ex, lip, inner))
    b.col_box((-ex, lip - FASCIA, -inner), (-inner, lip, inner))
    # Pirâmide: um roof() reto, sem aba, com a borda na altura do anel e o bico no topo das lascas;
    # só a colisão dele fica (pirâmide + uma laje fina por baixo). A laje é fina de propósito: com o
    # teto de colisão 6 cm mais baixo ela já não subia andando na mesinha (falta folga sobre a cabeça)
    over, th = 0.5, 0.04
    tan = (roof['ridge_y'] - lip) / inner
    plate = lip - th + tan * over
    side = inner - over
    col_only(b, lambda: b.roof((-side, -side, side, side), plate, S.ROOF_BOARD, hip=1.0, pitch=math.atan(tan),
                               sag=0.0, lift=0.0, overhang=over, thickness=th, lip=0.0, hip_ridges=False))
    return lip - th, math.degrees(math.atan(tan))


def roof_and_ceiling(b):
    """Telhado em pirâmide de lascas, forro escuro por baixo, caibros de canto e o remate de bronze."""
    roof = b.roof((-K, -K, K, K), PLATE, ROOF, hip=1.0, col=False)
    top = roof['ridge_y']                      # bico das lascas
    peak = top - ROOF['thickness']             # face de baixo das lascas no bico
    # Forro: quatro panos da linha das vigas até o bico (o kit só fecha os beirais)
    corners = [(-K, PLATE, K), (K, PLATE, K), (K, PLATE, -K), (-K, PLATE, -K)]
    for p, q in zip(corners, corners[1:] + corners[:1]):
        b.quad(S.DARK, [p, q, (0, peak, 0)], out=(0, -1, 0))
    # Caibros de canto, por baixo do forro, e o pendural do meio
    for sx in (1, -1):
        for sz in (1, -1):
            b.beam(S.WOOD, (sx * (K - 0.05), PLATE - 0.07, sz * (K - 0.05)), (sx * 0.05, peak - 0.1, sz * 0.05),
                   0.09, 0.1, ends=False)
    b.box(S.DARK, (-0.07, peak - 0.42, -0.07), (0.07, peak - 0.02, 0.07), faces='xXzZy')

    # Remate: base de madeira sobre o bico, gola e a gota de bronze
    b.box(S.DARK, (-0.27, top - 0.2, -0.27), (0.27, top + 0.05, 0.27), along='x', faces='xXzZY')
    b.box(S.WOOD, (-0.17, top + 0.05, -0.17), (0.17, top + 0.13, 0.17), along='x', faces='xXzZY')
    y = top + 0.13
    lathe(b, S.BRONZE, 0, 0, [(0.07, y), (0.16, y + 0.07), (0.18, y + 0.17), (0.11, y + 0.3), (0.035, y + 0.42),
                              (0.0, y + 0.5)])
    return roof


def lantern(b):
    """Lanterna de papel pendurada na viga da direita, sobre o banco (fora do caminho dela)."""
    x, z = LANTERN
    hang = PLATE - BEAM_H - 0.03
    r, ya, yb = 0.13, hang - 0.52, hang - 0.14
    b.beam(S.THATCH, (x, hang, z), (x, yb + 0.04, z), 0.025, 0.025, ends=False)
    corners = [(x - r, z + r), (x + r, z + r), (x + r, z - r), (x - r, z - r)]
    outs = [(0, 0, 1), (1, 0, 0), (0, 0, -1), (-1, 0, 0)]
    for (p, q), out in zip(zip(corners, corners[1:] + corners[:1]), outs):
        # só os quadros de papel do shoji (sem a saia de madeira do painel)
        b.quad(S.PANELS, [(p[0], ya, p[1]), (q[0], ya, q[1]), (q[0], yb, q[1]), (p[0], yb, p[1])],
               [(0.03, 0.26), (0.5, 0.26), (0.5, 0.97), (0.03, 0.97)], out, rect=S.PANEL['shoji'])
    e = r + 0.035
    b.box(S.DARK, (x - e, yb, z - e), (x + e, yb + 0.04, z + e), along='x')
    b.box(S.DARK, (x - e, ya - 0.04, z - e), (x + e, ya, z + e), along='x')


def table(b):
    """Mesinha baixa no centro, com um tabuleiro de jogo e duas tigelas de pedras."""
    hx, hz, h = TABLE
    top = FLOOR + h
    b.box(S.DARK, (-hx, top - 0.04, -hz), (hx, top, hz), along='z')
    for z in (-hz + 0.08, hz - 0.08):
        b.box(S.DARK, (-hx + 0.04, FLOOR, z - 0.025), (hx - 0.04, top - 0.04, z + 0.025), faces='xXzZ')
    # Tabuleiro (as tábuas claras dão as linhas) e as tigelas
    b.box(S.WOOD, (-0.17, top, -0.19), (0.17, top + 0.07, 0.15), along='z', faces='xXzZY')
    for cx, cz, mat in ((-0.12, 0.28, S.GRANITE), (0.13, -0.3, S.DARK)):
        b.box(mat, (cx - 0.05, top, cz - 0.05), (cx + 0.05, top + 0.06, cz + 0.05), faces='xXzZY')
    b.col_box((-hx, FLOOR - 0.1, -hz), (hx, top, hz))


def build():
    b = Building('pavilion')
    base_and_floor(b)
    structure(b)
    benches(b)
    roof = roof_and_ceiling(b)
    ceiling, slope = roof_collision(b, roof)
    lantern(b)
    table(b)

    # Conferência das medidas de jogo
    lip = roof['lip_y']
    assert S.EAVE_GRAB[0] <= lip <= S.EAVE_GRAB[1], f'aba de colisão fora do alcance: {lip:.2f}'
    assert lip - FASCIA - FLOOR >= 1.85, 'bate a cabeça no beiral ao andar no piso'
    assert ceiling - SEAT >= 1.9, 'não cabe em pé em cima do banco'
    assert ceiling - FLOOR - TABLE[2] >= 2.18, 'sem folga sobre a cabeça para subir andando na mesinha'
    assert slope <= S.SLOPE_MAX - 3, f'pirâmide de colisão íngreme demais: {slope:.1f} graus'
    print(f'PAVILION jogo: aba={lip:.2f} livre_sob_a_aba_no_piso={lip - FASCIA - FLOOR:.2f} '
          f'livre_em_cima_do_banco={ceiling - SEAT:.2f} inclinacao_da_colisao={slope:.1f} graus '
          f'bico={roof["ridge_y"]:.2f} m')
    return b


finish(build(), budget=900)

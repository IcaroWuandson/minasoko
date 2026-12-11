"""
Cedro japonês (sugi), a conífera alta e reta das encostas e dos santuários: tronco em coluna, de
casca marrom-avermelhada em tiras compridas, e copa cônica e estreita, de ramos pendentes em "saias"
sobrepostas, verde escuro meio azulado com as pontas mais claras. Visual retrô realista: tronco com
poucos lados e folhagem em placas recortadas pelo alfa da textura.

São três variações (a, b, c), com a mesma textura: a velha e alta, a do meio (mais cheia, tronco
levemente curvo) e a jovem (copa baixa e larga em proporção).

Rodar:  blender -b -P tools/blender/build-tree-cedar.py
Gera:   assets-src/tree-cedar.blend, assets-src/textures/tree-cedar.png, docs/previews/tree-cedar.png,
        frontend/public/assets/models/tree-cedar.glb

Espaço do jogo: x = direita, y = cima, z = frente. Metros. A base do tronco fica na origem.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import export, tree  # noqa: E402
from lib.mesh import MeshBuilder, ring  # noqa: E402
from lib.textures import Canvas, fbm2, mix, smoothstep, srgb  # noqa: E402

TEX = 256
BARK_REPEAT = 3.0  # metros de tronco por repetição da casca (as tiras são compridas)
BARK_TURNS = 2     # a faixa de casca dá duas voltas no tronco: o dobro de resolução na largura

# Atlas: faixa estreita à esquerda = casca (repete na vertical e fecha na horizontal); em cima, a
# saia (fecha na horizontal, barra recortada embaixo); embaixo, o ramo solto e a roseta de ramos
RECT_BARK = (0.0, 0.0, 0.25, 1.0)
RECT_SKIRT = (0.25, 0.5, 1.0, 1.0)
RECT_SPRAY = (0.25, 0.0, 0.5, 0.5)
RECT_ROSETTE = (0.5, 0.0, 1.0, 0.5)

# A casca e a saia fecham na horizontal, e uma é vizinha da outra no atlas: de longe (mipmap) o
# marrom vazaria para a emenda das saias e o verde para a do tronco. Por isso a malha usa só o
# miolo de cada faixa, e a pintura continua o desenho (periódico) pela margem de GUTTER pixels.
GUTTER = 6


def inset(rect):
    """O miolo de uma faixa do atlas: o retângulo de UV que a malha usa."""
    return (rect[0] + GUTTER / TEX, rect[1], rect[2] - GUTTER / TEX, rect[3])


def inner(U, rect):
    """Coordenada u da pintura medida no miolo da faixa: 0 e 1 nas bordas que a malha usa."""
    width = (rect[2] - rect[0]) * TEX
    return (U * width - GUTTER) / (width - 2 * GUTTER)


UV_BARK = inset(RECT_BARK)
UV_SKIRT = inset(RECT_SKIRT)

LEAF_DARK = srgb('#12261f')
LEAF_MID = srgb('#214437')
LEAF_LIGHT = srgb('#5a875f')
TWIG = srgb('#4a3023')

UP = Vector((0, 1, 0))

# height: altura; crown_base: onde começa a copa; crown_radius: raio na parte mais larga;
# radius: raio do tronco junto ao chão (sem a raiz); bend: desvio do topo (curva leve);
# layers: saias; low: largura da saia mais baixa em relação à mais larga (árvore velha afina embaixo);
# power: perfil da copa (1 = cone; maior = ogiva, mais colunar); gap: saias com um lado falhado; stubs: tocos secos
VARIANTS = {
    'a': dict(seed=7, height=14.0, crown_base=5.5, crown_radius=2.2, radius=0.34, bend=0.0, layers=10,
              low=0.72, power=1.7, gap=3, stubs=2),
    'b': dict(seed=19, height=11.5, crown_base=4.0, crown_radius=2.5, radius=0.32, bend=0.6, layers=10,
              low=0.85, power=1.35, gap=1, stubs=1),
    'c': dict(seed=31, height=9.0, crown_base=2.5, crown_radius=2.15, radius=0.30, bend=0.0, layers=9,
              low=1.0, power=1.1, gap=0, stubs=0),
}


# ---------- textura ----------
def paint_bark(U, V):
    """Casca do sugi: tiras fibrosas compridas, marrom-avermelhadas, soltas nas pontas, com sulcos entre elas."""
    U = inner(U, RECT_BARK)

    def tile(fx, fy, octaves, seed):
        """fBm que repete nas bordas; fx e fy (inteiros) são quantas vezes o ruído cabe em cada eixo."""
        return fbm2(U * fx, V * fy, octaves, (fx, fy), seed)

    rng = np.random.default_rng(606)
    count = 10  # tiras na largura da faixa (a faixa dá BARK_TURNS voltas no tronco)
    su = U * count + 0.8 * tile(2, 2, 2, 5) + 0.22 * tile(5, 6, 2, 9)  # tiras levemente tortas
    index = np.floor(su).astype(int) % count
    across = su - np.floor(su)
    tone = 0.55 * rng.uniform(0, 1, count)[index] + 0.45 * (0.5 + 0.9 * tile(count, 2, 3, 7))
    col = mix(srgb('#4a2c1f'), srgb('#855640'), smoothstep(0.1, 0.8, tone))
    col = mix(col, srgb('#a8846e'), smoothstep(0.62, 1.0, tone) * 0.7)  # tira velha, acinzentada
    # relevo sem geometria: o meio da tira é claro, as beiras entram na sombra
    col = col * (0.88 + 0.17 * np.sin(across * math.pi) ** 0.7)[..., None]
    edge = np.minimum(across, 1 - across)
    width = 0.13 + 0.09 * tile(3, 4, 2, 11)
    col = mix(col, srgb('#2e170f'), (1 - smoothstep(0.0, 2.2 * width, edge)) * 0.6)
    col = mix(col, srgb('#140a07'), 1 - smoothstep(0.3 * width, width, edge))
    # onde uma tira acaba e a de baixo aparece: degrau escuro e a ponta solta, mais clara, logo acima
    along = (V * 2 + rng.uniform(0, 1, count)[index] + 0.2 * tile(6, 3, 2, 17)) % 1.0
    col = mix(col, srgb('#c09a80'), (smoothstep(0.012, 0.03, along) - smoothstep(0.03, 0.12, along)) * 0.25)
    col = mix(col, srgb('#1c0e09'), (1 - smoothstep(0.006, 0.016, along)) * 0.6)
    # fibra: riscos finos na vertical
    return col * (1 + 0.22 * tile(26, 2, 2, 23))[..., None]


def shoots(X, Y, items, period=None):
    """
    Raminhos do sugi (cordões de agulhas curtas): cada item é (x, y, ângulo, comprimento, largura,
    tom) e vira uma folha comprida, serrilhada, escura na raiz e clara na ponta. Os últimos da lista
    ficam por cima. `period`: largura em que o desenho fecha na horizontal. Devolve (cor, alfa).
    """
    rgb = np.empty(X.shape + (3,))
    rgb[:] = LEAF_MID  # mesmo onde é transparente, a cor é de folha: a borda não escurece de longe
    alpha = np.zeros(X.shape)
    for x0, y0, ang, length, width, tone in items:
        dx, dy = X - x0, Y - y0
        if period:
            dx = (dx + period / 2) % period - period / 2
        ca, sa = math.cos(ang), math.sin(ang)
        along = dx * ca + dy * sa
        side = dy * ca - dx * sa
        t = np.clip(along / length, 0, 1)
        w = width * (0.45 + 0.55 * smoothstep(0, 0.3, t)) * (1 - t) ** 0.5
        # serrilha das agulhas, desencontrada de um lado e do outro
        w = w * (1 + 0.32 * np.sin(along * 170 + np.sign(side) * 1.6 + x0 * 40))
        mask = (along > 0) & (along < length) & (np.abs(side) < w)
        col = mix(LEAF_DARK, LEAF_MID, smoothstep(0.0, 0.6, t))
        col = mix(col, LEAF_LIGHT, smoothstep(0.55, 1.0, t))
        rib = 0.82 + 0.18 * smoothstep(0.0, 0.7, np.abs(side) / np.maximum(w, 1e-6))
        col = col * (tone * rib)[..., None]
        rgb[mask] = col[mask]
        alpha[mask] = 1
    return rgb, alpha


def paint_skirt(U, V):
    """Saia de ramos pendentes: fileiras de raminhos caindo umas sobre as outras; a barra é em pontas."""
    rng = np.random.default_rng(303)
    aspect = (UV_SKIRT[2] - UV_SKIRT[0]) / (UV_SKIRT[3] - UV_SKIRT[1])  # largura do desenho, que fecha em si mesmo
    X, Y = inner(U, RECT_SKIRT) * aspect, V
    p1, p2, p3 = rng.uniform(0, 6.28, 3)

    def point(x):
        """0 a 1: quanto a barra desce ali. Cinco pontas grandes (fins de galho) e umas menores."""
        k = 2 * math.pi * x / aspect
        return 0.5 + 0.34 * math.sin(5 * k + p1) + 0.16 * math.sin(13 * k + p2)

    items = []
    per_row = 27
    for row in range(8):  # de baixo para cima: cada fileira cobre a raiz da de baixo
        y0 = 0.37 + row * 0.1
        for k in range(per_row):
            x = (k + rng.uniform(0.1, 0.9)) / per_row * aspect
            if row == 0:
                length = 0.07 + 0.3 * point(x) + rng.uniform(-0.03, 0.03)
            elif row == 1:
                length = 0.16 + 0.2 * point(x) + rng.uniform(-0.03, 0.03)
            else:
                length = rng.uniform(0.26, 0.36)
            ang = -math.pi / 2 + rng.uniform(-0.25, 0.25)
            # as fileiras de cima são mais escuras: a barra clara de uma saia destaca sobre o miolo da de baixo
            tone = rng.uniform(0.85, 1.15) * max(0.5, 1.05 - 0.11 * row)
            tone *= 1 + 0.14 * math.sin(2 * math.pi * 3 * x / aspect + p3 + row * 1.3)  # tufos mais claros e mais escuros
            items.append((x, y0 + rng.uniform(-0.02, 0.02), ang, length, rng.uniform(0.036, 0.05), tone))
    rgb, alpha = shoots(X, Y, items, period=aspect)
    # miolo fechado e escuro por trás dos raminhos de cima
    core = (Y > 0.4) & (alpha < 0.5)
    rgb[core] = LEAF_DARK * 0.8
    alpha[core] = 1
    return rgb, alpha


def frond(x0, y0, ang, length, half, rng, count):
    """
    Um galho em espinha de peixe: raminhos compridos saindo dos dois lados e apontando para a frente,
    cada vez mais curtos, até a ponta. O contorno sai em dentes grandes e termina em bico.
    """
    items = []
    ca, sa = math.cos(ang), math.sin(ang)
    for i in reversed(range(count)):  # da ponta para a raiz: a ponta clara de um cobre a raiz do outro
        s = i / (count - 1)
        d = 0.8 * s * length
        shade = 0.7 + 0.42 * s
        for sgn in (-1, 1):
            spread = sgn * (0.66 - 0.26 * s) + rng.uniform(-0.1, 0.1)
            ln = half * 1.8 * (1 - 0.68 * s) * rng.uniform(0.85, 1.1)
            k = d + rng.uniform(-0.01, 0.01)
            items.append((x0 + ca * k, y0 + sa * k, ang + spread, ln, half * 0.27, shade * rng.uniform(0.85, 1.12)))
        # um raminho no eixo, para o meio do galho não ficar oco; o último é o bico
        ln = half * (1.9 if i == count - 1 else 1.3)
        items.append((x0 + ca * d, y0 + sa * d, ang + rng.uniform(-0.12, 0.12), ln, half * 0.3, shade * rng.uniform(0.8, 0.95)))
    return items


def paint_spray(U, V):
    """Ramo solto visto de frente: o galho sobe do pé (v = 0) até a ponta (v = 1)."""
    rng = np.random.default_rng(404)
    X, Y = U * 0.5, V
    rgb, alpha = shoots(X, Y, frond(0.25, 0.01, math.pi / 2, 0.74, 0.23, rng, 9))
    twig = (np.abs(X - 0.25) < 0.012) & (Y < 0.6) & (alpha < 0.5)
    rgb[twig] = TWIG
    alpha[twig] = 1
    return rgb, alpha


def paint_rosette(U, V):
    """Roda de galhos vista de baixo (ou de cima): é o que a Nagi vê quando olha para dentro da copa."""
    rng = np.random.default_rng(505)
    items = []
    arms = 9
    angles = [k * 2 * math.pi / arms + rng.uniform(-0.18, 0.18) for k in range(arms)]
    for a in angles:
        reach = rng.uniform(0.31, 0.37)
        items += frond(0.5 + 0.04 * math.cos(a), 0.5 + 0.04 * math.sin(a), a, reach * 1.15, 0.16, rng, 7)
    rgb, alpha = shoots(U, V, items)
    # os galhos por baixo dos raminhos, visíveis nos vãos
    dx, dy = U - 0.5, V - 0.5
    rad = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    for a in angles:
        diff = np.abs(np.arctan2(np.sin(ang - a), np.cos(ang - a)))
        twig = (rad * np.sin(np.minimum(diff, math.pi / 2)) < 0.014) & (diff < 1.0) & (rad < 0.36) & (alpha < 0.5)
        rgb[twig] = TWIG
        alpha[twig] = 1
    return rgb, alpha


def paint_texture(path):
    canvas = Canvas(TEX, fill='#214437', alpha=True)
    canvas.paint(RECT_BARK, paint_bark)
    canvas.paint(RECT_SKIRT, paint_skirt)
    canvas.paint(RECT_SPRAY, paint_spray)
    canvas.paint(RECT_ROSETTE, paint_rosette)
    for name, rect in (('saia', RECT_SKIRT), ('ramo', RECT_SPRAY), ('roseta', RECT_ROSETTE)):
        x0, y0, x1, y1 = (int(round(c * TEX)) for c in rect)
        print(f'TREE_CEDAR textura {name}: {canvas.alpha[y0:y1, x0:x1].mean() * 100:.0f}% opaca')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return canvas.to_image('tree-cedar', path)


# ---------- malha ----------
def flat(v):
    """A parte horizontal de um vetor."""
    return Vector((v.x, 0, v.z))


def add_trunk(mb, sections, sides=8):
    """
    Tronco por anéis, como o `loft`, mas com a casca dando BARK_TURNS voltas em torno dele (o `loft`
    estica a faixa do atlas numa volta só, e a faixa da casca aqui é estreita).
    `sections`: lista de (centro, raio, multiplicadores do raio por lado ou None).
    """
    rows, dist = [], [0.0]
    for k, (c, r, lobes) in enumerate(sections):
        if k:
            dist.append(dist[-1] + (c - sections[k - 1][0]).length)
        row = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            d = Vector((math.cos(a), 0, math.sin(a)))
            row.append((c + d * (r * (lobes[i] if lobes else 1.0)), d))
        rows.append(row)
    rect = tree.bark_rect(UV_BARK, dist[-1], BARK_REPEAT)
    per_turn = sides // BARK_TURNS
    for k in range(len(rows) - 1):
        v0, v1 = dist[k] / dist[-1], dist[k + 1] / dist[-1]
        for i in range(sides):
            j = (i + 1) % sides
            u0 = (i % per_turn) / per_turn
            u1 = u0 + 1 / per_turn
            corners = [rows[k][i], rows[k + 1][i], rows[k + 1][j], rows[k][j]]
            mb.add_face(
                [p for p, _ in corners], [(u0, v0), (u0, v1), (u1, v1), (u1, v0)], rect,
                smooth=True, normals=[n for _, n in corners],
            )


def add_skirt(mb, apex, drop, radius, rng, gap=False):
    """
    Uma saia de ramos pendentes: guarda-chuva pregueado preso no tronco em `apex`, que cai `drop`
    metros até a barra, de raio `radius`. Os lados alternam galho (comprido, cai mais) e vão entre
    galhos (curto, mais alto): a copa não vira uma pilha de cones lisos, nem de frente nem no contorno.
    `gap`: falta um galho de um lado (árvore velha).
    """
    sides = 8 if radius >= 1.0 else 6
    reps = 4 if radius >= 1.5 else 2 if radius >= 0.75 else 1  # voltas da textura: pontas do mesmo tamanho em toda saia
    per_turn = sides // reps
    turn = rng.uniform(0, 2 * math.pi)
    short = 2 * int(rng.integers(0, sides // 2)) if gap else -9
    lean = rng.uniform(0, 2 * math.pi)
    shift = Vector((math.cos(lean), 0, math.sin(lean))) * (radius * rng.uniform(0.0, 0.16))  # a saia pende para um lado
    mid, hem, lift = [], [], []
    for i in range(sides):
        a = turn + 2 * math.pi * i / sides + rng.uniform(-0.12, 0.12)
        d = Vector((math.cos(a), 0, math.sin(a)))
        valley = i % 2 == 1
        k = rng.uniform(0.7, 0.82) if valley else rng.uniform(0.94, 1.14)
        fall = rng.uniform(0.7, 0.86) if valley else rng.uniform(0.92, 1.14)
        if i == short:
            k, fall = k * 0.55, fall * 0.75
        mid.append(apex + shift * 0.5 + d * (radius * 0.6 * k * rng.uniform(0.94, 1.06)) - UP * (drop * rng.uniform(0.24, 0.34)))
        hem.append(apex + shift + d * (radius * k) - UP * (drop * fall))
        lift.append(0.6 if valley else 1.0)  # os vãos recebem menos luz de cima: dá fundo às pregas

    # Normais de volume: para fora do tronco e para cima, mais deitadas na barra
    def normal(p, up):
        return flat(p - apex).normalized() + UP * up

    for i in range(sides):
        j = (i + 1) % sides
        u0 = (i % per_turn) / per_turn
        u1 = u0 + 1 / per_turn
        n_mid = [normal(mid[i], 1.1 * lift[i]), normal(mid[j], 1.1 * lift[j])]
        n_hem = [normal(hem[i], 0.45 * lift[i]), normal(hem[j], 0.45 * lift[j])]
        mb.add_face(
            [mid[i], apex, mid[j]], [(u0, 0.58), ((u0 + u1) / 2, 1.0), (u1, 0.58)], UV_SKIRT,
            smooth=True, normals=[n_mid[0], UP, n_mid[1]],
        )
        mb.add_face(
            [hem[i], mid[i], mid[j], hem[j]], [(u0, 0.0), (u0, 0.58), (u1, 0.58), (u1, 0.0)], UV_SKIRT,
            smooth=True, normals=[n_hem[0], n_mid[0], n_mid[1], n_hem[1]],
        )


def add_spray(mb, root, out, length, width, droop, roll):
    """
    Ramo solto que sai da copa, caindo para a ponta: duas placas em cruz ao longo do galho, uma
    deitada (rolada de `roll`) e uma de pé, para ele ter corpo visto de lado, de cima e de baixo.
    """
    side = Vector((-out.z, 0, out.x))
    p0 = Vector(root)
    p1 = p0 + out * length - UP * (droop * length)
    axis = flat(p0 - out * 0.3)
    lit = flat(p0 - axis).normalized() * 0.7 + UP
    lying = (side * math.cos(roll) + UP * math.sin(roll)) * (width / 2)
    standing = (UP * math.cos(roll) - side * math.sin(roll)) * (width * 0.42)
    for half in (lying, standing):
        card = [p0 - half, p0 + half, p1 + half, p1 - half]
        puff = half.normalized() * 0.6
        mb.add_face(card, [(0, 0), (1, 0), (1, 1), (0, 1)], RECT_SPRAY, smooth=True,
                    normals=[lit - puff, lit + puff, lit + puff, lit - puff])


def add_rosette(mb, center, radius, sag, rng):
    """Roda de galhos por dentro da saia: fecha a copa para quem olha de baixo (e de cima)."""
    c = Vector(center)
    n = 6
    turn = rng.uniform(0, 2 * math.pi)
    rim, uv_rim = [], []
    for i in range(n):
        a = turn + i * 2 * math.pi / n
        rim.append(c + Vector((math.cos(a), 0, math.sin(a))) * (radius * rng.uniform(0.9, 1.1)) - UP * (sag * rng.uniform(0.7, 1.3)))
        uv_rim.append((0.5 + 0.5 * math.cos(a - turn), 0.5 + 0.5 * math.sin(a - turn)))
    puffy = tree.puffy(c, radius)
    mb.add_fan(c, rim, (0.5, 0.5), uv_rim, RECT_ROSETTE, normals=[UP] + [puffy(p) + UP * 0.5 for p in rim])


def add_branch(mb, p0, out, length, r0, rise, cap=False):
    """Galho de três lados (os que seguram as saias de baixo, e os tocos secos do tronco limpo)."""
    across = Vector((-out.z, 0, out.x))
    p1 = p0 + out * length + UP * (rise * length)
    mb.loft(
        [ring(p0, r0, u_axis=across, f_axis=UP), ring(p1, r0 * (0.7 if cap else 0.35), u_axis=across, f_axis=UP)],
        tree.bark_rect(UV_BARK, length, BARK_REPEAT), segments=3, cap_end=cap,
    )


def build_cedar(seed, height, crown_base, crown_radius, radius, bend, layers, low, power, gap, stubs):
    rng = np.random.default_rng(seed)
    mb = MeshBuilder()
    bend_az = rng.uniform(0, 2 * math.pi)
    bend_dir = Vector((math.cos(bend_az), 0, math.sin(bend_az)))

    def trunk(y):
        """Eixo do tronco: reto até 30% da altura (cabe no colisor); dali para cima, a curva leve, se houver."""
        t = min(max((y / height - 0.3) / 0.7, 0.0), 1.0)
        return bend_dir * (bend * t * t) + Vector((0, y, 0))

    def trunk_radius(y):
        return radius * (0.1 + 0.9 * (1 - min(max(y / height, 0.0), 1.0)) ** 0.85)

    def azimuth(a):
        return Vector((math.cos(a), 0, math.sin(a)))

    # Tronco: raiz alargada em contrafortes, coluna limpa até a copa e, por dentro dela, até o bico
    flare = [rng.uniform(0.95, 1.25) if k % 2 else rng.uniform(0.78, 0.95) for k in range(8)]  # contrafortes
    top = height - 0.5
    sections = [
        (trunk(-0.12), radius * 1.5, flare),
        (trunk(0.1), radius * 1.3, [1 + (f - 1) * 0.8 for f in flare]),
        (trunk(0.4), radius * 1.12, [1 + (f - 1) * 0.4 for f in flare]),
        (trunk(1.0), trunk_radius(1.0), None),
        (trunk(crown_base * 0.5), trunk_radius(crown_base * 0.5), None),
        (trunk(crown_base), trunk_radius(crown_base), None),
    ] + [(trunk(y), trunk_radius(y), None) for y in (crown_base + (top - crown_base) * f for f in (0.35, 0.7, 1.0))]
    add_trunk(mb, sections)
    reach = max(math.hypot(v.x, v.z) for v in mb.verts if 0.9 <= v.y <= 6.5)

    # Tocos de galho seco no tronco limpo
    for k in range(stubs):
        y = crown_base * (0.62 + 0.26 * k) + rng.uniform(-0.2, 0.2)
        out = azimuth(rng.uniform(0, 2 * math.pi))
        add_branch(mb, trunk(y) + out * (trunk_radius(y) * 0.5), out, rng.uniform(0.45, 0.7), 0.055, rng.uniform(0.15, 0.5), cap=True)

    # Copa: saias de baixo para cima, cada uma girada e sobreposta à de baixo, menores para o topo
    crown = height - crown_base
    gaps = set(rng.choice(np.arange(1, layers - 2), size=gap, replace=False).tolist()) if gap else set()
    az = rng.uniform(0, 2 * math.pi)
    for i in range(layers):
        # mais juntas no alto, onde são curtas: cada saia cobre a parte de cima (lisa) da de baixo
        s = 0.87 * (1 - (1 - i / (layers - 1)) ** 1.35)
        r = crown_radius * (1 - s ** power) ** 0.8 * (low + (1 - low) * float(smoothstep(0.0, 0.22, s)))
        r *= rng.uniform(0.92, 1.08)
        drop = min(2.3, max(0.95, 0.55 + 0.78 * r))
        hem_y = crown_base + crown * s
        drop = min(drop, height - 0.35 - hem_y)
        apex = trunk(hem_y + drop)
        add_skirt(mb, apex, drop, r, rng, gap=i in gaps)

        # ramos soltos, saindo por entre as saias: quebram o contorno de cone
        for _ in range(3):
            az += math.radians(137.5) + rng.uniform(-0.5, 0.5)
            out = azimuth(az)
            length = max(0.6, r * rng.uniform(0.5, 0.78))
            root = trunk(hem_y + drop * rng.uniform(0.3, 0.7)) + out * (r * 0.34)
            droop = rng.uniform(0.15, 0.6) + 0.7 * (1 - min(1.0, r / 1.2))  # no alto, mais caídos: o topo fecha em bico
            add_spray(mb, root, out, length, max(0.75, min(1.5, 1.1 * length)), droop, rng.uniform(-0.5, 0.5))

        # por baixo das saias mais baixas: roda de galhos e galhos de verdade (a Nagi olha de baixo)
        if i < 4:
            add_rosette(mb, trunk(hem_y + drop * 0.62), r * 0.9, drop * 0.3, rng)
        if i < 2:
            for _ in range(2):
                az += math.radians(137.5) + rng.uniform(-0.5, 0.5)
                out = azimuth(az)
                y = hem_y + drop * rng.uniform(0.35, 0.8)
                add_branch(mb, trunk(y), out, r * rng.uniform(0.6, 0.8), trunk_radius(y) * 0.32 + 0.02, rng.uniform(-0.25, 0.0))

    # Bico: dois ramos em cruz, de pé, no alto do tronco
    tip = trunk(height)
    a = rng.uniform(0, math.pi)
    for k in range(2):
        w = azimuth(a + k * math.pi / 2) * 0.5
        foot = trunk(height - 1.7)
        card = [foot - w, foot + w, tip + w, tip - w]
        mb.add_face(card, [(0, 0), (1, 0), (1, 1), (0, 1)], RECT_SPRAY, smooth=True,
                    normals=[flat(p - foot).normalized() * 0.8 + UP for p in card])
    return mb, reach


def main():
    export.reset_scene()
    image = paint_texture(os.path.join(ROOT, 'assets-src', 'textures', 'tree-cedar.png'))
    built = {name: build_cedar(**params) for name, params in VARIANTS.items()}
    tree.finish('cedar', {name: mb for name, (mb, _) in built.items()}, image, spacing=7.0)
    # O colisor do jogo é um cilindro de 0,34 m de raio e 6 m de altura: o tronco tem de caber nele
    for name, (_, reach) in built.items():
        print(f'TREE_CEDAR tronco variacao={name} raio_maximo_de_0.9_a_6.5_m={reach:.3f} (colisor 0.34)')


main()

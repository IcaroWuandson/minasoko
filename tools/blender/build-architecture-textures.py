"""
Texturas das construções: onze texturas pequenas que se repetem sem emenda (madeira, reboco, palha,
telha, laca, pedra, bronze, bambu, pedra lavrada) e um atlas de painéis (shoji, porta, treliça, porta de santuário). Todas as
construções usam estas mesmas texturas; os .glb levam só o nome do material.

Convenção: nas texturas que se repetem, v é "para cima" na parede e "subindo o telhado"; as tábuas e
o veio da madeira correm na direção de v. Cada repetição cobre TILE_M metros (lib/arch_style.py).

Rodar:  blender -b -P tools/blender/build-architecture-textures.py
Gera:   frontend/public/assets/textures/arch-*.png, docs/previews/architecture-textures.png
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from lib import arch_style as S  # noqa: E402
from lib.textures import fbm2, mix, smoothstep, srgb  # noqa: E402

TEX = 128
OUT = os.path.join(ROOT, 'frontend', 'public', 'assets', 'textures')
PREVIEW = os.path.join(ROOT, 'docs', 'previews', 'architecture-textures.png')


def grid(size=TEX):
    t = (np.arange(size) + 0.5) / size
    return np.meshgrid(t, t)


def tile(U, V, fx, fy, octaves=3, seed=0):
    """fBm que repete nas bordas; fx e fy (inteiros) são quantas vezes o ruído cabe em cada eixo."""
    return fbm2(U * fx, V * fy, octaves, (fx, fy), seed)


def grain(shape, seed, amount):
    return (np.random.default_rng(seed).random(shape) - 0.5)[..., None] * amount


def lines(x, count, width):
    """Máscara de `count` linhas finas ao longo de um eixo (0 a 1), 1 no centro da linha."""
    d = np.abs(((x * count) % 1.0) - 0.5)
    return 1 - smoothstep(0.5 - width, 0.5 - width * 0.3, 0.5 - d) if False else smoothstep(0.5 - width, 0.5, d)


def per_cell(x, count, seed):
    """Um valor aleatório fixo (0 a 1) para cada uma das `count` faixas ao longo de x."""
    r = np.random.default_rng(seed).random(count)
    return r[np.floor(x * count).astype(int) % count]


# ---------- texturas que se repetem ----------
def wood(U, V):
    """Tábuas verticais envelhecidas, 8 por repetição (25 cm cada)."""
    tone = per_cell(U, 8, 3)
    col = mix(srgb('#5d4631'), srgb('#7d6245'), tone)
    fibre = tile(U, V, 48, 3, 3, seed=11)
    col = mix(col, srgb('#463423'), smoothstep(0.0, 0.5, fibre) * 0.45)
    col = mix(col, srgb('#927757'), smoothstep(0.1, 0.5, -fibre) * 0.3)
    weather = tile(U, V, 3, 4, 3, seed=13)
    col = mix(col, srgb('#6f6a5e'), smoothstep(0.1, 0.6, weather) * 0.35)  # cinza de sol e chuva
    col = mix(col, srgb('#1f1710'), lines(U, 8, 0.07) * 0.9)  # fresta entre tábuas
    return col + grain(U.shape, 1, 0.04)


def wood_dark(U, V):
    """Madeira escura de pilar e viga, com veio ao longo de v."""
    fibre = tile(U, V, 40, 2, 3, seed=21)
    col = mix(srgb('#2f221a'), srgb('#4a3626'), smoothstep(-0.5, 0.5, fibre))
    col = mix(col, srgb('#1a120d'), smoothstep(0.25, 0.6, tile(U, V, 24, 2, 2, seed=23)) * 0.5)
    col = mix(col, srgb('#5d4733'), smoothstep(0.3, 0.7, tile(U, V, 3, 3, 3, seed=25)) * 0.3)
    return col + grain(U.shape, 2, 0.035)


def plaster(U, V):
    """Reboco branco, com manchas de umidade escorrendo."""
    col = mix(srgb('#c9c4b3'), srgb('#e2ddcd'), smoothstep(-0.5, 0.5, tile(U, V, 3, 3, 4, seed=31)))
    streak = tile(U, V, 14, 2, 3, seed=33)
    col = mix(col, srgb('#a8a394'), smoothstep(0.25, 0.7, streak) * 0.4)
    crack = np.abs(tile(U, V, 4, 4, 3, seed=35))
    col = mix(col, srgb('#8d887b'), (1 - smoothstep(0.0, 0.02, crack)) * 0.5)
    return col + grain(U.shape, 3, 0.03)


def earth(U, V):
    """Parede de barro com palha picada."""
    col = mix(srgb('#927650'), srgb('#b0946a'), smoothstep(-0.5, 0.5, tile(U, V, 3, 3, 4, seed=41)))
    col = mix(col, srgb('#7c6242'), smoothstep(0.2, 0.6, tile(U, V, 6, 5, 3, seed=43)) * 0.5)
    straw = tile(U, V, 40, 12, 2, seed=45)
    col = mix(col, srgb('#cdb88a'), smoothstep(0.42, 0.55, straw) * 0.7)
    col = mix(col, srgb('#6a5236'), smoothstep(0.45, 0.6, -straw) * 0.5)
    return col + grain(U.shape, 4, 0.05)


def thatch(U, V):
    """Palha: fios descendo o telhado e 4 camadas por repetição, cada uma com sombra em baixo."""
    strands = tile(U, V, 56, 4, 3, seed=51)
    col = mix(srgb('#6f6040'), srgb('#9a875a'), smoothstep(-0.5, 0.5, strands))
    col = mix(col, srgb('#b9a672'), smoothstep(0.3, 0.6, tile(U, V, 80, 6, 2, seed=53)) * 0.5)
    col = mix(col, srgb('#6c6857'), smoothstep(0.1, 0.6, tile(U, V, 3, 3, 3, seed=55)) * 0.45)  # palha velha, cinza
    course = (V * 4) % 1.0  # 0 = base da camada (borda cortada), 1 = topo
    ragged = course + 0.06 * tile(U, V, 30, 4, 2, seed=57)
    col = mix(col, srgb('#332a1b'), (1 - smoothstep(0.0, 0.14, ragged)) * 0.85)
    col = mix(col, srgb('#b5a374'), smoothstep(0.14, 0.2, ragged) * (1 - smoothstep(0.2, 0.34, ragged)) * 0.4)
    return col + grain(U.shape, 5, 0.05)


def kawara(U, V):
    """Telha cinza: 8 fiadas arredondadas descendo o telhado, com a linha de cada telha."""
    across = (U * 8) % 1.0
    roll = np.sin(across * np.pi)  # 0 no vale entre fiadas, 1 no alto da telha
    col = mix(srgb('#2c3037'), srgb('#646a73'), roll ** 0.8)
    col = mix(col, srgb('#8b929b'), smoothstep(0.9, 1.0, roll) * 0.5)  # brilho no alto
    course = (V * 6 + 0.5 * (np.floor(U * 8) % 2)) % 1.0  # telhas desencontradas
    col = mix(col, srgb('#1d2026'), (1 - smoothstep(0.0, 0.09, course)) * 0.7)
    col = mix(col, srgb('#4a5a48'), smoothstep(0.3, 0.7, tile(U, V, 3, 3, 3, seed=61)) * 0.25)  # limo
    return col + grain(U.shape, 6, 0.035)


def lacquer(U, V):
    """Laca vermelha gasta, com o veio da madeira aparecendo."""
    col = mix(srgb('#8a2a1e'), srgb('#a83a28'), smoothstep(-0.5, 0.5, tile(U, V, 3, 3, 3, seed=71)))
    fibre = tile(U, V, 36, 2, 3, seed=73)
    col = mix(col, srgb('#6a1e16'), smoothstep(0.1, 0.6, fibre) * 0.45)
    col = mix(col, srgb('#4a3428'), smoothstep(0.45, 0.7, tile(U, V, 7, 9, 3, seed=75)) * 0.5)  # onde descascou
    return col + grain(U.shape, 7, 0.03)


def stone(U, V):
    """Muro de pedra: 4 fiadas de blocos desencontrados, juntas escuras e irregulares."""
    rows, cols = 4, 3
    wobble_u = 0.03 * tile(U, V, 4, 4, 2, seed=81)
    wobble_v = 0.03 * tile(U, V, 4, 4, 2, seed=83)
    row = np.floor((V + wobble_v) * rows).astype(int) % rows
    shifted = U + wobble_u + 0.5 * (row % 2) / cols
    cell_u = (shifted * cols) % 1.0
    cell_v = ((V + wobble_v) * rows) % 1.0
    block = (np.floor(shifted * cols).astype(int) % cols) + row * cols
    tone = np.random.default_rng(8).random(rows * cols)[block]
    col = mix(srgb('#5a574f'), srgb('#868176'), tone)
    col = mix(col, srgb('#6b7460'), smoothstep(0.2, 0.6, tile(U, V, 5, 5, 3, seed=85)) * 0.35)  # musgo
    edge = np.minimum(np.minimum(cell_u, 1 - cell_u) * (1.0 / cols) * 3, np.minimum(cell_v, 1 - cell_v) * (1.0 / rows) * 4)
    col = mix(col, srgb('#2a2824'), 1 - smoothstep(0.02, 0.07, edge))
    col = mix(col, srgb('#9a958a'), smoothstep(0.07, 0.1, edge) * (1 - smoothstep(0.1, 0.2, edge)) * 0.3)
    return col + grain(U.shape, 8, 0.05)


def bronze(U, V):
    """Bronze escuro de sino e ferragem, com manchas de pátina esverdeada."""
    col = mix(srgb('#3f3222'), srgb('#6e5a34'), smoothstep(-0.6, 0.6, tile(U, V, 4, 4, 3, seed=91)))
    patina = smoothstep(0.15, 0.6, tile(U, V, 3, 5, 3, seed=93))
    col = mix(col, srgb('#4c7767'), patina * 0.55)
    col = mix(col, srgb('#2a2218'), smoothstep(0.3, 0.7, tile(U, V, 9, 9, 2, seed=95)) * 0.35)  # fuligem
    return col + grain(U.shape, 9, 0.04)


def bamboo(U, V):
    """Varas de bambu secas lado a lado (16 por repetição, 12,5 cm cada), com os nós desencontrados."""
    count = 16
    tone = per_cell(U, count, 11)
    col = mix(srgb('#8f8450'), srgb('#b7a868'), tone)
    col = mix(col, srgb('#7c8a52'), per_cell(U, count, 12)[..., None] * 0.35)  # umas mais verdes
    across = (U * count) % 1.0
    round_ = 1 - (2 * across - 1) ** 2      # 1 no meio da vara, 0 na borda
    col = col * (0.45 + 0.55 * round_[..., None] ** 0.6)
    knots = 3                                # nós por repetição, em altura diferente em cada vara
    phase = per_cell(U, count, 13)
    d = np.abs(((V + phase) * knots) % 1.0 - 0.5)
    col = mix(col, srgb('#3d3622'), (1 - smoothstep(0.0, 0.035, d)) * 0.8)
    col = mix(col, srgb('#6a6038'), smoothstep(0.2, 0.7, tile(U, V, 6, 3, 3, seed=97)) * 0.3)
    return col + grain(U.shape, 10, 0.04)


def granite(U, V):
    """Pedra lavrada, sem juntas: lanternas, bases e bocas de poço."""
    col = mix(srgb('#6f6c64'), srgb('#959186'), smoothstep(-0.6, 0.6, tile(U, V, 5, 5, 4, seed=101)))
    col = mix(col, srgb('#55524b'), smoothstep(0.35, 0.7, tile(U, V, 14, 14, 2, seed=103)) * 0.5)  # pintas
    col = mix(col, srgb('#66705a'), smoothstep(0.3, 0.75, tile(U, V, 3, 4, 3, seed=105)) * 0.4)    # musgo
    return col + grain(U.shape, 11, 0.07)


def cloth(U, V):
    """Algodão tingido de índigo: trama fina nos dois sentidos, manchas desbotadas e dobras leves."""
    col = mix(srgb('#1a2a44'), srgb('#283f60'), smoothstep(-0.5, 0.5, tile(U, V, 3, 3, 3, seed=111)))
    col = mix(col, srgb('#3f5878'), smoothstep(0.25, 0.7, tile(U, V, 5, 4, 3, seed=113)) * 0.4)   # desbotado de sol
    weave = 0.5 * np.sin(U * 64 * 2 * np.pi) * np.sin(V * 64 * 2 * np.pi) + 0.5
    col = col * (0.9 + 0.16 * weave[..., None])
    fold = tile(U, V, 6, 1, 2, seed=115)                                                          # dobras na vertical
    col = mix(col, srgb('#131f33'), smoothstep(0.2, 0.6, fold) * 0.35)
    return col + grain(U.shape, 12, 0.03)


def shingle(U, V):
    """Lascas de cipreste: 10 fiadas finas por repetição, lascas estreitas desencontradas, cinza de tempo."""
    rows, across = 10, 16
    row = np.floor(V * rows).astype(int)
    shifted = U + 0.5 * (row % 2) / across
    cell = (np.floor(shifted * across).astype(int) % across) + row * across
    tone = np.random.default_rng(14).random(rows * across)[cell]
    col = mix(srgb('#55463a'), srgb('#84705a'), tone[..., None])
    col = mix(col, srgb('#77736a'), smoothstep(0.1, 0.6, tile(U, V, 3, 3, 3, seed=121))[..., None] * 0.55)  # madeira cinza de tempo
    col = mix(col, srgb('#59664a'), smoothstep(0.4, 0.75, tile(U, V, 4, 5, 3, seed=123))[..., None] * 0.35)  # musgo
    fibre = tile(U, V, 48, 3, 2, seed=125)
    col = mix(col, srgb('#3d3229'), smoothstep(0.2, 0.7, fibre)[..., None] * 0.3)
    course = (V * rows) % 1.0  # 0 = borda de baixo da fiada
    col = mix(col, srgb('#1f1914'), (1 - smoothstep(0.0, 0.16, course))[..., None] * 0.8)
    col = mix(col, srgb('#a08c70'), (smoothstep(0.16, 0.24, course) * (1 - smoothstep(0.24, 0.4, course)))[..., None] * 0.3)
    joint = np.abs(((shifted * across) % 1.0) - 0.5)
    col = mix(col, srgb('#241d17'), smoothstep(0.44, 0.5, joint)[..., None] * 0.6)
    return col + grain(U.shape, 13, 0.04)


# ---------- painéis (não se repetem) ----------
def frame(U, V, col, width, colour):
    edge = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    return mix(col, colour, 1 - smoothstep(width, width + 0.008, edge))


def panel_shoji(U, V):
    col = mix(srgb('#d8d1bb'), srgb('#ebe5d2'), smoothstep(-0.4, 0.4, fbm2(U * 4, V * 4, 3, seed=91)))
    bars = np.maximum(lines(U, 4, 0.045), lines(V * 0.999, 6, 0.045) * (V > 0.2))
    col = mix(col, srgb('#3a2a1e'), bars)
    lower = V < 0.2  # saia de madeira em baixo
    col = np.where(lower[..., None], mix(srgb('#4a3626'), srgb('#5e4833'), smoothstep(-0.4, 0.4, fbm2(U * 30, V * 3, 2, seed=93))), col)
    col = mix(col, srgb('#2f221a'), lines(U, 2, 0.02))  # as duas folhas
    return frame(U, V, col, 0.035, srgb('#2f221a'))


def panel_door(U, V):
    tone = per_cell(U, 6, 95)
    col = mix(srgb('#4c3a29'), srgb('#69523a'), tone)
    col = mix(col, srgb('#35271b'), smoothstep(0.0, 0.5, fbm2(U * 40, V * 3, 3, seed=97)) * 0.5)
    col = mix(col, srgb('#1c140e'), lines(U, 6, 0.06))
    for y in (0.22, 0.78):  # travessas com cravos de ferro
        band_mask = 1 - smoothstep(0.035, 0.045, np.abs(V - y))
        col = mix(col, srgb('#2a211a'), band_mask)
        studs = (1 - smoothstep(0.012, 0.02, np.hypot(((U * 6) % 1.0 - 0.5) / 6, V - y)))
        col = mix(col, srgb('#15161a'), studs)
    col = mix(col, srgb('#120d09'), lines(U, 2, 0.02))
    return frame(U, V, col, 0.04, srgb('#2f221a'))


def panel_lattice(U, V):
    col = np.empty(U.shape + (3,))
    col[:] = srgb('#0e0b09')  # o escuro de dentro
    bars = 1 - lines(U, 9, 0.22)
    col = mix(col, mix(srgb('#3a2a1e'), srgb('#55402d'), smoothstep(-0.4, 0.4, fbm2(U * 24, V * 3, 2, seed=99))), bars)
    col = mix(col, srgb('#2f221a'), lines(V, 3, 0.03))
    return frame(U, V, col, 0.05, srgb('#2f221a'))


def panel_shrine_door(U, V):
    col = mix(srgb('#8a2a1e'), srgb('#a83a28'), smoothstep(-0.4, 0.4, fbm2(U * 3, V * 3, 3, seed=101)))
    col = mix(col, srgb('#6a1e16'), smoothstep(0.1, 0.6, fbm2(U * 36, V * 2, 3, seed=103)) * 0.4)
    top = V > 0.62  # treliça em cima
    grid_mask = np.maximum(lines(U, 10, 0.2), lines(V, 10, 0.2))
    col = np.where(top[..., None], mix(srgb('#120d0a'), srgb('#7a2419'), 1 - grid_mask), col)
    col = mix(col, srgb('#4a120c'), lines(U, 2, 0.02))
    for x in (0.25, 0.75):  # ferragens douradas
        col = mix(col, srgb('#b8963c'), 1 - smoothstep(0.02, 0.03, np.hypot(U - x, (V - 0.4) * 1.0)))
    col = mix(col, srgb('#b8963c'), (1 - smoothstep(0.012, 0.02, np.abs(V - 0.62))) * 0.9)
    return frame(U, V, col, 0.04, srgb('#5a1810'))


def save(px, name, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h, w = px.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.concatenate([np.clip(px, 0, 1), np.ones((h, w, 1))], axis=2)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()


def main():
    U, V = grid()
    tiling = {S.WOOD: wood, S.DARK: wood_dark, S.PLASTER: plaster, S.EARTH: earth,
              S.THATCH: thatch, S.KAWARA: kawara, S.LACQUER: lacquer, S.STONE: stone,
              S.BRONZE: bronze, S.BAMBOO: bamboo, S.GRANITE: granite, S.CLOTH: cloth, S.SHINGLE: shingle}
    sheet = []
    for name, fn in tiling.items():
        px = fn(U, V)
        save(px, name, os.path.join(OUT, f'{name}.png'))
        sheet.append(np.tile(px, (2, 2, 1)))

    # Atlas de painéis: cada quadrante pintado com a sua grade de 0 a 1
    half = TEX
    Up, Vp = grid(half)
    atlas = np.zeros((half * 2, half * 2, 3))
    painters = {'shoji': panel_shoji, 'door': panel_door, 'lattice': panel_lattice, 'shrine-door': panel_shrine_door}
    for key, fn in painters.items():
        u0, v0, _, _ = S.PANEL[key]
        x0, y0 = int(u0 * half * 2), int(v0 * half * 2)
        atlas[y0:y0 + half, x0:x0 + half] = fn(Up, Vp)
    save(atlas, S.PANELS, os.path.join(OUT, f'{S.PANELS}.png'))
    sheet.append(atlas)

    # Prévia: 4 colunas, cada textura repetida 2 x 2 (o atlas inteiro no último quadro)
    gap, cols = 6, 4
    while len(sheet) % cols:
        sheet.append(np.full((TEX * 2, TEX * 2, 3), 0.1))
    rows = []
    for r in range(len(sheet) // cols):
        cells = []
        for c in range(cols):
            cells.append(sheet[r * cols + c])
            if c < cols - 1:
                cells.append(np.full((TEX * 2, gap, 3), 0.1))
        if rows:
            rows.append(np.full((gap, rows[0].shape[1], 3), 0.1))
        rows.append(np.concatenate(cells, axis=1))
    save(np.concatenate(rows[::-1], axis=0), 'architecture-preview', PREVIEW)
    size = sum(os.path.getsize(os.path.join(OUT, f'{n}.png')) for n in S.MATERIALS)
    print(f'ARCHITECTURE_TEXTURES_OK texturas={len(S.MATERIALS)} total={size // 1024} KB')


main()

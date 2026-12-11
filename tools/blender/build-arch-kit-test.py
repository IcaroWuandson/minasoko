"""
Folha de teste do kit de construções: os tipos de telhado e de parede lado a lado, mais piso, escada
e guarda-corpo. Serve para conferir lib/architecture.py. O .glb não entra no jogo: vai para
frontend/tests/fixtures/, onde os testes usam a colisão dele (pendurar no beiral, subir no telhado).

Rodar:  blender -b -P tools/blender/build-arch-kit-test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import arch_style as S  # noqa: E402
from lib.architecture import Building, finish  # noqa: E402

K = S.KEN


def sample(name, nx, nz, preset, hip, kinds, gable_mat=S.PLASTER, deck=False, **roof):
    b = Building(name)
    x1, z1 = nx * K / 2, nz * K / 2
    rect = (-x1, -z1, x1, z1)
    y0 = S.FLOOR_H if deck else 0.3
    if deck:
        b.deck((-x1 - 0.95, -z1 - 0.2, x1 + 0.2, z1 + 0.95))
        b.steps((0, y0, z1 + 0.95), '+z', 1.4)
        b.railing((-x1 - 0.95, z1 + 0.95), (-x1 - 0.95, -z1 - 0.2), y0)
    else:
        b.base((-x1 - 0.25, -z1 - 0.25, x1 + 0.25, z1 + 0.25), h=y0)
    y1 = y0 + S.WALL_H
    bays = b.frame(rect, y0, y1, nx, nz, rail=1.9)
    i = 0
    for side in ('front', 'right', 'back', 'left'):
        for a, c in bays[side]:
            kind = kinds[i % len(kinds)]
            i += 1
            if kind in S.PANEL:
                b.wall(a, c, y0, y0 + 1.9, kind)
                b.wall(a, c, y0 + 1.9, y1, S.PLASTER)
            else:
                b.wall(a, c, y0, y1, kind)
    b.roof(rect, y1, preset, hip=hip, gable_mat=gable_mat, **roof)
    return b


pieces = [
    sample('gable_tiled', 3, 2, S.ROOF_TILED, 0.0, [S.PLASTER, 'lattice', S.PLASTER, 'door']),
    sample('hip_tiled', 3, 2, S.ROOF_TILED, 1.0, [S.WOOD, 'shoji'], deck=True),
    sample('irimoya_tiled', 4, 3, S.ROOF_TILED, 0.5, [S.LACQUER, 'shrine-door'], gable_mat=S.LACQUER),
    sample('pyramid_tiled', 2, 2, S.ROOF_TILED, 1.0, [S.LACQUER, S.PLASTER], cut=None),
    sample('gable_thatch', 3, 2, S.ROOF_THATCH, 0.0, [S.EARTH, 'shoji', S.WOOD], gable_mat=S.WOOD, deck=True),
    sample('hip_thatch', 3, 2, S.ROOF_THATCH, 1.0, [S.EARTH, S.WOOD]),
    sample('irimoya_thatch', 4, 3, S.ROOF_THATCH, 0.55, [S.EARTH, 'shoji'], gable_mat=S.WOOD),
    sample('gable_board', 2, 1, S.ROOF_BOARD, 0.0, [S.WOOD, S.STONE], gable_mat=S.WOOD),
]
FIXTURES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'frontend', 'tests', 'fixtures')
finish(pieces, name='arch-kit-test', budget=1500, cols=4, gap=2.5, res=(1200, 800), models_dir=FIXTURES)

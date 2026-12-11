"""
Aldeã: mulher de Minasoko, gente comum que fica entre as casas cuidando do dia a dia. Visual retrô
realista (era PS2): mulher adulta de 1,55 m. Kosode de algodão tingido de casca de árvore
(castanho apagado), arregaçado até o joelho para trabalhar, com a gola clara cruzada e mangas até o
cotovelo presas por um cordão que cruza nas costas (tasuki); faixa índigo larga com o nó atrás;
avental escuro na frente (maekake); perneiras de pano cru (kyahan) e sandálias de palha. Lenço
índigo com pintas claras cobrindo o cabelo (tenugui), amarrado na nuca.

As mãos são punhos vazios: a ferramenta (vassoura, enxada, fardo) é posta pelo jogo.

Rodar:  blender -b -P tools/blender/build-villager-woman.py
Gera:   assets-src/villager-woman.blend, assets-src/textures/villager-woman.png,
        docs/previews/villager-woman.png, frontend/public/assets/models/villager-woman.glb,
        frontend/src/data/villager-woman-skeleton.json
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.textures import srgb  # noqa: E402
from lib.villager import Villager  # noqa: E402

Villager(
    'villager-woman', scale=0.922, shoulders=0.90, hips=1.03, limbs=0.90, woman=True, seed=200,
    colors={
        'kosode': srgb('#76634f'),
        'patch': srgb('#8a7a66'),
        'thread': srgb('#d2cbb8'),
        'collar': srgb('#cfc8b5'),
        'obi': srgb('#3d4a5c'),
        'apron': srgb('#353e4a'),
        'cord': srgb('#b9b29c'),
        'legs': srgb('#c0b9a4'),
        'headcloth': srgb('#46566f'),
        'headcloth_mark': srgb('#d3ccb9'),
        'skin': srgb('#cfa27c'),
        'skin_dark': srgb('#855a40'),
        'lip': srgb('#a8604f'),
        'hair': srgb('#16120f'),
        'straw': srgb('#a38c58'),
    },
).finish()

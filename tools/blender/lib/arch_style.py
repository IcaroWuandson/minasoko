"""
Medidas, materiais e predefinições compartilhadas por todas as construções. Só dados: quem escreve
uma construção lê daqui, para todas terem a mesma escala e o mesmo acabamento.

Espaço do jogo: x = direita, y = cima, z = frente. Metros. Origem no centro da base, no chão.
"""
import math

# ---------- medidas ----------
KEN = 1.82            # um vão entre pilares (a medida tradicional japonesa)
POST = 0.16           # lado do pilar
BEAM = 0.14           # lado da viga
FLOOR_H = 0.36        # altura do piso e da varanda sobre o chão (a Nagi sobe degraus de até 0,40 m)
WALL_H = 2.4          # do piso ao topo da parede: com piso de 0,36 m, o beiral fica a ~2,7 m do chão
TILE_M = 2.0          # metros cobertos por uma repetição das texturas

# Limites que vêm do controle da Nagi (cápsula de 1,80 m, pulo de 1,40 m, agarra borda de 1,3 a 2,1 m)
OPENING_MIN = (1.0, 2.2)   # largura e altura mínimas de uma passagem
STEP_MAX = 0.38            # degrau mais alto que ela sobe andando
SLOPE_MAX = 40             # graus: rampa ou telhado mais inclinado em que ela anda (acima disso escorrega)
# Altura do beiral (a "aba" de colisão, impressa por roof()) acima do chão de onde ela pula:
#   até EAVE_GRAB[1] ela alcança pulando; a partir de EAVE_GRAB[0] ela passa por baixo sem bater a cabeça
EAVE_GRAB = (2.3, 3.0)
# Diferença de altura entre dois patamares para ela subir se pendurando (medido no jogo, com a colisão
# em sólidos convexos: de 1,7 a 3,1 m funciona parada, correndo e em disparada; abaixo de 1,6 não agarra)
LEDGE_STEP = (1.7, 3.0)

# ---------- materiais (nome no .glb = nome da textura em frontend/public/assets/textures/) ----------
WOOD = 'arch-wood'            # tábuas envelhecidas
DARK = 'arch-wood-dark'       # madeira escura de pilar e viga
PLASTER = 'arch-plaster'      # reboco branco
EARTH = 'arch-earth'          # parede de barro
THATCH = 'arch-thatch'        # palha
KAWARA = 'arch-kawara'        # telha cinza
LACQUER = 'arch-lacquer'      # laca vermelha (santuários)
STONE = 'arch-stone'          # pedra
BRONZE = 'arch-bronze'        # bronze escuro com pátina (sino, ferragens, bigorna)
BAMBOO = 'arch-bamboo'        # varas de bambu lado a lado, na vertical (cercas)
GRANITE = 'arch-granite'      # pedra lavrada sem juntas (lanternas, bases, boca de poço)
CLOTH = 'arch-cloth'          # pano de algodão tingido de índigo (noren, toldos, bandeiras)
SHINGLE = 'arch-shingle'      # telhado de lascas de madeira/casca de cipreste, em fiadas finas
PANELS = 'arch-panels'        # atlas de painéis que não se repetem
MATERIALS = [WOOD, DARK, PLASTER, EARTH, THATCH, KAWARA, LACQUER, STONE, BRONZE, BAMBOO, GRANITE, CLOTH, SHINGLE, PANELS]

# Retângulos (u0, v0, u1, v1) dentro de arch-panels
PANEL = {
    'shoji': (0.0, 0.5, 0.5, 1.0),         # porta de correr de papel, com grade de madeira
    'door': (0.5, 0.5, 1.0, 1.0),          # porta de tábuas com ferragens
    'lattice': (0.0, 0.0, 0.5, 0.5),       # janela de treliça vertical
    'shrine-door': (0.5, 0.0, 1.0, 0.5),   # porta de santuário, vermelha com treliça em cima
}

# ---------- telhados ----------
# pitch: inclinação média · sag: curva do caimento (positivo = côncavo, beiral mais raso; negativo =
# convexo) · lift: quanto os cantos do beiral levantam · overhang: beiral além da parede ·
# thickness: espessura visível na borda · lip: largura da aba plana de colisão no beiral, onde a
# Nagi se pendura (0 = sem aba: a colisão acompanha o telhado desde a borda)
ROOF_TILED = dict(mat=KAWARA, pitch=math.radians(28), sag=0.35, lift=0.3, overhang=0.9, thickness=0.18, lip=0.9,
                  ridge=(0.32, 0.26), ridge_mat=KAWARA, soffit_mat=DARK)
ROOF_THATCH = dict(mat=THATCH, pitch=math.radians(46), sag=-0.12, lift=0.0, overhang=0.7, thickness=0.42, lip=0.0,
                   ridge=(0.7, 0.3), ridge_mat=WOOD, soffit_mat=DARK)
ROOF_BOARD = dict(mat=WOOD, pitch=math.radians(22), sag=0.0, lift=0.0, overhang=0.5, thickness=0.1, lip=0.9,
                  ridge=(0.2, 0.12), ridge_mat=DARK, soffit_mat=DARK)
ROOF_SHINGLE = dict(mat=SHINGLE, pitch=math.radians(30), sag=0.3, lift=0.35, overhang=0.9, thickness=0.14, lip=0.9,
                    ridge=(0.3, 0.2), ridge_mat=DARK, soffit_mat=DARK)

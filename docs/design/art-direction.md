# Direção de arte

> Status: em revisão. Em 2026-12-10 a direção mudou de toon para **retrô realista (era PS2 /
> Dreamcast)**. As decisões abaixo foram tomadas pelo usuário; os detalhes fecham conforme cada
> modelo for aprovado (ver "Modelos aprovados").

## Resumo em uma frase

**Um Japão feudal realista, como num jogo de ninja dos anos 2000.** Proporções reais, poucos
polígonos, texturas pequenas com detalhe pintado, luz simples e névoa.

## O que define o estilo

1. **Proporções reais.** Personagens com cerca de 7 cabeças de altura; animais e árvores em escala
   real.
2. **Poucos polígonos, superfície suave.** A forma vem da silhueta; o detalhe vem da textura.
3. **Texturas pequenas e pintadas.** Dobras de tecido, costuras, casca de árvore e pelo são
   pintados na textura, não modelados.
4. **Luz simples.** Uma luz principal (sol ou lua), luz ambiente e lanternas pontuais. Sem
   contorno e sem faixas de cor.
5. **Névoa.** Esconde o limite do mapa e dá profundidade, como na época.
6. **Imagem levemente retrô.** Resolução interna reduzida, ajustável; sem exagero. Na qualidade
   automática ela baixa sozinha quando o aparelho não dá conta, antes de qualquer outro corte.

## Orçamentos

| Tipo | Triângulos | Textura |
|---|---|---|
| Protagonista | 2.000 a 3.500 | 512 px (fica perto da câmera o jogo todo) |
| Inimigos e NPCs | 1.500 a 2.500 | 256 px |
| Animais | 300 a 1.200 | 128 px |
| Pássaros | 100 a 300 | 64 a 128 px |
| Árvores | 200 a 600 | 128 a 256 px |
| Pedras | rochedo até 200, pedra até 120, pedrinhas até 60 | 64 a 128 px |
| Grama | 4 a 12 por tufo, até 24 no capim alto | 1 atlas de 128 px para tudo |
| Construções | 300 a 1.500 (santuário e pagode: até 2.000) | 8 texturas de 128 px que se repetem + 1 atlas de painéis de 256 px, divididos por todas |
| Terreno | células de 2 m (recorte de 256 m: 32 mil) | 4 texturas de 256 px que se repetem |

## Paleta e clima

A paleta deixa de ser regra de faixas e vira **guia de cores**:

- Natureza em tons naturais e pouco saturados: verdes de musgo e cedro, terra, pedra, madeira.
- Água em azul-esverdeado nos lagos, índigo no mar e na zona alagada.
- **Laranja continua marcando o que importa:** lanternas, objetos interativos e o lenço da Nagi.
- Vermelhão para torii e perigo; ciano frio só para os Afogados.

Luz e hora do dia:

- **Crepúsculo e noite continuam dominando** na zona alagada e nas áreas de furtividade: lua fria,
  lanternas quentes.
- **Terras altas e litoral** podem ter dia nublado ou fim de tarde, para mostrar a paisagem.
- Sombra continua sendo segurança e luz de lanterna, perigo.

## Produção

- Modelos feitos no **Blender por scripts** (`tools/blender/`), um por vez.
- Cada modelo gera: arquivo `.blend` em `assets-src/`, imagem de prévia em `docs/previews/` e
  `.glb` em `frontend/public/assets/models/`.
- Texturas procedurais com ruído de Perlin, assadas em PNG pequeno.
- Relevo, vento, distribuição de árvores e trajetórias de animais também usam Perlin noise.

## Modelos aprovados

| Modelo | Situação | Prévia |
|---|---|---|
| Nagi | aprovada em 2026-12-10 | [nagi.png](../previews/nagi.png), [no jogo](../previews/nagi-in-game-move.png) |
| Terreno e água | aprovados em 2026-12-10 | [vistas](../previews/world-views.png), [mapa](../previews/world-map.png), [texturas](../previews/terrain-textures.png) |
| Pinheiro-negro (3 variações) | aguardando aprovação | [modelo](../previews/tree-pine.png), [no mundo](../previews/world-pines.png) |
| Cedro japonês (*sugi*, 3 variações) | aguardando aprovação | [modelo](../previews/tree-cedar.png), [no mundo](../previews/world-trees.png) |
| Bordo (*momiji*, vermelho de outono, 3 variações) | aguardando aprovação | [modelo](../previews/tree-maple.png), [no mundo](../previews/world-trees.png) |
| Touceira de bambu (3 variações) | aguardando aprovação | [modelo](../previews/tree-bamboo.png), [no mundo](../previews/world-trees.png) |
| Texturas de arquitetura (primeiras 8 + atlas de painéis) | aprovados em 2026-12-10 | [texturas](../previews/architecture-textures.png), [folha de teste do kit](../previews/arch-kit-test.png) |
| Casa de fazenda (*minka*) | aprovada em 2026-12-10 | [house-minka.png](../previews/house-minka.png) |
| Armazém (*kura*) | aprovado em 2026-12-10 | [storehouse-kura.png](../previews/storehouse-kura.png) |
| Torre de vigia | aprovada em 2026-12-10 | [watchtower.png](../previews/watchtower.png) |
| Portão, muro e pilar de canto | aprovados em 2026-12-10 | [gate-wall.png](../previews/gate-wall.png) |
| Salão do santuário | aprovado em 2026-12-10 | [shrine-hall.png](../previews/shrine-hall.png) |
| Pagode de 3 andares | aprovado em 2026-12-10 | [pagoda.png](../previews/pagoda.png) |
| Relevo de colinas, vila e pano de fundo | aprovados em 2026-12-10 | [vistas](../previews/world-village.png), [detalhes e mapa](../previews/world-village-details.png) |
| Texturas de bronze, bambu e pedra lavrada | aprovadas em 2026-12-10 | [texturas](../previews/architecture-textures.png) (fileira de baixo) |
| Casa do chefe da vila | aprovada em 2026-12-10 | [house-chief.png](../previews/house-chief.png) |
| Oficina (ferraria) | aprovada em 2026-12-10 | [workshop.png](../previews/workshop.png) |
| Torre do sino | aprovada em 2026-12-10 | [bell-tower.png](../previews/bell-tower.png) |
| Torii | aprovado em 2026-12-10 | [torii.png](../previews/torii.png) |
| Lanterna de pedra | aprovada em 2026-12-10 | [stone-lantern.png](../previews/stone-lantern.png) |
| Cerca de bambu (módulo, mourão, porteira) | aprovada em 2026-12-10 | [fence.png](../previews/fence.png) |
| Poço | aprovado em 2026-12-10 | [well.png](../previews/well.png) |
| Segundo lote no mundo | aprovado em 2026-12-10 | [vila](../previews/world-second-batch.png), [santuário e vistas aéreas](../previews/world-second-batch-shrine.png) |
| Casa de chá | aguardando aprovação | [teahouse.png](../previews/teahouse.png) |
| Hospedaria | aguardando aprovação | [inn.png](../previews/inn.png) |
| Salão de treino (dojo), postes e cabide de armas | aguardando aprovação | [dojo.png](../previews/dojo.png) |
| Celeiro de arroz | aguardando aprovação | [granary.png](../previews/granary.png) |
| Casa de banho | aguardando aprovação | [bathhouse.png](../previews/bathhouse.png) |
| Estábulo | aguardando aprovação | [stable.png](../previews/stable.png) |
| Moinho d'água | aguardando aprovação | [watermill.png](../previews/watermill.png) |
| Cabana de pescador, píer, barco e varal de rede | aguardando aprovação | [fishing-hut.png](../previews/fishing-hut.png) |
| Portão de templo (*nijūmon*) | aguardando aprovação | [temple-gate.png](../previews/temple-gate.png) |
| Oratório, jizō, fileira de jizō e komainu | aguardando aprovação | [roadside-shrine.png](../previews/roadside-shrine.png) |
| Quiosque do lago | aguardando aprovação | [pavilion.png](../previews/pavilion.png) |
| Pontes (arqueada e pinguela; ainda sem lugar no mapa) | aguardando aprovação | [bridge.png](../previews/bridge.png) |
| Torre de canto do castelo | aguardando aprovação | [castle-turret.png](../previews/castle-turret.png) |
| Muralha, canto e portão do castelo | aguardando aprovação | [castle-wall.png](../previews/castle-wall.png) |
| Torre principal do castelo | aguardando aprovação | [castle-keep.png](../previews/castle-keep.png) |
| Casa geminada (*nagaya*) | aguardando aprovação | [row-house.png](../previews/row-house.png) |
| Loja de comerciante (*machiya*) | aguardando aprovação | [merchant-house.png](../previews/merchant-house.png) |
| Tralha da vila (carroça, barris, fardos, varal de arroz, monte de feno, quadro de avisos) | aguardando aprovação | [village-props.png](../previews/village-props.png) |
| Forno de cerâmica (*noborigama*) | aguardando aprovação | [kiln.png](../previews/kiln.png) |
| Mapa principal (Minasoko por bairros, caminhos de terra batida, vale plano) | aguardando aprovação | [planta](../previews/world-map.png), [vista aérea](../previews/world-main-map.png), [bairros](../previews/world-main-map-districts.png) |
| Rochedos (3 variações) | aguardando aprovação | [modelo](../previews/rock-boulder.png), [no mundo](../previews/world-rocks-grass.png) |
| Pedras de campo (3 variações) | aguardando aprovação | [modelo](../previews/rock-field.png), [no mundo](../previews/world-rocks-grass.png) |
| Pedras da margem (3 variações) | aguardando aprovação | [modelo](../previews/rock-shore.png), [no mundo](../previews/world-rocks-grass.png) |
| Pedrinhas (3 grupos) | aguardando aprovação | [modelo](../previews/rock-pebbles.png), [no mundo](../previews/world-rocks-grass.png) |
| Grama (3 tufos) e capim alto (2) | aguardando aprovação | [modelo](../previews/grass.png), [no mundo](../previews/world-rocks-grass.png) |
| Corvo | aguardando aprovação | [modelo](../previews/bird-crow.png), [no mundo](../previews/world-birds.png) |
| Garça-branca | aguardando aprovação | [modelo](../previews/bird-heron.png), [no mundo](../previews/world-birds.png) |
| Pardal | aguardando aprovação | [modelo](../previews/bird-sparrow.png), [no mundo](../previews/world-birds.png) |
| Milhafre (*tobi*) | aguardando aprovação | [modelo](../previews/bird-kite.png), [no mundo](../previews/world-birds.png) |
| Cervo (*shika*) | aguardando aprovação | [modelo](../previews/animal-deer.png), [poses](../previews/animals-poses.png), [no mundo](../previews/world-animals.png) |
| Raposa (*kitsune*) | aguardando aprovação | [modelo](../previews/animal-fox.png), [poses](../previews/animals-poses.png), [no mundo](../previews/world-animals.png) |
| Tanuki | aguardando aprovação | [modelo](../previews/animal-tanuki.png), [poses](../previews/animals-poses.png), [no mundo](../previews/world-animals.png) |
| Javali (*inoshishi*) | aguardando aprovação | [modelo](../previews/animal-boar.png), [poses](../previews/animals-poses.png), [no mundo](../previews/world-animals.png) |
| Mogu (kappa) | aguardando aprovação | [modelo](../previews/mogu.png), [poses](../previews/mogu-poses.png), [no mundo](../previews/world-mogu.png), [nadando](../previews/world-mogu-swim.png) |
| Ninja Kawauso | aguardando aprovação | [modelo](../previews/kawauso.png), [no mundo](../previews/world-kawauso.png) |
| Soldado Kurozumi (*ashigaru*) | aguardando aprovação | [modelo](../previews/kurozumi-soldier.png), [no mundo](../previews/world-kurozumi-soldier.png) |
| Funayūrei (Afogado) | aguardando aprovação | [modelo](../previews/funayurei.png), [no mundo](../previews/world-funayurei.png) |
| Nure-onna (Afogada) | aguardando aprovação | [modelo](../previews/nure-onna.png), [no mundo](../previews/world-nure-onna.png) |
| Aldeão (lavrador) | aguardando aprovação | [modelo](../previews/villager-man.png), [no mundo](../previews/world-villagers.png) |
| Aldeã | aguardando aprovação | [modelo](../previews/villager-woman.png), [no mundo](../previews/world-villagers.png) |

Próximos: as carpas do lago, num lote próprio. Os inimigos por enquanto só fazem ronda e guarda; visão, suspeita e combate entram com as mecânicas de furtividade.

### Terreno e água (como é feito)

- **Relevo:** uma função de altura feita de camadas de Perlin noise (`world/terrain-shape.ts`). A
  malha, a colisão e a água leem a mesma grade, com os mesmos triângulos. Não há montanha alta
  dentro do mapa: o vale é fechado por colinas verdes de 15 a 20 m, com um barranco de pedra baixo
  só na borda, e tem um morro baixo para o santuário.
- **Terrenos das construções:** `world/village-layout.ts` lista onde fica cada construção; o relevo
  nivela o chão ali (corta de um lado, aterra do outro), o chão vira terra batida e a floresta não
  planta em cima.
- **Pano de fundo:** duas fileiras de colinas distantes e um monte nevado em low-poly, já esmaecidos
  pela distância (`render/distant-backdrop.ts`). Não se chega lá: é só o horizonte.
- **Chão:** quatro texturas pintadas (grama, terra, rocha, areia) misturadas por altura e
  inclinação; rocha no que é íngreme, areia na praia, lama na margem do lago, trilhas de terra.
- **Água:** superfície quase plana, transparente no raso e opaca no fundo, com espuma na margem e
  reflexo do céu ao longe. Mar índigo com ondas; lago azul-esverdeado e calmo.
- **Céu:** degradê com sol e nuvens de Perlin noise; a névoa tem a cor do horizonte.

### Árvores (como são feitas)

- **Modelo:** tronco e galhos com poucos lados; folhagem em placas recortadas pelo alfa da textura
  (uma cúpula rasa vista de cima e duas placas em cruz vistas de lado). As normais da folhagem são
  puxadas para cima e para fora, e a luz bate igual na frente e no verso, para a copa parecer um
  volume e não ficar preta vista por baixo.
- **Textura:** um atlas de 256 px: casca que repete na vertical e agulhas pintadas tufo a tufo.
- **Variações:** cada espécie sai do script em três formas, com a mesma textura.
- **No mundo:** a posição depende só do lugar (sorteio por célula + Perlin noise para os bosques),
  então o bosque é sempre o mesmo. O pinheiro-negro é de litoral: denso atrás da praia, solto no vale.
  Cada espécie tem o seu lugar (tabela `HABITATS` em `world/forest.ts`): o cedro cobre as colinas e
  cerca o santuário; o bambu só nasce nos bambuzais (`BAMBOO_GROVES`), fechado, e a Nagi passa entre
  as touceiras; o bordo aparece solto perto das casas e na margem do lago. As espécies são plantadas
  em ordem (bordo, bambu, cedro, pinheiro) e uma respeita o espaço da outra.
- **Espécie nova:** um `build-tree-<espécie>.py` em cima de `tools/blender/lib/tree.py` (placas,
  medidas, validação e prévia) e uma linha em `TREE_SPECIES` (orçamento, alturas, colisor do tronco,
  quanto verga ao vento).
- **Vento:** no vertex shader. O tronco verga e a folhagem treme; as rajadas são uma onda de Perlin
  noise que atravessa o mapa.

### Construções (como são feitas)

Japão feudal: casa de fazenda, armazém, torre de vigia, portão e muro, santuário, pagode. São tipos
históricos genéricos, desenhados do zero.

- **Kit:** `tools/blender/lib/architecture.py` tem as peças (base de pedra, estrutura de pilares e
  vigas, panos de parede, piso e varanda, escada, guarda-corpo e um telhado só, que faz duas águas,
  quatro águas, irimoya e pirâmide, reto ou curvo, de telha, palha ou tábua). As medidas ficam em
  `lib/arch_style.py`: vão de 1,82 m (*ken*), piso a 0,36 m, parede de 2,4 m.
- **Texturas:** onze texturas pequenas que se repetem (tábuas, madeira escura, reboco, barro, palha,
  telha, laca vermelha, muro de pedra, bronze, bambu, pedra lavrada) e um atlas de painéis (shoji, porta, treliça, porta de santuário),
  pintadas com Perlin noise por `build-architecture-textures.py`. Todas as construções dividem as
  mesmas; o `.glb` leva só o nome do material, e a textura é mapeada em metros (2 m por repetição).
- **Colisão:** cada peça do kit emite a sua, simples (até ~160 triângulos por construção), no objeto
  `<peça>_col` do mesmo `.glb`. Essa malha é uma coleção de **sólidos convexos** (caixas, prismas,
  rampas, troncos de telhado): o kit grava o número do sólido no UV e o jogo cria um colisor convexo
  por sólido (`world/building-collision.ts`). Com um colisor de triângulos só, a Nagi travava no ar
  ao pular em bordas de 1,7 a 2,3 m; com sólidos convexos ela se pendura de 1,7 a 3,0 m.
- **Por onde a Nagi anda:** ela não entra nas construções; anda nas varandas, pendura nos beirais e
  sobe nos telhados. Para isso todo telhado de telha tem, na colisão, uma aba plana de 0,9 m no
  beiral, a até 3,0 m de onde ela pula. Telhado de palha é íngreme e não tem aba: escorrega.
- **Como se sobe em cada uma** (conferido em `frontend/tests/buildings.test.ts`, com o controle real):
  casa de fazenda, só varanda (a palha escorrega); armazém, pelo telheiro da lateral até a
  cumeeira; torre de vigia, de patamar em patamar por dentro até a plataforma; muro, pendurando no
  topo, e dali o telhado do portão; salão do santuário, pelo beiral, de qualquer lado; pagode, de
  beiral em beiral até o terceiro telhado. No segundo lote: casa do chefe, pelo beiral da frente ou
  dos fundos (ou pela ala da cozinha) até a cumeeira; oficina, ela entra andando pela frente aberta
  e sobe pelo beiral de tábuas; torre do sino, pelo patamar da escada; poço, pelo telhadinho; a
  cerca ela pula correndo; torii e lanterna só seguram (nada para agarrar).
- **Prévia:** seis quadros (3/4 de frente e de trás, frente, lado, topo e a colisão em laranja), com
  um boneco de 1,60 m para escala.
- **Produção em paralelo:** com o kit e a casa de exemplo prontos, as outras construções do lote
  foram escritas ao mesmo tempo, um script cada, e revisadas depois.

## Regra de originalidade

As referências são inspiração. Nada de copiar personagens, logotipos, interfaces ou modelos de
terceiros.

## Histórico

A direção toon (contorno de pincel, 3 faixas de cor, brilho de borda) foi aprovada e depois
substituída em 2026-12-10. O código dela continua em `frontend/src/render/` até cada substituto
ser aprovado.

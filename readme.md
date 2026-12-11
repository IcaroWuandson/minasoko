# Minasoko

Jogo de ação e aventura 3D em terceira pessoa para navegador, com ninjas num Japão feudal
fictício: uma província de montanhas, florestas, lagos e litoral, com as terras baixas afundadas
por uma enchente. Visual retrô realista, como num jogo de ninja da era PS2.

Design: [mundo](docs/design/world-setting.md) · [personagens](docs/design/characters.md) · [direção de arte](docs/design/art-direction.md) · [mecânicas](docs/design/mechanics.md)

**Convenção:** nomes de arquivos e pastas sempre em inglês e kebab-case (`player-controller.ts`);
conteúdo (comentários, docs, textos do jogo) em pt-BR. Classes e identificadores continuam em inglês.

```
minasoko/
  docs/       documentos de design (mundo, personagens, arte, mecânicas) e prévias dos modelos
  tools/      scripts do Blender que geram os modelos
  assets-src/ arquivos .blend e texturas gerados (para abrir e conferir no Blender)
  frontend/   o jogo (TypeScript + Vite + Three.js + Rapier): roda sozinho, build estático
  backend/    API opcional (Fastify): save na nuvem agora; ranking e contas depois
```

O jogo **não depende** do backend: o save começa em localStorage e o deploy do
frontend é estático (itch.io, Cloudflare Pages, Netlify). O backend existe para o que
precisa de servidor.

## Rodando

```bash
npm install          # instala os dois workspaces
npm run dev          # frontend (http://localhost:5173) + backend (http://localhost:3001)
npm run dev:front    # só o jogo
npm run build        # build dos dois
npm run typecheck
npm test             # testes do jogo (Vitest, física real sem tela)
npm run assets:build -- nagi   # gera um modelo pelo Blender (sem argumento, lista os modelos)
```

Os testes ficam em `frontend/tests/`. `tests/support/player-sim.ts` simula a Nagi com a física de
verdade e um input falso; use-o para novos testes de movimento (e, depois, do Mogu e da maré).

Em dev, o Vite repassa `/api/*` para o backend.

Cenas (também no seletor "Cena" do painel de debug, tecla `` ` ``):

| Endereço | Cena |
|---|---|
| http://localhost:5173 | o jogo: abertura, tela de início no acampamento à beira do lago e o recorte de mundo (vale entre colinas com lago, vila, santuário no morro, praia, mar e mata de pinheiros, cedros, bordos e bambuzais). `?notitle` pula a abertura e a tela de início |
| http://localhost:5173/?notitle&map=iwane | abre direto num mapa: `minasoko` (água), `iwane` (terra) ou `homura` (fogo). No jogo, passa-se de um para outro pelos portões (torii) na borda |
| http://localhost:5173/?scene=test | fase de movimento |
| http://localhost:5173/?scene=viewer&model=nagi | visualizador de modelos: o modelo gira num pedestal, com a luz do jogo (`model=tree-pine`, `tree-cedar`, `tree-maple` e `tree-bamboo` mostram as árvores; `rock-boulder`, `rock-field`, `rock-shore`, `rock-pebbles` e `grass`, as pedras e a grama; `bird-crow`, `bird-heron`, `bird-sparrow` e `bird-kite`, os pássaros, de asas abertas; `animal-deer`, `animal-fox`, `animal-tanuki` e `animal-boar`, os animais; `mogu`, o Mogu; `kawauso`, `kurozumi-soldier`, `funayurei` e `nure-onna`, os inimigos; `villager-man` e `villager-woman`, os aldeões). Construções (`model=house-minka`, `storehouse-kura`, `watchtower`, `gate-wall`, `shrine-hall`, `pagoda`) ficam paradas, com a colisão ligada: dá para subir nelas |
| http://localhost:5173/?scene=art | cena da direção de arte antiga (toon); sai quando os modelos novos forem aprovados |

### Qualidade gráfica

Em **Configurações → Gráficos**, a opção **Qualidade** abre em **Automática**: o jogo parte de um
palpite pelo aparelho e depois mede o tempo de cada quadro. Se o quadro fica lento, baixa primeiro a
resolução interna e, se não bastar, desce um nível; com folga, sobe de volta aos poucos. O nível em
que assentou fica salvo para a próxima visita.

| | Baixa | Média | Alta |
|---|---|---|---|
| Resolução interna (× a do aparelho) | 0,5 | 0,75 | 1 |
| Sombras | desligadas | baixas | altas |
| Sombra das árvores | não | não | sim |
| Grama | rala | rala | cheia |
| Distância de visão | 70% | 85% | 100% |
| Alcance de animais e aves | 60% | 80% | 100% |

Também dá para fixar um nível ou mexer em cada opção (vira **Personalizada**). **Mostrar FPS** põe
um contador no canto da tela. A tabela dos níveis e o ajuste automático estão em
`frontend/src/core/quality.ts`. No painel de debug, "Carga artificial (ms)" simula um aparelho
fraco, para ver o ajuste descer e voltar a subir.

## Stack

| Camada | Escolha |
|---|---|
| Linguagem e build | TypeScript + Vite 8 |
| Renderização | Three.js r187 (WebGLRenderer) |
| Física e colisão | Rapier (`@dimforge/rapier3d-compat` 0.21), KinematicCharacterController |
| Animação | AnimationMixer + máquina de estados própria |
| IA dos inimigos | Máquina de estados própria; recast-navigation só na fase 4 |
| Arquitetura | Vanilla, entidades e sistemas simples, sem ECS e sem R3F; loop com passo fixo |
| Arte | Blender por scripts (`tools/blender/`) → .glb; textura pintada por código com Perlin noise |
| Level design | Blender com convenção de nomes (abaixo) |
| HUD e menus | HTML/CSS por cima do canvas |
| Controles | Teclado + mouse (pointer lock) + Gamepad API |
| Áudio | Web Audio via `THREE.AudioListener` |
| Save | localStorage → IndexedDB → (opcional) backend |
| Debug | lil-gui, stats-gl, debug render do Rapier (tecla `` ` ``) |
| Assets temporários | Kenney, Quaternius (CC0) + Mixamo |

## Frontend: `frontend/src/`

```
core/      loop.ts (passo fixo 60 Hz + interpolação), input.ts, physics.ts, assets.ts, audio.ts, debug.ts,
           noise.ts (Perlin noise e fBm com semente; render/glsl-perlin.ts é o mesmo ruído no shader),
           random.ts (sorteio repetível por posição)
player/    player-controller.ts (Rapier), camera-rig.ts (colisão por shape cast),
           nagi-model.ts (carrega nagi.glb), nagi-clips.ts (poses-chave), nagi-animator.ts (máquina de estados),
           scarf.ts (lenço com vento), deep-water-guard.ts (água funda devolve à margem); depois combate
characters/ o que os personagens além da Nagi têm em comum: carregar o modelo e a pose de quem anda em duas pernas, calculada em código
companion/ Mogu, o kappa: segue a Nagi, nada, e o prato d'água seca em terra e enche na água; os gestos e a voz dele, e o diretor das microinterações com a Nagi (bond-director)
enemies/   inimigos no mundo: enemy-kinds.ts (tabela), enemy-plan.ts (quem fica onde em cada mapa, rondas traçadas com A*), enemies.ts (ronda, sentinela, deriva sobre a água, serpente na margem); visão e ataque ficam para a fase 6
villagers/ aldeões: villager-kinds.ts (os dois modelos), villager-acts.ts (o gesto de cada trabalho), villager-plan.ts (postos e rotas de cada mapa), villager-props.ts (vassoura, enxada, fardo, balde), villagers.ts (trabalho e descanso, rotas, cumprimento à Nagi)
render/    retro-material.ts (estilo PS2: luz difusa + textura), retro-water.ts, retro-sky.ts, glsl-perlin.ts,
           wind.ts (vento no vertex shader), architecture-materials.ts (texturas divididas pelas construções),
           distant-backdrop.ts (colinas e monte nevado no horizonte);
           material toon, contorno, céu e água antigos
world/     world-level.ts (recorte de mundo), terrain-shape.ts (relevo por Perlin noise), terrain.ts (grade +
           colisão), terrain-mesh.ts (malha e texturas), forest.ts (onde nascem as árvores, instâncias e
           colisores), ground-cover.ts (trilhas e bosques), buildings.ts (carrega as construções) e building-collision.ts (um colisor
           convexo por sólido da colisão delas), village-layout.ts (onde fica cada construção, por bairro), paths.ts (caminhos desenhados: pintam o chão, abrem a mata e
           viram rampa) e village-paths.ts (a estrada e as trilhas de Minasoko), test-level.ts (fase de teste),
           model-viewer-level.ts (visualizador), level-loader.ts (lê nomes do .glb)
ui/        HUD, menus, legenda das falas
data/      config ajustável, nagi-skeleton.json (gerado pelo Blender), itens, inimigos e fases
```

Assets ficam em `frontend/public/assets/{models,textures,audio,levels}`.

### Modelos: Blender por scripts

Cada modelo é um script em `tools/blender/build-<modelo>.py`, que roda sem abrir a janela
(`npm run assets:build -- <modelo>`; precisa do Blender: `brew install --cask blender`) e gera:

| Arquivo | Para quê |
|---|---|
| `assets-src/<modelo>.blend` | abrir no Blender e conferir (não salve por cima: o script recria) |
| `docs/previews/<modelo>.png` | imagem de prévia para aprovação (local, fora do git) |
| `frontend/public/assets/textures/` | texturas que se repetem (ex.: `terrain-textures` gera as do chão) |
| `frontend/public/assets/models/<modelo>.glb` | o que o jogo carrega |

`tools/blender/lib/` tem o que os scripts compartilham: `mesh.py` (malha por anéis), `textures.py`
(pintura com Perlin noise), `rig.py` (esqueleto), `preview.py` (render), `export.py` e, para as
construções, `architecture.py` (kit de peças que já emitem a colisão) e `arch_style.py` (medidas).
Uma construção nova começa copiando `build-house-minka.py`; `build-arch-kit-test.py` mostra todos os
tipos de telhado e de parede e gera a peça que os testes usam (`frontend/tests/fixtures/`).
Os ossos saem alinhados com o mundo, então as animações escritas em código valem direto no `.glb`.
Orçamentos de triângulos e textura: [direção de arte](docs/design/art-direction.md).

### Convenção de nomes no Blender (fases)

| Nome do objeto | Vira |
|---|---|
| `*_col` | colisor fixo (trimesh), malha invisível |
| `spawn_*` | ponto de spawn (`spawn_player`, `spawn_goblin_1`) |
| `chest_*` | baú |
| `door_*` | porta |
| `trigger_*` | gatilho (sensor) |

### Otimizando um modelo

```bash
npx @gltf-transform/cli optimize entrada.glb saida.glb --compress meshopt --texture-compress ktx2
```

## Backend: `backend/src/`

```
server.ts           Fastify + CORS
config.ts           PORT, HOST, DATA_DIR, CORS_ORIGIN via env
routes/health.ts    GET  /api/health
routes/saves.ts     GET/PUT/DELETE /api/saves/:slot
storage/            file-save-store.ts (JSON em disco). Trocar por banco quando houver contas
```

Ainda não tem autenticação: não exponha publicamente antes disso.

## Fases

Cada fase termina com algo jogável. Detalhes em [mecânicas](docs/design/mechanics.md).

1. **Movimento** ✅: andar, correr, pular, degraus, rampas, câmera sem atravessar parede, agachar, pendurar e subir bordas. *Pronta quando andar pela vila parecer bom.*
2. **Personagem** (aguardando aprovação): Nagi com esqueleto e 11 animações feitas em código, lenço com vento por Perlin noise. *Pronta quando nenhuma troca de animação "estalar".*
   - **Troca de assets em andamento** (retrô realista): Nagi ✅ → terreno e água ✅ → pinheiro-negro (aguardando aprovação) → construções do Japão feudal e relevo de colinas ✅ → segundo lote de construções (casa do chefe, oficina, torre do sino, torii, lanterna, cerca, poço) ✅ → outras árvores (cedro, bordo, bambu; aguardando aprovação) → terceiro lote de construções (19 modelos: pouso do norte, pescadores, portão de templo e castelo; aguardando aprovação) → mapa principal repaginado (bairros, caminhos de terra batida, vale plano; aguardando aprovação) → pedras e grama (rochedos, pedras de campo e da margem, pedrinhas, tufos e capim alto com vento; opção "Grama" nos gráficos; aguardando aprovação) → pássaros (corvos nos telhados, garças na água rasa, bandos de pardais e milhafres planando; os pousados fogem da Nagi; aguardando aprovação) → animais (cervos em grupo, raposas, tanukis e javalis; pastam, levantam a cabeça quando a Nagi aparece e fogem desviando de árvores, pedras e água; aguardando aprovação) → Mogu (kappa de um metro que segue a Nagi, nada onde a água cobre e leva o prato d'água na cabeça; aguardando aprovação) → inimigos (ninjas Kawauso em ronda, soldados Kurozumi de sentinela nos portões, funayūrei à deriva sobre a água e nure-onna na margem; ainda não veem nem atacam; aguardando aprovação) → aldeões (dez pessoas em Minasoko varrendo, tirando água do poço, capinando, remendando rede, carregando fardos e andando pelas ruas; notam a Nagi e cumprimentam; aguardando aprovação) → carpas do lago.
3. **Água e Mogu**: módulo de Perlin noise, água com ondas, raso e fundo, Mogu seguindo, montaria, resgate e prato d'água. *Pronta quando atravessar a vila com o Mogu for natural.*
4. **Maré**: ciclo automático, sino que controla o nível, objetos que boiam. *Pronta quando um caminho só existir na maré baixa e o jogador perceber sozinho.*
5. **Combate**: espada, vida, knockback, invencibilidade, trava de mira, kunai. *Pronta quando bater num boneco de treino for satisfatório.*
6. **Furtividade e inimigos**: Kawauso (visão, luz, suspeita, reverência), Afogados, apagar lanternas, ataque furtivo. *Pronta quando dar para passar por uma patrulha sem lutar, e lutar também for possível.*
7. **Dungeon**: Templo dos Sinos Afundados (chave, porta, puzzle de maré, sapatos *mizugumo*, chefe Abade). *Pronta quando der para jogar do começo ao fim.*
8. **Acabamento**: save, som, menus, otimização e deploy.

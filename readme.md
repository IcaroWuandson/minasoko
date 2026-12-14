# Minasoko

[![CI](https://github.com/IcaroWuandson/minasoko/actions/workflows/ci.yml/badge.svg)](https://github.com/IcaroWuandson/minasoko/actions/workflows/ci.yml)
[![Código: MIT](https://img.shields.io/badge/c%C3%B3digo-MIT-blue)](LICENSE)
[![Arte: CC BY-NC-SA 4.0](https://img.shields.io/badge/arte-CC%20BY--NC--SA%204.0-lightgrey)](LICENSE-ASSETS.md)
[![Versão](https://img.shields.io/github/v/release/IcaroWuandson/minasoko?label=vers%C3%A3o)](CHANGELOG.md)
[![Abrir no Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/IcaroWuandson/minasoko)

Jogo de ação e aventura 3D com ninjas, para navegador. **Jogar: https://minasoko.pages.dev**

![Minasoko em 9 segundos: a tela de início com a Nagi junto da fogueira à beira do lago; a Nagi correndo pela vila, entre bordos e bambus, com o monte nevado ao fundo; a Nagi atravessando o lago nas costas do Mogu; e um combo de espada no boneco de palha do pátio de treino](docs/previews/demo.gif)

> **In English:** Minasoko is a third-person 3D action-adventure browser game about ninjas in a
> fictional feudal Japan, with a retro-realistic PS2-era look, built with TypeScript, Three.js and
> Rapier. You can [play it here](https://minasoko.pages.dev). The project, its docs and its code
> comments are written in Brazilian Portuguese, but contributions in English are welcome: see
> [CONTRIBUTING.md](CONTRIBUTING.md#in-english).

## Sobre o jogo

Ninjas num Japão feudal fictício: uma província de montanhas, florestas, lagos e litoral, com as
terras baixas afundadas por uma enchente. A Nagi atravessa esse mundo com o Mogu, um kappa, entre a
maré, a furtividade e a espada. Visual retrô realista, como num jogo de ninja da era PS2.

Design: [mundo](docs/design/world-setting.md) · [personagens](docs/design/characters.md) ·
[direção de arte](docs/design/art-direction.md) · [mecânicas](docs/design/mechanics.md) ·
[roadmap](docs/design/mechanics.md#roadmap) · [pendências e próximos passos](docs/next-steps.md)

## Rodando

Precisa do Node 26, o mesmo do CI (com o nvm, `nvm use` lê o `.nvmrc`). Sem instalar nada: o botão
**Abrir no Codespaces** lá em cima monta o ambiente no navegador, já com as dependências.

```bash
npm install          # instala os dois workspaces
npm run dev          # frontend (http://localhost:5173) + backend (http://localhost:3001)
npm run dev:front    # só o jogo
npm run build        # build dos dois
npm run typecheck
npm test             # testes do jogo (Vitest, física real sem tela)
npm run assets:build -- nagi   # gera um modelo pelo Blender (sem argumento, lista os modelos)
```

O jogo **não depende** do backend: o save fica no navegador e o deploy do frontend é estático.
Em dev, o Vite repassa `/api/*` para o backend.

Os testes ficam em `frontend/tests/`. `tests/support/player-sim.ts` simula a Nagi com a física de
verdade e um input falso; use-o para novos testes de movimento.

## Estrutura do repositório

```
minasoko/
  docs/        documentos de design, pendências e as prévias de referência
  tools/       scripts do Blender que geram os modelos e a otimização do build
  assets-src/  arquivos .blend e texturas gerados (para abrir e conferir no Blender)
  frontend/    o jogo (TypeScript + Vite + Three.js + Rapier): roda sozinho, build estático
  backend/     API opcional (Fastify): save na nuvem agora; ranking e contas depois
```

**Convenção:** nomes de arquivos e pastas sempre em inglês e kebab-case (`player-controller.ts`);
conteúdo (comentários, docs, textos do jogo) em pt-BR. Classes e identificadores continuam em inglês.

## Atalhos de desenvolvimento

As cenas também ficam no seletor "Cena" do painel de debug (tecla `` ` ``). Na versão publicada,
os atalhos (`?scene=`, `?notitle`, `?map=`, `?model=`, `?tide=`) só valem junto com `?debug`.

| Endereço | Cena |
|---|---|
| http://localhost:5173 | o jogo: abertura, tela de início no acampamento e o mapa principal. `?notitle` pula a abertura e a tela de início |
| http://localhost:5173/?notitle&map=iwane | abre direto num mapa: `minasoko` (água), `iwane` (terra), `homura` (fogo) ou `templo` (a primeira dungeon) |
| http://localhost:5173/?scene=test | fase de movimento, com o pátio de treino além do túnel (bonecos de palha e o giratório) |
| http://localhost:5173/?scene=viewer&model=nagi | visualizador: o modelo gira num pedestal, com a luz do jogo |

No jogo, passa-se de um mapa para outro pelos portões (torii) na borda; ao templo, pela porta
trancada no Alagado.

Modelos do visualizador (`?scene=viewer&model=<nome>`):

- **Personagens:** `nagi`, `mogu`, `villager-man`, `villager-woman`
- **Inimigos:** `kawauso`, `kurozumi-soldier`, `funayurei`, `nure-onna` e o chefe `abade`
- **Árvores:** `tree-pine`, `tree-cedar`, `tree-maple`, `tree-bamboo`
- **Pedras e grama:** `rock-boulder`, `rock-field`, `rock-shore`, `rock-pebbles`, `grass`
- **Pássaros** (de asas abertas): `bird-crow`, `bird-heron`, `bird-sparrow`, `bird-kite`
- **Animais:** `animal-deer`, `animal-fox`, `animal-tanuki`, `animal-boar`, `carp` (as três carpas lado a lado)
- **Construções** (paradas, com a colisão ligada: dá para subir nelas): `house-minka`,
  `storehouse-kura`, `watchtower`, `gate-wall`, `shrine-hall`, `pagoda`

## No jogo

### Jogo salvo

O jogo salva sozinho no navegador (localStorage, `minasoko.save.v1`): a cada 15 s de jogo, ao
pausar (inclusive quando a aba sai da frente) e ao chegar em outro mapa por um portão. Guarda o
mapa, o último lugar seco em que a Nagi pisou, para onde ela olha e o prato do Mogu
(`frontend/src/core/save-game.ts`). Com um jogo salvo, a tela de início troca "Jogar" por
**Continuar** (pula a abertura e o acampamento) e **Novo jogo** (pede confirmação e apaga o
salvo). Os atalhos `?notitle` e `?map=` não leem nem gravam o save.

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

## Código

### Stack

| Camada | Escolha |
|---|---|
| Linguagem e build | TypeScript + Vite 8 |
| Renderização | Three.js r187 (WebGLRenderer) |
| Física e colisão | Rapier (`@dimforge/rapier3d-compat` 0.21), KinematicCharacterController |
| Animação | AnimationMixer + máquina de estados própria |
| IA dos inimigos | Máquina de estados própria, com A* sob demanda (a maré não precisou de navmesh: as rotas nascem com a alta) |
| Arquitetura | Vanilla, entidades e sistemas simples, sem ECS e sem R3F; loop com passo fixo |
| Arte | Blender por scripts (`tools/blender/`) → .glb; textura pintada por código com Perlin noise |
| Level design | Blender com convenção de nomes (abaixo) |
| HUD e menus | HTML/CSS por cima do canvas |
| Controles | Teclado + mouse (pointer lock) + Gamepad API |
| Áudio | Web Audio via `THREE.AudioListener`, sons e música sintetizados |
| Save | localStorage → IndexedDB → (opcional) backend |
| Debug | lil-gui, stats-gl, debug render do Rapier e a linha de estado da Nagi; tudo escondido ao abrir, a tecla `` ` `` liga (só no `npm run dev` ou com `?debug` no endereço) |

### Frontend: `frontend/src/`

`main.ts` monta o jogo. Cada pasta:

| Pasta | O que tem |
|---|---|
| `core/` | loop com passo fixo (60 Hz + interpolação), input, física, assets, áudio, ruído (`noise.ts`: Perlin e fBm com semente), configurações, qualidade, save |
| `player/` | a Nagi: controle (Rapier), câmera, modelo e animação, lenço, golpes, defesa, vida, trava de mira |
| `combat/` | quem leva golpe (`targets.ts`), bonecos de treino e as ferramentas: kunai, pedrinha, fumaça, makibishi, dardo de sono |
| `characters/` | o que os personagens além da Nagi têm em comum: carregar o modelo e a pose de quem anda em duas pernas |
| `companion/` | o Mogu: seguir, nadar, o prato d'água, os gestos, a montaria e o comando contextual |
| `enemies/` | inimigos: tipos, onde fica cada um, sentidos (visão e ouvido), o cérebro (ronda → suspeita → alerta → busca), táticas e ataques |
| `villagers/` | aldeões: postos, trabalhos, gestos e a vila que reage à Nagi e ao Mogu |
| `wildlife/` | pássaros, animais e carpas |
| `world/` | mapas, relevo e terreno, mata, construções e colisão, caminhos, riachos, lanternas, maré, mecanismos do templo, furtividade |
| `render/` | estilo PS2 (`retro-material.ts`), água, céu, vento, chamas, efeitos; `glsl-perlin.ts` é o mesmo ruído do `noise.ts` no shader |
| `dialogue/` | conversas: o roteiro, quem fala, o diretor, as marcas do save, a voz das letras, os retratos |
| `story/` | a abertura em pergaminho, os objetivos e o diário |
| `title/` | a tela de início: o acampamento e o passeio de câmera |
| `inventory/` | inventário, arte dos itens e uso |
| `progress/` | conquistas |
| `ui/` | HUD, menus, mapa, bússola, barra de atalhos, caixa de diálogo, dicas |
| `data/` | config ajustável, esqueletos gerados pelo Blender, itens, teclas e paleta |

Assets ficam em `frontend/public/assets/` (`models`, `textures`, `icons`, `portraits`, `levels`).

### Backend: `backend/src/`

```
server.ts           Fastify + CORS
config.ts           PORT, HOST, DATA_DIR, CORS_ORIGIN via env
routes/health.ts    GET  /api/health
routes/saves.ts     GET/PUT/DELETE /api/saves/:slot
storage/            file-save-store.ts (JSON em disco). Trocar por banco quando houver contas
```

Ainda não tem autenticação: não exponha publicamente antes disso.

## Arte

### Modelos: Blender por scripts

Cada modelo é um script em `tools/blender/build-<modelo>.py`, que roda sem abrir a janela
(`npm run assets:build -- <modelo>`; precisa do Blender: `brew install --cask blender`) e gera:

| Arquivo | Para quê |
|---|---|
| `assets-src/<modelo>.blend` | abrir no Blender e conferir (não salve por cima: o script recria) |
| `docs/previews/<modelo>.png` | imagem de prévia para aprovação (local, fora do git; ver abaixo) |
| `frontend/public/assets/textures/` | texturas que se repetem (ex.: `terrain-textures` gera as do chão) |
| `frontend/public/assets/models/<modelo>.glb` | o que o jogo carrega |

`tools/blender/lib/` tem o que os scripts compartilham: `mesh.py` (malha por anéis), `textures.py`
(pintura com Perlin noise), `rig.py` (esqueleto), `preview.py` (render), `export.py` e, para as
construções, `architecture.py` (kit de peças que já emitem a colisão) e `arch_style.py` (medidas).
Uma construção nova começa copiando `build-house-minka.py`; `build-arch-kit-test.py` mostra todos os
tipos de telhado e de parede e gera a peça que os testes usam (`frontend/tests/fixtures/`).
Os ossos saem alinhados com o mundo, então as animações escritas em código valem direto no `.glb`.

Os retratos das conversas saem do `.blend` do personagem, sem refazer o modelo:
`npm run assets:build -- portrait` (ou `blender -b -P tools/blender/build-portrait.py -- nagi`,
`mogu`, `tsubame`, `ume`, `shio`, `masu`) gera um busto por expressão em
`frontend/public/assets/portraits/` e a prévia `docs/previews/portraits-<id>.png`; o que muda a cara
de cada expressão fica em `lib/portrait.py`.

Orçamentos de triângulos e textura: [direção de arte](docs/design/art-direction.md).

### Prévias no repositório

As prévias de aprovação são geradas de novo pelos scripts e ficam fora do git (`.gitignore`), para o
repositório não pesar. Só estas ficam versionadas, como referência do mundo e dos personagens:

| Arquivo | O que mostra |
|---|---|
| [`demo.gif`](docs/previews/demo.gif) | o GIF do topo: tela de início, a vila, o Mogu no lago e a espada no pátio de treino |
| [`title-screen.png`](docs/previews/title-screen.png) | a tela de início: a Nagi junto da fogueira, à beira do lago, com o menu |
| [`world-main-map.png`](docs/previews/world-main-map.png) | Minasoko vista do alto: vale entre colinas, lago, vila por bairros, santuário, castelo e praia |
| [`world-map.png`](docs/previews/world-map.png) | planta do mapa principal: relevo, caminhos de terra batida e o terreno de cada construção (frente em vermelho) |
| [`title-tour.png`](docs/previews/title-tour.png) | os quadros do passeio de câmera da tela de início (lago, vila, santuário e vista aérea) |
| [`bond-gestures.png`](docs/previews/bond-gestures.png) | gestos do Mogu e da Nagi nas microinterações (usada em [personagens](docs/design/characters.md)) |

Para versionar outra prévia, acrescente uma exceção `!docs/previews/<arquivo>.png` no `.gitignore`.

### Convenção de nomes no Blender (mapas)

| Nome do objeto | Vira |
|---|---|
| `*_col` | colisor fixo (trimesh), malha invisível |
| `spawn_*` | ponto de spawn (`spawn_player`, `spawn_goblin_1`) |
| `chest_*` | baú |
| `door_*` | porta |
| `trigger_*` | gatilho (sensor) |

### Otimizando um modelo

Os `.glb` do git ficam como o Blender exporta. O `npm run build -w frontend` roda depois do Vite o
`tools/optimize-assets.mjs`, que reescreve os modelos do `dist` com Meshopt (sem quantizar posição e
UV, que o jogo lê crus) e confere cada um contra o original; as texturas viram WebP sem perda. O KTX2
fica desligado (`MINASOKO_KTX2=1`, exige o `toktx`).

## Deploy

O jogo vai para o **Cloudflare Pages** pelo GitHub Actions (`.github/workflows/deploy.yml`): cada
push na `main` publica em produção (https://minasoko.pages.dev) e cada PR ganha uma prévia com
endereço próprio, comentado no PR. Só o frontend é publicado; **o backend não vai para o ar** (o
save fica no navegador). O `ci.yml` roda typecheck, testes e build em todo PR.

PRs vindos de fork não recebem os secrets: o build roda e o deploy da prévia é pulado.

Configuração (uma vez só, pelo mantenedor):

1. **Projeto:** no painel do Cloudflare, *Workers & Pages → Create → Pages → Use direct upload*,
   nome `minasoko`, branch de produção `main` (pode subir qualquer pasta na primeira vez; o
   workflow sobrescreve). Ou pelo terminal: `npx wrangler pages project create minasoko --production-branch=main`.
2. **Token:** *My Profile → API Tokens → Create Token → Custom token*, permissão
   **Account → Cloudflare Pages → Edit**, restrito à sua conta.
3. **Secrets:** no GitHub, *Settings → Secrets and variables → Actions → New repository secret*:
   `CLOUDFLARE_API_TOKEN` (o token) e `CLOUDFLARE_ACCOUNT_ID` (o *Account ID*, na página inicial da
   conta no painel, ou em *Workers & Pages*). Sem eles o workflow faz o build e pula o deploy, sem falhar.

**Prévia de um PR:** o deploy comenta no PR dois endereços: o do commit e o da branch
(`<branch>.minasoko.pages.dev`, sempre a última). Também aparecem no resumo da execução em *Actions*.

**Conferir local antes:** `npm run build -w frontend` e depois `npx vite preview` dentro de
`frontend/` (http://localhost:4173). O `vite preview` não lê o `frontend/public/_headers` (cache e
tipos do Pages); ele só vale no Cloudflare.

## Como contribuir

Toda ajuda é bem-vinda: código, arte, testes jogando, documentação. Comece pelo
[CONTRIBUTING.md](CONTRIBUTING.md) e pelas issues marcadas
[`good first issue`](https://github.com/IcaroWuandson/minasoko/labels/good%20first%20issue).
Dúvidas e ideias soltas vão para as
[Discussions](https://github.com/IcaroWuandson/minasoko/discussions). Quem participa segue o
[código de conduta](CODE_OF_CONDUCT.md). O que muda em cada versão fica no
[CHANGELOG](CHANGELOG.md).

### Colaboradores

[![Quem já contribuiu com o Minasoko](https://contrib.rocks/image?repo=IcaroWuandson/minasoko)](https://github.com/IcaroWuandson/minasoko/graphs/contributors)

## Licença

- **Código** (`frontend/src`, `frontend/tests`, `backend`, `tools`, inclusive os scripts do
  Blender): [MIT](LICENSE).
- **Arte e design** (modelos, texturas, ícones, retratos, prévias, `assets-src/`,
  `frontend/public/assets/`, `docs/design/`, os personagens e o mundo de Minasoko):
  [CC BY-NC-SA 4.0](LICENSE-ASSETS.md). Pode remixar com crédito e mesma licença, sem uso comercial.

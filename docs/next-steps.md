# Pendências e próximos passos

> Atualizado em 2026-12-14, com a fase 8 pronta e aprovada (e os ajustes de maré, combate e
> dungeon) e os modelos da fase 7 aprovados. As fases são as do
> [roadmap de mecânicas](design/mechanics.md#roadmap).

## Onde estamos

| Fase | Situação |
|---|---|
| 1. Movimento | ✅ pronta (andar, correr, pular, agachar, pendurar e subir bordas) |
| 2. Personagem | ✅ aprovada em 2026-12-11 (Nagi com 11 animações em código e lenço com vento) |
| Troca de assets (retrô realista) | tudo aprovado até 2026-12-11; fechada com as carpas do lago |
| 3. Água e Mogu | ✅ pronta: água com ondas, raso (mais lento) e fundo, Mogu seguindo e evitando a luz, prato d'água, microinterações, resgate, montaria, comando contextual, jato d'água e lanternas de pedra acesas |
| Vida e inventário (adiantados das fases 5 e 8) | ✅ pronta: vida, morte e checkpoint, modelo de inventário, barra de atalhos, tela de inventário e os 23 itens da lista, com modelo 3D e ícone |
| 5. Combate | ✅ pronta: dano nos alvos, bonecos de treino com os modelos, esquiva no rolamento, empurrão ao levar golpe, trava de mira com passos de guarda, inimigos que levam golpe, desmaiam, levantam e atacam com aviso, a kunai e o jato do Mogu empurrando. Nova, aguardando aprovação: a defesa (aparar, bloquear com postura, esquiva perfeita e contra-golpe; §7) |
| 6. Furtividade e inimigos | ✅ pronta: visibilidade, esconderijos, ruído, visão e ouvido, o ciclo ronda → suspeita → alerta → busca → volta, marcas acima da cabeça, ataque furtivo, reverência do kawauso, as ferramentas (pedrinha, fumaça, makibishi, dardo de sono), os disfarces (máscara kawauso, salvo-conduto), os aldeões como testemunhas e as lanternas de papel penduradas nos mapas |
| 4. Maré | ✅ pronta: ciclo de 6 min com Perlin, sino da maré, banco de areia e porão afundado que só a baixa abre, estacas e marca da máxima nas construções, destroços que boiam |
| 7. Dungeon | ✅ pronta: a porta trancada do templo no Alagado, o mapa do templo (átrio, pátio alagado, sala do recipiente, câmara dos sapatos, lago do claustro, Salão dos Sinos), águas controladas por sino, balança e comporta, os sapatos *mizugumo*, o Abade em três fases e os objetivos do templo. Os 7 modelos novos aprovados em 2026-12-13 |
| 8. Acabamento | ✅ pronta: save com versão, migração, exportar e importar; canais de som (ambiente, vozes), sons e música novos; menus (acessibilidade, dados, créditos, fim do templo); otimização no build; CI e deploy no Cloudflare Pages. Aprovada em 2026-12-13 |

Além de Minasoko, Iwane e Homura existem como mapas-rascunho, ligados pelos portões (torii), e o
templo, a primeira dungeon, pela porta do Alagado.

## 1. Aprovações

**Aguardando aprovação:** a defesa da Nagi (§7), jogando: os números, os sons e as poses.

Aprovados em 2026-12-13: os 7 modelos do templo (`temple-door`, `temple-hall`, `temple-cloister`,
`sunken-bell`, `sluice-balance`, `temple-ruins` e o chefe `abade`), a dungeon e a fase 8 inteira,
com os números novos de maré, furtividade, jato, marcas, Abade e *mizugumo* (§6), e as versões
detalhadas (kit 2) dos bichos.

Tudo o que estava aguardando aprovação foi aprovado em 2026-12-11: a fase 2 (animações da Nagi e o
lenço), as árvores, o terceiro lote de construções (com as pontes), o mapa principal, pedras e
grama, pássaros, animais, Mogu, inimigos e aldeões, os documentos de
[províncias](design/provinces.md) e do [roteiro da abertura](design/intro-script.md) e a
[direção de arte](design/art-direction.md). Modelos novos (as carpas, por exemplo) seguem o mesmo
caminho: prévia gerada com `npm run assets:build -- <modelo>` (em `docs/previews/`, fora do git) ou
vista no visualizador (`?scene=viewer&model=<modelo>`), e aprovação antes de entrar no jogo.

## 2. Pendências técnicas e de limpeza

- **Backend sem autenticação** (`backend/src/routes/saves.ts`): fica como está por decisão de
  2026-12-11. O jogo salva no navegador e não usa o backend; ele serve só para desenvolvimento e
  não deve ser publicado. Contas, ranking e save na nuvem ficaram fora da fase 8
  (decisão de 2026-12-13): o deploy é só estático.
- **Histórico do git reescrito em 2026-12-11** (prévias removidas): clones antigos precisam ser
  clonados de novo.

### Otimização do build (fase 8), medida em 2026-12-13

O `npm run build -w frontend` roda o `tools/optimize-assets.mjs` depois do `vite build`: os `.glb`
do `dist` ganham Meshopt (os do git ficam como o Blender exporta), os PNG de `assets/textures` viram
WebP sem perda (os mesmos pixels) e os `.map` saem do `dist` para `frontend/dist-maps/`. Medido com
o `vite preview` e um robô no Chrome headless (1280×720, sem cache):

| | antes | depois |
|---|---|---|
| `dist` | 86,8 MB | 41,4 MB |
| modelos (119 `.glb`) | 53,6 MB | 28,5 MB |
| texturas compartilhadas (44) | 5,35 MB PNG | 3,52 MB WebP |
| JS | 1 chunk de 5,98 MB + `.map` de 11,5 MB publicado | jogo 0,88 + three 0,74 + rapier 4,33 MB; sem `.map` |
| fonte | woff + woff2, 7,8 MB (japonês num arquivo de 3,6 MB) | só woff2, em fatias: 0,2–0,3 MB baixados |
| baixado até o título | 46,0 MB | 23,2 MB |
| baixado até jogar em Minasoko | 55,4 MB (com a Nagi HD) | 23,1 MB (a HD só ao abrir a mochila) |
| baixado até jogar no templo | 33,6 MB | 13,2 MB |
| draw calls Minasoko / templo | 1303 / 508–513 | 1303 / 516 |

FPS no robô: ~60 nos dois (preso no vsync do headless; não distingue). **KTX2** das texturas
compartilhadas: pronto no script (`MINASOKO_KTX2=1`, pede o `toktx` do KTX-Software), mas não
gerado: o `toktx` não está nesta máquina. Quando estiver (no CI, o passo comentado no `ci.yml`),
falta o comparativo lado a lado e, aprovado, o carregador pedir `.ktx2`.

## 3. Lapidação (antes da fase 4)

Feito em 2026-12-11, com o que existe hoje (sem modelo novo):
- **A vila viva:** a Nagi cumprimenta os aldeões (Interagir) e eles respondem; eles reagem ao Mogu
  (reverência ou desconfiança; a aldeã do poço enche o prato dele), ao que ela faz (correr, rolar,
  golpear perto), às lanternas que apagam (olham, apontam e alguém vai reacender) e uns aos
  outros (acenos, conversas, enxugar a testa). Detalhes em [personagens](design/characters.md).
- **Primeiros minutos:** um tutorial só no jogo novo ("Jogar" ou "Novo jogo"; continuar não mostra
  nada): dicas que aparecem uma vez cada (andar, correr, pular, chamar o Mogu, comando, mapa), com
  as teclas do jogador; dá para desligar em
  Configurações → Acessibilidade e texto → "Dicas na tela". Saindo do acampamento, a ponte arqueada ganhou um par
  de lanternas e uma aldeã passa por ali com o balde.

Também saiu da tela a linha de estado ("no chão · 0,0 m/s"): ela e o painel de debug agora só
aparecem com a tecla `` ` ``. Depois entraram o **prato do Mogu na tela** (uma tigelinha no canto
de baixo, com o risco dos 30% do jato; discreta cheia e parada, acesa quando muda, pulsando abaixo
do risco) e o **aviso do botão de interagir** em cima de quem recebe ("E · Cumprimentar",
"Acender", "Subir no Mogu", "Reverência").

Depois entraram os **sons do lugar**, sintetizados (sem arquivo) e posicionais: o riacho correndo e
as cascatinhas nas soleiras, as ondas do mar, as marolas do lago, o Mogu chapinhando ao nadar, o
trabalho dos aldeões (vassoura, enxada, roldana e balde do poço, palha do varal, rede, fardo
largado, passos), o sino do templo a cada um ou dois minutos e o crepitar das lanternas acesas.
Ficaram de fora os sons dos bichos e da mata (pássaros, cigarras, bambuzal); os toques de impacto
(poeira, respingos, câmera) entraram depois, com a locomoção.

O **mapa ganhou zoom**: três níveis (região, bairro, perto), abrindo centrado na Nagi. Q/E, LB/RB ou
a roda do mouse trocam o nível; setas, analógico ou arrastar movem. As trilhas de Minasoko viraram
linha tracejada, nítida em qualquer zoom, e o papel ampliado é pintado mais fino, aos pedaços, no
tempo livre. Depois entraram as **construções e os lugares**: a planta de cada peça (medida do
próprio modelo) como carimbo de tinta, o chão batido dos terrenos, os nomes dos bairros e marcos
(`places` de cada mapa) sempre, os das construções com zoom, e os portões para as outras regiões
(torii vermelho, seta e o nome do destino; fora da janela, presos na borda). Depois, o
**marcador do jogador**: Enter (na mira, com zoom) ou um clique põe um só, em qualquer mapa, e de
novo em cima dele tira; vai no save. Uma faixa de rumo no alto da tela mostra para que lado ele
fica e a quantos metros (com os pontos cardeais); em outro mapa, aponta para o portão que leva lá,
se houver um direto. Por fim, o **rumo da história**: três objetivos (vila, santuário, Iwane) que
se cumprem ao chegar perto, no mapa e na faixa, salvos no jogo. Regras em
[mecânicas](design/mechanics.md#mapa-marcador-e-rumo).

Depois, a **Nagi ganhou corpo nas ações** ([regras em mecânicas](design/mechanics.md#gestos-e-reações-da-nagi)):
gestos de acender lanterna, pegar do chão (parada, ou só o braço andando), comer o onigiri, dar o
pepino ao Mogu, receber presente e largar item, com o efeito no instante certo do gesto e ela
virada para o alvo. E **reações**: ela sente o golpe (recuo, pausa curta, clarão e tranco na
câmera), cai de joelhos antes de a tela escurecer e se levanta diante da lanterna, sacode a água ao
sair dela, hesita diante da água funda e se equilibra na beira de quedas. Por fim, a **vida
parada**: gestos à toa quando fica parada (lenço, céu, alongar, katana, sandália), fôlego que acaba
correndo (ofegante, mãos nos joelhos) e um olhar que procura o que interessa (o alvo do botão, um
inimigo, um item no chão), não só o Mogu.

Depois, a **locomoção** ([regras em mecânicas](design/mechanics.md#gestos-e-reações-da-nagi)), só
pose e efeito, sem mudar o controle: a cabeça vira antes do corpo nas curvas, passinhos ao girar
parada, freada de passo e derrapagem, o corpo inclinado na rampa, mãos acima da água no raso, a mão
na parede; poeira, respingos e ondinhas nos pés; e a câmera que abre o campo de visão correndo,
inclina nas curvas e cede no pouso forte.

Adiantado da fase 5, o **combo da Nagi** ([golpes em mecânicas](design/mechanics.md#combate)): o 3º
golpe virou um kesa-giri com uma mão (antes erguia os dois braços), cada golpe tem os seus tempos
numa tabela, o acerto para a pose e dá um tranco na câmera, e entraram o corte em avanço (correndo),
o giro (1, 2 e pausa), o corte subindo (rolando), as rasteiras (agachada), dois cortes no ar e o
mergulho. Os golpes ainda só empurram caixas: dano, inimigos que reagem e trava de mira continuam
na fase 5.

Depois, as **microinterações do Mogu** ([cenas em mecânicas](design/mechanics.md#microinterações-com-a-nagi),
[vocabulário em personagens](design/characters.md)): vida própria (senta esperando, prova o prato,
pega mosquito, boceja, boia de costas e esguicha, se sacode ao sair da água, cabisbaixo com o prato
seco), reações à Nagi (aflito no golpe, tapa os olhos na queda, imita os gestos dela, abana, pula para
trás do giro, oferece as costas quando ela hesita na água funda, puxa a manga na beira), dicas (aponta
itens que ela não viu, lanternas apagadas e a água quando o prato seca) e a montaria (afunda com o
peso, olha para trás, ela se segura nas curvas, onda na frente).

E as **microinterações dos aldeões** ([a vila viva em personagens](design/characters.md#a-vila-viva-frontendsrcvillagersvillage-directorts)):
reagem à Nagi nova (olham o combo e aplaudem o final, mão na boca no golpe e na queda, "desce daí"
no telhado, "não, não" na água funda), vida própria no trabalho (pausas variadas, o sino do templo,
espantam os corvos do varal, olham o cervo, ajeitam o fardo), o Mogu novo (riem das graças dele, quem
desconfia vai se acostumando, a aldeã do poço acena) e trocas (ela dá pepino e onigiri, eles devolvem
o que ela deixa cair, apontam a lanterna apagada e aprovam quando ela acende).

## 4. Vida e inventário

A estrutura de vida e de itens entra antes da fase 4, em cinco partes, cada uma num PR
([regras em mecânicas](design/mechanics.md#vida-checkpoints-e-itens)):

1. ✅ **Vida:** 5 pinceladas de 2 pontos acima do lugar da barra de atalhos, invencibilidade depois do
   golpe, volta com a vida cheia ao zerar, vida no save e pasta "Vida" no painel de debug.
2. ✅ **Morte e checkpoint:** retorno à última lanterna acesa (acender ou passar perto), dano na
   queda no vazio e no resgate falho, ponto de retorno no save.
3. ✅ **Modelo de inventário:** catálogo de itens vazio (mais um item de teste só em desenvolvimento),
   36 espaços com pilhas, itens-chave à parte, uso de itens por registro, inventário no save.
4. ✅ **Barra de atalhos:** 9 espaços no centro de baixo, teclas 1–9, roda do mouse, d-pad, usar (R/LT).
5. ✅ **Tela de inventário:** mochila 3×9 e aba de itens-chave (tecla I e menu de pausa), com mouse,
   teclado e controle.

Os primeiros itens de verdade já existem: **onigiri** (cura 1 pincelada) e **pepino** (enche parte
do prato do Mogu). Os aldeões os dão quando a Nagi os cumprimenta: o lavrador, pepino; quem seca o
arroz e o velho sentado, onigiri. Também ficam no chão, pegos ao passar por cima: a merenda do
acampamento, os pepinos da horta e onigiris na casa de chá e no armazém. E dá para largar itens da
mochila no chão (G; Shift+G, a pilha toda).

Depois entraram **todos os itens da lista** ([mecânicas](design/mechanics.md#lista-de-itens)), com o
efeito que dá para ter hoje:
- funcionando: peixe assado (presente do pescador), chá de ervas (cura aos poucos, na casa de chá),
  água da fonte termal (em Homura), selo de tinta (+1 pincelada no máximo, segredo atrás do
  pagode), cabaça d'água (presente da aldeã do poço: enche o prato do Mogu e volta a encher na
  água), lanterna de papel (na faixa da Nagi, o Mogu foge da luz; só no debug), corda, pérola e
  minério (só se carregam) e as moedas *mon*, num contador à parte;
- no catálogo, sem uso até a fase deles: kunai, bomba de fumaça, pedrinha, *makibishi*, dardo de
  sono e os itens-chave (*mizugumo*, chave do templo, *kaginawa*, *tegata*, máscara Kawauso). O
  inventário mostra "Ainda não dá para usar.".

Junto saiu uma correção: dar o pepino ao Mogu rodava o efeito duas vezes e gastava dois.

✅ **Arte dos itens:** os 23 itens têm modelo 3D pelo Blender (kit comum em
`tools/blender/lib/item.py`), usado no chão (no lugar da plaquinha), na mão da Nagi e na lanterna da
faixa, e o ícone renderizado dele na barra, na mochila e na aba de itens-chave
([mecânicas](design/mechanics.md#lista-de-itens)). Junto saiu uma correção: o peixe na mão ficava
escondido dentro do braço.

✅ **Caixa de diálogo:** conversas com retrato de cada lado (quem fala aceso), caixa de papel com o
nome no selo, letras entrando com voz, ações entre colchetes (o Mogu só responde assim), escolhas
com marcas no save, a câmera enquadrando os dois, velocidade do texto e avanço automático nas
configurações ([mecânicas](design/mechanics.md#conversas)). Os retratos são renders do Blender
(Nagi, Mogu e Tsubame, cinco expressões cada) e a primeira conversa de verdade é a da Tsubame, a
mensageira, que anda pela praça de Minasoko: "Conversar" no botão de interagir, escolhas que ela
lembra no save e o histórico das falas (L / X).

✅ **Mais conversas:** a Ume (barqueira velha, na Beira do Alagado), a Shio (mergulhadora *ama*, na
praia dos pescadores) e o Masu (carpinteiro, na oficina), cada um com modelo, retratos e conversa.
As conversas perguntam pelo mundo na hora (a maré de agora, a chave, o portão, os sapatos, o Abade),
e depois do Abade cada um comenta o templo; a Tsubame deixa escapar o que não devia saber.

## 5. Próximos passos

Em ordem, cada um termina com algo jogável.

1. **A Vila das Palafitas:** o mapa da vila, para onde a Ume, a Shio, o Masu e a Tsubame se mudam;
   a travessia de barco da Ume (com o cais), a missão da madeira do Masu (`masu:madeira`) e a
   descoberta do segredo da Tsubame (a escolha de confiar nela de novo).
2. **KTX2 das texturas:** com o `toktx` instalado (no CI), gerar o comparativo e aprovar.

## 6. O que mudou nos números (fase 8, aprovado em 2026-12-13)

Medidos com robôs e simulações, aprovados pelo usuário. Cada um tem o motivo comentado no config;
se algo destoar jogando, o lugar de mexer está entre parênteses.
- **Maré** (`tideConfig`, `world/tide-flats.ts`): a baixa desceu para −1,05 m e o banco para −0,85 m
  (dá pé só até ~+0,2 m); o sino segura 45 s (era 60); a fala do banco não foi vista no jogo; o mar
  em três pontos; a baixa mais funda expõe mais lodo no mundo todo.
- **Furtividade** (`stealthConfig`, `enemyAiConfig`): agachada passa a ~4 m de um kawauso; em pé a 8 m,
  ~1 s até a marca laranja e mais ~1 s até o alerta.
- **Jato do Mogu** (`jetPushConfig`): nenhuma ronda de kawauso passa perto de água funda (a mais
  perto fica a 54 m); o jato leva até a água quem a Nagi atrair até a margem.
- **Marcas** (`enemyMarksConfig`): o tamanho perto e a 20–25 m.
- **Abade** (`abbotConfig`): 180 de vida, a guarda depois de 2–3 golpes seguidos e o contra de 0,5 s; a
  pose da guarda (só em código, não vista); o pátio na alta (cais só 8 cm acima d'água).
- **Mizugumo:** 4,7 s de fôlego.
- **Som:** nenhum som novo foi ouvido, só medido: o gemido da Nagi, o "?" e o "!" de cada inimigo
  (e o baque de tambor no "!"), pássaros, sapos (a detecção do Alagado é por heurística: ver se
  aparecem na praia na baixa), a música de luta e a do Abade.
- **Menus:** as 6 abas quebram em duas linhas; importar e apagar dados só na tela de início; o
  "reduzir movimento" vale na hora para câmera e menus, e para a abertura, o véu e a conversa só ao
  recarregar; o tempo jogado conta também nas conversas.
- **Otimização:** normais e oclusão em 8 bits nas construções e bichos (nos prints não se vê
  diferença); a primeira abertura da mochila espera a Nagi HD baixar.

## 7. Defesa da Nagi (aguardando aprovação)

Um botão só, Guarda (L, botão do meio do mouse, RB; correr no controle ficou no L3): aparar no
aperto, bloquear segurando (com a postura e a guarda quebrada), esquiva perfeita no começo do
rolamento (câmera lenta) e o contra-golpe que sai de qualquer um dos dois. Regras, números e o que
cada golpe aceita em [mecânicas](design/mechanics.md#combate); números em `defenseConfig` e na pasta
"Defesa" do painel de debug. Conquistas novas: "Aço que cede" (10 aparos) e "Por um fio" (5
esquivas perfeitas). Quatro dicas novas na Ajuda (Movimentos).

O que conferir jogando:
- **A janela do aparo** (0,18 s) contra a estocada do soldado e a investida do kawauso: dá para
  pegar pelo preparo (o brilho vermelho e o som)? Se ficar difícil, abrir para 0,22 s.
- **A postura:** quantos golpes o bloqueio aguenta. Hoje um golpe de dano 2 enche 3 de 10 (2 × 1,5): a
  quarta estocada seguida quebra a guarda (a terceira, se for uma de dano 2 depois de outras), e o que
  esvazia entre elas (0,8 s, depois 2,5 por segundo) dá mais folga. Se ficar fácil demais, `postureCost` 2. E se o traço
  abaixo da vida se lê.
- **A esquiva perfeita:** rolar até 35% do rolamento (de 12% a 35%, os iframes começam em 12%); a
  câmera lenta (×0,35 por 0,45 s) não pode enjoar repetida.
- **O contra-golpe:** dano 3 com o castigo do cambaleio (×2) tira 6; ver se não fica forte demais
  contra o Abade (aparado, cambaleia 1,2 s).
- **O giratório do treino:** o braço alto se apara (ricocheteia) e se bloqueia; é o lugar de treinar.
- **Os sons** do aparo, do bloqueio, da guarda quebrada e da esquiva perfeita (sintetizados, só
  medidos).
- **Dica do Mogu:** não há dica da defesa no `HintScout` (ele só aponta itens e lanternas, e uma dica
  de combate pede dados do main); a explicação fica na Ajuda.

## 8. Bugs do templo jogado por fora (2026-12-13, branch `fix/templo-bugs`)

Um amigo jogou a fase 7 no site e achou bugs; a varredura do código achou 29 pontos, corrigidos
um a um, cada um com teste. Os que mudam o jogo:
- **Progressão e save:** o Mogu não monta nem resgata mais na água parada do templo (o `noRide`
  sumia em toda troca de mapa e dava para pular o lago e os quebra-cabeças); baú dá o item e grava
  no mesmo passo; mapa que falha ao carregar devolve o anterior; o pergaminho do fim volta se a
  coda se perdeu (`templo/capitulo` no registro) e espera ela pegar o selo de tinta (até
  `abbotConfig.defeat.sealWait`); um boulder fechava o atalho pós-chefe (o templo ganhou `trailAt`).
- **Água:** o último lugar seco é conferido antes de cada volta (água que sobe, jangada) e cai na
  lanterna ou na partida; o salão do Abade (`transient`) não vai no save; o "Continuar" confere a
  água no lugar salvo. Duas lanternas novas ladeiam a rampa do Salão dos Sinos.
- **Abade:** o jato do Mogu mira nele; a varrida da fase 3 passa rente à água (`sweep.skim`); a
  guarda só apara pela frente (`guard.front`) e só contra-ataca de perto; salta a cada três golpes
  também de perto; contorna os tocos debaixo d'água; a trava de mira segue no mergulho; a água baixa
  em 1,5 s na derrota (`water.calm`); os funayūrei caem antes de sumir (`shadeLinger`).
- **Tocos:** os do lago e as colunas do salão ficam 0,2 m acima da água, e o controle sobe de
  degraus baixos andando sobre a água (`stepFromWater`). O toco de 1,4 m do leste, do
  `temple-hall.glb`, fica 0,5 m debaixo da água funda e não devolve o fôlego: decidir se muda o
  modelo.
- Saves que já venceram o Abade antes disso veem o pergaminho mais uma vez ao entrar no templo.

## Em aberto (decisões de design)

- Noite ou lugares escuros: hoje a luz de fundo é sempre a do dia, então a luz não pesa na
  furtividade (achado da fase 8).
- Rondas de kawauso perto de água funda: nenhuma passa a menos de 54 m dela; o jato do Mogu só leva
  à água quem a Nagi atrair até a margem.

- Aldeões: conversa.
- Quem governa Iwane e Homura, e em que ponto da história a Nagi sai de Minasoko
  ([províncias](design/provinces.md#em-aberto-não-precisa-decidir-agora)).
- O Mogu fora da água em Iwane e Homura (o prato seca depressa).
- Povos, yokai, modelos e texturas próprios da terra e do fogo.
- NPCs da Vila das Palafitas ([personagens](design/characters.md)).

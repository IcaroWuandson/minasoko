# Mecânicas

> Status: aprovado (2026-12-10).
> Decidido: Mogu controlado por IA + comandos; furtividade e combate equilibrados; maré mista
> (automática no mundo, controlada nas dungeons); na água funda, o Mogu resgata a Nagi.

## Pilares

1. **A dupla se completa.** Nagi domina terra e telhados; Mogu domina a água. Quase todo obstáculo
   pede os dois.
2. **A água é a regra do mundo.** O nível da água decide por onde dá para passar.
3. **Luz é perigo, sombra é segurança.** As lanternas da direção de arte também são jogo.
4. **Furtividade dá vantagem, combate é viável.** Ser vista não é fim de jogo, mas custa.

## Nagi

**Movimento** (base pronta na fase 1)
- Andar, correr, pular com tolerância de borda (coyote time) e pulo guardado.
- **Novo:** agachar (mais lenta, menos visível e silenciosa), pendurar e subir em bordas,
  deslizar em telhados inclinados.

**Água**
- **Rasa** (até a cintura): anda devagar e faz barulho.
- **Funda:** a Nagi não nada. Ao cair, o Mogu resgata (ver abaixo). Vale para lagos, rios, mar e
  para a zona alagada.
- **Montada no Mogu:** na água funda, a Nagi sobe nas costas dele e o jogador guia os dois.

## Mogu

**Controle: IA + comandos**
- Segue a Nagi sozinho, a uma distância curta, contornando obstáculos e evitando a luz.
- **Um botão de comando contextual:** o jogador mira um ponto (alavanca, item, lanterna, água) e
  o Mogu vai e faz a ação certa. Sem menus.
- Na água funda, a Nagi monta e o jogador passa a guiar os dois.
- Ele se comunica só por gestos e sons (aponta, puxa a manga, se encolhe): são as dicas do jogo.

**Prato d'água (0 a 100%)**
| Situação | Efeito no prato |
|---|---|
| Dentro d'água | enche rápido (+20%/s) |
| Terra seca | esvazia devagar (cerca de 50 s de cheio a vazio) |
| Resgatar a Nagi | gasta 25% |
| Jato d'água (apagar lanterna, empurrar) | gasta 30% |
| Reverência de cortesia (à Nagi) | derrama 25% |
| Reverência funda (aos Kawauso) | derrama tudo (vai a 0%) |

Com o prato vazio, o Mogu fica lento e sem habilidades até voltar para a água.

**Resgate:** se a Nagi cai em água funda e o Mogu está perto e tem pelo menos 25% de prato, ele
mergulha e a traz à tona. Se não, ela volta à última borda segura e perde vida.

**Reverência**
- **Fraqueza:** os Kawauso se curvam para o Mogu, ele se curva de volta e derrama a água. A Nagi
  pode interromper atacando o Kawauso durante a reverência (janela curta).
- **Puzzle:** o jogador pode mandar o Mogu se curvar perto de um mecanismo para despejar água
  (balança, roda d'água, recipiente de sino).

### Microinterações com a Nagi

Pequenas cenas entre os dois durante a exploração. A Nagi fala (legenda de pincel na base da tela,
que pode ser desligada em Configurações → Áudio); o Mogu responde com gestos e sons. Uma por vez,
com pelo menos 6 s de silêncio entre elas, e só com ele a menos de 12 m.

| Gatilho | Mogu | Nagi |
|---|---|---|
| Parados, perto um do outro | olha para ela | vira a cabeça para ele, de vez em quando |
| À toa por 8 a 15 s | inclina a cabeça, ajeita o prato ou espia o lenço | às vezes comenta |
| Prato abaixo de 20% | cobre a cabeça | "Seu prato… vamos achar água." |
| Prato cheio de novo | pulinhos | "Melhor assim?" |
| Ela com água pela cintura | pulinhos, achando graça | "Não ria. Eu chego lá." |
| A água funda a devolve à margem | puxa a manga, aflito | "…Obrigada por não comentar." |
| Inimigo a menos de 14 m | **aponta** para ele | "Eu vi." |
| Golpe dela a menos de 3 m | encolhe (reflexo, sem fala) | — |
| Ele ficou para trás e reapareceu | aceno de desculpa | "Aí está você." |
| Chegada a uma província | olha em volta | comenta o lugar (água, terra, fogo) |
| **Interagir, parada, a até 2,5 m** | curva-se de volta e derrama 25% do prato | reverência |
| **Interagir, mais longe** | responde e vem correndo | "Mogu!" e um assobio |

Cada fala tem duas ou três variações e nunca se repete em seguida. Prioridade quando duas coisas
acontecem juntas: resgate, perigo, prato, reencontro, o resto. O apontar é a semente do sistema de
dicas: tudo o que o Mogu souber antes da Nagi chega ao jogador por esse gesto.

## Maré

- **Mundo aberto:** ciclo automático de cerca de 6 minutos (baixa, subindo, alta, descendo).
  Variação irregular feita com Perlin noise, para não parecer um relógio.
- **Dungeons:** o jogador controla o nível com sinos e comportas.
- As marcas nas paredes e estacas mostram o nível máximo, para o jogador planejar.
- **Técnico:** um sistema de água com `level` (maré) mais ondas. A física pergunta
  `heightAt(x, z)` para saber se o ponto é seco, raso ou fundo, e para fazer objetos boiarem.

## Furtividade

- **Visibilidade da Nagi** = luz no ponto onde ela está (lanternas e lua) × postura (agachada ou
  em pé) × movimento.
- **Som:** água rasa, telhas de cerâmica e sinos fazem barulho; juncos e palha abafam.
- **Inimigos:** cone de visão e barra de suspeita (laranja, depois vermelho, seguindo a paleta).
  Estados: patrulha → suspeita → alerta → busca → volta à patrulha.
- **Ferramentas:** apagar lanternas (jato do Mogu, ou a Nagi corta a corda e a lanterna cai na
  água); esconderijos nos juncos e embaixo dos decks, entre as estacas.
- **Ataque furtivo:** por trás e sem ser vista, derruba de uma vez.

## Combate

- Base do plano original: hitbox da espada curta, combo leve, rolamento, trava de mira,
  knockback e invencibilidade temporária.
- **Ferramentas ninja:** kunai (dano leve ou distração) e bomba de fumaça (fuga e volta à
  furtividade).
- **O Mogu no combate:** empurra inimigos para a água com o jato.
- **Afogados:** dentro d'água se regeneram; só dá para derrotá-los em terra ou quando a maré baixa
  os expõe. A maré vira estratégia de combate.
- **Kawauso:** fortes em terra; empurrados para a água funda, ficam vulneráveis.

## Vida, checkpoints e itens

- Vida da Nagi em pinceladas que se apagam.
- **Checkpoints:** lanternas de pedra (*tōrō*). Acender uma salva o ponto de retorno.
- **Itens de progressão:**
  - Sapatos *mizugumo* (primeira dungeon): andar sobre a água por alguns segundos.
  - Gancho *kaginawa* (depois): alcançar telhados e atravessar vãos.

## Técnicas procedurais (Perlin noise)

Tudo o que precisa parecer orgânico usa **Perlin noise** e **fBm** (soma de várias camadas de
Perlin), não senos:

| Onde | Como |
|---|---|
| Superfície da água | fBm 2D animado no tempo. A **mesma função em TypeScript e em GLSL**, para que boiar, resgate e montaria batam com o que se vê. |
| Maré | Perlin 1D somado ao ciclo base: subidas e descidas irregulares. |
| Vento | Campo de Perlin 2D + tempo: lenço da Nagi, juncos, névoa, chamas. |
| Lanternas | Tremulação da luz com Perlin 1D. |
| Câmera | Tremor com Perlin em impactos e na onda gigante do final. |
| IA | Pequenas variações de patrulha, pausas e olhares; o Mogu olhando em volta. |
| Cenário | Fundo lamacento, bancos de areia, distribuição de juncos e manchas de maré. |
| Contorno de pincel | Trocar o *value noise* atual por Perlin, para um traço mais orgânico. |

**Técnico:** um módulo `core/noise.ts` (Perlin 2D/3D e fBm, com semente) e o equivalente GLSL em
`render/glsl-noise.ts`.

## Roadmap

Cada fase termina com algo jogável.

1. **Movimento** ✅ base pronta. Falta: agachar, pendurar e subir bordas.
   *Pronta quando andar pela vila parecer bom.*
2. **Personagem:** Nagi animada, com o lenço.
   *Pronta quando nenhuma troca de animação "estalar".*
3. **Água e Mogu:** módulo de Perlin noise, água com ondas, raso e fundo, Mogu seguindo, montaria,
   resgate e prato d'água.
   *Pronta quando atravessar a vila com o Mogu for natural.*
4. **Maré:** ciclo automático, sino que controla o nível, objetos que boiam.
   *Pronta quando um caminho só existir na maré baixa e o jogador perceber sozinho.*
5. **Combate:** espada, vida, knockback, invencibilidade, trava de mira, kunai.
   *Pronta quando bater num boneco de treino for satisfatório.*
6. **Furtividade e inimigos:** Kawauso (visão, luz, suspeita, reverência), Afogados, apagar
   lanternas, ataque furtivo.
   *Pronta quando dar para passar por uma patrulha sem lutar, e lutar também for possível.*
7. **Dungeon:** Templo dos Sinos Afundados (chave, porta, puzzle de maré, sapatos *mizugumo*,
   chefe Abade).
   *Pronta quando der para jogar do começo ao fim.*
8. **Acabamento:** save, som, menus, otimização e deploy.

# Changelog

O que muda em cada versão do Minasoko. O formato segue o
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e as versões, o
[Versionamento Semântico](https://semver.org/lang/pt-BR/) (antes da 1.0, qualquer versão pode mudar
o jogo salvo ou o jeito de jogar).

## [Não lançado]

## [0.1.0] - 2026-12-14

A primeira versão pública: as oito fases do [roadmap](docs/design/mechanics.md#roadmap) prontas,
de Minasoko ao Templo dos Sinos Afundados, jogável do começo ao fim em
https://minasoko.pages.dev.

### Jogo

- **Movimento:** andar, correr, pular, agachar, pendurar e subir bordas, com câmera que não
  atravessa parede.
- **A Nagi:** 11 animações escritas em código, lenço com vento, gestos, reações e vida parada.
- **Água e Mogu:** água com ondas, raso e fundo; o Mogu, um kappa, segue a Nagi, nada, leva o prato
  d'água na cabeça, serve de montaria, resgata da água funda e atende ao comando contextual (jato
  d'água nas lanternas e nos inimigos).
- **Maré:** ciclo de 6 minutos com Perlin noise, o sino que apressa a virada, o banco de areia e o
  porão que só a maré baixa abre, destroços que boiam.
- **Combate:** combo de espada com golpes correndo, rolando, agachada e no ar; trava de mira; kunai;
  bonecos de treino; inimigos que levam golpe, desmaiam e atacam com aviso. A defesa: aparar,
  bloquear com postura e esquiva perfeita com contra-golpe.
- **Furtividade:** visibilidade, esconderijos, ruído, visão e ouvido dos inimigos, o ciclo ronda →
  suspeita → alerta → busca, ataque furtivo, ferramentas ninja (pedrinha, fumaça, *makibishi*,
  dardo de sono), disfarces e aldeões que testemunham.
- **Templo dos Sinos Afundados:** a primeira dungeon, com águas controladas por sino, balança e
  comporta, os sapatos *mizugumo* e o Abade, chefe em três fases.
- **Mundo:** Minasoko (vale, lago, vila por bairros, santuário, praia e mar) e os rascunhos de Iwane
  e Homura, ligados por portões; vila viva com aldeões trabalhando e reagindo; pássaros, animais e
  carpas.
- **Conversas** com retratos, escolhas que ficam no save e a abertura em pergaminho.
- **Vida e itens:** vida em pinceladas, checkpoints nas lanternas, 23 itens com modelo 3D e ícone,
  mochila e barra de atalhos.
- **Acabamento:** save com versão, migração, exportar e importar; sons e música sintetizados;
  menus de configurações, acessibilidade, teclas e créditos; qualidade gráfica automática; mapa com
  zoom, marcador e objetivos; conquistas.

### Projeto

- Todos os modelos gerados por scripts do Blender (`tools/blender/`), otimizados no build (Meshopt e
  WebP).
- CI (tipos, testes e build) e deploy no Cloudflare Pages, com prévia em cada PR.
- Repositório aberto: código em MIT, arte e design em CC BY-NC-SA 4.0, guia de contribuição,
  código de conduta, formulários de issue e Codespaces.

### Colaboradores

Obrigado a [@Beehtrix](https://github.com/Beehtrix), a primeira contribuição de fora (#100).

[Não lançado]: https://github.com/IcaroWuandson/minasoko/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/IcaroWuandson/minasoko/releases/tag/v0.1.0

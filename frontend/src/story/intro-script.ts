/**
 * Roteiro da abertura (docs/design/intro-script.md): seis painéis de um pergaminho, cada um com
 * uma pintura (story/panel-art.ts, pelo `id`) e as linhas que o narrador diz, uma por vez.
 */
export interface StoryPanel {
  id: 'river' | 'seal' | 'minasoko' | 'iwane' | 'homura' | 'campfire';
  /** O que a pintura mostra, para leitores de tela. */
  alt: string;
  lines: readonly string[];
}

export const INTRO: readonly StoryPanel[] = [
  {
    id: 'river',
    alt: 'Mapa antigo: um rio desce de uma montanha de fogo, cruza planaltos de pedra e chega ao mar.',
    lines: [
      'Antes, um só rio ligava três terras.',
      'Nascia no fogo de Homura, descia pela pedra de Iwane e encontrava o mar em Minasoko.',
      'Enchia e baixava com as estações. O povo dizia que o rio respirava.',
    ],
  },
  {
    id: 'seal',
    alt: 'Um santuário pequeno à beira d\'água, a porta cruzada por cordas e papéis de selo. À frente, a silhueta de um homem de armadura.',
    lines: [
      'Há sete anos, o daimyo Kurozumi quis mais terra para o seu arroz.',
      'Mandou selar o santuário do deus do rio.',
      'E o rio prendeu a respiração.',
    ],
  },
  {
    id: 'minasoko',
    alt: 'Chuva. Telhados de palha e um torii com água pela metade. Ao longe, dois olhos espiam da água.',
    lines: ['Em Minasoko, a água subiu numa noite e não baixou mais.', 'Vilas, templos e arrozais ficaram no fundo.'],
  },
  {
    id: 'iwane',
    alt: 'Terraços de plantio rachados descendo uma encosta, um leito de rio seco e um poço com o balde no chão.',
    lines: ['Em Iwane, a água deixou de vir.', 'Os terraços racharam, e a terra, sem raiz que a segure, começou a cair.'],
  },
  {
    id: 'homura',
    alt: 'Uma montanha escura com um fio vermelho descendo pela encosta. Cinza cai sobre os telhados das forjas.',
    lines: ['Em Homura, sem o rio para esfriá-la, a montanha acordou.', 'Desde então chove cinza sobre as forjas.'],
  },
  {
    id: 'campfire',
    alt: 'Noite. Uma figura pequena, de costas, sentada junto a uma fogueira na margem de um lago, com um lenço laranja ao vento.',
    lines: ['Sete anos depois, o rio ainda não soltou o ar.', 'À beira de um lago em Minasoko, a última dos Mizugumo amola a sua lâmina.'],
  },
];

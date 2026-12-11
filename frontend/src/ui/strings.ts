import type { BindAction } from '../data/bindings';

/** Textos do menu, num lugar só. Os kanji são enfeite: o texto em pt-BR é o que vale. */
export const text = {
  gameTitle: 'Minasoko',
  gameKanji: '水底',
  sealKanji: '凪',

  title: {
    play: { label: 'Jogar', kanji: '始' },
    settings: { label: 'Configurações', kanji: '設定' },
    help: { label: 'Ajuda', kanji: '手引' },
  },

  boot: {
    loading: 'Carregando…',
    physics: 'Assentando o chão…',
    world: 'Erguendo o vale…',
    nagi: 'Acordando a Nagi…',
  },

  /** Abertura: o pergaminho que conta a história ao clicar em Jogar. */
  story: {
    label: 'Abertura',
    next: 'Continuar',
    skip: 'Pular',
    hint: 'Enter ou clique: continuar · Esc: pular',
    numerals: ['一', '二', '三', '四', '五', '六', '七', '八', '九'],
  },

  /** Véu de viagem: o que aparece debaixo do nome da província de chegada. */
  travel: {
    water: 'Província da água',
    earth: 'Província da terra',
    fire: 'Província do fogo',
  },

  pause: {
    title: 'Pausa',
    kanji: '小休止',
    resume: { label: 'Retornar ao jogo', kanji: '再開' },
    map: { label: 'Mapa', kanji: '地図' },
    settings: { label: 'Configurações', kanji: '設定' },
    help: { label: 'Ajuda', kanji: '手引' },
    toTitle: { label: 'Retornar ao menu principal', kanji: '表題' },
  },

  confirmTitle: {
    title: 'Retornar ao menu principal?',
    kanji: '表題',
    message: 'O progresso não salvo será perdido.',
    no: { label: 'Não, continuar aqui', kanji: '否' },
    yes: { label: 'Sim, retornar', kanji: '諾' },
  },

  settings: {
    title: 'Configurações',
    kanji: '設定',
    tabs: { graphics: 'Gráficos', camera: 'Câmera e controle', audio: 'Áudio', bindings: 'Teclas' },
    quality: 'Qualidade',
    qualityOptions: { auto: 'Automática', low: 'Baixa', medium: 'Média', high: 'Alta', custom: 'Personalizada' },
    showFps: 'Mostrar FPS',
    graphicsNote: 'Na qualidade automática o jogo se ajusta sozinho para manter o quadro fluido. Mexer nas opções abaixo passa para a personalizada.',
    resolution: 'Resolução interna',
    shadows: 'Sombras',
    shadowOptions: { off: 'Desligadas', low: 'Baixas', high: 'Altas' },
    grass: 'Grama',
    grassOptions: { off: 'Desligada', low: 'Rala', high: 'Cheia' },
    viewDistance: 'Distância de visão',
    mouseSensitivity: 'Sensibilidade do mouse',
    stickSensitivity: 'Sensibilidade do analógico',
    invertY: 'Inverter eixo vertical',
    fov: 'Campo de visão',
    master: 'Volume geral',
    music: 'Música',
    sfx: 'Efeitos',
    subtitles: 'Legendas das falas',
    bindingsNote: 'Só o teclado pode ser trocado. As setas também movem a Nagi.',
    restore: 'Restaurar padrão',
    yes: 'Sim',
    no: 'Não',
    pressKey: 'Aperte uma tecla…',
    reservedKey: 'Essa tecla é reservada. Escolha outra.',
  },

  help: {
    title: 'Ajuda',
    kanji: '手引',
    commands: 'Comandos',
    keyboard: 'Teclado',
    gamepad: 'Controle',
    camera: 'Câmera',
    cameraKeyboard: 'Mouse',
    cameraPad: 'Analógico direito',
    tips: 'Movimentos',
    tipList: [
      'Segure o pulo para ir mais alto; solte cedo para um pulo curto.',
      'No ar, pule de novo para dar um mortal.',
      'Ataque até três vezes seguidas para o combo.',
      'Role para atravessar o perigo; dá para rolar no meio de um ataque.',
      'Pule contra uma borda para se pendurar. Pular sobe, agachar solta.',
      'Agachada, a Nagi passa por baixo de vãos. Correr levanta.',
      'A água funda devolve a Nagi à margem: ela ainda não sabe nadar.',
      'Parada perto do Mogu, interagir faz uma reverência: ele se curva de volta e derrama o prato.',
      'Longe do Mogu, interagir chama por ele.',
      'O Mogu não fala: aprenda os gestos e os sons dele. Quando ele aponta, há perigo.',
    ],
  },

  map: {
    title: 'Mapa',
    kanji: '地図',
    none: 'Não há mapa desta região.',
    north: '北',
    legend: { you: 'Nagi', water: 'Água', grove: 'Bosque', trail: 'Trilha', slope: 'Encosta' },
  },

  hints: {
    list: '↑ ↓ escolher · Enter confirmar · Esc voltar',
    root: '↑ ↓ escolher · Enter confirmar',
    settings: '↑ ↓ escolher · ← → ajustar · Q E trocar de aba · Esc voltar',
    scroll: '↑ ↓ rolar · Esc voltar',
    back: 'Esc voltar',
  },
} as const;

export const actionLabels: Record<BindAction, string> = {
  moveForward: 'Andar para frente',
  moveBack: 'Andar para trás',
  moveLeft: 'Andar para a esquerda',
  moveRight: 'Andar para a direita',
  sprint: 'Correr',
  walk: 'Andar devagar',
  jump: 'Pular',
  attack: 'Atacar',
  roll: 'Rolar',
  crouch: 'Agachar',
  lockOn: 'Travar a mira',
  interact: 'Interagir',
  map: 'Abrir o mapa',
  pause: 'Pausar',
  debug: 'Ferramentas de debug',
};

/** Botão do controle (layout Xbox) de cada ação; fixo nesta versão. */
export const padLabels: Record<BindAction, string> = {
  moveForward: 'Analógico esq.',
  moveBack: 'Analógico esq.',
  moveLeft: 'Analógico esq.',
  moveRight: 'Analógico esq.',
  sprint: 'RB ou L3',
  walk: 'Inclinar pouco',
  jump: 'A',
  attack: 'X',
  roll: 'B',
  crouch: 'R3',
  lockOn: 'LB',
  interact: 'Y',
  map: 'Back',
  pause: 'Start',
  debug: '—',
};

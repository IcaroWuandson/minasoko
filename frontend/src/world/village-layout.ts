import type { BuildingName } from './buildings';

/**
 * Onde ficam as construções do recorte de mundo. Só dados e contas de planta: o relevo
 * (terrain-shape.ts) nivela o chão de cada terreno (por isso nenhum pode encostar na margem do lago), a floresta deixa de plantar neles e o
 * world-level.ts põe as peças.
 *
 * Eixos: x = leste, z = sul. `yaw` em radianos: 0 = fachada olhando para o sul (+z, o mar);
 * positivo gira a fachada para o leste.
 */
export interface SitePiece {
  model: BuildingName;
  /** Nome da peça dentro do .glb. */
  piece: string;
  /** Posição dentro do terreno (antes de girar) e giro próprio. */
  dx?: number;
  dz?: number;
  dyaw?: number;
  /**
   * Peça fora do chão nivelado (barco na areia, píer sobre o mar): em vez da altura do terreno, a
   * base assenta no relevo natural, medido neste ponto da peça (x, z no espaço dela).
   */
  ground?: [number, number];
}

export interface Site {
  name: string;
  x: number;
  z: number;
  yaw: number;
  /** Meio tamanho do chão nivelado (m), no espaço do terreno: x = largura, z = profundidade. */
  halfX: number;
  halfZ: number;
  /** Largura da faixa em que o chão nivelado volta ao relevo natural (m). */
  blend: number;
  /** Altura do chão nivelado (m). Sem isto, a média do relevo natural no terreno. */
  height?: number;
  /**
   * Terreno na beira do lago (moinho, quiosque): um aterro baixo que entra na margem. Precisa de
   * `height` acima do nível da água, para a bacia não vazar.
   */
  shore?: boolean;
  pieces: SitePiece[];
}

const KEN = 1.82;
/** Centro do forte. A colina dele (terrain-shape.ts) fica no mesmo lugar. */
export const FORT = { x: 78, z: -72 };
const minka = (name: string, x: number, z: number, yaw: number, extras: SitePiece[] = []): Site => ({
  name,
  x,
  z,
  yaw,
  halfX: 8,
  halfZ: 7,
  blend: 11,
  pieces: [{ model: 'house-minka', piece: 'house-minka' }, ...extras],
});

/** Linha de muro: portão no meio, `walls` módulos de muro de cada lado e um pilar em cada ponta. */
const wallLine = (walls: number, dz = 0): SitePiece[] => [
  { model: 'gate-wall', piece: 'gate', dz },
  ...[-1, 1].flatMap((side): SitePiece[] => [
    ...Array.from({ length: walls }, (_, i): SitePiece => ({ model: 'gate-wall', piece: 'wall', dx: side * (2.5 + 2 * i) * KEN, dz })),
    // o pilar de canto engole 0,4 m da ponta do muro (meio pilar = 0,43 m)
    { model: 'gate-wall', piece: 'wall-corner', dx: side * ((1.5 + 2 * walls) * KEN + 0.03), dz },
  ]),
];

/** Cerca de bambu na frente de uma casa: módulos de 2 vãos, com a porteira na posição `gate`. */
const fenceLine = (modules: number, gate: number, dz: number): SitePiece[] => {
  const x0 = -(modules - 1) * KEN; // centro do primeiro módulo
  return [
    ...Array.from({ length: modules }, (_, i): SitePiece => ({ model: 'fence', piece: i === gate ? 'fence-gate' : 'fence', dx: x0 + i * 2 * KEN, dz })),
    { model: 'fence', piece: 'fence-post', dx: -modules * KEN, dz },
    { model: 'fence', piece: 'fence-post', dx: modules * KEN, dz },
  ];
};

/** Um par de lanternas de pedra, uma de cada lado do caminho. */
const lanternPair = (dx: number, dz: number): SitePiece[] => [-1, 1].map((side) => ({ model: 'stone-lantern', piece: 'stone-lantern', dx: side * dx, dz }));

/** Passo da muralha do forte: um módulo (2 ken). */
const WALL = 2 * KEN;

/**
 * Muralha do forte: um quadrado de `k` passos de meio lado, com o portão no meio da frente e uma
 * peça de canto em cada quina. O lado de fora de cada módulo é o +z dele, girado para fora.
 */
const fortWalls = (k: number): SitePiece[] => {
  const r = k * WALL;
  const side = (dyaw: number, at: (t: number) => [number, number], gate: boolean): SitePiece[] =>
    Array.from({ length: 2 * k - 1 }, (_, i): SitePiece => {
      const [dx, dz] = at((i - (k - 1)) * WALL);
      return { model: 'castle-wall', piece: gate && i === k - 1 ? 'castle-gate' : 'castle-wall', dx, dz, dyaw };
    });
  return [
    ...side(0, (t) => [t, r], true),
    ...side(Math.PI / 2, (t) => [r, t], false),
    ...side(Math.PI, (t) => [t, -r], false),
    ...side(-Math.PI / 2, (t) => [-r, t], false),
    { model: 'castle-wall', piece: 'castle-wall-corner', dx: r, dz: r },
    { model: 'castle-wall', piece: 'castle-wall-corner', dx: r, dz: -r, dyaw: Math.PI / 2 },
    { model: 'castle-wall', piece: 'castle-wall-corner', dx: -r, dz: -r, dyaw: Math.PI },
    { model: 'castle-wall', piece: 'castle-wall-corner', dx: -r, dz: r, dyaw: -Math.PI / 2 },
  ];
};

/** Tralha solta (carroça, barris, fardos...): assenta no chão onde estiver, dentro ou fora do nivelado. */
const prop = (piece: string, dx: number, dz: number, dyaw = 0): SitePiece => ({ model: 'village-props', piece, dx, dz, dyaw, ground: [0, 0] });
/** Oratório, jizō ou komainu, do mesmo jeito. */
const sacred = (piece: string, dx: number, dz: number, dyaw = 0): SitePiece => ({ model: 'roadside-shrine', piece, dx, dz, dyaw, ground: [0, 0] });

/** Onde a Nagi nasce com `?notitle`: na praça da vila, ao lado do poço. */
export const VILLAGE_CENTER = { x: 11, z: 22 };

/**
 * Acampamento da Nagi na margem oeste do lago, com o pagode do outro lado da água. É onde a tela
 * de início acontece e onde o jogo começa. Não é um terreno: o chão fica como o relevo o deixou
 * (nada pode nivelar a margem do lago); só a floresta abre uma clareira aqui.
 *   fire: a fogueira · seat: onde a Nagi senta · seatYaw: para onde ela olha sentada (rad)
 */
export const CAMP = {
  fire: { x: -68.6, z: -19.6 },
  seat: { x: -69.25, z: -18.45 },
  seatYaw: -2.9,
  /** Raio sem árvores, para o lago e o morro do santuário aparecerem. */
  clearing: 11,
};

/** Giro dos terrenos do morro sagrado: todos olham para o lago, no mesmo eixo. */
const SACRED = -1.05;
/** Altura do pátio no alto do morro: santuário, sino e pagode ficam quase no mesmo plano. */
const TERRACE = 12.2;
const EAST = Math.PI / 2;
const WEST = -Math.PI / 2;
const NORTH = Math.PI;

/**
 * Minasoko por bairros, ligados pelos caminhos de village-paths.ts:
 *   vila (praça do poço) · pescadores (praia oeste) · ponta oeste (casa do chefe) · oficinas (fora
 *   do portão) · morro sagrado (leste) · margem do lago · pouso do norte · forte (colina nordeste)
 */
export const SITES: Site[] = [
  // ---- Vila: casas em volta da praça do poço, a sudeste do lago ----
  {
    name: 'poço',
    x: 16,
    z: 24,
    yaw: 0,
    halfX: 2.5,
    halfZ: 2.5,
    blend: 4,
    pieces: [{ model: 'well', piece: 'well' }, prop('notice-board', -7.5, -3.5, 0.5), prop('cart', 6.5, 3.5, -0.9), prop('barrels', 7.5, -4.5, 0.4)],
  },
  minka('casa do norte', 25, 6, 0, [...fenceLine(3, 1, 6.2), prop('rice-rack', -11.5, 3, 1.3)]),
  minka('casa do oeste', -3, 31, EAST, [...fenceLine(3, 1, 6.2), prop('haystack', -3, -10.5)]),
  { ...minka('casa do sul', 17, 34.5, NORTH, [prop('rice-bales', 10, 1.5, 0.3)]), blend: 7 },
  { name: 'armazém', x: 36, z: 32.5, yaw: NORTH, halfX: 6.5, halfZ: 6, blend: 9, pieces: [{ model: 'storehouse-kura', piece: 'storehouse-kura' }, prop('rice-bales', -8, 3.5, 0.2)] },
  // Entrada da vila, na estrada que sai para as oficinas e o santuário: a passagem corre leste–oeste
  { name: 'portão', x: 54, z: 28, yaw: EAST, halfX: 8.5, halfZ: 3.5, blend: 9, pieces: wallLine(1) },
  { name: 'torre de vigia', x: -16, z: 36.5, yaw: 0, halfX: 4.5, halfZ: 4.5, blend: 7, pieces: [{ model: 'watchtower', piece: 'watchtower' }] },
  // No caminho do oeste, entre a vila e os pescadores
  minka('casa da estrada', -30, 31, NORTH, [...fenceLine(3, 2, 6.2), prop('rice-rack', 12, 2, 1.45), prop('haystack', -11, 3)]),
  // Moinho da vila: num aterro na margem sul do lago, com a roda na água
  {
    name: 'moinho',
    x: -20.85,
    z: 6.8,
    yaw: 2.09,
    halfX: 2.2,
    halfZ: 4.5,
    blend: 3,
    height: 6.95,
    shore: true,
    pieces: [{ model: 'watermill', piece: 'watermill', ground: [0, 0] }],
  },
  { name: 'celeiro', x: -44, z: 16, yaw: 0, halfX: 4, halfZ: 4, blend: 5, pieces: [{ model: 'granary', piece: 'granary' }] },

  // ---- Pescadores: na praia oeste. O barco fica na areia e o píer avança sobre o mar ----
  {
    name: 'pescadores',
    x: -49,
    z: 39.5,
    yaw: 0,
    halfX: 5.5,
    halfZ: 3.5,
    blend: 4,
    pieces: [
      { model: 'fishing-hut', piece: 'fishing-hut', dx: -1.5 },
      { model: 'fishing-hut', piece: 'net-rack', dx: 3.8, dz: 1, dyaw: 0.3 },
      { model: 'fishing-hut', piece: 'boat', dx: 6.5, dz: 7, dyaw: 0.5, ground: [0, 0] },
      // a ponta de terra do píer encosta na beira do chão nivelado
      { model: 'fishing-hut', piece: 'pier', dx: -2, dz: 8.2, ground: [0, -5] },
      prop('barrels', -6.5, -1, 1.2),
    ],
  },

  // ---- Ponta oeste: a casa do chefe, com muro e portão próprios, de frente para a vila ----
  {
    name: 'casa do chefe',
    x: -66,
    z: 24,
    yaw: EAST,
    halfX: 11,
    halfZ: 11.5,
    blend: 10,
    pieces: [{ model: 'house-chief', piece: 'house-chief', dz: -3.5 }, ...wallLine(2, 8.5)],
  },

  // ---- Oficinas: fora do portão da vila ----
  { name: 'oficina', x: 68, z: 19, yaw: -0.5, halfX: 6.5, halfZ: 5.5, blend: 8, pieces: [{ model: 'workshop', piece: 'workshop' }, prop('cart', 8.5, 5.5, 2.2)] },
  { name: 'forno', x: 84, z: 27, yaw: WEST, halfX: 4.3, halfZ: 5.8, blend: 7, pieces: [{ model: 'kiln', piece: 'kiln' }] },

  // ---- Morro sagrado, a leste: tudo no mesmo eixo, olhando para o lago ----
  // Da vila sobe-se pelo torii; do lago, pelo portão do templo
  {
    name: 'torii do caminho',
    // No pé do morro, colado na rua da vila: daqui a rampa sobe direto até o pátio do santuário
    x: 44.5,
    z: 19.5,
    yaw: -0.2,
    halfX: 4.5,
    halfZ: 3,
    blend: 6,
    pieces: [{ model: 'torii', piece: 'torii' }, ...lanternPair(3.5, 0.6)],
  },
  { name: 'portão do templo', x: 30.4, z: -11.7, yaw: SACRED, halfX: 5, halfZ: 4, blend: 11, height: 10.7, pieces: [{ model: 'temple-gate', piece: 'temple-gate' }, sacred('jizo-row', 6.5, 9, 0.5)] },
  {
    name: 'santuário',
    x: 58,
    z: -12,
    yaw: SACRED,
    halfX: 11,
    halfZ: 11,
    blend: 15,
    height: TERRACE,
    pieces: [
      { model: 'shrine-hall', piece: 'shrine-hall' },
      { model: 'torii', piece: 'torii', dz: 9.7 },
      ...lanternPair(2.7, 7.3),
      sacred('komainu', -5.2, 8.6, 0.25),
      sacred('komainu', 5.2, 8.6, -0.25),
    ],
  },
  { name: 'torre do sino', x: 69, z: -29, yaw: SACRED, halfX: 4.5, halfZ: 4.5, blend: 12, height: TERRACE + 0.2, pieces: [{ model: 'bell-tower', piece: 'bell-tower' }] },
  { name: 'pagode', x: 46, z: -32, yaw: SACRED, halfX: 7.5, halfZ: 7.5, blend: 14, height: TERRACE + 0.8, pieces: [{ model: 'pagoda', piece: 'pagoda' }] },

  // ---- Margem leste do lago, na estrada para o norte ----
  { name: 'casa de chá', x: 8.5, z: -41, yaw: EAST, halfX: 5.5, halfZ: 5.5, blend: 7, pieces: [{ model: 'teahouse', piece: 'teahouse' }, sacred('hokora', -7.5, 8.5, -0.4)] },
  // Quiosque num aterro da margem, aberto para a água
  { name: 'quiosque', x: -19.4, z: -30.6, yaw: (3 * Math.PI) / 4, halfX: 4, halfZ: 4, blend: 3, height: 7.05, shore: true, pieces: [{ model: 'pavilion', piece: 'pavilion' }] },

  // ---- Pouso do norte: a rua corre leste–oeste em z = -63, com o portão do norte no meio ----
  // Ao pé das colinas do norte: a passagem para Iwane. A frente olha para o vale.
  {
    name: 'portão do norte',
    x: 8,
    z: -78,
    yaw: 0,
    halfX: 5.5,
    halfZ: 6.5,
    blend: 9,
    pieces: [{ model: 'torii', piece: 'torii' }, ...lanternPair(3.6, 2.6)],
  },
  // Lado norte da rua (fachadas para o sul)
  {
    name: 'salão de treino',
    x: -12,
    z: -77.5,
    yaw: 0,
    halfX: 9.5,
    halfZ: 9,
    blend: 9,
    pieces: [
      { model: 'dojo', piece: 'dojo', dz: -3 },
      ...[-6, -4.4, -2.8].map((dx): SitePiece => ({ model: 'dojo', piece: 'training-post', dx, dz: 6 })),
      { model: 'dojo', piece: 'weapon-rack', dx: 5.5, dz: 5.5, dyaw: 0.3 },
    ],
  },
  { name: 'hospedaria', x: 24, z: -74.5, yaw: 0, halfX: 7.5, halfZ: 6, blend: 8, pieces: [{ model: 'inn', piece: 'inn' }, prop('cart', -9.5, 5, 0.6), prop('notice-board', -10.5, 9.5, 0.2)] },
  { name: 'loja do comerciante', x: 38.5, z: -74, yaw: 0, halfX: 5.5, halfZ: 6, blend: 7, pieces: [{ model: 'merchant-house', piece: 'merchant-house' }, prop('barrels', 6.8, 4.5, -0.3)] },
  // Lado sul (fachadas para o norte)
  { name: 'casa geminada', x: -13, z: -52.5, yaw: NORTH, halfX: 8.5, halfZ: 4.5, blend: 7, pieces: [{ model: 'row-house', piece: 'row-house' }] },
  { name: 'estábulo', x: 23, z: -52, yaw: NORTH, halfX: 6.5, halfZ: 6, blend: 8, pieces: [{ model: 'stable', piece: 'stable' }, prop('haystack', 9, 2.5), prop('rice-bales', -8, -4, 0.4)] },
  { name: 'casa de banho', x: 38.5, z: -52, yaw: NORTH, halfX: 6.5, halfZ: 6.5, blend: 8, pieces: [{ model: 'bathhouse', piece: 'bathhouse' }] },

  // ---- Forte, na colina do nordeste: muralha quadrada, portão ao sul, duas torres guardando a
  // entrada por dentro e a torre principal ao fundo ----
  {
    name: 'forte',
    x: FORT.x,
    z: FORT.z,
    yaw: 0,
    halfX: 17,
    halfZ: 17,
    blend: 16,
    height: 14.5,
    pieces: [
      ...fortWalls(4),
      { model: 'castle-keep', piece: 'castle-keep', dz: -5 },
      // As torres ficam por dentro, uma de cada lado da entrada; a escada de cada uma desce para o pátio
      { model: 'castle-turret', piece: 'castle-turret', dx: 8.7, dz: 8.7 },
      { model: 'castle-turret', piece: 'castle-turret', dx: -8.7, dz: 8.7, dyaw: WEST },
      ...lanternPair(3, 8.5),
      { model: 'dojo', piece: 'weapon-rack', dx: -10.5, dz: -2, dyaw: EAST },
      ...[-9, -7.5].map((dz): SitePiece => ({ model: 'dojo', piece: 'training-post', dx: -8.5, dz })),
      { model: 'village-props', piece: 'barrels', dx: 10.5, dz: -1.5, dyaw: 0.6 },
      { model: 'village-props', piece: 'rice-bales', dx: 10.8, dz: -5, dyaw: 0.2 },
    ],
  },
];

/** Ponto do mundo (x, z) no espaço do terreno: x para a direita de quem olha a fachada, z para a frente. */
export function toSite(site: Site, x: number, z: number): { x: number; z: number } {
  const c = Math.cos(site.yaw);
  const s = Math.sin(site.yaw);
  const dx = x - site.x;
  const dz = z - site.z;
  return { x: dx * c - dz * s, z: dx * s + dz * c };
}

/** Ponto do terreno levado para o mundo. */
export function fromSite(site: Site, lx: number, lz: number): { x: number; z: number } {
  const c = Math.cos(site.yaw);
  const s = Math.sin(site.yaw);
  return { x: site.x + lx * c + lz * s, z: site.z - lx * s + lz * c };
}

/** Distância (m) de um ponto do mundo até o chão nivelado do terreno; 0 = dentro. */
export function distanceToSite(site: Site, x: number, z: number): number {
  const p = toSite(site, x, z);
  return Math.hypot(Math.max(Math.abs(p.x) - site.halfX, 0), Math.max(Math.abs(p.z) - site.halfZ, 0));
}

/** Quanto o chão é de terra batida por causa de um terreno: 1 dentro, caindo a 0 em volta. */
export function yardAt(x: number, z: number): number {
  let yard = 0;
  for (const site of SITES) {
    const d = distanceToSite(site, x, z);
    if (d >= 4) continue;
    const t = 1 - d / 4;
    yard = Math.max(yard, t * t * (3 - 2 * t));
  }
  return yard;
}

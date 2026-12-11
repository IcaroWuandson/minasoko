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
  pieces: SitePiece[];
}

const KEN = 1.82;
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

/** Onde a Nagi nasce: no meio da vila. */
export const VILLAGE_CENTER = { x: -1, z: 20 };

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

export const SITES: Site[] = [
  // Vila: entre o lago e a praia
  minka('casa do oeste', -38, 27, 0.6, fenceLine(3, 1, 6.2)),
  minka('casa do meio', -14, 29, -0.12, fenceLine(3, 2, 6.2)),
  minka('casa do leste', 10, 31, -0.5),
  minka('casa da estrada', 27, -6, 0.9, fenceLine(3, 0, 6.2)),
  { name: 'armazém', x: 17.5, z: 12, yaw: 0.1, halfX: 6.5, halfZ: 6, blend: 10, pieces: [{ model: 'storehouse-kura', piece: 'storehouse-kura' }] },
  { name: 'poço', x: -2, z: 26, yaw: 0, halfX: 2.5, halfZ: 2.5, blend: 4, pieces: [{ model: 'well', piece: 'well' }] },
  { name: 'torre de vigia', x: 37, z: 40, yaw: 0, halfX: 4.5, halfZ: 4.5, blend: 8, pieces: [{ model: 'watchtower', piece: 'watchtower' }] },
  // Ponta oeste da vila: a casa do chefe, com muro e portão próprios
  {
    name: 'casa do chefe',
    x: -64,
    z: 24,
    yaw: 0.3,
    halfX: 11,
    halfZ: 11.5,
    blend: 11,
    pieces: [{ model: 'house-chief', piece: 'house-chief', dz: -3.5 }, ...wallLine(2, 8.5)],
  },
  // Entrada da vila, na estrada que sobe para o santuário: a passagem do portão corre leste–oeste
  { name: 'portão', x: 30, z: 22, yaw: Math.PI / 2, halfX: 8.5, halfZ: 3.5, blend: 10, pieces: wallLine(1) },
  // Fora do portão, ao pé do morro: a oficina
  { name: 'oficina', x: 58, z: 21, yaw: -0.5, halfX: 6.5, halfZ: 5.5, blend: 9, pieces: [{ model: 'workshop', piece: 'workshop' }] },
  // Caminho do santuário: um torii a meia subida, com lanternas
  {
    name: 'torii do caminho',
    x: 46,
    z: 0,
    yaw: -0.69,
    halfX: 4.5,
    halfZ: 2.5,
    blend: 7,
    pieces: [{ model: 'torii', piece: 'torii' }, ...lanternPair(3.5, 0.6)],
  },
  // Morro do santuário, a leste
  {
    name: 'santuário',
    x: 58,
    z: -12,
    yaw: -1.05,
    halfX: 11,
    halfZ: 11,
    blend: 12,
    pieces: [
      { model: 'shrine-hall', piece: 'shrine-hall' },
      { model: 'torii', piece: 'torii', dz: 9.7 },
      ...lanternPair(2.7, 7.3),
    ],
  },
  { name: 'torre do sino', x: 69, z: -29, yaw: -1.05, halfX: 4.5, halfZ: 4.5, blend: 8, pieces: [{ model: 'bell-tower', piece: 'bell-tower' }] },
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
  { name: 'pagode', x: 46, z: -32, yaw: -1.05, halfX: 7.5, halfZ: 7.5, blend: 10, pieces: [{ model: 'pagoda', piece: 'pagoda' }] },

  // Terceiro lote
  // Praia da vila: o canto dos pescadores. O barco fica na areia e o píer avança sobre o mar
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
    ],
  },
  // Ponta oeste, atrás da casa do chefe: o celeiro de arroz
  { name: 'celeiro', x: -81, z: 31, yaw: 0.3, halfX: 4, halfZ: 4, blend: 6, pieces: [{ model: 'granary', piece: 'granary' }] },
  // Na estrada da vila para o norte, à beira do lago: a casa de chá
  { name: 'casa de chá', x: 13, z: -34, yaw: -0.4, halfX: 5.5, halfZ: 5.5, blend: 7, pieces: [{ model: 'teahouse', piece: 'teahouse' }] },
  // Ponta nordeste do lago: o moinho, com a roda virada para a água
  { name: 'moinho', x: -7, z: -43.5, yaw: Math.PI + 0.5, halfX: 5.5, halfZ: 5, blend: 6, pieces: [{ model: 'watermill', piece: 'watermill' }] },
  // Pouso do norte: a rua corre leste–oeste em z = -63, em cima da trilha. Lado norte (fachadas
  // para o sul): salão de treino no cruzamento e hospedaria; lado sul: estábulo e casa de banho
  {
    name: 'salão de treino',
    x: -10,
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
  { name: 'hospedaria', x: 24, z: -74.5, yaw: 0, halfX: 7.5, halfZ: 6, blend: 8, pieces: [{ model: 'inn', piece: 'inn' }] },
  { name: 'estábulo', x: 9, z: -53, yaw: Math.PI, halfX: 6.5, halfZ: 6, blend: 8, pieces: [{ model: 'stable', piece: 'stable' }] },
  { name: 'casa de banho', x: 25, z: -52, yaw: Math.PI, halfX: 6.5, halfZ: 6.5, blend: 8, pieces: [{ model: 'bathhouse', piece: 'bathhouse' }] },
  // Na subida do lago para o pagode: o portão do templo, no eixo do pagode
  { name: 'portão do templo', x: 34, z: -21, yaw: -1.05, halfX: 5, halfZ: 4, blend: 7, pieces: [{ model: 'temple-gate', piece: 'temple-gate' }] },
  // Ponta leste da rua: a loja do comerciante no lado norte e, em frente, a casa geminada
  { name: 'loja do comerciante', x: 38.5, z: -74, yaw: 0, halfX: 5.5, halfZ: 6, blend: 7, pieces: [{ model: 'merchant-house', piece: 'merchant-house' }] },
  { name: 'casa geminada', x: 42, z: -56, yaw: Math.PI, halfX: 8.5, halfZ: 4.5, blend: 7, pieces: [{ model: 'row-house', piece: 'row-house' }] },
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

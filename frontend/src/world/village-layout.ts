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
const minka = (name: string, x: number, z: number, yaw: number): Site => ({
  name,
  x,
  z,
  yaw,
  halfX: 8,
  halfZ: 7,
  blend: 11,
  pieces: [{ model: 'house-minka', piece: 'house-minka' }],
});

/** Muro da entrada: portão no meio, um módulo de muro de cada lado e um pilar em cada ponta. */
const gateLine: SitePiece[] = [
  { model: 'gate-wall', piece: 'gate' },
  ...[-1, 1].flatMap((side): SitePiece[] => [
    { model: 'gate-wall', piece: 'wall', dx: side * (1.5 * KEN + KEN) },
    // o pilar de canto engole 0,4 m da ponta do muro (meio pilar = 0,43 m)
    { model: 'gate-wall', piece: 'wall-corner', dx: side * (1.5 * KEN + 2 * KEN + 0.03) },
  ]),
];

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
  minka('casa do oeste', -38, 27, 0.6),
  minka('casa do meio', -14, 29, -0.12),
  minka('casa do leste', 10, 31, -0.5),
  minka('casa da estrada', 27, -6, 0.9),
  { name: 'armazém', x: 17.5, z: 12, yaw: 0.1, halfX: 6.5, halfZ: 6, blend: 10, pieces: [{ model: 'storehouse-kura', piece: 'storehouse-kura' }] },
  { name: 'torre de vigia', x: 37, z: 40, yaw: 0, halfX: 4.5, halfZ: 4.5, blend: 8, pieces: [{ model: 'watchtower', piece: 'watchtower' }] },
  // Entrada da vila, na estrada que sobe para o santuário: a passagem do portão corre leste–oeste
  { name: 'portão', x: 30, z: 22, yaw: Math.PI / 2, halfX: 8.5, halfZ: 3.5, blend: 10, pieces: gateLine },
  // Morro do santuário, a leste
  { name: 'santuário', x: 58, z: -12, yaw: -1.05, halfX: 11, halfZ: 11, blend: 12, pieces: [{ model: 'shrine-hall', piece: 'shrine-hall' }] },
  { name: 'pagode', x: 46, z: -32, yaw: -1.05, halfX: 7.5, halfZ: 7.5, blend: 10, pieces: [{ model: 'pagoda', piece: 'pagoda' }] },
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

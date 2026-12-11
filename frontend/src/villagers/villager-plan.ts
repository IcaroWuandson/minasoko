import { EnemyGround, type Blocker } from '../enemies/enemy-plan';
import type { Terrain } from '../world/terrain';
import { fromSite, type Site } from '../world/village-layout';
import { ACTS, type VillagerAct } from './villager-acts';
import type { VillagerKindId } from './villager-kinds';
import type { VillagerProp } from './villager-props';

/** Um ponto do mapa: dentro de um terreno (x para a direita de quem olha a fachada, z para a frente) ou, sem `site`, no mundo. */
export interface VillagerSpot {
  site?: string;
  x: number;
  z: number;
}

/** Um aldeão, como o mapa o descreve. */
export interface VillagerPostDef {
  act: VillagerAct;
  model: VillagerKindId;
  /** Onde ele fica. Quem anda (`carry`, `stroll`) começa aqui. */
  at: VillagerSpot;
  /** Para onde olha (rad), a partir da fachada do terreno; sem terreno, 0 = +z. */
  yaw?: number;
  /** Os outros pontos de quem anda, em ordem; do último ele volta ao primeiro. */
  route?: VillagerSpot[];
  /** Altura do banco (m), para quem senta. */
  seat?: number;
  /** Leva isto pendurado na mão esquerda (quem passeia) ou tem ao lado, no chão (quem trabalha parado). */
  extra?: VillagerProp;
}

/** O que os aldeões sabem do mapa. */
export interface VillagerWorld {
  terrain: Terrain;
  /** Quanto de água tem acima do ponto (m). */
  waterDepth: (x: number, y: number, z: number) => number;
  sites: readonly Site[];
  trees: readonly Blocker[];
  rocks: readonly Blocker[];
  posts: readonly VillagerPostDef[];
}

/** Um ponto da rota de quem anda. `stop`: ali ele para (os outros são só esquinas do caminho). */
export interface RoutePoint {
  x: number;
  z: number;
  stop: boolean;
}

/** Um aldeão com o lugar já resolvido no mundo. */
export interface VillagerPost {
  def: VillagerPostDef;
  x: number;
  z: number;
  /** Para onde olha parado (rad; 0 = +z). */
  facing: number;
  /** Vazia para quem não sai do lugar. */
  route: RoutePoint[];
}

/** O chão por onde os aldeões andam: o mesmo dos inimigos (seco, sem parede nem tronco no caminho). */
export function villagerGround(world: VillagerWorld): EnemyGround {
  return new EnemyGround({ terrain: world.terrain, waterDepth: world.waterDepth, sites: world.sites, gates: [], trees: world.trees, rocks: world.rocks, spawn: { x: 0, z: 0 } });
}

/**
 * Resolve os postos de um mapa, sempre do mesmo jeito. Quem trabalha parado fica exatamente onde o
 * mapa diz (dentro do quintal, encostado no varal): só precisa de chão seco. Quem anda tem os
 * pontos levados para o chão livre mais próximo e ligados por caminhos que contornam casas, cercas
 * e árvores. Posto de um terreno que o mapa não tem, na água ou sem caminho fica de fora.
 */
export function planVillagers(world: VillagerWorld, ground: EnemyGround = villagerGround(world)): VillagerPost[] {
  const posts: VillagerPost[] = [];
  const resolve = (spot: VillagerSpot): { x: number; z: number; site?: Site } | null => {
    if (!spot.site) return { x: spot.x, z: spot.z };
    const site = world.sites.find((s) => s.name === spot.site);
    return site ? { ...fromSite(site, spot.x, spot.z), site } : null;
  };
  for (const def of world.posts) {
    const at = resolve(def.at);
    if (!at) continue;
    const facing = (at.site?.yaw ?? 0) + (def.yaw ?? 0);
    if (!ACTS[def.act].walks) {
      if (ground.depthAt(at.x, at.z) > 0.05) continue;
      posts.push({ def, x: at.x, z: at.z, facing, route: [] });
      continue;
    }
    const spots = [def.at, ...(def.route ?? [])].map(resolve);
    if (spots.length < 2 || spots.some((s) => s === null)) continue;
    const stops = spots.map((s) => ground.nearestClear(s!.x, s!.z, 4));
    if (stops.some((s) => s === null)) continue;
    const route: RoutePoint[] = [];
    let open = true;
    stops.forEach((stop, i) => {
      const corners = ground.path(stop!, stops[(i + 1) % stops.length]!);
      if (!corners) open = false;
      route.push({ ...stop!, stop: true }, ...(corners ?? []).slice(0, -1).map((c) => ({ ...c, stop: false })));
    });
    if (open) posts.push({ def, x: route[0].x, z: route[0].z, facing, route });
  }
  return posts;
}

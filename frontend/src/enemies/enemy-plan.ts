import { cellRandom } from '../core/random';
import type { Terrain } from '../world/terrain';
import { distanceToSite, fromSite, type Site } from '../world/village-layout';
import type { EnemyKindId } from './enemy-kinds';

/** Algo redondo no caminho: tronco ou pedra. */
export interface Blocker {
  x: number;
  z: number;
  radius: number;
}

/** O que os inimigos sabem do mapa. */
export interface EnemyWorld {
  terrain: Terrain;
  /** Quanto de água tem acima do ponto (m). */
  waterDepth: (x: number, y: number, z: number) => number;
  sites: readonly Site[];
  /** Os terrenos dos portões do mapa (também estão em `sites`). */
  gates: readonly Site[];
  trees: readonly Blocker[];
  rocks: readonly Blocker[];
  /** Onde a Nagi nasce: ninguém fica à vista dali. */
  spawn: { x: number; z: number };
  /** Outros lugares em que ninguém fica (o acampamento da tela de início, por exemplo). */
  avoid?: readonly Blocker[];
  /** Quantos de cada, no máximo (sem isto: 2 rondas Kawauso, sentinelas em todo portão, 2 funayūrei, 1 nure-onna). */
  counts?: Partial<Record<EnemyKindId, number>>;
  salt?: number;
}

/** Onde um inimigo fica e o que faz ali. */
export interface EnemyPost {
  kind: EnemyKindId;
  /** A ronda (em laço) ou, com um ponto só, o posto. Para quem paira, o centro da deriva. */
  route: { x: number; z: number }[];
  /** Para onde olha parado (rad; 0 = +z). */
  facing: number;
  /** Raio da deriva de quem paira (m). */
  drift?: number;
}

const DEFAULTS: Record<EnemyKindId, number> = { kawauso: 2, 'kurozumi-soldier': 8, funayurei: 2, 'nure-onna': 1 };
type Point = { x: number; z: number };
/** Folga com que as rondas são traçadas (m): quem anda nelas nunca raspa em nada. */
const PAD = 0.4;
/** Folga entre a ronda e as paredes do terreno que ela contorna (m). */
const MARGIN = 4.5;
/** Ninguém a menos disto de onde a Nagi nasce (m). */
const AWAY = 45;
/** As rondas podem chegar mais perto, mas não à vista de quem acabou de nascer (m). */
const PATROL_AWAY = 28;

/** O chão visto por quem anda: seco, sem ladeira forte, sem tronco, pedra, parede ou peça solta. */
export class EnemyGround {
  private readonly pieces: Blocker[] = [];

  constructor(readonly world: EnemyWorld) {
    // As peças soltas em volta das casas (carroça, fardos, lanterna) não estão no chão nivelado
    for (const site of world.sites) {
      for (const piece of site.pieces) {
        if (piece.dx === undefined && piece.dz === undefined) continue;
        this.pieces.push({ ...fromSite(site, piece.dx ?? 0, piece.dz ?? 0), radius: 1.5 });
      }
    }
  }

  heightAt(x: number, z: number): number {
    return this.world.terrain.heightAt(x, z);
  }

  depthAt(x: number, z: number): number {
    return this.world.waterDepth(x, this.heightAt(x, z), z);
  }

  /**
   * Dá para estar de pé em (x, z)? `inside`: o terreno em que ele pode pisar (o do posto dele).
   * `pad`: folga a mais em volta de tudo (m); as rondas são traçadas com folga, para a curva caber.
   */
  clear(x: number, z: number, inside?: Site, pad = 0): boolean {
    const { terrain, trees, rocks, sites } = this.world;
    const edge = terrain.size / 2 - 4;
    if (Math.abs(x) > edge || Math.abs(z) > edge) return false;
    if (terrain.slopeAt(x, z) > 24 - pad * 8 || this.depthAt(x, z) > 0.05) return false;
    for (const list of [trees, rocks, this.pieces]) {
      for (const o of list) if (Math.hypot(o.x - x, o.z - z) < o.radius + 0.45 + pad) return false;
    }
    for (const site of sites) if (site !== inside && distanceToSite(site, x, z) < 1 + pad) return false;
    return true;
  }

  /** O caminho reto entre dois pontos está livre? */
  clearLine(a: Point, b: Point, inside?: Site, pad = 0): boolean {
    const steps = Math.max(1, Math.ceil(Math.hypot(b.x - a.x, b.z - a.z) / 0.5));
    for (let i = 0; i <= steps; i++) {
      const t = i / steps;
      if (!this.clear(a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t, inside, pad)) return false;
    }
    return true;
  }

  /** O ponto livre mais perto de (x, z), numa grade de 1 m, até `reach` metros; `null` se não houver. */
  nearestClear(x: number, z: number, reach: number): Point | null {
    let best: Point | null = null;
    let bestDist = Infinity;
    const cx = Math.round(x);
    const cz = Math.round(z);
    for (let dz = -reach; dz <= reach; dz++) {
      for (let dx = -reach; dx <= reach; dx++) {
        const d = Math.hypot(cx + dx - x, cz + dz - z);
        if (d < bestDist && d <= reach && this.clear(cx + dx, cz + dz, undefined, PAD)) {
          best = { x: cx + dx, z: cz + dz };
          bestDist = d;
        }
      }
    }
    return best;
  }

  /**
   * Caminho livre de `a` até `b` (pontos da grade de 1 m), contornando o que houver: A* nas oito
   * direções, sem se afastar mais de `slack` metros da caixa que contém os dois. Devolve só as
   * esquinas (sem `a`, com `b`); `null` se não há caminho.
   */
  path(a: Point, b: Point, slack = 10): Point[] | null {
    const minX = Math.min(a.x, b.x) - slack;
    const minZ = Math.min(a.z, b.z) - slack;
    const w = Math.abs(a.x - b.x) + 2 * slack + 1;
    const h = Math.abs(a.z - b.z) + 2 * slack + 1;
    const id = (p: Point): number => (p.z - minZ) * w + (p.x - minX);
    const open = new Map<number, { p: Point; g: number; f: number }>();
    const cost = new Map<number, number>([[id(a), 0]]);
    const from = new Map<number, Point>();
    const closed = new Set<number>();
    const free = new Map<number, boolean>();
    const isFree = (p: Point): boolean => {
      const k = id(p);
      if (!free.has(k)) free.set(k, this.clear(p.x, p.z, undefined, PAD));
      return free.get(k)!;
    };
    open.set(id(a), { p: a, g: 0, f: Math.hypot(b.x - a.x, b.z - a.z) });
    while (open.size > 0) {
      let current: { p: Point; g: number; f: number } | null = null;
      for (const node of open.values()) if (!current || node.f < current.f) current = node;
      const { p, g } = current!;
      if (p.x === b.x && p.z === b.z) break;
      open.delete(id(p));
      closed.add(id(p));
      for (let dz = -1; dz <= 1; dz++) {
        for (let dx = -1; dx <= 1; dx++) {
          const n = { x: p.x + dx, z: p.z + dz };
          if ((dx === 0 && dz === 0) || n.x < minX || n.z < minZ || n.x >= minX + w || n.z >= minZ + h) continue;
          const k = id(n);
          // Na diagonal, os dois vizinhos de lado também têm de estar livres: não se corta quina
          if (closed.has(k) || !isFree(n) || (dx !== 0 && dz !== 0 && (!isFree({ x: p.x + dx, z: p.z }) || !isFree({ x: p.x, z: p.z + dz })))) continue;
          const ng = g + Math.hypot(dx, dz);
          if (ng >= (cost.get(k) ?? Infinity)) continue;
          cost.set(k, ng);
          from.set(k, p);
          open.set(k, { p: n, g: ng, f: ng + Math.hypot(b.x - n.x, b.z - n.z) });
        }
      }
    }
    if (!from.has(id(b))) return null;
    const cells: Point[] = [b];
    while (from.has(id(cells[0]))) cells.unshift(from.get(id(cells[0]))!);
    // Só as esquinas: de cada ponto, segue reto até o mais longe que der
    const corners: Point[] = [];
    for (let i = 0; i < cells.length - 1; ) {
      let j = cells.length - 1;
      while (j > i + 1 && !this.clearLine(cells[i], cells[j], undefined, PAD)) j--;
      corners.push(cells[j]);
      i = j;
    }
    return corners;
  }
}

/**
 * Decide quem fica onde num mapa, sempre do mesmo jeito para o mesmo mapa:
 *   soldados   dois de sentinela do lado de dentro de cada portão, de frente para quem chega,
 *              e dois do lado de fora do portão do forte
 *   Kawauso    rondas em volta de construções, pelo lado de fora
 *   funayūrei  à deriva sobre a água funda
 *   nure-onna  na beira d'água, de frente para a terra, com a serpente dentro da água
 */
export function planEnemies(world: EnemyWorld, ground = new EnemyGround(world)): EnemyPost[] {
  const want = { ...DEFAULTS, ...world.counts };
  const salt = world.salt ?? 0;
  const posts: EnemyPost[] = [];
  const off = (x: number, z: number): boolean => !world.avoid?.some((a) => Math.hypot(x - a.x, z - a.z) < a.radius);
  const far = (x: number, z: number): boolean => Math.hypot(x - world.spawn.x, z - world.spawn.z) > AWAY && off(x, z);

  // Sentinelas: um de cada lado do caminho, uns passos para dentro do torii
  let soldiers = 0;
  for (const gate of world.gates) {
    const ahead = fromSite(gate, 0, 1);
    const facing = Math.atan2(ahead.x - gate.x, ahead.z - gate.z);
    for (const side of [-1, 1]) {
      const at = fromSite(gate, side * 2.9, 5.6);
      if (soldiers >= want['kurozumi-soldier'] || !ground.clear(at.x, at.z, gate)) continue;
      // Viram um pouco para o caminho, um para o outro
      posts.push({ kind: 'kurozumi-soldier', route: [at], facing: facing - side * 0.35 });
      soldiers++;
    }
  }

  // O portão de uma muralha (o do forte) também tem a sua dupla, do lado de fora
  for (const site of world.sites) {
    for (const piece of site.pieces) {
      if (piece.piece !== 'castle-gate') continue;
      const dx = piece.dx ?? 0;
      const dz = piece.dz ?? 0;
      const len = Math.hypot(dx, dz) || 1;
      const out = { x: dx / len, z: dz / len };
      const a = fromSite(site, dx, dz);
      const b = fromSite(site, dx + out.x, dz + out.z);
      const facing = Math.atan2(b.x - a.x, b.z - a.z);
      for (const side of [-1, 1]) {
        const at = fromSite(site, dx + out.x * 3.4 - out.z * side * 2.7, dz + out.z * 3.4 + out.x * side * 2.7);
        if (soldiers >= want['kurozumi-soldier'] || !far(at.x, at.z) || !ground.clear(at.x, at.z, site)) continue;
        posts.push({ kind: 'kurozumi-soldier', route: [at], facing: facing - side * 0.3 });
        soldiers++;
      }
    }
  }

  // Rondas: o contorno de uma construção, com folga, se o caminho todo estiver livre
  const gates = new Set(world.gates);
  const yards = world.sites
    .filter((s) => !gates.has(s) && !s.shore && Math.hypot(s.x - world.spawn.x, s.z - world.spawn.z) > PATROL_AWAY && off(s.x, s.z) && Math.max(s.halfX, s.halfZ) <= 12)
    .map((site, i) => ({ site, order: cellRandom(i, 3, 9173 + salt) }))
    .sort((a, b) => a.order - b.order);
  const patrolled: Site[] = [];
  for (const { site } of yards) {
    if (patrolled.length >= want.kawauso) break;
    // Duas rondas não ficam uma em cima da outra
    if (patrolled.some((p) => Math.hypot(p.x - site.x, p.z - site.z) < 40)) continue;
    const hx = site.halfX + MARGIN;
    const hz = site.halfZ + MARGIN;
    // Os quatro cantos, cada um no ponto livre mais perto, ligados por caminhos que contornam o que houver
    const corners = [fromSite(site, -hx, hz), fromSite(site, hx, hz), fromSite(site, hx, -hz), fromSite(site, -hx, -hz)].map((c) => ground.nearestClear(c.x, c.z, 4));
    if (corners.some((c) => !c)) continue;
    const route: Point[] = [];
    for (let i = 0; i < 4; i++) {
      const leg = ground.path(corners[i]!, corners[(i + 1) % 4]!);
      if (!leg) {
        route.length = 0;
        break;
      }
      route.push(...leg);
    }
    // Um contorno que dá voltas demais (ou atalha por dentro) não serve de ronda
    if (route.length < 4 || route.length > 14) continue;
    route.unshift(route.pop()!);
    patrolled.push(site);
    posts.push({ kind: 'kawauso', route, facing: 0 });
  }

  // Água: varre o mapa numa grade e fica com os pontos que servem
  const half = world.terrain.size / 2 - 12;
  const deep: { x: number; z: number; order: number }[] = [];
  const shore: { x: number; z: number; facing: number; order: number }[] = [];
  for (let iz = 0, z = -half; z <= half; z += 6, iz++) {
    for (let ix = 0, x = -half; x <= half; x += 6, ix++) {
      if (!far(x, z)) continue;
      const depth = ground.depthAt(x, z);
      const order = cellRandom(ix, iz, 4409 + salt);
      // Funda o bastante em volta toda para a deriva não encalhar
      if (depth > 1.2 && depth < 6 && [0, 1, 2, 3].every((k) => ground.depthAt(x + Math.cos(k * 1.57) * 7, z + Math.sin(k * 1.57) * 7) > 0.9)) deep.push({ x, z, order });
      if (depth > 0.2 && depth < 0.5 && world.terrain.slopeAt(x, z) < 12 && world.sites.every((s) => distanceToSite(s, x, z) > 8)) {
        // De frente para onde a água fica mais rasa: a terra
        const gx = ground.depthAt(x - 1.5, z) - ground.depthAt(x + 1.5, z);
        const gz = ground.depthAt(x, z - 1.5) - ground.depthAt(x, z + 1.5);
        const facing = Math.atan2(gx, gz);
        // A serpente tem 3 m para trás: lá tem de ser água
        const behind = ground.depthAt(x - Math.sin(facing) * 3, z - Math.cos(facing) * 3);
        if (Math.hypot(gx, gz) > 0.02 && behind > depth + 0.15 && behind < depth + 0.9) shore.push({ x, z, facing, order });
      }
    }
  }
  deep.sort((a, b) => a.order - b.order);
  const ghosts: { x: number; z: number }[] = [];
  for (const p of deep) {
    if (ghosts.length >= want.funayurei) break;
    if (ghosts.some((g) => Math.hypot(g.x - p.x, g.z - p.z) < 30)) continue;
    ghosts.push(p);
    posts.push({ kind: 'funayurei', route: [{ x: p.x, z: p.z }], facing: p.order * Math.PI * 2, drift: 6 });
  }
  shore.sort((a, b) => a.order - b.order);
  for (const p of shore.slice(0, want['nure-onna'])) posts.push({ kind: 'nure-onna', route: [{ x: p.x, z: p.z }], facing: p.facing });

  return posts;
}

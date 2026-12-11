import { beforeAll, describe, expect, it } from 'vitest';
import { distanceToPath, gradePaths, pathAt, samplePath, type Path } from '../src/world/paths';
import { SEA_LEVEL } from '../src/world/terrain-shape';
import { SITES, distanceToSite } from '../src/world/village-layout';
import { PATHS, villageTrailAt } from '../src/world/village-paths';
import { buildWorldGround, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { PlayerSim } from './support/player-sim';

/** Os caminhos de Minasoko (world/village-paths.ts) sobre o mundo de verdade, só com o chão. */
let sim: PlayerSim;
let ground: WorldGround;

beforeAll(async () => {
  sim = await PlayerSim.create({
    level: (physics) => {
      ground = buildWorldGround(physics);
      return { spawn: ground.spawn, sync: () => {} };
    },
  });
  sim.step(0.3);
});

/** Ladeira (graus) entre dois pontos seguidos do caminho. */
function steepest(path: Path): number {
  const pts = samplePath(path, 1);
  let worst = 0;
  for (let i = 0; i + 1 < pts.length; i++) {
    const run = Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].z - pts[i].z);
    if (run < 0.3) continue;
    const rise = ground.terrain.heightAt(pts[i + 1].x, pts[i + 1].z) - ground.terrain.heightAt(pts[i].x, pts[i].z);
    worst = Math.max(worst, (Math.atan(Math.abs(rise) / run) * 180) / Math.PI);
  }
  return worst;
}

describe('caminhos desenhados', () => {
  it('pathAt vale 1 no miolo do caminho e 0 longe dele', () => {
    const path: Path = { name: 'reta', width: 2, points: [[0, 0], [40, 0]] };
    for (let x = 2; x <= 38; x += 3) {
      expect(pathAt([path], x, 0), `miolo em x=${x}`).toBeGreaterThan(0.7);
      expect(pathAt([path], x, 6), `fora em x=${x}`).toBe(0);
    }
    expect(distanceToPath(path, 20, 3)).toBeCloseTo(3);
    expect(distanceToPath(path, -4, 3)).toBeCloseTo(5);
  });

  it('samplePath anda o caminho inteiro, ponta a ponta', () => {
    const pts = samplePath({ name: 'L', width: 1, points: [[0, 0], [10, 0], [10, 5]] }, 1);
    expect(pts[0]).toEqual({ x: 0, z: 0 });
    expect(pts[pts.length - 1]).toEqual({ x: 10, z: 5 });
    for (let i = 0; i + 1 < pts.length; i++) expect(Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].z - pts[i].z)).toBeLessThanOrEqual(1.001);
  });

  it('gradePaths troca um degrau por uma rampa, sem mexer nas pontas nem longe do caminho', () => {
    const step = (x: number): number => (x < 20 ? 0 : 6); // barranco de 6 m no meio
    const path: Path = { name: 'reta', width: 2, points: [[0, 0], [40, 0]] };
    const graded = gradePaths(step, [path], { free: () => 1 });
    expect(graded(0, 0)).toBeCloseTo(0);
    expect(graded(40, 0)).toBeCloseTo(6);
    for (let x = 0; x < 40; x++) expect(graded(x + 1, 0) - graded(x, 0), `x=${x}`).toBeLessThan(0.3);
    expect(graded(20, 0)).toBeGreaterThan(2);
    expect(graded(20, 0)).toBeLessThan(4);
    expect(graded(19, 12)).toBe(0);
    expect(graded(21, 12)).toBe(6);
    // Onde `free` é 0 (terreno de construção, margem de lago) o chão não muda
    const held = gradePaths(step, [path], { free: (x) => (x > 15 && x < 25 ? 0 : 1) });
    expect(held(19, 0)).toBe(0);
    expect(held(21, 0)).toBe(6);
  });
});

describe('caminhos de Minasoko', () => {
  it('ficam em chão seco e sem ladeira forte', () => {
    for (const path of PATHS) {
      for (const p of samplePath(path, 1)) {
        const y = ground.terrain.heightAt(p.x, p.z);
        expect(worldWaterDepth(ground.terrain, p.x, y, p.z), `${path.name} em (${p.x.toFixed(0)}, ${p.z.toFixed(0)})`).toBeLessThanOrEqual(0);
        expect(y - SEA_LEVEL, path.name).toBeGreaterThan(2.5);
      }
      expect(steepest(path), path.name).toBeLessThan(25); // a Nagi sobe até 45°
    }
    // A estrada e as ruas, por onde mais se anda, são quase planas
    for (const name of ['estrada do norte', 'rua da vila', 'caminho do oeste', 'rua do pouso']) {
      expect(steepest(PATHS.find((p) => p.name === name)!), name).toBeLessThan(10);
    }
  });

  it('só atravessam o terreno de uma construção onde há passagem: portões, torii e praça', () => {
    const open = ['poço', 'portão', 'torii do caminho', 'portão do templo', 'portão do norte', 'forte', 'celeiro'];
    for (const path of PATHS) {
      for (const p of samplePath(path, 0.5)) {
        for (const site of SITES) {
          if (open.includes(site.name)) continue;
          expect(distanceToSite(site, p.x, p.z), `${path.name} dentro de ${site.name}`).toBeGreaterThan(0);
        }
      }
    }
  });

  it('toda construção tem um caminho chegando perto', () => {
    for (const site of SITES) {
      let near = Infinity;
      for (const path of PATHS) for (const p of samplePath(path, 0.5)) near = Math.min(near, distanceToSite(site, p.x, p.z));
      expect(near, site.name).toBeLessThan(6);
    }
  });

  it('formam uma rede só: de qualquer caminho se chega a qualquer outro', () => {
    const touches = (a: Path, b: Path): boolean =>
      [a.points[0], a.points[a.points.length - 1]].some(([x, z]) => distanceToPath(b, x, z) < 2.5);
    const seen = new Set<Path>([PATHS[0]]);
    const queue = [PATHS[0]];
    while (queue.length) {
      const a = queue.pop()!;
      for (const b of PATHS) {
        if (seen.has(b) || !(touches(a, b) || touches(b, a))) continue;
        seen.add(b);
        queue.push(b);
      }
    }
    expect(PATHS.filter((p) => !seen.has(p)).map((p) => p.name)).toEqual([]);
  });

  it('o chão é pintado de terra em cima do traçado e a mata não nasce nele', () => {
    for (const path of PATHS) {
      const pts = samplePath(path, 1);
      const painted = pts.filter((p) => villageTrailAt(p.x, p.z) > 0.5).length;
      expect(painted / pts.length, path.name).toBeGreaterThan(0.9);
      for (const t of ground.trees) expect(distanceToPath(path, t.x, t.z), `${t.species} em ${path.name}`).toBeGreaterThan(0.6);
    }
  });

  it('a Nagi percorre cada caminho andando, de ponta a ponta', () => {
    for (const path of PATHS) {
      const pts = samplePath(path, 2);
      let next = 1;
      sim.placeAt(pts[0].x, pts[0].z, ground.terrain.heightAt(pts[0].x, pts[0].z));
      sim.onStep = () => {
        const f = sim.feet;
        while (next < pts.length - 1 && Math.hypot(pts[next].x - f.x, pts[next].z - f.z) < 1.2) next++;
        const d = Math.hypot(pts[next].x - f.x, pts[next].z - f.z);
        if (d > 0.05) sim.move((pts[next].x - f.x) / d, -(pts[next].z - f.z) / d);
      };
      sim.input.sprint = true;
      sim.step(pts.length * 2 * 0.45 + 4); // folga: bem mais devagar que a corrida dela
      sim.onStep = null;
      const end = pts[pts.length - 1];
      expect(Math.hypot(end.x - sim.feet.x, end.z - sim.feet.z), path.name).toBeLessThan(1.5);
    }
  });
});

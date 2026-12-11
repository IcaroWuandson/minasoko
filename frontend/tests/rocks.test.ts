import { beforeAll, describe, expect, it } from 'vitest';
import { RAPIER } from '../src/core/physics';
import { ROCK_KINDS, ROCK_KIND_IDS, ROCK_VARIANTS, rockShape, scatterRocks, type RockKindId, type RockSpot } from '../src/world/rocks';
import { SEA_LEVEL } from '../src/world/terrain-shape';
import { villageTrailAt } from '../src/world/village-paths';
import { buildWorldGround, worldClearings, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { bounds, glbExists, modelPath, nodeNames, readGlb, triangleCount } from './support/glb';
import { PlayerSim } from './support/player-sim';

// Modelos das pedras: confere cada tipo cujo .glb já foi gerado (tools/blender/build-rock-<tipo>.py)
describe.each(ROCK_KIND_IDS)('rock-%s.glb', (kind) => {
  const path = modelPath(`rock-${kind}`);
  const spec = ROCK_KINDS[kind];
  const glb = glbExists(path) ? readGlb(path) : null;
  const variants = ROCK_VARIANTS.map((v) => `${kind}_${v}`);

  it.skipIf(!glb)('tem as três variações, cada uma dentro do orçamento de triângulos', () => {
    expect(nodeNames(glb!).sort()).toEqual(variants);
    for (const name of variants) {
      expect(triangleCount(glb!, name), name).toBeLessThanOrEqual(spec.budget);
      expect(triangleCount(glb!, name), name).toBeGreaterThanOrEqual(40);
    }
    expect(glb!.bytes).toBeLessThan(120 * 1024);
  });

  it.skipIf(!glb)('usa um material só, opaco, com a textura dentro do arquivo', () => {
    expect(glb!.json.materials).toHaveLength(1);
    expect(glb!.json.materials[0].name).toBe(`rock-${kind}`);
    expect(glb!.json.materials[0].alphaMode ?? 'OPAQUE').toBe('OPAQUE');
    expect(glb!.json.images).toHaveLength(1);
  });

  it.skipIf(!glb)('assenta na origem, com uma parte enterrada, na altura do tipo, e bate com o .json da colisão', () => {
    ROCK_VARIANTS.forEach((letter, i) => {
      const { min, max } = bounds(glb!, `${kind}_${letter}`);
      expect(min[1], letter).toBeLessThanOrEqual(-0.03);
      expect(max[1], letter).toBeGreaterThanOrEqual(spec.height[0]);
      expect(max[1], letter).toBeLessThanOrEqual(spec.height[1]);
      const shape = rockShape({ kind, variant: i });
      expect(shape.height, letter).toBeCloseTo(max[1], 2);
      expect(Math.max(-min[0], max[0], -min[2], max[2]), letter).toBeLessThanOrEqual(shape.radius + 0.01);
      // Só as pedras mais altas que um degrau (0,4 m) têm colisão
      expect(shape.hulls.length > 0, letter).toBe(kind !== 'pebbles');
      for (const hull of shape.hulls) expect(hull.length % 3).toBe(0);
    });
  });
});

describe('pedras do recorte de mundo', () => {
  let sim: PlayerSim;
  let ground: WorldGround;
  const of = (kind: RockKindId): RockSpot[] => ground.rocks.filter((r) => r.kind === kind);
  const solid = (r: RockSpot): boolean => r.kind !== 'pebbles';

  beforeAll(async () => {
    sim = await PlayerSim.create({
      level: (physics) => {
        ground = buildWorldGround(physics);
        return { spawn: ground.spawn, sync: () => {} };
      },
    });
  });

  it('são sempre as mesmas e há um número razoável de cada tipo', () => {
    const again = scatterRocks(ground.terrain, {
      seaLevel: SEA_LEVEL,
      waterDepth: (x, y, z) => worldWaterDepth(ground.terrain, x, y, z),
      clearings: worldClearings(ground.spawn),
      trees: ground.trees,
      trailAt: villageTrailAt,
    });
    expect(again).toEqual(ground.rocks);
    const range: Record<RockKindId, [number, number]> = { boulder: [10, 60], shore: [12, 80], field: [50, 220], pebbles: [200, 800] };
    for (const kind of ROCK_KIND_IDS) {
      expect(of(kind).length, kind).toBeGreaterThanOrEqual(range[kind][0]);
      expect(of(kind).length, kind).toBeLessThanOrEqual(range[kind][1]);
    }
  });

  it('pedra que bloqueia não nasce em caminho, clareira, terreno de construção nem colada numa árvore', () => {
    const clearings = worldClearings(ground.spawn);
    for (const r of ground.rocks.filter(solid)) {
      const reach = rockShape(r).radius * r.scale;
      const where = `${r.kind} em ${r.x.toFixed(0)}, ${r.z.toFixed(0)}`;
      expect(villageTrailAt(r.x, r.z), where).toBeLessThanOrEqual(0.2);
      for (const c of clearings) expect(Math.hypot(r.x - c.x, r.z - c.z), where).toBeGreaterThanOrEqual(c.radius + reach);
      for (const t of ground.trees) expect(Math.hypot(r.x - t.x, r.z - t.z), where).toBeGreaterThanOrEqual(reach + 1.5);
    }
  });

  it('só as pedras da margem ficam perto da água, e nenhuma fica no fundo', () => {
    const { terrain } = ground;
    for (const r of ground.rocks) {
      const depth = worldWaterDepth(terrain, r.x, terrain.heightAt(r.x, r.z), r.z);
      expect(depth, r.kind).toBeLessThanOrEqual(r.kind === 'shore' ? 0.55 : r.kind === 'pebbles' ? 0.1 : 0);
    }
    for (const r of of('shore')) {
      const wet = [[0, 0], [3, 0], [-3, 0], [0, 3], [0, -3]].some(([dx, dz]) => worldWaterDepth(terrain, r.x + dx, terrain.heightAt(r.x + dx, r.z + dz), r.z + dz) > 0);
      expect(wet).toBe(true);
    }
  });

  it('as pedras não nascem umas dentro das outras', () => {
    const solids = ground.rocks.filter(solid);
    solids.forEach((a, i) => {
      for (let j = i + 1; j < solids.length; j++) {
        const b = solids[j];
        expect(Math.hypot(a.x - b.x, a.z - b.z)).toBeGreaterThan(1.9);
      }
    });
  });

  it('toda pedra que bloqueia tem colisão do tamanho dela', () => {
    sim.step(1 / 60); // a física só responde a raios depois de um passo
    for (const r of ground.rocks.filter(solid)) {
      const top = r.y + rockShape(r).height * r.scale;
      const hit = sim.physics.world.castRay(new RAPIER.Ray({ x: r.x, y: 200, z: r.z }, { x: 0, y: -1, z: 0 }), 400, true, undefined, undefined, sim.player.collider);
      const y = 200 - hit!.timeOfImpact;
      expect(y, r.kind).toBeLessThanOrEqual(top + 0.02);
      expect(y, r.kind).toBeGreaterThanOrEqual(r.y + rockShape(r).height * r.scale * 0.5);
    }
  });

  it.each(['boulder', 'field'] as const)('a Nagi esbarra numa pedra "%s": desvia em vez de atravessar ou subir', (kind) => {
    const { terrain } = ground;
    // Uma pedra em chão quase plano, com espaço livre ao sul para a corrida
    const rock = of(kind).find((r) => {
      const run = rockShape(r).radius * r.scale + 3;
      return (
        terrain.slopeAt(r.x, r.z) < 9 &&
        terrain.slopeAt(r.x, r.z + run) < 9 &&
        ground.trees.every((t) => Math.hypot(t.x - r.x, t.z - (r.z + run / 2)) > run / 2 + 1.2) &&
        ground.rocks.every((o) => o === r || !solid(o) || Math.hypot(o.x - r.x, o.z - (r.z + run / 2)) > run / 2 + 1.5)
      );
    })!;
    expect(rock, kind).toBeDefined();
    const shape = rockShape(rock);
    const start = rock.z + shape.radius * rock.scale + 3;
    sim.placeAt(rock.x, start, terrain.heightAt(rock.x, start));
    sim.move(0, 1); // para o norte, direto na pedra
    let nearest = Infinity;
    let highest = -Infinity;
    sim.onStep = () => {
      nearest = Math.min(nearest, Math.hypot(sim.feet.x - rock.x, sim.feet.z - rock.z));
      highest = Math.max(highest, sim.feet.y - terrain.heightAt(sim.feet.x, sim.feet.z));
    };
    sim.step(3);
    sim.onStep = null;
    sim.move(0, 0);
    expect(nearest, kind).toBeLessThan(shape.radius * rock.scale + 1); // chegou até ela
    expect(nearest, kind).toBeGreaterThan(0.45); // e não passou pelo miolo
    expect(highest, kind).toBeLessThan(shape.height * rock.scale * 0.6); // nem andou por cima
  });

  it('a Nagi passa por cima das pedrinhas sem parar', () => {
    const { terrain } = ground;
    const rock = of('pebbles').find(
      (r) =>
        terrain.slopeAt(r.x, r.z) < 8 &&
        terrain.slopeAt(r.x, r.z + 3) < 8 &&
        terrain.slopeAt(r.x, r.z - 3) < 8 &&
        worldWaterDepth(terrain, r.x, terrain.heightAt(r.x, r.z + 3), r.z + 3) <= 0 &&
        ground.trees.every((t) => Math.hypot(t.x - r.x, t.z - r.z) > 5) &&
        ground.rocks.every((o) => !solid(o) || Math.hypot(o.x - r.x, o.z - r.z) > 6),
    )!;
    expect(rock).toBeDefined();
    sim.placeAt(rock.x, rock.z + 3, terrain.heightAt(rock.x, rock.z + 3));
    sim.move(0, 1);
    sim.step(2.5);
    sim.move(0, 0);
    expect(sim.feet.z).toBeLessThan(rock.z - 1.5);
  });
});

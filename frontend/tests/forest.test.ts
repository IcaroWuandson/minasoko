import { readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import { PINE_VARIANTS, scatterPines } from '../src/world/forest';
import { trailAt } from '../src/world/ground-cover';
import { SEA_LEVEL } from '../src/world/terrain-shape';
import { SITES, distanceToSite } from '../src/world/village-layout';
import { buildWorldGround, worldClearings, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { PlayerSim } from './support/player-sim';

/** Lê só o bloco JSON de um .glb (sem carregar malha nem textura). */
function readGlbJson(path: string): any {
  const buf = readFileSync(path);
  expect(buf.toString('latin1', 0, 4)).toBe('glTF');
  return JSON.parse(buf.toString('utf8', 20, 20 + buf.readUInt32LE(12)));
}

describe('tree-pine.glb (gerado por tools/blender/build-tree-pine.py)', () => {
  const path = new URL('../public/assets/models/tree-pine.glb', import.meta.url).pathname;
  const gltf = readGlbJson(path);

  it('tem as três variações, cada uma dentro do orçamento de 600 triângulos', () => {
    for (const name of PINE_VARIANTS) {
      const mesh = gltf.meshes.find((m: any) => m.name === name);
      expect(mesh, name).toBeDefined();
      const triangles = mesh.primitives.reduce((n: number, p: any) => n + gltf.accessors[p.indices].count / 3, 0);
      expect(triangles).toBeLessThanOrEqual(600);
      expect(triangles).toBeGreaterThan(150);
    }
    expect(readFileSync(path).length).toBeLessThan(300 * 1024);
  });

  it('usa um material só, com a folhagem recortada pelo alfa e visível dos dois lados', () => {
    expect(gltf.materials).toHaveLength(1);
    expect(gltf.materials[0].alphaMode).toBe('MASK');
    expect(gltf.materials[0].doubleSided).toBe(true);
  });
});

describe('bosque de pinheiros', () => {
  let sim: PlayerSim;
  let ground: WorldGround;

  beforeAll(async () => {
    sim = await PlayerSim.create({
      level: (physics) => {
        ground = buildWorldGround(physics);
        return { spawn: ground.spawn, sync: () => {} };
      },
    });
  });

  it('é sempre o mesmo e tem um número razoável de árvores', () => {
    const again = scatterPines(ground.terrain, {
      seaLevel: SEA_LEVEL,
      waterDepth: (x, y, z) => worldWaterDepth(ground.terrain, x, y, z),
      clearings: worldClearings(ground.spawn),
    });
    expect(again).toEqual(ground.pines);
    expect(ground.pines.length).toBeGreaterThan(70);
    expect(ground.pines.length).toBeLessThan(260);
    for (let v = 0; v < PINE_VARIANTS.length; v++) expect(ground.pines.filter((p) => p.variant === v).length).toBeGreaterThan(8);
  });

  it('nenhuma árvore nasce na água, na areia, em ladeira forte, numa trilha ou em cima do spawn', () => {
    const { terrain, spawn } = ground;
    for (const p of ground.pines) {
      expect(p.y).toBeCloseTo(terrain.heightAt(p.x, p.z), 5);
      expect(p.y - SEA_LEVEL).toBeGreaterThan(1.7);
      expect(worldWaterDepth(terrain, p.x, p.y, p.z)).toBeLessThanOrEqual(0);
      expect(terrain.slopeAt(p.x, p.z)).toBeLessThanOrEqual(27);
      expect(trailAt(p.x, p.z)).toBeLessThanOrEqual(0.25);
      expect(Math.hypot(p.x - spawn.x, p.z - spawn.z)).toBeGreaterThanOrEqual(7);
    }
  });

  it('nenhuma árvore nasce no terreno de uma construção', () => {
    for (const site of SITES) {
      for (const p of ground.pines) expect(distanceToSite(site, p.x, p.z), site.name).toBeGreaterThan(2);
    }
  });

  it('as árvores não nascem coladas umas nas outras', () => {
    let closest = Infinity;
    ground.pines.forEach((a, i) => {
      for (let j = i + 1; j < ground.pines.length; j++) {
        closest = Math.min(closest, Math.hypot(a.x - ground.pines[j].x, a.z - ground.pines[j].z));
      }
    });
    expect(closest).toBeGreaterThan(1.9);
  });

  it('o bosque mais fechado fica atrás da praia; o resto se espalha pelo vale e pelas colinas', () => {
    const coastal = ground.pines.filter((p) => p.y - SEA_LEVEL < 11 && p.z > 0).length;
    expect(coastal / ground.pines.length).toBeGreaterThan(0.3);
    expect(ground.pines.some((p) => p.y - SEA_LEVEL > 20)).toBe(true); // tem pinheiro nas colinas
  });

  it('a Nagi esbarra no tronco em vez de atravessar', () => {
    // Uma árvore em chão quase plano, com espaço livre ao sul para a corrida
    const { terrain } = ground;
    const tree = ground.pines.find(
      (p) =>
        terrain.slopeAt(p.x, p.z) < 8 &&
        terrain.slopeAt(p.x, p.z + 3) < 10 &&
        ground.pines.every((o) => o === p || Math.hypot(o.x - p.x, o.z - (p.z + 2)) > 3),
    )!;
    expect(tree).toBeDefined();
    sim.placeAt(tree.x, tree.z + 3.5, terrain.heightAt(tree.x, tree.z + 3.5));
    sim.move(0, 1); // para o norte, direto no tronco
    sim.input.sprint = true;
    let nearest = Infinity;
    sim.onStep = () => {
      nearest = Math.min(nearest, Math.hypot(sim.feet.x - tree.x, sim.feet.z - tree.z));
    };
    sim.step(1.2);
    sim.onStep = null;
    expect(nearest).toBeGreaterThan(0.45); // raio da Nagi (0,35) + tronco
    expect(nearest).toBeLessThan(1.2); // chegou até ele
  });
});

import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import {
  BAMBOO_GROVES,
  TREE_SPECIES,
  TREE_SPECIES_IDS,
  TREE_VARIANTS,
  bambooAt,
  MINASOKO_TREES,
  scatterTrees,
  type TreeSpeciesId,
  type TreeSpot,
} from '../src/world/forest';
import { villageTrailAt } from '../src/world/village-paths';
import { HILL, SEA_LEVEL, lakeDistance } from '../src/world/terrain-shape';
import { SITES, distanceToSite } from '../src/world/village-layout';
import { buildWorldGround, worldClearings, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { PlayerSim } from './support/player-sim';

/** Lê só o bloco JSON de um .glb (sem carregar malha nem textura). */
function readGlbJson(path: string): any {
  const buf = readFileSync(path);
  expect(buf.toString('latin1', 0, 4)).toBe('glTF');
  return JSON.parse(buf.toString('utf8', 20, 20 + buf.readUInt32LE(12)));
}

// Modelos das árvores: confere cada espécie cujo .glb já foi gerado (tools/blender/build-tree-<espécie>.py)
describe.each(TREE_SPECIES_IDS)('tree-%s.glb', (species) => {
  const path = new URL(`../public/assets/models/tree-${species}.glb`, import.meta.url).pathname;
  const spec = TREE_SPECIES[species];
  const gltf = existsSync(path) ? readGlbJson(path) : null;
  const variants = TREE_VARIANTS.map((v) => `${species}_${v}`);

  it.skipIf(!gltf)('tem as três variações, cada uma dentro do orçamento de triângulos', () => {
    for (const name of variants) {
      const mesh = gltf.meshes.find((m: any) => m.name === name);
      expect(mesh, name).toBeDefined();
      const triangles = mesh.primitives.reduce((n: number, p: any) => n + gltf.accessors[p.indices].count / 3, 0);
      expect(triangles, name).toBeLessThanOrEqual(spec.budget);
      expect(triangles, name).toBeGreaterThan(80);
    }
    expect(gltf.meshes).toHaveLength(variants.length);
    expect(readFileSync(path).length).toBeLessThan(300 * 1024);
  });

  it.skipIf(!gltf)('usa um material só, com a textura dentro do arquivo e a folhagem recortada pelo alfa', () => {
    expect(gltf.materials).toHaveLength(1);
    expect(gltf.materials[0].name).toBe(`tree-${species}`);
    expect(gltf.materials[0].alphaMode).toBe('MASK');
    expect(gltf.materials[0].doubleSided).toBe(true);
    expect(gltf.images).toHaveLength(1);
  });

  it.skipIf(!gltf)('tem a base na origem, um pouco enterrada, e a altura da espécie', () => {
    for (const name of variants) {
      const mesh = gltf.meshes.find((m: any) => m.name === name);
      let lo = Infinity;
      let hi = -Infinity;
      let reach = 0;
      for (const p of mesh.primitives) {
        const { min, max } = gltf.accessors[p.attributes.POSITION];
        lo = Math.min(lo, min[1]);
        hi = Math.max(hi, max[1]);
        reach = Math.max(reach, Math.abs(min[0]), Math.abs(max[0]), Math.abs(min[2]), Math.abs(max[2]));
      }
      expect(lo, name).toBeLessThanOrEqual(-0.03);
      expect(lo, name).toBeGreaterThanOrEqual(-0.3);
      expect(hi, name).toBeGreaterThanOrEqual(spec.height[0]);
      expect(hi, name).toBeLessThanOrEqual(spec.height[1]);
      expect(reach, name).toBeLessThan(6.5); // copa de até 6,5 m de raio
    }
  });
});

describe('mata do recorte de mundo', () => {
  let sim: PlayerSim;
  let ground: WorldGround;
  const of = (species: TreeSpeciesId): TreeSpot[] => ground.trees.filter((t) => t.species === species);
  const up = (t: TreeSpot): number => t.y - SEA_LEVEL;
  const nearestSite = (t: TreeSpot): number => Math.min(...SITES.map((s) => distanceToSite(s, t.x, t.z)));
  const onShrineHill = (t: TreeSpot): boolean => Math.hypot(t.x - HILL.x, t.z - HILL.z) < HILL.radius;

  beforeAll(async () => {
    sim = await PlayerSim.create({
      level: (physics) => {
        ground = buildWorldGround(physics);
        return { spawn: ground.spawn, sync: () => {} };
      },
    });
  });

  it('é sempre a mesma e tem um número razoável de árvores de cada espécie', () => {
    const again = scatterTrees(ground.terrain, {
      seaLevel: SEA_LEVEL,
      waterDepth: (x, y, z) => worldWaterDepth(ground.terrain, x, y, z),
      clearings: worldClearings(ground.spawn),
      trailAt: villageTrailAt,
      ...MINASOKO_TREES,
    });
    expect(again).toEqual(ground.trees);
    const range: Record<TreeSpeciesId, [number, number]> = { pine: [40, 160], cedar: [160, 400], maple: [15, 90], bamboo: [150, 330] };
    for (const species of TREE_SPECIES_IDS) {
      const mine = of(species);
      expect(mine.length, species).toBeGreaterThanOrEqual(range[species][0]);
      expect(mine.length, species).toBeLessThanOrEqual(range[species][1]);
      for (let v = 0; v < TREE_VARIANTS.length; v++) expect(mine.filter((t) => t.variant === v).length, `${species} ${v}`).toBeGreaterThan(2);
    }
  });

  it('nenhuma árvore nasce na água, na areia, em ladeira forte, numa trilha ou em cima do spawn', () => {
    const { terrain, spawn } = ground;
    for (const t of ground.trees) {
      expect(t.y).toBeCloseTo(terrain.heightAt(t.x, t.z), 5);
      expect(up(t)).toBeGreaterThan(1.7);
      expect(worldWaterDepth(terrain, t.x, t.y, t.z)).toBeLessThanOrEqual(0);
      expect(terrain.slopeAt(t.x, t.z)).toBeLessThanOrEqual(t.species === 'cedar' ? 36 : 27);
      expect(villageTrailAt(t.x, t.z)).toBeLessThanOrEqual(0.25);
      expect(Math.hypot(t.x - spawn.x, t.z - spawn.z)).toBeGreaterThanOrEqual(7);
    }
  });

  it('nenhuma árvore nasce no terreno de uma construção', () => {
    for (const t of ground.trees) expect(nearestSite(t), t.species).toBeGreaterThan(2);
  });

  it('as árvores não nascem coladas umas nas outras, e entre duas touceiras de bambu a Nagi passa', () => {
    let closest = Infinity;
    let tightest = Infinity;
    ground.trees.forEach((a, i) => {
      for (let j = i + 1; j < ground.trees.length; j++) {
        const b = ground.trees[j];
        const d = Math.hypot(a.x - b.x, a.z - b.z);
        closest = Math.min(closest, d);
        // vão livre entre os dois colisores
        tightest = Math.min(tightest, d - TREE_SPECIES[a.species].trunk.radius * a.scale - TREE_SPECIES[b.species].trunk.radius * b.scale);
      }
    });
    expect(closest).toBeGreaterThan(1.75);
    expect(tightest).toBeGreaterThan(0.7); // diâmetro da cápsula da Nagi
  });

  it('pinheiro é de litoral: o bosque mais fechado fica atrás da praia', () => {
    const pines = of('pine');
    const coastal = pines.filter((t) => up(t) < 11 && t.z > 0).length;
    expect(coastal / pines.length).toBeGreaterThan(0.4);
  });

  it('cedro é das colinas e do morro do santuário', () => {
    const cedars = of('cedar');
    for (const t of cedars) expect(up(t) > 11 || onShrineHill(t), `cedro em ${t.x.toFixed(0)}, ${t.z.toFixed(0)}`).toBe(true);
    expect(cedars.filter((t) => up(t) > 15).length).toBeGreaterThan(30); // sobe as colinas
    expect(cedars.filter(onShrineHill).length).toBeGreaterThan(8); // e cerca o santuário
    // a mata das colinas é de cedro, não de pinheiro
    expect(of('pine').filter((t) => up(t) > 15).length).toBeLessThan(cedars.length / 8);
  });

  it('bambu só nasce dentro dos bambuzais, e todos eles são fechados', () => {
    const bamboos = of('bamboo');
    for (const t of bamboos) expect(bambooAt(t.x, t.z)).toBeGreaterThan(0);
    for (const grove of BAMBOO_GROVES) {
      const inside = bamboos.filter((t) => Math.hypot(t.x - grove.x, t.z - grove.z) < grove.radius * 1.4).length;
      expect(inside, grove.name).toBeGreaterThan(25);
      // fechado: pelo menos uma touceira a cada 18 m² do círculo do bambuzal (a trilha abre um corredor)
      expect(inside / (Math.PI * grove.radius ** 2), grove.name).toBeGreaterThan(1 / 18);
    }
    // e nenhuma outra árvore se mete no meio
    for (const t of ground.trees) if (t.species !== 'bamboo') expect(bambooAt(t.x, t.z), t.species).toBe(0);
  });

  it('bordo é enfeite: quase todos junto de uma construção ou na beira do lago', () => {
    const maples = of('maple');
    const placed = maples.filter((t) => nearestSite(t) < 13 || lakeDistance(t.x, t.z) < 1.62).length;
    expect(placed / maples.length).toBeGreaterThan(0.7);
    expect(maples.filter((t) => nearestSite(t) < 13).length).toBeGreaterThan(8);
  });

  it('a Nagi esbarra no tronco em vez de atravessar', () => {
    const { terrain } = ground;
    for (const species of TREE_SPECIES_IDS) {
      // Uma árvore em chão quase plano, com espaço livre ao sul para a corrida
      const tree = of(species).find(
        (t) =>
          terrain.slopeAt(t.x, t.z) < 8 &&
          terrain.slopeAt(t.x, t.z + 3) < 10 &&
          ground.trees.every((o) => o === t || Math.hypot(o.x - t.x, o.z - (t.z + 2)) > 2.6),
      )!;
      expect(tree, species).toBeDefined();
      sim.placeAt(tree.x, tree.z + 3.5, terrain.heightAt(tree.x, tree.z + 3.5));
      sim.move(0, 1); // para o norte, direto no tronco
      sim.input.sprint = true;
      let nearest = Infinity;
      sim.onStep = () => {
        nearest = Math.min(nearest, Math.hypot(sim.feet.x - tree.x, sim.feet.z - tree.z));
      };
      sim.step(1.2);
      sim.onStep = null;
      sim.input.sprint = false;
      const trunk = TREE_SPECIES[species].trunk.radius * tree.scale;
      expect(nearest, species).toBeGreaterThan(0.3 + trunk); // raio da Nagi (0,35) + tronco, com folga
      expect(nearest, species).toBeLessThan(1.2 + trunk); // chegou até ele
    }
  });

  it('a Nagi atravessa um bambuzal desviando das touceiras', () => {
    const { terrain } = ground;
    const grove = BAMBOO_GROVES[1];
    const startX = grove.x - grove.radius * 1.35;
    const goalX = grove.x + grove.radius * 1.35;
    sim.placeAt(startX, grove.z, terrain.heightAt(startX, grove.z));
    // Corre para o leste; quando empaca numa touceira, dá um passo de lado e tenta de novo
    let side = 1;
    let crossed = 0;
    for (let t = 0; t < 60 && sim.feet.x < goalX; t += 0.4) {
      const before = sim.feet.x;
      sim.move(1, 0);
      sim.step(0.4);
      if (sim.feet.x - before < 0.4) {
        sim.move(0.3, side);
        sim.step(0.5);
        if (Math.abs(sim.feet.z - grove.z) > grove.radius * 0.5) side = -side;
      }
      if (bambooAt(sim.feet.x, sim.feet.z) > 0.3) crossed++;
    }
    sim.move(0, 0);
    expect(sim.feet.x).toBeGreaterThanOrEqual(goalX);
    expect(crossed).toBeGreaterThan(5); // passou pelo miolo, não deu a volta por fora
  });
});

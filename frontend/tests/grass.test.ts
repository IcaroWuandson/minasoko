import { beforeAll, describe, expect, it } from 'vitest';
import type * as THREE from 'three';
import { GRASS_BLOCK, GRASS_PIECES, GRASS_PIECE_IDS, meadowAt, scatterGrass, type GrassSpot } from '../src/world/grass';
import { MINASOKO } from '../src/world/maps/minasoko';
import { yardOf } from '../src/world/site-leveling';
import { createTerrainMesh, type TerrainTextures } from '../src/world/terrain-mesh';
import { SITES, distanceToSite } from '../src/world/village-layout';
import { villageTrailAt } from '../src/world/village-paths';
import { buildWorldGround, waterDepth, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { bounds, glbExists, modelPath, nodeNames, readGlb, triangleCount } from './support/glb';
import { PlayerSim } from './support/player-sim';

// Modelo da grama (tools/blender/build-grass.py)
describe('grass.glb', () => {
  const path = modelPath('grass');
  const glb = glbExists(path) ? readGlb(path) : null;

  it.skipIf(!glb)('tem as cinco peças, cada uma com poucos triângulos', () => {
    expect(nodeNames(glb!).sort()).toEqual([...GRASS_PIECE_IDS].sort());
    for (const piece of GRASS_PIECE_IDS) {
      expect(triangleCount(glb!, piece), piece).toBeLessThanOrEqual(GRASS_PIECES[piece].budget);
      expect(triangleCount(glb!, piece), piece).toBeGreaterThanOrEqual(4);
    }
    expect(glb!.bytes).toBeLessThan(40 * 1024);
  });

  it.skipIf(!glb)('usa um material só, recortado pelo alfa e visível dos dois lados', () => {
    expect(glb!.json.materials).toHaveLength(1);
    expect(glb!.json.materials[0].name).toBe('grass');
    expect(glb!.json.materials[0].alphaMode).toBe('MASK');
    expect(glb!.json.materials[0].doubleSided).toBe(true);
    expect(glb!.json.images).toHaveLength(1);
  });

  it.skipIf(!glb)('os tufos são baixos e o capim chega perto da cintura da Nagi; todos nascem na origem', () => {
    for (const piece of GRASS_PIECE_IDS) {
      const { min, max } = bounds(glb!, piece);
      expect(min[1], piece).toBeLessThan(0);
      expect(min[1], piece).toBeGreaterThan(-0.1);
      const [lo, hi] = GRASS_PIECES[piece].tall ? [0.7, 1.3] : [0.2, 0.5];
      expect(max[1], piece).toBeGreaterThanOrEqual(lo);
      expect(max[1], piece).toBeLessThanOrEqual(hi);
      expect(Math.max(-min[0], max[0], -min[2], max[2]), piece).toBeLessThan(0.7);
    }
  });
});

describe('grama do recorte de mundo', () => {
  let ground: WorldGround;
  let grass: GrassSpot[];
  let splat: THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
  const scatter = (): GrassSpot[] =>
    scatterGrass(ground.terrain, {
      grassWeight: (vertex) => splat.getX(vertex),
      waterDepth: (x, y, z) => waterDepth(MINASOKO.waters, ground.waterMasks, ground.terrain, x, y, z),
      sites: SITES,
      trailAt: villageTrailAt,
    });

  beforeAll(async () => {
    await PlayerSim.create({
      level: (physics) => {
        ground = buildWorldGround(physics);
        return { spawn: ground.spawn, sync: () => {} };
      },
    });
    // A grama lê os pesos da malha do chão, como no jogo (as texturas não entram na conta)
    const mesh = createTerrainMesh(ground.terrain, {} as TerrainTextures, {
      seaLevel: MINASOKO.seaLevel,
      lakes: MINASOKO.waters.flatMap((w, i) => (w.muddy ? [{ mask: ground.waterMasks[i], level: w.level }] : [])),
      yardAt: (x, z) => yardOf(SITES, x, z),
      trailAt: villageTrailAt,
    });
    splat = mesh.geometry.getAttribute('splat');
    grass = scatter();
  });

  it('é sempre a mesma e cabe no orçamento do mapa', () => {
    expect(scatter()).toEqual(grass);
    expect(grass.length).toBeGreaterThan(25_000);
    expect(grass.length).toBeLessThan(90_000);
    // Nenhum bloco concentra tufos demais (cada bloco é desenhado por inteiro)
    const blocks = new Map<string, number>();
    for (const s of grass) {
      const key = `${Math.floor(s.x / GRASS_BLOCK)},${Math.floor(s.z / GRASS_BLOCK)}`;
      blocks.set(key, (blocks.get(key) ?? 0) + 1);
    }
    expect(Math.max(...blocks.values())).toBeLessThan(3200);
  });

  it('não nasce em caminho, terreno de construção, água, areia nem ladeira forte', () => {
    const { terrain } = ground;
    for (const s of grass) {
      expect(s.y).toBeCloseTo(terrain.heightAt(s.x, s.z), 5);
      expect(villageTrailAt(s.x, s.z)).toBeLessThanOrEqual(0.1);
      expect(Math.min(...SITES.map((site) => distanceToSite(site, s.x, s.z)))).toBeGreaterThanOrEqual(0.7);
      expect(worldWaterDepth(terrain, s.x, s.y, s.z)).toBeLessThanOrEqual(0);
      expect(s.y - MINASOKO.seaLevel).toBeGreaterThan(0.9);
      expect(terrain.slopeAt(s.x, s.z)).toBeLessThanOrEqual(36);
    }
  });

  it('o capim alto nasce em manchas nos campos, longe das casas, e é minoria', () => {
    const tall = grass.filter((s) => GRASS_PIECES[s.piece].tall);
    expect(tall.length).toBeGreaterThan(800);
    expect(tall.length / grass.length).toBeLessThan(0.2);
    for (const s of tall) {
      expect(meadowAt(s.x, s.z)).toBeGreaterThan(0);
      expect(Math.min(...SITES.map((site) => distanceToSite(site, s.x, s.z)))).toBeGreaterThan(5);
    }
    for (const piece of GRASS_PIECE_IDS) expect(grass.filter((s) => s.piece === piece).length, piece).toBeGreaterThan(300);
  });

  it('a ordem de corte é espalhada: com metade da densidade o campo rareia por igual', () => {
    const kept = grass.filter((s) => s.rank < 0.5).length;
    expect(kept / grass.length).toBeGreaterThan(0.46);
    expect(kept / grass.length).toBeLessThan(0.54);
  });
});

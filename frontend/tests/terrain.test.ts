import * as THREE from 'three';
import { beforeAll, describe, expect, it } from 'vitest';
import { RAPIER } from '../src/core/physics';
import { playerConfig } from '../src/data/config';
import { DeepWaterGuard } from '../src/player/deep-water-guard';
import { RetroWater } from '../src/render/retro-water';
import { HILL, LAKE, SEA_LEVEL, WORLD_SIZE, lakeDistance, siteHeight } from '../src/world/terrain-shape';
import { FORT, SITES, VILLAGE_CENTER, distanceToSite, fromSite } from '../src/world/village-layout';
import { buildWorldGround, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { PlayerSim } from './support/player-sim';

/**
 * Recorte de mundo (world/world-level.ts) com a física real: colinas em volta do vale, lago a
 * noroeste, vila no centro, morro do santuário a leste, praia e mar ao sul.
 * Câmera da simulação em yaw 0: move(0, 1) anda para o norte (-Z).
 */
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

function place(x: number, z: number): void {
  sim.placeAt(x, z, ground.terrain.heightAt(x, z));
}

function count(mask: Uint8Array): number {
  return mask.reduce((n, v) => n + v, 0);
}

function touchesBorder(mask: Uint8Array): boolean {
  const { side, cells } = ground.terrain;
  return mask.some((v, i) => v === 1 && (i % side === 0 || i % side === cells || i < side || i >= side * cells));
}

describe('terreno', () => {
  it('a colisão bate com a grade, inclusive no meio das células', () => {
    let worst = 0;
    for (let i = 0; i < 400; i++) {
      const x = -120 + ((i * 37.31) % 240);
      const z = -120 + ((i * 91.77) % 240);
      if (ground.trees.some((t) => Math.hypot(t.x - x, t.z - z) < 1)) continue; // o raio pararia no tronco
      if (ground.rocks.some((r) => Math.hypot(r.x - x, r.z - z) < 4)) continue; // ou numa pedra
      const hit = sim.physics.world.castRay(new RAPIER.Ray({ x, y: 200, z }, { x: 0, y: -1, z: 0 }), 400, true, undefined, undefined, sim.player.collider);
      worst = Math.max(worst, Math.abs(200 - hit!.timeOfImpact - ground.terrain.heightAt(x, z)));
    }
    expect(worst).toBeLessThan(0.01);
  });

  it('a Nagi nasce em chão seco e quase plano', () => {
    const { spawn, terrain } = ground;
    expect(worldWaterDepth(terrain, spawn.x, spawn.y, spawn.z)).toBeLessThanOrEqual(0);
    expect(terrain.slopeAt(spawn.x, spawn.z)).toBeLessThan(12);
    expect(sim.player.grounded).toBe(true);
  });

  it('correndo, os pés acompanham o relevo', () => {
    place(ground.spawn.x, ground.spawn.z);
    const startZ = sim.feet.z;
    sim.move(0, 1);
    sim.input.sprint = true;
    let worstGap = 0;
    sim.onStep = () => {
      const f = sim.feet;
      if (sim.player.grounded) worstGap = Math.max(worstGap, Math.abs(f.y - ground.terrain.heightAt(f.x, f.z)));
    };
    sim.step(4);
    sim.onStep = null;
    expect(startZ - sim.feet.z).toBeGreaterThan(15);
    expect(worstGap).toBeLessThan(0.12);
  });

  it('não há montanha alta: colinas de 8 a 12 m só na borda do vale e um morro baixo para o santuário', () => {
    const { terrain } = ground;
    const valley = terrain.heightAt(0, -40);
    // O alto das colinas, medido antes do barranco da borda
    let rim = 0;
    for (let a = Math.PI; a <= Math.PI * 2; a += 0.05) {
      let best = 0;
      for (let r = 60; r <= 116; r += 2) best = Math.max(best, terrain.heightAt(Math.cos(a) * r, Math.sin(a) * r));
      rim = Math.max(rim, best - valley);
    }
    expect(rim).toBeGreaterThan(7);
    expect(rim).toBeLessThan(16);
    let highest = 0;
    for (const h of terrain.heights) highest = Math.max(highest, h);
    expect(highest).toBeLessThan(50); // antes a serra passava de 80 m
    // O morro do santuário, visto da praça da vila
    const hill = terrain.heightAt(HILL.x, HILL.z) - terrain.heightAt(VILLAGE_CENTER.x, VILLAGE_CENTER.z);
    expect(hill).toBeGreaterThan(4);
    expect(hill).toBeLessThan(12);
  });

  it('o fundo do vale é quase plano: ladeira só no morro do santuário, na colina do forte e nas bordas', () => {
    const { terrain } = ground;
    const slopes: number[] = [];
    for (let z = -86; z <= 40; z += 2) {
      for (let x = -84; x <= 84; x += 2) {
        if (Math.hypot(x - HILL.x, z - HILL.z) < HILL.radius * 1.05) continue;
        if (Math.hypot(x - FORT.x, z - FORT.z) < 38) continue;
        if (lakeDistance(x, z) < 1.25) continue; // a bacia do lago
        if (terrain.heightAt(x, z) < 2.5) continue; // a praia
        slopes.push(terrain.slopeAt(x, z));
      }
    }
    slopes.sort((a, b) => a - b);
    expect(slopes.length).toBeGreaterThan(2500);
    expect(slopes[slopes.length >> 1]).toBeLessThan(4);
    expect(slopes[Math.floor(slopes.length * 0.9)]).toBeLessThan(14);
    expect(slopes[slopes.length - 1]).toBeLessThan(36); // nada que a Nagi não suba andando
  });

  it('os terrenos das construções não se sobrepõem', () => {
    for (const a of SITES) {
      for (const b of SITES) {
        if (a === b) continue;
        for (const [sx, sz] of [[0, 0], [1, 1], [-1, 1], [1, -1], [-1, -1]]) {
          const p = fromSite(a, sx * a.halfX, sz * a.halfZ);
          expect(distanceToSite(b, p.x, p.z), `${a.name} x ${b.name}`).toBeGreaterThan(0.5);
        }
      }
    }
  });

  it('o chão de cada construção é plano, seco e fica acima da maré', () => {
    const { terrain } = ground;
    for (const site of SITES) {
      const y = siteHeight(site);
      expect(y, site.name).toBeGreaterThan(SEA_LEVEL + 1.5);
      // Num aterro da margem o chão de fora cai logo para a água: mede mais para dentro
      const inX = Math.max(0, site.halfX - (site.shore ? 2.2 : 1));
      const inZ = Math.max(0, site.halfZ - (site.shore ? 2.2 : 1));
      for (const [lx, lz] of [[0, 0], [inX, inZ], [-inX, inZ], [inX, -inZ], [-inX, -inZ]]) {
        const p = fromSite(site, lx, lz);
        // Os aterros da margem são menores que duas células da grade: a borda arredonda um pouco
        expect(Math.abs(terrain.heightAt(p.x, p.z) - y), site.name).toBeLessThan(site.shore ? 0.15 : 0.05);
        // Só os aterros da margem (moinho, quiosque) encostam no lago, e ficam acima da água
        if (site.shore) expect(y, `${site.name} acima do lago`).toBeGreaterThan(LAKE.level + 0.3);
        else expect(lakeDistance(p.x, p.z), `${site.name} longe da margem do lago`).toBeGreaterThan(1.5);
        expect(worldWaterDepth(terrain, p.x, y, p.z), site.name).toBeLessThanOrEqual(0);
      }
    }
  });

  it('da vila dá para subir andando até o santuário', () => {
    const shrine = SITES.find((s) => s.name === 'santuário')!;
    place(ground.spawn.x, ground.spawn.z);
    sim.onStep = () => {
      // Anda sempre na direção do santuário
      const f = sim.feet;
      const d = Math.hypot(shrine.x - f.x, shrine.z - f.z);
      sim.move((shrine.x - f.x) / d, -(shrine.z - f.z) / d);
    };
    sim.input.sprint = true;
    sim.step(30);
    sim.onStep = null;
    const f = sim.feet;
    expect(Math.hypot(shrine.x - f.x, shrine.z - f.z)).toBeLessThan(6);
    expect(f.y).toBeCloseTo(siteHeight(shrine), 0);
  });

  it('os barrancos das bordas seguram a Nagi dentro do mapa', () => {
    const half = WORLD_SIZE / 2;
    for (const [x, z, mx, my] of [
      [-80, 30, -1, 0], // oeste
      [80, 30, 1, 0], // leste
      [0, -70, 0, 1], // norte
    ]) {
      place(x, z);
      sim.move(mx, my);
      sim.input.sprint = true;
      sim.step(25);
      const f = sim.feet;
      expect(Math.max(Math.abs(f.x), Math.abs(f.z))).toBeLessThan(half - 4);
    }
  });
});

describe('água', () => {
  it('o lago é uma bacia fechada acima do mar; o mar chega até a borda sul', () => {
    const area = count(ground.waterMasks[0]) * ground.terrain.step ** 2;
    expect(area).toBeGreaterThan(1200);
    expect(area).toBeLessThan(4500);
    expect(touchesBorder(ground.waterMasks[0])).toBe(false);
    expect(LAKE.level).toBeGreaterThan(SEA_LEVEL + 3);
    expect(touchesBorder(ground.waterMasks[1])).toBe(true);
    expect(ground.waterMasks[0].some((v, i) => v === 1 && ground.waterMasks[1][i] === 1)).toBe(false);
  });

  it('a praia desce devagar até o mar', () => {
    const { terrain } = ground;
    // Segue para o sul a partir do spawn até molhar os pés e mede a inclinação ali
    let z = ground.spawn.z;
    while (terrain.heightAt(ground.spawn.x, z) > SEA_LEVEL && z < WORLD_SIZE / 2) z += 0.5;
    expect(z).toBeLessThan(WORLD_SIZE / 2 - 20);
    expect(terrain.slopeAt(ground.spawn.x, z)).toBeLessThan(12);
  });

  it('entrando no mar, a Nagi anda no raso e volta para a margem quando fica fundo', () => {
    const { terrain } = ground;
    place(ground.spawn.x, 50);
    const guard = new DeepWaterGuard(
      { spawn: ground.spawn, waterDepthAt: (x, y, z) => worldWaterDepth(terrain, x, y, z) },
      sim.player,
    );
    let deepest = 0;
    let rescues = 0;
    let rescuedTo: THREE.Vector3 | null = null;
    sim.move(0, -1);
    sim.onStep = () => {
      const before = sim.feet;
      deepest = Math.max(deepest, worldWaterDepth(terrain, before.x, before.y, before.z));
      if (guard.fixedUpdate()) {
        rescues++;
        rescuedTo ??= sim.feet;
      }
    };
    sim.step(12);
    sim.onStep = null;
    expect(deepest).toBeGreaterThan(0.6); // chegou a andar dentro d'água
    expect(deepest).toBeLessThan(playerConfig.wadeDepth + 0.25);
    expect(rescues).toBeGreaterThan(0);
    const spot = rescuedTo!;
    expect(worldWaterDepth(terrain, spot.x, spot.y, spot.z)).toBeLessThan(0.3);
  });

  it('a onda calculada no jogo fica dentro da altura configurada e some na borda do mapa', () => {
    const sea = new RetroWater(ground.terrain, {
      level: SEA_LEVEL,
      mask: ground.waterMasks[1],
      shallow: '#000',
      deep: '#000',
      sky: '#000',
      waveHeight: 0.14,
      horizon: 900,
    });
    let min = Infinity;
    let max = -Infinity;
    for (let i = 0; i < 500; i++) {
      const h = sea.heightAt(-100 + ((i * 13.7) % 200), 70 + ((i * 3.1) % 30), i * 0.37);
      min = Math.min(min, h);
      max = Math.max(max, h);
    }
    expect(max).toBeLessThanOrEqual(SEA_LEVEL + 0.14);
    expect(min).toBeGreaterThanOrEqual(SEA_LEVEL - 0.14);
    expect(max - min).toBeGreaterThan(0.08); // tem onda de verdade
    expect(sea.heightAt(0, WORLD_SIZE / 2, 5)).toBe(SEA_LEVEL);

    // Cada vértice da água sabe a profundidade: nível menos a altura do terreno ali
    const pos = sea.mesh.geometry.getAttribute('position');
    const depth = sea.mesh.geometry.getAttribute('aDepth');
    for (let i = 0; i < 200; i++) {
      expect(depth.getX(i)).toBeCloseTo(SEA_LEVEL - ground.terrain.heightAt(pos.getX(i), pos.getZ(i)), 3);
    }
  });
});

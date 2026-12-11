import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { GameState } from '../src/core/game-state';
import { Physics } from '../src/core/physics';
import type { BuildingModel } from '../src/world/buildings';
import { TREE_VARIANTS, type TreeModels } from '../src/world/forest';
import { playerConfig } from '../src/data/config';
import { GateWatch, gateArrival, gateSiteOf, inGateZone } from '../src/world/gates';
import { HOME_MAP, MAPS, getMap } from '../src/world/maps';
import { riverX } from '../src/world/maps/iwane';
import type { TerrainTextures } from '../src/world/terrain-mesh';
import { fromSite } from '../src/world/village-layout';
import { WorldLevel, buildWorldGround, waterDepth } from '../src/world/world-level';

/** Um pinheiro de mentira: só as três variações que a floresta procura no .glb. */
function fakePine(): TreeModels {
  const scene = new THREE.Group();
  for (const variant of TREE_VARIANTS) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 4, 1), new THREE.MeshLambertMaterial());
    mesh.name = `pine_${variant}`;
    scene.add(mesh);
  }
  return { pine: { scene } as unknown as GLTF };
}

/** Uma construção de mentira para cada modelo do mapa: um cubo com colisão, em todas as peças. */
function fakeBuildings(models: Map<string, Set<string>>): BuildingModel[] {
  const cube = new THREE.BoxGeometry(2, 2, 2);
  const hull = Float32Array.from(cube.getAttribute('position').array);
  return [...models].map(([name, pieces]) => ({
    name,
    pieces: new Map(
      [...pieces].map((piece) => [
        piece,
        { name: piece, visual: new THREE.Mesh(cube, new THREE.MeshLambertMaterial()), collision: { hulls: [hull], loose: null }, box: new THREE.Box3() },
      ]),
    ),
  }));
}

function fakeTextures(): TerrainTextures {
  return { grass: new THREE.Texture(), dirt: new THREE.Texture(), rock: new THREE.Texture(), sand: new THREE.Texture() };
}

describe('portões', () => {
  it('só dispara ao entrar na zona, e quem chega por um portão não volta sem sair dela', () => {
    const def = MAPS.iwane;
    const gate = def.gates[0];
    const site = gateSiteOf(def, gate);
    const behind = { x: site.x - Math.sin(site.yaw) * 3, z: site.z - Math.cos(site.yaw) * 3 };
    const arrival = gateArrival(site);

    // Andando de dentro do mapa até atrás do torii: dispara uma vez
    const walking = new GateWatch(def);
    expect(walking.update(arrival.x, arrival.z)).toBeNull();
    expect(walking.update(behind.x, behind.z)).toBe(gate);
    expect(walking.update(behind.x, behind.z)).toBeNull();

    // Aparecendo já dentro da zona: nada, até sair e voltar
    const landed = new GateWatch(def);
    expect(landed.update(behind.x, behind.z)).toBeNull();
    expect(landed.update(arrival.x, arrival.z)).toBeNull();
    expect(landed.update(behind.x, behind.z)).toBe(gate);
  });

  it('a viagem só começa jogando e só termina de volta no jogo', () => {
    const game = new GameState();
    expect(game.set('travel')).toBe(false); // do título não se viaja
    game.set('playing');
    expect(game.set('travel')).toBe(true);
    expect(game.playing).toBe(false);
    expect(game.set('paused')).toBe(false); // nem pausa no meio da viagem
    expect(game.set('title')).toBe(false);
    expect(game.set('playing')).toBe(true);
  });

  it('as três províncias ficam em linha: Minasoko, Iwane, Homura', () => {
    expect(MAPS.minasoko.gates.map((g) => g.to.map)).toEqual(['iwane']);
    expect(MAPS.iwane.gates.map((g) => g.to.map).sort()).toEqual(['homura', 'minasoko']);
    expect(MAPS.homura.gates.map((g) => g.to.map)).toEqual(['iwane']);
  });

  it('em Iwane, o leito seco do rio liga os dois portões a pé', async () => {
    const def = MAPS.iwane;
    const physics = await Physics.create();
    const ground = buildWorldGround(physics, def);
    for (let z = 100; z >= -100; z -= 2) {
      const x = riverX(z);
      const y = ground.terrain.heightAt(x, z);
      expect(ground.terrain.slopeAt(x, z), `z=${z}`).toBeLessThan(25);
      expect(waterDepth(def.waters, ground.waterMasks, ground.terrain, x, y, z), `z=${z}`).toBeLessThan(playerConfig.wadeDepth);
    }
  });
});

describe('mapas', () => {
  it('o mapa inicial existe, e um id desconhecido cai nele', () => {
    expect(MAPS[HOME_MAP]).toBeDefined();
    expect(getMap('não existe').id).toBe(HOME_MAP);
    expect(getMap(null).id).toBe(HOME_MAP);
    for (const [id, def] of Object.entries(MAPS)) expect(def.id).toBe(id);
  });

  for (const def of Object.values(MAPS)) {
    describe(def.name, () => {
      it('a Nagi nasce em chão seco e nenhuma construção fica debaixo d\'água', async () => {
        const physics = await Physics.create();
        const ground = buildWorldGround(physics, def);
        const depth = (x: number, y: number, z: number): number => waterDepth(def.waters, ground.waterMasks, ground.terrain, x, y, z);
        expect(depth(ground.spawn.x, ground.spawn.y, ground.spawn.z)).toBeLessThanOrEqual(0);
        expect(ground.terrain.slopeAt(ground.spawn.x, ground.spawn.z)).toBeLessThan(20);
        for (const site of def.sites) {
          const y = def.siteHeight(site);
          for (const [sx, sz] of [[0, 0], [1, 1], [-1, 1], [1, -1], [-1, -1]]) {
            const p = fromSite(site, sx * site.halfX, sz * site.halfZ);
            expect(ground.terrain.contains(p.x, p.z), site.name).toBe(true);
            expect(depth(p.x, y, p.z), site.name).toBeLessThanOrEqual(0);
          }
        }
      });

      it('os portões levam a um portão que traz de volta, e dá para chegar e sair a pé', async () => {
        const physics = await Physics.create();
        const ground = buildWorldGround(physics, def);
        const depth = (x: number, z: number): number =>
          waterDepth(def.waters, ground.waterMasks, ground.terrain, x, ground.terrain.heightAt(x, z), z);
        expect(def.gates.length).toBeGreaterThan(0);
        for (const gate of def.gates) {
          const target = MAPS[gate.to.map];
          expect(target, `${gate.id} leva a um mapa que existe`).toBeDefined();
          const back = target.gates.find((g) => g.id === gate.to.gate);
          expect(back, `${gate.id} chega num portão que existe`).toBeDefined();
          expect(back!.to).toEqual({ map: def.id, gate: gate.id });

          const site = gateSiteOf(def, gate);
          expect(site.pieces.some((p) => p.model === 'torii'), 'tem um torii').toBe(true);
          const arrival = gateArrival(site);
          // Quem chega fica fora da zona de travessia (senão voltaria na hora), no seco e no plano
          expect(inGateZone(site, arrival.x, arrival.z)).toBe(false);
          expect(depth(arrival.x, arrival.z)).toBeLessThanOrEqual(0);
          expect(ground.terrain.slopeAt(arrival.x, arrival.z)).toBeLessThan(10);
          // Olha para dentro do mapa: três passos à frente continua dentro e longe da zona
          const ahead = { x: arrival.x + Math.sin(arrival.facing) * 3, z: arrival.z + Math.cos(arrival.facing) * 3 };
          expect(ground.terrain.contains(ahead.x, ahead.z)).toBe(true);
          expect(inGateZone(site, ahead.x, ahead.z)).toBe(false);
          // A zona fica logo atrás do torii, em chão nivelado
          const behind = { x: site.x - Math.sin(site.yaw) * 3, z: site.z - Math.cos(site.yaw) * 3 };
          expect(inGateZone(site, behind.x, behind.z)).toBe(true);
          expect(ground.terrain.slopeAt(behind.x, behind.z)).toBeLessThan(10);
        }
      });

      it('toda água alcança algum chão', async () => {
        const physics = await Physics.create();
        const ground = buildWorldGround(physics, def);
        def.waters.forEach((water, i) => {
          expect(ground.waterMasks[i].some((v) => v === 1), water.name).toBe(true);
        });
      });

      it('descartar o mapa devolve a física e a cena ao que eram', async () => {
        const physics = await Physics.create();
        const scene = new THREE.Scene();
        const models = new Map<string, Set<string>>();
        for (const site of def.sites) {
          for (const p of site.pieces) models.set(p.model, (models.get(p.model) ?? new Set()).add(p.piece));
        }
        // Um colisor que não é do mapa (como o da Nagi) tem de sobreviver ao descarte
        physics.addFixedBox(new THREE.Vector3(1, 1, 1), new THREE.Vector3(0, 500, 0));
        const before = physics.world.colliders.len();

        const level = new WorldLevel(def, physics, scene, fakeTextures(), fakePine(), fakeBuildings(models));
        scene.add(level.root);
        // Terreno, árvores e pelo menos um sólido por peça de construção
        const pieces = def.sites.reduce((n, s) => n + s.pieces.length, 0);
        expect(physics.world.colliders.len()).toBeGreaterThan(before + pieces);
        expect(scene.fog).toBeInstanceOf(THREE.Fog);

        level.dispose();
        expect(physics.world.colliders.len()).toBe(before);
        expect(scene.children).not.toContain(level.root);

        // E outro pode entrar no lugar
        const again = new WorldLevel(def, physics, scene, fakeTextures(), fakePine(), fakeBuildings(models));
        expect(again.spawn.distanceTo(level.spawn)).toBeLessThan(1e-6);
        again.dispose();
        expect(physics.world.colliders.len()).toBe(before);
      });
    });
  }
});

import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { Physics } from '../src/core/physics';
import type { BuildingModel } from '../src/world/buildings';
import { PINE_VARIANTS } from '../src/world/forest';
import { HOME_MAP, MAPS, getMap } from '../src/world/maps';
import type { TerrainTextures } from '../src/world/terrain-mesh';
import { fromSite } from '../src/world/village-layout';
import { WorldLevel, buildWorldGround, waterDepth } from '../src/world/world-level';

/** Um pinheiro de mentira: só as três variações que a floresta procura no .glb. */
function fakePine(): GLTF {
  const scene = new THREE.Group();
  for (const name of PINE_VARIANTS) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 4, 1), new THREE.MeshLambertMaterial());
    mesh.name = name;
    scene.add(mesh);
  }
  return { scene } as unknown as GLTF;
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

import { beforeAll, describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { ANIMAL_BONES, ANIMAL_SPECIES, ANIMAL_SPECIES_IDS, type AnimalSpeciesId } from '../src/wildlife/animal-species';
import { Animals, type Animal } from '../src/wildlife/animals';
import { SITES } from '../src/world/village-layout';
import { buildWorldGround, groundObstacles, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { glbExists, modelPath, readGlb, triangleCount } from './support/glb';
import { PlayerSim } from './support/player-sim';

// Modelos dos animais: confere cada espécie cujo .glb já foi gerado (tools/blender/build-animal-<espécie>.py)
describe.each(ANIMAL_SPECIES_IDS)('animal-%s.glb', (id) => {
  const path = modelPath(`animal-${id}`);
  const spec = ANIMAL_SPECIES[id];
  const glb = glbExists(path) ? readGlb(path) : null;

  it.skipIf(!glb)('cabe no orçamento de animal: 300 a 1.200 triângulos e arquivo pequeno', () => {
    expect(triangleCount(glb!, id)).toBeLessThanOrEqual(spec.budget);
    expect(triangleCount(glb!, id)).toBeGreaterThanOrEqual(300);
    expect(glb!.bytes).toBeLessThan(120 * 1024);
  });

  it.skipIf(!glb)('usa um material só, com orelhas e placas recortadas pelo alfa, e não traz animação', () => {
    expect(glb!.json.materials).toHaveLength(1);
    expect(glb!.json.materials[0].name).toBe(`animal-${id}`);
    expect(glb!.json.materials[0].alphaMode).toBe('MASK');
    expect(glb!.json.materials[0].doubleSided).toBe(true);
    expect(glb!.json.images).toHaveLength(1);
    expect(glb!.json.animations ?? []).toHaveLength(0);
  });

  it.skipIf(!glb)('tem os catorze ossos do kit, nas posições do .json, com descanso sem rotação', () => {
    const joints: number[] = glb!.json.skins[0].joints;
    expect(joints.map((j) => glb!.json.nodes[j].name).sort()).toEqual([...ANIMAL_BONES].sort());
    for (const bone of spec.skeleton.bones) {
      const node = glb!.json.nodes.find((n: any) => n.name === bone.name);
      (node.rotation ?? [0, 0, 0, 1]).forEach((v: number, k: number) => expect(v, bone.name).toBeCloseTo(k === 3 ? 1 : 0, 5));
      (node.translation ?? [0, 0, 0]).forEach((v: number, k: number) => expect(v, bone.name).toBeCloseTo(bone.position[k], 4));
    }
  });

  it('as medidas do .json são as de um bicho de pé na origem, olhando para +z', () => {
    const { measures, bones } = spec.skeleton;
    expect(bones.map((b) => b.name)).toEqual([...ANIMAL_BONES]);
    const at = (name: string): number[] => {
      const out = [0, 0, 0];
      for (let b = bones.find((x) => x.name === name); b; b = bones.find((x) => x.name === b!.parent)) b.position.forEach((v, k) => (out[k] += v));
      return out;
    };
    // ombro e quadril à altura das patas: os cascos tocam o chão em y = 0
    expect(at('foreleg_L')[1]).toBeCloseTo(measures.foreUpper + measures.foreLower, 3);
    expect(at('hindleg_L')[1]).toBeCloseTo(measures.hindUpper + measures.hindLower, 3);
    expect(at('foreleg_L')[2]).toBeGreaterThan(at('hindleg_L')[2]);
    expect(at('head')[2]).toBeGreaterThan(at('foreleg_L')[2]);
    expect(at('tail')[2]).toBeLessThan(at('hindleg_L')[2] + 0.1);
    expect(at('foreleg_L')[0]).toBeCloseTo(-at('foreleg_R')[0], 5);
    expect(measures.length).toBeGreaterThan(measures.shoulder);
    // a passada cabe na pata
    expect(spec.strideWalk).toBeLessThan(2.2 * (measures.foreUpper + measures.foreLower));
  });
});

describe('animais do recorte de mundo', () => {
  let ground: WorldGround;
  let animals: Animals;
  let time = 0;
  const far = new THREE.Vector3(0, 500, 0);
  const of = (id: AnimalSpeciesId): Animal[] => animals.animals.filter((a) => a.species === ANIMAL_SPECIES[id]);
  const make = (): Animals =>
    new Animals(
      {},
      {
        terrain: ground.terrain,
        waterDepth: (x, y, z) => worldWaterDepth(ground.terrain, x, y, z),
        sites: SITES,
        ...groundObstacles(ground),
        seaLevel: 0,
        avoid: [{ x: ground.spawn.x, z: ground.spawn.z, radius: 30 }],
      },
    );
  /** Avança o mundo dos animais; `each` roda a cada quadro. */
  const run = (seconds: number, watcher: THREE.Vector3 | null, each?: () => void): void => {
    for (let i = 0; i < seconds * 60; i++) {
      time += 1 / 60;
      animals.update(1 / 60, time, watcher);
      each?.();
    }
  };

  beforeAll(async () => {
    await PlayerSim.create({
      level: (physics) => {
        ground = buildWorldGround(physics);
        return { spawn: ground.spawn, sync: () => {} };
      },
    });
    animals = make();
  });

  it('são sempre os mesmos, nos mesmos lugares, e há todas as espécies', () => {
    const again = make();
    expect(again.animals.map((a) => a.position.toArray())).toEqual(animals.animals.map((a) => a.position.toArray()));
    expect(of('deer').length).toBeGreaterThanOrEqual(6);
    expect(of('fox').length).toBeGreaterThanOrEqual(1);
    expect(of('tanuki').length).toBeGreaterThanOrEqual(2);
    expect(of('boar').length).toBeGreaterThanOrEqual(2);
    expect(animals.animals.length).toBeLessThan(30);
  });

  it('cada um nasce no seu canto: longe do nascimento da Nagi, cervo no campo, javali na mata, tanuki perto da vila', () => {
    const g = animals.ground;
    for (const a of animals.animals) {
      expect(g.walkable(a.position.x, a.position.z, a.species)).toBe(true);
      expect(Math.hypot(a.position.x - ground.spawn.x, a.position.z - ground.spawn.z)).toBeGreaterThan(20);
    }
    for (const a of of('deer')) expect(g.siteDistance(a.position.x, a.position.z)).toBeGreaterThan(20);
    for (const a of of('boar')) expect(g.siteDistance(a.position.x, a.position.z)).toBeGreaterThan(25);
    for (const a of of('tanuki')) expect(g.siteDistance(a.position.x, a.position.z)).toBeLessThan(40);
    const herd = of('boar')[0].herd;
    expect(g.treesNear(herd.home.x, herd.home.z, 10)).toBeGreaterThanOrEqual(3);
  });

  it('em três minutos ninguém pisa onde não pode, se teleporta nem dá estalo de pose', () => {
    const g = animals.ground;
    const last = new Map<THREE.Object3D, THREE.Quaternion>();
    const lastPos = new Map<Animal, THREE.Vector3>();
    let worstTurn = 0;
    let worstJump = 0;
    let walked = 0;
    let grazed = 0;
    run(180, far, () => {
      for (const a of animals.animals) {
        expect(g.walkable(a.position.x, a.position.z, a.species), a.state).toBe(true);
        expect(a.position.y).toBeCloseTo(ground.terrain.heightAt(a.position.x, a.position.z), 0);
        expect(a.state === 'flee' || a.state === 'alert').toBe(false);
        expect(a.speed).toBeLessThan(a.species.walk * 1.05);
        if (a.state === 'walk') walked++;
        if (a.state === 'graze' || a.state === 'idle') grazed++;
        const before = lastPos.get(a);
        if (before) worstJump = Math.max(worstJump, before.distanceTo(a.position));
        lastPos.set(a, (before ?? new THREE.Vector3()).copy(a.position));
        for (const name of ANIMAL_BONES) {
          const bone = name === 'root' ? a.rig.object : a.rig.bones[name];
          const prev = last.get(bone);
          if (prev) worstTurn = Math.max(worstTurn, (prev.angleTo(bone.quaternion) * 180) / Math.PI);
          last.set(bone, (prev ?? new THREE.Quaternion()).copy(bone.quaternion));
        }
      }
    });
    expect(worstTurn).toBeLessThan(12);
    expect(worstJump).toBeLessThan(0.05);
    // a maior parte do tempo parados, pastando ou olhando, mas todo mundo anda
    expect(walked).toBeGreaterThan(animals.animals.length * 60 * 5);
    expect(grazed).toBeGreaterThan(walked);
  });

  it.each(ANIMAL_SPECIES_IDS)('"%s" levanta a cabeça quando a Nagi aparece, foge quando ela chega perto e sossega longe dela', (id) => {
    const sp = ANIMAL_SPECIES[id];
    const herd = of(id).filter((a) => a.herd === of(id)[0].herd);
    // Ela vem pelo leste: o mais a leste do grupo é quem a vê primeiro
    const animal = herd.reduce((a, b) => (b.position.x > a.position.x ? b : a));
    const g = animals.ground;
    const nagi = animal.position.clone().add(new THREE.Vector3((sp.scare + sp.alert) / 2, 0, 0));

    // De longe: param e olham
    run(1.5, nagi);
    for (const a of herd) {
      expect(a.state, id).toBe('alert');
      expect(a.pose.alert, id).toBeGreaterThan(0.9);
      expect(a.speed, id).toBeLessThan(0.1);
    }

    // De perto: o grupo todo dispara, sem atravessar nada
    nagi.copy(animal.position).add(new THREE.Vector3(sp.scare * 0.7, 0, 0));
    const last = new Map<THREE.Object3D, THREE.Quaternion>();
    let worstTurn = 0;
    let fastest = 0;
    run(6, nagi, () => {
      for (const a of herd) {
        expect(g.walkable(a.position.x, a.position.z, a.species), id).toBe(true);
        fastest = Math.max(fastest, a.speed);
        for (const name of ANIMAL_BONES) {
          const bone = name === 'root' ? a.rig.object : a.rig.bones[name];
          const prev = last.get(bone);
          if (prev) worstTurn = Math.max(worstTurn, (prev.angleTo(bone.quaternion) * 180) / Math.PI);
          last.set(bone, (prev ?? new THREE.Quaternion()).copy(bone.quaternion));
        }
      }
    });
    expect(fastest, id).toBeGreaterThan(sp.run * 0.8);
    expect(worstTurn, id).toBeLessThan(40);
    for (const a of herd) expect(a.position.distanceTo(nagi), id).toBeGreaterThan(sp.scare);

    // Ela fica parada: eles acabam longe (ou encurralados, mas fora do alcance dela), sossegam e voltam a pastar
    for (let i = 0; i < 60 && herd.some((a) => a.state === 'flee'); i++) run(1, nagi);
    for (const a of herd) {
      expect(a.state, id).not.toBe('flee');
      expect(a.position.distanceTo(nagi), id).toBeGreaterThan(sp.scare);
    }
    run(30, far);
    for (const a of herd) {
      expect(['graze', 'idle', 'walk'], id).toContain(a.state);
      expect(a.pose.run, id).toBeLessThan(0.05);
    }
  });
});

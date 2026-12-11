import { beforeAll, describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { BIRD_BONES, BIRD_SPECIES, BIRD_SPECIES_IDS, type BirdSpeciesId } from '../src/wildlife/bird-species';
import { Birds, type Bird } from '../src/wildlife/birds';
import { SITES } from '../src/world/village-layout';
import { buildWorldGround, topAt, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { glbExists, modelPath, readGlb, triangleCount } from './support/glb';
import { PlayerSim } from './support/player-sim';

// Modelos dos pássaros: confere cada espécie cujo .glb já foi gerado (tools/blender/build-bird-<espécie>.py)
describe.each(BIRD_SPECIES_IDS)('bird-%s.glb', (id) => {
  const path = modelPath(`bird-${id}`);
  const spec = BIRD_SPECIES[id];
  const glb = glbExists(path) ? readGlb(path) : null;

  it.skipIf(!glb)('cabe no orçamento de pássaro: 100 a 300 triângulos e arquivo pequeno', () => {
    expect(triangleCount(glb!, id)).toBeLessThanOrEqual(spec.budget);
    expect(triangleCount(glb!, id)).toBeGreaterThanOrEqual(100);
    expect(glb!.bytes).toBeLessThan(80 * 1024);
  });

  it.skipIf(!glb)('usa um material só, com as penas recortadas pelo alfa, e não traz animação', () => {
    expect(glb!.json.materials).toHaveLength(1);
    expect(glb!.json.materials[0].name).toBe(`bird-${id}`);
    expect(glb!.json.materials[0].alphaMode).toBe('MASK');
    expect(glb!.json.materials[0].doubleSided).toBe(true);
    expect(glb!.json.images).toHaveLength(1);
    expect(glb!.json.animations ?? []).toHaveLength(0);
  });

  it.skipIf(!glb)('tem os onze ossos do kit, nas posições do .json, com descanso sem rotação', () => {
    const joints: number[] = glb!.json.skins[0].joints;
    expect(joints.map((j) => glb!.json.nodes[j].name).sort()).toEqual([...BIRD_BONES].sort());
    for (const bone of spec.skeleton.bones) {
      const node = glb!.json.nodes.find((n: any) => n.name === bone.name);
      expect(node.rotation ?? [0, 0, 0, 1], bone.name).toEqual([0, 0, 0, 1]);
      (node.translation ?? [0, 0, 0]).forEach((v: number, k: number) => expect(v, bone.name).toBeCloseTo(bone.position[k], 4));
    }
  });

  it('as medidas do .json são as da espécie: em pé na origem, asas abertas', () => {
    const { measures, bones } = spec.skeleton;
    expect(bones.map((b) => b.name)).toEqual([...BIRD_BONES]);
    expect(measures.span).toBeGreaterThan(measures.length * 0.9);
    expect(measures.legLength).toBeGreaterThan(0.02);
    expect(measures.legLength).toBeLessThan(measures.height);
    // o quadril fica à altura da perna: os pés tocam o chão em y = 0
    const body = bones.find((b) => b.name === 'body')!.position;
    const hip = bones.find((b) => b.name === 'leg_L')!.position;
    expect(body[1] + hip[1]).toBeCloseTo(measures.legLength, 3);
  });
});

describe('pássaros do recorte de mundo', () => {
  let sim: PlayerSim;
  let ground: WorldGround;
  let birds: Birds;
  let time = 0;
  const far = new THREE.Vector3(0, 500, 0);
  const of = (id: BirdSpeciesId): Bird[] => birds.birds.filter((b) => b.species === BIRD_SPECIES[id]);
  const above = (b: Bird): number => b.position.y - ground.terrain.heightAt(b.position.x, b.position.z);
  const make = (): Birds => {
    const made = new Birds(
      {},
      {
        terrain: ground.terrain,
        waterDepth: (x, y, z) => worldWaterDepth(ground.terrain, x, y, z),
        sites: SITES,
        boulders: ground.rocks.filter((r) => r.kind === 'boulder'),
        topAt: (x, z) => topAt(sim.physics, x, z),
      },
    );
    made.settle();
    return made;
  };
  /** Avança o mundo dos pássaros; `each` roda a cada quadro. */
  const run = (seconds: number, watcher: THREE.Vector3 | null, each?: () => void): void => {
    for (let i = 0; i < seconds * 60; i++) {
      time += 1 / 60;
      birds.update(1 / 60, time, watcher);
      each?.();
    }
  };

  beforeAll(async () => {
    sim = await PlayerSim.create({
      level: (physics) => {
        ground = buildWorldGround(physics);
        return { spawn: ground.spawn, sync: () => {} };
      },
    });
    sim.placeAt(0, 127, 0); // a Nagi fora do caminho dos raios
    sim.step(1 / 60);
    birds = make();
  });

  it('são sempre os mesmos, nos mesmos pousos, e há todas as espécies', () => {
    const again = make();
    expect(again.birds.map((b) => b.position.toArray())).toEqual(birds.birds.map((b) => b.position.toArray()));
    expect(of('crow').length).toBeGreaterThanOrEqual(4);
    expect(of('heron').length).toBeGreaterThanOrEqual(2);
    expect(of('sparrow').length).toBeGreaterThanOrEqual(12);
    expect(of('kite').length).toBe(2);
    expect(birds.birds.length).toBeLessThan(40);
  });

  it('corvo pousa no alto, garça na água rasa e pardal no chão seco', () => {
    const { terrain } = ground;
    for (const b of of('crow')) {
      expect(b.state).toBe('perch');
      expect(above(b)).toBeGreaterThan(1.4);
    }
    for (const b of of('heron')) {
      const depth = worldWaterDepth(terrain, b.position.x, b.position.y, b.position.z);
      expect(depth).toBeGreaterThan(0.05);
      expect(depth).toBeLessThan(0.3);
    }
    for (const b of of('sparrow')) {
      expect(above(b)).toBeCloseTo(0, 3);
      expect(worldWaterDepth(terrain, b.position.x, b.position.y, b.position.z)).toBeLessThanOrEqual(0);
    }
    for (const b of of('kite')) expect(b.state).toBe('fly');
  });

  it('em dois minutos ninguém atravessa o chão, sai do mapa nem dá estalo de pose', () => {
    const half = ground.terrain.size / 2;
    const last = new Map<THREE.Object3D, THREE.Quaternion>();
    const lastPos = new Map<Bird, THREE.Vector3>();
    let worstBody = 0;
    let worstWing = 0;
    let worstJump = 0;
    let flew = 0;
    run(120, far, () => {
      for (const b of birds.birds) {
        expect(above(b), `${b.state}`).toBeGreaterThan(-0.01);
        expect(Math.abs(b.position.x)).toBeLessThan(half);
        expect(Math.abs(b.position.z)).toBeLessThan(half);
        if (b.state === 'fly' && b.airtime > 0) flew++;
        const before = lastPos.get(b);
        if (before) worstJump = Math.max(worstJump, before.distanceTo(b.position));
        lastPos.set(b, (before ?? new THREE.Vector3()).copy(b.position));
        for (const name of BIRD_BONES) {
          const bone = name === 'root' ? b.rig.object : b.rig.bones[name];
          const prev = last.get(bone);
          if (prev) {
            const turn = (prev.angleTo(bone.quaternion) * 180) / Math.PI;
            if (name.startsWith('wing')) worstWing = Math.max(worstWing, turn);
            else worstBody = Math.max(worstBody, turn);
          }
          last.set(bone, (prev ?? new THREE.Quaternion()).copy(bone.quaternion));
        }
      }
    });
    expect(worstBody).toBeLessThan(30);
    expect(worstWing).toBeLessThan(60);
    expect(worstJump).toBeLessThan(0.6); // 36 m/s: ninguém se teleporta
    expect(flew).toBeGreaterThan(2 * 120 * 60); // além dos milhafres, outros saíram por conta própria
  });

  it('o milhafre nunca pousa e plana lá no alto', () => {
    run(20, far, () => {
      for (const b of of('kite')) {
        expect(b.state).toBe('fly');
        expect(above(b)).toBeGreaterThan(20);
        expect(above(b)).toBeLessThan(90);
      }
    });
  });

  it.each(['crow', 'heron', 'sparrow'] as const)('"%s" levanta voo quando a Nagi chega perto e pousa noutro lugar depois', (id) => {
    // Deixa todo mundo pousar primeiro
    for (let i = 0; i < 200 && !of(id).some((b) => b.state === 'perch'); i++) run(1, far);
    const bird = of(id).find((b) => b.state === 'perch')!;
    expect(bird, id).toBeDefined();
    const flock = of(id).filter((b) => b.flock === bird.flock);
    const where = bird.position.clone();
    const nagi = where.clone().add(new THREE.Vector3(BIRD_SPECIES[id].scare * 0.6, 0, 0));
    nagi.y = ground.terrain.heightAt(nagi.x, nagi.z);
    // Um telhado alto fica fora do alcance de quem passa embaixo: aí a Nagi sobe
    if (nagi.distanceTo(where) > BIRD_SPECIES[id].scare * 0.9) nagi.y = where.y;

    run(1.5, nagi);
    for (const b of flock) expect(b.state, id).toBe('fly');
    run(3, nagi);
    for (const b of flock) expect(b.position.distanceTo(where), id).toBeGreaterThan(BIRD_SPECIES[id].scare);

    // Ela fica parada ali: o bando acaba pousando, mas longe dela
    for (let i = 0; i < 120 && flock.some((b) => b.state !== 'perch'); i++) run(1, nagi);
    for (const b of flock) {
      expect(b.state, id).toBe('perch');
      expect(b.position.distanceTo(nagi), id).toBeGreaterThan(BIRD_SPECIES[id].scare);
      expect(b.pose.fold, id).toBeGreaterThan(0.95);
    }
  });
});

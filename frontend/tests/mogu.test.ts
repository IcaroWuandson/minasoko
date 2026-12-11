import { beforeAll, describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { BIPED_BONES } from '../src/characters/figure';
import { MOGU_SKELETON, Mogu, moguConfig } from '../src/companion/mogu';
import { GESTURE_TIME } from '../src/companion/mogu-gestures';
import type { MoguAct } from '../src/companion/bond-director';
import { Physics } from '../src/core/physics';
import { PHYSICS_STEP } from '../src/data/config';
import { MoguPeek } from '../src/title/mogu-peek';
import { MOGU_SPOT } from '../src/title/title-scene';
import { LAKE } from '../src/world/terrain-shape';
import { CAMP } from '../src/world/village-layout';
import { buildWorldGround, worldWaterDepth, type WorldGround } from '../src/world/world-level';
import { glbExists, modelPath, readGlb, triangleCount } from './support/glb';

// Modelo do Mogu (tools/blender/build-mogu.py)
describe('mogu.glb', () => {
  const path = modelPath('mogu');
  const glb = glbExists(path) ? readGlb(path) : null;
  const bones = MOGU_SKELETON.bones;

  it.skipIf(!glb)('cabe no orçamento de personagem: 1.200 a 2.500 triângulos, um material recortado, sem animação', () => {
    expect(triangleCount(glb!, 'mogu')).toBeGreaterThanOrEqual(1200);
    expect(triangleCount(glb!, 'mogu')).toBeLessThanOrEqual(2500);
    expect(glb!.bytes).toBeLessThan(600 * 1024);
    expect(glb!.json.materials).toHaveLength(1);
    expect(glb!.json.materials[0].alphaMode).toBe('MASK');
    expect(glb!.json.images).toHaveLength(1);
    expect(glb!.json.animations ?? []).toHaveLength(0);
  });

  it.skipIf(!glb)('tem os ossos do .json, nas mesmas posições, com descanso sem rotação', () => {
    const joints: number[] = glb!.json.skins[0].joints;
    expect(joints.map((j) => glb!.json.nodes[j].name).sort()).toEqual(bones.map((b) => b.name).sort());
    for (const bone of bones) {
      const node = glb!.json.nodes.find((n: any) => n.name === bone.name);
      (node.rotation ?? [0, 0, 0, 1]).forEach((v: number, k: number) => expect(v, bone.name).toBeCloseTo(k === 3 ? 1 : 0, 5));
      (node.translation ?? [0, 0, 0]).forEach((v: number, k: number) => expect(v, bone.name).toBeCloseTo(bone.position[k], 4));
    }
  });

  it('é um bípede de um metro, com o prato no alto da cabeça', () => {
    const names = bones.map((b) => b.name);
    for (const name of [...BIPED_BONES, 'dish']) expect(names).toContain(name);
    expect(bones.find((b) => b.name === 'dish')!.parent).toBe('head');
    const { height, dish, eyes } = MOGU_SKELETON.measures;
    expect(height).toBeGreaterThan(0.9);
    expect(height).toBeLessThan(1.1);
    expect(dish).toBeGreaterThan(eyes);
    // nadando, os olhos e o prato ficam fora d'água
    expect(moguConfig.floatLine).toBeLessThan(eyes);
  });
});

describe('Mogu no recorte de mundo', () => {
  let physics: Physics;
  let ground: WorldGround;
  let mogu: Mogu;
  let time = 0;
  /** Onde a "Nagi" está: um ponto que o teste leva pelo mapa. */
  const nagi = new THREE.Vector3();
  let worstTurn = 0;
  let worstAt = '';
  let seen = 0;
  const last = new Map<THREE.Object3D, THREE.Quaternion>();
  const heightAt = (x: number, z: number): number => ground.terrain.heightAt(x, z);
  const depthAt = (p: THREE.Vector3): number => worldWaterDepth(ground.terrain, p.x, p.y, p.z);
  const away = (): number => Math.hypot(mogu.feet.x - nagi.x, mogu.feet.z - nagi.z);
  const nagiAt = (x: number, z: number): void => void nagi.set(x, heightAt(x, z) + 0.05, z);

  /** Coloca o Mogu de uma vez (os pés em y); a troca de pose desse quadro não conta como estalo. */
  const put = (x: number, z: number, y = heightAt(x, z) + 0.05): void => {
    mogu.place(new THREE.Vector3(x, y, z));
    last.clear();
  };

  const run = (seconds: number, each?: (dt: number) => void): void => {
    for (let i = 0; i < Math.round(seconds / PHYSICS_STEP); i++) {
      time += PHYSICS_STEP;
      each?.(PHYSICS_STEP);
      mogu.fixedUpdate(PHYSICS_STEP, nagi, 0);
      physics.step(PHYSICS_STEP);
      mogu.postPhysics();
      mogu.render(1, PHYSICS_STEP, time, nagi);
      // Reaparecer atrás dela troca tudo de uma vez: esse quadro não conta
      if (mogu.catchUps !== seen) last.clear();
      seen = mogu.catchUps;
      // Nenhum osso pode "estalar" de um quadro para o outro
      for (const bone of Object.values(mogu.figure.bones)) {
        const before = last.get(bone);
        if (before && before.angleTo(bone.quaternion) > worstTurn) {
          worstTurn = before.angleTo(bone.quaternion);
          worstAt = `${bone.name} t=${time.toFixed(2)} nadando=${mogu.swimming}`;
        }
        last.set(bone, (before ?? new THREE.Quaternion()).copy(bone.quaternion));
      }
    }
  };

  beforeAll(async () => {
    physics = await Physics.create();
    ground = buildWorldGround(physics);
    nagi.copy(ground.spawn);
    mogu = new Mogu(physics, { waterDepth: (x, y, z) => worldWaterDepth(ground.terrain, x, y, z) }, ground.spawn.clone().add(new THREE.Vector3(1.4, 0, 0)));
    physics.step(PHYSICS_STEP);
  });

  it('parado perto dela, fica onde está, de pé no chão', () => {
    run(3);
    expect(away()).toBeLessThan(moguConfig.far);
    expect(mogu.velocity.length()).toBeLessThan(0.05);
    expect(mogu.grounded).toBe(true);
    expect(mogu.feet.y).toBeCloseTo(heightAt(mogu.feet.x, mogu.feet.z), 0);
  });

  it('segue a Nagi pelo mapa sem ficar para trás nem atravessar o chão', () => {
    const from = nagi.clone();
    let traveled = 0;
    let worstGap = 0;
    // Ela corre 60 m para o leste a 4 m/s, passando por onde houver árvore e pedra
    run(15, (dt) => {
      traveled += 4 * dt;
      nagiAt(from.x + traveled, from.z);
      worstGap = Math.max(worstGap, away());
      if (depthAt(mogu.feet) <= 0) expect(mogu.feet.y).toBeGreaterThan(heightAt(mogu.feet.x, mogu.feet.z) - 0.25);
    });
    expect(worstGap).toBeLessThan(14);
    run(6);
    // Chega perto e para, sem colar nela
    expect(away()).toBeLessThan(moguConfig.far + 0.2);
    expect(away()).toBeGreaterThan(1);
    expect(mogu.velocity.length()).toBeLessThan(0.1);
    expect(mogu.catchUps).toBe(0);
  });

  it('com ela longe demais, reaparece logo atrás', () => {
    nagiAt(nagi.x - 60, nagi.z + 70);
    run(1);
    expect(mogu.catchUps).toBe(1);
    expect(away()).toBeLessThan(6.5);
    run(4);
    expect(mogu.grounded || mogu.swimming).toBe(true);
  });

  it('o prato seca em terra e, vazio, deixa o Mogu lento', () => {
    nagiAt(ground.spawn.x, ground.spawn.z);
    put(nagi.x - 1.5, nagi.z);
    mogu.dish = 1;
    run(30);
    expect(mogu.dish).toBeCloseTo(1 - 30 / moguConfig.drain, 2);
    expect(mogu.figure.bones.dish.scale.x).toBeLessThan(1);
    expect(mogu.figure.bones.dish.scale.x).toBeGreaterThan(0.9);

    // Longe de qualquer água, de prato vazio
    const speedWith = (dish: number): number => {
      nagiAt(ground.spawn.x, ground.spawn.z);
      put(nagi.x - 6, nagi.z);
      mogu.dish = dish;
      let best = 0;
      run(1.5, () => (best = Math.max(best, Math.hypot(mogu.velocity.x, mogu.velocity.z))));
      return best;
    };
    const full = speedWith(1);
    const empty = speedWith(0);
    expect(empty).toBeLessThan(full * 0.7);
    expect(mogu.figure.bones.dish.scale.x).toBe(0);
  });

  it('do lago, vem nadando até o acampamento com os olhos fora d\'água e sai andando', () => {
    const floor = heightAt(MOGU_SPOT.x, MOGU_SPOT.z);
    const depth = LAKE.level - floor;
    expect(depth).toBeGreaterThan(moguConfig.swimIn);
    nagiAt(CAMP.seat.x, CAMP.seat.z);
    mogu.dish = 0.3;
    put(MOGU_SPOT.x, MOGU_SPOT.z, floor + Math.max(0.03, depth - moguConfig.floatLine));
    expect(mogu.swimming).toBe(true);
    let swam = 0;
    run(12, (dt) => {
      if (!mogu.swimming) return;
      swam += dt;
      // A linha d'água fica entre o peito e os olhos
      const under = LAKE.level - mogu.feet.y;
      expect(under).toBeGreaterThan(moguConfig.swimOut - 0.05);
      expect(under).toBeLessThan(MOGU_SKELETON.measures.eyes - 0.05);
    });
    expect(swam).toBeGreaterThan(0.5);
    expect(mogu.swimming).toBe(false);
    expect(mogu.grounded).toBe(true);
    expect(away()).toBeLessThan(moguConfig.far + 0.2);
    // Passou pela água: o prato encheu
    expect(mogu.dish).toBeGreaterThan(0.35);
  });

  it('com o prato quase seco e o lago perto, vai encher e volta para junto dela', () => {
    run(2);
    mogu.dish = 0.1;
    let refilled = false;
    run(40, () => {
      if (mogu.goal === 'refill') refilled = true;
    });
    expect(refilled).toBe(true);
    expect(mogu.goal).toBe('follow');
    expect(mogu.dish).toBeGreaterThan(0.8);
    expect(away()).toBeLessThan(moguConfig.far + 0.2);
  });

  it('reverência: curva-se de frente para ela e derrama parte do prato', () => {
    run(2);
    mogu.dish = 1;
    const before = mogu.dish;
    mogu.play('bow');
    let deepest = 0;
    run(GESTURE_TIME.bow + 0.2, () => {
      deepest = Math.max(deepest, 2 * Math.acos(Math.min(1, Math.abs(mogu.figure.bones.spine.quaternion.w))));
    });
    expect(mogu.act).toBeNull();
    expect(THREE.MathUtils.radToDeg(deepest)).toBeGreaterThan(20);
    expect(before - mogu.dish).toBeGreaterThan(moguConfig.bowSpill * 0.9);
    expect(before - mogu.dish).toBeLessThan(moguConfig.bowSpill + 0.05);
    // De frente para ela
    const to = Math.atan2(nagi.x - mogu.feet.x, nagi.z - mogu.feet.z);
    expect(Math.abs(Math.atan2(Math.sin(to - mogu.facing), Math.cos(to - mogu.facing)))).toBeLessThan(0.3);
  });

  it('apontar: vira o corpo para o alvo e estica o braço', () => {
    run(1);
    const target = new THREE.Vector3(mogu.feet.x - 6, mogu.feet.y, mogu.feet.z + 6);
    mogu.play('point', target);
    run(1.2);
    const to = Math.atan2(target.x - mogu.feet.x, target.z - mogu.feet.z);
    expect(Math.abs(Math.atan2(Math.sin(to - mogu.facing), Math.cos(to - mogu.facing)))).toBeLessThan(0.3);
    const arm = mogu.figure.bones.upperArm_R.quaternion;
    expect(THREE.MathUtils.radToDeg(2 * Math.acos(Math.abs(arm.w)))).toBeGreaterThan(60);
    run(GESTURE_TIME.point);
  });

  it('todos os gestos, um depois do outro, e largados no meio quando ela sai andando', () => {
    for (const act of Object.keys(GESTURE_TIME) as MoguAct[]) {
      mogu.play(act);
      run(GESTURE_TIME[act] + 0.3);
      expect(mogu.act, act).toBeNull();
    }
    // No meio de um gesto ela vai embora: ele larga e segue
    const from = nagi.clone();
    mogu.play('coverHead');
    run(0.6);
    nagiAt(from.x + 9, from.z);
    run(6);
    expect(away()).toBeLessThan(moguConfig.far + 0.2);
    nagiAt(from.x, from.z);
    run(6);
  });

  it('chamado: vem correndo e para mais perto do que de costume', () => {
    const from = nagi.clone();
    nagiAt(mogu.feet.x + 2.6, mogu.feet.z);
    run(3);
    // A esta distância ele ficaria onde está
    const idle = away();
    expect(idle).toBeGreaterThan(moguConfig.callNear + 0.4);
    mogu.come();
    run(3);
    expect(away()).toBeLessThan(moguConfig.callNear + 0.35);
    nagiAt(from.x, from.z);
    run(5);
  });

  it('nenhuma troca de pose estala', () => {
    expect(THREE.MathUtils.radToDeg(worstTurn), worstAt).toBeLessThan(30);
  });
});

describe('Mogu espiando na tela de início', () => {
  it('escondido fica todo debaixo d\'água; espiando, só dos olhos para cima', () => {
    const peek = new MoguPeek(MOGU_SPOT, LAKE.level, CAMP.seat);
    const { height, eyes } = MOGU_SKELETON.measures;
    peek.update(0);
    expect(peek.up).toBe(false);
    expect(peek.object.position.y + height).toBeLessThan(LAKE.level - 0.2);
    peek.update(17 * 0.5);
    expect(peek.up).toBe(true);
    expect(peek.object.position.y + eyes).toBeGreaterThan(LAKE.level);
    expect(peek.object.position.y + eyes - 0.15).toBeLessThan(LAKE.level);
    // de frente para a Nagi sentada
    const yaw = peek.object.rotation.y;
    expect(Math.sin(yaw) * (CAMP.seat.x - MOGU_SPOT.x) + Math.cos(yaw) * (CAMP.seat.z - MOGU_SPOT.z)).toBeGreaterThan(0);
  });
});

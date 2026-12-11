import * as THREE from 'three';
import { beforeAll, describe, expect, it } from 'vitest';
import { ANKLE_HEIGHT, NAGI_BONES, type NagiBone } from '../src/player/nagi-model';
import type { AnimGroup } from '../src/player/nagi-animator';
import { PlayerSim } from './support/player-sim';

/**
 * Critério da fase 2: nenhuma troca de animação "estala".
 * Um estalo é um osso girando muito de um quadro para o outro (a 60 quadros/s).
 * O movimento mais rápido de propósito (subir a borda, braços na corrida) fica abaixo de ~20°.
 */
const MAX_DEG_PER_FRAME = 30;
const MAX_HIPS_M_PER_FRAME = 0.06;

let sim: PlayerSim;
const worst = { deg: 0, bone: '', group: '' as AnimGroup | '', hips: 0, hipsGroup: '' as AnimGroup | '' };
const visited = new Set<AnimGroup>();
const prev = new Map<NagiBone, THREE.Quaternion>();
const prevExtra = new Map<string, THREE.Quaternion>();
let prevHips: THREE.Vector3 | null = null;

function trackPops(): void {
  const nagi = sim.nagi!;
  const animator = sim.animator!;
  visited.add(animator.group);
  for (const name of NAGI_BONES) {
    const q = nagi.bones[name].quaternion;
    const last = prev.get(name);
    if (last) {
      const deg = THREE.MathUtils.radToDeg(last.angleTo(q));
      if (deg > worst.deg) Object.assign(worst, { deg, bone: name, group: animator.group });
      last.copy(q);
    } else prev.set(name, q.clone());
  }
  for (const [name, obj] of [['headLook', nagi.headLook], ['lean', nagi.lean]] as const) {
    const last = prevExtra.get(name);
    if (last) {
      const deg = THREE.MathUtils.radToDeg(last.angleTo(obj.quaternion));
      if (deg > worst.deg) Object.assign(worst, { deg, bone: name, group: animator.group });
      last.copy(obj.quaternion);
    } else prevExtra.set(name, obj.quaternion.clone());
  }
  const hips = nagi.bones.hips.position;
  if (prevHips && prevHips.distanceTo(hips) > worst.hips) Object.assign(worst, { hips: prevHips.distanceTo(hips), hipsGroup: animator.group });
  prevHips = hips.clone();
}

function resetTracking(): void {
  prev.clear();
  prevExtra.clear();
  prevHips = null;
}

function worldPos(bone: NagiBone): THREE.Vector3 {
  return sim.nagi!.bones[bone].getWorldPosition(new THREE.Vector3());
}

beforeAll(async () => {
  sim = await PlayerSim.create({ animated: true });
});

describe('animação da Nagi', () => {
  it('percorre todos os estados sem estalar', () => {
    sim.onStep = trackPops;
    sim.placeAt(-5, 4);
    resetTracking();

    // Parada → andar → correr → parar → virar de repente
    sim.step(1.5);
    sim.move(1, 0);
    sim.step(1);
    sim.input.sprint = true;
    sim.step(1.5);
    sim.move(0, 0);
    sim.input.sprint = false;
    sim.step(1);
    sim.move(-1, 0);
    sim.step(0.6);
    sim.move(0, 1);
    sim.step(0.6);
    sim.move(0, 0);
    sim.step(0.8);

    // Pulo parado (aterrissagem forte) e pulo correndo
    sim.press('jump');
    sim.step(1.5);
    sim.move(1, 0);
    sim.press('jump');
    sim.step(1.2);
    sim.move(0, 0);
    sim.step(0.5);

    // Rolar parada, rolar correndo e rolar ao pousar de um pulo
    sim.press('roll');
    sim.step(1);
    sim.move(-1, 0);
    sim.input.sprint = true;
    sim.step(0.6);
    sim.press('roll');
    sim.step(1);
    sim.input.sprint = false;
    sim.press('jump');
    sim.step(0.45);
    sim.press('roll');
    sim.step(1.2);
    sim.move(0, 0);
    sim.step(0.5);

    // Combo de três golpes, um golpe só, golpe cancelado por rolamento
    sim.press('attack');
    sim.step(0.2);
    sim.press('attack');
    sim.step(0.3);
    sim.press('attack');
    sim.step(1.4);
    sim.press('attack');
    sim.step(0.8);
    sim.press('attack');
    sim.step(0.15);
    sim.press('roll');
    sim.step(1.2);

    // Pulo com mortal no ar
    sim.press('jump');
    sim.step(0.25);
    sim.press('jump');
    sim.step(1.5);

    // Agachar, andar agachada, levantar
    sim.press('crouch');
    sim.step(0.8);
    sim.move(0, 1);
    sim.step(1);
    sim.move(0, 0);
    sim.step(0.4);
    sim.press('crouch');
    sim.step(0.8);

    // Pendurar no muro comprido, andar de lado, subir, cair do alto
    sim.onStep = null;
    sim.placeAt(-22, 0);
    resetTracking();
    sim.onStep = trackPops;
    sim.move(-1, 0);
    sim.step(0.2);
    sim.press('jump');
    sim.step(1);
    sim.move(0, 1);
    sim.step(1);
    sim.move(0, -1);
    sim.step(0.5);
    sim.move(0, 0);
    sim.step(0.4);
    sim.press('jump');
    sim.step(1);
    sim.move(-1, 0);
    sim.step(1.2); // anda até a beira e cai 2,6 m
    sim.move(0, 0);
    sim.step(1);
    sim.onStep = null;

    expect([...visited].sort()).toEqual(['air', 'attack', 'climb', 'crouch', 'ground', 'hang', 'land', 'roll'].sort());
    expect(worst.deg, `pior giro: ${worst.bone} em "${worst.group}"`).toBeLessThan(MAX_DEG_PER_FRAME);
    expect(worst.hips, `pior salto do quadril em "${worst.hipsGroup}"`).toBeLessThan(MAX_HIPS_M_PER_FRAME);
    console.log(`pior giro por quadro: ${worst.deg.toFixed(1)}° (${worst.bone}, ${worst.group}); quadril: ${(worst.hips * 100).toFixed(1)} cm`);
  });

  it('reverência e chamado: só parada, sem estalar, e andar interrompe', () => {
    const animator = sim.animator!;
    sim.placeAt(-5, 4);
    sim.step(1);
    resetTracking();
    Object.assign(worst, { deg: 0, hips: 0 });
    sim.onStep = trackPops;
    // O Mogu ao lado: a cabeça vira para ele
    animator.lookAt(sim.player.feet.clone().add(new THREE.Vector3(1.2, 0.8, 1)), true);
    sim.step(1.5);
    expect(Math.abs(sim.nagi!.headLook.rotation.y)).toBeGreaterThan(0.3);

    const duration = animator.playGesture('bow');
    expect(duration).toBeGreaterThan(1);
    sim.step(0.9);
    // Curvada: o peito desce e vai para a frente
    const chest = sim.nagi!.bones.chest.getWorldQuaternion(new THREE.Quaternion());
    expect(THREE.MathUtils.radToDeg(2 * Math.acos(Math.abs(chest.w)))).toBeGreaterThan(25);
    sim.step(duration);
    expect(animator.standGesture).toBeNull();

    // Chamado, interrompido por sair andando
    expect(animator.playGesture('call')).toBeGreaterThan(1);
    sim.step(0.5);
    sim.move(1, 0);
    sim.step(0.8);
    expect(animator.standGesture).toBeNull();
    // Andando não dá para começar um gesto
    sim.input.sprint = true;
    sim.step(0.5);
    expect(animator.playGesture('bow')).toBe(0);
    sim.input.sprint = false;
    sim.move(0, 0);
    animator.lookAt(null);
    sim.step(1);
    sim.onStep = null;
    expect(worst.deg, `pior giro: ${worst.bone} em "${worst.group}"`).toBeLessThan(MAX_DEG_PER_FRAME);
    expect(worst.hips).toBeLessThan(MAX_HIPS_M_PER_FRAME);
  });

  it('pendurada: as mãos ficam na quina do muro', () => {
    sim.placeAt(-15.5, -4.5); // muro de 2,4 m, face em x = -17
    sim.move(-1, 0);
    sim.step(0.25);
    sim.press('jump');
    sim.step(1.2);
    expect(sim.player.state).toBe('hang');
    sim.move(0, 0);
    sim.step(0.5);
    for (const hand of ['hand_L', 'hand_R'] as const) {
      const p = worldPos(hand);
      expect(p.y).toBeGreaterThan(2.4 - 0.15);
      expect(p.y).toBeLessThan(2.4 + 0.15);
      expect(Math.abs(p.x - -17)).toBeLessThan(0.15);
    }
  });

  it('parada e agachada: os pés ficam no chão', () => {
    sim.placeAt(-5, 4);
    sim.step(1);
    for (const foot of ['foot_L', 'foot_R'] as const) expect(Math.abs(worldPos(foot).y - ANKLE_HEIGHT)).toBeLessThan(0.04);
    sim.press('crouch');
    sim.step(1);
    expect(sim.player.crouching).toBe(true);
    for (const foot of ['foot_L', 'foot_R'] as const) expect(Math.abs(worldPos(foot).y - ANKLE_HEIGHT)).toBeLessThan(0.04);
    sim.press('crouch');
    sim.step(0.5);
  });
});

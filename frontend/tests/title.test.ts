import { describe, expect, it } from 'vitest';
import { createNagiClips } from '../src/player/nagi-clips';
import { NagiAnimator } from '../src/player/nagi-animator';
import { NagiModel, HIPS_HEIGHT } from '../src/player/nagi-model';
import { TitleDirector, resolveShot, shotPosition, type TourShot } from '../src/title/title-camera';
import { TOUR } from '../src/title/tour-shots';
import { SITES } from '../src/world/village-layout';
import * as THREE from 'three';

/** Avança o diretor em passos de 1/60 s. */
function run(director: TitleDirector, seconds: number): void {
  for (let i = 0; i < Math.round(seconds * 60); i++) director.update(1 / 60);
}

describe('direção de câmera da tela de início', () => {
  const make = (): TitleDirector => new TitleDirector({ shots: 3, idleBeforeTour: 20, shotDuration: 9, fade: 1 });

  it('fica no acampamento enquanto não passa o tempo de espera', () => {
    const d = make();
    run(d, 19);
    expect(d.view).toBe('camp');
    expect(d.veil).toBe(0);
  });

  it('sai passeando depois da espera, escurecendo a tela na troca', () => {
    const d = make();
    run(d, 20.5);
    expect(d.view).toBe('camp');
    expect(d.veil).toBeGreaterThan(0);
    run(d, 1);
    expect(d.view).toBe(0);
    expect(d.touring).toBe(true);
  });

  it('percorre os planos em ordem e volta ao acampamento no fim', () => {
    const d = make();
    const seen: (string | number)[] = [];
    for (let i = 0; i < 60 * 60; i++) {
      d.update(1 / 60);
      if (seen[seen.length - 1] !== d.view) seen.push(d.view);
    }
    expect(seen.slice(0, 5)).toEqual(['camp', 0, 1, 2, 'camp']);
  });

  it('um gesto durante a espera zera o relógio', () => {
    const d = make();
    run(d, 15);
    d.wake();
    run(d, 15);
    expect(d.view).toBe('camp');
    expect(d.veil).toBe(0);
  });

  it('um gesto durante o passeio traz o acampamento de volta', () => {
    const d = make();
    run(d, 25);
    expect(d.touring).toBe(true);
    d.wake();
    run(d, 1.1);
    expect(d.view).toBe('camp');
    run(d, 1.1);
    expect(d.veil).toBe(0);
  });

  it('um gesto com a tela já escurecendo para o passeio cancela a saída', () => {
    const d = make();
    run(d, 20.4);
    d.wake();
    run(d, 2);
    expect(d.view).toBe('camp');
    expect(d.veil).toBe(0);
  });

  it('sem planos (movimento reduzido) nunca sai do acampamento', () => {
    const d = new TitleDirector({ shots: 0 });
    run(d, 120);
    expect(d.view).toBe('camp');
  });
});

describe('planos do passeio', () => {
  const flat = (): number => 10;

  it('apoia as alturas no chão', () => {
    const shot: TourShot = { label: 'x', cam: [0, 2, 0], camTo: [4, 3, 0], look: [0, 1, -10] };
    const w = resolveShot(shot, flat, () => null);
    expect(w.from).toEqual([0, 12, 0]);
    expect(w.to).toEqual([4, 13, 0]);
    expect(w.look).toEqual([0, 11, -10]);
    expect(shotPosition(w, 0.5)).toEqual([2, 12.5, 0]);
  });

  it('com `absolute` as alturas ficam como estão', () => {
    const w = resolveShot({ label: 'x', cam: [0, 60, 0], camTo: [0, 50, 0], look: [0, 2, 0], absolute: true }, flat, () => null);
    expect(w.from[1]).toBe(60);
    expect(w.look[1]).toBe(2);
  });

  it('todo plano preso a um terreno aponta para um terreno que existe', () => {
    for (const shot of TOUR) if (shot.site) expect(SITES.some((s) => s.name === shot.site), shot.site).toBe(true);
  });
});

describe('Nagi sentada', () => {
  const still = {
    state: 'move' as const,
    grounded: true,
    crouching: false,
    velocity: new THREE.Vector3(),
    facing: 0,
    visualFacing: 0,
    landImpact: 0,
    jumpCount: 0,
    airborneTime: 0,
    shimmyVelocity: 0,
    climbProgress: 0,
    rollProgress: 0,
    attackIndex: 0,
    attackProgress: 0,
    flipProgress: 0,
  };

  it('levantar começa na pose de sentar', () => {
    const clips = createNagiClips();
    expect(clips.sit.duration).toBeGreaterThan(1);
    expect(clips.standUp.duration).toBeGreaterThan(1);
  });

  it('senta baixo, levanta no tempo que promete e volta à altura de pé', () => {
    const nagi = NagiModel.createReference();
    const animator = new NagiAnimator(nagi);
    animator.sit();
    for (let i = 0; i < 30; i++) animator.update(1 / 60, still);
    expect(nagi.bones.hips.position.y).toBeLessThan(HIPS_HEIGHT - 0.6);
    const seconds = animator.standUp();
    expect(seconds).toBeGreaterThan(1);
    for (let i = 0; i < Math.round((seconds + 0.6) * 60); i++) animator.update(1 / 60, still);
    expect(animator.seated).toBe(false);
    expect(nagi.bones.hips.position.y).toBeGreaterThan(HIPS_HEIGHT - 0.05);
  });
});

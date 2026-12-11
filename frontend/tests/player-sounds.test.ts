import { beforeAll, describe, expect, it } from 'vitest';
import { PHYSICS_STEP } from '../src/data/config';
import { PlayerSoundTracker, type PlayerSoundName } from '../src/player/player-sound-events';
import { PlayerSim } from './support/player-sim';

/** Roda a simulação ouvindo a Nagi: devolve os nomes dos sons, na ordem. */
function listen(sim: PlayerSim, seconds: number): PlayerSoundName[] {
  const tracker = new PlayerSoundTracker();
  const heard: PlayerSoundName[] = [];
  sim.onStep = () => heard.push(...tracker.update(PHYSICS_STEP, sim.player).map((e) => e.name));
  sim.step(seconds);
  sim.onStep = null;
  return heard;
}
const count = (heard: PlayerSoundName[], name: PlayerSoundName): number => heard.filter((n) => n === name).length;

describe('sons da Nagi', () => {
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await PlayerSim.create();
  });

  it('parada não faz som nenhum', () => {
    sim.placeAt(-5, 4);
    expect(listen(sim, 1)).toEqual([]);
  });

  it('andando dá passos, e correndo dá passos mais espaçados no chão', () => {
    sim.placeAt(-5, 4);
    sim.move(1, 0);
    const start = sim.feet.x;
    const jog = listen(sim, 2);
    const jogMeters = Math.abs(sim.feet.x - start) / count(jog, 'step');
    expect(new Set(jog)).toEqual(new Set(['step']));
    expect(count(jog, 'step')).toBeGreaterThan(4);

    sim.placeAt(-5, 4);
    sim.move(1, 0);
    sim.input.sprint = true;
    const from = sim.feet.x;
    const run = listen(sim, 2);
    const runMeters = Math.abs(sim.feet.x - from) / count(run, 'step');
    expect(runMeters).toBeGreaterThan(jogMeters);
    sim.input.sprint = false;
  });

  it('dentro d’água os passos chapinham, e entrar na água espirra', () => {
    sim.placeAt(-5, 4);
    sim.move(1, 0);
    const tracker = new PlayerSoundTracker();
    const heard: PlayerSoundName[] = [];
    let water = 0;
    sim.onStep = () => heard.push(...tracker.update(PHYSICS_STEP, sim.player, water).map((e) => e.name));
    sim.step(0.05); // ainda em terra
    heard.length = 0;
    water = 0.4;
    sim.step(1.5);
    sim.onStep = null;
    expect(heard[0]).toBe('splash');
    expect(count(heard, 'splash')).toBe(1);
    expect(count(heard, 'stepWater')).toBeGreaterThan(2);
    expect(count(heard, 'step')).toBe(0);
  });

  it('pulo, mortal e pouso soam uma vez cada, nessa ordem', () => {
    sim.placeAt(-5, 4);
    const tracker = new PlayerSoundTracker();
    const heard: PlayerSoundName[] = [];
    sim.onStep = () => heard.push(...tracker.update(PHYSICS_STEP, sim.player).map((e) => e.name));
    sim.step(0.1);
    sim.press('jump');
    sim.step(0.3);
    sim.press('jump'); // no ar: mortal
    sim.step(2);
    sim.onStep = null;
    expect(heard).toEqual(['jump', 'flip', 'land']);
  });

  it('pouso de mais alto soa mais forte', () => {
    const land = (height: number): number => {
      sim.placeAt(-5, 4);
      const tracker = new PlayerSoundTracker();
      tracker.update(PHYSICS_STEP, sim.player);
      const feet = sim.feet;
      sim.player.teleport(feet.setY(feet.y + height));
      let strength = 0;
      sim.onStep = () => {
        for (const e of tracker.update(PHYSICS_STEP, sim.player)) if (e.name === 'land') strength = e.strength;
      };
      sim.step(2.5);
      sim.onStep = null;
      return strength;
    };
    const low = land(0.6);
    const high = land(5);
    expect(low).toBeGreaterThan(0);
    expect(high).toBeGreaterThan(low);
  });

  it('cada golpe do combo tem seu som, e o rolamento também', () => {
    sim.placeAt(-5, 4);
    const tracker = new PlayerSoundTracker();
    const attacks: number[] = [];
    const others: PlayerSoundName[] = [];
    sim.onStep = () => {
      for (const e of tracker.update(PHYSICS_STEP, sim.player)) {
        if (e.name === 'attack') attacks.push(e.variant);
        else if (e.name !== 'hit') others.push(e.name);
      }
    };
    sim.step(0.1);
    for (let i = 0; i < 3; i++) {
      sim.press('attack');
      sim.step(0.2);
    }
    sim.step(1.5);
    expect(attacks).toEqual([0, 1, 2]);
    sim.press('roll');
    sim.step(1.2);
    sim.onStep = null;
    expect(others).toContain('roll');
    expect(count(others, 'roll')).toBe(1);
  });

  it('depois de reset, o estado novo não vira som (teleporte, volta ao título)', () => {
    sim.placeAt(-5, 4);
    const tracker = new PlayerSoundTracker();
    tracker.update(PHYSICS_STEP, sim.player);
    tracker.reset();
    // Como se a Nagi reaparecesse no ar, com outro número de pulos
    expect(tracker.update(PHYSICS_STEP, { ...sim.player, grounded: false, jumpCount: 99, flipProgress: 0.5, velocity: { x: 0, y: 0, z: 0 } })).toEqual([]);
  });
});

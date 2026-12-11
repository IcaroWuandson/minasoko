import * as THREE from 'three';
import { beforeAll, describe, expect, it } from 'vitest';
import { SOLE_POINTS } from '../src/player/nagi-model';
import { playerConfig as cfg } from '../src/data/config';
import { PlayerSim } from './support/player-sim';

/**
 * Passadas da Nagi: o pé que está no chão não pode deslizar. Enquanto um ponto da sola (calcanhar
 * ou ponta) está apoiado, ele deve ficar quase parado no mundo, mesmo com o corpo andando.
 */
let sim: PlayerSim;

beforeAll(async () => {
  sim = await PlayerSim.create({ animated: true });
});

function solePoints(): THREE.Vector3[] {
  const out: THREE.Vector3[] = [];
  for (const foot of ['foot_L', 'foot_R'] as const) {
    for (const s of SOLE_POINTS) out.push(new THREE.Vector3().fromArray(s).applyMatrix4(sim.nagi!.bones[foot].matrixWorld));
  }
  return out;
}

/** Anda em linha reta e devolve a velocidade média do pé apoiado, como fração da velocidade do corpo. */
function measureSlide(setup: () => void): { slide: number; speed: number; planted: number } {
  sim.placeAt(-5, 4);
  setup();
  sim.move(1, 0);
  sim.step(0.9); // já em velocidade de cruzeiro
  let prev = solePoints();
  let slid = 0;
  let plantedSteps = 0;
  let steps = 0;
  sim.onStep = () => {
    const now = solePoints();
    let low = 0;
    for (let k = 1; k < prev.length; k++) if (prev[k].y < prev[low].y) low = k;
    const ground = sim.feet.y; // a cápsula fica uns 2 cm acima do piso
    if (prev[low].y - ground < 0.015 && now[low].y - ground < 0.025) {
      slid += Math.hypot(now[low].x - prev[low].x, now[low].z - prev[low].z);
      plantedSteps++;
    }
    steps++;
    prev = now;
  };
  const x0 = sim.feet.x;
  sim.step(1);
  sim.onStep = null;
  const speed = sim.feet.x - x0;
  const plantedTime = plantedSteps / 60;
  return { slide: slid / plantedTime / speed, speed, planted: plantedSteps / steps };
}

describe('passadas', () => {
  const GAITS = {
    andar: { speed: cfg.walkSpeed, maxSlide: 0.2 },
    trote: { speed: cfg.jogSpeed, maxSlide: 0.3 },
    corrida: { speed: cfg.runSpeed, maxSlide: 0.3 },
  };
  it.each(['andar', 'trote', 'corrida'] as const)('%s: o pé de apoio não desliza', (name) => {
    const r = measureSlide(() => {
      sim.input.walk = name === 'andar';
      sim.input.sprint = name === 'corrida';
    });
    console.log(`${name}: ${r.speed.toFixed(2)} m/s, pé apoiado ${(r.planted * 100).toFixed(0)}% do tempo, desliza ${(r.slide * 100).toFixed(0)}% da velocidade`);
    expect(r.speed).toBeCloseTo(GAITS[name].speed, 0);
    expect(r.planted).toBeGreaterThan(0.15);
    expect(r.slide).toBeLessThan(GAITS[name].maxSlide);
  });

  it('a cadência fica em faixa humana', () => {
    const { stride } = sim.animator!;
    console.log(`passada (m por ciclo): andar ${stride.walk.toFixed(2)}, trote ${stride.jog.toFixed(2)}, corrida ${stride.run.toFixed(2)}, agachada ${stride.crouchWalk.toFixed(2)}`);
    // ciclos por segundo = velocidade / passada (um ciclo = dois passos)
    expect(cfg.walkSpeed / stride.walk).toBeGreaterThan(0.9);
    expect(cfg.walkSpeed / stride.walk).toBeLessThan(1.7);
    expect(cfg.jogSpeed / stride.jog).toBeGreaterThan(1.2);
    expect(cfg.jogSpeed / stride.jog).toBeLessThan(2.1);
    expect(cfg.runSpeed / stride.run).toBeGreaterThan(1.6);
    expect(cfg.runSpeed / stride.run).toBeLessThan(2.6);
  });
});

import { beforeAll, describe, expect, it } from 'vitest';
import { playerConfig as cfg } from '../src/data/config';
import { PlayerSim } from './support/player-sim';

/**
 * Movimento da Nagi com a física real, na fase de teste (world/test-level.ts):
 * muros de escalada em x = -18, muro comprido em x = -25, túnel baixo em z = 10..16.
 */
let sim: PlayerSim;

beforeAll(async () => {
  sim = await PlayerSim.create();
});

/** Anda até o muro (vindo de +X) e pula contra ele. */
function jumpAtWall(x: number, z: number): void {
  sim.placeAt(x, z);
  sim.move(-1, 0);
  sim.step(0.25);
  sim.press('jump');
  sim.step(1.2);
}

describe('pulo', () => {
  it('alcança cerca de 1,4 m', () => {
    sim.placeAt(-5, 4);
    sim.press('jump');
    let maxY = 0;
    for (let i = 0; i < 60; i++) {
      sim.step(1 / 60);
      maxY = Math.max(maxY, sim.feet.y);
    }
    expect(maxY).toBeCloseTo(1.4, 0);
    expect(maxY).toBeGreaterThan(1.25);
  });
});

/** Pula parada e devolve a altura máxima dos pés. `holdFor`: por quanto tempo segura o botão. */
function jumpHeight(holdFor: number): number {
  sim.placeAt(-5, 4);
  const ground = sim.feet.y;
  sim.press('jump');
  let maxY = 0;
  for (let i = 0; i < 60; i++) {
    sim.input.jumpHeld = i / 60 < holdFor;
    sim.step(1 / 60);
    maxY = Math.max(maxY, sim.feet.y - ground);
  }
  sim.input.jumpHeld = true;
  return maxY;
}

const horizontalSpeed = (): number => Math.hypot(sim.player.velocity.x, sim.player.velocity.z);

/** Segundos até a velocidade horizontal satisfazer `done`. */
function timeUntil(done: (speed: number) => boolean, limit = 2): number {
  for (let t = 0; t < limit; t += 1 / 60) {
    if (done(horizontalSpeed())) return t;
    sim.step(1 / 60);
  }
  return limit;
}

describe('resposta ao controle', () => {
  it('soltar o botão cedo dá um pulo mais baixo', () => {
    const full = jumpHeight(1);
    const tap = jumpHeight(0.05);
    expect(tap).toBeGreaterThan(0.3);
    expect(tap).toBeLessThan(full * 0.65);
  });

  it('a queda é mais rápida que a subida', () => {
    sim.placeAt(-5, 4);
    sim.press('jump');
    let rising = 0;
    let falling = 0;
    for (let i = 0; i < 90; i++) {
      sim.step(1 / 60);
      if (sim.player.grounded) continue;
      if (sim.player.velocity.y > 0) rising++;
      else falling++;
    }
    expect(falling).toBeLessThan(rising);
  });

  it('arranca e para com peso, sem demorar', () => {
    sim.placeAt(-5, 4);
    sim.move(1, 0);
    const start = timeUntil((v) => v >= cfg.jogSpeed * 0.98);
    expect(start).toBeGreaterThan(0.1);
    expect(start).toBeLessThan(0.3);
    sim.step(0.3);
    sim.move(0, 0);
    const stop = timeUntil((v) => v < 0.05);
    expect(stop).toBeGreaterThan(0.12);
    expect(stop).toBeLessThan(0.35);
  });

  it('as três marchas: andar, trote e corrida', () => {
    for (const [walk, sprint, speed] of [
      [true, false, cfg.walkSpeed],
      [false, false, cfg.jogSpeed],
      [false, true, cfg.runSpeed],
    ] as const) {
      sim.placeAt(-5, 4);
      sim.input.walk = walk;
      sim.input.sprint = sprint;
      sim.move(1, 0);
      sim.step(0.8);
      expect(horizontalSpeed()).toBeCloseTo(speed, 1);
    }
  });

  it('na diagonal acelera igual à reta e não passa da velocidade máxima', () => {
    sim.placeAt(-5, 4);
    sim.move(1, 0);
    const straight = timeUntil((v) => v >= cfg.jogSpeed * 0.98);
    sim.placeAt(-5, 4);
    sim.move(Math.SQRT1_2, Math.SQRT1_2);
    const diagonal = timeUntil((v) => v >= cfg.jogSpeed * 0.98);
    expect(diagonal).toBeCloseTo(straight, 1);
    sim.step(0.5);
    expect(horizontalSpeed()).toBeLessThan(cfg.jogSpeed + 0.01);
  });

  it('inverter a direção correndo freia firme e nunca passa da velocidade máxima', () => {
    sim.placeAt(-5, 4);
    sim.input.sprint = true;
    sim.move(1, 0);
    sim.step(0.8);
    sim.move(-1, 0);
    let top = 0;
    let stoppedAt = -1;
    for (let i = 0; i < 60; i++) {
      sim.step(1 / 60);
      top = Math.max(top, horizontalSpeed());
      if (stoppedAt < 0 && sim.player.velocity.x <= 0) stoppedAt = i / 60;
    }
    expect(top).toBeLessThan(cfg.runSpeed + 0.01);
    expect(stoppedAt).toBeGreaterThan(0.08);
    expect(stoppedAt).toBeLessThan(0.25);
    expect(sim.player.velocity.x).toBeLessThan(-cfg.runSpeed * 0.9);
  });

  it('vira para a direção do input de forma suave, sem passar do ponto', () => {
    sim.placeAt(-5, 4);
    sim.move(0, -1); // vira para +Z (facing 0)
    sim.step(0.6);
    sim.move(1, 0); // +X: facing = 90°
    const turn = (from: number, to: number): number => Math.atan2(Math.sin(to - from), Math.cos(to - from));
    let prev = sim.player.facing;
    let maxStep = 0;
    for (let i = 0; i < 30; i++) {
      sim.step(1 / 60);
      const step = turn(prev, sim.player.facing);
      expect(step).toBeGreaterThanOrEqual(-1e-6); // nunca volta
      maxStep = Math.max(maxStep, step);
      prev = sim.player.facing;
    }
    expect(maxStep).toBeLessThanOrEqual(cfg.maxTurnSpeed / 60 + 1e-6);
    expect(Math.abs(turn(sim.player.facing, Math.PI / 2))).toBeLessThan(0.05);
  });

  it('no chão plano anda sem trancos', () => {
    sim.placeAt(-5, 4);
    sim.move(1, 0);
    sim.step(0.5);
    let slowest = Infinity;
    sim.onStep = () => (slowest = Math.min(slowest, horizontalSpeed()));
    sim.step(2);
    sim.onStep = null;
    expect(slowest).toBeGreaterThan(cfg.jogSpeed * 0.95);
  });

  it('sobe a escada e a rampa de 20° sem travar', () => {
    sim.placeAt(-8, 0);
    sim.move(0, 1);
    sim.step(2.5);
    expect(sim.feet.y).toBeGreaterThan(1.9); // topo da escada: 2 m

    sim.placeAt(0, 0);
    sim.move(0, 1);
    sim.step(2.5);
    expect(sim.feet.y).toBeGreaterThan(1);
  });
});

describe('rolamento', () => {
  it('rola para a frente uns 4 m e levanta', () => {
    sim.placeAt(-5, 4);
    sim.move(0, -1);
    sim.step(0.3); // vira para +Z
    sim.move(0, 0);
    sim.step(0.4);
    const z0 = sim.feet.z;
    sim.press('roll');
    sim.step(0.1);
    expect(sim.player.state).toBe('roll');
    expect(sim.player.collider.halfHeight()).toBeLessThan(0.3); // cápsula baixa
    sim.step(cfg.rollTime);
    expect(sim.player.state).toBe('move');
    expect(sim.player.crouching).toBe(false);
    expect(sim.feet.z - z0).toBeGreaterThan(3.2);
    expect(sim.feet.z - z0).toBeLessThan(4.8);
  });

  it('rola na direção do direcional e não dá para emendar um rolamento no outro', () => {
    sim.placeAt(-5, 4);
    sim.move(1, 0);
    sim.press('roll');
    sim.step(0.3);
    expect(sim.player.state).toBe('roll');
    expect(sim.player.velocity.x).toBeGreaterThan(cfg.rollSpeed * 0.9);
    sim.step(cfg.rollTime - 0.3 + 0.02);
    expect(sim.player.state).toBe('move');
    sim.press('roll');
    sim.step(0.05);
    expect(sim.player.state).toBe('move'); // ainda no intervalo
  });

  it('no ar não rola; apertado pouco antes de pousar, rola ao tocar o chão', () => {
    sim.placeAt(-5, 4);
    sim.move(1, 0);
    sim.press('jump');
    sim.step(0.2);
    sim.press('roll');
    sim.step(0.1);
    expect(sim.player.state).toBe('move');
    sim.pressed.delete('roll');
    for (let i = 0; i < 60 && !sim.player.grounded; i++) {
      if (sim.player.velocity.y < -8) sim.press('roll');
      sim.step(1 / 60);
    }
    sim.step(0.05);
    expect(sim.player.state).toBe('roll');
    sim.step(1);
  });

  it('rola para dentro do túnel baixo e fica agachada lá dentro', () => {
    sim.placeAt(-18, 8.6);
    sim.move(0, -1);
    sim.press('roll');
    sim.step(cfg.rollTime + 0.1);
    expect(sim.player.state).toBe('move');
    expect(sim.feet.z).toBeGreaterThan(10.5);
    expect(sim.player.crouching).toBe(true);
  });
});

describe('mortal no ar', () => {
  it('o segundo aperto no ar dá outro pulo com mortal; o terceiro não faz nada', () => {
    sim.placeAt(-5, 4);
    const ground = sim.feet.y;
    sim.press('jump');
    sim.step(0.3);
    expect(sim.player.flipProgress).toBe(0);
    sim.press('jump');
    sim.step(0.1);
    expect(sim.player.flipProgress).toBeGreaterThan(0);
    let maxY = 0;
    let presses = 0;
    for (let i = 0; i < 90 && !sim.player.grounded; i++) {
      if (i === 12) {
        sim.press('jump'); // terceiro aperto, ainda bem alto
        presses++;
      }
      sim.step(1 / 60);
      maxY = Math.max(maxY, sim.feet.y - ground);
    }
    expect(presses).toBe(1);
    expect(maxY).toBeGreaterThan(1.9);
    expect(maxY).toBeLessThan(2.7);
    sim.pressed.clear();
    sim.step(0.3);
    expect(sim.player.grounded).toBe(true);
    expect(sim.player.flipProgress).toBe(0);
  });

  it('o mortal volta a estar disponível depois de pousar', () => {
    for (let n = 0; n < 2; n++) {
      sim.placeAt(-5, 4);
      sim.press('jump');
      sim.step(0.3);
      sim.press('jump');
      sim.step(0.1);
      expect(sim.player.flipProgress).toBeGreaterThan(0);
      sim.step(1.2);
    }
  });

  it('apertado já quase no chão, vira o pulo normal ao pousar', () => {
    sim.placeAt(-5, 4);
    sim.press('jump');
    for (let i = 0; i < 90; i++) {
      sim.step(1 / 60);
      if (sim.player.velocity.y < 0 && sim.feet.y < 0.3) break;
    }
    sim.press('jump');
    sim.step(0.1);
    expect(sim.player.flipProgress).toBe(0);
    expect(sim.player.velocity.y).toBeGreaterThan(5); // pulou do chão
    sim.step(1.2);
  });
});

describe('ataque', () => {
  it('um aperto dá um golpe e volta ao movimento', () => {
    sim.placeAt(-5, 4);
    sim.press('attack');
    sim.step(0.1);
    expect(sim.player.state).toBe('attack');
    expect(sim.player.attackIndex).toBe(0);
    sim.step(cfg.attackTimes[0]);
    expect(sim.player.state).toBe('move');
  });

  it('apertos seguidos emendam três golpes, e o combo acaba no terceiro', () => {
    sim.placeAt(-5, 4);
    const seen = new Set<number>();
    sim.onStep = () => {
      if (sim.player.state === 'attack') seen.add(sim.player.attackIndex);
    };
    for (let i = 0; i < 8; i++) {
      sim.press('attack');
      sim.step(0.2);
    }
    sim.onStep = null;
    sim.pressed.clear();
    expect([...seen].sort()).toEqual([0, 1, 2]);
    sim.step(0.6);
    expect(sim.player.state).toBe('move');
  });

  it('cada golpe dá um passo à frente', () => {
    sim.placeAt(-5, 4);
    sim.move(0, -1);
    sim.step(0.3); // vira para +Z
    sim.move(0, 0);
    sim.step(0.4);
    const z0 = sim.feet.z;
    sim.press('attack');
    sim.step(cfg.attackTimes[0] + 0.05);
    expect(sim.feet.z - z0).toBeGreaterThan(0.15);
    expect(sim.feet.z - z0).toBeLessThan(0.6);
  });

  it('o golpe empurra a caixa à frente, uma vez só', () => {
    sim.placeAt(6, 6.2); // caixas em z = 8
    sim.move(0, -1);
    sim.step(0.15);
    sim.move(0, 0);
    sim.step(0.4);
    const before = sim.player.attackHits;
    sim.press('attack');
    sim.step(cfg.attackTimes[0] + 0.05);
    expect(sim.player.attackHits).toBeGreaterThan(before);
    expect(sim.player.attackHits - before).toBeLessThanOrEqual(3); // no máximo as três caixas
  });

  it('golpe no vazio não acerta nada; rolar cancela o golpe', () => {
    sim.placeAt(-5, 4);
    const before = sim.player.attackHits;
    sim.press('attack');
    sim.step(0.1);
    sim.press('roll');
    sim.step(0.05);
    expect(sim.player.state).toBe('roll');
    sim.step(1);
    expect(sim.player.attackHits).toBe(before);
  });
});

describe('bordas', () => {
  it.each([
    [2.4, -4.5],
    [3.0, 0],
  ])('pendura e sobe no muro de %s m', (height, z) => {
    jumpAtWall(-15.5, z);
    expect(sim.player.state).toBe('hang');

    sim.press('jump');
    sim.step(0.8);
    expect(sim.player.state).toBe('move');
    expect(sim.feet.y).toBeCloseTo(height, 1);
  });

  it('não alcança o muro de 3,6 m', () => {
    jumpAtWall(-15.5, 4.5);
    expect(sim.player.state).toBe('move');
    expect(sim.feet.y).toBeLessThan(0.1);
  });

  it('anda de lado pendurada e solta com C', () => {
    jumpAtWall(-22, 0);
    expect(sim.player.state).toBe('hang');
    const z0 = sim.feet.z;

    sim.move(0, 1);
    sim.step(1);
    expect(sim.player.state).toBe('hang');
    expect(sim.feet.z).toBeLessThan(z0 - 0.8);

    sim.move(0, 0);
    sim.press('crouch');
    sim.step(1);
    expect(sim.player.state).toBe('move');
    expect(sim.player.grounded).toBe(true);
    expect(sim.feet.y).toBeLessThan(0.1);
  });
});

describe('agachar', () => {
  it('em pé é barrada pelo túnel baixo; agachada atravessa', () => {
    sim.placeAt(-18, 7);
    sim.move(0, -1);
    sim.step(2);
    expect(sim.feet.z).toBeLessThan(9.8);

    sim.press('crouch');
    sim.step(3.5);
    expect(sim.player.crouching).toBe(true);
    expect(sim.player.state).toBe('move'); // não se pendura no teto do túnel
    expect(sim.feet.z).toBeGreaterThan(16.2);
  });

  it('não levanta sem espaço acima e levanta fora do túnel', () => {
    sim.placeAt(-18, 13);
    sim.press('crouch');
    sim.step(0.2);
    expect(sim.player.crouching).toBe(true);

    sim.press('crouch');
    sim.step(0.2);
    expect(sim.player.crouching).toBe(true);

    sim.move(0, -1);
    sim.step(3);
    sim.move(0, 0);
    sim.press('crouch');
    sim.step(0.2);
    expect(sim.player.crouching).toBe(false);
  });
});

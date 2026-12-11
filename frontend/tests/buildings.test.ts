import * as THREE from 'three';
import { beforeAll, describe, expect, it } from 'vitest';
import { ARCHITECTURE_MATERIALS } from '../src/render/architecture-materials';
import { RAPIER } from '../src/core/physics';
import { BUILDINGS } from '../src/world/buildings';
import { SITES } from '../src/world/village-layout';
import { addCollision, bounds, collisionSolids, fixturePath, glbExists, modelPath, nodeNames, readGlb, triangleCount } from './support/glb';
import { PlayerSim } from './support/player-sim';

/** Limite de triângulos por peça (docs/design/art-direction.md). */
const BUDGET: Record<string, number> = {
  'shrine-hall': 2000,
  pagoda: 2000,
  inn: 2000,
  dojo: 2000,
  'temple-gate': 2000,
  'castle-turret': 2000,
  'castle-wall': 2000,
  'castle-keep': 2500,
  'merchant-house': 2000,
};
/** Peças que descem abaixo do chão de propósito (m): estacas dentro d'água, roda no canal. */
const SUNK: Record<string, number> = { pier: 3.2, watermill: 1.2, 'bridge-arched': 2.5, 'bridge-flat': 2.5 };
const KEN = 1.82;

/** Altura da primeira coisa sólida abaixo de (x, 30, z). */
function topAt(sim: PlayerSim, x: number, z: number): number {
  const hit = sim.physics.world.castRay(new RAPIER.Ray({ x, y: 30, z }, { x: 0, y: -1, z: 0 }), 60, true);
  return hit ? 30 - hit.timeOfImpact : NaN;
}

/** Chão plano + as colisões pedidas, para a simulação. */
function yard(pieces: { path: string; piece: string; x?: number; z?: number }[]) {
  return PlayerSim.create({
    level: (physics) => {
      physics.addFixedBox(new THREE.Vector3(200, 1, 200), new THREE.Vector3(0, -0.5, 0));
      for (const p of pieces) addCollision(physics, readGlb(p.path), p.piece, p.x ?? 0, p.z ?? 0);
      return { spawn: new THREE.Vector3(0, 0, 30), sync: () => {} };
    },
  });
}

describe('arquivos das construções (gerados por tools/blender/build-*.py)', () => {
  const built = BUILDINGS.filter((name) => glbExists(modelPath(name)));

  it('a casa de fazenda existe', () => {
    expect(built).toContain('house-minka');
  });

  it.each(built)('%s: peças dentro do orçamento, com colisão simples e origem no chão', (name) => {
    const glb = readGlb(modelPath(name));
    const names = nodeNames(glb);
    const pieces = names.filter((n) => !n.endsWith('_col'));
    expect(pieces.length).toBeGreaterThan(0);
    for (const piece of pieces) {
      expect(triangleCount(glb, piece), piece).toBeLessThanOrEqual(BUDGET[name] ?? 1500);
      expect(triangleCount(glb, piece), piece).toBeGreaterThan(8);
      expect(names, `${piece}_col`).toContain(`${piece}_col`);
      expect(triangleCount(glb, `${piece}_col`), `${piece}_col`).toBeLessThanOrEqual(160);
      // A colisão é toda de sólidos convexos (nada de triângulo solto: a Nagi travaria no ar)
      const solids = collisionSolids(glb, piece);
      expect(solids.hulls, `${piece}_col`).toBeGreaterThan(0);
      expect(solids.looseTriangles, `${piece}_col`).toBe(0);
      const box = bounds(glb, piece);
      expect(box.min[1], `${piece}: base no chão`).toBeGreaterThan(-(SUNK[piece] ?? 0.02));
      expect(box.min[1], `${piece}: base no chão`).toBeLessThan(0.05);
      // A origem fica dentro da planta da peça
      expect(box.min[0]).toBeLessThan(0);
      expect(box.max[0]).toBeGreaterThan(0);
      expect(box.min[2]).toBeLessThan(0);
      expect(box.max[2]).toBeGreaterThan(0);
    }
    for (const node of glb.json.nodes) {
      expect(node.translation ?? [0, 0, 0], `${node.name} na origem`).toEqual([0, 0, 0]);
    }
  });

  it.each(built)('%s: só usa os materiais compartilhados, sem textura dentro do arquivo', (name) => {
    const glb = readGlb(modelPath(name));
    expect(glb.json.images ?? []).toHaveLength(0);
    const allowed = [...ARCHITECTURE_MATERIALS, 'col'] as string[];
    for (const m of glb.json.materials) expect(allowed, m.name).toContain(m.name);
    expect(glb.bytes).toBeLessThan(250 * 1024);
  });
});

describe('terrenos da vila (world/village-layout.ts)', () => {
  it('toda peça que o mapa pede existe no arquivo e pisa inteira no chão nivelado do seu terreno', () => {
    for (const site of SITES) {
      for (const p of site.pieces) {
        if (!glbExists(modelPath(p.model))) continue; // construção ainda não gerada
        const glb = readGlb(modelPath(p.model));
        expect(nodeNames(glb), `${site.name}: ${p.model} tem a peça ${p.piece}`).toContain(p.piece);
        if (p.ground) continue; // fica fora do chão nivelado de propósito (barco na areia, píer)
        // Mede a colisão inteira (beiral incluído); 0,9 m de folga porque o beiral pode passar do chão nivelado
        const box = bounds(glb, `${p.piece}_col`);
        const c = Math.abs(Math.cos(p.dyaw ?? 0));
        const s = Math.abs(Math.sin(p.dyaw ?? 0));
        const hx = Math.max(Math.abs(box.min[0]), Math.abs(box.max[0]));
        const hz = Math.max(Math.abs(box.min[2]), Math.abs(box.max[2]));
        const reachX = Math.abs(p.dx ?? 0) + hx * c + hz * s;
        const reachZ = Math.abs(p.dz ?? 0) + hx * s + hz * c;
        expect(reachX, `${site.name}: ${p.piece} em x`).toBeLessThanOrEqual(site.halfX + 0.9);
        expect(reachZ, `${site.name}: ${p.piece} em z`).toBeLessThanOrEqual(site.halfZ + 0.9);
      }
    }
  });
});

describe('casa de fazenda no jogo', () => {
  let sim: PlayerSim;
  const HALF_X = (5 * KEN) / 2;
  const HALF_Z = (3 * KEN) / 2;

  beforeAll(async () => {
    sim = await yard([{ path: modelPath('house-minka'), piece: 'house-minka' }]);
  });

  it.each([
    ['fundos', 0, -9, 0, -1],
    ['frente', -3.6, 9, 0, 1],
    ['lado direito', 9, 0, -1, 0],
    ['lado esquerdo', -9, 0, 1, 0],
  ])('a parede segura a Nagi (%s)', (_side, x, z, mx, my) => {
    sim.placeAt(x, z);
    sim.move(mx, my);
    sim.step(5);
    const f = sim.feet;
    const inside = Math.abs(f.x) < HALF_X - 0.1 && Math.abs(f.z) < HALF_Z - 0.1;
    expect(inside).toBe(false);
    expect(Math.hypot(f.x, f.z)).toBeLessThan(8.5); // chegou até a casa
  });

  it('sobe na varanda pelo degrau de pedra e anda nela sem bater a cabeça no beiral', () => {
    sim.placeAt(1.9, 8);
    sim.move(0, 1);
    sim.step(4);
    expect(sim.feet.y).toBeCloseTo(0.36, 1);
    expect(sim.feet.z).toBeLessThan(HALF_Z + 0.6);
    const x0 = sim.feet.x;
    sim.move(-1, 0);
    sim.step(0.7);
    expect(sim.feet.y).toBeCloseTo(0.36, 1);
    expect(sim.feet.x).toBeLessThan(x0 - 1.0);
  });

  it('o beiral de palha não é borda de pendurar', () => {
    sim.placeAt(0, -8);
    sim.move(0, -1);
    sim.step(0.9);
    sim.press('jump');
    sim.step(1.5);
    expect(sim.player.state).toBe('move');
    expect(sim.feet.y).toBeLessThan(0.3);
  });
});

describe('telhado de telha (folha de teste do kit)', () => {
  let sim: PlayerSim;
  const path = fixturePath('arch-kit-test');
  const HALF_Z = KEN; // peça gable_tiled: 3 x 2 vãos
  const EAVE_Z = HALF_Z + 0.9;
  let lip = 0;

  beforeAll(async () => {
    sim = await yard([{ path, piece: 'gable_tiled' }]);
    sim.placeAt(0, 20);
    lip = topAt(sim, 0, EAVE_Z - 0.3);
  });

  /** Corre até o beiral da frente e pula contra ele, a `distance` metros da borda. */
  function jumpAtEave(x: number, distance = 1.5): void {
    sim.placeAt(x, EAVE_Z + distance + 2.5);
    sim.move(0, 1);
    for (let i = 0; i < 300 && sim.feet.z > EAVE_Z + distance; i++) sim.step(1 / 60);
    sim.press('jump');
    for (let i = 0; i < 72 && sim.player.state !== 'hang'; i++) sim.step(1 / 60);
  }

  it('a aba do beiral fica ao alcance do pulo e deixa passar por baixo', () => {
    expect(lip).toBeGreaterThan(2.3);
    expect(lip).toBeLessThanOrEqual(3.0);
  });

  it('a Nagi passa por baixo do beiral e encosta na parede', () => {
    sim.placeAt(0, EAVE_Z + 3);
    sim.move(0, 1);
    sim.step(4);
    expect(sim.feet.z).toBeLessThan(EAVE_Z - 0.25); // parou na base de pedra, já debaixo do beiral
    expect(sim.feet.z).toBeGreaterThan(HALF_Z);
  });

  it.each([1.0, 1.5, 2.2])('pendura no beiral pulando a %s m da borda', (distance) => {
    jumpAtEave(0.4, distance);
    expect(sim.player.state).toBe('hang');
    expect(sim.feet.y).toBeCloseTo(lip - 1.7, 1);
  });

  it('pendura no beiral, sobe e anda até a cumeeira', () => {
    jumpAtEave(0.4);
    expect(sim.player.state).toBe('hang');
    sim.move(0, 0);
    sim.press('jump');
    sim.step(0.9);
    expect(sim.player.state).toBe('move');
    expect(sim.feet.y).toBeCloseTo(lip, 1);

    sim.move(0, 1);
    let top = 0;
    for (let i = 0; i < 150; i++) {
      sim.step(1 / 60);
      top = Math.max(top, sim.feet.y);
      expect(sim.player.grounded).toBe(true); // anda no telhado, sem escorregar nem cair
    }
    expect(top).toBeGreaterThan(lip + 1.0); // subiu a água até a cumeeira
    expect(sim.feet.z).toBeLessThan(0); // e passou para o outro lado
  });

  it('anda de lado pendurada no beiral', () => {
    jumpAtEave(-0.5);
    expect(sim.player.state).toBe('hang');
    const x0 = sim.feet.x;
    sim.move(-1, 0);
    sim.step(1);
    expect(sim.player.state).toBe('hang');
    expect(Math.abs(sim.feet.x - x0)).toBeGreaterThan(0.6);
    sim.move(0, 0);
    sim.press('crouch');
    sim.step(1);
    expect(sim.feet.y).toBeLessThan(0.1);
  });
});

/**
 * Sobe `tiers` beirais seguidos pelo lado dado (eixo e sinal), partindo do chão a 9 m do centro.
 * Devolve a altura dos pés em cima de cada beiral. `edge` = meia largura do primeiro beiral.
 */
function climbEaves(sim: PlayerSim, axis: 'x' | 'z', sign: number, off: number, edge: number, tiers: number): number[] {
  const toward = (): void => (axis === 'x' ? sim.move(-sign, 0) : sim.move(0, sign));
  const dist = (): number => (axis === 'x' ? sim.feet.x : sim.feet.z) * sign;
  if (axis === 'x') sim.placeAt(sign * (edge + 5), off);
  else sim.placeAt(off, sign * (edge + 5));
  const heights: number[] = [];
  for (let tier = 0; tier < tiers; tier++) {
    toward();
    // 1º beiral: corre e pula a 1,2 m da borda. Os outros: pula logo depois de subir na aba.
    if (tier === 0) for (let i = 0; i < 600 && dist() > edge + 1.2; i++) sim.step(1 / 60);
    sim.press('jump');
    for (let i = 0; i < 90 && sim.player.state !== 'hang'; i++) sim.step(1 / 60);
    expect(sim.player.state, `beiral ${tier + 1}, alturas até aqui ${heights}`).toBe('hang');
    sim.move(0, 0);
    sim.press('jump');
    sim.step(0.9);
    expect(sim.player.state, `em cima do beiral ${tier + 1}`).toBe('move');
    heights.push(sim.feet.y);
  }
  return heights;
}

describe.skipIf(!glbExists(modelPath('pagoda')))('pagode no jogo', () => {
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('pagoda'), piece: 'pagoda' }]);
    sim.step(1 / 60);
  });

  it.each([
    ['direita', 'x', 1, 0.7],
    ['esquerda', 'x', -1, -1.1],
    ['fundos', 'z', -1, 0.6],
    ['frente, fora da escada', 'z', 1, 1.7],
    ['frente, pela escada', 'z', 1, 0.3],
  ] as const)('sobe os três telhados, de beiral em beiral, pelo lado: %s', (_side, axis, sign, off) => {
    const heights = climbEaves(sim, axis, sign, off, 4.18, 3); // 4,18 = meia largura do 1º beiral
    expect(heights[0]).toBeGreaterThan(2.3);
    expect(heights[0]).toBeLessThan(3.05);
    expect(heights[1] - heights[0]).toBeGreaterThan(1.7);
    expect(heights[2] - heights[1]).toBeGreaterThan(1.7);
    expect(heights[2]).toBeGreaterThan(7);
  });

  it('anda em cima do pódio, debaixo do beiral, e as paredes seguram', () => {
    sim.placeAt(0, 9);
    sim.move(0, 1);
    sim.step(4);
    expect(sim.feet.y).toBeCloseTo(0.6, 1);
    expect(sim.feet.z).toBeGreaterThan(1.5); // parou na parede, não atravessou
    expect(sim.feet.z).toBeLessThan(3.4);
    sim.move(-1, 0);
    sim.step(0.6);
    expect(sim.feet.y).toBeCloseTo(0.6, 1);
    expect(sim.feet.x).toBeLessThan(-1.5);
  });
});

describe.skipIf(!glbExists(modelPath('shrine-hall')))('salão do santuário no jogo', () => {
  const HALF_X = (5 * KEN) / 2;
  const HALF_Z = (3 * KEN) / 2;
  const VERANDA = 1.25;
  const EAVE = 1.4;
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('shrine-hall'), piece: 'shrine-hall' }]);
    sim.step(1 / 60);
  });

  it('sobe a escadaria, para na caixa de oferendas e dá a volta pela varanda, debaixo do beiral', () => {
    sim.placeAt(0, 9);
    sim.move(0, 1);
    sim.step(4);
    expect(sim.feet.y).toBeCloseTo(0.6, 1);
    expect(sim.feet.z).toBeLessThan(HALF_Z + VERANDA);
    expect(sim.feet.z).toBeGreaterThan(HALF_Z + 0.48); // a caixa segura
    sim.move(-1, 0); // pela frente até o canto: o guarda-corpo segura
    sim.step(2.5);
    expect(sim.feet.y).toBeCloseTo(0.6, 1);
    expect(sim.feet.x).toBeLessThan(-HALF_X - 0.3);
    expect(sim.feet.x).toBeGreaterThan(-HALF_X - VERANDA);
    sim.move(0, 1); // pela lateral até os fundos
    sim.step(3);
    expect(sim.feet.y).toBeCloseTo(0.6, 1);
    expect(sim.feet.z).toBeLessThan(-HALF_Z - 0.3);
    expect(sim.feet.z).toBeGreaterThan(-HALF_Z - VERANDA);
  });

  it.each([
    ['direita', 'x', 1, 0.5, HALF_X + EAVE],
    ['esquerda', 'x', -1, -0.8, HALF_X + EAVE],
    ['fundos', 'z', -1, 1.2, HALF_Z + EAVE],
    ['frente, ao lado da escadaria', 'z', 1, 3.6, HALF_Z + EAVE],
  ] as const)('do chão, pendura no beiral e sobe no telhado pelo lado: %s', (_side, axis, sign, off, edge) => {
    const [lip] = climbEaves(sim, axis, sign, off, edge, 1);
    expect(lip).toBeGreaterThan(2.3);
    expect(lip).toBeLessThan(3.05);
    // de cima do beiral, anda telhado acima
    if (axis === 'x') sim.move(-sign, 0);
    else sim.move(0, sign);
    let top = lip;
    for (let i = 0; i < 240; i++) {
      sim.step(1 / 60);
      top = Math.max(top, sim.feet.y);
    }
    // Pela frente e pelos fundos chega à cumeeira; pelas laterais para no pé da empena (irimoya)
    expect(top).toBeGreaterThan(axis === 'z' ? lip + 2.0 : lip + 0.5);
  });
});

describe.skipIf(!glbExists(modelPath('gate-wall')))('portão e muro no jogo', () => {
  // Montagem como na vila: portão no meio, um módulo de muro e um pilar de canto de cada lado
  const WALL_X = 2.5 * KEN;
  const CORNER_X = 3.5 * KEN + 0.03;
  let sim: PlayerSim;
  beforeAll(async () => {
    const path = modelPath('gate-wall');
    sim = await yard([
      { path, piece: 'gate' },
      ...[-1, 1].flatMap((side) => [
        { path, piece: 'wall', x: side * WALL_X },
        { path, piece: 'wall-corner', x: side * CORNER_X },
      ]),
    ]);
    sim.step(1 / 60);
  });

  it.each([0, 0.9, -0.9])('atravessa o portão nos dois sentidos (x = %s)', (x) => {
    sim.placeAt(x, 6);
    sim.move(0, 1);
    sim.step(3);
    expect(sim.feet.z).toBeLessThan(-4);
    sim.move(0, -1);
    sim.step(3);
    expect(sim.feet.z).toBeGreaterThan(4);
    expect(sim.feet.y).toBeLessThan(0.1);
  });

  it('o muro e o pilar de canto seguram, sem fresta entre as peças', () => {
    for (let x = 2.0; x <= CORNER_X + 0.4; x += 0.35) {
      for (const side of [-1, 1]) {
        sim.placeAt(side * x, 5);
        sim.move(0, 1);
        sim.step(2.5);
        expect(sim.feet.z, `x = ${(side * x).toFixed(2)}`).toBeGreaterThan(0.3);
      }
    }
  });

  it('do chão, pendura no topo do muro, sobe e anda por cima dele até o pilar de canto', () => {
    const [top] = climbEaves(sim, 'z', 1, WALL_X, 0.45, 1);
    expect(top).toBeGreaterThan(2.1);
    expect(top).toBeLessThan(2.5);
    sim.move(1, 0);
    for (let i = 0; i < 180 && sim.feet.x < CORNER_X - 0.1; i++) sim.step(1 / 60);
    expect(sim.feet.x).toBeGreaterThan(CORNER_X - 0.15);
    expect(sim.feet.y).toBeGreaterThan(top + 0.2); // subiu no pilar de canto (degrau de 0,32 m)
  });
});

describe.skipIf(!glbExists(modelPath('storehouse-kura')))('armazém no jogo', () => {
  let sim: PlayerSim;
  let box: { min: number[]; max: number[] };
  beforeAll(async () => {
    const glb = readGlb(modelPath('storehouse-kura'));
    box = bounds(glb, 'storehouse-kura_col');
    sim = await yard([{ path: modelPath('storehouse-kura'), piece: 'storehouse-kura' }]);
    sim.step(1 / 60);
  });

  it('as paredes seguram pelos quatro lados', () => {
    for (const [x, z, mx, my] of [[0, 9, 0, 1], [0, -9, 0, -1], [-9, 0, 1, 0], [10, -2.2, -1, 0]] as const) {
      sim.placeAt(x, z);
      sim.move(mx, my);
      sim.step(4);
      const inside = Math.abs(sim.feet.x) < 1.5 && Math.abs(sim.feet.z) < 2.4;
      expect(inside, `entrou vindo de (${x}, ${z}): parou em ${sim.feet.x.toFixed(2)}, ${sim.feet.z.toFixed(2)}`).toBe(false);
    }
  });

  it('sobe pelo telheiro da lateral: chão, telheiro, beiral do telhado e cumeeira', () => {
    const heights = climbEaves(sim, 'x', 1, 0, box.max[0], 2);
    expect(heights[0]).toBeGreaterThan(2.1);
    expect(heights[0]).toBeLessThan(2.8);
    expect(heights[1]).toBeGreaterThan(4.6);
    sim.move(-1, 0);
    let top = heights[1];
    for (let i = 0; i < 120; i++) {
      sim.step(1 / 60);
      top = Math.max(top, sim.feet.y);
    }
    expect(top).toBeGreaterThan(5.8);
  });
});

describe.skipIf(!glbExists(modelPath('watchtower')))('torre de vigia no jogo', () => {
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('watchtower'), piece: 'watchtower' }]);
    sim.step(1 / 60);
  });

  /** Pula empurrando (mx, my), pendura e sobe. Devolve a altura dos pés no fim. */
  function hop(mx: number, my: number): number {
    sim.move(mx, my);
    sim.press('jump');
    for (let i = 0; i < 90 && sim.player.state !== 'hang'; i++) sim.step(1 / 60);
    expect(sim.player.state).toBe('hang');
    sim.move(0, 0);
    sim.press('jump');
    sim.step(1.0);
    return sim.feet.y;
  }

  /** Anda devagar até (x, z), no nível em que está. */
  function walkTo(x: number, z: number): void {
    sim.input.walk = true;
    for (let i = 0; i < 240; i++) {
      const dx = x - sim.feet.x;
      const dz = z - sim.feet.z;
      const d = Math.hypot(dx, dz);
      if (d < 0.08) break;
      sim.move(dx / d, -dz / d);
      sim.step(1 / 60);
    }
    sim.input.walk = false;
    sim.move(0, 0);
    sim.step(0.3);
  }

  it.each([[6, 0, -1, 0], [-6, 0.5, 1, 0], [0.5, 6, 0, 1], [-0.6, -6, 0, -1]])(
    'passa por baixo da torre, de lado a lado (de %s, %s)',
    (x, z, mx, my) => {
      sim.placeAt(x, z);
      sim.move(mx, my);
      sim.step(3.5);
      expect(Math.hypot(sim.feet.x - x, sim.feet.z - z)).toBeGreaterThan(9);
    },
  );

  it.each([0.3, 0.7, 1.0])('sobe de patamar em patamar até a plataforma (z = %s) e o guarda-corpo segura', (z0) => {
    sim.placeAt(0.75, z0);
    expect(hop(-1, 0)).toBeCloseTo(2.7, 1); // chão -> patamar 1
    walkTo(-0.55, z0);
    expect(hop(1, 0)).toBeCloseTo(4.45, 1); // patamar 1 -> patamar 2
    walkTo(0.6, Math.max(z0, 0.45));
    expect(hop(-1, 0)).toBeCloseTo(6.2, 1); // patamar 2 -> plataforma
    walkTo(-0.8, -0.8);
    expect(sim.feet.y).toBeCloseTo(6.2, 1);
    sim.move(-1, 0);
    sim.step(2);
    expect(sim.feet.y).toBeCloseTo(6.2, 1);
    sim.move(0, 0);
  });
});

describe.skipIf(!glbExists(modelPath('workshop')))('oficina no jogo', () => {
  const HALF_X = 2 * KEN;
  const HALF_Z = 1.5 * KEN;
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('workshop'), piece: 'workshop' }]);
    sim.step(1 / 60);
  });

  it.each([-2.73, -0.91, 0.91, 2.73])('entra andando pela frente aberta (vão em x = %s) e sai de novo', (x) => {
    sim.placeAt(x, 8);
    sim.move(0, 1);
    sim.step(2.2);
    expect(sim.feet.z).toBeLessThan(HALF_Z - 0.5); // está lá dentro
    expect(sim.feet.z).toBeGreaterThan(-HALF_Z); // e a parede do fundo (ou um móvel) segura
    expect(sim.feet.y).toBeLessThan(0.1);
    sim.move(0, -1);
    sim.step(2.5);
    expect(sim.feet.z).toBeGreaterThan(HALF_Z + 1);
  });

  it('as três paredes seguram por fora', () => {
    for (const [x, z, mx, my] of [[0, -9, 0, -1], [2, -9, 0, -1], [-10, 0.5, 1, 0], [10, 0, -1, 0], [10, -1.5, -1, 0]] as const) {
      sim.placeAt(x, z);
      sim.move(mx, my);
      sim.step(4);
      const inside = Math.abs(sim.feet.x) < HALF_X - 0.2 && Math.abs(sim.feet.z) < HALF_Z - 0.2;
      expect(inside, `entrou vindo de (${x}, ${z}): parou em ${sim.feet.x.toFixed(2)}, ${sim.feet.z.toFixed(2)}`).toBe(false);
    }
  });

  it.each([
    ['frente', 1, 0.9],
    ['fundos', -1, -1.5],
  ] as const)('do chão, pendura no beiral de tábuas e anda até a cumeeira: %s', (_side, sign, off) => {
    const [lip] = climbEaves(sim, 'z', sign, off, HALF_Z + 0.8, 1);
    expect(lip).toBeGreaterThan(2.3);
    expect(lip).toBeLessThan(3.05);
    sim.move(0, sign);
    let top = lip;
    for (let i = 0; i < 200; i++) {
      sim.step(1 / 60);
      top = Math.max(top, sim.feet.y);
    }
    expect(top).toBeGreaterThan(lip + 1.0);
  });
});

describe.skipIf(!glbExists(modelPath('fence')))('cerca de bambu no jogo', () => {
  // Montagem como na frente das casas: mourão, módulo, porteira, módulo, mourão
  const MODULE = 2 * KEN;
  let sim: PlayerSim;
  beforeAll(async () => {
    const path = modelPath('fence');
    sim = await yard([
      { path, piece: 'fence', x: -MODULE },
      { path, piece: 'fence-gate' },
      { path, piece: 'fence', x: MODULE },
      { path, piece: 'fence-post', x: -1.5 * MODULE },
      { path, piece: 'fence-post', x: 1.5 * MODULE },
    ]);
    sim.step(1 / 60);
  });

  it('a cerca segura quem anda contra ela, dos dois lados, sem fresta nas emendas', () => {
    for (let x = 1.0; x <= 1.5 * MODULE; x += 0.3) {
      for (const sx of [-1, 1]) {
        for (const side of [-1, 1]) {
          sim.placeAt(sx * x, side * 4);
          sim.move(0, side);
          sim.step(2.5);
          expect(sim.feet.z * side, `x = ${(sx * x).toFixed(2)}, lado ${side}`).toBeGreaterThan(0.2);
        }
      }
    }
  });

  it.each([0, 0.3, -0.3])('atravessa a porteira nos dois sentidos (x = %s)', (x) => {
    sim.placeAt(x, 5);
    sim.move(0, 1);
    sim.step(2.5);
    expect(sim.feet.z).toBeLessThan(-3);
    sim.move(0, -1);
    sim.step(2.5);
    expect(sim.feet.z).toBeGreaterThan(3);
  });

  it.each([-MODULE, MODULE - 0.9])('correndo, pula por cima da cerca (x = %s)', (x) => {
    sim.placeAt(x, 6);
    sim.move(0, 1);
    for (let i = 0; i < 300 && sim.feet.z > 1.0; i++) sim.step(1 / 60);
    sim.press('jump');
    sim.step(1.5);
    expect(sim.feet.z).toBeLessThan(-1.5);
    expect(sim.feet.y).toBeLessThan(0.1);
  });
});

describe.skipIf(!glbExists(modelPath('well')))('poço no jogo', () => {
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('well'), piece: 'well' }]);
    sim.step(1 / 60);
  });

  it('a boca de pedra segura de todos os lados e ela não bate a cabeça no telhadinho', () => {
    for (let a = 0; a < 360; a += 30) {
      const dx = Math.sin((a * Math.PI) / 180);
      const dz = Math.cos((a * Math.PI) / 180);
      sim.placeAt(dx * 6, dz * 6);
      sim.move(-dx, dz);
      let r = Infinity; // o mais perto do centro que ela chegou (numa quina da boca ela desliza e passa ao lado)
      for (let i = 0; i < 180; i++) {
        sim.step(1 / 60);
        r = Math.min(r, Math.hypot(sim.feet.x, sim.feet.z));
        expect(sim.feet.y).toBeLessThan(0.1);
      }
      expect(r, `vindo de ${a}°`).toBeGreaterThan(0.9);
      expect(r, `vindo de ${a}°`).toBeLessThan(2.2); // chegou perto: nada a segurou antes
    }
  });

  it('do chão, pendura no beiral do telhadinho e sobe', () => {
    const glb = readGlb(modelPath('well'));
    const [lip] = climbEaves(sim, 'z', 1, 0.3, bounds(glb, 'well_col').max[2], 1);
    expect(lip).toBeGreaterThan(2.2);
    expect(lip).toBeLessThan(2.8);
  });
});

describe.skipIf(!glbExists(modelPath('bell-tower')))('torre do sino no jogo', () => {
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('bell-tower'), piece: 'bell-tower' }]);
    sim.step(1 / 60);
  });

  it('sobe a escada até o pódio e o sino segura', () => {
    sim.placeAt(0, 9);
    sim.move(0, 1);
    sim.step(4);
    expect(sim.feet.y).toBeCloseTo(0.9, 1);
    expect(sim.feet.z).toBeGreaterThan(0.7); // parou no sino
    expect(sim.feet.z).toBeLessThan(1.6);
  });

  it('passa pelo pódio entre os pilares, ao lado do sino, e desce do outro lado', () => {
    sim.placeAt(0.5, 9);
    sim.move(0, 1); // pela escada (2 m de largura) até o patamar
    for (let i = 0; i < 600 && sim.feet.z > 2.9; i++) sim.step(1 / 60);
    sim.input.walk = true;
    sim.move(1, 0); // um passo para o lado: o corredor entre o sino e o pilar tem 0,9 m
    for (let i = 0; i < 240 && sim.feet.x < 0.88; i++) sim.step(1 / 60);
    sim.input.walk = false;
    sim.move(0, 1);
    sim.step(3);
    expect(sim.feet.z).toBeLessThan(-3);
  });

  it('do patamar da escada, pendura no beiral, sobe e anda até a cumeeira', () => {
    sim.placeAt(0, 9);
    sim.input.walk = true;
    sim.move(0, 1);
    for (let i = 0; i < 600 && sim.feet.z > 3.05; i++) sim.step(1 / 60);
    sim.input.walk = false;
    sim.move(0, 0);
    sim.step(0.3);
    expect(sim.feet.y).toBeCloseTo(0.9, 1);
    sim.move(0, 1);
    sim.press('jump');
    for (let i = 0; i < 90 && sim.player.state !== 'hang'; i++) sim.step(1 / 60);
    expect(sim.player.state).toBe('hang');
    sim.move(0, 0);
    sim.press('jump');
    sim.step(1.0);
    const lip = sim.feet.y;
    expect(lip - 0.9).toBeGreaterThan(1.7); // a aba fica na faixa de pendurar, medida do pódio
    expect(lip - 0.9).toBeLessThan(3.05);
    sim.move(0, 1);
    let top = lip;
    for (let i = 0; i < 240; i++) {
      sim.step(1 / 60);
      top = Math.max(top, sim.feet.y);
    }
    expect(top).toBeGreaterThan(lip + 1.0);
  });
});

describe.skipIf(!glbExists(modelPath('torii')))('torii no jogo', () => {
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('torii'), piece: 'torii' }]);
    sim.step(1 / 60);
  });

  it.each([0, 1.0, -1.0])('atravessa o torii nos dois sentidos, sem desviar (x = %s)', (x) => {
    sim.placeAt(x, 6);
    sim.move(0, 1);
    sim.step(3);
    expect(sim.feet.z).toBeLessThan(-4);
    expect(sim.feet.x).toBeCloseTo(x, 1);
    sim.move(0, -1);
    sim.step(3);
    expect(sim.feet.z).toBeGreaterThan(4);
    expect(sim.feet.y).toBeLessThan(0.1);
  });

  it.each([1.8, -1.8])('o pilar segura (x = %s) e pular debaixo das travessas não pendura em nada', (x) => {
    sim.placeAt(x, 5);
    sim.move(0, 1);
    sim.step(2.5);
    expect(sim.feet.z).toBeGreaterThan(0.4);
    sim.placeAt(0, 2);
    sim.move(0, 1);
    sim.press('jump');
    sim.step(1.5);
    expect(sim.player.state).toBe('move');
    expect(sim.feet.y).toBeLessThan(0.1);
  });
});

describe.skipIf(!glbExists(modelPath('stone-lantern')))('lanterna de pedra no jogo', () => {
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('stone-lantern'), piece: 'stone-lantern' }]);
    sim.step(1 / 60);
  });

  it('segura de todos os lados e ela não sobe nem se pendura pulando contra ela', () => {
    // de frente para cada face do hexágono (numa quina ela desliza e passa ao lado)
    for (let a = 0; a < 360; a += 60) {
      const dx = Math.sin((a * Math.PI) / 180);
      const dz = Math.cos((a * Math.PI) / 180);
      sim.placeAt(dx * 5, dz * 5);
      sim.move(-dx, dz);
      sim.step(2.5);
      expect(Math.hypot(sim.feet.x, sim.feet.z), `vindo de ${a}°`).toBeGreaterThan(0.6);
      expect(Math.hypot(sim.feet.x, sim.feet.z), `vindo de ${a}°`).toBeLessThan(1.2);
      sim.press('jump');
      sim.step(1.5);
      expect(sim.player.state, `pulo de ${a}°`).toBe('move');
      expect(sim.feet.y, `pulo de ${a}°`).toBeLessThan(0.1);
    }
  });
});

describe.skipIf(!glbExists(modelPath('house-chief')))('casa do chefe no jogo', () => {
  // Corpo de 7 x 4 vãos, 0,4 m à frente da origem (a ala da cozinha fica nos fundos); beiral de 1,2 m
  const HALF_X = 3.5 * KEN;
  const FRONT = 0.4 + 2 * KEN;
  const BACK = 2 * KEN - 0.4;
  const EAVE = 1.2;
  let sim: PlayerSim;
  beforeAll(async () => {
    sim = await yard([{ path: modelPath('house-chief'), piece: 'house-chief' }]);
    sim.step(1 / 60);
  });

  it('as paredes seguram pelos quatro lados', () => {
    for (const [x, z, mx, my] of [[3, 12, 0, 1], [-3.6, 12, 0, 1], [-3, -12, 0, -1], [2.7, -12, 0, -1], [-12, 0, 1, 0], [12, 1, -1, 0]] as const) {
      sim.placeAt(x, z);
      sim.move(mx, my);
      sim.step(4);
      const inside = Math.abs(sim.feet.x) < HALF_X - 0.2 && sim.feet.z < FRONT - 0.2 && sim.feet.z > -BACK + 0.2;
      expect(inside, `entrou vindo de (${x}, ${z}): parou em ${sim.feet.x.toFixed(2)}, ${sim.feet.z.toFixed(2)}`).toBe(false);
    }
  });

  it('passa por baixo do alpendre até a porta da entrada', () => {
    sim.placeAt(-3.64, 12);
    sim.move(0, 1);
    sim.step(4);
    expect(sim.feet.z).toBeLessThan(FRONT + 0.8); // chegou à porta, debaixo do telhadinho
    expect(sim.feet.z).toBeGreaterThan(FRONT);
  });

  it.each([
    ['frente, na varanda dos shoji', 1, 3, FRONT + EAVE],
    ['fundos', -1, -3, BACK + EAVE],
  ] as const)('do chão, pendura no beiral e anda até a cumeeira: %s', (_side, sign, off, edge) => {
    const [lip] = climbEaves(sim, 'z', sign, off, edge, 1);
    expect(lip).toBeGreaterThan(2.3);
    expect(lip).toBeLessThan(3.05);
    sim.move(0, sign);
    let top = lip;
    for (let i = 0; i < 300; i++) {
      sim.step(1 / 60);
      top = Math.max(top, sim.feet.y);
    }
    expect(top).toBeGreaterThan(5.0);
  });
});

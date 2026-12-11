import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { QUALITY_SPECS, QualityGovernor, guessLevel, resolveGraphics } from '../src/core/quality';
import { createDefaults, type QualityLevel } from '../src/core/settings';
import { boundInstances, groupByBlock, hideBeyond } from '../src/world/instance-blocks';

/** Roda o governador por `seconds` num aparelho de mentira: `frame` diz quanto dura o quadro em cada estado. */
function run(gov: QualityGovernor, seconds: number, frame: (level: QualityLevel, pixels: number) => number): number {
  let changes = 0;
  for (let t = 0; t < seconds; ) {
    const dt = frame(gov.level, QUALITY_SPECS[gov.level].resolution * gov.scale);
    if (gov.sample(dt)) changes++;
    t += dt;
  }
  return changes;
}

const FAST = 1 / 60;

describe('palpite do nível pelo aparelho', () => {
  it('computador comum abre no alto', () => {
    expect(guessLevel({ memory: 16, cores: 10, coarse: false, gpu: 'ANGLE (Apple, Apple M2, OpenGL 4.1)' })).toBe('high');
    expect(guessLevel({})).toBe('high');
  });

  it('celular e aparelho modesto abrem no médio', () => {
    expect(guessLevel({ coarse: true, cores: 8 })).toBe('medium');
    expect(guessLevel({ memory: 4, cores: 8 })).toBe('medium');
    expect(guessLevel({ memory: 8, cores: 8, gpu: 'ANGLE (Intel, Intel(R) UHD Graphics 620)' })).toBe('medium');
  });

  it('pouca memória ou render por software abrem no baixo', () => {
    expect(guessLevel({ memory: 2, cores: 4 })).toBe('low');
    expect(guessLevel({ memory: 16, cores: 16, gpu: 'Google SwiftShader' })).toBe('low');
  });
});

describe('perfil gráfico que vale', () => {
  const base = createDefaults(2).graphics;

  it('nível fixo vem da tabela, com a resolução do aparelho', () => {
    const low = resolveGraphics({ ...base, quality: 'low' }, 1, 2);
    expect(low).toMatchObject({ resolution: 1, shadows: 'off', grass: 'low', treeShadows: false });
    const high = resolveGraphics({ ...base, quality: 'high' }, 0.6, 2);
    // A resolução dinâmica só entra no automático
    expect(high).toMatchObject({ resolution: 2, shadows: 'high', grass: 'high', treeShadows: true, viewDistance: 1 });
  });

  it('no automático usa o nível atual e a resolução dinâmica', () => {
    const g = resolveGraphics({ ...base, quality: 'auto', autoLevel: 'medium' }, 0.8, 2);
    expect(g.shadows).toBe('low');
    expect(g.resolution).toBeCloseTo(2 * 0.75 * 0.8);
    expect(resolveGraphics({ ...base, quality: 'auto', autoLevel: 'low' }, 0.6, 1).resolution).toBeCloseTo(0.3);
  });

  it('na personalizada valem as opções ajustadas à mão', () => {
    const g = resolveGraphics({ ...base, quality: 'custom', resolution: 0.4, shadows: 'off', grass: 'off', viewDistance: 1.5 }, 0.6, 2);
    expect(g).toMatchObject({ resolution: 0.4, shadows: 'off', grass: 'off', viewDistance: 1.5, treeShadows: false });
  });
});

describe('qualidade automática', () => {
  it('aparelho folgado fica no alto, em resolução cheia, sem mexer em nada', () => {
    const gov = new QualityGovernor('high');
    expect(run(gov, 60, () => FAST)).toBe(0);
    expect([gov.level, gov.scale]).toEqual(['high', 1]);
  });

  it('quadro lento: desce a resolução antes de descer de nível', () => {
    const gov = new QualityGovernor('high');
    // Só a resolução pesa: abaixo de 80% dela o quadro cabe
    run(gov, 6, (_level, pixels) => (pixels > 0.8 ? 1 / 45 : FAST));
    expect(gov.level).toBe('high');
    expect(gov.scale).toBeLessThanOrEqual(0.8);
    expect(gov.scale).toBeGreaterThanOrEqual(0.7);
  });

  it('no piso da resolução e ainda lento, desce de nível', () => {
    const gov = new QualityGovernor('high');
    // O alto não cabe em resolução nenhuma; o médio cabe
    run(gov, 20, (level, pixels) => (level === 'high' ? 1 / 30 / (0.5 + 0.5 * pixels) / 1.6 : FAST));
    expect(gov.level).toBe('medium');
  });

  it('com folga, sobe aos poucos até o alto', () => {
    const gov = new QualityGovernor('low');
    run(gov, 200, () => FAST);
    expect([gov.level, gov.scale]).toEqual(['high', 1]);
  });

  it('subida que não cabe é desfeita, e as tentativas vão rareando', () => {
    const gov = new QualityGovernor('medium');
    const heavy = (level: QualityLevel): number => (level === 'high' ? 1 / 35 : FAST);
    run(gov, 60, heavy);
    expect(gov.level).toBe('medium');
    // Primeiro minuto: tenta aos 20 s e de novo 40 s depois; no resto de 10 min, só mais três
    const early = run(gov, 60, heavy);
    const late = run(gov, 480, heavy);
    expect(gov.level).toBe('medium');
    expect(early).toBeLessThanOrEqual(4);
    expect(late).toBeLessThanOrEqual(6);
  });

  it('engasgo isolado e o silêncio depois de uma troca de mapa não contam', () => {
    const gov = new QualityGovernor('high');
    let n = 0;
    expect(run(gov, 30, () => (n++ % 40 === 0 ? 0.25 : FAST))).toBe(0);
    gov.hold(2);
    expect(run(gov, 1.5, () => 1 / 20)).toBe(0);
    expect(gov.scale).toBe(1);
  });

  it('se descer não melhora nada (navegador preso em 30 fps), devolve o que tirou', () => {
    const gov = new QualityGovernor('high');
    run(gov, 60, () => 1 / 30);
    expect([gov.level, gov.scale]).toEqual(['high', 1]);
    expect(gov.target).toBeCloseTo(30, 0);
    // O limite sai: a meta volta para 60
    run(gov, 5, () => FAST);
    expect(gov.target).toBeCloseTo(60, 0);
  });

  it('aparelho muito lento também é ajustado (quadros longos seguidos não são engasgo)', () => {
    const gov = new QualityGovernor('high');
    run(gov, 30, (level, pixels) => (level === 'low' ? FAST : 0.22 * pixels + 0.05));
    expect(gov.level).toBe('low');
  });
});

describe('blocos de instâncias', () => {
  it('nenhum ponto se perde nem se repete, e cada bloco cabe no seu quadrado', () => {
    const spots = Array.from({ length: 500 }, (_, i) => ({ x: ((i * 37) % 256) - 128, z: ((i * 91) % 256) - 128 }));
    const blocks = groupByBlock(spots, 64);
    expect(blocks.flat()).toHaveLength(500);
    expect(new Set(blocks.flat()).size).toBe(500);
    expect(blocks.length).toBeLessThanOrEqual(16);
    for (const block of blocks) {
      expect(Math.max(...block.map((s) => s.x)) - Math.min(...block.map((s) => s.x))).toBeLessThan(64);
      expect(Math.max(...block.map((s) => s.z)) - Math.min(...block.map((s) => s.z))).toBeLessThan(64);
    }
  });

  it('o contorno cobre as instâncias com a folga, e o bloco além da névoa some', () => {
    const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial(), 2);
    mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(100, 0, 0));
    mesh.setMatrixAt(1, new THREE.Matrix4().makeTranslation(110, 0, 0));
    boundInstances(mesh, 3);
    expect(mesh.boundingSphere!.center.x).toBeCloseTo(105);
    expect(mesh.boundingSphere!.radius).toBeGreaterThan(5 + 3);
    hideBeyond([mesh], new THREE.Vector3(0, 0, 0), 80);
    expect(mesh.visible).toBe(false);
    hideBeyond([mesh], new THREE.Vector3(0, 0, 0), 100);
    expect(mesh.visible).toBe(true);
  });
});

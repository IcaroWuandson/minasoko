import { beforeAll, describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { BIPED_BONES } from '../src/characters/figure';
import { Physics } from '../src/core/physics';
import { Enemies } from '../src/enemies';
import { gateSiteOf } from '../src/world/gates';
import { MAPS } from '../src/world/maps';
import { MINASOKO } from '../src/world/maps/minasoko';
import { fromSite } from '../src/world/village-layout';
import { buildWorldGround, groundObstacles, waterDepth } from '../src/world/world-level';
import { ACTS, VILLAGER_ACTS, VILLAGER_KINDS, VILLAGER_KIND_IDS, Villagers, hoeLift, type Villager, type VillagerAct, type VillagerWorld } from '../src/villagers';
import { bounds, glbExists, modelPath, readGlb, triangleCount } from './support/glb';

// Modelos dos aldeões (tools/blender/build-villager-*.py)
describe.each(VILLAGER_KIND_IDS)('%s.glb', (id) => {
  const kind = VILLAGER_KINDS[id];
  const path = modelPath(id);
  const glb = glbExists(path) ? readGlb(path) : null;
  const bones = kind.skeleton.bones;

  it.skipIf(!glb)('cabe no orçamento de NPC: 1.500 a 2.500 triângulos, um material, textura de 256 px, sem animação', () => {
    expect(triangleCount(glb!, id)).toBeGreaterThanOrEqual(kind.budget[0]);
    expect(triangleCount(glb!, id)).toBeLessThanOrEqual(kind.budget[1]);
    expect(glb!.bytes).toBeLessThan(260 * 1024);
    expect(glb!.json.materials).toHaveLength(1);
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

  it('tem os ossos que a pose usa e as medidas que o jogo lê', () => {
    const names = bones.map((b) => b.name);
    for (const name of BIPED_BONES) expect(names).toContain(name);
    const m = kind.skeleton.measures;
    expect(m.body).toBeGreaterThan(1.45);
    expect(m.body).toBeLessThan(1.75);
    expect(m.grip).toBeGreaterThan(0.04);
    expect(m.shoulder).toBeGreaterThan(0.12);
  });
});

describe('trabalhos', () => {
  it('cada um tem tempos de trabalho e descanso, e só carregar e passear saem do lugar', () => {
    for (const act of VILLAGER_ACTS) {
      expect(ACTS[act].work[1]).toBeGreaterThanOrEqual(ACTS[act].work[0]);
      expect(ACTS[act].rest[0]).toBeGreaterThan(0);
    }
    expect(VILLAGER_ACTS.filter((a) => ACTS[a].walks)).toEqual(['carry', 'stroll']);
  });

  it('a enxada sobe, desce de uma vez e fica no chão, sem salto entre um golpe e outro', () => {
    let before = hoeLift(0);
    let top = 0;
    for (let t = 0; t < 8; t += 1 / 60) {
      const lift = hoeLift(t);
      expect(Math.abs(lift - before)).toBeLessThan(0.2);
      top = Math.max(top, lift);
      before = lift;
    }
    expect(top).toBeGreaterThan(0.99);
    expect(hoeLift(2.6 * 0.8)).toBe(0);
  });
});

describe.each(Object.values(MAPS).filter((def) => def !== MINASOKO))('aldeões de $name', (def) => {
  it('ainda não há: o mapa não descreve nenhum', async () => {
    expect(def.villagers ?? []).toHaveLength(0);
  });
});

describe('aldeões de Minasoko', () => {
  const def = MINASOKO;
  let world: VillagerWorld;
  let villagers: Villagers;
  let enemies: Enemies;
  let time = 0;
  const of = (act: VillagerAct): Villager[] => villagers.villagers.filter((v) => v.post.def.act === act);
  const make = (): Villagers => new Villagers({}, world);

  beforeAll(async () => {
    const physics = await Physics.create();
    const ground = buildWorldGround(physics, def);
    const base = {
      terrain: ground.terrain,
      waterDepth: (x: number, y: number, z: number) => waterDepth(def.waters, ground.waterMasks, ground.terrain, x, y, z),
      sites: def.sites,
      ...groundObstacles(ground),
    };
    world = { ...base, posts: def.villagers ?? [] };
    villagers = make();
    enemies = new Enemies({}, { ...base, gates: def.gates.map((g) => gateSiteOf(def, g)), spawn: ground.spawn, ...def.enemies });
  });

  it('são sempre os mesmos, nos mesmos lugares, homens e mulheres, e nenhum posto ficou de fora', () => {
    expect(make().villagers.map((v) => [v.post.def.act, ...v.position.toArray(), v.object.scale.x])).toEqual(
      villagers.villagers.map((v) => [v.post.def.act, ...v.position.toArray(), v.object.scale.x]),
    );
    expect(villagers.villagers).toHaveLength(def.villagers!.length);
    expect(villagers.villagers.length).toBeGreaterThanOrEqual(8);
    expect(villagers.villagers.length).toBeLessThanOrEqual(12);
    for (const id of VILLAGER_KIND_IDS) expect(villagers.villagers.filter((v) => v.kind.id === id).length).toBeGreaterThanOrEqual(3);
    // todo trabalho tem alguém
    for (const act of VILLAGER_ACTS) expect(of(act).length, act).toBeGreaterThanOrEqual(1);
  });

  it('quem trabalha parado está em chão seco, fora de parede, tralha, árvore e pedra, e longe das rondas', () => {
    const boxes = new Map<string, { min: number[]; max: number[] }>();
    const box = (model: string, piece: string) => {
      const key = `${model}/${piece}`;
      if (!boxes.has(key)) boxes.set(key, bounds(readGlb(modelPath(model)), piece));
      return boxes.get(key)!;
    };
    const routes = enemies.enemies.filter((e) => e.kind.mover === 'walker').flatMap((e) => e.post.route);
    for (const v of villagers.villagers.filter((x) => !x.info.walks)) {
      const { x, z } = v.position;
      const where = `${v.post.def.act} em ${x.toFixed(1)}, ${z.toFixed(1)}`;
      expect(villagers.ground.depthAt(x, z), where).toBeLessThanOrEqual(0);
      expect(world.terrain.slopeAt(x, z), where).toBeLessThan(20);
      for (const o of [...world.trees, ...world.rocks]) expect(Math.hypot(o.x - x, o.z - z), where).toBeGreaterThan(o.radius + 0.4);
      for (const r of routes) expect(Math.hypot(r.x - x, r.z - z), where).toBeGreaterThan(1.5);
      // Quem senta está no banco, dentro da planta da casa de chá: os outros ficam fora de todas as peças
      if (v.post.def.act === 'sit') continue;
      for (const site of def.sites) {
        if (Math.hypot(site.x - x, site.z - z) > 40) continue;
        for (const p of site.pieces) {
          if (!glbExists(modelPath(p.model))) continue;
          const at = fromSite(site, p.dx ?? 0, p.dz ?? 0);
          const yaw = site.yaw + (p.dyaw ?? 0);
          // (x, z) do aldeão no espaço da peça
          const lx = (x - at.x) * Math.cos(yaw) - (z - at.z) * Math.sin(yaw);
          const lz = (x - at.x) * Math.sin(yaw) + (z - at.z) * Math.cos(yaw);
          const b = box(p.model, p.piece);
          const inside = lx > b.min[0] - 0.2 && lx < b.max[0] + 0.2 && lz > b.min[2] - 0.2 && lz < b.max[2] + 0.2;
          expect(inside, `${where} dentro de ${p.piece} (${site.name})`).toBe(false);
        }
      }
    }
  });

  it('quem senta fica com o quadril na altura do banco e os pés no chão', () => {
    const [sitter] = of('sit');
    sitter.object.updateMatrixWorld(true);
    const at = (name: string): THREE.Vector3 => sitter.figure.bones[name].getWorldPosition(new THREE.Vector3());
    const floor = sitter.position.y;
    expect(at('hips').y - floor).toBeGreaterThan(0.42);
    expect(at('hips').y - floor).toBeLessThan(0.56);
    expect(at('foot_L').y - floor).toBeGreaterThan(-0.03);
    expect(at('foot_L').y - floor).toBeLessThan(0.16);
    // os joelhos ficam à frente do quadril
    const knee = sitter.object.worldToLocal(at('shin_L'));
    expect(knee.z).toBeGreaterThan(0.3);
  });

  it('em quatro minutos ninguém atravessa nada nem dá estalo de pose; uns trabalham e descansam, outros andam e carregam', () => {
    const last = new Map<THREE.Object3D, THREE.Quaternion>();
    const walked = new Map<Villager, number>();
    const seen = new Map<Villager, Set<string>>();
    const start = new Map(villagers.villagers.map((v) => [v, v.position.clone()]));
    const toolTip = new Map<Villager, { low: number; high: number }>();
    let worstTurn = 0;
    let worstAt = '';
    let loaded = 0;
    let swaps = 0;
    const [carrier] = of('carry');
    let carrying = carrier.carrying;
    for (let i = 0; i < 240 * 60; i++) {
      time += 1 / 60;
      villagers.update(1 / 60, time);
      if (carrier.carrying !== carrying) swaps++;
      carrying = carrier.carrying;
      if (carrying) loaded++;
      for (const v of villagers.villagers) {
        const { x, y, z } = v.position;
        expect(y).toBeCloseTo(world.terrain.heightAt(x, z), 5);
        seen.set(v, (seen.get(v) ?? new Set()).add(v.state));
        if (v.info.walks) {
          if (i % 6 === 0) expect(villagers.ground.clear(x, z), `${v.post.def.act} em ${x.toFixed(1)}, ${z.toFixed(1)}`).toBe(true);
          walked.set(v, (walked.get(v) ?? 0) + v.speed / 60);
        } else {
          expect(v.position.distanceTo(start.get(v)!)).toBeLessThan(1e-6);
        }
        if (v.tool) {
          const tip = toolTip.get(v) ?? { low: Infinity, high: -Infinity };
          tip.low = Math.min(tip.low, v.tool.position.y);
          tip.high = Math.max(tip.high, v.tool.position.y);
          toolTip.set(v, tip);
        }
        for (const bone of Object.values(v.figure.bones)) {
          const before = last.get(bone);
          if (before && before.angleTo(bone.quaternion) > worstTurn) {
            worstTurn = before.angleTo(bone.quaternion);
            worstAt = `${v.post.def.act} ${bone.name} t=${time.toFixed(1)}`;
          }
          last.set(bone, (before ?? new THREE.Quaternion()).copy(bone.quaternion));
        }
      }
    }
    expect(THREE.MathUtils.radToDeg(worstTurn), worstAt).toBeLessThan(25);
    for (const v of villagers.villagers) {
      const states = [...seen.get(v)!];
      if (v.info.walks) {
        expect(walked.get(v), v.post.def.act).toBeGreaterThan(60);
        expect(states).toEqual(expect.arrayContaining(['walk', 'pause']));
      } else if (v.post.def.act !== 'sit') {
        expect(states, v.post.def.act).toEqual(expect.arrayContaining(['work', 'rest']));
      }
    }
    // o carregador leva fardos numa direção e volta de mãos vazias
    expect(swaps).toBeGreaterThanOrEqual(4);
    expect(loaded / (240 * 60)).toBeGreaterThan(0.25);
    expect(loaded / (240 * 60)).toBeLessThan(0.75);
    // a vassoura não sai do chão; a enxada sobe acima da cintura e volta a ele
    for (const v of of('sweep')) expect(toolTip.get(v)!.high).toBeLessThan(0.12);
    for (const v of of('hoe')) {
      expect(toolTip.get(v)!.high).toBeGreaterThan(1);
      expect(toolTip.get(v)!.low).toBeLessThan(0.15);
    }
    for (const v of villagers.villagers.filter((x) => x.tool)) expect(toolTip.get(v)!.low).toBeGreaterThan(-0.12);
  });

  it('notam a Nagi: param o serviço, acompanham com a cabeça e cumprimentam; longe, seguem a vida', () => {
    const fresh = make();
    const [sweeper] = fresh.villagers.filter((v) => v.post.def.act === 'sweep');
    const [walker] = fresh.villagers.filter((v) => v.post.def.act === 'stroll');
    const beside = (v: Villager, angle: number, dist: number): THREE.Vector3 =>
      new THREE.Vector3(v.position.x + Math.sin(v.facing + angle) * dist, v.position.y, v.position.z + Math.cos(v.facing + angle) * dist);
    let t = 0;
    const run = (seconds: number, player: () => THREE.Vector3 | null, each?: () => void): void => {
      for (let i = 0; i < seconds * 60; i++) {
        t += 1 / 60;
        fresh.update(1 / 60, t, player());
        each?.();
      }
    };
    // Longe: ninguém cumprimenta
    run(20, () => new THREE.Vector3(500, 0, 500));
    expect(fresh.villagers.every((v) => v.state !== 'greet')).toBe(true);

    // À esquerda da varredora, a dois passos: ela para, vira a cabeça para a esquerda e cumprimenta
    const states = new Set<string>();
    run(3, () => beside(sweeper, 0.8, 2.5), () => states.add(sweeper.state));
    expect(states).toContain('greet');
    expect(sweeper.state).toBe('rest');
    expect(sweeper.glance).toBeGreaterThan(25);
    // À direita, a cabeça vai para o outro lado
    run(3, () => beside(sweeper, -0.8, 2.5));
    expect(sweeper.glance).toBeLessThan(-25);
    // Ela vai embora: o serviço recomeça
    const back = new Set<string>();
    run(30, () => null, () => back.add(sweeper.state));
    expect(back).toContain('work');

    // Quem passeia para diante dela e só segue depois do cumprimento
    run(40, () => null);
    let stopped = 0;
    run(2.2, () => beside(walker, 0.2, 2), () => {
      if (walker.state === 'greet' && walker.speed < 0.05) stopped++;
    });
    expect(stopped).toBeGreaterThan(30);
  });

  it('longe da câmera não são desenhados nem animados; o nível de qualidade encurta essa distância', () => {
    const fresh = make();
    const v = fresh.villagers[0];
    const eye = new THREE.Vector3(v.position.x + 100, v.position.y, v.position.z);
    fresh.update(1 / 60, 1, null, eye);
    expect(v.object.visible).toBe(true);
    fresh.range = 0.6;
    fresh.update(1 / 60, 1, null, eye);
    expect(v.object.visible).toBe(false);
  });
});

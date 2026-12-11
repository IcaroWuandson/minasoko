import { beforeAll, describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { BIPED_BONES, UPPER_BONES } from '../src/characters/figure';
import { Physics } from '../src/core/physics';
import { ENEMY_KINDS, ENEMY_KIND_IDS, Enemies, type Enemy, type EnemyKindId, type EnemyWorld } from '../src/enemies';
import { gateSiteOf } from '../src/world/gates';
import { MAPS } from '../src/world/maps';
import type { MapDefinition } from '../src/world/maps/map-definition';
import { distanceToSite, toSite } from '../src/world/village-layout';
import { buildWorldGround, groundObstacles, waterDepth } from '../src/world/world-level';
import { glbExists, modelPath, readGlb, triangleCount } from './support/glb';

// Modelos dos inimigos (tools/blender/build-<nome>.py)
describe.each(ENEMY_KIND_IDS)('%s.glb', (id) => {
  const kind = ENEMY_KINDS[id];
  const path = modelPath(id);
  const glb = glbExists(path) ? readGlb(path) : null;
  const bones = kind.skeleton.bones;

  it.skipIf(!glb)('cabe no orçamento de inimigo: 1.500 a 2.500 triângulos, um material, textura de 256 px, sem animação', () => {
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

  it('tem os ossos que a pose usa', () => {
    const names = bones.map((b) => b.name);
    for (const name of kind.mover === 'serpent' ? UPPER_BONES : BIPED_BONES) expect(names).toContain(name);
    if (kind.armed) expect(bones.find((b) => b.name === 'weapon')!.parent).toBe('hand_R');
    if (kind.mover === 'serpent') for (let i = 1; i <= 8; i++) expect(names).toContain(`tail_${i}`);
    expect(kind.skeleton.measures.height).toBeGreaterThan(1.4);
  });
});

describe.each(Object.values(MAPS))('inimigos de $name', (def: MapDefinition) => {
  let world: EnemyWorld;
  let enemies: Enemies;
  let time = 0;
  const of = (id: EnemyKindId): Enemy[] => enemies.enemies.filter((e) => e.kind.id === id);
  const make = (): Enemies => new Enemies({}, world);
  const depth = (e: Enemy): number => enemies.ground.depthAt(e.position.x, e.position.z);

  beforeAll(async () => {
    const physics = await Physics.create();
    const ground = buildWorldGround(physics, def);
    world = {
      terrain: ground.terrain,
      waterDepth: (x, y, z) => waterDepth(def.waters, ground.waterMasks, ground.terrain, x, y, z),
      sites: def.sites,
      gates: def.gates.map((g) => gateSiteOf(def, g)),
      ...groundObstacles(ground),
      spawn: ground.spawn,
      ...def.enemies,
    };
    enemies = make();
  });

  it('são sempre os mesmos, nos mesmos lugares, longe de onde a Nagi nasce', () => {
    expect(make().enemies.map((e) => [e.kind.id, ...e.position.toArray()])).toEqual(enemies.enemies.map((e) => [e.kind.id, ...e.position.toArray()]));
    expect(enemies.enemies.length).toBeGreaterThanOrEqual(3);
    expect(enemies.enemies.length).toBeLessThanOrEqual(13);
    for (const e of enemies.enemies) {
      if (e.kind.id !== 'kurozumi-soldier') expect(Math.hypot(e.position.x - world.spawn.x, e.position.z - world.spawn.z)).toBeGreaterThan(25);
    }
  });

  it('há sentinelas nos portões, sem tapar a passagem, e rondas Kawauso', () => {
    const soldiers = of('kurozumi-soldier');
    expect(soldiers.length).toBeGreaterThanOrEqual(2);
    for (const s of soldiers) {
      expect(s.state).toBe('watch');
      const gate = world.gates.find((g) => distanceToSite(g, s.position.x, s.position.z) < 6);
      if (!gate) {
        // quem não está num torii guarda o portão de uma muralha, do lado de fora
        const wall = world.sites.find((site) => site.pieces.some((p) => p.piece === 'castle-gate') && distanceToSite(site, s.position.x, s.position.z) < 6)!;
        expect(wall).toBeDefined();
        const door = wall.pieces.find((p) => p.piece === 'castle-gate')!;
        const at = toSite(wall, s.position.x, s.position.z);
        expect(Math.hypot(at.x, at.z)).toBeGreaterThan(Math.hypot(door.dx ?? 0, door.dz ?? 0) + 2);
        continue;
      }
      const local = toSite(gate, s.position.x, s.position.z);
      // do lado de dentro, fora do caminho de quem atravessa
      expect(local.z).toBeGreaterThan(3);
      expect(Math.abs(local.x)).toBeGreaterThan(2);
    }
    expect(of('kawauso').length).toBeGreaterThanOrEqual(1);
    for (const k of of('kawauso')) expect(k.post.route.length).toBeGreaterThanOrEqual(4);
  });

  it('os Afogados só existem onde há água de verdade', () => {
    const drowned = [...of('funayurei'), ...of('nure-onna')];
    if (def.enemies?.counts?.funayurei === 0) expect(drowned).toHaveLength(0);
    for (const f of of('funayurei')) expect(depth(f)).toBeGreaterThan(1.2);
    for (const n of of('nure-onna')) {
      expect(depth(n)).toBeGreaterThan(0.15);
      expect(depth(n)).toBeLessThan(0.55);
      // a serpente fica para trás, dentro d'água
      const tail = { x: n.position.x - Math.sin(n.facing) * 3, z: n.position.z - Math.cos(n.facing) * 3 };
      expect(enemies.ground.depthAt(tail.x, tail.z)).toBeGreaterThan(depth(n));
    }
  });

  it('em quatro minutos ninguém atravessa parede, árvore ou pedra, sai da água ou dá estalo de pose', () => {
    const last = new Map<THREE.Object3D, THREE.Quaternion>();
    const walked = new Map<Enemy, number>();
    let worstTurn = 0;
    let worstAt = '';
    let watched = 0;
    for (let i = 0; i < 240 * 60; i++) {
      time += 1 / 60;
      enemies.update(1 / 60, time);
      for (const e of enemies.enemies) {
        const { x, y, z } = e.position;
        if (e.kind.mover === 'walker') {
          expect(y).toBeCloseTo(world.terrain.heightAt(x, z), 5);
          if (i % 6 === 0) expect(enemies.ground.clear(x, z, e.kind.id === 'kurozumi-soldier' ? world.sites.find((site) => distanceToSite(site, x, z) < 1) : undefined), `${e.kind.id} em ${x.toFixed(1)}, ${z.toFixed(1)}`).toBe(true);
          walked.set(e, (walked.get(e) ?? 0) + e.speed / 60);
          if (e.kind.id === 'kawauso' && e.state === 'watch') watched++;
        } else if (e.kind.mover === 'floater') {
          // paira logo acima da água, e nunca sobre o raso
          expect(depth(e)).toBeGreaterThan(0.6);
          expect(y - (world.terrain.heightAt(x, z) + depth(e))).toBeGreaterThan(0.02);
          expect(y - (world.terrain.heightAt(x, z) + depth(e))).toBeLessThan(0.3);
          expect(Math.hypot(x - e.post.route[0].x, z - e.post.route[0].z)).toBeLessThan(9);
        }
        for (const bone of Object.values(e.figure.bones)) {
          const before = last.get(bone);
          if (before && before.angleTo(bone.quaternion) > worstTurn) {
            worstTurn = before.angleTo(bone.quaternion);
            worstAt = `${e.kind.id} ${bone.name} t=${time.toFixed(1)}`;
          }
          last.set(bone, (before ?? new THREE.Quaternion()).copy(bone.quaternion));
        }
      }
    }
    expect(THREE.MathUtils.radToDeg(worstTurn), worstAt).toBeLessThan(25);
    // as rondas andam de verdade e param para olhar; as sentinelas não saem do posto
    for (const k of of('kawauso')) expect(walked.get(k)).toBeGreaterThan(120);
    expect(watched).toBeGreaterThan(60);
    for (const s of of('kurozumi-soldier')) expect(walked.get(s)).toBeLessThan(0.01);
  });

});

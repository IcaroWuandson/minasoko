import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { Perlin } from '../core/noise';
import { cellRandom } from '../core/random';
import { applyRetroMaterials, lightBothSides } from '../render/retro-material';
import type { Terrain } from '../world/terrain';
import { fromSite, type Site } from '../world/village-layout';
import { poseBird, referenceRig, restPose, rigOf, type BirdPose, type BirdRig } from './bird-pose';
import { BIRD_SPECIES, BIRD_SPECIES_IDS, birdModelUrl, type BirdSpecies, type BirdSpeciesId } from './bird-species';

/** Os .glb das espécies que carregaram (uma espécie sem modelo voa do mesmo jeito, só não é desenhada). */
export type BirdModels = Partial<Record<BirdSpeciesId, GLTF>>;

/** O que os pássaros sabem do mapa. */
export interface BirdWorld {
  terrain: Terrain;
  /** Quanto de água tem acima do ponto (m). */
  waterDepth: (x: number, y: number, z: number) => number;
  sites: readonly Site[];
  /** Pedras altas, onde corvo gosta de pousar. */
  boulders?: readonly { x: number; z: number }[];
  /** Altura do que houver em (x, z) visto de cima: telhado, pedra ou chão. `null` se nada. */
  topAt: (x: number, z: number) => number | null;
  /** Bandos de cada espécie neste mapa (sem isto, os de Minasoko). */
  flocks?: Partial<Record<BirdSpeciesId, number>>;
  salt?: number;
}

export type BirdState = 'perch' | 'fly' | 'land' | 'settle';

/** Um lugar de pouso: uma vaga por ave do bando. */
interface PerchGroup {
  slots: THREE.Vector3[];
  center: THREE.Vector3;
  owner: Flock | null;
}

interface Flock {
  species: BirdSpecies;
  birds: Bird[];
  /** Onde o bando está pousado, ou para onde vai pousar. `null`: não pousa (milhafre). */
  group: PerchGroup | null;
  /** Centro do passeio em voo. */
  anchor: THREE.Vector3;
  /** Ângulo do passeio em volta do centro, e para que lado gira. */
  angle: number;
  spin: number;
  seed: number;
}

const air = new Perlin(4401);
const TAU = Math.PI * 2;
/** Distância (m) até onde uma ave é desenhada, com o alcance em 1. */
const SIGHT = 260;
/** Fora de vista, a ave é atualizada um quadro a cada tantos. */
const UNSEEN_EVERY = 4;
const scratch = new THREE.Vector3();
const euler = new THREE.Euler(0, 0, 0, 'YXZ');

/** Uma ave: onde está, o que está fazendo e a pose. */
export class Bird {
  state: BirdState = 'fly';
  readonly position = new THREE.Vector3();
  /** Para onde aponta (rad; 0 = +z) e quanto sobe ou desce (rad). */
  heading = 0;
  climb = 0;
  bank = 0;
  readonly pose: BirdPose = restPose();
  /** Vaga dela no pouso do bando. */
  slot = 0;
  /** Segundos até a próxima decisão (sair do pouso, ou voltar a pousar). */
  timer = 0;
  /** Segundos de arrancada depois de levantar voo: sobe e bate asa mais forte. */
  burst = 0;
  /** Segundos desde que saiu do chão. */
  airtime = 10;
  private settle = 0;
  private readonly from = new THREE.Vector3();
  private look = 0;
  private lookTimer = 0;
  private peckTimer = 2;
  private peckPhase = 1;
  private landing = 0;
  private lift = 0;
  private flee: number | null = null;

  constructor(
    readonly species: BirdSpecies,
    readonly rig: BirdRig,
    readonly flock: Flock,
    readonly seed: number,
  ) {
    rig.object.rotation.order = 'YXZ';
  }

  /** Põe a ave pousada na sua vaga, já de asas fechadas. */
  placeOnPerch(time: number): void {
    const group = this.flock.group!;
    this.position.copy(group.slots[this.slot]);
    this.heading = cellRandom(this.seed, 3, 5) * TAU;
    this.state = 'perch';
    this.pose.fold = 1;
    this.pose.stand = 1;
    this.pose.tuck = 0;
    this.timer = pick(this.species.rest, cellRandom(this.seed, Math.floor(time), 9)) * (0.3 + 0.7 * cellRandom(this.seed, 1, 2));
  }

  takeOff(away: THREE.Vector3 | null, delay: number): void {
    if (this.state === 'fly') return;
    this.state = 'fly';
    this.burst = 1.3 + delay;
    this.airtime = -delay;
    // Foge para o lado oposto; vira depressa na arrancada, sem girar de uma vez
    this.flee = away ? Math.atan2(this.position.x - away.x, this.position.z - away.z) + (cellRandom(this.seed, 7, 1) - 0.5) * 0.9 : null;
  }

  startLanding(): void {
    this.state = 'land';
    this.landing = 0;
  }

  update(dt: number, time: number, world: BirdWorld): void {
    const sp = this.species;
    const pose = this.pose;
    let fold = 0;
    let stand = 0;
    let tuck = 1;
    let flapAmp = 1;
    let rate = sp.flapRate;
    let wantBank = 0;
    let wantClimb = 0;
    let headYaw = 0;
    let peck = 0;

    if (this.state === 'perch') {
      fold = 1;
      stand = 1;
      tuck = 0;
      flapAmp = 0;
      // Olha em volta aos poucos; quem cisca baixa o bico de vez em quando
      this.lookTimer -= dt;
      if (this.lookTimer <= 0) {
        this.look = (cellRandom(this.seed, Math.floor(time * 7), 11) - 0.5) * 140;
        this.lookTimer = 0.8 + 2.6 * cellRandom(this.seed, Math.floor(time * 7), 12);
      }
      headYaw = this.look;
      if (sp.pecks) {
        this.peckTimer -= dt;
        if (this.peckTimer <= 0) {
          this.peckPhase = 0;
          this.peckTimer = 0.9 + 3.5 * cellRandom(this.seed, Math.floor(time * 5), 13);
        }
        this.peckPhase = Math.min(1, this.peckPhase + dt / 0.42);
        peck = Math.sin(this.peckPhase * Math.PI);
        if (peck > 0.05) headYaw = 0;
      }
    } else if (this.state === 'settle') {
      this.settle = Math.min(1, this.settle + dt / 0.5);
      const t = this.settle * this.settle * (3 - 2 * this.settle);
      this.position.lerpVectors(this.from, this.flock.group!.slots[this.slot], t);
      fold = t > 0.45 ? 1 : 0;
      stand = 1;
      tuck = 0;
      rate *= 1.5;
      if (this.settle >= 1) {
        this.state = 'perch';
        this.timer = pick(sp.rest, cellRandom(this.seed, Math.floor(time), 9));
      }
    } else {
      // Em voo: persegue um alvo, virando e subindo aos poucos
      this.airtime += dt;
      const target = scratch;
      let speed: number = sp.speed;
      if (this.airtime < 0) {
        // ainda não saiu: espera a vez de levantar com o bando
        fold = 1;
        stand = 1;
        tuck = 0;
        flapAmp = 0;
        speed = 0;
        target.copy(this.position);
      } else if (this.state === 'land') {
        const slot = this.flock.group!.slots[this.slot];
        const far = Math.hypot(slot.x - this.position.x, slot.z - this.position.z);
        target.set(slot.x, slot.y + Math.min(6, far * 0.35), slot.z);
        speed = sp.speed * (0.3 + 0.7 * Math.min(1, far / 10));
        tuck = far < 4 ? 0 : 1;
        stand = far < 2.5 ? 0.6 : 0;
        this.landing += dt;
        if (this.position.distanceTo(slot) < 0.6 || this.landing > 14) {
          this.state = 'settle';
          this.settle = 0;
          this.from.copy(this.position);
        }
      } else {
        const f = this.flock;
        const wobble = 0.65 + 0.45 * air.noise3(time * 0.11, f.seed, 3.3);
        const a = f.angle + this.slot * 0.5;
        const r = sp.roam * wobble * (0.75 + 0.5 * cellRandom(this.seed, 2, 4));
        const tx = clampToMap(world.terrain, f.anchor.x + Math.cos(a) * r);
        const tz = clampToMap(world.terrain, f.anchor.z + Math.sin(a) * r);
        const h = sp.height[0] + (sp.height[1] - sp.height[0]) * (0.5 + 0.5 * air.noise3(time * 0.07, this.seed * 0.37, 8.1));
        target.set(tx, Math.max(world.terrain.heightAt(tx, tz), world.terrain.heightAt(this.position.x, this.position.z)) + h, tz);
      }

      if (speed > 0) {
        const fleeing = this.burst > 0 && this.flee !== null;
        const want = fleeing ? this.flee! : Math.atan2(target.x - this.position.x, target.z - this.position.z);
        const off = Math.atan2(Math.sin(want - this.heading), Math.cos(want - this.heading));
        const most = fleeing ? 5 : sp.turn * (this.state === 'land' ? 1.8 : 1);
        const turn = THREE.MathUtils.clamp(off * 2.5, -most, most);
        this.heading += turn * dt;
        wantBank = THREE.MathUtils.clamp(-turn * 0.55, -0.7, 0.7);
        let rise = THREE.MathUtils.clamp((target.y - this.position.y) * 0.9, -speed * 0.5, speed * 0.45);
        if (this.burst > 0) {
          this.burst -= dt;
          rise = Math.max(rise, sp.speed * 0.4);
          rate *= 1.5;
          speed *= 0.75;
        }
        this.position.x += Math.sin(this.heading) * speed * dt;
        this.position.z += Math.cos(this.heading) * speed * dt;
        this.position.y += rise * dt;
        // O paredão da borda do mapa é o limite do céu deles
        const edge = world.terrain.size / 2 - 3;
        this.position.x = THREE.MathUtils.clamp(this.position.x, -edge, edge);
        this.position.z = THREE.MathUtils.clamp(this.position.z, -edge, edge);
        wantClimb = Math.atan2(rise, Math.max(speed, 0.1)) * 0.6;
        // Nunca abaixo do chão: a folga cresce depois da decolagem e some no pouso
        if (this.state === 'fly') {
          const ground = world.terrain.heightAt(this.position.x, this.position.z);
          const floor = ground + Math.min(sp.height[0] * 0.6, this.airtime * 2);
          // Sobe depressa para a folga, sem pular; só o chão mesmo é parede
          if (this.position.y < floor) this.position.y = Math.max(ground, Math.min(floor, this.position.y + sp.speed * dt));
        }
        // Plana quando dá: em descida ou em voo nivelado, nos trechos que o ruído escolhe
        const coast = sp.glide > 0 && this.burst <= 0 && rise < 0.6 ? smoothstep(1 - sp.glide * 1.6, 1 - sp.glide * 1.6 + 0.3, 0.5 + 0.5 * air.noise3(time * 0.35, this.seed * 0.71, 1.7)) : 0;
        flapAmp = 1 - coast;
        if (sp.bounding && this.burst <= 0 && this.state === 'fly') {
          // Voo em saltos: uma rajada de batidas, depois as asas fecham por um instante
          const hop = Math.sin(time * TAU * 1.7 + this.seed);
          if (hop < -0.35) {
            fold = 0.75;
            flapAmp = 0;
          }
        }
      }
    }

    // Tudo o que é pose chega aos poucos no valor pedido: nenhuma troca dá estalo
    const ease = (k: number): number => 1 - Math.exp(-k * dt);
    pose.fold += (fold - pose.fold) * ease(sp.bounding ? 14 : 7);
    pose.stand += (stand - pose.stand) * ease(5);
    pose.tuck += (tuck - pose.tuck) * ease(4);
    pose.flapAmp += (flapAmp - pose.flapAmp) * ease(4);
    pose.headYaw += (headYaw - pose.headYaw) * ease(7);
    pose.peck += (peck - pose.peck) * ease(18);
    pose.flap = (pose.flap + rate * TAU * dt * (0.25 + 0.75 * pose.flapAmp)) % TAU;
    this.bank += (wantBank - this.bank) * ease(4);
    this.climb += (wantClimb - this.climb) * ease(4);
    const grounded = pose.stand;
    this.lift = poseBird(this.rig, sp, pose);

    const o = this.rig.object;
    // O corpo sobe na descida da asa e desce na subida, como em toda ave
    const bob = (1 - grounded) * pose.flapAmp * -0.04 * sp.skeleton.measures.span * Math.cos(pose.flap);
    o.position.set(this.position.x, this.position.y + this.lift * grounded + bob, this.position.z);
    o.quaternion.setFromEuler(euler.set(-this.climb * (1 - grounded), this.heading, this.bank * (1 - grounded)));
  }
}

/**
 * Os pássaros de um mapa: corvos nos telhados, garças na água rasa, bandos de pardais no chão e
 * milhafres planando no alto. Os pousados levantam voo quando a Nagi chega perto, dão uma volta
 * (a rota é um passeio guiado por Perlin noise em torno de um ponto) e pousam noutro lugar.
 */
export class Birds {
  readonly object = new THREE.Group();
  readonly birds: Bird[] = [];
  private readonly flocks: Flock[] = [];
  private readonly groups = new Map<BirdSpecies, PerchGroup[]>();
  private settled = false;
  /** Multiplica a distância até onde as aves são desenhadas (nível de qualidade). */
  range = 1;
  private frame = 0;

  constructor(
    private readonly models: BirdModels,
    private readonly world: BirdWorld,
  ) {
    this.object.name = 'birds';
    for (const id of BIRD_SPECIES_IDS) {
      const gltf = models[id];
      if (!gltf || gltf.scene.userData.birdReady) continue;
      applyRetroMaterials(gltf.scene);
      gltf.scene.traverse((obj) => {
        const mesh = obj as THREE.Mesh;
        // Asas e cauda são placas: a luz bate igual nos dois lados
        if (mesh.isMesh) lightBothSides(mesh.material as THREE.Material);
      });
      gltf.scene.userData.birdReady = true;
    }
  }

  /**
   * Escolhe os pousos e solta as aves. Fica para depois do primeiro passo da física, porque os
   * telhados são achados por um raio de cima para baixo. Chamar de novo não faz nada.
   */
  settle(time = 0): void {
    if (this.settled) return;
    this.settled = true;
    const { world } = this;
    const salt = (world.salt ?? 0) * 16 + 1200;
    BIRD_SPECIES_IDS.forEach((id, speciesIndex) => {
      const species: BirdSpecies = BIRD_SPECIES[id];
      const wanted = world.flocks?.[id] ?? species.flocks;
      const groups = species.habitat === 'sky' ? [] : findPerches(species, world, salt + speciesIndex * 40, wanted * 3);
      this.groups.set(species, groups);
      const count = species.habitat === 'sky' ? wanted : Math.min(wanted, Math.floor(groups.length / 2));
      for (let i = 0; i < count; i++) {
        const seed = salt + speciesIndex * 100 + i * 10;
        const flock: Flock = {
          species,
          birds: [],
          group: null,
          anchor: new THREE.Vector3(),
          angle: cellRandom(seed, 1, 1) * TAU,
          spin: cellRandom(seed, 1, 2) < 0.5 ? -1 : 1,
          seed,
        };
        if (species.habitat === 'sky') {
          // Cada milhafre roda sobre um canto do mapa
          const q = world.terrain.size * 0.2;
          flock.anchor.set((i % 2 ? -1 : 1) * q * (0.6 + 0.8 * cellRandom(seed, 2, 1)), 0, (i % 4 < 2 ? 1 : -1) * q * (0.6 + 0.8 * cellRandom(seed, 2, 2)));
        } else {
          flock.group = groups.find((g) => !g.owner)!;
          flock.group.owner = flock;
          flock.anchor.copy(flock.group.center);
        }
        for (let k = 0; k < species.flockSize; k++) {
          const bird = new Bird(species, this.makeRig(id), flock, seed + k);
          bird.slot = k;
          if (flock.group) bird.placeOnPerch(time);
          else {
            bird.position.set(flock.anchor.x, world.terrain.heightAt(flock.anchor.x, flock.anchor.z) + species.height[0], flock.anchor.z);
            bird.pose.tuck = 1;
          }
          flock.birds.push(bird);
          this.birds.push(bird);
          this.object.add(bird.rig.object);
        }
        this.flocks.push(flock);
      }
    });
  }

  /** Todo frame. `watcher`: onde está a Nagi (os pousados fogem dela); `eye`: de onde se vê. */
  update(dt: number, time: number, watcher: THREE.Vector3 | null, eye?: THREE.Vector3): void {
    if (!this.settled || dt <= 0) return;
    const step = Math.min(dt, 0.05);
    for (const flock of this.flocks) {
      const sp = flock.species;
      flock.angle += (flock.spin * sp.speed * step) / Math.max(sp.roam, 1);
      if (!flock.group) continue;
      const lead = flock.birds[0];
      const threat = watcher && flock.birds.some((b) => b.state !== 'fly' && near(watcher, b.position, sp.scare)) ? watcher : null;
      if (threat) {
        // Um se assusta, o bando todo levanta, e já escolhe outro pouso longe dali
        this.moveOn(flock, threat);
        flock.birds.forEach((b, i) => b.takeOff(threat, i * 0.07));
        for (const b of flock.birds) b.timer = pick(sp.aloft, cellRandom(b.seed, Math.floor(time), 21));
      } else if (lead.state === 'perch') {
        lead.timer -= step;
        if (lead.timer <= 0) {
          this.moveOn(flock, null);
          flock.birds.forEach((b, i) => b.takeOff(null, i * 0.15));
          for (const b of flock.birds) b.timer = pick(sp.aloft, cellRandom(b.seed, Math.floor(time), 22));
        }
      } else if (lead.state === 'fly' && lead.airtime > 0) {
        lead.timer -= step;
        if (lead.timer <= 0) {
          // Só desce se a Nagi não estiver no pouso; senão dá mais uma volta
          if (watcher && near(watcher, flock.group.center, sp.scare * 1.6)) {
            this.moveOn(flock, watcher);
            lead.timer = 4;
          } else for (const b of flock.birds) b.startLanding();
        }
      }
    }
    const reach = SIGHT * this.range;
    this.frame++;
    this.birds.forEach((bird, i) => {
      // Longe da câmera a ave continua voando, mas não é desenhada e é atualizada menos vezes
      const seen = !eye || near(eye, bird.position, reach);
      if (seen) bird.update(step, time, this.world);
      else if ((this.frame + i) % UNSEEN_EVERY === 0) bird.update(Math.min(step * UNSEEN_EVERY, 0.1), time, this.world);
      if (eye) bird.rig.object.visible = seen;
    });
  }

  /** Solta o pouso atual e reserva outro, livre e longe da ameaça (se houver). */
  private moveOn(flock: Flock, threat: THREE.Vector3 | null): void {
    const groups = this.groups.get(flock.species)!;
    const here = flock.group!;
    let best: PerchGroup | null = null;
    let bestScore = -Infinity;
    groups.forEach((g, i) => {
      if (g.owner || g === here) return;
      if (threat && near(threat, g.center, flock.species.scare * 2)) return;
      // Nem o mais perto nem o mais longe: um pouso a uma distância de voo curta, com algum acaso
      const d = g.center.distanceTo(here.center);
      const score = -Math.abs(d - flock.species.roam * 1.5) + 25 * cellRandom(flock.seed, i, Math.floor(flock.angle * 10));
      if (score > bestScore) {
        bestScore = score;
        best = g;
      }
    });
    if (!best) return; // nenhum outro livre: volta para o mesmo
    here.owner = null;
    (best as PerchGroup).owner = flock;
    flock.group = best;
    flock.anchor.copy((best as PerchGroup).center);
  }

  private makeRig(id: BirdSpeciesId): BirdRig {
    const species = BIRD_SPECIES[id];
    const gltf = this.models[id];
    if (!gltf) return referenceRig(species.skeleton);
    const object = cloneSkinned(gltf.scene);
    object.traverse((obj) => {
      // A caixa de recorte de malhas com pele não acompanha a animação
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) obj.frustumCulled = false;
    });
    const holder = new THREE.Group();
    holder.add(object);
    holder.name = `bird-${id}`;
    const rig = rigOf(object, species.skeleton);
    return { ...rig, object: holder };
  }
}

/** Carrega os modelos das espécies. Uma que ainda não foi gerada não derruba o mundo. */
export async function loadBirdModels(load: (url: string) => Promise<GLTF>): Promise<BirdModels> {
  const models: BirdModels = {};
  await Promise.all(
    BIRD_SPECIES_IDS.map(async (id) => {
      try {
        models[id] = await load(birdModelUrl(id));
      } catch (err) {
        console.warn(`Pássaro "${id}" não carregou`, err);
      }
    }),
  );
  return models;
}

/**
 * Lugares de pouso de uma espécie, espalhados pelo mapa e sempre os mesmos:
 *  - telhado: o ponto mais alto de cada construção (telhado, torii, torre) e o topo dos rochedos;
 *  - água rasa: onde a água do lago ou do mar bate na canela;
 *  - chão: junto às construções, em chão seco e plano, com uma vaga por ave do bando.
 */
function findPerches(species: BirdSpecies, world: BirdWorld, salt: number, wanted: number): PerchGroup[] {
  const { terrain } = world;
  const half = terrain.size / 2 - 8;
  const spots: { x: number; y: number; z: number; order: number }[] = [];
  const dry = (x: number, z: number): boolean => world.waterDepth(x, terrain.heightAt(x, z), z) <= 0;

  if (species.habitat === 'roof') {
    const tops = [...world.sites.flatMap((s) => s.pieces.map((p) => fromSite(s, p.dx ?? 0, p.dz ?? 0))), ...(world.boulders ?? [])];
    tops.forEach((t, i) => {
      const y = world.topAt(t.x, t.z);
      if (Math.abs(t.x) > half || Math.abs(t.z) > half) return;
      if (y === null || y - terrain.heightAt(t.x, t.z) < 1.4) return;
      spots.push({ x: t.x, y, z: t.z, order: cellRandom(i, 3, salt) });
    });
  } else if (species.habitat === 'shallows') {
    for (let z = -half; z <= half; z += 3) {
      for (let x = -half; x <= half; x += 3) {
        const ground = terrain.heightAt(x, z);
        const depth = world.waterDepth(x, ground, z);
        if (depth < 0.06 || depth > 0.28 || terrain.slopeAt(x, z) > 14) continue;
        spots.push({ x, y: ground, z, order: cellRandom(Math.round(x), Math.round(z), salt) });
      }
    }
  } else {
    world.sites.forEach((site, i) => {
      // Na frente e atrás de cada terreno, um pouco para fora do chão batido
      for (const side of [1, -1]) {
        const at = fromSite(site, (cellRandom(i, side, salt + 1) - 0.5) * site.halfX, side * (site.halfZ + 2.5));
        if (Math.abs(at.x) > half || Math.abs(at.z) > half || !dry(at.x, at.z) || terrain.slopeAt(at.x, at.z) > 13) continue;
        spots.push({ x: at.x, y: terrain.heightAt(at.x, at.z), z: at.z, order: cellRandom(i, side, salt) });
      }
    });
  }

  // Os primeiros do sorteio, sem dois pousos colados
  spots.sort((a, b) => a.order - b.order);
  const apart = species.habitat === 'shallows' ? 16 : 9;
  const chosen: typeof spots = [];
  for (const s of spots) {
    if (chosen.length >= wanted) break;
    if (chosen.every((c) => Math.hypot(c.x - s.x, c.z - s.z) >= apart)) chosen.push(s);
  }
  return chosen.map((c, gi) => {
    const slots: THREE.Vector3[] = [];
    for (let k = 0; k < species.flockSize; k++) {
      if (k === 0) {
        slots.push(new THREE.Vector3(c.x, c.y, c.z));
        continue;
      }
      // As outras vagas do bando, em volta da primeira, no chão
      const a = cellRandom(gi, k, salt + 5) * TAU;
      const r = 0.4 + 1.1 * cellRandom(gi, k, salt + 6);
      const x = c.x + Math.cos(a) * r;
      const z = c.z + Math.sin(a) * r;
      slots.push(new THREE.Vector3(x, terrain.heightAt(x, z), z));
    }
    return { slots, center: new THREE.Vector3(c.x, c.y, c.z), owner: null };
  });
}

function near(a: THREE.Vector3, b: THREE.Vector3, radius: number): boolean {
  return a.distanceToSquared(b) < radius * radius;
}

function pick(range: readonly [number, number], r: number): number {
  return range[0] + (range[1] - range[0]) * r;
}

function clampToMap(terrain: Terrain, v: number): number {
  const half = terrain.size / 2 - 10;
  return Math.min(half, Math.max(-half, v));
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

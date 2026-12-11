import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { Perlin } from '../core/noise';
import { cellRandom } from '../core/random';
import { applyRetroMaterials, lightBothSides } from '../render/retro-material';
import type { Terrain } from '../world/terrain';
import { distanceToSite, type Site } from '../world/village-layout';
import { poseAnimal, referenceRig, restPose, rigOf, type AnimalPose, type AnimalRig } from './animal-pose';
import { ANIMAL_SPECIES, ANIMAL_SPECIES_IDS, animalModelUrl, type AnimalSpecies, type AnimalSpeciesId } from './animal-species';

/** Os .glb das espécies que carregaram (uma espécie sem modelo anda do mesmo jeito, só não é desenhada). */
export type AnimalModels = Partial<Record<AnimalSpeciesId, GLTF>>;

/** Algo redondo no caminho: tronco ou pedra. */
export interface Obstacle {
  x: number;
  z: number;
  radius: number;
}

/** O que os animais sabem do mapa. */
export interface AnimalWorld {
  terrain: Terrain;
  /** Quanto de água tem acima do ponto (m). */
  waterDepth: (x: number, y: number, z: number) => number;
  sites: readonly Site[];
  /** Troncos (contam como mata na escolha do território) e pedras que bloqueiam. */
  trees: readonly Obstacle[];
  rocks: readonly Obstacle[];
  /** Nível do mar: nenhum grupo mora na praia, só de `seaLevel` + 2,5 m para cima. */
  seaLevel?: number;
  /** Onde nenhum grupo mora (o ponto em que a Nagi nasce, por exemplo). */
  avoid?: readonly Obstacle[];
  /** Grupos de cada espécie neste mapa (sem isto, os de Minasoko). */
  herds?: Partial<Record<AnimalSpeciesId, number>>;
  salt?: number;
}

export type AnimalState = 'graze' | 'idle' | 'walk' | 'alert' | 'flee';

interface Herd {
  species: AnimalSpecies;
  animals: Animal[];
  /** Centro do território, e o ponto em volta do qual o grupo está agora. */
  home: THREE.Vector3;
  focus: THREE.Vector3;
  /** Segundos até o grupo mudar de lugar dentro do território. */
  timer: number;
  seed: number;
  moves: number;
}

const wander = new Perlin(7307);
const TAU = Math.PI * 2;
/** Distância (m) até onde um animal é desenhado, com o alcance em 1. */
const SIGHT = 190;
/** Fora de vista, o animal é atualizado um quadro a cada tantos. */
const UNSEEN_EVERY = 4;
const CELL = 8;
/** Desvios tentados quando o caminho em frente está fechado (rad), do menor para o maior. */
const DETOURS = [0, 0.45, 0.9, 1.4, 2, 2.6, Math.PI];
/** Para que lado escorrega quem raspa num obstáculo (rad). */
const SLIPS = [0, 0.5, -0.5, 1.1, -1.1];

/** O mapa visto por quem anda no chão: onde dá para pisar. */
export class AnimalGround {
  private readonly grid = new Map<number, Obstacle[]>();
  private readonly treeGrid = new Map<number, Obstacle[]>();
  /** Cada terreno com o raio que o contém com folga: a conta fina só roda para quem está perto. */
  private readonly yards: { site: Site; reach: number }[];

  constructor(readonly world: AnimalWorld) {
    this.yards = world.sites.map((site) => ({ site, reach: Math.hypot(site.halfX, site.halfZ) + 3 }));
    for (const t of world.trees) {
      push(this.grid, t);
      push(this.treeGrid, t);
    }
    for (const r of world.rocks) push(this.grid, r);
  }

  /** Um animal desta espécie pode estar em (x, z)? Chão seco, ladeira que ele sobe, nada no caminho. */
  walkable(x: number, z: number, species: AnimalSpecies): boolean {
    const { terrain } = this.world;
    const edge = terrain.size / 2 - 10;
    if (Math.abs(x) > edge || Math.abs(z) > edge) return false;
    if (terrain.slopeAt(x, z) > species.slope) return false;
    if (this.world.waterDepth(x, terrain.heightAt(x, z), z) > species.wade) return false;
    const body = species.skeleton.measures.width * 0.5 + 0.25;
    if (this.hits(this.grid, x, z, body)) return false;
    for (const s of this.yards) {
      if (Math.abs(x - s.site.x) > s.reach || Math.abs(z - s.site.z) > s.reach) continue;
      if (distanceToSite(s.site, x, z) < body + 0.6) return false;
    }
    return true;
  }

  /** Árvores a menos de `radius` de (x, z). */
  treesNear(x: number, z: number, radius: number): number {
    let count = 0;
    each(this.treeGrid, x, z, radius, (o) => {
      if (Math.hypot(o.x - x, o.z - z) < radius) count++;
    });
    return count;
  }

  /** Distância (m) até a construção mais próxima. */
  siteDistance(x: number, z: number): number {
    let best = Infinity;
    for (const site of this.world.sites) best = Math.min(best, distanceToSite(site, x, z));
    return best;
  }

  private hits(grid: Map<number, Obstacle[]>, x: number, z: number, body: number): boolean {
    let hit = false;
    each(grid, x, z, body + 3, (o) => {
      if (Math.hypot(o.x - x, o.z - z) < o.radius + body) hit = true;
    });
    return hit;
  }
}

function key(cx: number, cz: number): number {
  return (cx + 512) * 1024 + (cz + 512);
}

function push(grid: Map<number, Obstacle[]>, o: Obstacle): void {
  const k = key(Math.floor(o.x / CELL), Math.floor(o.z / CELL));
  const list = grid.get(k);
  if (list) list.push(o);
  else grid.set(k, [o]);
}

function each(grid: Map<number, Obstacle[]>, x: number, z: number, reach: number, fn: (o: Obstacle) => void): void {
  const x0 = Math.floor((x - reach) / CELL);
  const x1 = Math.floor((x + reach) / CELL);
  const z0 = Math.floor((z - reach) / CELL);
  const z1 = Math.floor((z + reach) / CELL);
  for (let cz = z0; cz <= z1; cz++) {
    for (let cx = x0; cx <= x1; cx++) {
      const list = grid.get(key(cx, cz));
      if (list) for (const o of list) fn(o);
    }
  }
}

/** Um animal: onde está, o que está fazendo e a pose. */
export class Animal {
  state: AnimalState = 'graze';
  readonly position = new THREE.Vector3();
  /** Para onde aponta (rad; 0 = +z) e a que velocidade anda (m/s). */
  heading = 0;
  speed = 0;
  readonly pose: AnimalPose = restPose();
  /** Segundos até a próxima decisão. */
  timer = 0;
  /** Segundos de susto antes de sair correndo com o grupo. */
  delay = 0;
  /** Segundos fugindo, e segundos encurralado (em fuga, sem ter para onde ir). */
  fled = 0;
  stalled = 0;
  private readonly target = new THREE.Vector3();
  private want = 0;
  private steerTimer = 0;
  private side = 1;
  private blocked = false;
  private walked = 0;
  private look = 0;
  private lookTimer = 0;
  private tilt = 0;
  private lift = 0;
  private decisions = 0;

  constructor(
    readonly species: AnimalSpecies,
    readonly rig: AnimalRig,
    readonly herd: Herd,
    readonly seed: number,
  ) {
    rig.object.rotation.order = 'YXZ';
  }

  /** Um sorteio novo a cada decisão, sempre o mesmo para o mesmo animal. */
  private roll(salt: number): number {
    return cellRandom(this.seed, this.decisions, salt);
  }

  /** Para e come (ou só fica olhando). */
  rest(): void {
    this.decisions++;
    this.state = this.roll(1) < 0.3 ? 'idle' : 'graze';
    const [a, b] = this.species.graze;
    this.timer = (a + (b - a) * this.roll(2)) * (this.state === 'idle' ? 0.35 : 1);
  }

  /** Vai andando até um ponto perto do grupo. */
  walkTo(x: number, z: number): void {
    this.decisions++;
    this.state = 'walk';
    this.target.set(x, 0, z);
    this.walked = 0;
    this.steerTimer = 0;
  }

  startle(delay: number): void {
    if (this.state === 'flee') return;
    this.state = 'flee';
    this.delay = delay;
    this.fled = 0;
    this.stalled = 0;
    this.steerTimer = 0;
  }

  update(dt: number, time: number, ground: AnimalGround, watcher: THREE.Vector3 | null): void {
    const sp = this.species;
    const { terrain } = ground.world;
    let wantSpeed = 0;
    let turn = sp.turn;
    let graze = 0;
    let alert = 0;
    let tail = 0;
    let headYaw = 0;

    if (this.state === 'graze' || this.state === 'idle') {
      graze = this.state === 'graze' ? 1 : 0;
      this.timer -= dt;
      if (this.state === 'idle') headYaw = this.glance(dt, time, 70);
      if (this.timer <= 0) this.chooseSpot(ground);
    } else if (this.state === 'alert') {
      // Parado, de cabeça erguida, virado para ela
      alert = 1;
      if (watcher) headYaw = THREE.MathUtils.clamp(angleTo(this.heading, Math.atan2(watcher.x - this.position.x, watcher.z - this.position.z)) * (180 / Math.PI), -80, 80);
    } else if (this.state === 'walk') {
      wantSpeed = sp.walk;
      this.walked += dt;
      const far = Math.hypot(this.target.x - this.position.x, this.target.z - this.position.z);
      // O rumo ondula com Perlin noise: ninguém anda em linha reta
      const drift = 0.5 * wander.noise3(time * 0.25, this.seed * 0.37, 2.2);
      this.steer(dt, ground, Math.atan2(this.target.x - this.position.x, this.target.z - this.position.z) + drift * Math.min(1, far / 4), sp.walk);
      if (far < 0.7 || this.walked > 25 || this.blocked) this.rest();
    } else {
      // Fuga: para longe dela, com um desvio próprio para o grupo não correr em fila
      alert = 1;
      tail = 1;
      this.delay -= dt;
      if (this.delay <= 0) {
        this.fled += dt;
        wantSpeed = sp.run;
        turn = sp.turn * 2.4;
        const away = watcher ? Math.atan2(this.position.x - watcher.x, this.position.z - watcher.z) : this.heading;
        const drift = 0.45 * wander.noise3(time * 0.4, this.seed * 0.53, 5.1) + (cellRandom(this.seed, 5, 3) - 0.5) * 0.5;
        this.steer(dt, ground, away + drift, sp.run);
        if (this.blocked) wantSpeed = 0;
        this.stalled = this.speed < 0.4 ? this.stalled + dt : 0;
      }
    }

    // Vira aos poucos para o rumo escolhido; de lado para ele, anda mais devagar
    if (wantSpeed > 0) {
      const off = angleTo(this.heading, this.want);
      this.heading = wrap(this.heading + THREE.MathUtils.clamp(off * 4, -turn, turn) * dt);
      wantSpeed *= 0.35 + 0.65 * Math.max(0, Math.cos(off));
    }
    const ease = (k: number): number => 1 - Math.exp(-k * dt);
    this.speed += (wantSpeed - this.speed) * ease(wantSpeed > this.speed ? 3.5 : 5);
    if (this.speed > 0.01) {
      // Raspando num tronco, escorrega para o lado em vez de travar
      let moved = false;
      for (const slip of SLIPS) {
        const x = this.position.x + Math.sin(this.heading + slip) * this.speed * dt;
        const z = this.position.z + Math.cos(this.heading + slip) * this.speed * dt;
        if (!ground.walkable(x, z, sp)) continue;
        this.position.x = x;
        this.position.z = z;
        moved = true;
        break;
      }
      if (!moved) {
        // Encostou de frente em algo: para e escolhe outro rumo já
        this.speed = 0;
        this.steerTimer = 0;
      }
    }

    // A pose chega aos poucos no valor pedido: nenhuma troca dá estalo
    const pose = this.pose;
    const stride = sp.strideWalk + (sp.strideRun - sp.strideWalk) * pose.run;
    pose.phase = (pose.phase + (TAU * this.speed * dt) / stride) % TAU;
    pose.move += (Math.min(1, this.speed / (sp.walk * 0.8)) - pose.move) * ease(8);
    pose.run += (smoothstep(sp.walk * 1.4, sp.run * 0.7, this.speed) - pose.run) * ease(6);
    pose.graze += (graze - pose.graze) * ease(2.6);
    pose.alert += (alert - pose.alert) * ease(6);
    pose.tail += (tail - pose.tail) * ease(7);
    pose.headYaw += (headYaw - pose.headYaw) * ease(5);
    pose.wag = (this.state === 'graze' || this.state === 'idle' ? 14 : 4) * wander.noise3(time * 1.3, this.seed * 0.91, 9.4);
    const bounce = poseAnimal(this.rig, sp, pose);

    // O corpo acompanha a ladeira: as patas da frente e as de trás pisam no chão de onde estão
    const half = sp.skeleton.measures.length * 0.3;
    const sin = Math.sin(this.heading);
    const cos = Math.cos(this.heading);
    const front = terrain.heightAt(this.position.x + sin * half, this.position.z + cos * half);
    const back = terrain.heightAt(this.position.x - sin * half, this.position.z - cos * half);
    this.position.y = (front + back) / 2;
    this.tilt += (Math.atan2(front - back, half * 2) - this.tilt) * ease(6);
    this.lift += (bounce - this.lift) * ease(20);
    const o = this.rig.object;
    o.position.set(this.position.x, this.position.y + this.lift, this.position.z);
    o.rotation.set(-this.tilt, this.heading, 0);
  }

  /** Olhadas para os lados de quem está parado. */
  private glance(dt: number, time: number, range: number): number {
    this.lookTimer -= dt;
    if (this.lookTimer <= 0) {
      this.look = (cellRandom(this.seed, Math.floor(time * 5), 11) - 0.5) * 2 * range;
      this.lookTimer = 1 + 2.5 * cellRandom(this.seed, Math.floor(time * 5), 12);
    }
    return this.look;
  }

  /** Escolhe um ponto perto do grupo e vai; sem ponto bom, fica onde está. */
  private chooseSpot(ground: AnimalGround): void {
    const sp = this.species;
    const { focus } = this.herd;
    this.decisions++;
    for (let i = 0; i < 6; i++) {
      const a = cellRandom(this.seed, this.decisions, 20 + i) * TAU;
      const r = sp.spread * (0.25 + 0.75 * cellRandom(this.seed, this.decisions, 40 + i));
      const x = focus.x + Math.sin(a) * r;
      const z = focus.z + Math.cos(a) * r;
      if (!ground.walkable(x, z, sp)) continue;
      this.walkTo(x, z);
      return;
    }
    this.rest();
  }

  /**
   * Escolhe o rumo mais perto do desejado que tenha chão livre à frente. Decide poucas vezes por
   * segundo; entre uma e outra, o animal só vira para o rumo já escolhido.
   */
  private steer(dt: number, ground: AnimalGround, desired: number, speed: number): void {
    this.steerTimer -= dt;
    if (this.steerTimer > 0) return;
    this.steerTimer = 0.12;
    const near = Math.max(0.9, speed * 0.3);
    let far = near * 2.3;
    const free = (heading: number): boolean => {
      const s = Math.sin(heading);
      const c = Math.cos(heading);
      const { x, z } = this.position;
      // Passo a passo até `near` (um tronco fino não pode ficar entre duas sondas), e depois lá na frente
      for (let d = 0.06; d < near; d += d < 0.3 ? 0.24 : 0.6) if (!ground.walkable(x + s * d, z + c * d, this.species)) return false;
      return ground.walkable(x + s * near, z + c * near, this.species) && ground.walkable(x + s * far, z + c * far, this.species);
    };
    this.blocked = false;
    // Primeiro um rumo com folga à frente; na mata fechada, basta o próximo passo estar livre
    for (const reach of [far, near * 1.1]) {
      far = reach;
      for (const detour of DETOURS) {
        // Começa pelo lado do último desvio: evita ficar trocando de lado diante de um tronco
        for (const side of detour === 0 ? [1] : [this.side, -this.side]) {
          const heading = desired + detour * side;
          if (!free(heading)) continue;
          this.want = heading;
          if (detour !== 0) this.side = side;
          return;
        }
      }
    }
    this.blocked = true;
  }
}

/**
 * Os animais de um mapa: cervos em grupos nos campos, raposas na mata, tanukis em volta da vila e
 * javalis na mata fechada. Pastam, mudam de lugar (o rumo ondula com Perlin noise), levantam a
 * cabeça quando a Nagi aparece e fogem quando ela chega perto, desviando de árvores, pedras,
 * construções, água e barrancos.
 */
export class Animals {
  readonly object = new THREE.Group();
  readonly animals: Animal[] = [];
  readonly ground: AnimalGround;
  private readonly herds: Herd[] = [];
  /** Multiplica a distância até onde os animais são desenhados (nível de qualidade). */
  range = 1;
  private frame = 0;

  constructor(
    private readonly models: AnimalModels,
    world: AnimalWorld,
  ) {
    this.object.name = 'animals';
    this.ground = new AnimalGround(world);
    for (const id of ANIMAL_SPECIES_IDS) {
      const gltf = models[id];
      if (!gltf || gltf.scene.userData.animalReady) continue;
      applyRetroMaterials(gltf.scene);
      gltf.scene.traverse((obj) => {
        const mesh = obj as THREE.Mesh;
        // Orelhas e galhada são placas: a luz bate igual nos dois lados
        if (mesh.isMesh) lightBothSides(mesh.material as THREE.Material);
      });
      gltf.scene.userData.animalReady = true;
    }

    const salt = (world.salt ?? 0) * 16 + 2300;
    const taken: THREE.Vector3[] = [];
    ANIMAL_SPECIES_IDS.forEach((id, speciesIndex) => {
      const species: AnimalSpecies = ANIMAL_SPECIES[id];
      const wanted = world.herds?.[id] ?? species.herds;
      const homes = findHomes(species, this.ground, salt + speciesIndex * 40, wanted, taken);
      homes.forEach((home, i) => {
        taken.push(home);
        const seed = salt + speciesIndex * 100 + i * 10;
        const herd: Herd = { species, animals: [], home, focus: home.clone(), timer: 20 + 40 * cellRandom(seed, 1, 1), seed, moves: 0 };
        for (let k = 0; k < species.herdSize; k++) {
          const animal = new Animal(species, this.makeRig(id), herd, seed + k);
          const at = k === 0 ? home : nearby(this.ground, species, home, species.spread, seed + k, 0);
          animal.position.set(at.x, world.terrain.heightAt(at.x, at.z), at.z);
          animal.heading = cellRandom(seed + k, 3, 5) * TAU;
          animal.rest();
          animal.timer *= 0.2 + 0.8 * cellRandom(seed + k, 1, 2);
          herd.animals.push(animal);
          this.animals.push(animal);
          this.object.add(animal.rig.object);
        }
        this.herds.push(herd);
      });
    });
    // Já na pose e no chão antes do primeiro quadro
    for (const animal of this.animals) animal.update(1e-4, 0, this.ground, null);
  }

  /** Todo frame. `watcher`: onde está a Nagi (os animais fogem dela); `eye`: de onde se vê. */
  update(dt: number, time: number, watcher: THREE.Vector3 | null, eye?: THREE.Vector3): void {
    if (dt <= 0) return;
    const step = Math.min(dt, 0.05);
    for (const herd of this.herds) {
      const sp = herd.species;
      const nearest = watcher ? Math.min(...herd.animals.map((a) => a.position.distanceTo(watcher))) : Infinity;
      if (watcher && nearest < sp.scare) {
        // Um se assusta, e dispara todo o grupo que ainda está perto dela
        herd.animals.forEach((a, i) => {
          if (a.position.distanceTo(watcher) < sp.calm) a.startle(i * 0.12);
        });
      }
      const fleeing = herd.animals.filter((a) => a.state === 'flee');
      if (fleeing.length > 0) {
        // Cada um sossega quando está longe o bastante, ou encurralado sem ela chegar mais perto
        for (const a of fleeing) {
          const d = watcher ? a.position.distanceTo(watcher) : Infinity;
          if (a.fled > 1.5 && (d > sp.calm || (a.stalled > 2.5 && d > sp.scare * 1.15))) a.state = 'alert';
        }
        if (herd.animals.every((a) => a.state !== 'flee')) {
          // O grupo passa a viver onde foi parar
          herd.focus.set(0, 0, 0);
          for (const a of herd.animals) herd.focus.addScaledVector(a.position, 1 / herd.animals.length);
          herd.home.copy(herd.focus);
          herd.timer = 30 + 30 * cellRandom(herd.seed, herd.moves++, 3);
        }
      } else if (nearest < sp.alert) {
        for (const a of herd.animals) if (a.state !== 'alert') a.state = 'alert';
      } else {
        for (const a of herd.animals) if (a.state === 'alert') a.rest();
        herd.timer -= step;
        if (herd.timer <= 0) {
          // O grupo muda de lugar dentro do território
          herd.moves++;
          herd.timer = 35 + 50 * cellRandom(herd.seed, herd.moves, 4);
          const to = nearby(this.ground, sp, herd.home, sp.roam, herd.seed, herd.moves);
          herd.focus.copy(to);
          for (const a of herd.animals) a.timer = Math.min(a.timer, 4 * cellRandom(a.seed, herd.moves, 6));
        }
      }
    }
    const reach = SIGHT * this.range;
    this.frame++;
    this.animals.forEach((animal, i) => {
      // Longe da câmera o animal continua vivendo, mas não é desenhado e pensa menos vezes
      const seen = !eye || eye.distanceToSquared(animal.position) < reach * reach;
      if (seen) animal.update(step, time, this.ground, watcher);
      else if ((this.frame + i) % UNSEEN_EVERY === 0) animal.update(Math.min(step * UNSEEN_EVERY, 0.1), time, this.ground, watcher);
      if (eye) animal.rig.object.visible = seen;
    });
  }

  private makeRig(id: AnimalSpeciesId): AnimalRig {
    const species = ANIMAL_SPECIES[id];
    const gltf = this.models[id];
    if (!gltf) return referenceRig(species.skeleton);
    const object = cloneSkinned(gltf.scene);
    object.traverse((obj) => {
      // A caixa de recorte de malhas com pele não acompanha a animação
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) obj.frustumCulled = false;
    });
    const holder = new THREE.Group();
    holder.add(object);
    holder.name = `animal-${id}`;
    const rig = rigOf(object, species.skeleton);
    return { ...rig, object: holder };
  }
}

/** Carrega os modelos das espécies. Uma que ainda não foi gerada não derruba o mundo. */
export async function loadAnimalModels(load: (url: string) => Promise<GLTF>): Promise<AnimalModels> {
  const models: AnimalModels = {};
  await Promise.all(
    ANIMAL_SPECIES_IDS.map(async (id) => {
      try {
        models[id] = await load(animalModelUrl(id));
      } catch (err) {
        console.warn(`Animal "${id}" não carregou`, err);
      }
    }),
  );
  return models;
}

/**
 * Territórios de uma espécie, espalhados pelo mapa e sempre os mesmos: pontos onde ela pode pisar,
 * à distância certa das construções e com a mata do jeito que ela gosta, longe uns dos outros.
 */
function findHomes(species: AnimalSpecies, ground: AnimalGround, salt: number, wanted: number, taken: readonly THREE.Vector3[]): THREE.Vector3[] {
  if (wanted <= 0) return [];
  const { terrain } = ground.world;
  // Longe da borda: quem foge precisa de chão para onde correr
  const half = terrain.size / 2 - 28;
  const spots: { x: number; z: number; order: number }[] = [];
  for (let z = -half; z <= half; z += 6) {
    for (let x = -half; x <= half; x += 6) {
      if (!ground.walkable(x, z, species) || terrain.slopeAt(x, z) > species.slope * 0.6) continue;
      if (ground.world.seaLevel !== undefined && terrain.heightAt(x, z) < ground.world.seaLevel + 2.5) continue;
      const sites = ground.siteDistance(x, z);
      if (sites < species.sites[0] || sites > species.sites[1]) continue;
      const trees = ground.treesNear(x, z, 10);
      if (trees < species.trees[0] || trees > species.trees[1]) continue;
      if (ground.world.avoid?.some((a) => Math.hypot(a.x - x, a.z - z) < a.radius)) continue;
      // Tem de haver chão em volta para o grupo se espalhar
      let room = 0;
      for (let k = 0; k < 8; k++) {
        const a = (k / 8) * TAU;
        if (ground.walkable(x + Math.sin(a) * species.spread, z + Math.cos(a) * species.spread, species)) room++;
      }
      if (room < 6) continue;
      spots.push({ x, z, order: cellRandom(Math.round(x), Math.round(z), salt) });
    }
  }
  spots.sort((a, b) => a.order - b.order);
  const chosen: THREE.Vector3[] = [];
  for (const s of spots) {
    if (chosen.length >= wanted) break;
    const apart = (list: readonly THREE.Vector3[], d: number): boolean => list.every((c) => Math.hypot(c.x - s.x, c.z - s.z) >= d);
    if (apart(chosen, 40) && apart(taken, 18)) chosen.push(new THREE.Vector3(s.x, terrain.heightAt(s.x, s.z), s.z));
  }
  return chosen;
}

/** Um ponto onde a espécie pode pisar, a até `radius` de `center`; sem nenhum, o próprio centro. */
function nearby(ground: AnimalGround, species: AnimalSpecies, center: THREE.Vector3, radius: number, seed: number, turn: number): THREE.Vector3 {
  for (let i = 0; i < 10; i++) {
    const a = cellRandom(seed, turn * 16 + i, 31) * TAU;
    const r = radius * (0.35 + 0.65 * cellRandom(seed, turn * 16 + i, 32));
    const x = center.x + Math.sin(a) * r;
    const z = center.z + Math.cos(a) * r;
    if (ground.walkable(x, z, species)) return new THREE.Vector3(x, ground.world.terrain.heightAt(x, z), z);
  }
  return center.clone();
}

/** O mesmo ângulo, entre -π e π. */
function wrap(angle: number): number {
  return Math.atan2(Math.sin(angle), Math.cos(angle));
}

/** Menor giro (rad) de `from` até `to`. */
function angleTo(from: number, to: number): number {
  return Math.atan2(Math.sin(to - from), Math.cos(to - from));
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

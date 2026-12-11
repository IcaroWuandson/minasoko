import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { poseBiped, restBipedPose } from '../characters/biped-pose';
import { createFigure, referenceFigure, type Figure } from '../characters/figure';
import { Perlin } from '../core/noise';
import { cellRandom } from '../core/random';
import type { EnemyGround } from '../enemies/enemy-plan';
import { ACTS, poseAct, type ActInfo, type ActPose } from './villager-acts';
import { VILLAGER_KINDS, VILLAGER_KIND_IDS, VILLAGER_TINTS, villagerModelUrl, type VillagerKind, type VillagerKindId } from './villager-kinds';
import { planVillagers, villagerGround, type VillagerPost, type VillagerWorld } from './villager-plan';
import { createVillagerProp } from './villager-props';

/** Os .glb que carregaram (sem o modelo, o aldeão existe do mesmo jeito, só não é desenhado). */
export type VillagerModels = Partial<Record<VillagerKindId, GLTF>>;

/** work: trabalhando · rest: parado no posto · walk: andando · pause: parado num ponto da rota · greet: cumprimentando a Nagi */
export type VillagerState = 'work' | 'rest' | 'walk' | 'pause' | 'greet';

const noise = new Perlin(5163);
const TAU = Math.PI * 2;
const DEG = Math.PI / 180;
const Y = new THREE.Vector3(0, 1, 0);
/** Além disto da câmera ninguém é desenhado nem animado (m), vezes o alcance do nível de qualidade. */
const SIGHT = 120;
/** A esta distância ele nota a Nagi e a acompanha com a cabeça (m). */
const NOTICE = 6;
/** Mais perto que isto ele a cumprimenta; quem trabalha parado larga o serviço enquanto ela está ali (m). */
const GREET_NEAR = 3.5;
/** Quanto dura o cumprimento (s). */
const GREET = 2.4;
/** Quanto quem carrega fica em cada ponta, pegando ou largando o fardo (s). */
const HANDLING = 3.2;
/** Descansando, a ferramenta fica em pé: o cabo quase a prumo, a ponta no chão um palmo à frente. */
const UPRIGHT = new THREE.Vector3(-0.03, -1, 0.12).normalize();
/** Quanto a ponta da ferramenta fica abaixo da mão direita, ao longo do cabo (m: mínimo, máximo). */
const REACH: Record<string, [number, number]> = { broom: [0.35, 1.1], hoe: [0.7, 1.05] };

const right = new THREE.Vector3();
const left = new THREE.Vector3();
const dir = new THREE.Vector3();
const tinted = new WeakMap<THREE.Material, Map<string, THREE.Material>>();

function angleDiff(from: number, to: number): number {
  return Math.atan2(Math.sin(to - from), Math.cos(to - from));
}

function ease(rate: number, dt: number): number {
  return 1 - Math.exp(-dt * rate);
}

/** O material do modelo multiplicado por um tom; um por (material, tom), compartilhado entre os aldeões. */
function tint(material: THREE.Material, color: string): THREE.Material {
  if (color === '#ffffff') return material;
  let byColor = tinted.get(material);
  if (!byColor) tinted.set(material, (byColor = new Map()));
  let out = byColor.get(color);
  if (!out) {
    out = material.clone();
    (out as THREE.MeshLambertMaterial).color.set(color);
    byColor.set(color, out);
  }
  return out;
}

/**
 * Um aldeão no mundo: gente comum, cuidando da vida. Não luta, não foge e não fala; nota a Nagi
 * quando ela chega perto, acompanha com a cabeça e cumprimenta.
 */
export class Villager {
  readonly figure: Figure;
  readonly object = new THREE.Group();
  readonly position = new THREE.Vector3();
  readonly kind: VillagerKind;
  readonly info: ActInfo;
  /** A ferramenta das duas mãos (vassoura, enxada), se o trabalho tem uma. */
  readonly tool: THREE.Object3D | null = null;
  /** O fardo de quem carrega: só aparece quando está no ombro. */
  readonly bale: THREE.Object3D | null = null;
  state: VillagerState = 'rest';
  facing: number;
  speed = 0;
  /** Com o fardo no ombro. */
  carrying = false;
  /** Para onde a cabeça está virada (graus; positivo = para a esquerda dele). */
  glance = 0;

  private readonly pose = restBipedPose();
  private readonly act: ActPose;
  private readonly seed: number;
  private readonly size: number;
  private draws = 0;
  private next = 0;
  /** Segundos que faltam parado num ponto da rota. */
  private wait = 0;
  /** Chegou a uma ponta e ainda não pegou nem largou o fardo. */
  private swap = false;
  /** Trabalhando (ou querendo trabalhar) e quanto falta para trocar. */
  private busy = true;
  private timer = 0;
  /** Segundos que faltam do cumprimento, e até poder cumprimentar de novo. */
  private greet = 0;
  private cooldown = 0;
  private pitch = 0;
  private stoop = 0;

  constructor(
    readonly post: VillagerPost,
    private readonly ground: EnemyGround,
    gltf: GLTF | null,
    readonly index: number,
  ) {
    const { def } = post;
    this.kind = VILLAGER_KINDS[def.model];
    this.info = ACTS[def.act];
    this.seed = index * 5.77 + 2.3;
    this.figure = gltf ? createFigure(gltf, this.kind.skeleton) : referenceFigure(this.kind.skeleton);
    const color = VILLAGER_TINTS[Math.floor(this.random() * VILLAGER_TINTS.length)];
    this.figure.object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh) mesh.material = tint(mesh.material as THREE.Material, color);
      o.castShadow = true;
    });
    // Nem todos do mesmo tamanho
    this.size = 0.95 + 0.09 * this.random();
    this.object.scale.setScalar(this.size);
    this.object.add(this.figure.object);
    this.object.name = `villager-${def.act}`;
    this.act = { work: 0, time: this.random() * 10, load: 0, seat: (def.seat ?? 0) / this.size };

    const scale = this.kind.skeleton.measures.body / 1.68;
    if (this.info.tool) {
      this.tool = createVillagerProp(this.info.tool);
      this.object.add(this.tool);
    }
    if (def.act === 'carry') {
      this.bale = createVillagerProp('bale');
      this.bale.position.set(-this.kind.skeleton.measures.shoulder * 0.82, 0.335 * scale, 0.02);
      this.bale.visible = false;
      this.figure.bones.chest.add(this.bale);
    }
    if (def.extra) {
      const extra = createVillagerProp(def.extra);
      if (this.info.walks) {
        // pendurado na mão esquerda, pela alça
        extra.position.set(0, -this.kind.skeleton.measures.grip - 0.35, 0.01);
        this.figure.bones.hand_L.add(extra);
      } else {
        extra.position.set(0.46, 0, 0.22);
        this.object.add(extra);
      }
    }

    this.facing = post.facing;
    this.position.set(post.x, 0, post.z);
    this.timer = this.span(this.info.work) * this.random();
    if (def.act === 'carry') {
      // começa numa ponta, pegando o primeiro fardo
      this.wait = HANDLING;
      this.swap = true;
    }
    this.next = post.route.length > 1 ? 1 : 0;
    this.update(0, 0, null);
  }

  /** Sorteio repetível: o mesmo aldeão tira sempre a mesma sequência. */
  private random(): number {
    return cellRandom(this.index * 31 + 7, this.draws++, 613);
  }

  private span([min, max]: [number, number]): number {
    return min + (max - min) * this.random();
  }

  /** `player`: os pés da Nagi, ou `null` se ela não está no mapa. */
  update(dt: number, time: number, player: THREE.Vector3 | null): void {
    const { kind, info, pose, act, position } = this;
    const walker = info.walks;

    // A Nagi por perto: onde ela está em relação ao rosto dele
    let near = Infinity;
    let bearing = 0;
    if (player) {
      near = Math.hypot(player.x - position.x, player.z - position.z);
      bearing = angleDiff(this.facing, Math.atan2(player.x - position.x, player.z - position.z));
    }
    this.cooldown -= dt;
    if (this.greet > 0) this.greet -= dt;
    else if (near < GREET_NEAR && this.cooldown <= 0 && Math.abs(bearing) < 1.7) {
      this.greet = GREET;
      this.cooldown = 22 + 14 * this.random();
    }
    const greeting = this.greet > 0;

    if (walker) this.walk(dt, greeting);
    else this.labor(dt, greeting || near < GREET_NEAR);

    // Cabeça: segue a Nagi se ela está perto e à vista; senão, parado, olha em volta devagar
    const aware = near < NOTICE && Math.abs(bearing) < 2.1;
    const idle = this.state !== 'walk' && act.work < 0.5;
    const sweep = noise.noise2(time * 0.2 + this.seed * 3.1, this.seed) * 2.2;
    const wanted = aware ? THREE.MathUtils.clamp(bearing / DEG, -75, 75) : idle ? THREE.MathUtils.clamp(sweep, -1, 1) * info.glance : 0;
    this.glance += (wanted - this.glance) * ease(aware ? 4 : 2.2, dt);
    this.pitch += ((aware ? 0 : info.pitch * act.work) - this.pitch) * ease(3, dt);

    // Reverência: inteira para quem está de mãos livres, um aceno de cabeça para quem está ocupado
    const g = greeting ? Math.sin(Math.PI * THREE.MathUtils.clamp(1 - this.greet / GREET, 0, 1)) ** 2 : 0;
    const free = (walker && !this.carrying) || this.post.def.act === 'sit' ? 0.55 : 0.22;

    act.load += ((this.carrying ? 1 : 0) - act.load) * ease(7, dt);
    pose.time = time + this.seed;
    pose.headYaw = this.glance;
    pose.headPitch = this.pitch;
    pose.bow = Math.max(g * free, this.stoop);
    pose.move += (Math.min(1, this.speed / kind.speed || 0) - pose.move) * ease(6, dt);
    pose.phase = (pose.phase + (this.speed * dt * TAU) / (kind.style.stride * this.size)) % TAU;
    poseBiped(this.figure, kind.style, pose);
    poseAct(this.post.def.act, this.figure, act);

    this.object.position.copy(position);
    this.object.rotation.y = this.facing;
    if (this.bale) this.bale.visible = this.carrying;
    if (this.tool) this.holdTool();
  }

  /** Quem trabalha parado: alterna trabalho e descanso, e para quando a Nagi chega perto. */
  private labor(dt: number, interrupted: boolean): void {
    const { info, act, position } = this;
    this.timer -= dt;
    if (this.timer <= 0) {
      this.busy = !this.busy;
      this.timer = this.span(this.busy ? info.work : info.rest);
    }
    act.work += ((this.busy && !interrupted ? 1 : 0) - act.work) * ease(3, dt);
    act.time += dt * act.work;
    this.state = this.greet > 0 ? 'greet' : act.work > 0.5 ? 'work' : 'rest';
    this.speed = 0;
    position.y = this.ground.heightAt(position.x, position.z);
  }

  /** Quem anda: vai de ponto em ponto pela rota; nas paradas, olha em volta (ou troca o fardo). */
  private walk(dt: number, greeting: boolean): void {
    const { kind, post, position } = this;
    const carry = post.def.act === 'carry';
    let wanted = 0;
    this.stoop = 0;
    if (greeting) this.state = 'greet';
    else if (this.wait > 0) {
      this.wait -= dt;
      this.state = 'pause';
      if (carry) {
        // Curva-se, pega (ou larga) o fardo lá embaixo e endireita
        const u = THREE.MathUtils.clamp((HANDLING - this.wait) / 2, 0, 1);
        this.stoop = 0.85 * Math.sin(Math.PI * u) ** 2;
        if (this.swap && u >= 0.5) {
          this.carrying = !this.carrying;
          this.swap = false;
        }
      }
    } else {
      this.state = 'walk';
      const to = post.route[this.next];
      const dx = to.x - position.x;
      const dz = to.z - position.z;
      const turn = angleDiff(this.facing, Math.atan2(dx, dz));
      this.facing += THREE.MathUtils.clamp(turn * ease(6, dt), -3 * dt, 3 * dt);
      // Nas esquinas ele gira quase no lugar antes de seguir; com o fardo, vai mais devagar
      wanted = kind.speed * (this.carrying ? 0.82 : 1) * THREE.MathUtils.clamp(1.3 - Math.abs(turn) / 0.9, 0.12, 1);
      if (Math.hypot(dx, dz) < 0.35) {
        if (to.stop) {
          this.wait = carry ? HANDLING : 3 + 5 * this.random();
          this.swap = carry;
        }
        this.next = (this.next + 1) % post.route.length;
      }
    }
    this.speed += (wanted - this.speed) * ease(5, dt);
    position.x += Math.sin(this.facing) * this.speed * dt;
    position.z += Math.cos(this.facing) * this.speed * dt;
    position.y = this.ground.heightAt(position.x, position.z);
  }

  /**
   * Põe a ferramenta nas mãos: trabalhando, o cabo passa pelas duas (da esquerda, em cima, para a
   * direita, embaixo); descansando, fica em pé na direita. A ponta desce pelo cabo até o chão.
   */
  private holdTool(): void {
    const tool = this.tool!;
    const { bones, skeleton } = this.figure;
    const grip = skeleton.measures.grip;
    this.object.updateMatrixWorld(true);
    this.object.worldToLocal(bones.hand_R.localToWorld(right.set(0, -grip, 0.01)));
    this.object.worldToLocal(bones.hand_L.localToWorld(left.set(0, -grip, 0.01)));
    dir.subVectors(right, left).normalize().multiplyScalar(this.act.work).addScaledVector(UPRIGHT, 1 - this.act.work).normalize();
    const [min, max] = REACH[this.info.tool!];
    const reach = dir.y < -0.05 ? THREE.MathUtils.clamp(right.y / -dir.y, min, max) : max;
    tool.position.copy(right).addScaledVector(dir, reach);
    tool.quaternion.setFromUnitVectors(Y, dir.negate());
  }
}

/** Todos os aldeões de um mapa. */
export class Villagers {
  readonly object = new THREE.Group();
  readonly villagers: Villager[] = [];
  readonly ground: EnemyGround;
  /** Multiplica a distância até onde são desenhados (nível de qualidade). */
  range = 1;

  constructor(models: VillagerModels, world: VillagerWorld) {
    this.ground = villagerGround(world);
    this.object.name = 'villagers';
    planVillagers(world, this.ground).forEach((post, i) => {
      const villager = new Villager(post, this.ground, models[post.def.model] ?? null, i);
      this.villagers.push(villager);
      this.object.add(villager.object);
    });
  }

  /** `player`: os pés da Nagi. `eye`: a câmera; quem está longe demais não é animado nem desenhado. */
  update(dt: number, time: number, player: THREE.Vector3 | null = null, eye?: THREE.Vector3): void {
    const far = SIGHT * this.range;
    for (const villager of this.villagers) {
      const seen = !eye || villager.position.distanceTo(eye) < far;
      villager.object.visible = seen;
      if (seen) villager.update(dt, time, player);
    }
  }
}

/** Carrega os modelos dos aldeões; o que falhar fica de fora, sem derrubar o mapa. */
export async function loadVillagerModels(load: (url: string) => Promise<GLTF>): Promise<VillagerModels> {
  const models: VillagerModels = {};
  await Promise.all(
    VILLAGER_KIND_IDS.map(async (id) => {
      try {
        models[id] = await load(villagerModelUrl(id));
      } catch (err) {
        console.warn(`O modelo do aldeão "${id}" não carregou`, err);
      }
    }),
  );
  return models;
}

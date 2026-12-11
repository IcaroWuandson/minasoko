import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { poseBiped, restBipedPose } from '../characters/biped-pose';
import { createFigure, referenceFigure, type Figure } from '../characters/figure';
import { Perlin } from '../core/noise';
import { ENEMY_KINDS, ENEMY_KIND_IDS, enemyModelUrl, type EnemyKind, type EnemyKindId } from './enemy-kinds';
import { EnemyGround, planEnemies, type EnemyPost, type EnemyWorld } from './enemy-plan';

/** Os .glb que carregaram (sem o modelo, o inimigo existe do mesmo jeito, só não é desenhado). */
export type EnemyModels = Partial<Record<EnemyKindId, GLTF>>;

/** walk: indo para o próximo ponto da ronda · watch: parado, olhando em volta · drift: pairando · coil: na beira d'água */
export type EnemyState = 'walk' | 'watch' | 'drift' | 'coil';

const noise = new Perlin(9241);
const TAU = Math.PI * 2;
const DEG = Math.PI / 180;
const X = new THREE.Vector3(1, 0, 0);
const Y = new THREE.Vector3(0, 1, 0);
const q = new THREE.Quaternion();
/** Quanto quem paira fica acima da água (m). */
const HOVER = 0.12;
/** Além disto da câmera ninguém é desenhado nem animado (m). */
const FAR = 170;

function angleDiff(from: number, to: number): number {
  return Math.atan2(Math.sin(to - from), Math.cos(to - from));
}

/**
 * Um inimigo no mundo. Por enquanto só existe: faz a ronda, monta guarda, paira ou espreita.
 * Não vê a Nagi, não ouve e não ataca; isso entra com as mecânicas de furtividade e combate.
 */
export class Enemy {
  readonly figure: Figure;
  readonly object = new THREE.Group();
  readonly position = new THREE.Vector3();
  state: EnemyState;
  facing: number;
  speed = 0;

  private readonly pose = restBipedPose();
  private readonly seed: number;
  private next = 0;
  /** Segundos que faltam parado, olhando em volta. */
  private wait: number;
  private glance = 0;
  /** Inclinação do chão atrás da nure-onna (graus; negativa = desce). */
  private slope = 0;

  constructor(
    readonly kind: EnemyKind,
    readonly post: EnemyPost,
    private readonly ground: EnemyGround,
    gltf: GLTF | null,
    index: number,
  ) {
    this.figure = gltf ? createFigure(gltf, kind.skeleton) : referenceFigure(kind.skeleton);
    this.object.add(this.figure.object);
    this.object.name = `enemy-${kind.id}`;
    this.object.traverse((o) => {
      o.castShadow = kind.mover !== 'floater';
    });
    this.seed = index * 7.31 + 1.7;
    this.facing = post.facing;
    const start = post.route[0];
    this.position.set(start.x, 0, start.z);
    this.state = kind.mover === 'floater' ? 'drift' : kind.mover === 'serpent' ? 'coil' : post.route.length > 1 ? 'walk' : 'watch';
    this.wait = post.route.length > 1 ? 0 : Infinity;
    this.next = post.route.length > 1 ? 1 : 0;
    this.update(0, 0);
  }

  update(dt: number, time: number): void {
    const { kind, pose } = this;
    if (kind.mover === 'walker') this.walk(dt);
    else if (kind.mover === 'floater') this.drift(dt, time);
    else this.coil();

    // Parado, a cabeça varre devagar de um lado para o outro, com pausas
    const idle = this.state !== 'walk';
    const sweep = noise.noise2(time * 0.22 + this.seed * 3.1, this.seed) * 2.2;
    const wanted = idle ? THREE.MathUtils.clamp(sweep, -1, 1) * kind.glance : 0;
    this.glance += (wanted - this.glance) * (1 - Math.exp(-dt * 2.5));
    pose.time = time + this.seed;
    pose.headYaw = this.glance;
    pose.move += (Math.min(1, this.speed / kind.speed || 0) - pose.move) * (1 - Math.exp(-dt * 6));
    pose.phase = (pose.phase + (this.speed * dt * TAU) / kind.style.stride) % TAU;
    poseBiped(this.figure, kind.style, pose);
    this.finishPose(time);

    this.object.position.copy(this.position);
    this.object.rotation.y = this.facing;
  }

  /** Ronda: anda até o próximo ponto, para, olha em volta, segue. Com um ponto só, é sentinela. */
  private walk(dt: number): void {
    const { kind, post, position } = this;
    let wanted = 0;
    if (this.wait > 0) {
      this.wait -= dt;
      this.state = 'watch';
      if (post.route.length === 1) this.facing += angleDiff(this.facing, post.facing) * (1 - Math.exp(-dt * 2));
    } else {
      this.state = 'walk';
      const to = post.route[this.next];
      const dx = to.x - position.x;
      const dz = to.z - position.z;
      const dist = Math.hypot(dx, dz);
      const turn = angleDiff(this.facing, Math.atan2(dx, dz));
      this.facing += THREE.MathUtils.clamp(turn * (1 - Math.exp(-dt * 6)), -3.2 * dt, 3.2 * dt);
      // Nas esquinas ele gira quase no lugar antes de seguir
      wanted = kind.speed * THREE.MathUtils.clamp(1.3 - Math.abs(turn) / 0.9, 0.12, 1);
      if (dist < 0.35) {
        this.next = (this.next + 1) % post.route.length;
        // De vez em quando para na esquina e olha em volta
        if (noise.noise2(this.next * 5.3 + this.seed, position.x * 0.37 + position.z * 0.11) > -0.15) this.wait = 3.5 + 4 * Math.abs(Math.sin(this.seed * 12.9 + this.next));
      }
    }
    this.speed += (wanted - this.speed) * (1 - Math.exp(-dt * 5));
    position.x += Math.sin(this.facing) * this.speed * dt;
    position.z += Math.cos(this.facing) * this.speed * dt;
    position.y = this.ground.heightAt(position.x, position.z);
  }

  /** À deriva sobre a água, sem nunca chegar ao raso: o rumo muda devagar e volta para o centro. */
  private drift(dt: number, time: number): void {
    const { kind, post, position } = this;
    const home = post.route[0];
    const out = Math.hypot(position.x - home.x, position.z - home.z);
    const back = Math.atan2(home.x - position.x, home.z - position.z);
    const whim = post.facing + noise.noise2(time * 0.05 + this.seed, 4.2) * TAU * 1.5;
    // Quanto mais longe do centro, mais o rumo é o de volta
    const pull = THREE.MathUtils.smoothstep(out, (post.drift ?? 6) * 0.5, post.drift ?? 6);
    const heading = whim + angleDiff(whim, back) * pull;
    this.facing += THREE.MathUtils.clamp(angleDiff(this.facing, heading) * (1 - Math.exp(-dt * 1.5)), -0.9 * dt, 0.9 * dt);
    // Vai e para: desliza um trecho, fica um tempo parado sobre a água
    const wanted = kind.speed * THREE.MathUtils.smoothstep(noise.noise2(time * 0.09 + this.seed * 2, 8.8), -0.25, 0.2);
    this.speed += (wanted - this.speed) * (1 - Math.exp(-dt * 1.2));
    position.x += Math.sin(this.facing) * this.speed * dt;
    position.z += Math.cos(this.facing) * this.speed * dt;
    const floor = this.ground.heightAt(position.x, position.z);
    const depth = Math.max(0, this.ground.world.waterDepth(position.x, floor, position.z));
    position.y = floor + depth + HOVER + 0.05 * Math.sin(time * 1.1 + this.seed);
    this.state = 'drift';
  }

  /** Na beira: não sai do lugar. */
  private coil(): void {
    const { position } = this;
    position.y = this.ground.heightAt(position.x, position.z);
    // A serpente acompanha o fundo, que desce para trás dela
    const back = this.ground.heightAt(position.x - Math.sin(this.facing) * 2.5, position.z - Math.cos(this.facing) * 2.5);
    this.slope = THREE.MathUtils.clamp(Math.atan2(back - position.y, 2.5) / DEG, -22, 8);
    this.speed = 0;
    this.state = 'coil';
  }

  /** O que cada um tem de seu, por cima da pose comum. */
  private finishPose(time: number): void {
    const b = this.figure.bones;
    const t = time + this.seed;
    const set = (name: string, x: number, y = 0): void => {
      b[name].quaternion.setFromAxisAngle(Y, y * DEG).multiply(q.setFromAxisAngle(X, x * DEG));
    };
    if (this.kind.id === 'kurozumi-soldier') {
      // A lança fica em pé: o braço que a segura não balança
      set('upperArm_R', 0);
      set('forearm_R', 0);
      set('hand_R', 0);
    } else if (this.kind.id === 'funayurei') {
      // Os braços pendem à frente, a concha na mão; a barra do quimono fica para trás quando desliza
      const drag = (this.speed / this.kind.speed) * 14;
      const sway = Math.sin(t * 0.9);
      set('upperArm_L', -24 - 3 * sway);
      set('forearm_L', -22);
      set('upperArm_R', -34 + 3 * sway);
      set('forearm_R', -30);
      set('thigh_L', 3 + drag + 2.5 * sway);
      set('thigh_R', 3 + drag - 2.5 * Math.sin(t * 0.9 + 1.1));
      set('shin_L', drag * 0.8);
      set('shin_R', drag * 0.8);
      set('spine', 5 + drag * 0.3);
      set('neck', 12, this.pose.headYaw * 0.4);
    } else if (this.kind.id === 'nure-onna') {
      // O tronco balança devagar; a serpente ondula do meio para a ponta, dentro d'água
      const lean = Math.sin(t * 0.5) * 5;
      b.hips.quaternion.setFromAxisAngle(Y, lean * 1.6 * DEG);
      set('spine', 4 + 2 * Math.sin(t * 0.7), -lean);
      set('upperArm_L', -8 + 4 * Math.sin(t * 0.6));
      set('upperArm_R', -8 - 4 * Math.sin(t * 0.6 + 0.8));
      let before = 0;
      for (let i = 3; i <= 8; i++) {
        const heading = (4 + (i - 2) * 4.5) * Math.sin(t * 1.3 - i * 0.85);
        set(`tail_${i}`, i === 3 ? this.slope : 0, heading - before);
        before = heading;
      }
    }
  }
}

/** Todos os inimigos de um mapa. */
export class Enemies {
  readonly object = new THREE.Group();
  readonly enemies: Enemy[] = [];
  readonly ground: EnemyGround;

  constructor(models: EnemyModels, world: EnemyWorld) {
    this.ground = new EnemyGround(world);
    this.object.name = 'enemies';
    planEnemies(world, this.ground).forEach((post, i) => {
      const enemy = new Enemy(ENEMY_KINDS[post.kind], post, this.ground, models[post.kind] ?? null, i);
      this.enemies.push(enemy);
      this.object.add(enemy.object);
    });
  }

  /** `eye`: a câmera; quem está longe demais não é animado nem desenhado. */
  update(dt: number, time: number, eye?: THREE.Vector3): void {
    for (const enemy of this.enemies) {
      const seen = !eye || enemy.position.distanceTo(eye) < FAR;
      enemy.object.visible = seen;
      if (seen) enemy.update(dt, time);
    }
  }
}

/** Carrega os modelos dos inimigos; o que falhar fica de fora, sem derrubar o mapa. */
export async function loadEnemyModels(load: (url: string) => Promise<GLTF>): Promise<EnemyModels> {
  const models: EnemyModels = {};
  await Promise.all(
    ENEMY_KIND_IDS.map(async (id) => {
      try {
        models[id] = await load(enemyModelUrl(id));
      } catch (err) {
        console.warn(`O modelo do inimigo "${id}" não carregou`, err);
      }
    }),
  );
  return models;
}

import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RAPIER, type Physics } from '../core/physics';
import { poseBiped, restBipedPose, type BipedStyle } from '../characters/biped-pose';
import { createFigure, modelUrl, referenceFigure, type Figure, type FigureSkeleton } from '../characters/figure';
import skeletonData from '../data/mogu-skeleton.json';
import type { MoguAct } from './bond-director';
import { BOW_SPILL_AT, FACING_ACTS, GESTURE_TIME, restGesture, sampleGesture } from './mogu-gestures';

export const MOGU_SKELETON = skeletonData as FigureSkeleton;
export const MOGU_MODEL_URL = modelUrl('mogu');

/** Os números do Mogu: tamanho, passo, e o prato d'água. */
export const moguConfig = {
  radius: 0.2,
  height: 0.9,
  /** Começa a andar atrás da Nagi quando ela passa disto, e para ao chegar a `near` (m). */
  far: 3.2,
  near: 1.8,
  walkSpeed: 1.7,
  /** Correndo, quando ela se afasta mais que `hurry` (m). */
  runSpeed: 5.4,
  hurry: 7,
  swimSpeed: 2.6,
  /** Com o prato vazio ele mal se arrasta. */
  drySlow: 0.45,
  /** Passou disto (m), ele reaparece logo atrás dela. */
  lost: 42,
  /** Quanto do corpo fica debaixo d'água nadando, dos pés para cima (m). */
  floatLine: 0.6,
  /** Fundura em que começa e em que para de nadar (m). */
  swimIn: 0.56,
  swimOut: 0.44,
  /** Segundos para o prato secar em terra e para encher na água. */
  drain: 300,
  fill: 5,
  /** Prato abaixo disto: ele sai para buscar água, se houver a menos de `reach` metros. */
  thirsty: 0.2,
  reach: 26,
  gravity: 24,
  /** Chamado pela Nagi: por estes segundos ele vem correndo e para mais perto (`callNear`, m). */
  callTime: 6,
  callNear: 1.4,
  /** Quanto do prato derrama numa reverência. */
  bowSpill: 0.25,
};
const cfg = moguConfig;

const STYLE: BipedStyle = { stride: 0.8, knee: 55, arms: 26, waddle: 5, elbow: 14 };
const QUERY_FLAGS = RAPIER.QueryFilterFlags.EXCLUDE_SENSORS | RAPIER.QueryFilterFlags.EXCLUDE_DYNAMIC;
const DOWN = { x: 0, y: -1, z: 0 };
const TAU = Math.PI * 2;
const DEG = Math.PI / 180;
const AXIS_X = new THREE.Vector3(1, 0, 0);
const AXIS_Z = new THREE.Vector3(0, 0, 1);
const qx = new THREE.Quaternion();
const qz = new THREE.Quaternion();

/** follow: atrás da Nagi · refill: foi buscar água para o prato */
export type MoguGoal = 'follow' | 'refill';

/** O que o Mogu sabe do mundo. */
export interface MoguWorld {
  /** Quanto de água tem acima do ponto (m). */
  waterDepth: (x: number, y: number, z: number) => number;
}

function angleDiff(from: number, to: number): number {
  return Math.atan2(Math.sin(to - from), Math.cos(to - from));
}

/**
 * O Mogu no mundo: anda atrás da Nagi, nada quando a água cobre, e leva no alto da cabeça o prato
 * d'água, que seca em terra e enche na água. Não fala com palavras: responde com gestos (`act`).
 * Não luta e não é obstáculo: a Nagi e a câmera passam por ele.
 */
export class Mogu {
  readonly object = new THREE.Group();
  readonly figure: Figure;
  readonly body: RAPIER.RigidBody;
  readonly collider: RAPIER.Collider;
  readonly velocity = new THREE.Vector3();
  /** Água no prato, de 0 a 1. */
  dish = 1;
  goal: MoguGoal = 'follow';
  swimming = false;
  grounded = false;
  facing = 0;
  /** Quantas vezes reapareceu atrás da Nagi por ter ficado para trás. */
  catchUps = 0;

  private readonly cc: RAPIER.KinematicCharacterController;
  private readonly half = cfg.height / 2 - cfg.radius;
  private readonly prevPos = new THREE.Vector3();
  private readonly currPos = new THREE.Vector3();
  private readonly target = new THREE.Vector3();
  private readonly water = new THREE.Vector3();
  private readonly pose = restBipedPose();
  private readonly ignore: (c: RAPIER.Collider) => boolean;
  private prevFacing = 0;
  private moving = false;
  private stuck = 0;
  private detour = 0;
  private detourTime = 0;
  private searchWait = 0;
  private depth = 0;
  private speed = 0;
  private swimBlend = 0;
  private lookYaw = 0;
  /** O gesto em andamento, há quanto tempo (s) e para onde ele se dirige (null = para a Nagi). */
  private acting: MoguAct | null = null;
  private actTime = 0;
  private actTarget: THREE.Vector3 | null = null;
  private readonly actPoint = new THREE.Vector3();
  private readonly gesture = restGesture();
  private called = 0;
  private lookUp = 0;

  /** `gltf`: o modelo; sem ele (nos testes) só o esqueleto. `nagi`: o colisor dela, que ele atravessa. */
  constructor(
    private readonly physics: Physics,
    private world: MoguWorld,
    at: THREE.Vector3,
    gltf: GLTF | null = null,
    nagi: RAPIER.Collider | null = null,
  ) {
    this.figure = gltf ? createFigure(gltf, MOGU_SKELETON) : referenceFigure(MOGU_SKELETON);
    this.object.add(this.figure.object);
    this.object.name = 'mogu';
    this.object.traverse((o) => {
      o.castShadow = true;
    });

    const rapier = physics.world;
    this.body = rapier.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased());
    // Sensor: ninguém esbarra nele, mas o controlador dele ainda esbarra no mundo
    this.collider = rapier.createCollider(RAPIER.ColliderDesc.capsule(this.half, cfg.radius).setSensor(true), this.body);
    this.ignore = (c) => c.handle !== nagi?.handle;
    this.cc = rapier.createCharacterController(0.02);
    this.cc.setUp({ x: 0, y: 1, z: 0 });
    this.cc.enableAutostep(0.3, 0.12, true);
    this.cc.enableSnapToGround(0.25);
    this.cc.setMaxSlopeClimbAngle(50 * DEG);
    this.cc.setMinSlopeSlideAngle(55 * DEG);
    this.place(at, 0);
  }

  /** Posição dos pés no último passo de física. */
  get feet(): THREE.Vector3 {
    return this.currPos;
  }

  /** Troca de mapa: o mundo é outro. */
  setWorld(world: MoguWorld): void {
    this.world = world;
    this.goal = 'follow';
  }

  /** Põe o Mogu de uma vez em `at` (os pés), virado para `facing`. */
  place(at: THREE.Vector3, facing = this.facing): void {
    this.body.setTranslation({ x: at.x, y: at.y + this.half + cfg.radius, z: at.z }, true);
    this.currPos.copy(at);
    this.prevPos.copy(at);
    this.velocity.set(0, 0, 0);
    this.speed = 0;
    this.facing = this.prevFacing = facing;
    this.moving = false;
    this.stuck = 0;
    this.detourTime = 0;
    this.depth = this.world.waterDepth(at.x, at.y, at.z);
    this.swimming = this.depth > cfg.swimIn;
    this.swimBlend = this.swimming ? 1 : 0;
  }

  /** O gesto que ele está fazendo, se algum. */
  get act(): MoguAct | null {
    return this.acting;
  }

  /**
   * Começa um gesto (o anterior é largado). `target`: para onde ele se vira e aponta; sem ele,
   * para a Nagi. Andando ou nadando o gesto some sozinho: as pernas mandam.
   */
  play(act: MoguAct, target: { x: number; y: number; z: number } | null = null): void {
    this.acting = act;
    this.actTime = 0;
    this.actTarget = target ? this.actPoint.set(target.x, target.y, target.z) : null;
  }

  /** A Nagi chamou: larga o que fazia e vem correndo até bem perto dela. */
  come(): void {
    this.called = cfg.callTime;
    this.goal = 'follow';
    this.searchWait = 8;
  }

  /** Derrama parte do prato (a reverência faz isso). */
  spill(amount: number): void {
    this.dish = Math.max(0, this.dish - amount);
  }

  /** Antes do physics.step(): decide para onde ir e move a cápsula. `nagi`: os pés dela. */
  fixedUpdate(dt: number, nagi: THREE.Vector3, nagiFacing = 0): void {
    const p = this.currPos;
    this.depth = this.world.waterDepth(p.x, p.y, p.z);
    if (this.swimming ? this.depth < cfg.swimOut : this.depth > cfg.swimIn) this.swimming = !this.swimming;

    // O prato: enche com ele na água, seca devagar em terra
    const wet = this.depth > 0.3;
    this.dish = THREE.MathUtils.clamp(this.dish + (wet ? dt / cfg.fill : -dt / cfg.drain), 0, 1);

    // O gesto anda no relógio da física; curvado até o fim, a água do prato escorre
    if (this.acting) {
      const before = this.actTime;
      this.actTime += dt;
      if (this.acting === 'bow' && before < BOW_SPILL_AT && this.actTime >= BOW_SPILL_AT && this.speed < 0.3 && !this.swimming) this.spill(cfg.bowSpill);
      if (this.actTime >= GESTURE_TIME[this.acting]) this.acting = null;
    }
    this.called = Math.max(0, this.called - dt);

    const away = Math.hypot(nagi.x - p.x, nagi.z - p.z);
    if (away > cfg.lost || this.stuck > 6 || p.y < nagi.y - 40) {
      this.catchUp(nagi, nagiFacing);
      return;
    }
    this.chooseGoal(dt, nagi, away);

    // Para onde, e a que passo
    const goal = this.goal === 'refill' ? this.water : nagi;
    this.target.set(goal.x - p.x, 0, goal.z - p.z);
    const dist = this.target.length();
    // Chamado, ele para mais perto dela e não espera ela se afastar para sair do lugar
    const near = this.called > 0 ? cfg.callNear : cfg.near;
    const far = this.called > 0 ? cfg.callNear + 0.3 : cfg.far;
    if (this.goal === 'refill') this.moving = true;
    else if (this.moving ? dist < near : dist > far) {
      this.moving = !this.moving;
      if (!this.moving) this.called = 0;
    }
    let wanted = 0;
    if (this.moving && dist > 0.05) {
      wanted = this.swimming ? cfg.swimSpeed : dist > cfg.hurry ? cfg.runSpeed : THREE.MathUtils.mapLinear(dist, cfg.near, cfg.hurry, cfg.walkSpeed, cfg.runSpeed * 0.7);
      wanted = Math.max(wanted, cfg.walkSpeed);
      if (this.called > 0 && !this.swimming && dist > 2.5) wanted = cfg.runSpeed;
      // Prato seco: fraco. Na água ele é ele mesmo de novo.
      if (!wet && this.dish < 0.05) wanted *= cfg.drySlow;
    }
    this.speed += (wanted - this.speed) * (1 - Math.exp(-dt * 6));

    // Travou em alguma coisa: tenta contornar por um lado, depois pelo outro
    let heading = dist > 0.05 ? Math.atan2(this.target.x, this.target.z) : this.facing;
    if (this.detourTime > 0) {
      this.detourTime -= dt;
      heading += this.detour;
    }
    if (this.speed > 0.05) {
      const turn = angleDiff(this.facing, heading);
      this.prevFacing = this.facing;
      this.facing += THREE.MathUtils.clamp(turn * (1 - Math.exp(-dt * 9)), -7 * dt, 7 * dt);
    } else {
      this.prevFacing = this.facing;
      // Parado de costas para ela: vira o corpo; o resto fica por conta da cabeça.
      // Num gesto dirigido a alguém (reverência, apontar), vira de frente para quem é
      const facing = this.acting !== null && FACING_ACTS.has(this.acting);
      const to = facing && this.actTarget ? this.actTarget : nagi;
      const turn = angleDiff(this.facing, Math.atan2(to.x - p.x, to.z - p.z));
      if (Math.abs(turn) > (facing ? 6 : 70) * DEG) this.facing += THREE.MathUtils.clamp(turn, -(facing ? 5 : 2.5) * dt, (facing ? 5 : 2.5) * dt);
    }
    this.velocity.x = Math.sin(this.facing) * this.speed;
    this.velocity.z = Math.cos(this.facing) * this.speed;

    // Na vertical: boia com a linha d'água na altura certa, ou cai
    const floating = this.depth > cfg.floatLine - 0.04;
    if (floating) this.velocity.y = THREE.MathUtils.clamp((this.depth - cfg.floatLine) * 5, -1.2, 1.5);
    else this.velocity.y = this.grounded ? 0 : Math.max(this.velocity.y - cfg.gravity * dt, -30);

    const desired = { x: this.velocity.x * dt, y: this.velocity.y * dt, z: this.velocity.z * dt };
    this.cc.computeColliderMovement(this.collider, desired, QUERY_FLAGS, undefined, this.ignore);
    const moved = this.cc.computedMovement();
    this.grounded = this.cc.computedGrounded();
    const t = this.body.translation();
    this.body.setNextKinematicTranslation({ x: t.x + moved.x, y: t.y + moved.y, z: t.z + moved.z });

    // Quis andar e não saiu do lugar
    const made = Math.hypot(moved.x, moved.z);
    const meant = Math.hypot(desired.x, desired.z);
    if (meant > 0.005 && made < meant * 0.35) {
      this.stuck += dt;
      if (this.detourTime <= 0 && this.stuck > 0.25) {
        this.detour = (this.detour > 0 ? -1 : 1) * 75 * DEG;
        this.detourTime = 0.9;
      }
    } else if (this.detourTime <= 0) {
      this.stuck = Math.max(0, this.stuck - dt * 2);
    }
  }

  /** Depois do physics.step(): guarda a posição para interpolar. */
  postPhysics(): void {
    this.prevPos.copy(this.currPos);
    const t = this.body.translation();
    this.currPos.set(t.x, t.y - this.half - cfg.radius, t.z);
  }

  /** Todo frame: o visual entre os dois últimos passos, e a pose. `nagi`: onde ela está na tela. */
  render(alpha: number, frameDt: number, time: number, nagi: THREE.Vector3): void {
    const o = this.object;
    o.position.lerpVectors(this.prevPos, this.currPos, alpha);
    o.rotation.y = this.prevFacing + angleDiff(this.prevFacing, this.facing) * alpha;

    const pose = this.pose;
    const k = 1 - Math.exp(-frameDt * 7);
    this.swimBlend += ((this.swimming ? 1 : 0) - this.swimBlend) * (1 - Math.exp(-frameDt * 4));
    const s = this.swimBlend * this.swimBlend * (3 - 2 * this.swimBlend);
    // Quanto mais depressa, mais comprido o passo: correndo, ele não vira um borrão de perninhas
    const stride = STYLE.stride + 0.22 * this.speed;
    pose.phase = (pose.phase + (this.speed * frameDt * TAU) / stride) % TAU;
    pose.move += (Math.min(1, this.speed / cfg.walkSpeed) - pose.move) * k;
    pose.swim = s;
    pose.stroke = (pose.stroke + frameDt * (2.4 + 1.6 * this.speed)) % TAU;
    pose.time = time;

    // A cabeça acompanha a Nagi
    const to = angleDiff(o.rotation.y, Math.atan2(nagi.x - o.position.x, nagi.z - o.position.z));
    const near = Math.hypot(nagi.x - o.position.x, nagi.z - o.position.z) < 12;
    this.lookYaw += ((near ? THREE.MathUtils.clamp(to / DEG, -65, 65) : 0) - this.lookYaw) * (1 - Math.exp(-frameDt * 5));
    // O gesto: some com ele andando ou nadando, para não brigar com as pernas e as braçadas
    const g = this.acting ? sampleGesture(this.acting, this.actTime, this.gesture) : sampleGesture('nod', -1, this.gesture);
    const fade = (1 - pose.move) * (1 - s);
    let yaw = this.lookYaw + (g.headYaw - this.lookYaw) * g.look * fade;
    if (this.actTarget && g.toTarget > 0) {
      const aim = angleDiff(o.rotation.y, Math.atan2(this.actTarget.x - o.position.x, this.actTarget.z - o.position.z));
      yaw += (THREE.MathUtils.clamp(aim / DEG, -75, 75) - yaw) * g.toTarget * fade;
    }
    pose.headYaw = yaw;
    // Ela é alta: de perto ele olha para cima
    this.lookUp += ((near && !this.swimming ? -14 : 0) - this.lookUp) * k;
    pose.headPitch = this.lookUp + g.headPitch * fade;
    pose.bow = g.bow * fade;
    poseBiped(this.figure, { ...STYLE, stride }, pose);
    if (fade > 0.001 && this.acting) {
      const b = this.figure.bones;
      b.upperArm_L.quaternion.premultiply(qz.setFromAxisAngle(AXIS_Z, g.armL[1] * fade * DEG).multiply(qx.setFromAxisAngle(AXIS_X, g.armL[0] * fade * DEG)));
      b.upperArm_R.quaternion.premultiply(qz.setFromAxisAngle(AXIS_Z, g.armR[1] * fade * DEG).multiply(qx.setFromAxisAngle(AXIS_X, g.armR[0] * fade * DEG)));
      b.forearm_L.quaternion.multiply(qx.setFromAxisAngle(AXIS_X, g.foreL * fade * DEG));
      b.forearm_R.quaternion.multiply(qx.setFromAxisAngle(AXIS_X, g.foreR * fade * DEG));
      b.spine.quaternion.multiply(qx.setFromAxisAngle(AXIS_X, g.lean * fade * DEG));
      b.head.quaternion.premultiply(qz.setFromAxisAngle(AXIS_Z, g.headRoll * fade * DEG));
    }

    // Nadando o corpo deita, girando em torno do peito, e sobe e desce com a braçada
    const fig = this.figure.object;
    const pivot = this.figure.rest.hips.y + 0.14;
    const pitch = s * 62 * DEG;
    fig.rotation.x = pitch;
    fig.position.set(0, pivot - pivot * Math.cos(pitch) + s * 0.02 * Math.sin(pose.stroke) + g.hop * (1 - pose.move), -pivot * Math.sin(pitch) * 0.5);

    // A água do prato: o disco encolhe conforme seca, e some com o prato vazio
    const dish = this.figure.bones.dish;
    const level = this.dish < 0.02 ? 0 : 0.45 + 0.55 * this.dish;
    dish.scale.set(level, level > 0 ? 1 : 0, level);
  }

  /** Tira o Mogu do mundo. */
  dispose(): void {
    this.object.removeFromParent();
    this.physics.world.removeCharacterController(this.cc);
    this.physics.world.removeRigidBody(this.body);
  }

  /** Prato quase seco e água por perto: vai encher, e volta quando encheu. */
  private chooseGoal(dt: number, nagi: THREE.Vector3, away: number): void {
    if (this.goal === 'refill') {
      // Encheu, ou ela foi embora: volta para junto dela
      if (this.dish >= 0.999 || away > cfg.reach + 8) {
        this.goal = 'follow';
        this.searchWait = this.dish >= 0.999 ? 0 : 20;
      }
      return;
    }
    this.searchWait -= dt;
    if (this.dish > cfg.thirsty || this.depth > 0.3 || this.searchWait > 0) return;
    this.searchWait = 4;
    if (this.findWater(nagi)) this.goal = 'refill';
  }

  /** Procura em volta a água mais próxima em que dá para molhar o prato; o ponto fica em `water`. */
  private findWater(nagi: THREE.Vector3): boolean {
    const p = this.currPos;
    for (let r = 3; r <= cfg.reach; r += 2.5) {
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * TAU + r;
        const x = p.x + Math.sin(a) * r;
        const z = p.z + Math.cos(a) * r;
        if (Math.hypot(x - nagi.x, z - nagi.z) > cfg.reach) continue;
        const y = this.groundAt(x, z, p.y + 12, 40);
        if (y === null || this.world.waterDepth(x, y, z) < 0.5) continue;
        this.water.set(x, y, z);
        return true;
      }
    }
    return false;
  }

  /** Ficou para trás ou preso: reaparece uns passos atrás da Nagi, fora da vista de quem joga. */
  private catchUp(nagi: THREE.Vector3, nagiFacing: number): void {
    for (const [back, side] of [[5, 0], [4, 2.5], [4, -2.5], [2.5, 0], [0.8, 0]]) {
      const x = nagi.x - Math.sin(nagiFacing) * back + Math.cos(nagiFacing) * side;
      const z = nagi.z - Math.cos(nagiFacing) * back - Math.sin(nagiFacing) * side;
      // De perto da altura dela para baixo: assim ele não vai parar em cima de um telhado
      const y = this.groundAt(x, z, nagi.y + 1.4, 5);
      if (y === null) continue;
      const depth = this.world.waterDepth(x, y, z);
      this.target.set(x, depth > cfg.floatLine ? y + depth - cfg.floatLine : y + 0.03, z);
      this.place(this.target, Math.atan2(nagi.x - x, nagi.z - z));
      this.goal = 'follow';
      this.catchUps++;
      return;
    }
    this.stuck = 0;
  }

  /** O chão em (x, z), olhando de `fromY` para baixo. */
  private groundAt(x: number, z: number, fromY: number, reach: number): number | null {
    const hit = this.physics.world.castRay(new RAPIER.Ray({ x, y: fromY, z }, DOWN), reach, true, QUERY_FLAGS);
    return hit ? fromY - hit.timeOfImpact : null;
  }
}

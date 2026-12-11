import * as THREE from 'three';
import { noise } from '../core/noise';
import { playerConfig as cfg } from '../data/config';
import { SEATED_CUES, SEATED_GESTURES, STAND_GESTURES, createNagiClips, strideOf, type NagiClipName, type SeatedGesture, type StandGesture } from './nagi-clips';
import type { NagiModel } from './nagi-model';
import type { PlayerState } from './player-controller';

/** O que o animador precisa saber do personagem (o PlayerController satisfaz isto). */
export interface AnimationInput {
  readonly state: PlayerState;
  readonly grounded: boolean;
  readonly crouching: boolean;
  readonly velocity: THREE.Vector3;
  readonly facing: number;
  /** Yaw já interpolado para o frame de render. */
  readonly visualFacing: number;
  readonly landImpact: number;
  readonly jumpCount: number;
  readonly airborneTime: number;
  readonly shimmyVelocity: number;
  readonly climbProgress: number;
  readonly rollProgress: number;
  readonly attackIndex: number;
  readonly attackProgress: number;
  readonly flipProgress: number;
}

export type AnimGroup = 'ground' | 'crouch' | 'air' | 'land' | 'roll' | 'attack' | 'hang' | 'climb';
const GROUPS: AnimGroup[] = ['ground', 'crouch', 'air', 'land', 'roll', 'attack', 'hang', 'climb'];
const ATTACK_CLIPS = ['attack1', 'attack2', 'attack3'] as const;
/** Altura (m) do centro do corpo: o eixo do mortal. */
const FLIP_PIVOT = 0.85;

/** Tempo (s) do fade para entrar em cada grupo, e para sair dele. */
const FADE_IN: Record<AnimGroup, number> = { ground: 0.2, crouch: 0.24, air: 0.12, land: 0.08, roll: 0.13, attack: 0.09, hang: 0.1, climb: 0.06 };
const FADE_OUT: Record<AnimGroup, number> = { ground: 0.14, crouch: 0.24, air: 0.12, land: 0.22, roll: 0.22, attack: 0.22, hang: 0.12, climb: 0.2 };

/** Segundos do fade de entrada e de saída de um gesto sentada. */
const GESTURE_FADE = 0.3;

/** Segundos do fade de um gesto em pé, e a velocidade (m/s) a partir da qual andar o interrompe. */
const STAND_FADE = 0.22;
const STAND_BREAK = 0.6;
/** Até onde a cabeça vira (rad) e baixa para olhar o companheiro, e a altura dos olhos dela (m). */
const LOOK_YAW = 62 * (Math.PI / 180);
const LOOK_DOWN = 0.5;
const EYES = 1.62;

/** Queda (m/s) a partir da qual a aterrissagem aparece, e a que dá a aterrissagem inteira. */
const LAND_MIN = 6;
const LAND_FULL = 14;

/** Metros por ciclo ao andar de lado pendurada. */
const STRIDE_SHIMMY = 1.2;
/** Filtro (1/s) da aceleração usada na inclinação do corpo. */
const ACCEL_FILTER = 10;

type GaitClip = 'walk' | 'jog' | 'run' | 'crouchWalk';

/**
 * Máquina de estados da animação. Em vez de trocar clipes de uma vez, cada grupo (chão, agachada,
 * ar, aterrissagem, pendurada, subindo) tem um peso que sobe e desce com fade; dentro do grupo,
 * clipes se misturam pela velocidade (parada → andar → correr). A soma dos pesos é sempre 1,
 * então nenhuma troca "estala".
 * A velocidade de cada passada vem da distância que o pé realmente cobre no chão (medida nos
 * próprios clipes), para o pé não deslizar.
 * Por cima, camadas procedurais: inclinar nas curvas, inclinar ao arrancar e frear, olhar em volta.
 */
export class NagiAnimator {
  readonly mixer: THREE.AnimationMixer;
  group: AnimGroup = 'ground';
  /** Pesos finais dos grupos (com easing, somando 1). */
  readonly groupWeight: Record<AnimGroup, number> = { ground: 1, crouch: 0, air: 0, land: 0, roll: 0, attack: 0, hang: 0, climb: 0 };
  /** Metros percorridos por ciclo (dois passos) em cada passada, medidos nos clipes. */
  readonly stride: Record<GaitClip, number>;
  /** Rampas lineares de cada grupo, antes do easing. */
  private readonly groupRamp: Record<AnimGroup, number> = { ground: 1, crouch: 0, air: 0, land: 0, roll: 0, attack: 0, hang: 0, climb: 0 };
  /** Peso de cada golpe dentro do grupo de ataque (a troca entre golpes também tem fade). */
  private readonly attackRamp = [1, 0, 0];
  /** Ângulo do mortal (rad, 0 a 2π). */
  private flipAngle = 0;

  private readonly actions: Record<NagiClipName, THREE.AnimationAction>;
  /** Velocidades suavizadas: a física muda em 1 ou 2 quadros, a pose não pode. */
  private animSpeed = 0;
  private animShimmy = 0;
  private landTimer = 0;
  /** 0 a 1: quanto da pose de aterrissagem entra (pela força da queda). */
  private landAmount = 0;
  /** 0 = aterrissou parada, 1 = aterrissou em movimento. */
  private landMoving = 0;
  private launchTimer = 0;
  private lastJumpCount = 0;
  private bank = 0;
  private pitch = 0;
  private forwardSpeed = 0;
  private prevFacing: number | null = null;
  private time = 0;
  /** Sentada no chão (tela de início): cobre a máquina de estados enquanto dura. */
  private seat: 'none' | 'sitting' | 'rising' = 'none';
  /** Peso da camada de sentar (0 a 1) e, dentro dela, quanto já é o clipe de levantar. */
  private seatWeight = 0;
  private riseBlend = 0;
  /** Gesto que ela está fazendo sentada (conferir a lâmina, amolar...) e quanto dele já entrou. */
  private gesture: SeatedGesture | null = null;
  private gestureBlend = 0;
  /** Quanto sobra para os clipes normais enquanto a camada de sentar está por cima. */
  private bodyScale = 1;
  /** A lâmina está na mão por causa de um gesto sentada. */
  private seatedBlade = false;
  /** Gesto em pé (reverência, chamado) e quanto dele já entrou. */
  private stand: StandGesture | null = null;
  private standBlend = 0;
  /** Quem ela olha (o Mogu), se alguém; `attentive`: sem desviar o olhar. */
  private readonly lookTarget = new THREE.Vector3();
  private looking = false;
  private attentive = false;
  private lookWeight = 0;
  private lookYaw = 0;
  private lookPitch = 0;

  constructor(private readonly model: NagiModel) {
    this.mixer = new THREE.AnimationMixer(model.rig);
    const clips = createNagiClips();
    this.actions = {} as Record<NagiClipName, THREE.AnimationAction>;
    for (const name of Object.keys(clips) as NagiClipName[]) {
      const a = this.mixer.clipAction(clips[name]);
      a.setEffectiveWeight(0);
      a.play();
      this.actions[name] = a;
    }
    for (const once of ['land', 'landRun', 'jumpStart', 'standUp', ...SEATED_GESTURES, ...STAND_GESTURES] as const) {
      this.actions[once].setLoop(THREE.LoopOnce, 1);
      this.actions[once].clampWhenFinished = true;
    }
    this.stride = {
      walk: strideOf(clips.walk),
      jog: strideOf(clips.jog),
      run: strideOf(clips.run),
      // Agachada os passos são curtos demais para a velocidade: aceita um pouco de deslize
      crouchWalk: Math.max(strideOf(clips.crouchWalk), 1),
    };
    this.actions.climb.timeScale = 0; // tempo controlado pelo progresso da subida
    this.actions.roll.timeScale = 0; // idem, pelo progresso do rolamento
    for (const name of ATTACK_CLIPS) this.actions[name].timeScale = 0; // idem, pelo progresso do golpe
    this.actions.idle.setEffectiveWeight(1);
    this.mixer.update(0);
  }

  /** Senta a Nagi no chão, já na pose (sem transição): é como a tela de início a encontra. */
  sit(): void {
    this.seat = 'sitting';
    this.seatWeight = 1;
    this.riseBlend = 0;
  }

  /**
   * Levanta do chão, mesmo no meio de um gesto. Devolve quantos segundos leva até ela estar de
   * pé, pronta para andar.
   */
  standUp(): number {
    if (this.seat !== 'sitting') return 0;
    this.seat = 'rising';
    this.actions.standUp.reset();
    return this.actions.standUp.getClip().duration;
  }

  get seated(): boolean {
    return this.seat !== 'none';
  }

  /**
   * Começa um gesto sentada; ao terminar ela volta sozinha a ficar parada. Devolve a duração
   * (s), ou 0 se não dá agora (não está sentada, ou já está no meio de outro).
   */
  playSeated(name: SeatedGesture): number {
    if (this.seat !== 'sitting' || this.gesture) return 0;
    this.gesture = name;
    this.gestureBlend = 0;
    this.actions[name].reset();
    return this.actions[name].getClip().duration;
  }

  /** O gesto em andamento, se houver. */
  get seatedGesture(): SeatedGesture | null {
    return this.gesture;
  }

  /** Segundos já passados do gesto em andamento. */
  get seatedGestureTime(): number {
    return this.gesture ? this.actions[this.gesture].time : 0;
  }

  /**
   * Começa um gesto em pé; só parada no chão. Andar, pular ou golpear o interrompe. Devolve a
   * duração (s), ou 0 se não dá agora.
   */
  playGesture(name: StandGesture): number {
    if (this.seat !== 'none' || this.group !== 'ground' || this.animSpeed > STAND_BREAK) return 0;
    if (this.stand && this.stand !== name) this.actions[this.stand].setEffectiveWeight(0);
    this.stand = name;
    this.standBlend = 0;
    this.actions[name].reset();
    return this.actions[name].getClip().duration;
  }

  /** O gesto em pé em andamento, se houver. */
  get standGesture(): StandGesture | null {
    return this.stand;
  }

  /**
   * Quem está ao lado dela (o Mogu): parada ou andando devagar, a cabeça vira para ele de vez em
   * quando; com `attentive`, fica nele. `null`: ninguém por perto.
   */
  lookAt(target: THREE.Vector3 | null, attentive = false): void {
    this.looking = target !== null;
    this.attentive = attentive;
    if (target) this.lookTarget.copy(target);
  }

  update(dt: number, p: AnimationInput): void {
    this.time += dt;
    // ---- sentada: enquanto dura, os outros clipes ficam com o que sobra do peso ----
    if (this.seat === 'rising') {
      this.riseBlend = Math.min(1, this.riseBlend + dt / 0.22);
      if (this.actions.standUp.time >= this.actions.standUp.getClip().duration - 0.02) this.seat = 'none';
    }
    if (this.seat === 'none') this.seatWeight = Math.max(0, this.seatWeight - dt / 0.3);
    const seatW = smoothstep(0, 1, this.seatWeight);
    this.bodyScale = 1 - seatW;
    // Gesto: entra e sai com um fade curto sobre a pose de sentar; levantar passa por cima dele
    let gestureW = 0;
    for (const name of SEATED_GESTURES) if (name !== this.gesture) this.actions[name].setEffectiveWeight(0);
    if (this.gesture) {
      const action = this.actions[this.gesture];
      const ending = action.time >= action.getClip().duration - GESTURE_FADE || this.seat !== 'sitting';
      this.gestureBlend = THREE.MathUtils.clamp(this.gestureBlend + (ending ? -dt : dt) / GESTURE_FADE, 0, 1);
      gestureW = seatW * (1 - this.riseBlend) * smoothstep(0, 1, this.gestureBlend);
      action.setEffectiveWeight(gestureW);
      const cues = SEATED_CUES[this.gesture];
      const within = (span?: [number, number]): boolean => !!span && action.time >= span[0] && action.time <= span[1] && this.seat === 'sitting';
      this.seatedBlade = within(cues.blade);
      this.model.whetstone.visible = within(cues.whetstone);
      if (ending && this.gestureBlend <= 0) this.gesture = null;
    } else {
      this.seatedBlade = false;
      this.model.whetstone.visible = false;
    }
    this.actions.sit.setEffectiveWeight(seatW * (1 - this.riseBlend) - gestureW);
    this.actions.standUp.setEffectiveWeight(seatW * this.riseBlend);
    const rawSpeed = Math.hypot(p.velocity.x, p.velocity.z);
    const k = 1 - Math.exp(-16 * dt);
    // Rolando, a velocidade é a do rolamento, não a de uma passada: a passada fica como estava
    // (ela está sumindo) em vez de disparar a correr
    if (p.state !== 'roll' && p.state !== 'attack') this.animSpeed += (rawSpeed - this.animSpeed) * k;
    this.animShimmy += (p.shimmyVelocity - this.animShimmy) * k;
    const speed = this.animSpeed;

    // ---- escolha do grupo ----
    const airborne = !p.grounded && (p.airborneTime > 0.12 || p.velocity.y > 1);
    if (p.jumpCount !== this.lastJumpCount) {
      this.lastJumpCount = p.jumpCount;
      this.launchTimer = 1;
      this.actions.jumpStart.reset();
    }
    let target: AnimGroup;
    if (p.state === 'climb') target = 'climb';
    else if (p.state === 'hang') target = 'hang';
    else if (p.state === 'roll' || p.state === 'attack') {
      target = p.state;
      this.landTimer = 0; // rolar ou golpear ao pousar substitui a aterrissagem
    } else if (airborne) target = 'air';
    else {
      if (this.group === 'air' && p.landImpact > LAND_MIN) {
        this.landMoving = smoothstep(1.5, 4.5, rawSpeed);
        const force = THREE.MathUtils.clamp((p.landImpact - LAND_MIN) / (LAND_FULL - LAND_MIN), 0, 1);
        // Em movimento a aterrissagem é mais leve e mais curta: ela não pode travar a corrida
        this.landAmount = THREE.MathUtils.lerp(0.45, 1, force) * THREE.MathUtils.lerp(1, 0.6, this.landMoving);
        this.landTimer = THREE.MathUtils.lerp(0.3, 0.16, this.landMoving);
        this.actions.land.reset();
        this.actions.landRun.reset();
      }
      this.landTimer = Math.max(0, this.landTimer - dt);
      target = this.landTimer > 0 ? 'land' : p.crouching ? 'crouch' : 'ground';
    }
    this.group = target;

    // ---- pesos dos grupos: cada um entra e sai no seu tempo, com easing; a soma é sempre 1 ----
    let sum = 0;
    for (const g of GROUPS) {
      const ramp = this.groupRamp[g];
      // Quem sai nunca some antes de quem entra chegar: senão a troca ficaria mais seca que o previsto
      const out = Math.max(FADE_OUT[g], FADE_IN[target]);
      this.groupRamp[g] = g === target ? Math.min(1, ramp + dt / FADE_IN[g]) : Math.max(0, ramp - dt / out);
      this.groupWeight[g] = smoothstep(0, 1, this.groupRamp[g]);
      sum += this.groupWeight[g];
    }
    for (const g of GROUPS) this.groupWeight[g] = sum > 1e-6 ? this.groupWeight[g] / sum : g === target ? 1 : 0;
    const G = this.groupWeight;

    // ---- aterrissagem: a parte que não é pose de pouso continua sendo chão ----
    const landW = G.land * this.landAmount;
    const ground = G.ground + G.land - landW;
    this.setWeight('land', landW * (1 - this.landMoving));
    this.setWeight('landRun', landW * this.landMoving);

    // ---- chão: parada → andar → trote → corrida ----
    const idleW = 1 - smoothstep(0.1, 0.9, speed);
    const jogT = THREE.MathUtils.clamp((speed - cfg.walkSpeed) / (cfg.jogSpeed - cfg.walkSpeed), 0, 1);
    const runT = THREE.MathUtils.clamp((speed - cfg.jogSpeed) / (cfg.runSpeed - cfg.jogSpeed), 0, 1);
    const moveW = 1 - idleW;
    // Gesto em pé: toma o lugar da pose de chão enquanto dura, com fade na entrada e na saída
    let standW = 0;
    if (this.stand) {
      const action = this.actions[this.stand];
      const ending = action.time >= action.getClip().duration - STAND_FADE || target !== 'ground' || speed > STAND_BREAK || this.seat !== 'none';
      this.standBlend = THREE.MathUtils.clamp(this.standBlend + (ending ? -dt : dt) / STAND_FADE, 0, 1);
      standW = smoothstep(0, 1, this.standBlend);
      this.setWeight(this.stand, ground * standW);
      if (ending && this.standBlend <= 0) this.stand = null;
    }
    const posture = ground * (1 - standW);
    this.setWeight('idle', posture * idleW);
    this.setWeight('walk', posture * moveW * (1 - jogT));
    this.setWeight('jog', posture * moveW * jogT * (1 - runT));
    this.setWeight('run', posture * moveW * runT);
    // Misturar com a parada encurta o passo na mesma proporção, então a passada efetiva também encolhe
    const stride =
      THREE.MathUtils.lerp(THREE.MathUtils.lerp(this.stride.walk, this.stride.jog, jogT), this.stride.run, runT) *
      Math.max(0.4, moveW);
    const cycleRate = speed / stride;
    this.actions.walk.timeScale = cycleRate;
    this.actions.jog.timeScale = cycleRate;
    this.actions.run.timeScale = cycleRate;

    // ---- agachada ----
    const crouchMove = smoothstep(0.1, 0.8, speed);
    this.setWeight('crouchIdle', G.crouch * (1 - crouchMove));
    this.setWeight('crouchWalk', G.crouch * crouchMove);
    this.actions.crouchWalk.timeScale = speed / (this.stride.crouchWalk * Math.max(0.4, crouchMove));

    // ---- ar: impulso → subindo → caindo ----
    this.launchTimer = Math.max(0, this.launchTimer - dt / 0.26);
    const launch = smoothstep(0, 1, this.launchTimer);
    const up = smoothstep(-2, 2, p.velocity.y);
    // Mortal: o corpo fecha no meio da volta e abre para pousar
    this.updateFlip(dt, p.flipProgress);
    const tuck = Math.sin((this.flipAngle / (2 * Math.PI)) * Math.PI) ** 0.6;
    const open = G.air * (1 - tuck);
    this.setWeight('flip', G.air * tuck);
    this.setWeight('jumpStart', open * launch);
    this.setWeight('jump', open * (1 - launch) * up);
    this.setWeight('fall', open * (1 - launch) * (1 - up));

    // ---- pendurada: parada ↔ andando de lado ----
    const shimmyW = smoothstep(0.05, 0.6, Math.abs(this.animShimmy));
    this.setWeight('hang', G.hang * (1 - shimmyW));
    this.setWeight('shimmy', G.hang * shimmyW);
    this.actions.shimmy.timeScale = this.animShimmy / STRIDE_SHIMMY;

    // ---- subindo: tempo = progresso da física ----
    // Fora da subida o clipe fica onde parou (no fim), para sumir sem pular de pose
    if (p.state === 'climb') this.actions.climb.time = Math.min(p.climbProgress, 0.999);
    this.setWeight('climb', G.climb);

    // ---- rolando: idem; fora do rolamento o clipe fica no fim (levantando) enquanto some ----
    if (p.state === 'roll') this.actions.roll.time = Math.min(p.rollProgress, 0.999);
    this.setWeight('roll', G.roll);

    // ---- golpes: idem; a troca de um golpe para o outro é um fade curto ----
    let attackSum = 0;
    ATTACK_CLIPS.forEach((name, i) => {
      const current = i === p.attackIndex;
      if (p.state === 'attack') {
        if (current) this.actions[name].time = Math.min(p.attackProgress, 0.999);
        this.attackRamp[i] = THREE.MathUtils.clamp(this.attackRamp[i] + (current ? dt : -dt) / 0.07, 0, 1);
      }
      attackSum += this.attackRamp[i];
    });
    ATTACK_CLIPS.forEach((name, i) => this.setWeight(name, G.attack * (attackSum > 1e-6 ? this.attackRamp[i] / attackSum : i === 0 ? 1 : 0)));
    this.model.blade.visible = G.attack * this.bodyScale > 0.25 || this.seatedBlade;

    this.mixer.update(dt);
    this.proceduralLayers(dt, p, speed, idleW);
  }

  /**
   * Camadas por cima do mixer. Usam pivôs próprios (lean, headLook), nunca os ossos animados:
   * o mixer só reescreve um osso quando o valor muda, então mexer neles acumularia.
   */
  private proceduralLayers(dt: number, p: AnimationInput, speed: number, idleW: number): void {
    const onFoot = this.groupWeight.ground + this.groupWeight.crouch;

    // Inclinar para dentro da curva (como quem corre de verdade)
    const yawRate = this.prevFacing === null ? 0 : angleDiff(this.prevFacing, p.visualFacing) / Math.max(dt, 1e-4);
    this.prevFacing = p.visualFacing;
    const bankTarget = THREE.MathUtils.clamp(-yawRate * speed * 0.012, -0.3, 0.3) * onFoot;
    this.bank += (bankTarget - this.bank) * (1 - Math.exp(-10 * dt));

    // Inclinar para a frente ao arrancar e para trás ao frear. A aceleração sai da diferença entre
    // a velocidade e uma cópia atrasada dela (uma derivada já filtrada, sem dividir por dt).
    const forward = p.velocity.x * Math.sin(p.visualFacing) + p.velocity.z * Math.cos(p.visualFacing);
    this.forwardSpeed += (forward - this.forwardSpeed) * (1 - Math.exp(-ACCEL_FILTER * dt));
    const accel = (forward - this.forwardSpeed) * ACCEL_FILTER;
    const pitchTarget = THREE.MathUtils.clamp(accel * 0.006, -0.1, 0.12) * onFoot;
    this.pitch += (pitchTarget - this.pitch) * (1 - Math.exp(-9 * dt));
    // O mortal gira o corpo inteiro em volta do seu centro (o pivô de inclinação fica nos pés)
    this.model.lean.rotation.set(this.pitch + this.flipAngle, 0, this.bank);
    this.model.lean.position.set(0, FLIP_PIVOT * (1 - Math.cos(this.flipAngle)), -FLIP_PIVOT * Math.sin(this.flipAngle));

    // Olhar em volta quando parada (Perlin: nunca repete igual)
    const idleLook = this.groupWeight.ground * idleW + this.groupWeight.crouch * 0.5 + this.groupWeight.hang * 0.6;
    const t = this.time;
    // Olhar para o companheiro: só se ele está no campo de visão dela, e em bocados (ninguém
    // encara o outro o tempo todo), a não ser que algo esteja acontecendo entre os dois
    const pos = this.model.object.position;
    const dx = this.lookTarget.x - pos.x;
    const dz = this.lookTarget.z - pos.z;
    const yaw = angleDiff(p.visualFacing, Math.atan2(dx, dz));
    const inView = Math.abs(yaw) < 1.75;
    const glance = this.attentive || noise.noise1(t * 0.13 + 40) > -0.1;
    const calm = this.groupWeight.ground * (1 - smoothstep(3, 6, speed)) + this.groupWeight.crouch;
    const wanted = this.looking && inView && glance && !this.stand ? calm : 0;
    this.lookWeight += (wanted - this.lookWeight) * (1 - Math.exp(-(wanted > this.lookWeight ? 4 : 3) * dt));
    if (this.looking && inView) {
      const k = 1 - Math.exp(-8 * dt);
      const down = Math.atan2(pos.y + EYES - this.lookTarget.y, Math.max(0.6, Math.hypot(dx, dz)));
      this.lookYaw += (THREE.MathUtils.clamp(yaw, -LOOK_YAW, LOOK_YAW) - this.lookYaw) * k;
      this.lookPitch += (THREE.MathUtils.clamp(down, -0.2, LOOK_DOWN) - this.lookPitch) * k;
    }
    const w = smoothstep(0, 1, this.lookWeight);
    const wander = idleLook * (1 - 0.75 * w);
    this.model.headLook.rotation.set(
      noise.noise1(t * 0.25 + 11) * 0.12 * wander + this.lookPitch * w,
      noise.noise1(t * 0.18) * 0.45 * wander + this.lookYaw * w,
      noise.noise1(t * 0.2 + 5) * 0.05 * wander,
    );
  }

  /**
   * Avança o ângulo do mortal seguindo o progresso da física. Se o mortal for interrompido
   * (pousou antes de completar), termina a volta depressa em vez de saltar de pose.
   */
  private updateFlip(dt: number, progress: number): void {
    const full = 2 * Math.PI;
    if (progress > 0) {
      // sai e chega mais devagar do que passa pelo meio
      const eased = progress + Math.sin(progress * full) * -0.08;
      this.flipAngle = Math.max(this.flipAngle, eased * full);
    } else if (this.flipAngle > 0) {
      this.flipAngle += (full / 0.22) * dt;
    }
    if (this.flipAngle >= full || (progress <= 0 && this.flipAngle <= 0)) this.flipAngle = progress > 0 ? Math.min(this.flipAngle, full) : 0;
  }

  private setWeight(name: NagiClipName, w: number): void {
    this.actions[name].setEffectiveWeight(w * this.bodyScale);
  }
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = THREE.MathUtils.clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
}

function angleDiff(a: number, b: number): number {
  return Math.atan2(Math.sin(b - a), Math.cos(b - a));
}

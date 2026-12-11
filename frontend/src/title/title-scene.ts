import * as THREE from 'three';
import './title-scene.css';
import type { Assets } from '../core/assets';
import { Perlin } from '../core/noise';
import type { Physics, RAPIER } from '../core/physics';
import { disposeObject } from '../render/dispose';
import type { CameraRig } from '../player/camera-rig';
import type { NagiAnimator } from '../player/nagi-animator';
import { SEATED_CUES, SEATED_GESTURES, type SeatedGesture } from '../player/nagi-clips';
import { loadBuilding, placeBuilding } from '../world/buildings';
import { LAKE } from '../world/terrain-shape';
import { CAMP, SITES, fromSite } from '../world/village-layout';
import type { WorldLevel } from '../world/world-level';
import { Campfire } from './campfire';
import { MoguPeek } from './mogu-peek';
import { MOGU_MODEL_URL } from '../companion/mogu';
import { SeatedActs } from './seated-acts';
import { TitleDirector, resolveShot, shotPosition, type Vec3, type WorldShot } from './title-camera';
import { TOUR } from './tour-shots';

/** Câmera do acampamento: [x, altura sobre o chão, z] e o ponto para onde olha (altura absoluta em y). */
const CAMP_CAMERA = { x: -72.2, height: 0.95, z: -19.85, fov: 46 };
const CAMP_LOOK = { x: -60, y: LAKE.level + 0.75, z: -19.75 };
/** Onde o Mogu espia: dentro do lago, entre a fogueira e a outra margem. */
export const MOGU_SPOT = { x: -61.6, z: -18.5 };
/** Segundos a mais, depois de a Nagi ficar de pé, até o jogo começar. */
const LEAVE_TAIL = 0.35;

const WAKE_EVENTS = ['keydown', 'pointerdown', 'pointermove', 'wheel'] as const;

/** O que a tela de início precisa do jogador (o PlayerController satisfaz isto). */
export interface TitlePlayer {
  teleport(p: THREE.Vector3): void;
  face(yaw: number): void;
}

export interface TitleSceneOptions {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  level: WorldLevel;
  player: TitlePlayer;
  animator: NagiAnimator;
  rig: CameraRig;
  /** Onde vão o véu de troca de plano e a legenda (por baixo do menu). */
  ui: HTMLElement;
  /** Campo de visão que o jogador escolheu, para a câmera chegar nele ao começar o jogo. */
  gameFov: () => number;
  /** Sons dos gestos da Nagi (o GameSounds satisfaz isto). */
  sounds?: { scrape(): void; ring(): void };
  /** Sem balanço de câmera, sem passeio e com a passagem para o jogo encurtada. */
  reducedMotion?: boolean;
}

/**
 * A cena da tela de início: a Nagi sentada junto à fogueira na margem do lago, ao crepúsculo,
 * com o Mogu espiando da água. Cuida da câmera enquanto o menu está na frente: o plano do
 * acampamento, o passeio pelo mundo quando ninguém mexe em nada e a passagem sem corte para a
 * câmera do jogo quando o jogador escolhe "Jogar".
 */
export class TitleScene {
  readonly fire = new Campfire();
  /** Tudo o que a tela de início põe no mundo: a fogueira e o Mogu. */
  private readonly root = new THREE.Group();
  private colliders: RAPIER.Collider[] = [];
  private readonly onWake = (): void => this.wake();
  private mogu: MoguPeek;
  private readonly director: TitleDirector;
  private readonly shots: WorldShot[];
  private readonly noise = new Perlin(51);
  private readonly veil = document.createElement('div');
  private readonly caption = document.createElement('div');
  private readonly campPosition = new THREE.Vector3();
  private readonly campLook = new THREE.Vector3(CAMP_LOOK.x, CAMP_LOOK.y, CAMP_LOOK.z);
  private readonly seat = new THREE.Vector3();
  private readonly pose = { position: new THREE.Vector3(), quaternion: new THREE.Quaternion(), fov: CAMP_CAMERA.fov };
  private readonly look = new THREE.Vector3();
  private readonly probe = new THREE.PerspectiveCamera();
  private readonly point: Vec3 = [0, 0, 0];
  private active = false;
  private disposed = false;
  private physics: Physics | null = null;
  /** Passagem para o jogo: null fora dela. */
  private leave: { elapsed: number; duration: number; startedAt: number; done: () => void } | null = null;
  private padWasIdle = true;
  /** Gestos da Nagi enquanto espera: conferir a lâmina, amolar, aquecer as mãos, olhar o lago. */
  private readonly acts = new SeatedActs<SeatedGesture>(SEATED_GESTURES);
  private gestureClock = 0;

  /** Carrega a fogueira e monta a cena no mundo. A fogueira fica acesa também durante o jogo. */
  static async create(opts: TitleSceneOptions, physics: Physics, assets: Assets): Promise<TitleScene> {
    const title = new TitleScene(opts);
    const terrain = opts.level.terrain;
    const at = new THREE.Vector3(CAMP.fire.x, terrain.heightAt(CAMP.fire.x, CAMP.fire.z), CAMP.fire.z);
    title.fire.object.position.copy(at);
    title.root.add(title.fire.object);
    title.physics = physics;
    try {
      // O Mogu que espia do lago é o modelo do jogo
      const gltf = await assets.loadGLTF(MOGU_MODEL_URL);
      if (!title.disposed) {
        const visible = title.mogu.object.visible;
        title.mogu.object.removeFromParent();
        title.mogu = new MoguPeek(MOGU_SPOT, LAKE.level, CAMP.seat, gltf);
        title.mogu.object.visible = visible;
        title.root.add(title.mogu.object);
      }
    } catch (err) {
      console.warn('O Mogu não carregou', err);
    }
    try {
      const piece = (await loadBuilding(assets, 'campfire')).pieces.get('campfire');
      // A tela de início pode ter sido descartada enquanto o modelo carregava
      if (piece && !title.disposed) {
        const mark = physics.mark();
        title.root.add(placeBuilding(piece, physics, at, 0.4));
        title.colliders = physics.collidersSince(mark);
      }
    } catch (err) {
      // Sem o modelo fica só a chama: a tela de início não deixa de abrir por isso
      console.warn('A fogueira não carregou', err);
    }
    return title;
  }

  private constructor(private readonly opts: TitleSceneOptions) {
    const terrain = opts.level.terrain;
    const heightAt = (x: number, z: number): number => terrain.heightAt(x, z);
    this.campPosition.set(CAMP_CAMERA.x, heightAt(CAMP_CAMERA.x, CAMP_CAMERA.z) + CAMP_CAMERA.height, CAMP_CAMERA.z);
    this.seat.set(CAMP.seat.x, heightAt(CAMP.seat.x, CAMP.seat.z) + 0.05, CAMP.seat.z);

    this.shots = TOUR.map((shot) =>
      resolveShot(shot, heightAt, (name, x, z) => {
        const site = SITES.find((s) => s.name === name);
        return site ? fromSite(site, x, z) : null;
      }),
    );
    this.director = new TitleDirector({ shots: opts.reducedMotion ? 0 : this.shots.length });

    this.mogu = new MoguPeek(MOGU_SPOT, LAKE.level, CAMP.seat);
    this.mogu.object.visible = false;
    this.root.add(this.mogu.object);
    this.root.name = 'title-scene';
    opts.scene.add(this.root);

    this.veil.className = 'title-veil';
    this.caption.className = 'title-caption';
    opts.ui.prepend(this.veil, this.caption);

    // Qualquer gesto traz o acampamento e o menu de volta
    for (const type of WAKE_EVENTS) window.addEventListener(type, this.onWake, { passive: true });
  }

  /**
   * Tira a tela de início do mundo (fogueira, Mogu, colisores, véu e legenda): o mapa do
   * acampamento saiu. Depois disso ela não serve mais; para voltar, cria-se outra.
   */
  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.active = false;
    this.leave = null;
    for (const type of WAKE_EVENTS) window.removeEventListener(type, this.onWake);
    this.root.removeFromParent();
    this.physics?.remove(this.colliders);
    this.colliders = [];
    disposeObject(this.root);
    this.veil.remove();
    this.caption.remove();
  }

  /** A tela de início está na frente (inclusive durante a passagem para o jogo). */
  get showing(): boolean {
    return this.active;
  }

  /** A câmera está passeando pelo mundo: o menu deve sair da frente. */
  get touring(): boolean {
    return this.active && !this.leave && this.director.touring;
  }

  /** Entrou na tela de início: a Nagi vai para o acampamento e senta; a luz vira crepúsculo. */
  enter(): void {
    const { player, animator, level, rig } = this.opts;
    this.active = true;
    this.leave = null;
    player.teleport(this.seat);
    player.face(CAMP.seatYaw);
    animator.sit();
    level.setDusk(1);
    this.director.reset();
    this.acts.reset();
    this.mogu.object.visible = true;
    // A câmera do jogo já fica do mesmo lado da câmera do título: a passagem só aproxima
    rig.yaw = Math.atan2(this.campPosition.x - this.seat.x, this.campPosition.z - this.seat.z);
    rig.pitch = 0.22;
  }

  /**
   * O jogador escolheu "Jogar": a Nagi se levanta, a câmera desliza até a do jogo e a luz volta
   * à do dia. `done` é chamado quando o jogo pode começar.
   */
  begin(done: () => void): void {
    if (!this.active || this.leave) return;
    const stand = this.opts.animator.standUp();
    const duration = this.opts.reducedMotion ? 0.4 : stand + LEAVE_TAIL;
    this.leave = { elapsed: 0, duration, startedAt: performance.now(), done };
    this.director.reset();
  }

  /** O jogador mexeu em algo. */
  wake(): void {
    if (!this.active) return;
    // Na passagem para o jogo, um segundo gesto pula o resto (o primeiro foi o próprio "Jogar")
    if (this.leave) {
      if (performance.now() - this.leave.startedAt > 350) this.leave.elapsed = this.leave.duration;
      return;
    }
    this.director.wake();
  }

  /**
   * Todo frame com a tela de início na frente, depois de a câmera do jogo ter se posicionado:
   * põe a câmera no plano do título (ou no caminho entre ele e a do jogo).
   * `menuBusy`: o jogador está numa tela de dentro do menu, então o passeio não começa.
   */
  update(frameDt: number, time: number, menuBusy: boolean): void {
    if (!this.active) return;
    const { camera } = this.opts;
    this.pollPad();
    if (menuBusy) this.director.wake();
    if (!this.leave) this.director.update(frameDt);
    this.mogu.update(time);
    this.updateGestures(frameDt);

    // O plano do título neste instante
    const view = this.director.view;
    if (view === 'camp') {
      const sway = this.opts.reducedMotion ? 0 : 1;
      // Respiração da câmera: Perlin lento, alguns centímetros
      this.pose.position.set(
        this.campPosition.x + this.noise.noise1(time * 0.11) * 0.09 * sway,
        this.campPosition.y + this.noise.noise1(time * 0.09 + 30) * 0.05 * sway,
        this.campPosition.z + this.noise.noise1(time * 0.07 + 60) * 0.12 * sway,
      );
      this.look.copy(this.campLook);
      this.pose.fov = CAMP_CAMERA.fov;
    } else {
      const shot = this.shots[view];
      shotPosition(shot, this.director.shotProgress, this.point);
      this.pose.position.fromArray(this.point);
      this.look.fromArray(shot.look);
      this.pose.fov = shot.fov;
    }
    this.probe.position.copy(this.pose.position);
    this.probe.lookAt(this.look);
    this.pose.quaternion.copy(this.probe.quaternion);

    let blend = 0;
    if (this.leave) {
      this.leave.elapsed += frameDt;
      const t = Math.min(1, this.leave.elapsed / this.leave.duration);
      // A câmera espera a Nagi começar a levantar e chega junto com ela
      blend = smoothstep(0.12, 1, t);
      this.opts.level.setDusk(1 - smoothstep(0, 1, t));
    }
    // A câmera do jogo já está em `camera` (o CameraRig rodou antes): mistura a partir dela
    camera.position.lerpVectors(this.pose.position, camera.position, blend);
    camera.quaternion.copy(this.pose.quaternion.slerp(camera.quaternion, blend));
    this.setFov(THREE.MathUtils.lerp(this.pose.fov, this.opts.gameFov(), blend));

    this.veil.style.opacity = String(this.director.veil);
    const caption = view === 'camp' ? '' : this.shots[view].label;
    if (this.caption.textContent !== caption) this.caption.textContent = caption;
    this.caption.classList.toggle('visible', view !== 'camp' && this.director.veil < 0.5);

    if (this.leave && this.leave.elapsed >= this.leave.duration) this.finish();
  }

  /** Saiu da tela de início sem a passagem (ex.: outra cena assumiu). */
  exit(): void {
    if (!this.active) return;
    this.active = false;
    this.leave = null;
    this.mogu.object.visible = false;
    this.opts.level.setDusk(0);
    this.setFov(this.opts.gameFov());
    this.veil.style.opacity = '0';
    this.caption.classList.remove('visible');
  }

  /** Sorteia o próximo gesto da Nagi e dispara os sons do gesto em andamento. */
  private updateGestures(frameDt: number): void {
    const { animator, sounds } = this.opts;
    const playing = animator.seatedGesture;
    if (playing) {
      const now = animator.seatedGestureTime;
      for (const [at, sound] of SEATED_CUES[playing].sounds ?? []) {
        if (this.gestureClock < at && now >= at) sounds?.[sound]();
      }
      this.gestureClock = now;
      return;
    }
    // Com a câmera passeando ninguém está vendo: os gestos esperam
    const busy = !!this.leave || this.director.touring;
    const next = this.acts.update(frameDt, busy, this.mogu.up ? 'sitLook' : null);
    if (next) {
      animator.playSeated(next);
      this.gestureClock = 0;
    }
  }

  private finish(): void {
    const done = this.leave?.done;
    this.exit();
    done?.();
  }

  private setFov(fov: number): void {
    const { camera } = this.opts;
    if (Math.abs(camera.fov - fov) < 1e-3) return;
    camera.fov = fov;
    camera.updateProjectionMatrix();
  }

  /** Controle: um botão apertado ou o analógico mexido também contam como gesto. */
  private pollPad(): void {
    const pad = navigator.getGamepads?.().find((p) => p && p.connected);
    const idle = !pad || (!pad.buttons.some((b) => b.pressed) && !pad.axes.some((a) => Math.abs(a) > 0.45));
    if (!idle && this.padWasIdle) this.wake();
    this.padWasIdle = idle;
  }
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

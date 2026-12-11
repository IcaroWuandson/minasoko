import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { poseBiped, restBipedPose, type BipedStyle } from '../characters/biped-pose';
import { createFigure, referenceFigure, type Figure } from '../characters/figure';
import { MOGU_SKELETON } from '../companion/mogu';

/** Segundos de um ciclo inteiro: some, sobe, espia, afunda. */
const PERIOD = 17;
/** Quanto o prato fica abaixo da água quando ele está escondido (m). */
const HIDDEN = 0.3;
/** Espiando, a água bate logo abaixo dos olhos (m abaixo deles). */
const BELOW_EYES = 0.07;
const STILL: BipedStyle = { stride: 0.8, knee: 0, arms: 0, waddle: 0, elbow: 20 };

/**
 * O Mogu espiando da água na tela de início: só o alto da cabeça, o prato e os olhos, que sobem
 * devagar, ficam olhando para a Nagi e somem de novo. É o mesmo modelo do jogo, parado em pé
 * dentro do lago.
 */
export class MoguPeek {
  readonly object = new THREE.Group();
  private readonly figure: Figure;
  private readonly pose = restBipedPose();
  private readonly waterLevel: number;
  private raised = 0;

  /** `waterLevel`: altura da água parada. `lookAt`: para onde ele olha (a Nagi). `gltf`: o modelo (sem ele, nada aparece). */
  constructor(position: { x: number; z: number }, waterLevel: number, lookAt: { x: number; z: number }, gltf: GLTF | null = null) {
    this.figure = gltf ? createFigure(gltf, MOGU_SKELETON) : referenceFigure(MOGU_SKELETON);
    this.waterLevel = waterLevel;
    // A água do lago é transparente no raso: o corpo debaixo dela apareceria inteiro. Aqui ele é
    // cortado na linha d'água (pede `renderer.localClippingEnabled`), e só a cabeça existe.
    const surface = new THREE.Plane(new THREE.Vector3(0, 1, 0), -(waterLevel - 0.04));
    this.figure.object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const material = (mesh.material as THREE.Material).clone();
      material.clippingPlanes = [surface];
      mesh.material = material;
      mesh.castShadow = false;
    });
    this.object.add(this.figure.object);
    this.object.position.set(position.x, waterLevel, position.z);
    this.object.rotation.y = Math.atan2(lookAt.x - position.x, lookAt.z - position.z);
    this.object.name = 'mogu-peek';
    this.update(0);
  }

  /** Ele está com os olhos fora d'água. */
  get up(): boolean {
    return this.raised > 0.8;
  }

  update(time: number): void {
    const t = (time % PERIOD) / PERIOD;
    // 0–0,2 escondido · 0,2–0,32 sobe · 0,32–0,8 espia · 0,8–0,9 afunda · resto escondido
    const up = smoothstep(0.2, 0.32, t) * (1 - smoothstep(0.8, 0.9, t));
    this.raised = up;
    const { height, eyes } = MOGU_SKELETON.measures;
    const hidden = -(height + HIDDEN);
    const peeking = -(eyes - BELOW_EYES);
    // Fora d'água só dos olhos para cima, balançando com a marola
    this.object.position.y = this.waterLevel + hidden + up * (peeking - hidden) + Math.sin(time * 1.7) * 0.012 * up;
    this.figure.object.visible = up > 0.01;
    this.pose.time = time;
    this.pose.headYaw = Math.sin(time * 0.6) * 10 * up;
    poseBiped(this.figure, STILL, this.pose);
  }
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

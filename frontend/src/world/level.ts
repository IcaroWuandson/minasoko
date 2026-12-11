import type * as THREE from 'three';
import type GUI from 'lil-gui';

/** Contrato comum das fases. */
export interface Level {
  readonly root: THREE.Object3D;
  readonly spawn: THREE.Vector3;
  /** Depois do physics.step(): copia corpos dinâmicos para os visuais. */
  sync(): void;
  /** Todo frame de render: animações, luzes, água. `player`: onde a Nagi está (os bichos reagem a ela). */
  update(frameDt: number, time: number, camera: THREE.Camera, player?: THREE.Vector3): void;
  addDebug?(gui: GUI): void;
  /** Quanto de água tem acima do ponto (m); zero ou negativo = fora d'água. */
  waterDepthAt?(x: number, y: number, z: number): number;
  /** Tira do mundo o que a fase criou (colisores, malhas, texturas). Depois disso ela não serve mais. */
  dispose?(): void;
}

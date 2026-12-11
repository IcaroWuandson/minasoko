import * as THREE from 'three';
import { palette } from '../data/palette';
import { retroMaterial } from '../render/retro-material';

/** Segundos de um ciclo inteiro: some, sobe, espia, afunda. */
const PERIOD = 17;
/** Quanto a cabeça fica abaixo da água quando ele está escondido (m). */
const HIDDEN = 0.5;

/**
 * O Mogu espiando da água na tela de início: só o alto da cabeça, o prato e os olhos, que sobem
 * devagar, ficam olhando para a Nagi e somem de novo. É um dublê de poucas faces para ser visto
 * de longe: o corpo dele não existe aqui. Sai quando o modelo do Mogu for refeito.
 */
export class MoguPeek {
  readonly object = new THREE.Group();
  private readonly head = new THREE.Group();
  private readonly eyelids: THREE.Mesh[] = [];
  private raised = 0;

  /** `waterLevel`: altura da água parada. `lookAt`: para onde ele olha (a Nagi). */
  constructor(position: { x: number; z: number }, waterLevel: number, lookAt: { x: number; z: number }) {
    const skin = retroMaterial({ color: palette.moguSkin });
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.27, 8, 5, 0, Math.PI * 2, 0, Math.PI * 0.62), skin);
    dome.scale.set(1, 0.82, 1.05);
    // O prato d'água no alto da cabeça, com a borda mais escura
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.17, 0.035, 8), retroMaterial({ color: palette.moguShell }));
    rim.position.y = 0.215;
    const dish = new THREE.Mesh(new THREE.CylinderGeometry(0.125, 0.125, 0.012, 8), retroMaterial({ color: palette.dishWater }));
    dish.position.y = 0.236;
    this.head.add(dome, rim, dish);
    const white = retroMaterial({ color: '#f2ecd6' });
    const dark = retroMaterial({ color: palette.ink });
    for (const side of [-1, 1]) {
      const eye = new THREE.Mesh(new THREE.SphereGeometry(0.058, 6, 4), white);
      eye.position.set(side * 0.105, 0.105, 0.215);
      const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.03, 5, 3), dark);
      pupil.position.set(side * 0.105, 0.105, 0.262);
      const lid = new THREE.Mesh(new THREE.SphereGeometry(0.064, 6, 3, 0, Math.PI * 2, 0, Math.PI * 0.5), skin);
      lid.position.copy(eye.position);
      this.eyelids.push(lid);
      this.head.add(eye, pupil, lid);
    }
    this.head.traverse((o) => {
      o.castShadow = false;
      o.receiveShadow = false;
    });
    this.object.add(this.head);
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
    // Fora d'água só do meio dos olhos para cima, balançando com a marola
    this.head.position.y = -HIDDEN + up * (HIDDEN - 0.1) + Math.sin(time * 1.7) * 0.012 * up;
    this.head.rotation.y = Math.sin(time * 0.6) * 0.18 * up;
    this.head.visible = up > 0.01;
    // Pisca de vez em quando: a pálpebra desce sobre o olho
    const blink = time % 3.7 < 0.14 ? 1 : 0;
    for (const lid of this.eyelids) lid.rotation.x = blink ? 0.2 : -1.1;
  }
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

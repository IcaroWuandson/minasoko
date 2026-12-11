import * as THREE from 'three';
import type { Figure } from '../characters/figure';
import type { VillagerProp } from './villager-props';

/**
 * O que um aldeão faz no posto dele:
 *   sweep       varre o quintal com a vassoura nas duas mãos
 *   draw-water  puxa a corda do poço, uma mão depois da outra
 *   tend-rack   ajeita os feixes no varal de arroz, de braços erguidos
 *   hoe         capina com a enxada: ergue e desce
 *   mend-net    remenda a rede no varal, com as mãos à altura do peito
 *   sit         descansa sentado num banco, olhando o movimento
 *   carry       leva fardos de um ponto a outro, um de cada vez, no ombro
 *   stroll      anda pelas ruas, com paradas
 */
export const VILLAGER_ACTS = ['sweep', 'draw-water', 'tend-rack', 'hoe', 'mend-net', 'sit', 'carry', 'stroll'] as const;
export type VillagerAct = (typeof VILLAGER_ACTS)[number];

export interface ActInfo {
  /** Anda por uma rota; os outros não saem do lugar. */
  walks: boolean;
  /** Ferramenta segurada com as duas mãos, apoiada no chão quando ele descansa. */
  tool?: VillagerProp;
  /** Quanto dura cada trecho de trabalho e cada descanso (s: mínimo, máximo). */
  work: [number, number];
  rest: [number, number];
  /** Para onde a cabeça inclina enquanto trabalha (graus; positivo = para baixo). */
  pitch: number;
  /** Até onde a cabeça vira quando ele olha em volta, parado (graus). */
  glance: number;
}

export const ACTS: Record<VillagerAct, ActInfo> = {
  sweep: { walks: false, tool: 'broom', work: [9, 16], rest: [3, 6], pitch: 18, glance: 45 },
  'draw-water': { walks: false, work: [6, 9], rest: [4, 8], pitch: 10, glance: 50 },
  'tend-rack': { walks: false, work: [8, 14], rest: [3, 6], pitch: -10, glance: 45 },
  hoe: { walks: false, tool: 'hoe', work: [10, 18], rest: [4, 7], pitch: 14, glance: 50 },
  'mend-net': { walks: false, work: [12, 22], rest: [3, 5], pitch: 22, glance: 40 },
  sit: { walks: false, work: [1, 1], rest: [1, 1], pitch: 0, glance: 65 },
  carry: { walks: true, work: [1, 1], rest: [1, 1], pitch: 0, glance: 30 },
  stroll: { walks: true, work: [1, 1], rest: [1, 1], pitch: 0, glance: 60 },
};

const DEG = Math.PI / 180;
const X = new THREE.Vector3(1, 0, 0);
const Y = new THREE.Vector3(0, 1, 0);
const Z = new THREE.Vector3(0, 0, 1);
const qa = new THREE.Quaternion();
const qb = new THREE.Quaternion();
const target = new THREE.Quaternion();

/**
 * Leva um osso até a rotação (x, y, z) em graus, na medida `w` (0 = fica como a pose comum deixou).
 * Mesma ordem e mesmas convenções de characters/biped-pose.ts.
 */
function lean(bone: THREE.Object3D, w: number, x: number, y = 0, z = 0): void {
  if (w <= 0) return;
  target.setFromAxisAngle(Z, z * DEG).multiply(qa.setFromAxisAngle(Y, y * DEG)).multiply(qb.setFromAxisAngle(X, x * DEG));
  bone.quaternion.slerp(target, Math.min(1, w));
}

/** O que muda de um instante para outro no trabalho de um aldeão. */
export interface ActPose {
  /** 0 = descansando em pé, 1 = trabalhando. */
  work: number;
  /** Tempo de trabalho acumulado (s): para quando ele para. */
  time: number;
  /** 0 a 1: com o fardo no ombro. */
  load: number;
  /** Altura do assento, nas medidas do modelo (m); só para `sit`. */
  seat: number;
}

/** Quanto a enxada está erguida (0 = cravada no chão, 1 = no alto), ao longo de um golpe. */
export function hoeLift(time: number): number {
  const u = (time / 2.6) % 1;
  // Sobe devagar, desce de uma vez e fica um instante no chão, puxando a terra
  if (u < 0.5) return THREE.MathUtils.smootherstep(u, 0, 0.5);
  if (u < 0.66) return 1 - THREE.MathUtils.smootherstep(u, 0.5, 0.66);
  return 0;
}

/**
 * Por cima da pose comum (poseBiped), o gesto de cada trabalho. Tudo contínuo no tempo: quem chama
 * suaviza `work` e `load`.
 */
export function poseAct(act: VillagerAct, figure: Figure, p: ActPose): void {
  const b = figure.bones;
  const w = p.work;
  const t = p.time;
  const tool = ACTS[act].tool;
  if (tool) {
    // Descansando, a ferramenta fica em pé na mão direita, apoiada no chão
    lean(b.upperArm_R, 1 - w, -10, 0, -6);
    lean(b.forearm_R, 1 - w, -28);
  }
  if (act === 'sweep') {
    const s = Math.sin(t * 2.5);
    lean(b.spine, w, 15, 12 * s);
    lean(b.chest, w, 9, 10 * s);
    lean(b.upperArm_R, w, -34 - 6 * s, 0, 14);
    lean(b.forearm_R, w, -32 + 8 * s);
    lean(b.upperArm_L, w, -52 + 6 * s, 0, -26);
    lean(b.forearm_L, w, -96);
  } else if (act === 'draw-water') {
    const s = Math.sin(t * 3.1);
    lean(b.spine, w, 11 + 3 * Math.sin(t * 6.2));
    lean(b.chest, w, 6);
    lean(b.upperArm_L, w, -78 + 30 * s, 0, -10);
    lean(b.forearm_L, w, -52 - 26 * s);
    lean(b.upperArm_R, w, -78 - 30 * s, 0, 10);
    lean(b.forearm_R, w, -52 + 26 * s);
  } else if (act === 'tend-rack') {
    const s = Math.sin(t * 1.5);
    const c = Math.sin(t * 1.5 + 1.9);
    lean(b.spine, w, -3);
    lean(b.upperArm_L, w, -100 - 16 * s, 0, -6);
    lean(b.forearm_L, w, -38 + 16 * s);
    lean(b.upperArm_R, w, -100 - 16 * c, 0, 6);
    lean(b.forearm_R, w, -38 + 16 * c);
  } else if (act === 'hoe') {
    const lift = hoeLift(t);
    lean(b.spine, w, 32 - 24 * lift);
    lean(b.chest, w, 12 - 9 * lift);
    // A direita vai à frente e embaixo, a esquerda fica junto da cintura: o cabo desce inclinado até o chão
    lean(b.upperArm_R, w, -74 - 52 * lift, 0, 10);
    lean(b.forearm_R, w, -10 - 44 * lift);
    lean(b.upperArm_L, w, 8 - 84 * lift, 0, -22);
    lean(b.forearm_L, w, -98 - 2 * lift);
  } else if (act === 'mend-net') {
    const s = Math.sin(t * 4.7) * (0.6 + 0.4 * Math.sin(t * 0.9));
    lean(b.spine, w, 8);
    lean(b.upperArm_L, w, -44, 0, -14);
    lean(b.forearm_L, w, -86 + 8 * s);
    lean(b.upperArm_R, w, -40 - 6 * s, 0, 14);
    lean(b.forearm_R, w, -92 - 9 * s);
  } else if (act === 'sit') {
    // Coxas na horizontal, pés no chão, mãos nos joelhos
    for (const side of ['L', 'R'] as const) {
      const sign = side === 'L' ? 1 : -1;
      lean(b[`thigh_${side}`], 1, -84, 0, sign * 7);
      lean(b[`shin_${side}`], 1, 82);
      lean(b[`foot_${side}`], 1, 2);
      lean(b[`upperArm_${side}`], 1, -36, 0, sign * 4);
      lean(b[`forearm_${side}`], 1, -46);
    }
    lean(b.spine, 1, 7 + 1.5 * Math.sin(t * 0.4));
    b.hips.position.y = p.seat + 0.085 * (figure.skeleton.measures.body / 1.68);
  } else if (act === 'carry') {
    // O braço direito segura o fardo no ombro; o corpo compensa o peso
    lean(b.upperArm_R, p.load, -128, 0, -8);
    lean(b.forearm_R, p.load, -92);
    lean(b.spine, p.load * 0.6, 7, 0, 3);
  }
}

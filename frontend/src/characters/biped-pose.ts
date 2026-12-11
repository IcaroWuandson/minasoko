import * as THREE from 'three';
import type { Figure } from './figure';

const DEG = Math.PI / 180;

/** O que muda de um instante para outro na pose de quem anda em duas pernas. Tudo contínuo: quem chama suaviza. */
export interface BipedPose {
  /** Fase da passada (rad): em 0 a perna esquerda está toda à frente. */
  phase: number;
  /** 0 = parado, 1 = passada inteira. */
  move: number;
  /** Tempo (s), para a respiração de quem está parado. */
  time: number;
  /** Para onde a cabeça vira e inclina (graus; positivo = para a esquerda dele, e para baixo). */
  headYaw: number;
  headPitch: number;
  /** 0 a 1: curvado numa reverência. */
  bow: number;
  /** 0 a 1: nadando de bruços (braçadas e pernada de rã). */
  swim: number;
  /** Fase da braçada (rad). */
  stroke: number;
}

export function restBipedPose(): BipedPose {
  return { phase: 0, move: 0, time: 0, headYaw: 0, headPitch: 0, bow: 0, swim: 0, stroke: 0 };
}

/** O jeito de andar de um personagem. */
export interface BipedStyle {
  /** Metros por ciclo (dois passos). */
  stride: number;
  /** Quanto o joelho dobra na passada e quanto os braços balançam (graus). */
  knee: number;
  arms: number;
  /** Gingado: o corpo tomba para o lado da perna de apoio (graus). */
  waddle: number;
  /** Cotovelo dobrado em descanso (graus). */
  elbow: number;
}

const X = new THREE.Vector3(1, 0, 0);
const Y = new THREE.Vector3(0, 1, 0);
const Z = new THREE.Vector3(0, 0, 1);
const qa = new THREE.Quaternion();
const qb = new THREE.Quaternion();

/** Rotação em graus nos eixos do mundo, aplicada na ordem x, y, z (como nos clipes da Nagi). */
function rot(bone: THREE.Object3D, x: number, y = 0, z = 0): void {
  bone.quaternion.setFromAxisAngle(Z, z * DEG).multiply(qa.setFromAxisAngle(Y, y * DEG)).multiply(qb.setFromAxisAngle(X, x * DEG));
}

function mix(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/** Comprimento da perna (do quadril ao tornozelo), pelas posições de descanso. */
export function legLength(figure: Figure): number {
  return Math.abs(figure.rest.shin_L.y) + Math.abs(figure.rest.foot_L.y);
}

/**
 * Põe os ossos na pose. Convenções da Nagi (ver player/nagi-model.ts): coxa e braço com x negativo
 * vão para a frente; canela com x positivo dobra o joelho; antebraço com x negativo dobra o
 * cotovelo; coluna com x positivo curva para a frente.
 */
export function poseBiped(figure: Figure, style: BipedStyle, p: BipedPose): void {
  const b = figure.bones;
  // Quem não tem pernas (a nure-onna) só usa o tronco, os braços e a cabeça
  const legs = 'thigh_L' in b;
  const leg = legs ? legLength(figure) : 1;
  // A abertura sai do comprimento da passada: assim o pé de apoio não escorrega no chão
  const swing = (Math.asin(Math.min(0.6, style.stride / (4 * leg))) / DEG) * p.move;
  const walk = 1 - p.swim;
  const breath = Math.sin(p.time * 1.7);
  const kick = 0.5 - 0.5 * Math.cos(p.stroke); // 0 = recolhido, 1 = esticado

  let drop = 0;
  for (const side of ['L', 'R'] as const) {
    const sign = side === 'L' ? 1 : -1;
    const phase = p.phase + (side === 'L' ? 0 : Math.PI);
    // Metade do ciclo no chão, indo para trás; na outra metade a perna dobra e volta para a frente
    const lifted = Math.max(0, -Math.sin(phase));
    const thighWalk = -swing * Math.cos(phase) - style.knee * 0.45 * lifted * p.move;
    const shinWalk = (style.knee * lifted + 4) * p.move;
    // Pernada de rã: recolhe abrindo os joelhos, estica fechando
    const thighSwim = -55 * (1 - kick) + 12;
    const shinSwim = 95 * (1 - kick);
    const thigh = mix(thighWalk, thighSwim, p.swim);
    const shin = mix(shinWalk, shinSwim, p.swim);
    if (legs) {
      rot(b[`thigh_${side}`], thigh, 0, sign * p.swim * (8 + 30 * (1 - kick)));
      rot(b[`shin_${side}`], shin);
      // O pé de apoio fica chapado no chão; nadando, estica como nadadeira
      rot(b[`foot_${side}`], mix(-(thigh + shin) * (1 - lifted * 0.15), 45 * kick, p.swim));
      if (lifted === 0) drop = Math.max(drop, leg * (1 - Math.cos(thigh * DEG)));
    }

    // Braços: balançam ao contrário das pernas; nadando, braçada de peito
    const armWalk = style.arms * Math.cos(phase) * p.move;
    const reach = 0.5 + 0.5 * Math.cos(p.stroke + 0.9);
    const armSwim = -150 + 85 * (1 - reach);
    rot(
      b[`upperArm_${side}`],
      mix(armWalk + p.bow * -18, armSwim, p.swim),
      0,
      sign * mix(3 + 1.5 * breath + style.waddle * 0.6 * p.move, 18 + 55 * (1 - reach), p.swim),
    );
    rot(b[`forearm_${side}`], mix(-(style.elbow + style.arms * 0.4 * Math.max(0, -Math.cos(phase)) * p.move), -50 * (1 - reach), p.swim));
    rot(b[`hand_${side}`], 0);
  }

  // Tronco: gira um pouco com a passada, ginga para o lado da perna de apoio, respira, e curva na reverência
  const sway = Math.sin(p.phase) * p.move * walk;
  rot(b.hips, 0, -3 * Math.cos(p.phase) * p.move * walk, style.waddle * sway);
  rot(b.spine, 28 * p.bow + 2 * p.move * walk, 0, -style.waddle * 0.5 * sway);
  rot(b.chest, 26 * p.bow + 0.8 * breath * (1 - p.move), 5 * Math.cos(p.phase) * p.move * walk, -style.waddle * 0.3 * sway);
  rot(b.neck, 10 * p.bow + p.headPitch * 0.4 - 30 * p.swim, p.headYaw * 0.4);
  rot(b.head, 8 * p.bow + p.headPitch * 0.6 - 38 * p.swim, p.headYaw * 0.6);

  // Com as pernas abertas o quadril fica mais baixo; no meio do passo, sobe
  b.hips.position.copy(figure.rest.hips);
  b.hips.position.y -= drop * walk;
  b.hips.position.x += style.waddle * 0.0012 * sway;
}

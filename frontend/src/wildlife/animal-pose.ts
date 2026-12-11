import * as THREE from 'three';
import { ANIMAL_BONES, type AnimalBone, type AnimalSkeleton, type AnimalSpecies } from './animal-species';

const DEG = Math.PI / 180;
const TAU = Math.PI * 2;

/** O esqueleto de um animal na cena: os ossos pelo nome e o comprimento das patas. */
export interface AnimalRig {
  /** O que vai na cena (o modelo, ou só os ossos nos testes). */
  object: THREE.Object3D;
  bones: Record<AnimalBone, THREE.Object3D>;
  foreLeg: number;
  hindLeg: number;
}

/** Acha os ossos num modelo carregado (ou clonado). */
export function rigOf(object: THREE.Object3D, skeleton: AnimalSkeleton): AnimalRig {
  const bones = {} as Record<AnimalBone, THREE.Object3D>;
  for (const name of ANIMAL_BONES) {
    const bone = object.getObjectByName(name);
    if (!bone) throw new Error(`Osso "${name}" não encontrado no modelo do animal`);
    bones[name] = bone;
  }
  const m = skeleton.measures;
  return { object, bones, foreLeg: m.foreUpper + m.foreLower, hindLeg: m.hindUpper + m.hindLower };
}

/** Só o esqueleto, sem malha, a partir dos dados do Blender: para os testes e para quando o modelo falta. */
export function referenceRig(skeleton: AnimalSkeleton): AnimalRig {
  const object = new THREE.Group();
  const made = new Map<string, THREE.Object3D>();
  for (const b of skeleton.bones) {
    const bone = new THREE.Bone();
    bone.name = b.name;
    bone.position.fromArray(b.position);
    (b.parent ? made.get(b.parent)! : object).add(bone);
    made.set(b.name, bone);
  }
  return rigOf(object, skeleton);
}

/** O que muda de um instante para outro na pose. Tudo contínuo: quem chama suaviza. */
export interface AnimalPose {
  /** Fase da passada (rad). */
  phase: number;
  /** 0 = parado nas quatro patas, 1 = passada inteira. */
  move: number;
  /** 0 = a passo, 1 = na corrida. */
  run: number;
  /** 0 a 1: cabeça no chão, pastando ou fuçando. */
  graze: number;
  /** 0 a 1: cabeça erguida, atento. */
  alert: number;
  /** Para onde a cabeça vira (graus; positivo = para a esquerda dele). */
  headYaw: number;
  /** 0 a 1: cauda erguida. */
  tail: number;
  /** Abano da cauda (graus). */
  wag: number;
}

export function restPose(): AnimalPose {
  return { phase: 0, move: 0, run: 0, graze: 0, alert: 0, headYaw: 0, tail: 0, wag: 0 };
}

type Leg = 'foreleg_L' | 'foreleg_R' | 'hindleg_L' | 'hindleg_R';
const LEGS: readonly Leg[] = ['hindleg_L', 'foreleg_L', 'hindleg_R', 'foreleg_R'];
const FOOT = { foreleg_L: 'forefoot_L', foreleg_R: 'forefoot_R', hindleg_L: 'hindfoot_L', hindleg_R: 'hindfoot_R' } as const;

/** Em que ponto do ciclo cada pata está (fração da passada). */
const GAITS: Record<'walk' | 'trot' | 'gallop', Record<Leg, number>> = {
  // A passo: uma pata de cada vez, trás e frente do mesmo lado em seguida
  walk: { hindleg_L: 0, foreleg_L: 0.25, hindleg_R: 0.5, foreleg_R: 0.75 },
  // A trote: em diagonal
  trot: { hindleg_L: 0, foreleg_R: 0, hindleg_R: 0.5, foreleg_L: 0.5 },
  // A galope: as de trás empurram quase juntas, depois as da frente recebem
  gallop: { hindleg_L: 0, hindleg_R: 0.1, foreleg_L: 0.5, foreleg_R: 0.62 },
};

const X = new THREE.Vector3(1, 0, 0);
const Y = new THREE.Vector3(0, 1, 0);
const qa = new THREE.Quaternion();

/** Ângulos de uma pata num ponto do ciclo: `swing` no ombro ou quadril, `fold` na junta de baixo. */
function legAt(phase: number, swing: number, fold: number, out: { upper: number; lower: number }): void {
  // Metade do ciclo no chão, indo para trás; na outra metade a pata dobra e volta para a frente
  const lifted = Math.max(0, -Math.sin(phase));
  out.upper = -swing * Math.cos(phase) - fold * 0.35 * lifted;
  out.lower = fold * lifted;
}

const walkLeg = { upper: 0, lower: 0 };
const runLeg = { upper: 0, lower: 0 };

/**
 * Põe os ossos na pose. As rotações são em eixos do mundo (os ossos do kit têm descanso =
 * identidade): em torno de x, positivo leva patas para trás e pescoço para baixo. Devolve quanto
 * o animal sobe ou desce (m) com a passada.
 */
export function poseAnimal(rig: AnimalRig, species: AnimalSpecies, p: AnimalPose): number {
  const b = rig.bones;
  const run = p.run * p.move;

  for (const leg of LEGS) {
    const length = leg.startsWith('fore') ? rig.foreLeg : rig.hindLeg;
    // A passo, a abertura sai do comprimento da passada: assim o casco não escorrega no chão
    const walkSwing = Math.asin(Math.min(0.55, species.strideWalk / (4 * length)));
    legAt(p.phase + GAITS.walk[leg] * TAU, walkSwing, 34 * DEG, walkLeg);
    legAt(p.phase + GAITS[species.runGait][leg] * TAU, species.runSwing * DEG, 68 * DEG, runLeg);
    const upper = (walkLeg.upper + (runLeg.upper - walkLeg.upper) * p.run) * p.move;
    const lower = (walkLeg.lower + (runLeg.lower - walkLeg.lower) * p.run) * p.move;
    b[leg].quaternion.setFromAxisAngle(X, upper);
    b[FOOT[leg]].quaternion.setFromAxisAngle(X, lower);
  }

  // A galope o corpo balança: a frente sobe quando as de trás empurram, e o lombo dobra e estica
  const gallop = species.runGait === 'gallop' ? run : 0;
  const rock = Math.sin(p.phase + 0.6);
  b.hips.quaternion.setFromAxisAngle(X, -gallop * 5 * DEG * rock);
  b.chest.quaternion.setFromAxisAngle(X, gallop * 7 * DEG * Math.sin(p.phase - 0.9));

  // Pescoço e cabeça: no chão para comer, erguidos em alerta, esticados na corrida
  const nod = p.move * (1 - p.run) * 2.5 * Math.sin(p.phase * 2);
  const neck = p.graze * species.grazeNeck - p.alert * 7 + run * species.runNeck + nod + gallop * 4 * rock;
  const head = p.graze * species.grazeHead + p.alert * 3 - run * species.runNeck * 0.8 - nod * 0.6;
  b.neck.quaternion.setFromAxisAngle(Y, p.headYaw * 0.4 * DEG).multiply(qa.setFromAxisAngle(X, neck * DEG));
  b.head.quaternion.setFromAxisAngle(Y, p.headYaw * 0.6 * DEG).multiply(qa.setFromAxisAngle(X, head * DEG));
  b.tail.quaternion.setFromAxisAngle(Y, p.wag * DEG).multiply(qa.setFromAxisAngle(X, (p.tail * species.tailUp + gallop * 6 * rock) * DEG));

  // Pata aberta alcança menos chão: o corpo desce um pouco; a galope, sobe no salto
  const walkSwing = Math.asin(Math.min(0.55, species.strideWalk / (4 * rig.foreLeg)));
  const swing = (walkSwing + (species.runSwing * DEG - walkSwing) * p.run) * p.move;
  const drop = rig.foreLeg * (1 - Math.cos(swing)) * 0.6;
  const leap = gallop * species.skeleton.measures.shoulder * 0.07 * (0.5 - 0.5 * Math.cos(p.phase * 2 + 0.4));
  return leap - drop;
}

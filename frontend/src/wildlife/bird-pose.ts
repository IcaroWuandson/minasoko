import * as THREE from 'three';
import { BIRD_BONES, type BirdBone, type BirdSkeleton, type BirdSpecies } from './bird-species';

const DEG = Math.PI / 180;

/** O esqueleto de uma ave na cena: os ossos pelo nome e as medidas que a pose usa. */
export interface BirdRig {
  /** O que vai na cena (o modelo, ou só os ossos nos testes). */
  object: THREE.Object3D;
  bones: Record<BirdBone, THREE.Object3D>;
  /** Quadril relativo ao osso do corpo (y, z): com o corpo levantado, a ave sobe para os pés ficarem no chão. */
  hip: { y: number; z: number };
}

/** Acha os ossos num modelo carregado (ou clonado). */
export function rigOf(object: THREE.Object3D, skeleton: BirdSkeleton): BirdRig {
  const bones = {} as Record<BirdBone, THREE.Object3D>;
  for (const name of BIRD_BONES) {
    const bone = object.getObjectByName(name);
    if (!bone) throw new Error(`Osso "${name}" não encontrado no modelo do pássaro`);
    bones[name] = bone;
  }
  const hip = skeleton.bones.find((b) => b.name === 'leg_L')!.position;
  return { object, bones, hip: { y: hip[1], z: hip[2] } };
}

/** Só o esqueleto, sem malha, a partir dos dados do Blender: para os testes e para quando o modelo falta. */
export function referenceRig(skeleton: BirdSkeleton): BirdRig {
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
export interface BirdPose {
  /** 0 = asas abertas, 1 = fechadas junto ao corpo. */
  fold: number;
  /** Fase da batida (rad) e quanto ela vale (0 = planando, 1 = batida inteira). */
  flap: number;
  flapAmp: number;
  /** 0 = corpo na horizontal (voo), 1 = em pé (pousado). */
  stand: number;
  /** 0 = pernas para baixo, 1 = recolhidas para trás. */
  tuck: number;
  /** Para onde a cabeça olha (graus). */
  headYaw: number;
  headPitch: number;
  /** 0 a 1: o corpo tomba para a frente e o bico vai ao chão. */
  peck: number;
}

export function restPose(): BirdPose {
  return { fold: 0, flap: 0, flapAmp: 0, stand: 0, tuck: 0, headYaw: 0, headPitch: 0, peck: 0 };
}

const X = new THREE.Vector3(1, 0, 0);
const Y = new THREE.Vector3(0, 1, 0);
const Z = new THREE.Vector3(0, 0, 1);
const qa = new THREE.Quaternion();
const qb = new THREE.Quaternion();
const qc = new THREE.Quaternion();

/** Asa fechada: dobra para trás (em torno de y) e deixa a borda da frente cair junto ao corpo. */
const FOLD = new THREE.Quaternion().setFromAxisAngle(Y, 80 * DEG).multiply(new THREE.Quaternion().setFromAxisAngle(X, 22 * DEG));
const TIP_FOLD = new THREE.Quaternion().setFromAxisAngle(Y, -6 * DEG);
/** Com a asa fechada, a ponta encolhe: asa dobrada tem metade do comprimento. */
const TIP_SHRINK = 0.4;

/** Espelha uma rotação do lado esquerdo (+x) para o direito. */
function mirror(q: THREE.Quaternion): THREE.Quaternion {
  return q.set(q.x, -q.y, -q.z, q.w);
}

/**
 * Põe os ossos na pose. As rotações são em eixos do mundo (os ossos do kit têm descanso =
 * identidade): x levanta e baixa, y vira, z inclina. Devolve quanto a ave precisa subir (m) para
 * os pés continuarem no chão com o corpo levantado.
 */
export function poseBird(rig: BirdRig, species: BirdSpecies, p: BirdPose): number {
  const b = rig.bones;
  const pitch = p.stand * species.perchPitch - p.peck * 38;
  const flying = 1 - p.stand;

  b.body.quaternion.setFromAxisAngle(X, -pitch * DEG);
  const tuckNeck = flying * species.neckTuck;
  b.neck.quaternion.setFromAxisAngle(X, (pitch * 0.5 - tuckNeck) * DEG);
  b.head.quaternion
    .setFromAxisAngle(Y, p.headYaw * DEG)
    .multiply(qa.setFromAxisAngle(X, (pitch * 0.5 + tuckNeck + p.headPitch + p.peck * 30) * DEG));
  b.tail.quaternion.setFromAxisAngle(X, (p.stand * species.perchPitch * 0.4 - p.peck * 20 + flying * 4 * Math.sin(p.flap - 1.6) * p.flapAmp) * DEG);

  // Pernas: ficam na vertical com o corpo levantado; em voo, recolhidas para trás
  qa.setFromAxisAngle(X, (pitch + p.tuck * 72) * DEG);
  b.leg_L.quaternion.copy(qa);
  b.leg_R.quaternion.copy(qa);

  // Asas: a batida sobe e desce em torno de z; a ponta vem atrasada e dobra mais na descida
  const beat = Math.sin(p.flap);
  const lag = Math.sin(p.flap - 1.0);
  const amp = species.flapAmp * p.flapAmp;
  const open = qa.setFromAxisAngle(Z, (6 + amp * beat + (1 - p.flapAmp) * 3) * DEG);
  b.wing_L.quaternion.copy(open).slerp(FOLD, p.fold);
  b.wing_R.quaternion.copy(mirror(qb.copy(b.wing_L.quaternion)));
  const tip = qc.setFromAxisAngle(Z, (-6 + amp * 0.65 * lag - amp * 0.25) * DEG);
  b.wingtip_L.quaternion.copy(tip).slerp(TIP_FOLD, p.fold);
  b.wingtip_R.quaternion.copy(mirror(qb.copy(b.wingtip_L.quaternion)));
  const shrink = 1 + (TIP_SHRINK - 1) * p.fold;
  b.wingtip_L.scale.x = shrink;
  b.wingtip_R.scale.x = shrink;

  // Com o corpo levantado o quadril muda de altura: a ave sobe ou desce para os pés ficarem no chão
  const a = -pitch * DEG;
  return -(rig.hip.y * Math.cos(a) - rig.hip.z * Math.sin(a) - rig.hip.y);
}

import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { applyRetroMaterials, lightBothSides } from '../render/retro-material';

/** O que o kit de personagens grava em src/data/<nome>-skeleton.json (tools/blender/lib/character.py). */
export interface FigureSkeleton {
  measures: Record<string, number>;
  bones: { name: string; parent: string | null; position: number[] }[];
}

/** Ossos de quem anda em duas pernas, com os nomes e as convenções da Nagi. L = +x, o lado esquerdo dele. */
export const UPPER_BONES = ['hips', 'spine', 'chest', 'neck', 'head', 'upperArm_L', 'forearm_L', 'hand_L', 'upperArm_R', 'forearm_R', 'hand_R'] as const;
export const LEG_BONES = ['thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R'] as const;
export const BIPED_BONES = [...UPPER_BONES, ...LEG_BONES] as const;
export type BipedBone = (typeof BIPED_BONES)[number];

/** Um personagem na cena: o que desenhar e os ossos pelo nome. */
export interface Figure {
  /** O que vai na cena (o modelo, ou só os ossos nos testes), com os pés na origem. */
  object: THREE.Object3D;
  bones: Record<string, THREE.Object3D>;
  /** Posição de descanso de cada osso, relativa ao pai. */
  rest: Record<string, THREE.Vector3>;
  skeleton: FigureSkeleton;
}

function figureOf(object: THREE.Object3D, skeleton: FigureSkeleton): Figure {
  const bones: Record<string, THREE.Object3D> = {};
  const rest: Record<string, THREE.Vector3> = {};
  for (const b of skeleton.bones) {
    const bone = object.getObjectByName(b.name);
    if (!bone) throw new Error(`Osso "${b.name}" não encontrado no modelo`);
    bones[b.name] = bone;
    rest[b.name] = new THREE.Vector3().fromArray(b.position);
  }
  return { object, bones, rest, skeleton };
}

/** Só o esqueleto, sem malha, a partir dos dados do Blender: para os testes e para quando o modelo falta. */
export function referenceFigure(skeleton: FigureSkeleton): Figure {
  const object = new THREE.Group();
  const made = new Map<string, THREE.Object3D>();
  for (const b of skeleton.bones) {
    const bone = new THREE.Bone();
    bone.name = b.name;
    bone.position.fromArray(b.position);
    (b.parent ? made.get(b.parent)! : object).add(bone);
    made.set(b.name, bone);
  }
  return figureOf(object, skeleton);
}

/** Uma cópia do modelo carregado, pronta para a cena, com os materiais do jogo. */
export function createFigure(gltf: GLTF, skeleton: FigureSkeleton): Figure {
  if (!gltf.scene.userData.figureReady) {
    applyRetroMaterials(gltf.scene);
    gltf.scene.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      // Cabelo, franja e pano rasgado são placas recortadas: a luz bate igual nos dois lados
      if (mesh.isMesh && (mesh.material as THREE.Material).alphaTest > 0) lightBothSides(mesh.material as THREE.Material);
    });
    gltf.scene.userData.figureReady = true;
  }
  const model = cloneSkinned(gltf.scene);
  model.traverse((obj) => {
    // A caixa de recorte de malhas com pele não acompanha a animação
    if ((obj as THREE.SkinnedMesh).isSkinnedMesh) obj.frustumCulled = false;
  });
  const holder = new THREE.Group();
  holder.add(model);
  return { ...figureOf(model, skeleton), object: holder };
}

export function modelUrl(name: string): string {
  return `/assets/models/${name}.glb`;
}

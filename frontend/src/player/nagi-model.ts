import * as THREE from 'three';
import type { Assets } from '../core/assets';
import skeleton from '../data/nagi-skeleton.json';
import { applyRetroMaterials } from '../render/retro-material';
import { Scarf } from './scarf';

/**
 * Nagi. O modelo (malha com pele, textura e esqueleto) é gerado por `tools/blender/build-nagi.py`
 * e chega como `nagi.glb`. Os ossos têm rotação de descanso nula, alinhados com o mundo, então as
 * animações em código valem direto.
 *
 * Pose de descanso: em pé, virada para +Z, braços ao lado do corpo. Altura 1,60 m.
 * Convenções de rotação (graus, nos clipes):
 *   coxa/braço: x negativo = para frente, x positivo = para trás
 *   canela: x positivo = dobra o joelho · antebraço: x negativo = dobra o cotovelo
 *   braço/coxa esquerdos (+X): z positivo = abre para fora; direitos: z negativo = abre para fora
 */
export const NAGI_BONES = [
  'hips',
  'spine',
  'chest',
  'neck',
  'head',
  'upperArm_L',
  'forearm_L',
  'hand_L',
  'upperArm_R',
  'forearm_R',
  'hand_R',
  'thigh_L',
  'shin_L',
  'foot_L',
  'thigh_R',
  'shin_R',
  'foot_R',
] as const;
export type NagiBone = (typeof NAGI_BONES)[number];

export const NAGI_MODEL_URL = '/assets/models/nagi.glb';

interface SkeletonBone {
  name: string;
  parent: string | null;
  position: number[];
}
const SKELETON = skeleton.bones as SkeletonBone[];

/** Altura dos quadris na pose de descanso. */
export const HIPS_HEIGHT = SKELETON.find((b) => b.name === 'hips')!.position[1];
/** Altura do tornozelo (osso do pé) com a Nagi em pé. */
export const ANKLE_HEIGHT = 0.07;

/**
 * Pontos da sola (calcanhar e ponta), no espaço do osso do pé. Servem para apoiar o pé no chão
 * nos ciclos de andar/correr e para medir se ele desliza.
 */
export const SOLE_POINTS: readonly [number, number, number][] = [
  [0, -ANKLE_HEIGHT, -0.07],
  [0, -ANKLE_HEIGHT, 0.15],
];

/** Monta só a hierarquia de ossos (sem malha), a partir dos dados exportados pelo Blender. */
export function buildSkeletonRig(): THREE.Group {
  const rig = new THREE.Group();
  const byName = new Map<string, THREE.Object3D>();
  for (const b of SKELETON) {
    const bone = new THREE.Object3D();
    bone.name = b.name;
    bone.position.fromArray(b.position);
    (b.parent ? byName.get(b.parent)! : rig).add(bone);
    byName.set(b.name, bone);
  }
  return rig;
}

/** Onde a fita do lenço sai: o nó na nuca, relativo ao osso do peito. */
const SCARF_ANCHOR = new THREE.Vector3(0, 0.25, -0.125);

export class NagiModel {
  /** Raiz do visual (vai dentro do PlayerController). */
  readonly object = new THREE.Group();
  /** Pivô para inclinações procedurais (não é animado pelo mixer). */
  readonly lean = new THREE.Group();
  readonly bones = {} as Record<NagiBone, THREE.Object3D>;
  /** Osso extra, filho de `head`, para o olhar procedural: o mixer não o anima. */
  readonly headLook: THREE.Object3D;
  readonly scarf: Scarf;

  /** `rig` é a raiz do esqueleto (alvo do AnimationMixer). */
  private constructor(readonly rig: THREE.Object3D) {
    this.object.add(this.lean);
    this.lean.add(rig);
    for (const name of NAGI_BONES) {
      const bone = rig.getObjectByName(name);
      if (!bone) throw new Error(`Osso "${name}" não encontrado no modelo da Nagi`);
      this.bones[name] = bone;
    }
    const look = rig.getObjectByName('headLook');
    if (!look) throw new Error('Osso "headLook" não encontrado no modelo da Nagi');
    this.headLook = look;

    const anchor = new THREE.Object3D();
    anchor.position.copy(SCARF_ANCHOR);
    this.bones.chest.add(anchor);
    this.scarf = new Scarf(anchor);
  }

  /** Carrega o modelo do Blender. */
  static async load(assets: Assets): Promise<NagiModel> {
    const gltf = await assets.loadGLTF(NAGI_MODEL_URL);
    const rig = gltf.scene;
    applyRetroMaterials(rig);
    rig.traverse((obj) => {
      // A caixa de recorte de malhas com pele não acompanha a animação
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) obj.frustumCulled = false;
    });
    return new NagiModel(rig);
  }

  /** Só o esqueleto, sem malha, a partir dos mesmos dados do Blender. Para os testes sem tela. */
  static createReference(): NagiModel {
    return new NagiModel(buildSkeletonRig());
  }
}

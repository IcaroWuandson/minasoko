import * as THREE from 'three';
import type { Assets } from '../core/assets';
import type { Physics } from '../core/physics';
import { architectureMaterial, architectureMaterialsReady } from '../render/architecture-materials';
import { retroMaterial } from '../render/retro-material';
import { addCollisionSolids, splitCollision, type CollisionSolids } from './building-collision';

/**
 * Construções: cada .glb sai de um script tools/blender/build-<nome>.py e traz uma ou mais peças.
 * Cada peça tem a malha visível `<peça>` e a colisão `<peça>_col`, com a origem no centro da base,
 * no nível do chão, e a fachada olhando para +z.
 */
export const BUILDINGS = [
  'house-minka',
  'storehouse-kura',
  'watchtower',
  'gate-wall',
  'shrine-hall',
  'pagoda',
  // segundo lote
  'house-chief',
  'workshop',
  'bell-tower',
  'torii',
  'stone-lantern',
  'fence',
  'well',
  // terceiro lote
  'teahouse',
  'inn',
  'dojo',
  'granary',
  'bathhouse',
  'stable',
  'watermill',
  'fishing-hut',
  'temple-gate',
  'roadside-shrine',
  'pavilion',
  'bridge',
  'castle-turret',
  'castle-wall',
  'castle-keep',
  'row-house',
  'merchant-house',
  'village-props',
  'kiln',
] as const;
export type BuildingName = (typeof BUILDINGS)[number];

export function isBuilding(name: string): name is BuildingName {
  return (BUILDINGS as readonly string[]).includes(name);
}

export interface BuildingPiece {
  name: string;
  visual: THREE.Object3D;
  /** Sólidos de colisão, no espaço da peça (a malha `_col` nunca é desenhada). */
  collision: CollisionSolids | null;
  /** Caixa da peça em torno da própria origem. */
  box: THREE.Box3;
}

export interface BuildingModel {
  name: string;
  pieces: Map<string, BuildingPiece>;
}

/** Carrega um .glb de construção e separa as peças, já com os materiais compartilhados. */
export async function loadBuilding(assets: Assets, name: string): Promise<BuildingModel> {
  const gltf = await assets.loadGLTF(`/assets/models/${name}.glb`);
  const pieces = new Map<string, BuildingPiece>();
  const fallback = retroMaterial({ color: '#8a8378' });
  const top = [...gltf.scene.children];
  for (const obj of top) {
    if (obj.name.toLowerCase().endsWith('_col')) continue;
    obj.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const swap = (m: THREE.Material): THREE.Material => architectureMaterial(m.name) ?? fallback;
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
    });
    const col = top.find((c) => c.name === `${obj.name}_col`) as THREE.Mesh | undefined;
    const geo = col?.isMesh ? col.geometry : null;
    pieces.set(obj.name, {
      name: obj.name,
      visual: obj,
      collision: geo?.index
        ? splitCollision(geo.getAttribute('position').array, geo.getAttribute('uv')?.array ?? null, geo.index.array)
        : null,
      box: new THREE.Box3().setFromObject(obj),
    });
  }
  await architectureMaterialsReady(); // a construção não aparece branca enquanto a textura chega
  return { name, pieces };
}

/**
 * Põe uma peça no mundo: devolve uma cópia do visual já posicionada e cria os colisores fixos.
 * `yaw` em radianos, em torno do eixo vertical.
 */
export function placeBuilding(
  piece: BuildingPiece,
  physics: Physics,
  position: THREE.Vector3,
  yaw = 0,
): THREE.Object3D {
  const holder = new THREE.Group();
  holder.name = piece.name;
  holder.position.copy(position);
  holder.rotation.y = yaw;
  const visual = piece.visual.clone();
  visual.position.set(0, 0, 0);
  holder.add(visual);
  if (piece.collision) {
    holder.updateMatrixWorld(true);
    const v = new THREE.Vector3();
    addCollisionSolids(physics, piece.collision, (p) => {
      v.set(p[0], p[1], p[2]).applyMatrix4(holder.matrixWorld);
      p[0] = v.x;
      p[1] = v.y;
      p[2] = v.z;
    });
  }
  return holder;
}

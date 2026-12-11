import * as THREE from 'three';
import { retroMaterial } from '../render/retro-material';

/**
 * O que os aldeões têm nas mãos. São peças de poucos triângulos feitas aqui mesmo, de cor chapada,
 * com o material do jogo (só luz difusa).
 *   broom   vassoura de palha: a origem é a ponta que varre e o cabo sobe em +y
 *   hoe     enxada (kuwa): a origem é a lâmina, o cabo sobe em +y e a lâmina aponta para -z
 *   bale    fardo de arroz (tawara) deitado, ao comprido em z, com a origem no meio
 *   bucket  balde de madeira (oke) com alça, a origem no meio do fundo
 */
export type VillagerProp = 'broom' | 'hoe' | 'bale' | 'bucket';

const STRAW = '#a8935c';
const STRAW_DARK = '#6f5f38';
const BAMBOO = '#8f7b4a';
const WOOD = '#6e4c2e';
const WOOD_DARK = '#4a3420';
const IRON = '#4b4d54';

const materials = new Map<string, THREE.Material>();
const built = new Map<VillagerProp, THREE.Object3D>();

function part(geometry: THREE.BufferGeometry, color: string, x = 0, y = 0, z = 0): THREE.Mesh {
  if (!materials.has(color)) materials.set(color, retroMaterial({ color }));
  const mesh = new THREE.Mesh(geometry, materials.get(color));
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function build(kind: VillagerProp): THREE.Object3D {
  const group = new THREE.Group();
  group.name = `villager-${kind}`;
  if (kind === 'broom') {
    group.add(part(new THREE.CylinderGeometry(0.014, 0.014, 1.2, 5), BAMBOO, 0, 0.86, 0));
    const bristles = part(new THREE.CylinderGeometry(0.035, 0.13, 0.34, 6), STRAW, 0, 0.15, 0);
    bristles.scale.z = 0.45;
    group.add(bristles);
    group.add(part(new THREE.CylinderGeometry(0.04, 0.04, 0.03, 6), STRAW_DARK, 0, 0.3, 0));
  } else if (kind === 'hoe') {
    group.add(part(new THREE.CylinderGeometry(0.016, 0.018, 1.4, 5), WOOD, 0, 0.7, 0));
    const blade = part(new THREE.BoxGeometry(0.1, 0.018, 0.19), IRON, 0, -0.02, -0.08);
    blade.rotation.x = -0.35;
    group.add(blade);
  } else if (kind === 'bale') {
    const side = new THREE.CylinderGeometry(0.15, 0.15, 0.46, 8).rotateX(Math.PI / 2);
    group.add(part(side, STRAW));
    for (const z of [-0.13, 0.13]) group.add(part(new THREE.CylinderGeometry(0.156, 0.156, 0.03, 8).rotateX(Math.PI / 2), STRAW_DARK, 0, 0, z));
  } else {
    group.add(part(new THREE.CylinderGeometry(0.13, 0.11, 0.22, 8), WOOD, 0, 0.11, 0));
    group.add(part(new THREE.CylinderGeometry(0.134, 0.128, 0.025, 8), WOOD_DARK, 0, 0.16, 0));
    for (const x of [-0.12, 0.12]) group.add(part(new THREE.BoxGeometry(0.02, 0.14, 0.03), WOOD_DARK, x, 0.28, 0));
    group.add(part(new THREE.BoxGeometry(0.26, 0.02, 0.03), WOOD_DARK, 0, 0.35, 0));
  }
  return group;
}

/** Uma cópia da peça (a geometria e o material são os mesmos para todos). */
export function createVillagerProp(kind: VillagerProp): THREE.Object3D {
  if (!built.has(kind)) built.set(kind, build(kind));
  return built.get(kind)!.clone();
}

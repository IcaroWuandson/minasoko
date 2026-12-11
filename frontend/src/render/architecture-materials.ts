import * as THREE from 'three';
import { retroMaterial } from './retro-material';

/**
 * Materiais das construções. Os .glb gerados pelo kit (tools/blender/lib/architecture.py) não
 * carregam textura: cada face só diz o nome do material, e todas as construções dividem as mesmas
 * texturas de frontend/public/assets/textures/arch-*.png. Mesma lista de lib/arch_style.py.
 */
export const ARCHITECTURE_MATERIALS = [
  'arch-wood',
  'arch-wood-dark',
  'arch-plaster',
  'arch-earth',
  'arch-thatch',
  'arch-kawara',
  'arch-lacquer',
  'arch-stone',
  'arch-bronze',
  'arch-bamboo',
  'arch-granite',
  'arch-cloth',
  'arch-shingle',
  'arch-panels',
] as const;

const cache = new Map<string, THREE.MeshLambertMaterial>();
const loading: Promise<void>[] = [];

/** O material compartilhado com esse nome, ou null se não for um material de construção. */
export function architectureMaterial(name: string): THREE.MeshLambertMaterial | null {
  if (!(ARCHITECTURE_MATERIALS as readonly string[]).includes(name)) return null;
  let material = cache.get(name);
  if (!material) {
    let done: () => void = () => {};
    loading.push(new Promise((resolve) => (done = resolve)));
    // Se a textura falhar, a construção aparece sem ela (e o erro vai para o console), mas o jogo segue
    const map = new THREE.TextureLoader().load(`/assets/textures/${name}.png`, done, undefined, (err) => {
      console.error(`Textura "${name}" não carregou`, err);
      done();
    });
    material = retroMaterial({ map });
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.anisotropy = 4; // telhado e parede vistos de raspão não viram borrão
    map.flipY = false; // convenção do glTF
    material.name = name;
    cache.set(name, material);
  }
  return material;
}

/** Resolve quando todas as texturas pedidas até agora terminaram de carregar. */
export function architectureMaterialsReady(): Promise<void> {
  return Promise.all(loading).then(() => undefined);
}

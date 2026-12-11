import type * as THREE from 'three';

/**
 * Libera da placa de vídeo as geometrias e os materiais de tudo o que está debaixo de `root`.
 * As texturas ficam: quase sempre são compartilhadas. Um recurso liberado que ainda esteja em
 * uso em outro lugar é só reenviado no próximo desenho, então errar para mais não quebra nada.
 */
export function disposeObject(root: THREE.Object3D): void {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    mesh.geometry?.dispose();
    const material = mesh.material as THREE.Material | THREE.Material[] | undefined;
    if (Array.isArray(material)) for (const m of material) m.dispose();
    else material?.dispose();
    mesh.customDepthMaterial?.dispose();
    // Malhas instanciadas guardam a própria textura de matrizes
    (o as THREE.InstancedMesh).dispose?.();
  });
}

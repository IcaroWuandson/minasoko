import * as THREE from 'three';

/** Lado (m) dos blocos em que a mata e as pedras são divididas para o recorte. */
export const INSTANCE_BLOCK = 64;

/**
 * Separa pontos do mapa em blocos quadrados. Uma malha instanciada por bloco tem um contorno
 * pequeno, e aí o recorte pela câmera (e pela caixa da sombra) funciona; uma só para o mapa todo
 * é sempre desenhada inteira.
 */
export function groupByBlock<T extends { x: number; z: number }>(spots: readonly T[], size = INSTANCE_BLOCK): T[][] {
  const blocks = new Map<string, T[]>();
  for (const s of spots) {
    const key = `${Math.floor(s.x / size)},${Math.floor(s.z / size)}`;
    const list = blocks.get(key);
    if (list) list.push(s);
    else blocks.set(key, [s]);
  }
  return [...blocks.values()];
}

/**
 * Fecha o contorno de uma malha instanciada já preenchida. `margin`: folga (m) para o que o
 * vertex shader desloca (vento).
 */
export function boundInstances(mesh: THREE.InstancedMesh, margin = 0): void {
  mesh.instanceMatrix.needsUpdate = true;
  mesh.computeBoundingSphere();
  mesh.computeBoundingBox();
  if (margin > 0) {
    mesh.boundingSphere!.radius += margin;
    mesh.boundingBox!.expandByScalar(margin);
  }
}

/** Esconde as malhas que estão inteiras além de `far` metros (no plano) de `eye`: depois da névoa. */
export function hideBeyond(meshes: readonly THREE.InstancedMesh[], eye: THREE.Vector3, far: number): void {
  for (const mesh of meshes) {
    const sphere = mesh.boundingSphere;
    if (!sphere) continue;
    mesh.visible = Math.hypot(sphere.center.x - eye.x, sphere.center.z - eye.z) < far + sphere.radius;
  }
}

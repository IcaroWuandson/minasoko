import { RAPIER, type Physics } from '../core/physics';

/**
 * Colisão das construções. A malha `<peça>_col` do .glb é uma coleção de sólidos convexos (caixas,
 * prismas, rampas, troncos de telhado); o kit do Blender grava o número do sólido no UV de cada
 * vértice (parte inteira de u; 0 = faces soltas). Aqui cada sólido vira um colisor convexo.
 *
 * Por que não um colisor de triângulos só: contra triângulos soltos o controle da Nagi travava no
 * ar ao pular em bordas de 1,7 a 2,3 m. Com sólidos convexos ela pendura de 1,7 a 3,0 m.
 */
export interface CollisionSolids {
  /** Pontos (x, y, z, ...) de cada sólido convexo. */
  hulls: Float32Array[];
  /** Faces que não pertencem a nenhum sólido: viram um colisor de triângulos. */
  loose: { vertices: Float32Array; indices: Uint32Array } | null;
}

export function splitCollision(
  positions: ArrayLike<number>,
  uvs: ArrayLike<number> | null,
  indices: ArrayLike<number>,
): CollisionSolids {
  const count = positions.length / 3;
  const solidOf = (i: number): number => (uvs ? Math.floor(uvs[i * 2] + 1e-4) : 0);
  const points = new Map<number, number[]>();
  for (let i = 0; i < count; i++) {
    const id = solidOf(i);
    if (id < 1) continue;
    let list = points.get(id);
    if (!list) points.set(id, (list = []));
    list.push(positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]);
  }

  const looseIndex: number[] = [];
  for (let k = 0; k + 2 < indices.length; k += 3) {
    if (solidOf(indices[k]) < 1) looseIndex.push(indices[k], indices[k + 1], indices[k + 2]);
  }
  return {
    hulls: [...points.values()].map((p) => new Float32Array(p)),
    loose: looseIndex.length ? { vertices: Float32Array.from(positions), indices: Uint32Array.from(looseIndex) } : null,
  };
}

/**
 * Cria os colisores fixos de uma peça. `place` leva um ponto do espaço da peça para o mundo
 * (escreve no próprio vetor de 3 números).
 */
export function addCollisionSolids(
  physics: Physics,
  solids: CollisionSolids,
  place: (p: [number, number, number]) => void,
): number {
  const moved = (src: Float32Array): Float32Array => {
    const out = new Float32Array(src.length);
    const p: [number, number, number] = [0, 0, 0];
    for (let i = 0; i < src.length; i += 3) {
      p[0] = src[i];
      p[1] = src[i + 1];
      p[2] = src[i + 2];
      place(p);
      out.set(p, i);
    }
    return out;
  };
  let created = 0;
  for (const hull of solids.hulls) {
    const desc = RAPIER.ColliderDesc.convexHull(moved(hull));
    if (!desc) continue; // sólido degenerado (sem volume): não faz falta
    physics.world.createCollider(desc);
    created++;
  }
  if (solids.loose) {
    physics.world.createCollider(RAPIER.ColliderDesc.trimesh(moved(solids.loose.vertices), solids.loose.indices));
    created++;
  }
  return created;
}

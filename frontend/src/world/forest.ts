import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RAPIER, type Physics } from '../core/physics';
import { cellRandom } from '../core/random';
import { applyRetroMaterials, lightBothSides } from '../render/retro-material';
import { applyWind } from '../render/wind';
import { groveAt, trailAt } from './ground-cover';
import type { Terrain } from './terrain';

export const PINE_MODEL_URL = '/assets/models/tree-pine.glb';
/** Variações dentro do .glb (tools/blender/build-tree-pine.py). */
export const PINE_VARIANTS = ['pine_a', 'pine_b', 'pine_c'] as const;

/** Raio do tronco na base (m, escala 1) e altura do colisor. */
const TRUNK_RADIUS = 0.26;
const TRUNK_HEIGHT = 4;
/** Lado da célula do sorteio (m): no máximo uma árvore por célula. */
const CELL = 5;

export interface TreeSpot {
  x: number;
  y: number;
  z: number;
  yaw: number;
  scale: number;
  /** Índice em PINE_VARIANTS. */
  variant: number;
}

export interface ScatterOptions {
  seaLevel: number;
  /** Quanto de água tem acima do ponto (m). */
  waterDepth: (x: number, y: number, z: number) => number;
  /** Clareiras: nada nasce a menos de `radius` destes pontos. */
  clearings?: { x: number; z: number; radius: number }[];
  /** Multiplica a quantidade de árvores (1 = a de Minasoko; 0 = nenhuma). */
  density?: number;
  /** Bosque denso logo atrás da praia (padrão: sim). Mapas sem mar não têm. */
  coastal?: boolean;
  /** Altura acima do nível de referência até onde nasce árvore (m). */
  treeline?: number;
  /** Muda o sorteio: dois mapas com o mesmo relevo não teriam as árvores nos mesmos lugares. */
  salt?: number;
}

/**
 * Onde nascem os pinheiros-negros. É pinheiro de litoral: bosque denso atrás da praia, árvores
 * soltas no resto do vale. O sorteio depende só da posição, então o bosque é sempre o mesmo.
 * Nada nasce na areia, na água, em ladeira forte, nas trilhas nem no barranco da borda.
 */
export function scatterPines(terrain: Terrain, opts: ScatterOptions): TreeSpot[] {
  const spots: TreeSpot[] = [];
  const half = terrain.size / 2;
  const cells = Math.floor(terrain.size / CELL);
  const amount = opts.density ?? 1;
  const treeline = opts.treeline ?? 34;
  const salt = (opts.salt ?? 0) * 16;
  if (amount <= 0) return spots;
  for (let cz = 0; cz < cells; cz++) {
    for (let cx = 0; cx < cells; cx++) {
      const x = -half + (cx + 0.5 + (cellRandom(cx, cz, salt + 1) - 0.5) * 0.6) * CELL;
      const z = -half + (cz + 0.5 + (cellRandom(cx, cz, salt + 2) - 0.5) * 0.6) * CELL;
      const y = terrain.heightAt(x, z);
      const up = y - opts.seaLevel;
      if (up < 1.7 || up > treeline) continue;
      if (terrain.slopeAt(x, z) > 27) continue;
      if (opts.waterDepth(x, y - 0.6, z) > 0) continue;
      if (trailAt(x, z) > 0.25) continue;
      if (opts.clearings?.some((c) => Math.hypot(x - c.x, z - c.z) < c.radius)) continue;

      // Faixa do litoral: logo acima da praia, até uns 9 m de altura
      const coast = opts.coastal === false ? 0 : smoothstep(1.7, 3, up) * (1 - smoothstep(7, 11, up)) * smoothstep(0, 30, z);
      const density = amount * Math.max(0.75 * coast, 0.14) * (0.3 + 0.7 * groveAt(x, z));
      if (cellRandom(cx, cz, salt + 3) > density) continue;

      // Perto do mar, mais árvores baixas e varridas pelo vento (variação c)
      const pick = cellRandom(cx, cz, salt + 4) + (opts.coastal !== false && up < 4.5 ? 0.25 : 0);
      spots.push({
        x,
        y,
        z,
        yaw: cellRandom(cx, cz, salt + 5) * Math.PI * 2,
        scale: 0.85 + 0.4 * cellRandom(cx, cz, salt + 6),
        variant: pick < 0.42 ? 0 : pick < 0.78 ? 1 : 2,
      });
    }
  }
  return spots;
}

/** Um colisor por tronco (a copa não bloqueia). */
export function addTreeColliders(physics: Physics, spots: TreeSpot[]): void {
  for (const s of spots) {
    physics.world.createCollider(
      RAPIER.ColliderDesc.cylinder(TRUNK_HEIGHT / 2, TRUNK_RADIUS * s.scale).setTranslation(s.x, s.y + TRUNK_HEIGHT / 2 - 0.4, s.z),
    );
  }
}

/**
 * Desenha as árvores: uma malha instanciada por variação (três chamadas de desenho para o bosque
 * todo), com vento no vertex shader e sombra recortada pela folhagem.
 */
export class Forest {
  readonly object = new THREE.Group();

  constructor(gltf: GLTF, spots: TreeSpot[]) {
    applyRetroMaterials(gltf.scene);
    const matrix = new THREE.Matrix4();
    const position = new THREE.Vector3();
    const quaternion = new THREE.Quaternion();
    const scale = new THREE.Vector3();
    const up = new THREE.Vector3(0, 1, 0);

    PINE_VARIANTS.forEach((name, variant) => {
      const source = gltf.scene.getObjectByName(name) as THREE.Mesh | undefined;
      if (!source?.isMesh) throw new Error(`Variação "${name}" não encontrada em ${PINE_MODEL_URL}`);
      const mine = spots.filter((s) => s.variant === variant);
      const material = applyWind(lightBothSides((source.material as THREE.MeshLambertMaterial).clone()));
      const mesh = new THREE.InstancedMesh(source.geometry, material, mine.length);
      mine.forEach((s, i) => {
        position.set(s.x, s.y - 0.1, s.z);
        quaternion.setFromAxisAngle(up, s.yaw);
        scale.setScalar(s.scale);
        mesh.setMatrixAt(i, matrix.compose(position, quaternion, scale));
      });
      mesh.instanceMatrix.needsUpdate = true;
      mesh.name = `forest-${name}`;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      // A caixa de recorte de malhas instanciadas não acompanha o vento; o bosque é sempre desenhado
      mesh.frustumCulled = false;
      // Sombra com o mesmo recorte e o mesmo vento da folhagem
      mesh.customDepthMaterial = applyWind(
        new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: material.map, alphaTest: material.alphaTest }),
      );
      this.object.add(mesh);
    });
  }
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

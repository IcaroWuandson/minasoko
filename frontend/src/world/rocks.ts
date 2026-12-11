import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { Perlin } from '../core/noise';
import { RAPIER, type Physics } from '../core/physics';
import { cellRandom } from '../core/random';
import boulderData from '../data/rock-boulder.json';
import fieldData from '../data/rock-field.json';
import pebblesData from '../data/rock-pebbles.json';
import shoreData from '../data/rock-shore.json';
import { applyRetroMaterials } from '../render/retro-material';
import { trailAt } from './ground-cover';
import { boundInstances, groupByBlock, hideBeyond } from './instance-blocks';
import type { Terrain } from './terrain';

/** O que o kit do Blender grava de cada variação (tools/blender/lib/rock.py). */
interface RockShape {
  height: number;
  radius: number;
  /** Pontos (x, y, z, ...) de cada bloco da pedra: cada um vira um sólido convexo. */
  hulls: number[][];
}

/**
 * Tipos de pedra. Cada um é um .glb com três variações (`<tipo>_a`, `_b`, `_c`), gerado por
 * tools/blender/build-rock-<tipo>.py. `budget` e `height` são o que os testes cobram do modelo
 * (triângulos por variação e altura em metros, na escala 1); `shapes` é a colisão, que vem do
 * .json gravado junto com o modelo (vazia nas pedrinhas, que a Nagi pisa por cima).
 */
export const ROCK_KINDS = {
  /** Rochedos das colinas e da mata: mais altos que a Nagi. */
  boulder: { budget: 200, height: [1.7, 3.2], shapes: boulderData as Record<string, RockShape> },
  /** Pedras da margem: escuras e molhadas, na costa e na beira do lago. */
  shore: { budget: 120, height: [0.4, 1.4], shapes: shoreData as Record<string, RockShape> },
  /** Pedras de campo: do joelho à cintura. */
  field: { budget: 120, height: [0.45, 1.2], shapes: fieldData as Record<string, RockShape> },
  /** Pedrinhas: mais baixas que um degrau, sem colisão. */
  pebbles: { budget: 60, height: [0.08, 0.4], shapes: pebblesData as Record<string, RockShape> },
} as const satisfies Record<string, { budget: number; height: readonly [number, number]; shapes: Record<string, RockShape> }>;

export type RockKindId = keyof typeof ROCK_KINDS;
export const ROCK_KIND_IDS = Object.keys(ROCK_KINDS) as RockKindId[];
export const ROCK_VARIANTS = ['a', 'b', 'c'] as const;

export function rockModelUrl(kind: RockKindId): string {
  return `/assets/models/rock-${kind}.glb`;
}

export function rockShape(spot: Pick<RockSpot, 'kind' | 'variant'>): RockShape {
  return ROCK_KINDS[spot.kind].shapes[ROCK_VARIANTS[spot.variant]];
}

/** Os .glb dos tipos que carregaram (um tipo sem modelo só deixa de ser desenhado). */
export type RockModels = Partial<Record<RockKindId, GLTF>>;

export interface RockSpot {
  kind: RockKindId;
  x: number;
  /** Altura da origem da pedra: o chão, menos o que ela afunda na ladeira. */
  y: number;
  z: number;
  yaw: number;
  scale: number;
  /** Índice em ROCK_VARIANTS. */
  variant: number;
}

export interface RockScatterOptions {
  seaLevel: number;
  /** Quanto de água tem acima do ponto (m). */
  waterDepth: (x: number, y: number, z: number) => number;
  /** Clareiras: nenhuma pedra que bloqueia nasce a menos de `radius` destes pontos. */
  clearings?: { x: number; z: number; radius: number }[];
  /** Troncos das árvores: as pedras nascem afastadas deles. */
  trees?: readonly { x: number; z: number }[];
  /** Multiplica a quantidade de pedras (1 = a de Minasoko; 0 = nenhuma). */
  density?: number;
  /** Muda o sorteio de um mapa para outro. */
  salt?: number;
  /** Caminhos do mapa (0 a 1): pedra que bloqueia não nasce neles. Sem isto, as trilhas de ruído. */
  trailAt?: (x: number, z: number) => number;
}

/** Onde o chão é pedregoso: as pedras nascem em manchas, não espalhadas por igual. */
const stones = new Perlin(909);

export function stonyAt(x: number, z: number): number {
  return smoothstep(0.0, 0.4, stones.fbm2(x * 0.021 + 13, z * 0.021 + 13, 3));
}

/** O que o sorteio sabe de um lugar. */
interface Place {
  /** Altura acima do nível de referência (m). */
  up: number;
  /** Ladeira (graus). */
  slope: number;
  stony: number;
  /** Tem água a poucos passos (ou em cima)? */
  shore: boolean;
}

interface Habitat {
  /** Lado da célula do sorteio (m): no máximo uma pedra por célula. */
  cell: number;
  /** Espaço que a pedra pede em volta (m). */
  room: number;
  /** Ladeira máxima (graus). */
  slope: number;
  scale: [number, number];
  /** Água que a pedra aguenta por cima da base (m). */
  wade: number;
  solid: boolean;
  /** Chance de nascer uma pedra na célula, de 0 a 1. */
  density: (p: Place) => number;
}

/** Onde cada tipo nasce. A ordem é a de colocação: os primeiros escolhem lugar. */
const HABITATS: Record<RockKindId, Habitat> = {
  // Rochedos: nas colinas e nas encostas, raros no vale
  boulder: {
    cell: 10,
    room: 3.3,
    slope: 33,
    scale: [0.8, 1.2],
    wade: 0,
    solid: true,
    density: (p) => (p.up < 3 || p.shore ? 0 : (0.16 + 0.5 * smoothstep(9, 17, p.up) + 0.3 * smoothstep(13, 25, p.slope)) * (0.3 + 1.2 * p.stony)),
  },
  // Pedras da margem: na faixa de areia e água rasa do mar e na beira do lago
  shore: {
    cell: 5,
    room: 1.5,
    slope: 30,
    scale: [0.75, 1.3],
    wade: 0.55,
    solid: true,
    density: (p) => (p.shore ? 0.3 + 0.6 * p.stony : 0),
  },
  // Pedras de campo: por toda parte, mais nas manchas pedregosas e nas ladeiras
  field: {
    cell: 6,
    room: 1.3,
    slope: 37,
    scale: [0.75, 1.25],
    wade: 0,
    solid: true,
    density: (p) => (p.up < 2.2 || p.shore ? 0 : 0.1 + 0.42 * p.stony + 0.25 * smoothstep(15, 30, p.slope)),
  },
  // Pedrinhas: miudeza do chão, inclusive na praia
  pebbles: {
    cell: 3.6,
    room: 0.6,
    slope: 40,
    scale: [0.7, 1.4],
    wade: 0.1,
    solid: false,
    density: (p) => (p.up < 0.3 ? 0 : 0.08 + 0.4 * p.stony + (p.shore ? 0.2 : 0)),
  },
};

const SALT: Record<RockKindId, number> = { boulder: 0, shore: 10, field: 20, pebbles: 30 };

/**
 * Onde ficam as pedras. O sorteio depende só da posição, então são sempre as mesmas. As que
 * bloqueiam não nascem nos caminhos, nas clareiras nem coladas numa árvore ou noutra pedra.
 */
export function scatterRocks(terrain: Terrain, opts: RockScatterOptions): RockSpot[] {
  const spots: RockSpot[] = [];
  const amount = opts.density ?? 1;
  if (amount <= 0) return spots;
  const half = terrain.size / 2;
  const trail = opts.trailAt ?? trailAt;
  const trees = opts.trees ?? [];
  const wet = (x: number, z: number): boolean => opts.waterDepth(x, terrain.heightAt(x, z), z) > 0;

  for (const kind of ROCK_KIND_IDS) {
    const habitat = HABITATS[kind];
    const salt = (opts.salt ?? 0) * 16 + SALT[kind] + 700;
    const cells = Math.floor(terrain.size / habitat.cell);
    for (let cz = 0; cz < cells; cz++) {
      for (let cx = 0; cx < cells; cx++) {
        const x = -half + (cx + 0.5 + (cellRandom(cx, cz, salt + 1) - 0.5) * 0.7) * habitat.cell;
        const z = -half + (cz + 0.5 + (cellRandom(cx, cz, salt + 2) - 0.5) * 0.7) * habitat.cell;
        // Longe da borda do mapa: lá fica o paredão
        if (Math.abs(x) > half - 14 || Math.abs(z) > half - 14) continue;
        const ground = terrain.heightAt(x, z);
        const slope = terrain.slopeAt(x, z);
        if (slope > habitat.slope) continue;
        if (opts.waterDepth(x, ground, z) > habitat.wade) continue;
        const place: Place = {
          up: ground - opts.seaLevel,
          slope,
          stony: stonyAt(x, z),
          shore: wet(x, z) || wet(x + 3, z) || wet(x - 3, z) || wet(x, z + 3) || wet(x, z - 3),
        };
        if (cellRandom(cx, cz, salt + 3) > amount * habitat.density(place)) continue;

        const variant = Math.min(2, Math.floor(cellRandom(cx, cz, salt + 4) * 3));
        const scale = habitat.scale[0] + (habitat.scale[1] - habitat.scale[0]) * cellRandom(cx, cz, salt + 6);
        const shape = ROCK_KINDS[kind].shapes[ROCK_VARIANTS[variant]];
        const reach = shape.radius * scale;
        if (habitat.solid) {
          // Nem o miolo nem a borda da pedra em cima de um caminho
          const on = (dx: number, dz: number): boolean => trail(x + dx, z + dz) > 0.2;
          if (on(0, 0) || on(reach, 0) || on(-reach, 0) || on(0, reach) || on(0, -reach)) continue;
          if (opts.clearings?.some((c) => Math.hypot(x - c.x, z - c.z) < c.radius + reach)) continue;
          if (trees.some((t) => Math.hypot(t.x - x, t.z - z) < reach + 1.5)) continue;
        } else if (trail(x, z) > 0.5) continue;
        if (spots.some((o) => Math.hypot(o.x - x, o.z - z) < habitat.room * scale + HABITATS[o.kind].room * o.scale)) continue;

        // Na ladeira a pedra afunda um pouco, para o lado de baixo não ficar no ar
        const sink = Math.min(shape.height * scale * 0.3, reach * Math.tan((slope * Math.PI) / 180) * 0.55);
        spots.push({ kind, x, y: ground - sink, z, yaw: cellRandom(cx, cz, salt + 5) * Math.PI * 2, scale, variant });
      }
    }
  }
  return spots;
}

/** Um sólido convexo por bloco de cada pedra que bloqueia. */
export function addRockColliders(physics: Physics, spots: RockSpot[]): void {
  for (const s of spots) {
    const c = Math.cos(s.yaw) * s.scale;
    const si = Math.sin(s.yaw) * s.scale;
    for (const hull of rockShape(s).hulls) {
      const points = new Float32Array(hull.length);
      for (let i = 0; i < hull.length; i += 3) {
        // O mesmo giro em torno de y que o desenho usa
        points[i] = s.x + hull[i] * c + hull[i + 2] * si;
        points[i + 1] = s.y + hull[i + 1] * s.scale;
        points[i + 2] = s.z - hull[i] * si + hull[i + 2] * c;
      }
      const desc = RAPIER.ColliderDesc.convexHull(points);
      if (desc) physics.world.createCollider(desc);
    }
  }
}

/** Carrega os modelos das pedras. Um que ainda não foi gerado não derruba o mundo: só fica faltando. */
export async function loadRockModels(load: (url: string) => Promise<GLTF>): Promise<RockModels> {
  const models: RockModels = {};
  await Promise.all(
    ROCK_KIND_IDS.map(async (kind) => {
      try {
        models[kind] = await load(rockModelUrl(kind));
      } catch (err) {
        console.warn(`Pedra "${kind}" não carregou`, err);
      }
    }),
  );
  return models;
}

/** Desenha as pedras: malhas instanciadas por variação de cada tipo, em blocos do mapa. */
export class Rocks {
  readonly object = new THREE.Group();
  private readonly meshes: THREE.InstancedMesh[] = [];

  constructor(models: RockModels, spots: RockSpot[]) {
    const matrix = new THREE.Matrix4();
    const position = new THREE.Vector3();
    const quaternion = new THREE.Quaternion();
    const scale = new THREE.Vector3();
    const up = new THREE.Vector3(0, 1, 0);
    const tone = new THREE.Color();

    for (const kind of ROCK_KIND_IDS) {
      const gltf = models[kind];
      if (!gltf) continue;
      applyRetroMaterials(gltf.scene);
      ROCK_VARIANTS.forEach((letter, variant) => {
        const name = `${kind}_${letter}`;
        const source = gltf.scene.getObjectByName(name) as THREE.Mesh | undefined;
        if (!source?.isMesh) throw new Error(`Variação "${name}" não encontrada em ${rockModelUrl(kind)}`);
        const mine = spots.filter((s) => s.kind === kind && s.variant === variant);
        if (mine.length === 0) return;
        groupByBlock(mine).forEach((block, n) => {
          const mesh = new THREE.InstancedMesh(source.geometry, source.material, block.length);
          block.forEach((s, i) => {
            position.set(s.x, s.y, s.z);
            quaternion.setFromAxisAngle(up, s.yaw);
            scale.setScalar(s.scale);
            mesh.setMatrixAt(i, matrix.compose(position, quaternion, scale));
            // Umas mais claras, outras mais escuras
            mesh.setColorAt(i, tone.setScalar(0.86 + 0.26 * cellRandom(Math.round(s.x * 10), Math.round(s.z * 10), 77)));
          });
          boundInstances(mesh);
          mesh.name = `rocks-${name}-${n}`;
          mesh.castShadow = kind !== 'pebbles';
          mesh.receiveShadow = true;
          this.meshes.push(mesh);
          this.object.add(mesh);
        });
      });
    }
  }

  /** Todo frame: esconde os blocos que a névoa já cobriu. `far`: onde a névoa fecha. */
  update(eye: THREE.Vector3, far: number): void {
    hideBeyond(this.meshes, eye, far);
  }
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

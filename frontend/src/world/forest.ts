import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RAPIER, type Physics } from '../core/physics';
import { cellRandom } from '../core/random';
import { applyRetroMaterials, lightBothSides } from '../render/retro-material';
import { applyWind } from '../render/wind';
import { cover, groveAt, trailAt } from './ground-cover';
import { boundInstances, groupByBlock, hideBeyond } from './instance-blocks';
import type { Terrain } from './terrain';
import { HILL, lakeDistance } from './terrain-shape';
import { SITES, distanceToSite, type Site } from './village-layout';

/**
 * Espécies de árvore. Cada uma é um .glb com três variações (`<espécie>_a`, `_b`, `_c`), gerado por
 * tools/blender/build-tree-<espécie>.py. `budget` e `height` são o que os testes cobram do modelo
 * (triângulos por variação e altura em metros, na escala 1); `trunk` é o colisor (um cilindro na
 * origem da árvore: a copa não bloqueia); `flex` é quanto ela verga com o vento (1 = pinheiro).
 */
export const TREE_SPECIES = {
  /** Pinheiro-negro: torto, de litoral. */
  pine: { budget: 600, height: [4.5, 10], trunk: { radius: 0.26, height: 4 }, flex: 1 },
  /** Cedro japonês (sugi): alto e reto, das encostas e do entorno do santuário. */
  cedar: { budget: 600, height: [8, 16], trunk: { radius: 0.34, height: 6 }, flex: 0.45 },
  /** Bordo (momiji): baixo, copa larga e vermelha, perto das casas e do santuário. */
  maple: { budget: 600, height: [4, 7.5], trunk: { radius: 0.2, height: 1.7 }, flex: 1 },
  /** Bambu: touceira de colmos, em moitas fechadas na parte baixa do vale. */
  bamboo: { budget: 450, height: [5, 11], trunk: { radius: 0.45, height: 5 }, flex: 1.6 },
} as const satisfies Record<string, { budget: number; height: readonly [number, number]; trunk: { radius: number; height: number }; flex: number }>;

export type TreeSpeciesId = keyof typeof TREE_SPECIES;
export const TREE_SPECIES_IDS = Object.keys(TREE_SPECIES) as TreeSpeciesId[];
export const TREE_VARIANTS = ['a', 'b', 'c'] as const;

export function treeModelUrl(species: TreeSpeciesId): string {
  return `/assets/models/tree-${species}.glb`;
}

/** Os .glb das espécies que carregaram (uma espécie sem modelo só deixa de ser desenhada). */
export type TreeModels = Partial<Record<TreeSpeciesId, GLTF>>;

export interface TreeSpot {
  species: TreeSpeciesId;
  x: number;
  y: number;
  z: number;
  yaw: number;
  scale: number;
  /** Índice em TREE_VARIANTS. */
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
  /** Bosque denso de pinheiros logo atrás da praia (padrão: sim). Mapas sem mar não têm. */
  coastal?: boolean;
  /** Altura acima do nível de referência até onde nasce árvore (m). */
  treeline?: number;
  /** Muda o sorteio: dois mapas com o mesmo relevo não teriam as árvores nos mesmos lugares. */
  salt?: number;
  /** Caminhos do mapa (0 a 1): não nasce árvore neles. Sem isto, as trilhas de ruído. */
  trailAt?: (x: number, z: number) => number;
  /** Espécies que nascem no mapa (padrão: só o pinheiro). */
  species?: readonly TreeSpeciesId[];
  /** A geografia que os habitats consultam. Sem ela, não há casas, lago, morro sagrado nem bambuzal. */
  local?: LocalGeography;
}

/** O que os habitats sabem do mapa além do relevo. */
export interface LocalGeography {
  /** Terrenos das construções: o bordo nasce perto deles. */
  sites: readonly Site[];
  /** Margem do lago, em raios (1 = beira d'água). */
  lake: (x: number, z: number) => number;
  /** Morro sagrado: os cedros velhos o cercam. */
  hill: { x: number; z: number; radius: number };
  /** Quanto o ponto está dentro de um bambuzal (0 = fora). */
  bamboo: (x: number, z: number) => number;
}

/**
 * Bambuzais: moitas fechadas em lugares escolhidos do vale (a borda ondula com ruído). Os dois do
 * norte se encostam e formam a mata de bambu a oeste do cruzamento das trilhas.
 */
export const BAMBOO_GROVES = [
  { name: 'bambuzal do norte', x: -44, z: -73, radius: 17 },
  { name: 'bambuzal do lago', x: -37, z: -54, radius: 16 },
  { name: 'bambuzal da estrada', x: -2, z: 4, radius: 12 },
] as const;

/** Quanto um ponto está dentro de um bambuzal: 1 no miolo, 0 na borda e fora. */
export function bambooAt(x: number, z: number): number {
  let inside = 0;
  for (const g of BAMBOO_GROVES) {
    const edge = g.radius * (0.9 + 0.36 * cover.fbm2(x * 0.06 + 31, z * 0.06 + 31, 2));
    inside = Math.max(inside, 1 - Math.hypot(x - g.x, z - g.z) / edge);
  }
  return Math.max(0, inside);
}

/** A mata de Minasoko: as quatro espécies, com as casas, o lago, o morro do santuário e os bambuzais. */
export const MINASOKO_TREES: Pick<ScatterOptions, 'species' | 'local'> = {
  species: ['pine', 'cedar', 'maple', 'bamboo'],
  local: { sites: SITES, lake: lakeDistance, hill: HILL, bamboo: bambooAt },
};

/** O que o sorteio sabe de um lugar. */
interface Place {
  x: number;
  z: number;
  /** Altura acima do mar (m). */
  up: number;
  /** Bosques (ground-cover): 0 = ralo, 1 = fechado. */
  grove: number;
  /** Distância até o terreno nivelado mais próximo (m). */
  site: number;
  bamboo: number;
  /** Margem do lago, em raios: 1 = beira d'água. */
  lake: number;
  /** Distância ao alto do morro do santuário, em raios do morro. */
  hill: number;
  /** O mapa tem cedros? */
  cedar: boolean;
  /** Tem bosque de litoral neste mapa? */
  coastal: boolean;
  /** Altura até onde nasce árvore (m acima do nível de referência). */
  treeline: number;
}

interface Habitat {
  /** Lado da célula do sorteio (m): no máximo uma árvore por célula. */
  cell: number;
  /** Espaço que a árvore pede em volta (m): duas árvores ficam a pelo menos a soma dos espaços. */
  room: number;
  /** Ladeira máxima (graus). */
  slope: number;
  scale: [number, number];
  /** Chance de nascer uma árvore na célula, de 0 a 1. */
  density: (p: Place) => number;
  /** Variação (0, 1 ou 2) a partir de um sorteio `r` em [0, 1). */
  variant: (r: number, p: Place) => number;
}

const pickEven = (r: number): number => (r < 0.4 ? 0 : r < 0.75 ? 1 : 2);

/**
 * Onde cada espécie gosta de nascer. A ordem é a de plantio: as primeiras escolhem lugar, as
 * seguintes ocupam o que sobrou.
 */
const HABITATS: Record<TreeSpeciesId, Habitat> = {
  // Bordo: enfeite, quase sempre sozinho. Junto das casas e do santuário, e na beira do lago
  maple: {
    cell: 6,
    room: 2.8,
    slope: 26,
    scale: [0.85, 1.15],
    density: (p) => {
      if (p.up < 2.8 || p.up > 16 || p.bamboo > 0) return 0;
      const yard = smoothstep(13, 6, p.site);
      const shore = smoothstep(1.2, 1.3, p.lake) * smoothstep(1.62, 1.42, p.lake);
      return Math.max(0.5 * yard, 0.25 * shore, 0.008);
    },
    variant: pickEven,
  },
  // Bambu: só dentro dos bambuzais, fechado. Na borda, mais touceiras jovens (variação c)
  bamboo: {
    cell: 2.4,
    room: 0.9,
    slope: 22,
    scale: [0.85, 1.2],
    density: (p) => (p.up < 2.5 ? 0 : smoothstep(0, 0.16, p.bamboo) * 0.88),
    variant: (r, p) => pickEven(r + (p.bamboo < 0.2 ? 0.3 : 0)),
  },
  // Cedro: a mata das colinas e o bosque do morro do santuário
  cedar: {
    cell: 5,
    room: 1.7,
    slope: 36,
    scale: [0.85, 1.2],
    density: (p) => {
      if (p.up < 5 || p.up > p.treeline || p.bamboo > 0) return 0;
      const hills = smoothstep(11, 15, p.up) * (0.2 + 0.6 * p.grove);
      const sacred = 0.6 * smoothstep(0.95, 0.75, p.hill);
      return Math.max(hills, sacred);
    },
    // Os mais velhos (a) no morro do santuário
    variant: (r, p) => pickEven(r + (p.hill < 0.95 ? -0.15 : 0.08)),
  },
  // Pinheiro-negro: de litoral. Bosque atrás da praia, árvores soltas no vale, raro nas colinas
  pine: {
    cell: 5,
    room: 1.7,
    slope: 27,
    scale: [0.85, 1.25],
    density: (p) => {
      if (p.up < 1.7 || p.up > p.treeline || p.bamboo > 0) return 0;
      // Faixa do litoral: logo acima da praia, até uns 9 m de altura
      const coast = p.coastal ? smoothstep(1.7, 3, p.up) * (1 - smoothstep(7, 11, p.up)) * smoothstep(0, 30, p.z) : 0;
      // Onde há cedro, as colinas e o morro sagrado são dele
      const loose = 0.14 - (p.cedar ? 0.1 * Math.max(smoothstep(11, 15, p.up), smoothstep(1.0, 0.8, p.hill)) : 0);
      return Math.max(0.75 * coast, loose) * (0.3 + 0.7 * p.grove);
    },
    // Perto do mar, mais árvores baixas e varridas pelo vento (variação c)
    variant: (r, p) => {
      const pick = r + (p.coastal && p.up < 4.5 ? 0.25 : 0);
      return pick < 0.42 ? 0 : pick < 0.78 ? 1 : 2;
    },
  },
};

/** Sal do sorteio de cada espécie (o do pinheiro é 0 desde antes de haver outras). */
const SALT: Record<TreeSpeciesId, number> = { pine: 0, cedar: 10, maple: 20, bamboo: 30 };

/**
 * Onde nascem as árvores. O sorteio depende só da posição, então a mata é sempre a mesma.
 * Nada nasce na areia, na água, em ladeira forte demais para a espécie, nas trilhas, nas
 * clareiras nem colado em outra árvore.
 */
export function scatterTrees(terrain: Terrain, opts: ScatterOptions): TreeSpot[] {
  const spots: TreeSpot[] = [];
  const half = terrain.size / 2;
  const amount = opts.density ?? 1;
  if (amount <= 0) return spots;
  const wanted = opts.species ?? ['pine'];
  const trail = opts.trailAt ?? trailAt;
  const local = opts.local;
  for (const species of (Object.keys(HABITATS) as TreeSpeciesId[]).filter((s) => wanted.includes(s))) {
    const habitat = HABITATS[species];
    const salt = (opts.salt ?? 0) * 16 + SALT[species];
    const cells = Math.floor(terrain.size / habitat.cell);
    for (let cz = 0; cz < cells; cz++) {
      for (let cx = 0; cx < cells; cx++) {
        const x = -half + (cx + 0.5 + (cellRandom(cx, cz, salt + 1) - 0.5) * 0.6) * habitat.cell;
        const z = -half + (cz + 0.5 + (cellRandom(cx, cz, salt + 2) - 0.5) * 0.6) * habitat.cell;
        const y = terrain.heightAt(x, z);
        if (terrain.slopeAt(x, z) > habitat.slope) continue;
        if (opts.waterDepth(x, y - 0.6, z) > 0) continue;
        if (trail(x, z) > 0.25) continue;
        if (opts.clearings?.some((c) => Math.hypot(x - c.x, z - c.z) < c.radius)) continue;

        const place: Place = {
          x,
          z,
          up: y - opts.seaLevel,
          grove: groveAt(x, z),
          site: local ? Math.min(...local.sites.map((s) => distanceToSite(s, x, z))) : Infinity,
          bamboo: local ? local.bamboo(x, z) : 0,
          lake: local ? local.lake(x, z) : Infinity,
          hill: local ? Math.hypot(x - local.hill.x, z - local.hill.z) / local.hill.radius : Infinity,
          cedar: wanted.includes('cedar'),
          coastal: opts.coastal !== false,
          treeline: opts.treeline ?? 34,
        };
        if (cellRandom(cx, cz, salt + 3) > amount * habitat.density(place)) continue;
        if (spots.some((o) => Math.hypot(o.x - x, o.z - z) < habitat.room + HABITATS[o.species].room)) continue;

        const [small, large] = habitat.scale;
        spots.push({
          species,
          x,
          y,
          z,
          yaw: cellRandom(cx, cz, salt + 5) * Math.PI * 2,
          scale: small + (large - small) * cellRandom(cx, cz, salt + 6),
          variant: habitat.variant(cellRandom(cx, cz, salt + 4), place),
        });
      }
    }
  }
  return spots;
}

/** Um colisor por tronco (a copa não bloqueia). */
export function addTreeColliders(physics: Physics, spots: TreeSpot[]): void {
  for (const s of spots) {
    const { radius, height } = TREE_SPECIES[s.species].trunk;
    physics.world.createCollider(
      RAPIER.ColliderDesc.cylinder(height / 2, radius * s.scale).setTranslation(s.x, s.y + height / 2 - 0.4, s.z),
    );
  }
}

/** Carrega os modelos das espécies. Uma que ainda não foi gerada não derruba o mundo: só fica faltando. */
export async function loadTreeModels(load: (url: string) => Promise<GLTF>): Promise<TreeModels> {
  const models: TreeModels = {};
  await Promise.all(
    TREE_SPECIES_IDS.map(async (species) => {
      try {
        models[species] = await load(treeModelUrl(species));
      } catch (err) {
        console.warn(`Árvore "${species}" não carregou`, err);
      }
    }),
  );
  return models;
}

/**
 * Desenha as árvores: malhas instanciadas por variação de cada espécie, em blocos do mapa, com
 * vento no vertex shader e sombra recortada pela folhagem. Só os blocos na frente da câmera (e,
 * na sombra, os que tocam a caixa do sol) são desenhados.
 */
export class Forest {
  readonly object = new THREE.Group();
  private readonly meshes: THREE.InstancedMesh[] = [];

  constructor(models: TreeModels, spots: TreeSpot[]) {
    const matrix = new THREE.Matrix4();
    const position = new THREE.Vector3();
    const quaternion = new THREE.Quaternion();
    const scale = new THREE.Vector3();
    const up = new THREE.Vector3(0, 1, 0);

    for (const species of TREE_SPECIES_IDS) {
      const gltf = models[species];
      if (!gltf) continue;
      applyRetroMaterials(gltf.scene);
      const flex = TREE_SPECIES[species].flex;
      TREE_VARIANTS.forEach((letter, variant) => {
        const name = `${species}_${letter}`;
        const source = gltf.scene.getObjectByName(name) as THREE.Mesh | undefined;
        if (!source?.isMesh) throw new Error(`Variação "${name}" não encontrada em ${treeModelUrl(species)}`);
        const mine = spots.filter((s) => s.species === species && s.variant === variant);
        const material = applyWind(lightBothSides((source.material as THREE.MeshLambertMaterial).clone()), flex);
        // Sombra com o mesmo recorte e o mesmo vento da folhagem
        const depth = applyWind(
          new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: material.map, alphaTest: material.alphaTest }),
          flex,
        );
        groupByBlock(mine).forEach((block, n) => {
          const mesh = new THREE.InstancedMesh(source.geometry, material, block.length);
          block.forEach((s, i) => {
            position.set(s.x, s.y - 0.1, s.z);
            quaternion.setFromAxisAngle(up, s.yaw);
            scale.setScalar(s.scale);
            mesh.setMatrixAt(i, matrix.compose(position, quaternion, scale));
          });
          // O contorno não acompanha o vento: a folga cobre o balanço da copa
          boundInstances(mesh, WIND_MARGIN);
          mesh.name = `forest-${name}-${n}`;
          mesh.castShadow = true;
          mesh.receiveShadow = true;
          mesh.customDepthMaterial = depth;
          this.meshes.push(mesh);
          this.object.add(mesh);
        });
      });
    }
  }

  /** Quantas árvores estão sendo desenhadas (as dos blocos visíveis). */
  get count(): number {
    return this.meshes.reduce((n, mesh) => n + mesh.count, 0);
  }

  /** Liga ou desliga a sombra das árvores (nível de qualidade). */
  setShadows(on: boolean): void {
    for (const mesh of this.meshes) mesh.castShadow = on;
  }

  /** Todo frame: esconde os blocos que a névoa já cobriu. `far`: onde a névoa fecha. */
  update(eye: THREE.Vector3, far: number): void {
    hideBeyond(this.meshes, eye, far);
  }
}

/** Quanto (m) o vento chega a deslocar a ponta de uma árvore, com folga. */
const WIND_MARGIN = 3;

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

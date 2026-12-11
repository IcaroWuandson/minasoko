import * as THREE from 'three';
import { cover as tint, trailAt } from './ground-cover';
import { yardAt } from './village-layout';
import type { Terrain } from './terrain';

export interface TerrainTextures {
  grass: THREE.Texture;
  dirt: THREE.Texture;
  rock: THREE.Texture;
  sand: THREE.Texture;
}

/** Margem de um lago: perto da água o chão vira lama. */
export interface LakeShore {
  mask: Uint8Array;
  level: number;
}

/** O que muda no chão de um mapa para outro. Sem nada, é o chão verde de Minasoko. */
export interface GroundLook {
  /** Cor que multiplica o chão todo (poeira, cinza). */
  tint?: THREE.ColorRepresentation;
  /** A grama vira esta textura, menos em manchas: `grassKeep` (0 a 1) é quanto sobra dela. */
  grassTo?: 'dirt' | 'rock' | 'sand';
  grassKeep?: number;
}

/** Quantos metros cada textura cobre antes de repetir. */
const TILE = { grass: 5, dirt: 4, rock: 7, sand: 5 };

/** Carrega as quatro texturas geradas por tools/blender/build-terrain-textures.py. */
export async function loadTerrainTextures(): Promise<TerrainTextures> {
  const loader = new THREE.TextureLoader();
  const load = async (name: string): Promise<THREE.Texture> => {
    const t = await loader.loadAsync(`/assets/textures/terrain-${name}.png`);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4; // sem isto o chão vira um borrão quando visto rasante
    return t;
  };
  const [grass, dirt, rock, sand] = await Promise.all(['grass', 'dirt', 'rock', 'sand'].map(load));
  return { grass, dirt, rock, sand };
}

/**
 * Malha do terreno. Cada vértice recebe um peso para cada textura (grama, terra, rocha, areia),
 * decidido por altura e inclinação, e uma cor que varia com Perlin noise para a repetição da
 * textura não aparecer. A luz é a mesma dos outros modelos (difusa, sem brilho).
 */
export function createTerrainMesh(
  terrain: Terrain,
  textures: TerrainTextures,
  opts: {
    seaLevel: number;
    lakes?: LakeShore[];
    /** Chão batido em volta das construções (0 a 1). Sem isto, o da vila de Minasoko. */
    yardAt?: (x: number, z: number) => number;
    /** Caminhos de terra (0 a 1). Sem isto, as trilhas de ruído. */
    trailAt?: (x: number, z: number) => number;
    look?: GroundLook;
  },
): THREE.Mesh {
  const yardOf = opts.yardAt ?? yardAt;
  const trailOf = opts.trailAt ?? trailAt;
  const look = opts.look ?? {};
  const tone = new THREE.Color(look.tint ?? '#ffffff');
  const swap = look.grassTo ? { dirt: 1, rock: 2, sand: 3 }[look.grassTo] : 0;
  const weights = [0, 0, 0, 0];
  const { side, cells } = terrain;
  const count = side * side;
  const positions = new Float32Array(count * 3);
  const normals = new Float32Array(count * 3);
  const splat = new Float32Array(count * 4);
  const colors = new Float32Array(count * 3);
  const lakes = (opts.lakes ?? []).map((l) => ({ level: l.level, near: dilate(terrain, l.mask, 3) }));

  for (let iz = 0; iz < side; iz++) {
    for (let ix = 0; ix < side; ix++) {
      const i = terrain.index(ix, iz);
      const x = terrain.coord(ix);
      const z = terrain.coord(iz);
      const h = terrain.heights[i];
      positions.set([x, h, z], i * 3);
      const n = terrain.vertexNormal(ix, iz);
      normals.set(n, i * 3);
      const slope = (Math.acos(n[1]) * 180) / Math.PI;

      // Pesos: rocha no íngreme, areia na praia e no fundo do mar, terra em manchas e ladeiras
      const patch = tint.fbm2(x * 0.045, z * 0.045, 3);
      let rock = smoothstep(33, 43, slope + patch * 6);
      // Nas encostas menos empinadas, manchas de mato tomam conta da rocha
      const moss = tint.fbm2(x * 0.03 + 50, z * 0.03 + 50, 3);
      rock *= 1 - 0.7 * smoothstep(-0.05, 0.3, moss) * (1 - smoothstep(40, 54, slope));
      let sand = 1 - smoothstep(opts.seaLevel + 0.9, opts.seaLevel + 2.2, h + patch * 0.8);
      // Terra: ladeiras, poucas manchas e trilhas finas (onde um ruído largo cruza o zero)
      const trail = trailOf(x, z);
      // ...e o chão batido em volta das construções
      const yard = yardOf(x, z) * (0.75 + 0.25 * patch);
      // Com caminhos desenhados, as manchas soltas quase somem: terra batida é sinal de caminho
      const drawn = opts.trailAt !== undefined;
      let dirt = Math.max(smoothstep(21, 31, slope), smoothstep(0.34, 0.5, patch) * (drawn ? 0.25 : 0.7), trail * (drawn ? 1 : 0.9), yard);
      let shade = 1;
      for (const lake of lakes) {
        if (lake.near[i] === 0) continue;
        const mud = 1 - smoothstep(lake.level + 0.15, lake.level + 0.9, h);
        dirt = Math.max(dirt, mud);
        sand *= 1 - mud;
        rock *= 1 - mud * 0.7;
        shade = Math.min(shade, 1 - 0.3 * mud); // lama molhada é mais escura
      }
      sand *= 1 - rock;
      dirt *= (1 - rock) * (1 - sand);
      const grass = Math.max(0, 1 - rock - sand - dirt);
      weights[0] = grass;
      weights[1] = dirt;
      weights[2] = rock;
      weights[3] = sand;
      if (swap) {
        // Mapas secos: a grama só sobra em manchas (as mesmas do mato que cobre a rocha)
        const kept = (look.grassKeep ?? 0) * smoothstep(-0.1, 0.25, moss);
        const gone = grass * (1 - kept);
        weights[0] -= gone;
        weights[swap] += gone;
      }
      splat.set(weights, i * 4);

      // Cor: manchas largas mais claras e amareladas, outras mais escuras e frias
      // Na rocha, faixas horizontais (camadas) que ondulam um pouco
      const strata = 0.1 * rock * tint.noise2(h * 0.22 + tint.noise2(x * 0.03, z * 0.03) * 2, 5.5);
      const m = (0.9 + 0.2 * tint.fbm2(x * 0.02 + 30, z * 0.02, 3) + strata) * shade;
      const warm = 0.05 * tint.noise2(x * 0.012, z * 0.012 + 60);
      colors.set([m * (1 + warm) * tone.r, m * tone.g, m * (1 - warm * 1.5) * tone.b], i * 3);
    }
  }

  // Dois triângulos por célula, cortados pela mesma diagonal da colisão
  const index = new Uint32Array(cells * cells * 6);
  let k = 0;
  for (let iz = 0; iz < cells; iz++) {
    for (let ix = 0; ix < cells; ix++) {
      const a = terrain.index(ix, iz);
      const b = terrain.index(ix + 1, iz);
      const c = terrain.index(ix, iz + 1);
      const d = terrain.index(ix + 1, iz + 1);
      index.set([a, c, b, b, c, d], k);
      k += 6;
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.setAttribute('splat', new THREE.BufferAttribute(splat, 4));
  geo.setIndex(new THREE.BufferAttribute(index, 1));
  geo.computeBoundingSphere();

  const mesh = new THREE.Mesh(geo, terrainMaterial(textures));
  mesh.name = 'terrain';
  mesh.receiveShadow = true;
  return mesh;
}

/** Material difuso (Lambert) com a mistura das quatro texturas no lugar do mapa de cor. */
function terrainMaterial(tex: TerrainTextures): THREE.Material {
  const mat = new THREE.MeshLambertMaterial({ vertexColors: true });
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.tGrass = { value: tex.grass };
    shader.uniforms.tDirt = { value: tex.dirt };
    shader.uniforms.tRock = { value: tex.rock };
    shader.uniforms.tSand = { value: tex.sand };
    shader.uniforms.uTile = { value: new THREE.Vector4(1 / TILE.grass, 1 / TILE.dirt, 1 / TILE.rock, 1 / TILE.sand) };
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        attribute vec4 splat;
        varying vec4 vSplat;
        varying vec3 vTerrainPos;
        varying vec3 vTerrainNormal;`,
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `#include <begin_vertex>
        vSplat = splat;
        vTerrainPos = position; // a malha fica na origem: posição local = posição no mundo
        vTerrainNormal = normal;`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        uniform sampler2D tGrass, tDirt, tRock, tSand;
        uniform vec4 uTile;
        varying vec4 vSplat;
        varying vec3 vTerrainPos;
        varying vec3 vTerrainNormal;`,
      )
      .replace(
        '#include <map_fragment>',
        /* glsl */ `
        // Cada textura é lida em duas escalas e misturada: de longe a repetição não vira xadrez
        vec2 tp = vTerrainPos.xz;
        vec2 far = tp * 0.23 + 0.37;
        vec3 grass = mix(texture2D(tGrass, tp * uTile.x).rgb, texture2D(tGrass, far * uTile.x).rgb, 0.35);
        vec3 dirt = mix(texture2D(tDirt, tp * uTile.y).rgb, texture2D(tDirt, far * uTile.y).rgb, 0.4);
        vec3 sand = mix(texture2D(tSand, tp * uTile.w).rgb, texture2D(tSand, far * uTile.w).rgb, 0.3);
        // Rocha projetada de três lados, para não esticar nos paredões
        vec3 w = pow(abs(normalize(vTerrainNormal)), vec3(4.0));
        w /= w.x + w.y + w.z;
        vec3 rp = vTerrainPos * uTile.z;
        vec3 rock = texture2D(tRock, rp.zy).rgb * w.x + texture2D(tRock, rp.xz).rgb * w.y + texture2D(tRock, rp.xy).rgb * w.z;
        rock = mix(rock, texture2D(tRock, rp.xz * 0.21 + rp.y * 0.13).rgb, 0.35);
        diffuseColor.rgb *= grass * vSplat.x + dirt * vSplat.y + rock * vSplat.z + sand * vSplat.w;`,
      );
  };
  return mat;
}

/** Aumenta a máscara em `n` vértices para todos os lados. */
function dilate(terrain: Terrain, mask: Uint8Array, n: number): Uint8Array {
  let cur = mask;
  for (let pass = 0; pass < n; pass++) {
    const next = cur.slice();
    for (let iz = 0; iz < terrain.side; iz++) {
      for (let ix = 0; ix < terrain.side; ix++) {
        if (cur[terrain.index(ix, iz)] === 0) continue;
        for (let dz = -1; dz <= 1; dz++) {
          for (let dx = -1; dx <= 1; dx++) {
            const nx = ix + dx;
            const nz = iz + dz;
            if (nx >= 0 && nz >= 0 && nx < terrain.side && nz < terrain.side) next[terrain.index(nx, nz)] = 1;
          }
        }
      }
    }
    cur = next;
  }
  return cur;
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

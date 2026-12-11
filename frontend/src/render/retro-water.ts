import * as THREE from 'three';
import { Perlin } from '../core/noise';
import type { Terrain } from '../world/terrain';
import { glslPerlin } from './glsl-perlin';

export interface RetroWaterOptions {
  /** Altura da superfície parada (m). */
  level: number;
  /** Vértices do terreno cobertos por esta água (ver Terrain.flood). */
  mask: Uint8Array;
  shallow: THREE.ColorRepresentation;
  deep: THREE.ColorRepresentation;
  /** Cor do céu refletida quando se olha rasante. */
  sky: THREE.ColorRepresentation;
  /** Força do reflexo do céu (0 a 1). */
  reflect?: number;
  /** Profundidade (m) em que a água chega à cor funda e fica opaca. */
  deepAt?: number;
  /** Ondas: altura (m), comprimento (m) e velocidade. */
  waveHeight?: number;
  waveLength?: number;
  waveSpeed?: number;
  /** Tamanho (m) das marolas desenhadas na superfície. */
  rippleSize?: number;
  /** Largura (m de profundidade) da espuma na margem, e quão branca ela é (0 a 1). */
  foam?: number;
  foamStrength?: number;
  /** Cor da espuma. Na lava, é a crosta escura da margem. */
  foamColor?: THREE.ColorRepresentation;
  /** Mar: estende a água para além do terreno até esta distância (m). */
  horizon?: number;
  seed?: number;
}

/**
 * Água retrô realista: uma superfície quase plana que sobe e desce devagar (Perlin noise), fica
 * transparente no raso e opaca no fundo, reflete o céu de longe e faz espuma onde encosta na terra.
 * A malha usa a grade do terreno, então cada vértice sabe a profundidade ali.
 *
 * `heightAt` devolve a mesma onda que o shader desenha (mesmo ruído, mesma semente).
 */
export class RetroWater {
  readonly mesh: THREE.Mesh;
  readonly level: number;
  readonly uniforms;
  private readonly perlin: Perlin;
  private readonly half: number;
  private readonly fadesAtBorder: boolean;

  constructor(terrain: Terrain, opts: RetroWaterOptions) {
    this.level = opts.level;
    this.half = terrain.size / 2;
    this.fadesAtBorder = opts.horizon !== undefined;
    const seed = opts.seed ?? 4242;
    this.perlin = new Perlin(seed);
    this.uniforms = {
      ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog),
      uTime: { value: 0 },
      uSeed: { value: seed },
      uShallow: { value: new THREE.Color(opts.shallow) },
      uDeep: { value: new THREE.Color(opts.deep) },
      uSky: { value: new THREE.Color(opts.sky) },
      uFoamColor: { value: new THREE.Color(opts.foamColor ?? '#e9eef0') },
      uDeepAt: { value: opts.deepAt ?? 3 },
      uWaveHeight: { value: opts.waveHeight ?? 0.1 },
      uWaveScale: { value: 1 / (opts.waveLength ?? 18) },
      uWaveSpeed: { value: opts.waveSpeed ?? 0.35 },
      uRipple: { value: 1 / (opts.rippleSize ?? 1.4) },
      uFoam: { value: opts.foam ?? 0.18 },
      uReflect: { value: opts.reflect ?? 0.6 },
      uFoamStrength: { value: opts.foamStrength ?? 0.85 },
    };

    const geo = this.buildGeometry(terrain, opts.mask, opts.horizon);
    const mat = new THREE.ShaderMaterial({
      uniforms: this.uniforms,
      transparent: true,
      depthWrite: false,
      fog: true,
      vertexShader: /* glsl */ `
        #include <common>
        #include <fog_pars_vertex>
        uniform float uTime, uWaveHeight, uWaveScale, uWaveSpeed;
        uniform uint uSeed;
        attribute float aDepth;
        attribute float aWave;
        varying float vDepth;
        varying vec3 vWorld;
        ${glslPerlin}
        void main() {
          vec3 p = position;
          float wave = uWaveHeight * aWave * perlin3(vec3(p.x * uWaveScale, p.z * uWaveScale, uTime * uWaveSpeed), uSeed);
          p.y += wave;
          vDepth = aDepth + wave;
          vec4 wp = modelMatrix * vec4(p, 1.0);
          vWorld = wp.xyz;
          vec4 mvPosition = viewMatrix * wp;
          gl_Position = projectionMatrix * mvPosition;
          #include <fog_vertex>
        }`,
      fragmentShader: /* glsl */ `
        #include <common>
        #include <fog_pars_fragment>
        uniform float uTime, uDeepAt, uRipple, uFoam, uReflect, uFoamStrength;
        uniform uint uSeed;
        uniform vec3 uShallow, uDeep, uSky, uFoamColor;
        varying float vDepth;
        varying vec3 vWorld;
        ${glslPerlin}
        void main() {
          vec2 p = vWorld.xz * uRipple;
          float ripple = 0.65 * perlin3(vec3(p, uTime * 0.45), uSeed + 1u)
                       + 0.35 * perlin3(vec3(p * 2.7 + 11.0, uTime * 0.7), uSeed + 2u);
          float deepness = smoothstep(0.0, uDeepAt, vDepth);
          vec3 col = mix(uShallow, uDeep, deepness);

          // Reflexo do céu: forte olhando rasante, fraco olhando de cima; as marolas quebram o reflexo
          vec3 toEye = normalize(cameraPosition - vWorld);
          float fresnel = pow(1.0 - clamp(toEye.y, 0.0, 1.0), 3.0);
          fresnel = clamp(fresnel + ripple * 0.18 * (0.3 + fresnel), 0.0, 1.0);
          col = mix(col, uSky, fresnel * uReflect);
          col += uSky * smoothstep(0.42, 0.7, ripple) * 0.12;

          // Espuma onde a água encosta na terra
          float foam = 1.0 - smoothstep(0.0, uFoam, vDepth + ripple * uFoam * 0.5);
          foam *= uFoamStrength;
          col = mix(col, uFoamColor, foam);

          float alpha = mix(0.42, 0.95, deepness);
          alpha = max(alpha, fresnel * (0.4 + uReflect * 0.6));
          alpha = mix(alpha, 0.9, foam);
          alpha *= smoothstep(-0.03, 0.02, vDepth);
          gl_FragColor = vec4(col, alpha);
          #include <colorspace_fragment>
          #include <fog_fragment>
        }`,
    });
    this.mesh = new THREE.Mesh(geo, mat);
    this.mesh.name = 'water';
    this.mesh.renderOrder = 1;
    this.mesh.frustumCulled = false;
  }

  dispose(): void {
    this.mesh.geometry.dispose();
    (this.mesh.material as THREE.Material).dispose();
  }

  update(time: number): void {
    this.uniforms.uTime.value = time;
  }

  /** Altura da superfície num ponto e instante: a mesma onda do shader. */
  heightAt(x: number, z: number, time: number): number {
    const u = this.uniforms;
    const wave = this.perlin.noise3(x * u.uWaveScale.value, z * u.uWaveScale.value, time * u.uWaveSpeed.value);
    return this.level + u.uWaveHeight.value * this.borderFade(x, z) * wave;
  }

  /** No mar, a onda some perto da borda do mapa, para emendar com a faixa plana até o horizonte. */
  private borderFade(x: number, z: number): number {
    if (!this.fadesAtBorder) return 1;
    const t = Math.min(1, Math.max(0, (this.half - Math.max(Math.abs(x), Math.abs(z))) / 24));
    return t * t * (3 - 2 * t);
  }

  private buildGeometry(terrain: Terrain, mask: Uint8Array, horizon?: number): THREE.BufferGeometry {
    const positions: number[] = [];
    const depth: number[] = [];
    const wave: number[] = [];
    const index: number[] = [];
    const remap = new Map<number, number>();
    const vertex = (ix: number, iz: number): number => {
      const i = terrain.index(ix, iz);
      let v = remap.get(i);
      if (v === undefined) {
        v = positions.length / 3;
        const x = terrain.coord(ix);
        const z = terrain.coord(iz);
        positions.push(x, this.level, z);
        depth.push(this.level - terrain.heights[i]);
        wave.push(this.borderFade(x, z));
        remap.set(i, v);
      }
      return v;
    };
    // Toda célula com pelo menos um canto molhado; mesma diagonal do terreno
    for (let iz = 0; iz < terrain.cells; iz++) {
      for (let ix = 0; ix < terrain.cells; ix++) {
        const wet =
          mask[terrain.index(ix, iz)] |
          mask[terrain.index(ix + 1, iz)] |
          mask[terrain.index(ix, iz + 1)] |
          mask[terrain.index(ix + 1, iz + 1)];
        if (!wet) continue;
        const a = vertex(ix, iz);
        const b = vertex(ix + 1, iz);
        const c = vertex(ix, iz + 1);
        const d = vertex(ix + 1, iz + 1);
        index.push(a, c, b, b, c, d);
      }
    }
    if (horizon !== undefined) {
      // Moldura plana em volta do terreno, até o horizonte (a névoa esconde o fim)
      const h = this.half;
      const far = horizon;
      const quad = (x0: number, z0: number, x1: number, z1: number): void => {
        const v = positions.length / 3;
        positions.push(x0, this.level, z0, x1, this.level, z0, x0, this.level, z1, x1, this.level, z1);
        depth.push(99, 99, 99, 99);
        wave.push(0, 0, 0, 0);
        index.push(v, v + 2, v + 1, v + 1, v + 2, v + 3);
      };
      quad(-far, h, far, far); // sul
      quad(-far, -far, far, -h); // norte
      quad(-far, -h, -h, h); // oeste
      quad(h, -h, far, h); // leste
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute('aDepth', new THREE.Float32BufferAttribute(depth, 1));
    geo.setAttribute('aWave', new THREE.Float32BufferAttribute(wave, 1));
    geo.setIndex(index);
    return geo;
  }
}

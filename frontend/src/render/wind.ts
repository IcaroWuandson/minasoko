import * as THREE from 'three';
import { glslPerlin } from './glsl-perlin';

/** Vento do mundo, compartilhado por tudo que balança (árvores agora; capim e bambu depois). */
export const wind = {
  uWindTime: { value: 0 },
  /** 0 = parado, 1 = brisa, 2 ou mais = vento forte. */
  uWindStrength: { value: 1 },
  /** Para onde o vento sopra (x, z). */
  uWindDir: { value: new THREE.Vector2(0.8, -0.6).normalize() },
};

/**
 * Faz um material balançar com o vento, no vertex shader. Vale para malhas com a base na origem
 * (árvores), inclusive instanciadas:
 *  - o tronco verga na direção do vento, mais quanto mais alto, e vai e vem;
 *  - a folhagem treme, mais quanto mais longe do tronco;
 *  - rajadas são uma onda larga de Perlin noise que atravessa o mapa, então um bosque não balança
 *    todo igual.
 * `flex`: quanto o tronco verga (1 = pinheiro; cedro, que é uma coluna, menos; bambu, mais).
 */
export function applyWind<T extends THREE.Material>(material: T, flex = 1): T {
  const previous = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    previous.call(material, shader, renderer);
    Object.assign(shader.uniforms, wind);
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        uniform float uWindTime, uWindStrength;
        uniform vec2 uWindDir;
        ${glslPerlin}`,
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `#include <begin_vertex>
        {
          #ifdef USE_INSTANCING
            mat4 windMatrix = modelMatrix * instanceMatrix;
          #else
            mat4 windMatrix = modelMatrix;
          #endif
          vec3 root = windMatrix[3].xyz;
          float t = uWindTime;
          float gust = 0.55 + 0.45 * perlin3(vec3((root.xz - uWindDir * t * 6.0) * 0.025, t * 0.15), 7u);
          float h = max(position.y, 0.0);
          float sway = sin(t * 1.3 + root.x * 0.31 + root.z * 0.17);
          vec2 bend = uWindDir * uWindStrength * gust * (0.6 + 0.4 * sway) * h * h * ${(0.0022 * flex).toFixed(5)};
          float reach = min(length(position.xz), 2.5);
          vec3 q = (position + root) * 0.7;
          vec3 flutter = vec3(
            perlin3(vec3(q.xy, t * 0.9 + q.z), 8u),
            perlin3(vec3(q.yz, t * 1.1 + q.x), 9u),
            perlin3(vec3(q.zx, t * 0.8 + q.y), 10u)) * uWindStrength * gust * 0.05 * reach;
          vec3 windOffset = vec3(bend.x, 0.0, bend.y) + flutter;
          // O deslocamento é no mundo; a árvore está girada e escalada, então volta para o espaço dela
          mat3 windBasis = mat3(windMatrix);
          transformed += (windOffset * windBasis) / dot(windBasis[0], windBasis[0]);
        }`,
      );
  };
  // Materiais com e sem vento não podem dividir o mesmo programa compilado
  const key = material.customProgramCacheKey.bind(material);
  material.customProgramCacheKey = () => `${key()}|wind${flex}`;
  material.needsUpdate = true;
  return material;
}

/** Até onde a grama é desenhada (m). Cada tufo some numa distância própria, um pouco antes disto. */
export const grassReach = { uGrassFar: { value: 80 } };

/**
 * Vento para grama e capim (malhas instanciadas baixas, com a base na origem): a lâmina verga com a
 * altura, as rajadas são a mesma onda de Perlin das árvores, mais fina, e passam pelo campo como
 * ondas. De longe os tufos encolhem até sumir, cada um na sua distância, para a borda não aparecer.
 */
export function applyGrassWind<T extends THREE.Material>(material: T): T {
  const previous = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    previous.call(material, shader, renderer);
    Object.assign(shader.uniforms, wind, grassReach);
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        uniform float uWindTime, uWindStrength, uGrassFar;
        uniform vec2 uWindDir;
        ${glslPerlin}`,
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `#include <begin_vertex>
        {
          #ifdef USE_INSTANCING
            mat4 windMatrix = modelMatrix * instanceMatrix;
          #else
            mat4 windMatrix = modelMatrix;
          #endif
          vec3 root = windMatrix[3].xyz;
          float t = uWindTime;
          float h = max(position.y, 0.0);
          float wide = 0.55 + 0.45 * perlin3(vec3((root.xz - uWindDir * t * 6.0) * 0.025, t * 0.15), 7u);
          float ripple = perlin3(vec3((root.xz - uWindDir * t * 3.2) * 0.16, t * 0.35), 11u);
          vec2 bend = uWindDir * uWindStrength * (wide * 0.6 + ripple * 0.55) * pow(h, 1.5) * 0.26;
          vec2 shiver = vec2(perlin3(vec3(root.xz * 1.7, t * 1.4), 12u), perlin3(vec3(root.zx * 1.7, t * 1.2), 13u)) * uWindStrength * h * 0.035;
          vec3 windOffset = vec3(bend.x + shiver.x, -dot(bend, bend) * 0.6, bend.y + shiver.y);
          mat3 windBasis = mat3(windMatrix);
          transformed += (windOffset * windBasis) / dot(windBasis[0], windBasis[0]);
          float pick = fract(sin(dot(root.xz, vec2(12.9898, 78.233))) * 43758.5453);
          float edge = uGrassFar * (0.45 + 0.55 * pick);
          transformed *= 1.0 - smoothstep(edge * 0.8, edge, distance(root.xz, cameraPosition.xz));
        }`,
      );
  };
  const key = material.customProgramCacheKey.bind(material);
  material.customProgramCacheKey = () => `${key()}|grass-wind`;
  material.needsUpdate = true;
  return material;
}

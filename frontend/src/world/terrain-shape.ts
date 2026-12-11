import { Perlin } from '../core/noise';
import { levelSites } from './site-leveling';
import { gradePaths } from './paths';
import { FORT, SITES, distanceToSite } from './village-layout';
import { PATHS } from './village-paths';

/**
 * Forma do recorte de mundo: uma função pura (x, z) → altura, feita de camadas de Perlin noise.
 * A malha, a colisão, a textura e a água consultam esta mesma função.
 *
 * Eixos: x = leste, z = sul, y = cima. Metros. O mar fica ao sul (z positivo).
 *   borda norte, oeste e leste: colinas verdes baixas que fecham o vale · centro-oeste: lago numa
 *   bacia · leste: morro do santuário · nordeste: colina do forte · centro-sul: vila · sul: praia e mar
 * O fundo do vale é quase plano: a ondulação é leve e as colinas ficam só na faixa da borda.
 * Não há montanha alta aqui dentro: o monte nevado é pano de fundo (render/distant-backdrop.ts).
 */
export const WORLD_SIZE = 256;
export const SEA_LEVEL = 0;

export const LAKE = { x: -34, z: -16, radius: 30, level: 6.5, depth: 4 };
/** Morro do santuário: baixo, largo e de subida suave. */
export const HILL = { x: 52, z: -20, radius: 40, height: 7 };
/** Colina do forte: um esporão das colinas do nordeste, de topo chato, que domina o pouso do norte. */
export const FORT_HILL = { x: FORT.x, z: FORT.z, radius: 36, height: 6.5 };

const land = new Perlin(2026);

// A margem do lago manda: nenhum terreno rebaixa a borda da bacia (o lago vazaria para o vale)
const leveled = levelSites(naturalHeight, SITES, (x, z) => smoothstep(1.15, 1.5, lakeDistance(x, z)));

/**
 * Altura do chão em (x, z), já com os terrenos das construções nivelados e os caminhos
 * aplainados. Os caminhos não mexem dentro dos terrenos nem na margem do lago.
 */
export const terrainHeight = gradePaths(leveled.heightAt, PATHS, {
  free: (x, z) => {
    let near = Infinity;
    for (const site of SITES) near = Math.min(near, distanceToSite(site, x, z));
    return smoothstep(1.4, 3.6, near) * smoothstep(1.15, 1.5, lakeDistance(x, z));
  },
});

/**
 * Altura do chão nivelado de um terreno: a média do relevo natural no centro e nos quatro cantos,
 * para cortar de um lado mais ou menos o que aterra do outro.
 */
export const siteHeight = leveled.siteHeight;

/** O relevo sem as construções. */
function naturalHeight(x: number, z: number): number {
  const half = WORLD_SIZE / 2;

  // Litoral: o terreno desce para o sul; a linha da costa ondula com ruído
  // (duas escalas de ruído) e as pontas avançam mais para o sul, formando uma enseada
  const coastZ = z + 14 * land.noise2(x * 0.011, 7.3) + 5 * land.noise2(x * 0.04, 3.1) + 14 - 0.0016 * x * x;
  // Dois patamares: o do norte (pouso, lago) e, 4 m abaixo, o da vila; depois a descida para a praia
  const base = flattenShore(9.5 - 4 * smoothstep(-25, 15, coastZ) - 13.5 * smoothstep(38, 108, coastZ));

  // Ondulação do terreno: some perto da praia (areia lisa) e volta fraca no fundo do mar
  const inland = smoothstep(0.2, 3.5, base);
  const seabed = smoothstep(-0.5, -3, base);
  const roll = 1.2 * land.fbm2(x * 0.018, z * 0.018, 4);
  const detail = 0.2 * land.fbm2(x * 0.11 + 40, z * 0.11, 2);
  let h = base + (roll + detail) * inland + roll * 0.3 * seabed;

  // Morro do santuário, a leste: dá para subir andando por qualquer lado
  const hd = Math.hypot(x - HILL.x, z - HILL.z) / HILL.radius;
  h += HILL.height * smoothstep(1, 0.15, hd) * (0.9 + 0.2 * land.fbm2(x * 0.03 + 9, z * 0.03, 3));

  // Colina do forte: topo chato (o forte nivela o resto) e encosta suave para o vale
  const fd = Math.hypot(x - FORT_HILL.x, z - FORT_HILL.z) / FORT_HILL.radius;
  h += FORT_HILL.height * smoothstep(1, 0.5, fd);

  // Colinas fechando o vale a oeste, leste e norte, 8 a 12 m acima do fundo do vale. O pé ondula
  // com ruído, o alto vem de ruído "dobrado" (1 - |fBm|, que faz lombadas e grotas) e as pontas
  // morrem dentro do mar.
  const south = smoothstep(114, 74, z);
  const round = Math.cbrt(Math.abs(x) ** 3 + Math.max(-z, 0) ** 3); // cantos arredondados
  const foot = 6 * land.fbm2(x * 0.014 + 20, z * 0.014 + 20, 3);
  const range = smoothstep(half - 46, half - 4, round + foot) * south;
  const ridge = 1 - Math.abs(land.fbm2(x * 0.019 + 5, z * 0.019 + 5, 4));
  const north = smoothstep(-30, -120, z); // as do norte são um pouco mais altas
  // Encosta longa e suave, de grama: dá para subir andando até o barranco da borda
  h += Math.pow(range, 1.15) * (6 + 3 * ridge * ridge + 2 * north) + range * 0.5 * land.fbm2(x * 0.06, z * 0.06 + 70, 3);
  // Barranco de pedra na borda: o mapa fecha sem muro invisível, mesmo no fundo de uma grota
  h += (9 + 6 * ridge) * smoothstep(half - 9.5, half - 2.5, Math.max(Math.abs(x), -z)) * south;

  // Lago: bacia fechada, com margem irregular e borda sempre acima do nível da água
  const ld = lakeDistance(x, z);
  const bowl = LAKE.level + 1 - (LAKE.depth + 1) * smoothstep(1.15, 0.25, ld);
  h = lerp(h, bowl, smoothstep(1.5, 1.0, ld));

  return h;
}

/**
 * Distância ao centro do lago, em "raios": menor que 1 = dentro da bacia. A margem ondula com
 * ruído, para o lago não ser uma elipse.
 */
export function lakeDistance(x: number, z: number): number {
  const lx = x - LAKE.x;
  const lz = z - LAKE.z;
  const wobble = 1 + 0.34 * land.fbm2(x * 0.034 + 3, z * 0.034 + 8, 3) + 0.22 * Math.sin(Math.atan2(lz, lx) * 2 + 0.6);
  return Math.hypot(lx, lz * 1.25) / (LAKE.radius * wobble);
}

/** Achata o terreno perto do nível do mar: praia larga e rasa em vez de degrau. */
function flattenShore(h: number): number {
  const range = 3;
  const a = Math.abs(h);
  return a >= range ? h : Math.sign(h) * range * Math.pow(a / range, 1.7);
}

export function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

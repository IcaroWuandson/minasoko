import * as THREE from 'three';
import { GAME_SCORE, type Score } from '../../core/generative-music';
import { Perlin } from '../../core/noise';
import { gateSite } from '../gates';
import { carveBasin, levelSites, smoothstep, type Basin } from '../site-leveling';
import type { Site } from '../village-layout';
import type { MapDefinition, Mood } from './map-definition';

/**
 * Iwane, a província da terra (rascunho): um planalto em degraus, os terraços de plantio
 * abandonados, cortado de norte a sul pelo leito seco do rio. A vila fica num patamar baixo da
 * margem leste. O leito é a estrada: liga o portão do sul (Minasoko) ao do norte (Homura).
 *
 * Eixos: x = leste, z = sul, y = cima. Metros. O leito do rio fica na altura 0.
 */
const SIZE = 256;
const HALF = SIZE / 2;
const land = new Perlin(3107);

/** Por onde o leito do rio passa: o x do meio dele em cada z. */
export function riverX(z: number): number {
  return 26 * land.noise2(z * 0.009, 4.2) + 10 * Math.sin(z * 0.021 + 1.3);
}

/** O que sobrou do rio: uma poça de água barrenta no leito. */
const POOL: Basin = { x: riverX(18) + 3.5, z: 18, radius: 6.5, level: -0.45, depth: 1.25 };

function poolDistance(x: number, z: number): number {
  const wobble = 1 + 0.25 * land.fbm2(x * 0.08 + 3, z * 0.08 + 8, 2);
  return Math.hypot(x - POOL.x, (z - POOL.z) * 0.8) / (POOL.radius * wobble);
}

function naturalHeight(x: number, z: number): number {
  const d = Math.abs(x - riverX(z));

  // Planalto: um relevo largo cortado em degraus de 1,5 m, com o chão de cada degrau plano
  const raw = 15 + 9 * land.fbm2(x * 0.011 + 3, z * 0.011 + 3, 4);
  const STEP = 1.5;
  const t = raw / STEP;
  const terraces = (Math.floor(t) + smoothstep(0.4, 1, t - Math.floor(t))) * STEP + 0.25 * land.fbm2(x * 0.1, z * 0.1 + 50, 2);

  // Cânion: leito plano, um patamar baixo de cada lado (onde fica a vila) e a subida ao planalto
  const edge = d + 6 * land.fbm2(x * 0.03 + 9, z * 0.03, 3);
  const rise = 0.18 * smoothstep(7, 15, edge) + 0.82 * smoothstep(34, 72, edge);
  const bed = 0.3 * land.fbm2(x * 0.07, z * 0.07 + 20, 2) + 0.4 * smoothstep(3, 8, d);
  let h = bed + (terraces - bed) * rise;

  h = carveBasin(h, poolDistance(x, z), POOL);

  // Paredão de pedra na borda: o mapa fecha sem muro invisível
  const ridge = 1 - Math.abs(land.fbm2(x * 0.019 + 5, z * 0.019 + 5, 4));
  h += (10 + 6 * ridge) * smoothstep(HALF - 9.5, HALF - 2.5, Math.max(Math.abs(x), Math.abs(z)));
  return h;
}

/** Um terreno na margem do rio: `side` metros a leste (+) ou a oeste (-) do meio do leito. */
const bank = (z: number, side: number): { x: number; z: number } => ({ x: riverX(z) + side, z });

const SITES: Site[] = [
  gateSite('portão do sul', riverX(104), 104, Math.PI),
  gateSite('portão do norte', riverX(-104), -104, 0),
  // A vila, no patamar da margem leste, com as fachadas viradas para o leito
  { name: 'casa do sul', ...bank(46, 25), yaw: -1.45, halfX: 8, halfZ: 7, blend: 9, pieces: [{ model: 'house-minka', piece: 'house-minka' }] },
  { name: 'casa do meio', ...bank(-6, 26), yaw: -1.7, halfX: 8, halfZ: 7, blend: 9, pieces: [{ model: 'house-minka', piece: 'house-minka' }] },
  { name: 'armazém', ...bank(-32, 25), yaw: -1.5, halfX: 6.5, halfZ: 6, blend: 8, pieces: [{ model: 'storehouse-kura', piece: 'storehouse-kura' }] },
  { name: 'poço', ...bank(22, 21), yaw: 0, halfX: 2.5, halfZ: 2.5, blend: 4, pieces: [{ model: 'well', piece: 'well' }] },
  // Do outro lado do leito: a casa dos canteiros e, no alto do planalto, a torre que vigia o cânion
  { name: 'casa dos canteiros', ...bank(66, -25), yaw: 1.5, halfX: 8, halfZ: 7, blend: 9, pieces: [{ model: 'house-minka', piece: 'house-minka' }] },
  { name: 'oficina', ...bank(-58, -25), yaw: 1.6, halfX: 6.5, halfZ: 5.5, blend: 8, pieces: [{ model: 'workshop', piece: 'workshop' }] },
  { name: 'torre de vigia', ...bank(8, -62), yaw: 1.57, halfX: 4.5, halfZ: 4.5, blend: 8, pieces: [{ model: 'watchtower', piece: 'watchtower' }] },
];

// Nenhum terreno rebaixa a borda da poça
const ground = levelSites(naturalHeight, SITES, (x, z) => smoothstep(1.15, 1.5, poolDistance(x, z)));

/** Sol alto e duro, poeira no ar. */
const DAY: Mood = {
  fog: '#d9c8a2',
  zenith: '#6d93b6',
  cloud: '#f4e8cf',
  sunDisc: '#fff1c4',
  reflection: '#bdb497',
  sunDir: new THREE.Vector3(-0.32, 0.86, 0.4).normalize(),
  sunColor: '#fff0d2',
  sunIntensity: 2.6,
  ambientSky: '#e2d5b6',
  ambientGround: '#8a6f48',
  ambientIntensity: 1.35,
  backdrop: '#ffffff',
  cloudiness: 0.2,
};

/** Escala "ritsu" (ré, mi, sol, lá, dó): mais seca e parada, com o koto à frente e pouca flauta. */
const SCORE: Score = {
  ...GAME_SCORE,
  seed: 3107,
  semitones: [0, 2, 5, 7, 10],
  koto: { ...GAME_SCORE.koto, center: 5, noteGap: [0.95, 0.9], phraseGap: [6, 7] },
  flute: { ...GAME_SCORE.flute, volume: 0.05, gap: [16, 9] },
};

export const IWANE: MapDefinition = {
  id: 'iwane',
  name: 'Iwane',
  kanji: '岩根',
  element: 'earth',
  size: SIZE,
  cells: 128,
  heightAt: ground.heightAt,
  siteHeight: ground.siteHeight,
  sites: SITES,
  spawnNear: bank(22, 14),
  clearings: [],
  // O leito do rio é a referência: areia nele, árvores só acima
  seaLevel: 0,
  waters: [
    {
      name: 'poça do leito',
      level: POOL.level,
      source: { x: POOL.x, z: POOL.z },
      muddy: true,
      covers: (x, z) => poolDistance(x, z) < 1.2,
      look: {
        shallow: '#9a8a5c',
        deep: '#5c5236',
        reflect: 0.35,
        deepAt: 1.2,
        waveHeight: 0.012,
        waveLength: 6,
        waveSpeed: 0.2,
        rippleSize: 0.8,
        foam: 0.04,
        foamStrength: 0.25,
        seed: 3108,
      },
    },
  ],
  fog: { near: 35, far: 270 },
  mood: { day: DAY, dusk: DAY },
  gates: [
    { id: 'sul', site: 'portão do sul', to: { map: 'minasoko', gate: 'norte' } },
    { id: 'norte', site: 'portão do norte', to: { map: 'homura', gate: 'sul' } },
  ],
  ground: { tint: '#e6cfa0', grassTo: 'dirt', grassKeep: 0.3 },
  rocks: { density: 1.7, salt: 1 },
  grass: { density: 0.8, tall: 1.4, salt: 1 },
  birds: { flocks: { crow: 4, kite: 3, sparrow: 1 }, salt: 1 },
  animals: { herds: { deer: 2, fox: 1, tanuki: 0, boar: 2 }, salt: 1 },
  enemies: { salt: 1 },
  trees: { density: 0.45, coastal: false, treeline: 40, salt: 1 },
  backdrop: {
    ground: '#a89263',
    near: '#a38a5e',
    far: '#9a8f86',
    closed: true,
    // Ao norte, longe, a montanha de Homura
    mount: { x: 90, z: -940, radius: 480, height: 430, rock: '#6a5a58', cap: '#8a3f2c' },
  },
  score: SCORE,
  wind: 0.7,
};

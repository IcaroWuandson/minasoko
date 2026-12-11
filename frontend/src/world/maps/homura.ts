import * as THREE from 'three';
import { GAME_SCORE, type Score } from '../../core/generative-music';
import { Perlin } from '../../core/noise';
import { gateSite } from '../gates';
import { carveBasin, levelSites, smoothstep, type Basin } from '../site-leveling';
import type { Site } from '../village-layout';
import type { MapDefinition, Mood } from './map-definition';

/**
 * Homura, a província do fogo (rascunho): a encosta sul de um vulcão. O cume fica fora do mapa, ao
 * norte; o chão sobe para ele, de rocha escura e cinza. No alto, a leste, uma poça de lava; a
 * oeste, mais embaixo, uma fonte termal. A vila dos ferreiros fica no patamar do sul, perto do
 * portão que leva a Iwane, e o santuário da montanha a meia encosta.
 *
 * Eixos: x = leste, z = sul, y = cima. Metros.
 */
const SIZE = 256;
const HALF = SIZE / 2;
const land = new Perlin(9041);
/** O cume, fora do mapa. */
const PEAK = { x: 24, z: -190 };

/** A encosta sem as bacias. */
function slopeHeight(x: number, z: number): number {
  const r = Math.hypot(x - PEAK.x, z - PEAK.z);
  const cone = 78 * Math.exp(-r / 105);
  const roll = 2.6 * land.fbm2(x * 0.02, z * 0.02, 4);
  // Derrames antigos: lombadas de ruído "dobrado", mais fortes no alto
  const ridge = 1 - Math.abs(land.fbm2(x * 0.03 + 5, z * 0.03 + 5, 3));
  const flows = 2.4 * ridge * ridge * smoothstep(5, 30, cone);
  return cone + roll + flows + 0.3 * land.fbm2(x * 0.12 + 40, z * 0.12, 2);
}

const LAVA: Basin = { x: 60, z: -50, radius: 23, level: slopeHeight(60, -50) - 2.5, depth: 3 };
const SPRING: Basin = { x: -50, z: 34, radius: 12, level: slopeHeight(-50, 34) - 1.2, depth: 1.5 };

function basinDistance(basin: Basin, x: number, z: number, salt: number): number {
  const wobble = 1 + 0.3 * land.fbm2(x * 0.04 + salt, z * 0.04 + salt * 2, 3);
  return Math.hypot(x - basin.x, z - basin.z) / (basin.radius * wobble);
}
const lavaDistance = (x: number, z: number): number => basinDistance(LAVA, x, z, 3);
const springDistance = (x: number, z: number): number => basinDistance(SPRING, x, z, 17);

function naturalHeight(x: number, z: number): number {
  let h = slopeHeight(x, z);
  h = carveBasin(h, lavaDistance(x, z), LAVA);
  h = carveBasin(h, springDistance(x, z), SPRING);
  // Paredão de pedra na borda: o mapa fecha sem muro invisível
  const ridge = 1 - Math.abs(land.fbm2(x * 0.019 + 5, z * 0.019 + 5, 4));
  h += (9 + 6 * ridge) * smoothstep(HALF - 9.5, HALF - 2.5, Math.max(Math.abs(x), Math.abs(z)));
  return h;
}

const forge = (name: string, x: number, z: number, yaw: number): Site => ({
  name,
  x,
  z,
  yaw,
  halfX: 6.5,
  halfZ: 5.5,
  blend: 9,
  pieces: [{ model: 'workshop', piece: 'workshop' }],
});
const house = (name: string, x: number, z: number, yaw: number): Site => ({
  name,
  x,
  z,
  yaw,
  halfX: 8,
  halfZ: 7,
  blend: 10,
  pieces: [{ model: 'house-minka', piece: 'house-minka' }],
});

const SITES: Site[] = [
  gateSite('portão do sul', 2, 104, Math.PI),
  // Vila dos ferreiros, no patamar do sul
  forge('forja de baixo', 22, 60, 2.7),
  forge('forja de cima', 44, 40, -2.3),
  house('casa do ferreiro', -16, 68, 2.8),
  house('casa da estrada', 34, 84, -2.8),
  { name: 'poço', x: 2, z: 54, yaw: 0, halfX: 2.5, halfZ: 2.5, blend: 4, pieces: [{ model: 'well', piece: 'well' }] },
  // A meia encosta: o santuário da montanha, com o torii virado para a vila, e a torre do sino
  {
    name: 'santuário da montanha',
    x: -18,
    z: -22,
    yaw: 0,
    halfX: 11,
    halfZ: 11,
    blend: 12,
    pieces: [
      { model: 'shrine-hall', piece: 'shrine-hall' },
      { model: 'torii', piece: 'torii', dz: 9.7 },
      { model: 'stone-lantern', piece: 'stone-lantern', dx: -2.7, dz: 7.3 },
      { model: 'stone-lantern', piece: 'stone-lantern', dx: 2.7, dz: 7.3 },
    ],
  },
  { name: 'torre do sino', x: -44, z: -30, yaw: 0, halfX: 4.5, halfZ: 4.5, blend: 8, pieces: [{ model: 'bell-tower', piece: 'bell-tower' }] },
  // De olho na lava
  { name: 'torre de vigia', x: 22, z: -24, yaw: 0, halfX: 4.5, halfZ: 4.5, blend: 8, pieces: [{ model: 'watchtower', piece: 'watchtower' }] },
];

// Nenhum terreno rebaixa a borda das bacias
const ground = levelSites(naturalHeight, SITES, (x, z) => smoothstep(1.15, 1.5, Math.min(lavaDistance(x, z), springDistance(x, z))));

/** Céu encoberto de cinza, o sol um disco alaranjado baixo, a luz quente e fraca. */
const DAY: Mood = {
  fog: '#5d4d4b',
  zenith: '#2f2b31',
  cloud: '#7d5d52',
  sunDisc: '#ff8f55',
  reflection: '#6d5550',
  sunDir: new THREE.Vector3(0.5, 0.36, 0.62).normalize(),
  sunColor: '#ffb488',
  sunIntensity: 1.7,
  ambientSky: '#8d7d84',
  ambientGround: '#5e3324',
  ambientIntensity: 1.4,
  backdrop: '#ffffff',
  cloudiness: 0.85,
};

/** Escala "in" (ré, mi bemol, sol, lá, si bemol), a mais escura: bordão forte, notas raras. */
const SCORE: Score = {
  ...GAME_SCORE,
  seed: 9041,
  semitones: [0, 1, 5, 7, 8],
  drones: [
    [73.42, 0.05],
    [110, 0.03],
  ],
  koto: { ...GAME_SCORE.koto, center: 4, range: 9, noteGap: [1.1, 1], phraseGap: [7, 8] },
  flute: { ...GAME_SCORE.flute, notes: [3, 5, 7, 8], gap: [13, 8] },
};

export const HOMURA: MapDefinition = {
  id: 'homura',
  name: 'Homura',
  kanji: '焔',
  element: 'fire',
  size: SIZE,
  cells: 128,
  heightAt: ground.heightAt,
  siteHeight: ground.siteHeight,
  sites: SITES,
  spawnNear: { x: 8, z: 62 },
  clearings: [],
  // Não há mar nem praia: a referência fica abaixo de todo o chão
  seaLevel: 0,
  waters: [
    // Lava: brilha por conta própria, com uma crosta escura onde encosta na pedra
    {
      name: 'lava',
      level: LAVA.level,
      source: { x: LAVA.x, z: LAVA.z },
      covers: (x, z) => lavaDistance(x, z) < 1.2,
      glow: '#ffd27a',
      look: {
        shallow: '#ff8a2a',
        deep: '#d8320e',
        reflect: 0.25,
        deepAt: 1.6,
        waveHeight: 0.05,
        waveLength: 9,
        waveSpeed: 0.12,
        rippleSize: 2.2,
        foam: 0.5,
        foamStrength: 0.95,
        foamColor: '#26130f',
        seed: 9042,
      },
    },
    // Fonte termal: água leitosa, quase parada
    {
      name: 'fonte termal',
      level: SPRING.level,
      source: { x: SPRING.x, z: SPRING.z },
      muddy: true,
      covers: (x, z) => springDistance(x, z) < 1.2,
      look: {
        shallow: '#9fc7bd',
        deep: '#5f9a96',
        reflect: 0.3,
        deepAt: 1.3,
        waveHeight: 0.015,
        waveLength: 7,
        waveSpeed: 0.25,
        rippleSize: 0.9,
        foam: 0.1,
        foamStrength: 0.5,
        seed: 9043,
      },
    },
  ],
  fog: { near: 22, far: 210 },
  mood: { day: DAY, dusk: DAY },
  gates: [{ id: 'sul', site: 'portão do sul', to: { map: 'iwane', gate: 'norte' } }],
  ground: { tint: '#8c8078', grassTo: 'rock', grassKeep: 0.08 },
  rocks: { density: 1.4, salt: 2 },
  grass: { density: 0.6, tall: 0, salt: 2 },
  birds: { flocks: { crow: 5, kite: 1, sparrow: 0, heron: 0 }, salt: 2 },
  animals: { herds: { deer: 0, fox: 1, tanuki: 0, boar: 2 }, salt: 2 },
  // Lava e fonte termal: os Afogados não nascem aqui
  enemies: { counts: { funayurei: 0, 'nure-onna': 0 }, salt: 2 },
  trees: { density: 0.12, coastal: false, treeline: 30, salt: 2 },
  backdrop: {
    ground: '#4a4040',
    near: '#463c3c',
    far: '#3f383c',
    closed: true,
    // O vulcão, logo ao norte: o cume em brasa
    mount: { x: 24, z: -520, radius: 430, height: 380, rock: '#3b3236', cap: '#e0562a' },
  },
  score: SCORE,
  wind: 0.35,
};

import * as THREE from 'three';
import { palette } from '../../data/palette';
import { MINASOKO_TREES } from '../forest';
import { LAKE, SEA_LEVEL, WORLD_SIZE, lakeDistance, siteHeight, terrainHeight } from '../terrain-shape';
import { CAMP, SITES, VILLAGE_CENTER } from '../village-layout';
import { villageTrailAt } from '../village-paths';
import type { MapDefinition, Mood } from './map-definition';
import { MINASOKO_VILLAGERS } from './minasoko-villagers';

const FOG_COLOR = '#b7c6cf';

/** Sol de fim de tarde, a sudoeste. */
const DAY: Mood = {
  fog: FOG_COLOR,
  zenith: '#4f7fb8',
  cloud: '#f1ece2',
  sunDisc: '#ffe2ae',
  reflection: '#8eaecb',
  sunDir: new THREE.Vector3(-0.6, 0.58, 0.5).normalize(),
  sunColor: '#ffe6c0',
  sunIntensity: 2.2,
  ambientSky: '#c3d3e8',
  ambientGround: '#7a735c',
  ambientIntensity: 1.45,
  backdrop: '#ffffff',
  cloudiness: 0.45,
};

/** Crepúsculo: o sol baixo a oeste, o horizonte cor de caqui e o alto do céu já índigo. */
const DUSK: Mood = {
  fog: '#c98f72',
  zenith: palette.nightSky,
  cloud: '#e9a98c',
  sunDisc: '#ffb070',
  reflection: '#b58a86',
  sunDir: new THREE.Vector3(-0.9, 0.2, 0.38).normalize(),
  sunColor: '#ff9d5c',
  sunIntensity: 1.5,
  ambientSky: '#77709f',
  ambientGround: '#4b3f3a',
  ambientIntensity: 0.85,
  backdrop: '#d9a08c',
  cloudiness: 0.55,
};

/**
 * Minasoko, a província da água: vale fechado por colinas verdes, lago numa bacia, vila entre o
 * lago e a praia, santuário e pagode no morro a leste, mar ao sul. O relevo está em
 * terrain-shape.ts e as construções em village-layout.ts.
 */
export const MINASOKO: MapDefinition = {
  id: 'minasoko',
  name: 'Minasoko',
  kanji: '水底',
  element: 'water',
  size: WORLD_SIZE,
  cells: 128,
  heightAt: terrainHeight,
  siteHeight,
  sites: SITES,
  trailAt: villageTrailAt,
  spawnNear: VILLAGE_CENTER,
  clearings: [{ x: CAMP.fire.x, z: CAMP.fire.z, radius: CAMP.clearing }],
  seaLevel: SEA_LEVEL,
  waters: [
    // Lago: azul-esverdeado e calmo, numa bacia acima do mar
    {
      name: 'lago',
      level: LAKE.level,
      source: { x: LAKE.x, z: LAKE.z },
      muddy: true,
      covers: (x, z) => lakeDistance(x, z) < 1.2,
      look: {
        shallow: '#4d8f7f',
        deep: '#1f4a4c',
        reflect: 0.4,
        deepAt: 2.4,
        waveHeight: 0.03,
        waveLength: 10,
        waveSpeed: 0.3,
        rippleSize: 1.0,
        foam: 0.05,
        foamStrength: 0.3,
        seed: 777,
      },
    },
    // Mar: índigo, com ondas que lavam a praia
    {
      name: 'mar',
      level: SEA_LEVEL,
      source: { x: 0, z: WORLD_SIZE / 2 - 4 },
      open: true,
      covers: () => true,
      look: {
        shallow: '#3f8f93',
        deep: '#1d3558',
        reflect: 0.6,
        deepAt: 3.2,
        waveHeight: 0.14,
        waveLength: 22,
        waveSpeed: 0.4,
        foam: 0.2,
        horizon: 900,
        seed: 4242,
      },
    },
  ],
  fog: { near: 45, far: 330 },
  mood: { day: DAY, dusk: DUSK },
  trees: MINASOKO_TREES,
  gates: [{ id: 'norte', site: 'portão do norte', to: { map: 'iwane', gate: 'sul' } }],
  // O lago é a casa do Mogu e o fundo da tela de início: os Afogados ficam no mar
  enemies: { avoid: [{ x: LAKE.x, z: LAKE.z, radius: LAKE.radius + 14 }] },
  villagers: MINASOKO_VILLAGERS,
};

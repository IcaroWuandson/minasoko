import crowSkeleton from '../data/bird-crow-skeleton.json';
import heronSkeleton from '../data/bird-heron-skeleton.json';
import kiteSkeleton from '../data/bird-kite-skeleton.json';
import sparrowSkeleton from '../data/bird-sparrow-skeleton.json';

/** Ossos de todo pássaro, na ordem do kit (tools/blender/lib/bird.py). L = +x, R = -x. */
export const BIRD_BONES = ['root', 'body', 'neck', 'head', 'tail', 'wing_L', 'wingtip_L', 'wing_R', 'wingtip_R', 'leg_L', 'leg_R'] as const;
export type BirdBone = (typeof BIRD_BONES)[number];

/** O que o kit grava em src/data/bird-<espécie>-skeleton.json. */
export interface BirdSkeleton {
  measures: { span: number; length: number; height: number; legLength: number };
  bones: { name: string; parent: string | null; position: number[] }[];
}

/** Onde a espécie pousa. */
export type BirdHabitat = 'roof' | 'shallows' | 'ground' | 'sky';

export interface BirdSpecies {
  skeleton: BirdSkeleton;
  /** Triângulos do modelo (os testes cobram). */
  budget: number;
  habitat: BirdHabitat;
  /** Bandos no mapa de Minasoko e aves por bando. */
  flocks: number;
  flockSize: number;
  /** Velocidade de cruzeiro (m/s) e quanto vira por segundo (rad). */
  speed: number;
  turn: number;
  /** Batidas de asa por segundo e abertura da batida (graus). */
  flapRate: number;
  flapAmp: number;
  /** Quanto do voo é planado, de 0 (bate sempre) a 1 (quase só plana). */
  glide: number;
  /** Voo em saltos, como o do pardal: bate, fecha as asas, bate. */
  bounding: boolean;
  /** Altura de voo acima do chão (m). */
  height: [number, number];
  /** Raio do passeio em volta do pouso (m). */
  roam: number;
  /** Quanto o corpo levanta quando pousado (graus) e quanto o pescoço recolhe em voo (graus). */
  perchPitch: number;
  neckTuck: number;
  /** A que distância da Nagi levanta voo (m). */
  scare: number;
  /** Segundos pousado antes de sair por conta própria, e segundos voando antes de pousar. */
  rest: [number, number];
  aloft: [number, number];
  /** Cisca no chão. */
  pecks: boolean;
}

export const BIRD_SPECIES = {
  /** Corvo: na vila e na mata; pousa em telhados, torii e rochedos. */
  crow: {
    skeleton: crowSkeleton as BirdSkeleton,
    budget: 300,
    habitat: 'roof',
    flocks: 6,
    flockSize: 1,
    speed: 9,
    turn: 1.6,
    flapRate: 3.4,
    flapAmp: 38,
    glide: 0.3,
    bounding: false,
    height: [7, 16],
    roam: 30,
    perchPitch: 25,
    neckTuck: 0,
    scare: 8,
    rest: [18, 45],
    aloft: [9, 20],
    pecks: false,
  },
  /** Garça: parada na água rasa do lago; levanta voo devagar, com o pescoço recolhido. */
  heron: {
    skeleton: heronSkeleton as BirdSkeleton,
    budget: 300,
    habitat: 'shallows',
    flocks: 3,
    flockSize: 1,
    speed: 7.5,
    turn: 0.9,
    flapRate: 2,
    flapAmp: 32,
    glide: 0.15,
    bounding: false,
    height: [5, 12],
    roam: 34,
    perchPitch: 12,
    neckTuck: 70,
    scare: 13,
    rest: [60, 140],
    aloft: [14, 26],
    pecks: false,
  },
  /** Pardal: em bando no chão da vila; revoa rápido, em saltos. */
  sparrow: {
    skeleton: sparrowSkeleton as BirdSkeleton,
    budget: 300,
    habitat: 'ground',
    flocks: 3,
    flockSize: 6,
    speed: 7,
    turn: 3.2,
    flapRate: 6.5,
    flapAmp: 42,
    glide: 0,
    bounding: true,
    height: [2.5, 6],
    roam: 12,
    perchPitch: 32,
    neckTuck: 0,
    scare: 5.5,
    rest: [14, 34],
    aloft: [5, 10],
    pecks: true,
  },
  /** Milhafre: plana em círculos lá no alto e nunca pousa. */
  kite: {
    skeleton: kiteSkeleton as BirdSkeleton,
    budget: 300,
    habitat: 'sky',
    flocks: 2,
    flockSize: 1,
    speed: 9.5,
    turn: 0.5,
    flapRate: 2.2,
    flapAmp: 26,
    glide: 0.92,
    bounding: false,
    height: [38, 62],
    roam: 60,
    perchPitch: 20,
    neckTuck: 0,
    scare: 0,
    rest: [0, 0],
    aloft: [0, 0],
    pecks: false,
  },
} as const satisfies Record<string, BirdSpecies>;

export type BirdSpeciesId = keyof typeof BIRD_SPECIES;
export const BIRD_SPECIES_IDS = Object.keys(BIRD_SPECIES) as BirdSpeciesId[];

export function birdModelUrl(species: BirdSpeciesId): string {
  return `/assets/models/bird-${species}.glb`;
}

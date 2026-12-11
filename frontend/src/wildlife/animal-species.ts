import boarSkeleton from '../data/animal-boar-skeleton.json';
import deerSkeleton from '../data/animal-deer-skeleton.json';
import foxSkeleton from '../data/animal-fox-skeleton.json';
import tanukiSkeleton from '../data/animal-tanuki-skeleton.json';

/** Ossos de todo animal de quatro patas, na ordem do kit (tools/blender/lib/animal.py). L = +x, R = -x. */
export const ANIMAL_BONES = [
  'root', 'hips', 'chest', 'neck', 'head', 'tail',
  'foreleg_L', 'forefoot_L', 'foreleg_R', 'forefoot_R',
  'hindleg_L', 'hindfoot_L', 'hindleg_R', 'hindfoot_R',
] as const;
export type AnimalBone = (typeof ANIMAL_BONES)[number];

/** O que o kit grava em src/data/animal-<espécie>-skeleton.json. */
export interface AnimalSkeleton {
  measures: {
    length: number;
    /** Altura do lombo sobre os ombros e do alto da cabeça (m). */
    shoulder: number;
    height: number;
    width: number;
    /** Pata da frente: do ombro ao carpo, e do carpo ao chão. Pata de trás: do quadril ao jarrete, e daí ao chão. */
    foreUpper: number;
    foreLower: number;
    hindUpper: number;
    hindLower: number;
  };
  bones: { name: string; parent: string | null; position: number[] }[];
}

export interface AnimalSpecies {
  skeleton: AnimalSkeleton;
  /** Triângulos do modelo (os testes cobram). */
  budget: number;
  /** Grupos no mapa de Minasoko e animais por grupo. */
  herds: number;
  herdSize: number;
  /** Onde mora: distância até a construção mais próxima (m) e árvores num raio de 10 m. */
  sites: [number, number];
  trees: [number, number];
  /** Ladeira mais forte que sobe (graus) e água mais funda em que pisa (m). */
  slope: number;
  wade: number;
  /** Velocidade andando e fugindo (m/s), e quanto vira por segundo (rad). */
  walk: number;
  run: number;
  turn: number;
  /** Metros por ciclo de passada, andando e correndo; a corrida abre as patas em `runSwing` graus. */
  strideWalk: number;
  strideRun: number;
  runSwing: number;
  /** Como corre: a galope (patas de trás juntas, depois as da frente) ou a trote (em diagonal). */
  runGait: 'gallop' | 'trot';
  /** A que distância da Nagi levanta a cabeça, a que distância foge e a que distância sossega (m). */
  alert: number;
  scare: number;
  calm: number;
  /** Raio do território do grupo (m) e quanto os animais se espalham dentro dele (m). */
  roam: number;
  spread: number;
  /** Segundos pastando (ou fuçando) antes de mudar de lugar. */
  graze: [number, number];
  /** Pescoço e cabeça quando come do chão, e pescoço esticado na corrida (graus; positivo = para baixo). */
  grazeNeck: number;
  grazeHead: number;
  runNeck: number;
  /** Quanto a cauda levanta na fuga (graus). */
  tailUp: number;
}

export const ANIMAL_SPECIES = {
  /** Cervo: em pequenos grupos nos campos e na beira da mata; pasta e foge aos saltos, de cauda erguida. */
  deer: {
    skeleton: deerSkeleton as AnimalSkeleton,
    budget: 1200,
    herds: 3,
    herdSize: 3,
    sites: [30, 999],
    trees: [1, 4],
    slope: 24,
    wade: 0.12,
    walk: 1.15,
    run: 9,
    turn: 2.6,
    strideWalk: 1.15,
    strideRun: 3.4,
    runSwing: 40,
    runGait: 'gallop',
    alert: 26,
    scare: 16,
    calm: 36,
    roam: 26,
    spread: 6,
    graze: [7, 18],
    grazeNeck: 112,
    grazeHead: -38,
    runNeck: 22,
    tailUp: 75,
  },
  /** Raposa: sozinha, na mata perto dos caminhos; esquiva, some assim que vê a Nagi. */
  fox: {
    skeleton: foxSkeleton as AnimalSkeleton,
    budget: 1200,
    herds: 2,
    herdSize: 1,
    sites: [18, 70],
    trees: [1, 7],
    slope: 28,
    wade: 0.06,
    walk: 1.3,
    run: 8,
    turn: 3.4,
    strideWalk: 0.5,
    strideRun: 1.5,
    runSwing: 40,
    runGait: 'gallop',
    alert: 24,
    scare: 15,
    calm: 34,
    roam: 30,
    spread: 9,
    graze: [3, 8],
    grazeNeck: 34,
    grazeHead: 14,
    runNeck: 12,
    tailUp: 28,
  },
  /** Tanuki: aos pares, rondando a vila; anda devagar e foge trotando. */
  tanuki: {
    skeleton: tanukiSkeleton as AnimalSkeleton,
    budget: 1200,
    herds: 2,
    herdSize: 2,
    sites: [6, 30],
    trees: [0, 7],
    slope: 22,
    wade: 0.05,
    walk: 0.75,
    run: 4.2,
    turn: 3,
    strideWalk: 0.3,
    strideRun: 0.9,
    runSwing: 34,
    runGait: 'trot',
    alert: 12,
    scare: 7,
    calm: 18,
    roam: 16,
    spread: 3,
    graze: [4, 11],
    grazeNeck: 26,
    grazeHead: 16,
    runNeck: 6,
    tailUp: 10,
  },
  /** Javali: nas colinas e na mata fechada, fuçando o chão; por enquanto só foge. */
  boar: {
    skeleton: boarSkeleton as AnimalSkeleton,
    budget: 1200,
    herds: 2,
    herdSize: 2,
    sites: [35, 999],
    trees: [3, 99],
    slope: 28,
    wade: 0.15,
    walk: 1,
    run: 7,
    turn: 2.2,
    strideWalk: 0.75,
    strideRun: 1.9,
    runSwing: 34,
    runGait: 'gallop',
    alert: 18,
    scare: 11,
    calm: 28,
    roam: 22,
    spread: 4,
    graze: [8, 20],
    grazeNeck: 20,
    grazeHead: 14,
    runNeck: 4,
    tailUp: 60,
  },
} as const satisfies Record<string, AnimalSpecies>;

export type AnimalSpeciesId = keyof typeof ANIMAL_SPECIES;
export const ANIMAL_SPECIES_IDS = Object.keys(ANIMAL_SPECIES) as AnimalSpeciesId[];

export function animalModelUrl(species: AnimalSpeciesId): string {
  return `/assets/models/animal-${species}.glb`;
}

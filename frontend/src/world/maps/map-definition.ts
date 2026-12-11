import type * as THREE from 'three';
import type { Score } from '../../core/generative-music';
import type { DistantBackdropOptions } from '../../render/distant-backdrop';
import type { RetroWaterOptions } from '../../render/retro-water';
import type { AnimalWorld } from '../../wildlife/animals';
import type { EnemyWorld } from '../../enemies/enemy-plan';
import type { VillagerPostDef } from '../../villagers/villager-plan';
import type { BirdWorld } from '../../wildlife/birds';
import type { ScatterOptions } from '../forest';
import type { GrassScatterOptions } from '../grass';
import type { RockScatterOptions } from '../rocks';
import type { GroundLook } from '../terrain-mesh';
import type { HeightFn } from '../terrain';
import type { Site } from '../village-layout';

/** A luz do mundo numa hora do dia. Céu, névoa, água, sol e pano de fundo mudam juntos. */
export interface Mood {
  fog: string;
  zenith: string;
  cloud: string;
  sunDisc: string;
  /** O que a água reflete: um tom entre o horizonte e o alto do céu. */
  reflection: string;
  /** De onde vem a luz (do chão para o céu). */
  sunDir: THREE.Vector3;
  sunColor: string;
  sunIntensity: number;
  ambientSky: string;
  ambientGround: string;
  ambientIntensity: number;
  /** Tinge o pano de fundo, que já vem pintado com a névoa do dia. */
  backdrop: string;
  cloudiness: number;
}

/** Uma água do mapa: mar, lago, fonte. */
export interface WaterBody {
  name: string;
  /** Altura da superfície parada (m). */
  level: number;
  /** De onde a água se espalha: ela cobre o chão abaixo do nível ligado a este ponto. */
  source: { x: number; z: number };
  /** Cores e ondas. O reflexo do céu vem da luz do mapa. */
  look: Omit<RetroWaterOptions, 'level' | 'mask' | 'sky'>;
  /** Margem de lama no chão em volta (lagos). */
  muddy?: boolean;
  /**
   * Brilho próprio (lava): esta cor entra no lugar do reflexo do céu e não muda com a hora do dia.
   */
  glow?: string;
  /** Mar aberto: a água continua para fora do mapa. */
  open?: boolean;
  /**
   * Este ponto do mapa pertence a esta água? Só é consultado onde o chão está abaixo do nível.
   * Sem isto, vale o alcance da inundação a partir de `source`.
   */
  covers?: (x: number, z: number) => boolean;
}

/** Uma passagem para outro mapa: um torii na borda. */
export interface Gate {
  id: string;
  /** Nome do terreno (em `sites`) onde fica o torii. A frente do terreno olha para dentro do mapa. */
  site: string;
  /** Para onde leva: o mapa e o portão de chegada lá. */
  to: { map: string; gate: string };
}

export type Element = 'water' | 'earth' | 'fire';

/**
 * Tudo o que diferencia um mapa de outro. O WorldLevel monta o mundo a partir disto; nada aqui
 * toca na cena, na física ou em arquivos.
 */
export interface MapDefinition {
  id: string;
  name: string;
  kanji: string;
  element: Element;
  /** Lado do mapa (m) e células por lado. */
  size: number;
  cells: number;
  /** Altura do chão em (x, z), já com os terrenos das construções nivelados. */
  heightAt: HeightFn;
  /** Altura do chão nivelado de um terreno. */
  siteHeight: (site: Site) => number;
  sites: Site[];
  /**
   * Caminhos de terra do mapa: 0 = grama, 1 = miolo do caminho. Sem isto, valem as trilhas de
   * ruído (ground-cover.ts).
   */
  trailAt?: (x: number, z: number) => number;
  /** A Nagi nasce no ponto mais plano perto daqui. */
  spawnNear: { x: number; z: number };
  /** Clareiras a mais (além do nascimento e dos terrenos), onde não nasce árvore. */
  clearings: { x: number; z: number; radius: number }[];
  /** Nível de referência para praia, areia e linha das árvores. */
  seaLevel: number;
  /** Na ordem em que são consultadas: a água mais alta primeiro. */
  waters: WaterBody[];
  fog: { near: number; far: number };
  mood: { day: Mood; dusk: Mood };
  gates: Gate[];
  /** O que este mapa tem de diferente no chão, nas árvores, no horizonte, na música e no vento. */
  ground?: GroundLook;
  trees?: Pick<ScatterOptions, 'density' | 'coastal' | 'treeline' | 'salt' | 'species' | 'local'>;
  /** Pedras: quantidade e sorteio. Sem isto, as de Minasoko. */
  rocks?: Pick<RockScatterOptions, 'density' | 'salt'>;
  /** Grama e capim alto: quantidade e sorteio. A cor segue `ground.tint`. */
  grass?: Pick<GrassScatterOptions, 'density' | 'tall' | 'salt'>;
  /** Pássaros: bandos de cada espécie. Sem isto, os de Minasoko. */
  birds?: Pick<BirdWorld, 'flocks' | 'salt'>;
  /** Animais: grupos de cada espécie. Sem isto, os de Minasoko. */
  animals?: Pick<AnimalWorld, 'herds' | 'salt'>;
  /** Quantos inimigos de cada tipo, no máximo (sem isto, os de Minasoko). */
  enemies?: Pick<EnemyWorld, 'counts' | 'salt' | 'avoid'>;
  /** Os aldeões e o que cada um faz (sem isto, o mapa não tem gente). */
  villagers?: VillagerPostDef[];
  backdrop?: Omit<DistantBackdropOptions, 'haze' | 'sunDir'>;
  score?: Score;
  /** Força do som do vento (0 a 1). */
  wind?: number;
}

import type { BipedStyle } from '../characters/biped-pose';
import { modelUrl, type FigureSkeleton } from '../characters/figure';
import funayurei from '../data/funayurei-skeleton.json';
import kawauso from '../data/kawauso-skeleton.json';
import soldier from '../data/kurozumi-soldier-skeleton.json';
import nureOnna from '../data/nure-onna-skeleton.json';

export const ENEMY_KIND_IDS = ['kawauso', 'kurozumi-soldier', 'funayurei', 'nure-onna'] as const;
export type EnemyKindId = (typeof ENEMY_KIND_IDS)[number];

/**
 * Como cada um se move:
 *   walker   anda no chão, por uma ronda de pontos, ou fica de sentinela num posto
 *   floater  paira sobre a água funda, à deriva em volta de um ponto
 *   serpent  fica na beira d'água, com o tronco erguido e o corpo de serpente ondulando
 */
export type EnemyMover = 'walker' | 'floater' | 'serpent';

export interface EnemyKind {
  id: EnemyKindId;
  mover: EnemyMover;
  skeleton: FigureSkeleton;
  style: BipedStyle;
  /** Passo de ronda (m/s). */
  speed: number;
  /** Até onde a cabeça vira quando ele olha em volta (graus). */
  glance: number;
  /** Leva uma arma na mão direita: esse braço não balança. */
  armed: boolean;
  /** Orçamento de triângulos do modelo (mínimo, máximo). */
  budget: [number, number];
}

const kind = (id: EnemyKindId, mover: EnemyMover, skeleton: unknown, rest: Omit<EnemyKind, 'id' | 'mover' | 'skeleton' | 'budget'>): EnemyKind => ({
  id,
  mover,
  skeleton: skeleton as FigureSkeleton,
  budget: [1500, 2500],
  ...rest,
});

export const ENEMY_KINDS: Record<EnemyKindId, EnemyKind> = {
  // Ninja do daimyo: passo leve e baixo, braços quase parados, olha muito em volta
  kawauso: kind('kawauso', 'walker', kawauso, { style: { stride: 1.35, knee: 48, arms: 14, waddle: 1.2, elbow: 12 }, speed: 1.45, glance: 70, armed: false }),
  // Soldado de lança: passo pesado e marcado, lança em pé na mão direita
  'kurozumi-soldier': kind('kurozumi-soldier', 'walker', soldier, { style: { stride: 1.25, knee: 42, arms: 20, waddle: 2.2, elbow: 8 }, speed: 1.15, glance: 50, armed: true }),
  funayurei: kind('funayurei', 'floater', funayurei, { style: { stride: 1, knee: 0, arms: 0, waddle: 0, elbow: 0 }, speed: 0.55, glance: 35, armed: true }),
  'nure-onna': kind('nure-onna', 'serpent', nureOnna, { style: { stride: 1, knee: 0, arms: 0, waddle: 0, elbow: 10 }, speed: 0, glance: 60, armed: false }),
};

export function enemyModelUrl(id: EnemyKindId): string {
  return modelUrl(id);
}

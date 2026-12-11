import type { BipedStyle } from '../characters/biped-pose';
import { modelUrl, type FigureSkeleton } from '../characters/figure';
import man from '../data/villager-man-skeleton.json';
import woman from '../data/villager-woman-skeleton.json';

export const VILLAGER_KIND_IDS = ['villager-man', 'villager-woman'] as const;
export type VillagerKindId = (typeof VILLAGER_KIND_IDS)[number];

export interface VillagerKind {
  id: VillagerKindId;
  skeleton: FigureSkeleton;
  style: BipedStyle;
  /** Passo de quem não tem pressa (m/s). */
  speed: number;
  /** Orçamento de triângulos do modelo (mínimo, máximo). */
  budget: [number, number];
}

export const VILLAGER_KINDS: Record<VillagerKindId, VillagerKind> = {
  // Lavrador: passo largo e solto, braços balançando
  'villager-man': { id: 'villager-man', skeleton: man as FigureSkeleton, style: { stride: 1.22, knee: 40, arms: 22, waddle: 1.8, elbow: 10 }, speed: 1.05, budget: [1500, 2500] },
  // Aldeã: passo curto (o kosode prende os joelhos), braços quase parados
  'villager-woman': { id: 'villager-woman', skeleton: woman as FigureSkeleton, style: { stride: 0.95, knee: 30, arms: 12, waddle: 1.4, elbow: 14 }, speed: 0.9, budget: [1500, 2500] },
};

/**
 * Tons de roupa: a mesma textura multiplicada por uma cor quase branca (pano mais novo, desbotado
 * de sol, puxado para o azul), para dois aldeões do mesmo modelo não saírem iguais.
 */
export const VILLAGER_TINTS = ['#ffffff', '#efe3cf', '#d6dde6', '#e4e3d2'] as const;

export function villagerModelUrl(id: VillagerKindId): string {
  return modelUrl(id);
}

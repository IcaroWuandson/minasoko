import type { MapDefinition } from './map-definition';
import { MINASOKO } from './minasoko';

export type { Element, MapDefinition, Mood, WaterBody } from './map-definition';

/** Todos os mapas do jogo, pelo id. */
export const MAPS: Record<string, MapDefinition> = {
  [MINASOKO.id]: MINASOKO,
};

/** Onde o jogo começa e onde fica a tela de início. */
export const HOME_MAP = MINASOKO.id;

/** O mapa com este id; um id desconhecido (ou nenhum) dá o mapa inicial. */
export function getMap(id?: string | null): MapDefinition {
  return (id && MAPS[id]) || MAPS[HOME_MAP];
}

import type { MapDefinition } from './map-definition';
import { HOMURA } from './homura';
import { IWANE } from './iwane';
import { MINASOKO } from './minasoko';

export type { Element, Gate, MapDefinition, Mood, WaterBody } from './map-definition';

/** Todos os mapas do jogo, pelo id. */
export const MAPS: Record<string, MapDefinition> = {
  [MINASOKO.id]: MINASOKO,
  [IWANE.id]: IWANE,
  [HOMURA.id]: HOMURA,
};

/** Onde o jogo começa e onde fica a tela de início. */
export const HOME_MAP = MINASOKO.id;

/** O mapa com este id; um id desconhecido (ou nenhum) dá o mapa inicial. */
export function getMap(id?: string | null): MapDefinition {
  return (id && MAPS[id]) || MAPS[HOME_MAP];
}

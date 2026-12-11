import type { VillagerPostDef } from '../../villagers/villager-plan';

const HALF = Math.PI / 2;

/**
 * A gente de Minasoko e o que cada um faz. Os pontos são dados dentro do terreno de cada casa
 * (village-layout.ts: x para a direita da fachada, z para a frente), para o aldeão acompanhar a
 * casa se ela mudar de lugar; quem anda pela rua usa pontos do mundo.
 */
export const MINASOKO_VILLAGERS: VillagerPostDef[] = [
  // ---- Vila ----
  // Varre o quintal da casa do norte, entre a fachada e a cerca
  { act: 'sweep', model: 'villager-woman', at: { site: 'casa do norte', x: -3.2, z: 5.1 }, yaw: HALF },
  // Ajeita os feixes no varal de arroz ao lado da mesma casa
  { act: 'tend-rack', model: 'villager-woman', at: { site: 'casa do norte', x: -10.49, z: 3.28 }, yaw: 1.3 + Math.PI },
  // Tira água do poço da praça, com o balde ao lado
  { act: 'draw-water', model: 'villager-woman', at: { site: 'poço', x: 0, z: 1.6 }, yaw: Math.PI, extra: 'bucket' },
  // Leva fardos de arroz do armazém até a carroça da praça
  { act: 'carry', model: 'villager-man', at: { site: 'armazém', x: -6.5, z: 8 }, route: [{ site: 'poço', x: 6.3, z: 0.8 }] },
  // Vai e volta da rua da vila à trilha da casa do norte, com o balde na mão
  { act: 'stroll', model: 'villager-woman', at: { x: 20, z: 21.5 }, route: [{ x: 33, z: 23.3 }, { x: 24.5, z: 15 }, { x: 13, z: 12.5 }], extra: 'bucket' },
  // Capina ao lado do monte de feno da casa da estrada, do lado de fora da cerca
  { act: 'hoe', model: 'villager-man', at: { site: 'casa da estrada', x: -9, z: 6.2 }, yaw: 0.4 },
  // ---- Pescadores ----
  // Remenda a rede estendida no varal
  { act: 'mend-net', model: 'villager-man', at: { site: 'pescadores', x: 4.32, z: 2.67 }, yaw: 0.3 + Math.PI },
  // ---- Margem do lago ----
  // Descansa no banco da frente da casa de chá, vendo quem passa na estrada
  { act: 'sit', model: 'villager-man', at: { site: 'casa de chá', x: -1.95, z: 4.25 }, seat: 0.4 },
  // ---- Pouso do norte ----
  // Varre a frente da hospedaria
  { act: 'sweep', model: 'villager-woman', at: { site: 'hospedaria', x: 2.5, z: 5.3 }, yaw: HALF },
  // Anda pela rua do pouso, de uma ponta à outra
  { act: 'stroll', model: 'villager-man', at: { x: -6, z: -63 }, route: [{ x: 15, z: -64 }, { x: 34, z: -63 }] },
];

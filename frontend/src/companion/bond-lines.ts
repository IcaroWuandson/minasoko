/**
 * As falas da Nagi para o Mogu. Só ela fala: ele responde com gestos e sons (docs/design/characters.md).
 * Cada situação tem algumas variações; quem sorteia é o BondDirector, sem repetir a anterior.
 */
export const BOND_LINES = {
  /** Os dois parados, à toa. */
  idle: ['O que foi?', 'Você nunca viu um lenço?', 'Descansa. Eu vigio.', 'Está me estudando de novo.'],
  /** O prato dele está quase seco. */
  dishDry: ['Seu prato… vamos achar água.', 'Aguenta firme. Tem água por perto.', 'Você está secando. Vem.'],
  /** Ele acabou de encher o prato. */
  dishFull: ['Melhor assim?', 'Pronto. Inteiro de novo.', 'Cheio até a borda.'],
  /** Ela com água pela cintura. */
  wade: ['Não ria. Eu chego lá.', 'Fria. Como você aguenta?', 'Daqui eu não passo.'],
  /** A água funda a devolveu à margem. */
  rescued: ['…Obrigada por não comentar.', 'Nem uma palavra.', 'Um dia você me ensina.'],
  /** Ele apontou um perigo. */
  danger: ['Eu vi.', 'Fica atrás de mim.', 'Quieto. Sem barulho.'],
  /** Ele ficou para trás e reapareceu. */
  reunion: ['Aí está você.', 'Achei que tinha desistido de mim.', 'Não some assim.'],
  /** Depois de ele se curvar de volta e derramar o prato. */
  bow: ['Não precisava se curvar tanto.', 'Lá se foi a sua água.', 'Educado demais para o próprio bem.'],
  /** Ela chama por ele. */
  call: ['Mogu!', 'Mogu, aqui!', 'Vem, Mogu.'],
} as const;

/** Chegando a uma província, pela natureza dela (o elemento do mapa). */
export const ARRIVAL_LINES: Record<string, readonly string[]> = {
  water: ['Em casa, Mogu?', 'Cheiro de rio. Você gosta, eu sei.'],
  earth: ['Terra seca. Fica perto de mim.', 'Aqui a água é pouca. Guarda o prato.'],
  fire: ['Quente demais para um kappa.', 'Cinza no ar. Cobre o prato.'],
};

export type BondLineId = keyof typeof BOND_LINES;

/** Quanto tempo (s) uma fala fica na tela: o bastante para ler, sem demorar. */
export function lineSeconds(text: string): number {
  return Math.min(6, Math.max(2.2, 1.6 + 0.065 * text.length));
}

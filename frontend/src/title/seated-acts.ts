import { cellRandom } from '../core/random';

export interface SeatedActsOptions {
  /** Segundos até o primeiro gesto, contados de quando a tela de início aparece. */
  first?: number;
  /** Intervalo parado entre um gesto e o seguinte: sorteado entre `min` e `max` segundos. */
  min?: number;
  max?: number;
  seed?: number;
}

/**
 * Decide quando a Nagi, sentada na tela de início, faz um gesto e qual. Só a conta: quem toca o
 * gesto é o animador. O relógio só anda enquanto ela está parada e à vista (`busy` = fazendo um
 * gesto, câmera passeando ou já levantando), e o mesmo gesto nunca vem duas vezes seguidas.
 */
export class SeatedActs<T extends string> {
  private readonly first: number;
  private readonly min: number;
  private readonly max: number;
  private readonly seed: number;
  private wait: number;
  private last: T | null = null;
  private count = 0;

  constructor(private readonly gestures: readonly T[], opts: SeatedActsOptions = {}) {
    this.first = opts.first ?? 6;
    this.min = opts.min ?? 9;
    this.max = opts.max ?? 16;
    this.seed = opts.seed ?? 7;
    this.wait = this.first;
  }

  /** Recomeça a contagem (ao entrar na tela de início). */
  reset(): void {
    this.wait = this.first;
    this.last = null;
  }

  /**
   * Devolve o gesto a começar agora, ou null. `prefer`: um gesto que cai bem neste instante
   * (ex.: olhar o lago quando o Mogu aparece); vale se não for repetir o anterior.
   */
  update(dt: number, busy: boolean, prefer: T | null = null): T | null {
    if (busy || this.gestures.length === 0) return null;
    this.wait -= dt;
    if (this.wait > 0) return null;
    this.count++;
    this.wait = this.min + (this.max - this.min) * cellRandom(this.count, 1, this.seed);
    const options = this.gestures.filter((g) => g !== this.last);
    const pool = options.length > 0 ? options : this.gestures;
    const pick = prefer && pool.includes(prefer) ? prefer : pool[Math.floor(cellRandom(this.count, 2, this.seed) * pool.length)];
    this.last = pick;
    return pick;
  }
}

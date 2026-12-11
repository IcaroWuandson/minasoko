/** Em que tela o jogo está. */
export type GameMode = 'title' | 'story' | 'playing' | 'paused' | 'travel';

const ALLOWED: Record<GameMode, readonly GameMode[]> = {
  title: ['playing', 'story'],
  // Abertura: o pergaminho que conta a história antes de o jogo começar
  story: ['playing'],
  playing: ['paused', 'travel'],
  paused: ['playing', 'title'],
  // Viagem entre mapas: a tela escurece, o outro mapa carrega e o jogo volta
  travel: ['playing'],
};

type Listener = (mode: GameMode, previous: GameMode) => void;

/**
 * Máquina de estados do jogo: título → (abertura) → jogando ⇄ pausado → título, e jogando ⇄
 * viajando.
 * Só o estado `playing` lê o input; `title` e `paused` mostram o menu; `story` mostra o
 * pergaminho da abertura e `travel`, só o véu da viagem.
 */
export class GameState {
  private current: GameMode;
  private readonly listeners = new Set<Listener>();

  constructor(initial: GameMode = 'title') {
    this.current = initial;
  }

  get mode(): GameMode {
    return this.current;
  }

  get playing(): boolean {
    return this.current === 'playing';
  }

  /** Troca de estado. Devolve false (e não faz nada) se a transição não existe. */
  set(next: GameMode): boolean {
    if (!ALLOWED[this.current].includes(next)) return false;
    const previous = this.current;
    this.current = next;
    for (const fn of this.listeners) fn(next, previous);
    return true;
  }

  onChange(fn: Listener): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }
}

/** Em que tela o jogo está. */
export type GameMode = 'title' | 'playing' | 'paused';

const ALLOWED: Record<GameMode, readonly GameMode[]> = {
  title: ['playing'],
  playing: ['paused'],
  paused: ['playing', 'title'],
};

type Listener = (mode: GameMode, previous: GameMode) => void;

/**
 * Máquina de estados do jogo: título → jogando ⇄ pausado → título.
 * Só o estado `playing` avança o mundo; os outros dois mostram o menu.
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

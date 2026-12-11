/** Navegação do menu: comandos abstratos, foco numa lista, pilha de telas e leitura do controle. */
export type NavCommand = 'up' | 'down' | 'left' | 'right' | 'prev' | 'next' | 'confirm' | 'back' | 'close';

/** Foco numa lista: sobe e desce dando a volta. */
export class FocusList {
  private current = 0;

  constructor(private size = 0) {}

  get index(): number {
    return this.current;
  }

  get count(): number {
    return this.size;
  }

  /** Muda o tamanho da lista mantendo o foco dentro dela. */
  resize(count: number): void {
    this.size = Math.max(0, count);
    this.current = this.size === 0 ? 0 : Math.min(this.current, this.size - 1);
  }

  set(index: number): void {
    if (index >= 0 && index < this.size) this.current = index;
  }

  move(delta: number): void {
    if (this.size === 0) return;
    this.current = (((this.current + delta) % this.size) + this.size) % this.size;
  }
}

/** Pilha de telas: a de baixo é a raiz e nunca sai. */
export class ScreenStack<T> {
  private items: T[];

  constructor(root: T) {
    this.items = [root];
  }

  get top(): T {
    return this.items[this.items.length - 1];
  }

  get depth(): number {
    return this.items.length;
  }

  push(screen: T): void {
    this.items.push(screen);
  }

  /** Volta uma tela. Devolve false se já estava na raiz (aí "voltar" quer dizer sair do menu). */
  pop(): boolean {
    if (this.items.length <= 1) return false;
    this.items.pop();
    return true;
  }

  reset(root: T): void {
    this.items = [root];
  }
}

/** Tecla → comando do menu. `closeKeys`: as teclas de pausa e mapa escolhidas pelo jogador. */
export function keyCommand(code: string, closeKeys: readonly string[] = []): NavCommand | null {
  // Primeiro as do jogador: se ele pôs a pausa numa tecla de navegação, vale a pausa
  if (closeKeys.includes(code)) return 'close';
  switch (code) {
    case 'ArrowUp':
    case 'KeyW':
      return 'up';
    case 'ArrowDown':
    case 'KeyS':
      return 'down';
    case 'ArrowLeft':
    case 'KeyA':
      return 'left';
    case 'ArrowRight':
    case 'KeyD':
      return 'right';
    case 'KeyQ':
      return 'prev';
    case 'KeyE':
      return 'next';
    case 'Enter':
    case 'NumpadEnter':
    case 'Space':
      return 'confirm';
    case 'Escape':
    case 'Backspace':
      return 'back';
  }
  return null;
}

/** O que o leitor precisa de um controle (um `Gamepad` serve). */
export interface PadSnapshot {
  readonly buttons: readonly { readonly pressed: boolean }[];
  readonly axes: readonly number[];
}

// Layout padrão: 0=A 1=B 4=LB 5=RB 8=Back 9=Start 12-15=direcional
const PAD_BUTTONS: Partial<Record<number, NavCommand>> = {
  0: 'confirm',
  1: 'back',
  4: 'prev',
  5: 'next',
  8: 'close',
  9: 'close',
};
const REPEAT_DELAY = 0.4; // segurar a direção: espera isto...
const REPEAT_RATE = 0.13; // ...e depois repete a cada tanto
const STICK_THRESHOLD = 0.55;

type Direction = 'up' | 'down' | 'left' | 'right';

/**
 * Lê o controle para o menu: botões valem no aperto, direções repetem enquanto seguradas.
 * Sem DOM nem relógio próprio: recebe o estado e o tempo que passou.
 */
export class PadNavigator {
  private prev: boolean[] = [];
  private held: Direction | null = null;
  private wait = 0;

  /**
   * Chamar ao abrir o menu: o que já está apertado (o Start que pausou, uma direção) não conta
   * como aperto novo; só vale depois de soltar.
   */
  reset(pad: PadSnapshot | null): void {
    this.prev = pad ? pad.buttons.map((b) => b.pressed) : [];
    this.held = pad ? this.direction(pad) : null;
    this.wait = Infinity;
  }

  poll(pad: PadSnapshot | null, dt: number): NavCommand[] {
    if (!pad) {
      this.prev = [];
      this.held = null;
      return [];
    }
    const out: NavCommand[] = [];
    pad.buttons.forEach((b, i) => {
      const cmd = PAD_BUTTONS[i];
      if (cmd && b.pressed && !(this.prev[i] ?? false)) out.push(cmd);
      this.prev[i] = b.pressed;
    });

    const dir = this.direction(pad);
    if (dir !== this.held) {
      this.held = dir;
      this.wait = REPEAT_DELAY;
      if (dir) out.push(dir);
    } else if (dir) {
      this.wait -= dt;
      if (this.wait <= 0) {
        this.wait = REPEAT_RATE;
        out.push(dir);
      }
    }
    return out;
  }

  private direction(pad: PadSnapshot): Direction | null {
    const x = pad.axes[0] ?? 0;
    const y = pad.axes[1] ?? 0;
    if (pad.buttons[12]?.pressed || y < -STICK_THRESHOLD) return 'up';
    if (pad.buttons[13]?.pressed || y > STICK_THRESHOLD) return 'down';
    if (pad.buttons[14]?.pressed || x < -STICK_THRESHOLD) return 'left';
    if (pad.buttons[15]?.pressed || x > STICK_THRESHOLD) return 'right';
    return null;
  }
}

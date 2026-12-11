/**
 * Entrada unificada: teclado + mouse (pointer lock) + Gamepad API.
 * Ações "de toque" (pular, atacar...) ficam num buffer curto e são consumidas
 * pelo passo fixo, então nenhum aperto se perde entre frames.
 */
import type { BindAction, Bindings } from '../data/bindings';
import type { SettingsStore } from './settings';

export type Action = 'jump' | 'attack' | 'roll' | 'lockOn' | 'interact' | 'crouch' | 'pause' | 'map' | 'debug';

/** Ações de toque; as outras da tabela de comandos (mover, correr, andar) valem enquanto seguradas. */
const TAP_ACTIONS: ReadonlySet<string> = new Set<Action>(['jump', 'attack', 'roll', 'lockOn', 'interact', 'crouch', 'pause', 'map', 'debug']);

// Layout padrão (Xbox): 0=A 1=B 2=X 3=Y 4=LB 5=RB 8=Back 9=Start
const PAD_ACTIONS: Partial<Record<number, Action>> = {
  0: 'jump',
  2: 'attack',
  1: 'roll',
  4: 'lockOn',
  3: 'interact',
  11: 'crouch', // analógico direito pressionado
  8: 'map',
  9: 'pause',
};

const MOUSE_LOOK = 0.0025; // radianos por pixel, antes da sensibilidade
const BUFFER_TIME = 0.15; // segundos que um aperto fica válido
const DEADZONE = 0.18;

export class Input {
  readonly move = { x: 0, y: 0 }; // x = direita, y = frente
  readonly look = { x: 0, y: 0 }; // delta acumulado desde o último consumeLook()
  sprint = false;
  /** Andar devagar (Alt segurado). No controle, é a inclinação do analógico que decide. */
  walk = false;
  /** Botão de pulo segurado: soltar cedo dá um pulo mais baixo. */
  jumpHeld = false;
  usingGamepad = false;

  private keys = new Set<string>();
  private buffered = new Map<Action, number>();
  private padPrev: boolean[] = [];
  private time = 0;
  private enabled = true;
  private bindings: Bindings;
  private keyActions = new Map<string, BindAction>();

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly settings: SettingsStore,
  ) {
    this.bindings = settings.value.bindings;
    this.readBindings();
    settings.subscribe(() => this.readBindings());

    window.addEventListener('keydown', (e) => {
      if (!this.enabled || e.repeat) return;
      this.keys.add(e.code);
      const a = this.keyActions.get(e.code);
      if (a && TAP_ACTIONS.has(a)) this.press(a as Action);
      this.usingGamepad = false;
      // Alt sozinho abriria o menu do navegador em alguns sistemas
      if (e.code === 'Space' || e.code === 'AltLeft' || e.code === 'AltRight') e.preventDefault();
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.code));
    window.addEventListener('blur', () => this.keys.clear());

    canvas.addEventListener('click', () => {
      if (this.enabled && !this.pointerLocked) this.lockPointer();
    });
    canvas.addEventListener('mousedown', (e) => {
      if (!this.enabled || !this.pointerLocked) return;
      if (e.button === 0) this.press('attack');
      if (e.button === 2) this.press('lockOn');
    });
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    window.addEventListener('mousemove', (e) => {
      if (!this.enabled || !this.pointerLocked) return;
      const k = MOUSE_LOOK * this.settings.value.camera.mouseSensitivity;
      this.look.x += e.movementX * k;
      this.look.y += e.movementY * k;
      this.usingGamepad = false;
    });
  }

  /**
   * Com o menu aberto o jogo não lê nada: teclas, toques guardados e câmera são zerados,
   * para nada "vazar" para a Nagi quando o jogo voltar.
   */
  setEnabled(enabled: boolean): void {
    if (this.enabled === enabled) return;
    this.enabled = enabled;
    this.keys.clear();
    this.buffered.clear();
    this.look.x = 0;
    this.look.y = 0;
    this.move.x = 0;
    this.move.y = 0;
    this.sprint = false;
    this.walk = false;
    this.jumpHeld = false;
  }

  /** Pede o mouse para a câmera. O navegador pode recusar (ex.: logo depois de um Esc); aí vale o próximo clique. */
  lockPointer(): void {
    try {
      const request = this.canvas.requestPointerLock() as Promise<void> | undefined;
      request?.catch?.(() => {});
    } catch {
      // Navegadores antigos lançam em vez de rejeitar
    }
  }

  get pointerLocked(): boolean {
    return document.pointerLockElement === this.canvas;
  }

  /** Chamar uma vez por frame de render. */
  poll(frameDt: number): void {
    this.time += frameDt;
    const pad = navigator.getGamepads?.().find((p) => p && p.connected);
    if (!this.enabled) {
      // Só acompanha os botões, para um botão segurado no menu não virar um toque ao voltar
      pad?.buttons.forEach((b, i) => (this.padPrev[i] = b.pressed));
      return;
    }

    // Teclado (as setas sempre movem, além das teclas escolhidas)
    const b = this.bindings;
    let mx = 0;
    let my = 0;
    if (this.keys.has(b.moveForward) || this.keys.has('ArrowUp')) my += 1;
    if (this.keys.has(b.moveBack) || this.keys.has('ArrowDown')) my -= 1;
    if (this.keys.has(b.moveRight) || this.keys.has('ArrowRight')) mx += 1;
    if (this.keys.has(b.moveLeft) || this.keys.has('ArrowLeft')) mx -= 1;
    const len = Math.hypot(mx, my);
    if (len > 1) {
      mx /= len;
      my /= len;
    }
    let sprint = this.keys.has(b.sprint);
    let jumpHeld = this.keys.has(b.jump);
    const walk = this.keys.has(b.walk);

    // Gamepad (o primeiro conectado)
    if (pad) {
      const stick = this.settings.value.camera.stickSensitivity;
      const [lx, ly] = radialDeadzone(pad.axes[0] ?? 0, pad.axes[1] ?? 0);
      const [rx, ry] = radialDeadzone(pad.axes[2] ?? 0, pad.axes[3] ?? 0);
      if (lx || ly || rx || ry) this.usingGamepad = true;
      if (this.usingGamepad) {
        mx = lx;
        my = -ly;
        this.look.x += rx * 2.6 * stick * frameDt;
        this.look.y += ry * 2.0 * stick * frameDt;
        sprint = sprint || !!pad.buttons[10]?.pressed || !!pad.buttons[5]?.pressed;
        jumpHeld = jumpHeld || !!pad.buttons[0]?.pressed;
      }
      pad.buttons.forEach((button, i) => {
        const was = this.padPrev[i] ?? false;
        if (button.pressed && !was) {
          this.usingGamepad = true;
          const a = PAD_ACTIONS[i];
          if (a) this.press(a);
        }
        this.padPrev[i] = button.pressed;
      });
    }

    this.move.x = mx;
    this.move.y = my;
    this.sprint = sprint;
    this.walk = walk;
    this.jumpHeld = jumpHeld;
  }

  /** Retorna true (uma única vez) se a ação foi apertada há pouco. */
  consume(action: Action): boolean {
    const t = this.buffered.get(action);
    if (t === undefined) return false;
    this.buffered.delete(action);
    return this.time - t <= BUFFER_TIME;
  }

  consumeLook(): { x: number; y: number } {
    const d = { x: this.look.x, y: this.look.y };
    this.look.x = 0;
    this.look.y = 0;
    return d;
  }

  private press(a: Action): void {
    this.buffered.set(a, this.time);
  }

  private readBindings(): void {
    this.bindings = this.settings.value.bindings;
    this.keyActions = new Map((Object.entries(this.bindings) as [BindAction, string][]).map(([action, code]) => [code, action]));
  }
}

/**
 * Zona morta radial: age sobre o comprimento do vetor, não sobre cada eixo, então a direção
 * não "gruda" nos eixos. A magnitude resultante vai de 0 a 1.
 */
function radialDeadzone(x: number, y: number): [number, number] {
  const len = Math.hypot(x, y);
  if (len < DEADZONE) return [0, 0];
  const scaled = Math.min(1, (len - DEADZONE) / (1 - DEADZONE));
  return [(x / len) * scaled, (y / len) * scaled];
}

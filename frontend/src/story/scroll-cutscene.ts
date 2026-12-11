import './scroll-cutscene.css';
import { paintPanel } from './panel-art';
import type { StoryPanel } from './intro-script';
import { StoryDirector } from './story-director';

export interface ScrollCutsceneOptions {
  panels: readonly StoryPanel[];
  text: { label: string; next: string; skip: string; hint: string; numerals: readonly string[] };
  /** Sem deslize na pintura e com as entradas e saídas encurtadas. */
  reducedMotion?: boolean;
  /** Sons de virar o painel e de pular (o MenuSounds serve). */
  sounds?: { play(sound: 'move' | 'confirm' | 'back'): void };
}

/** Tempo mínimo entre dois avanços (ms): um clique duplo não engole uma linha. */
const ADVANCE_GAP = 260;

/**
 * A abertura em pergaminho: uma pintura por painel e o texto do narrador entrando linha por
 * linha. Clique, Enter, Espaço ou o botão de confirmar do controle avançam; Esc, o botão "Pular"
 * ou o Start do controle levam ao fim. `play()` resolve quando a tela já voltou ao jogo.
 */
export class ScrollCutscene {
  private readonly root = document.createElement('div');
  private readonly arts: HTMLCanvasElement[];
  private readonly lines = document.createElement('div');
  private readonly count = document.createElement('span');
  private readonly skipButton = document.createElement('button');
  private readonly director: StoryDirector;
  private readonly painted = new Set<number>();
  private readonly fade: number;
  private resolve: (() => void) | null = null;
  private lastAdvance = 0;
  private padHeld = true;
  private frame = 0;

  constructor(
    ui: HTMLElement,
    private readonly opts: ScrollCutsceneOptions,
  ) {
    this.director = new StoryDirector(opts.panels);
    this.fade = opts.reducedMotion ? 150 : 800;

    this.root.className = 'story';
    this.root.setAttribute('role', 'dialog');
    this.root.setAttribute('aria-label', opts.text.label);
    this.root.hidden = true;

    const scroll = document.createElement('div');
    scroll.className = 'story-scroll';
    const frame = document.createElement('div');
    frame.className = 'story-frame';
    this.arts = opts.panels.map((panel) => {
      const canvas = document.createElement('canvas');
      canvas.className = 'story-art';
      canvas.setAttribute('role', 'img');
      canvas.setAttribute('aria-label', panel.alt);
      frame.append(canvas);
      return canvas;
    });
    const text = document.createElement('div');
    text.className = 'story-text';
    this.lines.setAttribute('aria-live', 'polite');
    this.count.className = 'story-count';
    this.count.setAttribute('aria-hidden', 'true');
    text.append(this.lines, this.count);
    scroll.append(frame, text);

    const bar = document.createElement('div');
    bar.className = 'story-bar';
    const hint = document.createElement('span');
    hint.className = 'story-hint';
    hint.textContent = opts.text.hint;
    this.skipButton.className = 'story-skip';
    this.skipButton.type = 'button';
    this.skipButton.textContent = opts.text.skip;
    bar.append(hint, this.skipButton);

    this.root.append(scroll, bar);
    ui.append(this.root);

    this.skipButton.addEventListener('click', (e) => {
      e.stopPropagation();
      this.skip();
    });
    this.root.addEventListener('click', () => this.advance());
    window.addEventListener('keydown', this.onKey);
  }

  get playing(): boolean {
    return this.resolve !== null;
  }

  /** Mostra a abertura do começo. A promessa resolve quando ela terminou e saiu da tela. */
  play(): Promise<void> {
    if (this.resolve) return Promise.resolve();
    this.director.reset();
    this.lastAdvance = performance.now();
    this.padHeld = true;
    this.root.hidden = false;
    this.showPanel();
    // A fonte dos kanji das pinturas pode ainda não ter chegado: repinta quando chegar
    void document.fonts?.load('48px "Yuji Syuku"').then(() => {
      this.painted.clear();
      if (this.resolve) this.paint(this.director.index);
    });
    // Um quadro com a tela montada antes de aparecer, para a entrada ser suave
    requestAnimationFrame(() => this.root.classList.add('showing'));
    this.frame = requestAnimationFrame(this.pollPad);
    this.skipButton.focus({ preventScroll: true });
    return new Promise((resolve) => (this.resolve = resolve));
  }

  /** Próxima linha, próximo painel ou fim. */
  advance(): void {
    if (!this.resolve || this.director.done) return;
    const now = performance.now();
    if (now - this.lastAdvance < ADVANCE_GAP) return;
    this.lastAdvance = now;
    const step = this.director.advance();
    if (step === 'end') return this.finish();
    if (step === 'panel') {
      this.opts.sounds?.play('move');
      this.showPanel();
    } else {
      this.showLines();
    }
  }

  /** Direto para o fim. */
  skip(): void {
    if (!this.resolve || this.director.done) return;
    this.opts.sounds?.play('back');
    this.director.skip();
    this.finish();
  }

  private finish(): void {
    cancelAnimationFrame(this.frame);
    this.root.classList.remove('showing');
    const resolve = this.resolve;
    setTimeout(() => {
      this.root.hidden = true;
      this.resolve = null;
      resolve?.();
    }, this.fade);
  }

  private paint(index: number): void {
    if (index < 0 || index >= this.arts.length || this.painted.has(index)) return;
    paintPanel(this.arts[index], this.opts.panels[index].id);
    this.painted.add(index);
  }

  private showPanel(): void {
    const index = this.director.index;
    this.paint(index);
    this.arts.forEach((art, i) => art.classList.toggle('current', i === index));
    this.count.textContent = this.opts.text.numerals[index] ?? String(index + 1);
    this.lines.replaceChildren();
    this.showLines();
    // A próxima pintura fica pronta enquanto o jogador lê esta
    setTimeout(() => this.paint(index + 1), 300);
  }

  private showLines(): void {
    const shown = this.director.shown;
    // Só a linha nova entra na tela; as anteriores ficam, mais apagadas
    for (let i = this.lines.childElementCount; i < shown.length; i++) {
      const p = document.createElement('p');
      p.textContent = shown[i];
      this.lines.append(p);
    }
    [...this.lines.children].forEach((p, i) => p.classList.toggle('old', i < shown.length - 1));
  }

  private readonly onKey = (e: KeyboardEvent): void => {
    if (!this.resolve || e.repeat) return;
    if (e.code === 'Escape') {
      e.preventDefault();
      this.skip();
    } else if (e.code === 'Enter' || e.code === 'NumpadEnter' || e.code === 'Space' || e.code === 'ArrowRight') {
      // No botão "Pular" com foco, Enter e Espaço são do botão
      if (e.target === this.skipButton && e.code !== 'ArrowRight') return;
      e.preventDefault();
      this.advance();
    }
  };

  /** Controle: A (ou cruz) avança; Start ou B (círculo) pula. Só na borda do aperto. */
  private readonly pollPad = (): void => {
    this.frame = requestAnimationFrame(this.pollPad);
    const pad = navigator.getGamepads?.().find((p) => p && p.connected);
    const next = !!pad?.buttons[0]?.pressed;
    const skip = !!pad?.buttons[9]?.pressed || !!pad?.buttons[1]?.pressed;
    if (!this.padHeld) {
      if (skip) this.skip();
      else if (next) this.advance();
    }
    this.padHeld = next || skip;
  };
}

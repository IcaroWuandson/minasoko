import './veil.css';

export interface VeilLabel {
  kanji: string;
  name: string;
  note?: string;
}

/**
 * Véu de viagem: escurece a tela para um mapa sair e outro entrar sem o jogador ver o mundo
 * vazio, e mostra o nome de onde ele está chegando.
 */
export class Veil {
  private readonly root = document.createElement('div');
  private readonly kanji = document.createElement('div');
  private readonly name = document.createElement('div');
  private readonly note = document.createElement('div');
  private readonly fade: number;

  constructor(ui: HTMLElement, reducedMotion = false) {
    this.root.className = 'veil';
    this.root.setAttribute('aria-live', 'polite');
    this.kanji.className = 'veil-kanji';
    this.kanji.setAttribute('aria-hidden', 'true');
    this.name.className = 'veil-name';
    this.note.className = 'veil-note';
    this.root.append(this.kanji, this.name, this.note);
    ui.append(this.root);
    this.fade = reducedMotion ? 150 : 550;
  }

  get covering(): boolean {
    return this.root.classList.contains('covering');
  }

  /** Cobre a tela. A promessa resolve quando ela está toda escura. */
  cover(label?: VeilLabel): Promise<void> {
    this.kanji.textContent = label?.kanji ?? '';
    this.name.textContent = label?.name ?? '';
    this.note.textContent = label?.note ?? '';
    this.root.classList.toggle('labeled', !!label);
    this.root.classList.add('covering');
    return wait(this.fade);
  }

  /** Descobre a tela. A promessa resolve quando o véu sumiu. */
  reveal(): Promise<void> {
    this.root.classList.remove('covering');
    return wait(this.fade);
  }
}

export function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

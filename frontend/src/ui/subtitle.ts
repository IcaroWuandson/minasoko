import './subtitle.css';
import { lineSeconds } from '../companion/bond-lines';

/**
 * Legenda das falas da Nagi: uma linha de pincel na base da tela, que entra, fica o tempo de ser
 * lida e some. O relógio é o do jogo (`update`), então na pausa a fala espera.
 */
export class Subtitle {
  private readonly root = document.createElement('div');
  private readonly line = document.createElement('p');
  private left = 0;
  private enabled = true;

  constructor(ui: HTMLElement) {
    this.root.className = 'subtitle';
    this.root.setAttribute('aria-live', 'polite');
    this.line.className = 'subtitle-line';
    this.root.append(this.line);
    ui.append(this.root);
  }

  /** Mostra uma fala (a anterior sai). */
  show(text: string): void {
    if (!this.enabled) return;
    this.line.textContent = text;
    this.left = lineSeconds(text);
    this.root.classList.add('visible');
  }

  /** Tira a fala da tela (troca de mapa, volta ao título). */
  clear(): void {
    this.left = 0;
    this.root.classList.remove('visible');
  }

  /** Opção do jogador: sem legendas, nada aparece. */
  setEnabled(on: boolean): void {
    this.enabled = on;
    if (!on) this.clear();
  }

  /** Fora do jogo (pausa, título) a legenda se esconde sem perder a fala. */
  setVisible(on: boolean): void {
    this.root.hidden = !on;
  }

  update(dt: number): void {
    if (this.left <= 0) return;
    this.left -= dt;
    if (this.left <= 0) this.root.classList.remove('visible');
  }
}

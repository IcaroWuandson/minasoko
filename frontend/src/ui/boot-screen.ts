import '@fontsource/yuji-syuku/latin-400.css';
import '@fontsource/yuji-syuku/japanese-400.css';
import './boot-screen.css';
import { el } from './screens/screen';
import { text } from './strings';

/**
 * Abertura do jogo: cobre a tela enquanto tudo carrega, com uma pincelada que vai se
 * completando, e some sozinha quando a tela de início está pronta.
 */
export class BootScreen {
  private readonly root = el('div', 'boot');
  private readonly stroke = el('div', 'boot-stroke');
  private readonly status = el('p', 'boot-status');

  constructor(parent: HTMLElement) {
    const name = el('h1', 'boot-title', text.gameTitle);
    const track = el('div', 'boot-track');
    track.append(this.stroke);
    this.root.append(el('div', 'seal boot-seal', text.gameKanji), name, track, this.status);
    this.root.setAttribute('role', 'status');
    this.setProgress(0, text.boot.loading);
    parent.append(this.root);
  }

  /** `fraction` de 0 a 1: quanto da pincelada já foi pintado. */
  setProgress(fraction: number, label: string): void {
    this.stroke.style.setProperty('--done', `${Math.round(Math.min(1, Math.max(0, fraction)) * 100)}%`);
    this.status.textContent = label;
  }

  /** Tudo carregado: a abertura esmaece e dá lugar à tela de início. */
  finish(): void {
    this.setProgress(1, '');
    this.root.classList.add('leaving');
    // Some junto com o fim do esmaecer do CSS
    setTimeout(() => this.root.remove(), 900);
  }

  /** Tira a abertura na hora (ex.: o carregamento falhou e o erro precisa aparecer). */
  remove(): void {
    this.root.remove();
  }
}

import type { NavCommand } from '../menu-nav';

/** Uma tela dentro do rolo do menu. */
export interface MenuScreen {
  readonly title: string;
  readonly kanji: string;
  /** Linha de ajuda no rodapé. */
  readonly hint: string;
  readonly el: HTMLElement;
  /** A tela acabou de aparecer (ou voltou a ser a de cima). */
  open?(): void;
  close?(): void;
  /** Devolve true se usou o comando. Um `back` não usado fecha a tela. */
  command(cmd: NavCommand): boolean;
  /** Tecla crua, antes de virar comando (a troca de teclas usa). True = a tela ficou com ela. */
  rawKey?(e: KeyboardEvent): boolean;
}

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', textContent = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (textContent) node.textContent = textContent;
  return node;
}

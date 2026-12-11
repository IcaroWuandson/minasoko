import { FocusList, type NavCommand } from '../menu-nav';
import { text } from '../strings';
import { el, type MenuScreen } from './screen';

export interface ListItem {
  label: string;
  kanji: string;
  run(): void;
}

/** Lista de opções: a tela raiz da pausa, a do título e as confirmações. */
export class ListScreen implements MenuScreen {
  readonly el = el('div', 'menu-list');
  private readonly focus: FocusList;
  private readonly buttons: HTMLButtonElement[] = [];

  constructor(
    readonly title: string,
    readonly kanji: string,
    private readonly items: ListItem[],
    message = '',
    readonly hint: string = text.hints.list,
  ) {
    this.focus = new FocusList(items.length);
    if (message) this.el.append(el('p', 'menu-message', message));
    const list = el('div', 'menu-items');
    items.forEach((item, i) => {
      const button = el('button', 'menu-item');
      button.type = 'button';
      button.append(el('span', 'seal'), el('span', 'menu-item-label', item.label), el('span', 'menu-item-kanji', item.kanji));
      button.querySelector('.seal')!.textContent = text.sealKanji;
      button.addEventListener('pointermove', () => this.setFocus(i));
      button.addEventListener('click', () => {
        this.setFocus(i);
        item.run();
      });
      this.buttons.push(button);
      list.append(button);
    });
    this.el.append(list);
    this.paint();
  }

  open(): void {
    this.paint();
  }

  /** Põe o foco num item (ex.: voltar sempre para o primeiro ao abrir a pausa). */
  setFocus(index: number): void {
    if (index === this.focus.index) return;
    this.focus.set(index);
    this.paint();
  }

  command(cmd: NavCommand): boolean {
    if (cmd === 'up' || cmd === 'down') {
      this.focus.move(cmd === 'up' ? -1 : 1);
      this.paint();
      return true;
    }
    if (cmd === 'confirm') {
      this.items[this.focus.index]?.run();
      return true;
    }
    return false;
  }

  private paint(): void {
    this.buttons.forEach((b, i) => b.classList.toggle('focused', i === this.focus.index));
  }
}

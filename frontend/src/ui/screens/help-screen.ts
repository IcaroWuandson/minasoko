import type { SettingsStore } from '../../core/settings';
import { labelFor, type BindAction } from '../../data/bindings';
import type { NavCommand } from '../menu-nav';
import { actionLabels, padLabels, text } from '../strings';
import { el, type MenuScreen } from './screen';

const t = text.help;

/** O que aparece na tabela, na ordem em que se aprende a jogar. */
const ROWS: { label: string; actions: BindAction[] }[] = [
  { label: 'Mover', actions: ['moveForward', 'moveLeft', 'moveBack', 'moveRight'] },
  { label: actionLabels.sprint, actions: ['sprint'] },
  { label: actionLabels.walk, actions: ['walk'] },
  { label: actionLabels.jump, actions: ['jump'] },
  { label: actionLabels.attack, actions: ['attack'] },
  { label: actionLabels.roll, actions: ['roll'] },
  { label: actionLabels.crouch, actions: ['crouch'] },
  { label: actionLabels.lockOn, actions: ['lockOn'] },
  { label: actionLabels.interact, actions: ['interact'] },
  { label: actionLabels.map, actions: ['map'] },
  { label: actionLabels.pause, actions: ['pause'] },
];

/** Ajuda: os comandos como estão agora (com as teclas trocadas pelo jogador) e dicas de movimento. */
export class HelpScreen implements MenuScreen {
  readonly title = t.title;
  readonly kanji = t.kanji;
  readonly hint = text.hints.scroll;
  readonly el = el('div', 'help');

  constructor(private readonly store: SettingsStore) {}

  open(): void {
    const bindings = this.store.value.bindings;
    const table = el('div', 'help-table');
    table.append(el('span', 'help-head', t.commands), el('span', 'help-head', t.keyboard), el('span', 'help-head', t.gamepad));
    const addRow = (label: string, keys: string[], pad: string): void => {
      const keyCell = el('span', 'help-keys');
      keys.forEach((k) => keyCell.append(el('kbd', '', k)));
      table.append(el('span', 'help-action', label), keyCell, el('span', 'help-pad', pad));
    };
    for (const row of ROWS) {
      const keys = row.actions.map((a) => labelFor(bindings[a]));
      // A pausa também tem o Esc, que não muda
      if (row.actions[0] === 'pause') keys.push('Esc');
      if (row.actions[0] === 'attack') keys.push('Clique');
      addRow(row.label, keys, padLabels[row.actions[0]]);
    }
    addRow(t.camera, [t.cameraKeyboard], t.cameraPad);

    const tips = el('div', 'help-tips');
    tips.append(el('h3', '', t.tips));
    const list = el('ul');
    t.tipList.forEach((tip) => list.append(el('li', '', tip)));
    tips.append(list);

    this.el.replaceChildren(table, tips);
    this.el.scrollTop = 0;
  }

  command(cmd: NavCommand): boolean {
    if (cmd === 'up' || cmd === 'down') {
      this.el.scrollBy({ top: cmd === 'up' ? -90 : 90, behavior: 'smooth' });
      return true;
    }
    return false;
  }
}

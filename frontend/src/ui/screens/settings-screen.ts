import { SETTINGS_RANGE, type GrassDensity, type Settings, type SettingsSection, type SettingsStore, type ShadowQuality } from '../../core/settings';
import { BIND_ACTIONS, canBind, labelFor, rebind, type BindAction } from '../../data/bindings';
import { FocusList, type NavCommand } from '../menu-nav';
import { actionLabels, text } from '../strings';
import { el, type MenuScreen } from './screen';

const t = text.settings;
const TABS = ['graphics', 'camera', 'audio', 'bindings'] as const;
type Tab = (typeof TABS)[number];

/** Uma linha da tela: sabe se desenhar, reagir a ← → e Enter, e se atualizar quando o valor muda. */
interface Row {
  readonly el: HTMLElement;
  adjust?(direction: -1 | 1): void;
  confirm?(): void;
  sync(): void;
}

const percent = (v: number): string => `${Math.round(v * 100)}%`;
const times = (v: number): string => `${v.toFixed(2).replace('.', ',')}×`;
const degrees = (v: number): string => `${Math.round(v)}°`;

/**
 * Configurações em quatro abas. O foco 0 é a faixa de abas (← → troca de aba); os demais são
 * as linhas da aba. Toda mudança vai direto para a loja, que salva e avisa o jogo.
 */
export class SettingsScreen implements MenuScreen {
  readonly title = t.title;
  readonly kanji = t.kanji;
  readonly hint = text.hints.settings;
  readonly el = el('div', 'settings');

  private readonly tabBar = el('div', 'settings-tabs');
  private readonly body = el('div', 'settings-body');
  private readonly tabButtons: HTMLButtonElement[] = [];
  private readonly focus = new FocusList(1);
  private tab: Tab = 'graphics';
  private rows: Row[] = [];
  /** Ação esperando uma tecla nova, ou null. */
  private capturing: BindAction | null = null;
  private notice = '';

  constructor(private readonly store: SettingsStore) {
    TABS.forEach((tab) => {
      const button = el('button', 'settings-tab', t.tabs[tab]);
      button.type = 'button';
      button.addEventListener('click', () => {
        this.focus.set(0);
        this.selectTab(tab);
      });
      this.tabButtons.push(button);
      this.tabBar.append(button);
    });
    this.el.append(this.tabBar, this.body);
    this.build();
    store.subscribe(() => this.rows.forEach((r) => r.sync()));
  }

  open(): void {
    this.capturing = null;
    this.notice = '';
    this.focus.set(0);
    this.build();
  }

  close(): void {
    this.capturing = null;
  }

  command(cmd: NavCommand): boolean {
    switch (cmd) {
      case 'up':
      case 'down':
        this.focus.move(cmd === 'up' ? -1 : 1);
        this.paint();
        return true;
      case 'prev':
      case 'next':
        this.stepTab(cmd === 'prev' ? -1 : 1);
        return true;
      case 'left':
      case 'right': {
        const direction = cmd === 'left' ? -1 : 1;
        if (this.focus.index === 0) this.stepTab(direction);
        else this.rows[this.focus.index - 1]?.adjust?.(direction);
        return true;
      }
      case 'confirm':
        this.rows[this.focus.index - 1]?.confirm?.();
        return true;
    }
    return false;
  }

  /** Durante a troca de tecla, a próxima tecla apertada é a resposta (Esc desiste). */
  rawKey(e: KeyboardEvent): boolean {
    const action = this.capturing;
    if (!action) return false;
    if (e.code === 'Escape') {
      this.capturing = null;
      this.notice = '';
    } else if (!canBind(e.code)) {
      this.notice = t.reservedKey;
    } else {
      this.capturing = null;
      this.notice = '';
      this.store.update('bindings', rebind(this.store.value.bindings, action, e.code));
    }
    this.rows.forEach((r) => r.sync());
    return true;
  }

  private stepTab(direction: number): void {
    const i = (TABS.indexOf(this.tab) + direction + TABS.length) % TABS.length;
    // As abas têm linhas diferentes: o foco volta para a faixa de abas
    this.focus.set(0);
    this.selectTab(TABS[i]);
  }

  private selectTab(tab: Tab): void {
    if (tab === this.tab) return this.paint();
    this.tab = tab;
    this.capturing = null;
    this.notice = '';
    this.build();
  }

  private build(): void {
    this.rows = this.rowsFor(this.tab);
    this.body.replaceChildren(...this.rows.map((r) => r.el));
    const note = this.tab === 'bindings' ? t.bindingsNote : '';
    if (note) this.body.prepend(el('p', 'settings-note', note));
    this.focus.resize(this.rows.length + 1);
    this.rows.forEach((row, i) => row.el.addEventListener('pointermove', () => this.setFocus(i + 1)));
    this.rows.forEach((r) => r.sync());
    this.paint();
  }

  private setFocus(index: number): void {
    if (index === this.focus.index || this.capturing) return;
    this.focus.set(index);
    this.paint(false);
  }

  private paint(scroll = true): void {
    this.tabButtons.forEach((b, i) => {
      b.classList.toggle('selected', TABS[i] === this.tab);
      b.classList.toggle('focused', TABS[i] === this.tab && this.focus.index === 0);
    });
    this.rows.forEach((row, i) => {
      const focused = i + 1 === this.focus.index;
      row.el.classList.toggle('focused', focused);
      if (focused && scroll) row.el.scrollIntoView({ block: 'nearest' });
    });
    if (this.focus.index === 0 && scroll) this.body.scrollTop = 0;
  }

  private rowsFor(tab: Tab): Row[] {
    switch (tab) {
      case 'graphics':
        return [
          this.range('graphics', 'resolution', t.resolution, times),
          this.choice<ShadowQuality>(
            t.shadows,
            ['off', 'low', 'high'],
            (v) => t.shadowOptions[v],
            (s) => s.graphics.shadows,
            (v) => this.store.update('graphics', { shadows: v }),
          ),
          this.choice<GrassDensity>(
            t.grass,
            ['off', 'low', 'high'],
            (v) => t.grassOptions[v],
            (s) => s.graphics.grass,
            (v) => this.store.update('graphics', { grass: v }),
          ),
          this.range('graphics', 'viewDistance', t.viewDistance, percent),
          this.action(t.restore, () => this.store.reset('graphics')),
        ];
      case 'camera':
        return [
          this.range('camera', 'mouseSensitivity', t.mouseSensitivity, times),
          this.range('camera', 'stickSensitivity', t.stickSensitivity, times),
          this.choice<boolean>(
            t.invertY,
            [false, true],
            (v) => (v ? t.yes : t.no),
            (s) => s.camera.invertY,
            (v) => this.store.update('camera', { invertY: v }),
          ),
          this.range('camera', 'fov', t.fov, degrees),
          this.action(t.restore, () => this.store.reset('camera')),
        ];
      case 'audio':
        return [
          this.range('audio', 'master', t.master, percent),
          this.range('audio', 'music', t.music, percent),
          this.range('audio', 'sfx', t.sfx, percent),
          this.action(t.restore, () => this.store.reset('audio')),
        ];
      case 'bindings':
        return [...BIND_ACTIONS.map((a) => this.binding(a)), this.action(t.restore, () => this.store.reset('bindings'))];
    }
  }

  private frame(label: string, control: HTMLElement, value?: HTMLElement): HTMLDivElement {
    const row = el('div', 'settings-row');
    row.append(el('span', 'settings-label', label), control);
    if (value) row.append(value);
    return row;
  }

  private range<S extends 'graphics' | 'camera' | 'audio'>(
    section: S,
    key: keyof (typeof SETTINGS_RANGE)[S] & keyof Settings[S] & string,
    label: string,
    format: (v: number) => string,
  ): Row {
    const [min, max, step] = SETTINGS_RANGE[section][key] as unknown as readonly [number, number, number];
    const read = (): number => this.store.value[section][key] as number;
    const write = (v: number): void => this.store.update(section as SettingsSection, { [key]: v });
    const input = el('input', 'settings-range');
    input.type = 'range';
    input.min = String(min);
    input.max = String(max);
    input.step = String(step);
    input.tabIndex = -1;
    input.setAttribute('aria-label', label);
    input.addEventListener('input', () => write(Number(input.value)));
    const value = el('span', 'settings-value');
    return {
      el: this.frame(label, input, value),
      // Passos de teclado maiores que o do mouse: 20 toques atravessam a barra
      adjust: (d) => write(Number((Math.round((read() + d * Math.max(step, (max - min) / 20)) / step) * step).toFixed(4))),
      sync: () => {
        const v = read();
        input.value = String(v);
        input.style.setProperty('--fill', `${((v - min) / (max - min)) * 100}%`);
        value.textContent = format(v);
      },
    };
  }

  private choice<T>(
    label: string,
    options: readonly T[],
    name: (v: T) => string,
    read: (s: Settings) => T,
    write: (v: T) => void,
  ): Row {
    const button = el('button', 'settings-choice');
    button.type = 'button';
    button.tabIndex = -1;
    const step = (d: number): void => {
      const i = options.indexOf(read(this.store.value));
      write(options[(i + d + options.length) % options.length]);
    };
    button.addEventListener('click', () => step(1));
    return {
      el: this.frame(label, button),
      adjust: step,
      confirm: () => step(1),
      sync: () => (button.textContent = `‹ ${name(read(this.store.value))} ›`),
    };
  }

  private binding(action: BindAction): Row {
    const key = el('button', 'settings-key');
    key.type = 'button';
    key.tabIndex = -1;
    const start = (): void => {
      this.capturing = action;
      this.notice = '';
      this.rows.forEach((r) => r.sync());
    };
    key.addEventListener('click', (e) => {
      // O clique não deve chegar como "tecla" a ninguém; só começa a captura
      e.stopPropagation();
      this.setFocus(this.rows.findIndex((r) => r.el === row) + 1);
      start();
    });
    const row = this.frame(actionLabels[action], key);
    return {
      el: row,
      confirm: start,
      sync: () => {
        const waiting = this.capturing === action;
        key.textContent = waiting ? this.notice || t.pressKey : labelFor(this.store.value.bindings[action]);
        key.classList.toggle('waiting', waiting);
      },
    };
  }

  private action(label: string, run: () => void): Row {
    const button = el('button', 'settings-action', label);
    button.type = 'button';
    button.tabIndex = -1;
    button.addEventListener('click', run);
    const row = el('div', 'settings-row settings-row-action');
    row.append(button);
    return { el: row, confirm: run, sync: () => {} };
  }
}

// Fonte de pincel (OFL), servida pelo próprio jogo: letras latinas com acento e os kanji
import '@fontsource/yuji-syuku/latin-400.css';
import '@fontsource/yuji-syuku/japanese-400.css';
import './game-menu.css';
import type { SettingsStore } from '../core/settings';
import { keyCommand, PadNavigator, ScreenStack, type NavCommand } from './menu-nav';
import type { GenerativeMusic } from '../core/generative-music';
import type { MenuSound, MenuSounds } from './menu-sounds';
import { HelpScreen } from './screens/help-screen';
import { ListScreen } from './screens/list-screen';
import { MapScreen, type MapProvider } from './screens/map-screen';
import { el, type MenuScreen } from './screens/screen';
import { SettingsScreen } from './screens/settings-screen';
import { text } from './strings';

export type MenuMode = 'title' | 'paused';

/** O que o menu pede ao jogo. */
export interface MenuHost {
  /** Sair do título e começar a jogar. */
  play(): void;
  /** Sair da pausa. */
  resume(): void;
  /** Da pausa de volta ao título. */
  toTitle(): void;
}

/**
 * O menu do jogo: um rolo de pergaminho (emakimono) que se desenrola sobre a cena.
 * Serve de menu de pausa e das telas de dentro (mapa, configurações, ajuda), que são
 * empilhadas e o "voltar" desempilha. Na tela de início o rolo fica guardado: o nome do
 * jogo e as opções vão soltos à esquerda, direto sobre a cena (o CSS troca o desenho).
 */
export class GameMenu {
  private readonly root = el('div', 'menu');
  private readonly heading = el('h2', 'menu-title');
  private readonly backButton = el('button', 'menu-back', '‹ Voltar');
  private readonly body = el('div', 'menu-body');
  private readonly hint = el('footer', 'menu-hint');
  private readonly sideKanji = el('div', 'side-kanji');

  private readonly titleRoot: ListScreen;
  private readonly pauseRoot: ListScreen;
  private readonly stack: ScreenStack<MenuScreen>;
  private readonly pad = new PadNavigator();
  private mode: MenuMode = 'title';
  private open = false;
  private shownAt = 0;
  private touring = false;

  constructor(
    parent: HTMLElement,
    private readonly host: MenuHost,
    private readonly settings: SettingsStore,
    map: MapProvider,
    private readonly sounds: MenuSounds | null = null,
    private readonly music: GenerativeMusic | null = null,
  ) {
    const settingsScreen = new SettingsScreen(settings);
    const helpScreen = new HelpScreen(settings);
    const mapScreen = new MapScreen(map);
    const c = text.confirmTitle;
    const confirm = new ListScreen(
      c.title,
      c.kanji,
      [
        { ...c.no, run: () => this.back() },
        { ...c.yes, run: () => this.host.toTitle() },
      ],
      c.message,
    );

    this.titleRoot = new ListScreen(text.gameTitle, text.gameKanji, [
      { ...text.title.play, run: () => this.host.play() },
      { ...text.title.settings, run: () => this.push(settingsScreen) },
      { ...text.title.help, run: () => this.push(helpScreen) },
    ], '', text.hints.root);
    this.pauseRoot = new ListScreen(text.pause.title, text.pause.kanji, [
      { ...text.pause.resume, run: () => this.host.resume() },
      { ...text.pause.map, run: () => this.push(mapScreen) },
      { ...text.pause.settings, run: () => this.push(settingsScreen) },
      { ...text.pause.help, run: () => this.push(helpScreen) },
      {
        ...text.pause.toTitle,
        run: () => {
          confirm.setFocus(0);
          this.push(confirm);
        },
      },
    ]);
    this.mapScreen = mapScreen;
    this.stack = new ScreenStack<MenuScreen>(this.titleRoot);

    this.build(parent);
    window.addEventListener('keydown', (e) => this.onKey(e));
  }

  private readonly mapScreen: MapScreen;

  get visible(): boolean {
    return this.open;
  }

  /** O menu está na tela raiz (a lista de opções), e não numa tela de dentro. */
  get atRoot(): boolean {
    return this.stack.depth === 1;
  }

  /**
   * A câmera da tela de início saiu passeando: as opções somem e o nome do jogo encolhe para o
   * canto. Enquanto isso o menu não obedece a tecla nenhuma: o primeiro gesto só traz ele de volta.
   */
  setTouring(on: boolean): void {
    if (on === this.touring) return;
    this.touring = on;
    this.root.dataset.tour = String(on);
  }

  /** `at: 'map'` abre a pausa já no mapa (a tecla do mapa). */
  show(mode: MenuMode, at?: 'map'): void {
    this.mode = mode;
    this.open = true;
    this.shownAt = performance.now();
    const root = mode === 'title' ? this.titleRoot : this.pauseRoot;
    root.setFocus(0);
    this.stack.reset(root);
    if (at === 'map') this.stack.push(this.mapScreen);
    this.pad.reset(currentPad());
    this.root.dataset.mode = mode;
    this.setTouring(false);
    this.root.classList.add('open');
    this.sounds?.play('open');
    this.music?.start();
    this.render();
  }

  hide(): void {
    if (!this.open) return;
    this.open = false;
    this.stack.top.close?.();
    this.root.classList.remove('open');
    this.sounds?.play('close');
    this.music?.stop();
  }

  /** Todo frame, com o menu aberto: lê o controle e agenda as próximas notas da música. */
  update(frameDt: number): void {
    if (!this.open) return;
    this.music?.update();
    for (const cmd of this.pad.poll(currentPad(), frameDt)) {
      // Um comando pode fechar o menu; o resto da fila morre com ele
      if (this.open && !this.touring) this.command(cmd);
    }
  }

  private command(cmd: NavCommand): void {
    if (cmd === 'close') {
      if (this.mode === 'paused') this.host.resume();
      return;
    }
    if (this.stack.top.command(cmd)) {
      this.sounds?.play(COMMAND_SOUND[cmd]);
      return;
    }
    if (cmd === 'back') this.back();
  }

  private push(screen: MenuScreen): void {
    this.stack.top.close?.();
    this.stack.push(screen);
    this.render();
  }

  private back(): void {
    const leaving = this.stack.top;
    if (this.stack.pop()) {
      this.sounds?.play('back');
      leaving.close?.();
      this.render();
    } else if (this.mode === 'paused') {
      this.host.resume();
    }
  }

  private onKey(e: KeyboardEvent): void {
    // A tecla que abriu o menu (ex.: Esc sem o mouse preso) não pode também fechá-lo
    if (!this.open || this.touring || e.timeStamp <= this.shownAt) return;
    if (this.stack.top.rawKey?.(e)) {
      // Troca de tecla: aceita ou desiste soa como confirmar; tecla reservada, como recusa
      this.sounds?.play(this.root.querySelector('.settings-key.waiting') ? 'deny' : 'confirm');
      e.preventDefault();
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const { pause, map } = this.settings.value.bindings;
    const cmd = keyCommand(e.code, [pause, map]);
    if (!cmd) return;
    e.preventDefault();
    this.command(cmd);
  }

  private render(): void {
    const screen = this.stack.top;
    const atRoot = this.stack.depth === 1;
    this.root.dataset.root = String(atRoot);
    this.heading.textContent = screen.title;
    this.sideKanji.textContent = screen.kanji;
    this.backButton.hidden = atRoot;
    this.hint.textContent = screen.hint;
    this.body.replaceChildren(screen.el);
    screen.open?.();
  }

  private build(parent: HTMLElement): void {
    const paper = el('div', 'scroll-paper');
    const header = el('header', 'menu-header');
    this.backButton.type = 'button';
    this.backButton.addEventListener('click', () => this.back());
    // O selo com o nome em kanji acompanha o título grande da tela de início
    header.append(this.heading, el('span', 'seal seal-big menu-title-seal', text.gameKanji), this.backButton);
    const content = el('div', 'scroll-content');
    content.append(header, this.body, this.hint);
    const side = el('aside', 'scroll-side');
    side.append(this.sideKanji, el('div', 'seal seal-big', text.gameKanji));
    paper.append(content, side);

    const scroll = el('div', 'scroll');
    scroll.setAttribute('role', 'dialog');
    scroll.setAttribute('aria-modal', 'true');
    scroll.append(el('div', 'scroll-rod scroll-rod-left'), paper, el('div', 'scroll-rod scroll-rod-right'));
    this.root.append(el('div', 'menu-veil'), scroll);
    // Um botão clicado não deve guardar o foco do navegador: Enter e Espaço são do menu
    this.root.addEventListener('pointerup', () => (document.activeElement as HTMLElement | null)?.blur?.());
    // Sons do mouse: passar por cima de outra opção, clicar num botão, arrastar uma barra
    let hovered: Element | null = null;
    this.root.addEventListener('pointerover', (e) => {
      const target = (e.target as Element).closest('.menu-item, .settings-row, .settings-tab, .menu-back');
      if (target && target !== hovered) this.sounds?.play('move');
      hovered = target;
    });
    this.root.addEventListener('click', (e) => {
      // Se o clique fechou o menu, o som de fechar já basta
      if (this.open && (e.target as Element).closest('button:not(.menu-back)')) this.sounds?.play('confirm');
    });
    this.root.addEventListener('input', () => this.sounds?.play('adjust'));
    parent.append(this.root);
  }
}

const COMMAND_SOUND: Record<NavCommand, MenuSound> = {
  up: 'move',
  down: 'move',
  left: 'adjust',
  right: 'adjust',
  prev: 'move',
  next: 'move',
  confirm: 'confirm',
  back: 'back',
  close: 'close',
};

function currentPad(): Gamepad | null {
  return navigator.getGamepads?.().find((p) => p && p.connected) ?? null;
}

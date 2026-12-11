import { describe, expect, it } from 'vitest';
import { GameState } from '../src/core/game-state';
import { SettingsStore, createDefaults, sanitize, type SettingsStorage } from '../src/core/settings';
import { BIND_ACTIONS, DEFAULT_BINDINGS, canBind, labelFor, rebind, validBindings } from '../src/data/bindings';
import { FocusList, PadNavigator, ScreenStack, keyCommand, type PadSnapshot } from '../src/ui/menu-nav';
import { MapCell, buildMapData, cellAt, worldToMap, type MapSource } from '../src/world/map-data';

describe('estado do jogo', () => {
  it('segue título → jogando ⇄ pausado → título', () => {
    const game = new GameState();
    expect(game.mode).toBe('title');
    expect(game.set('playing')).toBe(true);
    expect(game.playing).toBe(true);
    expect(game.set('paused')).toBe(true);
    expect(game.set('playing')).toBe(true);
    expect(game.set('paused')).toBe(true);
    expect(game.set('title')).toBe(true);
  });

  it('recusa transições que não existem e não avisa ninguém', () => {
    const game = new GameState();
    const seen: string[] = [];
    game.onChange((mode, previous) => seen.push(`${previous}>${mode}`));
    expect(game.set('paused')).toBe(false); // não se pausa o título
    expect(game.set('title')).toBe(false);
    game.set('playing');
    expect(game.set('title')).toBe(false); // sair para o título só pela pausa
    expect(game.set('playing')).toBe(false);
    expect(seen).toEqual(['title>playing']);
  });
});

describe('comandos', () => {
  it('os padrões são válidos e cada ação tem uma tecla só sua', () => {
    expect(validBindings(DEFAULT_BINDINGS)).toBe(true);
    expect(new Set(Object.values(DEFAULT_BINDINGS)).size).toBe(BIND_ACTIONS.length);
  });

  it('trocar para uma tecla livre muda só aquela ação', () => {
    const next = rebind(DEFAULT_BINDINGS, 'jump', 'KeyF');
    expect(next.jump).toBe('KeyF');
    expect({ ...next, jump: 'Space' }).toEqual(DEFAULT_BINDINGS);
    expect(DEFAULT_BINDINGS.jump).toBe('Space'); // não mexe na tabela original
  });

  it('trocar para uma tecla em uso faz as duas ações trocarem de tecla', () => {
    const next = rebind(DEFAULT_BINDINGS, 'jump', DEFAULT_BINDINGS.attack);
    expect(next.jump).toBe('KeyJ');
    expect(next.attack).toBe('Space');
    expect(validBindings(next)).toBe(true);
  });

  it('teclas do menu e do navegador não viram comando', () => {
    for (const code of ['Escape', 'Enter', 'ArrowUp', 'Tab', 'F5', 'MetaLeft', '']) {
      expect(canBind(code)).toBe(false);
      expect(rebind(DEFAULT_BINDINGS, 'jump', code)).toEqual(DEFAULT_BINDINGS);
    }
  });

  it('recusa tabelas incompletas ou com tecla repetida', () => {
    expect(validBindings(null)).toBe(false);
    expect(validBindings({ ...DEFAULT_BINDINGS, jump: undefined })).toBe(false);
    expect(validBindings({ ...DEFAULT_BINDINGS, jump: 'KeyJ' })).toBe(false);
    expect(validBindings({ ...DEFAULT_BINDINGS, jump: 'Escape' })).toBe(false);
  });

  it('dá nomes curtos às teclas', () => {
    expect(labelFor('KeyW')).toBe('W');
    expect(labelFor('Digit3')).toBe('3');
    expect(labelFor('Space')).toBe('Espaço');
    expect(labelFor('ShiftLeft')).toBe('Shift');
  });
});

function fakeStorage(initial?: string): SettingsStorage & { text: string | null } {
  const s = {
    text: initial ?? null,
    getItem: () => s.text,
    setItem: (_key: string, value: string) => {
      s.text = value;
    },
  };
  return s;
}

describe('configurações', () => {
  it('sem nada salvo, abre com os padrões', () => {
    const store = new SettingsStore(fakeStorage(), createDefaults(2));
    expect(store.value).toEqual(createDefaults(2));
    expect(store.value.graphics.resolution).toBe(2);
  });

  it('salva a cada mudança e outra loja lê de volta', () => {
    const storage = fakeStorage();
    const store = new SettingsStore(storage);
    let calls = 0;
    store.subscribe(() => calls++);
    store.update('camera', { invertY: true, fov: 75 });
    store.update('bindings', rebind(store.value.bindings, 'roll', 'KeyL'));
    expect(calls).toBe(2);
    // Legendas: ligadas de fábrica, e a escolha fica salva
    expect(store.value.audio.subtitles).toBe(true);
    store.update('audio', { subtitles: false });
    expect(new SettingsStore(storage).value.audio.subtitles).toBe(false);
    store.update('audio', { subtitles: true });
    calls = 2;

    const again = new SettingsStore(storage);
    expect(again.value.camera.invertY).toBe(true);
    expect(again.value.camera.fov).toBe(75);
    expect(again.value.bindings.roll).toBe('KeyL');
    expect(again.value.camera.mouseSensitivity).toBe(1); // o resto não mudou
  });

  it('prende números nos limites e ignora o que não entende', () => {
    const d = createDefaults();
    const s = sanitize(
      {
        graphics: { resolution: 99, shadows: 'ultra', viewDistance: 'longe' },
        camera: { fov: -5, invertY: 'sim' },
        audio: { master: NaN, sfx: 0.25 },
        bindings: { jump: 'KeyJ' },
        extra: 1,
      },
      d,
    );
    expect(s.graphics.resolution).toBe(2);
    expect(s.graphics.shadows).toBe(d.graphics.shadows);
    expect(s.graphics.viewDistance).toBe(d.graphics.viewDistance);
    expect(s.camera.fov).toBe(40);
    expect(s.camera.invertY).toBe(false);
    expect(s.audio.master).toBe(d.audio.master);
    expect(s.audio.sfx).toBe(0.25);
    expect(s.bindings).toEqual(DEFAULT_BINDINGS);
    expect('extra' in s).toBe(false);
  });

  it('qualidade: abre no automático e aceita só o que conhece', () => {
    const d = createDefaults();
    expect(d.graphics.quality).toBe('auto');
    expect(d.graphics.autoLevel).toBeNull();
    const s = sanitize({ graphics: { quality: 'medium', autoLevel: 'low', showFps: true } }, d);
    expect(s.graphics).toMatchObject({ quality: 'medium', autoLevel: 'low', showFps: true });
    const bad = sanitize({ graphics: { quality: 'ultra', autoLevel: 'máximo', showFps: 'sim' } }, d);
    expect(bad.graphics).toMatchObject({ quality: 'auto', autoLevel: null, showFps: false });
  });

  it('dado salvo antes da qualidade automática: quem tinha mexido nas opções fica com elas', () => {
    const untouched = JSON.stringify({ graphics: { resolution: 2, shadows: 'high', grass: 'high', viewDistance: 1 } });
    expect(new SettingsStore(fakeStorage(untouched)).value.graphics.quality).toBe('auto');
    const tuned = JSON.stringify({ graphics: { resolution: 1, shadows: 'low', grass: 'high', viewDistance: 1 } });
    const store = new SettingsStore(fakeStorage(tuned));
    expect(store.value.graphics.quality).toBe('custom');
    expect(store.value.graphics.shadows).toBe('low');
    // A escolha depois disso é respeitada
    store.update('graphics', { quality: 'auto' });
    expect(store.value.graphics.quality).toBe('auto');
  });

  it('dado corrompido ou storage que falha não derruba o jogo', () => {
    expect(new SettingsStore(fakeStorage('{não é json')).value).toEqual(createDefaults());
    const broken: SettingsStorage = {
      getItem: () => {
        throw new Error('bloqueado');
      },
      setItem: () => {
        throw new Error('cheio');
      },
    };
    const store = new SettingsStore(broken);
    store.update('audio', { master: 0.5 });
    expect(store.value.audio.master).toBe(0.5);
  });

  it('restaurar padrão volta só a seção pedida', () => {
    const store = new SettingsStore(fakeStorage());
    store.update('audio', { master: 0.1 });
    store.update('camera', { fov: 90 });
    store.reset('audio');
    expect(store.value.audio.master).toBe(1);
    expect(store.value.camera.fov).toBe(90);
    store.reset();
    expect(store.value).toEqual(createDefaults());
  });
});

describe('navegação do menu', () => {
  it('o foco dá a volta nas pontas da lista', () => {
    const focus = new FocusList(3);
    focus.move(-1);
    expect(focus.index).toBe(2);
    focus.move(1);
    expect(focus.index).toBe(0);
    focus.set(7); // fora da lista: ignora
    expect(focus.index).toBe(0);
    focus.set(2);
    focus.resize(2);
    expect(focus.index).toBe(1);
  });

  it('voltar desempilha telas e, na raiz, avisa que é para sair', () => {
    const stack = new ScreenStack('raiz');
    stack.push('configurações');
    expect(stack.top).toBe('configurações');
    expect(stack.pop()).toBe(true);
    expect(stack.top).toBe('raiz');
    expect(stack.pop()).toBe(false);
    expect(stack.top).toBe('raiz');
  });

  it('traduz teclas em comandos, com as teclas do jogador na frente', () => {
    expect(keyCommand('ArrowDown')).toBe('down');
    expect(keyCommand('Enter')).toBe('confirm');
    expect(keyCommand('Escape')).toBe('back');
    expect(keyCommand('KeyP', ['KeyP', 'KeyM'])).toBe('close');
    expect(keyCommand('KeyW', ['KeyW'])).toBe('close');
    expect(keyCommand('KeyZ')).toBeNull();
  });

  const pad = (pressed: number[] = [], axes = [0, 0]): PadSnapshot => ({
    buttons: Array.from({ length: 16 }, (_, i) => ({ pressed: pressed.includes(i) })),
    axes,
  });

  it('o botão que abriu o menu não vale de novo até ser solto', () => {
    const nav = new PadNavigator();
    nav.reset(pad([9]));
    expect(nav.poll(pad([9]), 0.016)).toEqual([]);
    expect(nav.poll(pad(), 0.016)).toEqual([]);
    expect(nav.poll(pad([9]), 0.016)).toEqual(['close']);
    expect(nav.poll(pad([9]), 0.016)).toEqual([]); // segurado não repete
  });

  it('direção segurada repete depois de uma espera', () => {
    const nav = new PadNavigator();
    nav.reset(pad());
    expect(nav.poll(pad([], [0, 0.9]), 0.016)).toEqual(['down']);
    expect(nav.poll(pad([], [0, 0.9]), 0.2)).toEqual([]);
    expect(nav.poll(pad([], [0, 0.9]), 0.25)).toEqual(['down']);
    expect(nav.poll(pad([], [0, 0.9]), 0.15)).toEqual(['down']);
    expect(nav.poll(pad([12]), 0.016)).toEqual(['up']);
    expect(nav.poll(null, 0.016)).toEqual([]);
  });
});

describe('dados do mapa', () => {
  // Ilha: morro no centro, mar em volta (nível 0), uma trilha na faixa x≈20 e bosque a oeste
  const island: MapSource = {
    size: 200,
    heightAt: (x, z) => 12 - Math.hypot(x, z) * 0.2,
    waterAt: (x, z) => 12 - Math.hypot(x, z) * 0.2 < 0,
    trailAt: (x) => (Math.abs(x - 20) < 3 ? 1 : 0),
    groveAt: (x) => (x < -15 ? 1 : 0),
  };
  const data = buildMapData(island, 101);

  it('separa água, margem, campo, bosque e trilha', () => {
    expect(cellAt(data, 95, 0)).toBe(MapCell.water);
    expect(cellAt(data, 0, -95)).toBe(MapCell.water);
    expect(cellAt(data, 0, 0)).toBe(MapCell.field);
    expect(cellAt(data, -30, 0)).toBe(MapCell.grove);
    expect(cellAt(data, 20, 0)).toBe(MapCell.trail);
    expect(cellAt(data, 0, 58)).toBe(MapCell.shore);
    expect(data.minHeight).toBeLessThan(0);
    expect(data.maxHeight).toBeCloseTo(12, 5);
  });

  it('marca como encosta o chão íngreme', () => {
    const cliff = buildMapData({ size: 100, heightAt: (x) => (x > 0 ? x * 2 : 0), waterAt: () => false }, 51);
    expect(cellAt(cliff, 30, 0)).toBe(MapCell.slope);
    expect(cellAt(cliff, -30, 0)).toBe(MapCell.field);
  });

  it('põe o norte em cima e o leste à direita', () => {
    expect(worldToMap(200, 0, 0)).toEqual({ u: 0.5, v: 0.5 });
    expect(worldToMap(200, 100, -100)).toEqual({ u: 1, v: 0 }); // nordeste = canto de cima à direita
    expect(worldToMap(200, -500, 500)).toEqual({ u: 0, v: 1 }); // fora do mundo: preso na borda
  });
});

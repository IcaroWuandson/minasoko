import { describe, expect, it } from 'vitest';
import { GameState } from '../src/core/game-state';
import { INTRO, type StoryPanel } from '../src/story/intro-script';
import { StoryDirector } from '../src/story/story-director';
import { text } from '../src/ui/strings';

describe('roteiro da abertura', () => {
  it('tem seis painéis, cada um com a sua pintura, a descrição dela e pelo menos uma linha', () => {
    expect(INTRO).toHaveLength(6);
    expect(new Set(INTRO.map((p) => p.id)).size).toBe(INTRO.length);
    for (const panel of INTRO) {
      expect(panel.alt.length, panel.id).toBeGreaterThan(20);
      expect(panel.lines.length, panel.id).toBeGreaterThan(0);
      // Linhas curtas: cabem em duas linhas de tela no pergaminho
      for (const line of panel.lines) expect(line.length, line).toBeLessThanOrEqual(110);
    }
    expect(text.story.numerals.length).toBeGreaterThanOrEqual(INTRO.length);
  });

  it('nomeia as três províncias e não dá palavras ao Mogu', () => {
    const all = INTRO.flatMap((p) => p.lines).join(' ');
    for (const name of ['Minasoko', 'Iwane', 'Homura']) expect(all).toContain(name);
    expect(all).not.toContain('Mogu');
  });
});

describe('diretor da abertura', () => {
  const panels: StoryPanel[] = [
    { id: 'river', alt: '', lines: ['a', 'b', 'c'] },
    { id: 'seal', alt: '', lines: ['d'] },
    { id: 'campfire', alt: '', lines: ['e', 'f'] },
  ];

  it('começa com a primeira linha do primeiro painel na tela', () => {
    const story = new StoryDirector(panels);
    expect(story.index).toBe(0);
    expect(story.shown).toEqual(['a']);
    expect(story.panelDone).toBe(false);
    expect(story.done).toBe(false);
  });

  it('avança linha por linha, depois vira o painel, e termina depois do último', () => {
    const story = new StoryDirector(panels);
    expect(story.advance()).toBe('line');
    expect(story.shown).toEqual(['a', 'b']);
    expect(story.advance()).toBe('line');
    expect(story.shown).toEqual(['a', 'b', 'c']);
    expect(story.panelDone).toBe(true);

    expect(story.advance()).toBe('panel');
    expect(story.index).toBe(1);
    expect(story.shown).toEqual(['d']);
    expect(story.panelDone).toBe(true);

    expect(story.advance()).toBe('panel');
    expect(story.shown).toEqual(['e']);
    expect(story.advance()).toBe('line');
    expect(story.done).toBe(false);
    expect(story.advance()).toBe('end');
    expect(story.done).toBe(true);
    expect(story.shown).toEqual([]);
    // Avançar depois do fim não faz mais nada
    expect(story.advance()).toBe('end');
  });

  it('pular vai direto ao fim, de qualquer ponto, e dá para recomeçar', () => {
    const story = new StoryDirector(panels);
    story.advance();
    story.skip();
    expect(story.done).toBe(true);
    expect(story.advance()).toBe('end');
    story.reset();
    expect(story.done).toBe(false);
    expect(story.index).toBe(0);
    expect(story.shown).toEqual(['a']);
  });

  it('percorre o roteiro de verdade: um avanço por linha', () => {
    const story = new StoryDirector(INTRO);
    const lines = INTRO.reduce((n, p) => n + p.lines.length, 0);
    let steps = 0;
    while (story.advance() !== 'end') steps++;
    // A primeira linha já está na tela; o último avanço é o que encerra
    expect(steps).toBe(lines - 1);
  });

  it('sem painéis, já nasce terminada', () => {
    expect(new StoryDirector([]).done).toBe(true);
  });
});

describe('a abertura na máquina de estados', () => {
  it('fica entre o título e o jogo, e não pausa', () => {
    const game = new GameState();
    expect(game.set('story')).toBe(true);
    expect(game.playing).toBe(false);
    expect(game.set('paused')).toBe(false);
    expect(game.set('title')).toBe(false);
    expect(game.set('playing')).toBe(true);
    expect(game.set('story')).toBe(false); // só do título
  });

  it('o título ainda leva direto ao jogo (mapas sem acampamento)', () => {
    const game = new GameState();
    expect(game.set('playing')).toBe(true);
  });
});

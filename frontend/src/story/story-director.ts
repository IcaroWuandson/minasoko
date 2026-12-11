import type { StoryPanel } from './intro-script';

/** O que mudou com um avanço: entrou uma linha, virou o painel ou a história acabou. */
export type StoryStep = 'line' | 'panel' | 'end';

/**
 * Onde a abertura está: qual painel e quantas linhas dele já apareceram. Só a lógica, sem tela
 * (como o TitleDirector): quem desenha consulta `panel` e `shown` e chama `advance` ou `skip`.
 */
export class StoryDirector {
  private panelIndex = 0;
  private lineCount = 1;
  private finished: boolean;

  constructor(private readonly panels: readonly StoryPanel[]) {
    this.finished = panels.length === 0;
  }

  /** Índice do painel na tela. */
  get index(): number {
    return this.panelIndex;
  }

  get panel(): StoryPanel {
    return this.panels[this.panelIndex];
  }

  /** As linhas do painel que já apareceram, na ordem. */
  get shown(): readonly string[] {
    return this.finished ? [] : this.panel.lines.slice(0, this.lineCount);
  }

  /** A próxima coisa a acontecer é virar o painel (ou acabar), não mais uma linha. */
  get panelDone(): boolean {
    return this.finished || this.lineCount >= this.panel.lines.length;
  }

  get done(): boolean {
    return this.finished;
  }

  /** Um passo adiante: a próxima linha; depois da última, o próximo painel; depois do último, o fim. */
  advance(): StoryStep {
    if (this.finished) return 'end';
    if (this.lineCount < this.panel.lines.length) {
      this.lineCount++;
      return 'line';
    }
    if (this.panelIndex < this.panels.length - 1) {
      this.panelIndex++;
      this.lineCount = 1;
      return 'panel';
    }
    this.finished = true;
    return 'end';
  }

  /** Pula direto para o fim. */
  skip(): void {
    this.finished = true;
  }

  reset(): void {
    this.panelIndex = 0;
    this.lineCount = 1;
    this.finished = this.panels.length === 0;
  }
}

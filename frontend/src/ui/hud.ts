/** HUD em HTML/CSS por cima do canvas. Por enquanto, só a linha de estado no canto. */
export class Hud {
  private readonly status: HTMLDivElement;

  constructor(root: HTMLElement) {
    this.status = document.createElement('div');
    this.status.className = 'hud-status';
    root.append(this.status);
  }

  setVisible(visible: boolean): void {
    this.status.hidden = !visible;
  }

  setStatus(text: string): void {
    if (this.status.textContent !== text) this.status.textContent = text;
  }
}

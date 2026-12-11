/** HUD em HTML/CSS por cima do canvas. */
export class Hud {
  private readonly overlay: HTMLDivElement;
  private readonly status: HTMLDivElement;

  constructor(root: HTMLElement, onStart: () => void) {
    this.overlay = document.createElement('div');
    this.overlay.className = 'hud-overlay';
    this.overlay.innerHTML = `
      <div class="hud-card">
        <h1>GameIA</h1>
        <p>Clique para jogar</p>
        <p><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd> mover · <kbd>Shift</kbd> correr · <kbd>Alt</kbd> andar · <kbd>Espaço</kbd> pular · <kbd>C</kbd> agachar · <kbd>K</kbd> rolar · mouse câmera</p>
        <p><kbd>J</kbd> ou clique: atacar (até 3 golpes seguidos) · <kbd>Espaço</kbd> no ar: mortal</p>
        <p>Segure <kbd>Espaço</kbd> para pular mais alto</p>
        <p>Pule contra uma borda para se pendurar · <kbd>Espaço</kbd> sobe · <kbd>C</kbd> solta</p>
        <p><kbd>\`</kbd> debug (colisores, lil-gui, stats) · <kbd>Esc</kbd> pausa</p>
        <p>Controle: analógico esquerdo/direito, <kbd>A</kbd> pula, <kbd>B</kbd> rola, <kbd>X</kbd> ataca</p>
      </div>`;
    this.overlay.addEventListener('click', onStart);
    this.status = document.createElement('div');
    this.status.className = 'hud-status';
    root.append(this.overlay, this.status);
  }

  setPaused(paused: boolean): void {
    this.overlay.classList.toggle('hidden', !paused);
  }

  setStatus(text: string): void {
    this.status.textContent = text;
  }
}

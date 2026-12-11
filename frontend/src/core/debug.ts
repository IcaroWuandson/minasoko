import GUI from 'lil-gui';
import Stats from 'stats-gl';
import type * as THREE from 'three';

/** Ferramentas de debug: lil-gui (tunar valores) + stats-gl (FPS/CPU/GPU). Tecla ` alterna. */
export class Debug {
  readonly gui = new GUI({ title: 'Debug' });
  readonly stats = new Stats({ trackGPU: true, horizontal: false });
  private visible = import.meta.env.DEV;
  private suppressed = false;

  constructor(renderer: THREE.WebGLRenderer) {
    document.body.appendChild(this.stats.dom);
    void this.stats.init(renderer);
    this.apply();
  }

  toggle(): boolean {
    this.visible = !this.visible;
    this.apply();
    return this.visible;
  }

  /** Esconde o painel sem desligá-lo (ex.: com o menu aberto); ao liberar, volta como estava. */
  setSuppressed(suppressed: boolean): void {
    this.suppressed = suppressed;
    this.apply();
  }

  get enabled(): boolean {
    return this.visible;
  }

  update(): void {
    this.stats.update();
  }

  private apply(): void {
    const shown = this.visible && !this.suppressed;
    this.gui.show(shown);
    this.stats.dom.style.display = shown ? '' : 'none';
  }
}

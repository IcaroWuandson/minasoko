import { worldToMap, type MapData } from '../../world/map-data';
import { paintMap } from '../map-painter';
import type { NavCommand } from '../menu-nav';
import { text } from '../strings';
import { el, type MenuScreen } from './screen';

const t = text.map;

/** O que a tela precisa do jogo: os dados do mapa (se a fase tiver) e onde a Nagi está. */
export interface MapProvider {
  /** null = fase sem mapa. Pode ser caro na primeira chamada; a tela só chama ao abrir. */
  data(): MapData | null;
  /** Posição no mundo e direção (radianos, 0 = +z/sul, como `PlayerController.facing`). */
  player(): { x: number; z: number; facing: number };
}

/** Mapa pintado da região, com o marcador da Nagi. O norte fica em cima. */
export class MapScreen implements MenuScreen {
  readonly title = t.title;
  readonly kanji = t.kanji;
  readonly hint = text.hints.back;
  readonly el = el('div', 'map');
  private readonly marker = el('div', 'map-marker');
  private painted: MapData | null = null;
  private frame: HTMLDivElement | null = null;

  constructor(private readonly provider: MapProvider) {}

  open(): void {
    const data = this.provider.data();
    if (!data) {
      this.el.replaceChildren(el('p', 'menu-message', t.none));
      return;
    }
    if (data !== this.painted || !this.frame) {
      this.painted = data;
      this.frame = el('div', 'map-frame');
      const canvas = paintMap(data);
      canvas.className = 'map-canvas';
      this.frame.append(canvas, this.marker);
      const legend = el('ul', 'map-legend');
      for (const [key, label] of Object.entries(t.legend)) {
        const item = el('li');
        item.append(el('span', `map-key map-key-${key}`), label);
        legend.append(item);
      }
      this.el.replaceChildren(this.frame, legend);
    }
    const p = this.provider.player();
    const { u, v } = worldToMap(data.size, p.x, p.z);
    this.marker.style.left = `${u * 100}%`;
    this.marker.style.top = `${v * 100}%`;
    // A ponta do marcador nasce apontando para cima (norte, -z)
    this.marker.style.setProperty('--turn', `${Math.PI - p.facing}rad`);
  }

  command(_cmd: NavCommand): boolean {
    return false;
  }
}

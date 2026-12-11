/**
 * Dados do mapa do menu: uma grade com altura, água, bosque e trilha, amostrada do mundo.
 * Não depende de three nem de DOM; quem pinta é ui/map-painter.ts.
 */

/** De onde o mapa lê o mundo. Mundo quadrado de lado `size` (m), centrado na origem. */
export interface MapSource {
  readonly size: number;
  heightAt(x: number, z: number): number;
  /** Tem água cobrindo o chão neste ponto? */
  waterAt(x: number, z: number): boolean;
  /** 0 a 1; opcionais. */
  trailAt?(x: number, z: number): number;
  groveAt?(x: number, z: number): number;
}

export const MapCell = { water: 0, shore: 1, field: 2, grove: 3, trail: 4, slope: 5 } as const;
export type MapCellKind = (typeof MapCell)[keyof typeof MapCell];

export interface MapData {
  /** Amostras por lado. */
  readonly res: number;
  /** Lado do mundo (m). */
  readonly size: number;
  /** Índice = ix + iz * res. Linha 0 é o norte (z mínimo), coluna 0 é o oeste. */
  readonly heights: Float32Array;
  readonly cells: Uint8Array;
  readonly minHeight: number;
  readonly maxHeight: number;
}

const SLOPE_LIMIT = 0.55; // subida (m por m) a partir da qual o chão vira "encosta"
const SHORE_REACH = 2; // células de terra coladas na água que viram "margem"

export function buildMapData(src: MapSource, res = 160): MapData {
  const n = res * res;
  const heights = new Float32Array(n);
  const cells = new Uint8Array(n);
  const step = src.size / (res - 1);
  const coord = (i: number): number => -src.size / 2 + i * step;
  let minHeight = Infinity;
  let maxHeight = -Infinity;

  for (let iz = 0; iz < res; iz++) {
    for (let ix = 0; ix < res; ix++) {
      const h = src.heightAt(coord(ix), coord(iz));
      heights[ix + iz * res] = h;
      minHeight = Math.min(minHeight, h);
      maxHeight = Math.max(maxHeight, h);
    }
  }

  const at = (ix: number, iz: number): number =>
    heights[Math.min(res - 1, Math.max(0, ix)) + Math.min(res - 1, Math.max(0, iz)) * res];
  for (let iz = 0; iz < res; iz++) {
    for (let ix = 0; ix < res; ix++) {
      const x = coord(ix);
      const z = coord(iz);
      let kind: MapCellKind = MapCell.field;
      if (src.waterAt(x, z)) kind = MapCell.water;
      else {
        const dx = (at(ix + 1, iz) - at(ix - 1, iz)) / (2 * step);
        const dz = (at(ix, iz + 1) - at(ix, iz - 1)) / (2 * step);
        if (Math.hypot(dx, dz) > SLOPE_LIMIT) kind = MapCell.slope;
        else if ((src.trailAt?.(x, z) ?? 0) > 0.55) kind = MapCell.trail;
        else if ((src.groveAt?.(x, z) ?? 0) > 0.6) kind = MapCell.grove;
      }
      cells[ix + iz * res] = kind;
    }
  }

  // Margem: terra plana encostada na água
  const shore: number[] = [];
  for (let iz = 0; iz < res; iz++) {
    for (let ix = 0; ix < res; ix++) {
      const i = ix + iz * res;
      if (cells[i] === MapCell.water || cells[i] === MapCell.slope) continue;
      search: for (let oz = -SHORE_REACH; oz <= SHORE_REACH; oz++) {
        for (let ox = -SHORE_REACH; ox <= SHORE_REACH; ox++) {
          const jx = ix + ox;
          const jz = iz + oz;
          if (jx < 0 || jz < 0 || jx >= res || jz >= res) continue;
          if (cells[jx + jz * res] === MapCell.water) {
            shore.push(i);
            break search;
          }
        }
      }
    }
  }
  for (const i of shore) cells[i] = MapCell.shore;

  return { res, size: src.size, heights, cells, minHeight, maxHeight };
}

/**
 * Posição no mundo → posição no mapa, de 0 a 1. `u` cresce para o leste (direita) e `v`
 * para o sul (baixo), então o norte fica em cima. Pontos fora do mundo ficam presos na borda.
 */
export function worldToMap(size: number, x: number, z: number): { u: number; v: number } {
  const clamp01 = (t: number): number => Math.min(1, Math.max(0, t));
  return { u: clamp01(x / size + 0.5), v: clamp01(z / size + 0.5) };
}

/** Célula mais próxima de um ponto do mundo. */
export function cellAt(data: MapData, x: number, z: number): MapCellKind {
  const { u, v } = worldToMap(data.size, x, z);
  const ix = Math.round(u * (data.res - 1));
  const iz = Math.round(v * (data.res - 1));
  return data.cells[ix + iz * data.res] as MapCellKind;
}

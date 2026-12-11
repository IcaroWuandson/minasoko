import { Perlin } from '../core/noise';
import { palette } from '../data/palette';
import { MapCell, type MapCellKind, type MapData } from '../world/map-data';
import { hexToRgb } from './paper';
import { text } from './strings';

const CONTOUR_STEP = 3; // metros entre curvas de nível

/**
 * Pinta o mapa como tinta sobre papel: aguada azul na água, verde nos bosques, curvas de
 * nível tremidas, trilhas tracejadas, pinheirinhos e ondas. O fundo fica transparente, então
 * o papel do rolo aparece por baixo. Pinta uma vez; o marcador da Nagi é desenhado à parte.
 */
export function paintMap(data: MapData, size = 640): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d')!;
  const noise = new Perlin(404);
  const { res } = data;
  const scale = (res - 1) / (size - 1);

  /** Interpola na grade o valor de `f` (por célula) no ponto (gx, gz). */
  const bilinear = (f: (i: number) => number, gx: number, gz: number): number => {
    const x0 = Math.min(res - 2, Math.floor(gx));
    const z0 = Math.min(res - 2, Math.floor(gz));
    const tx = gx - x0;
    const tz = gz - z0;
    const i = x0 + z0 * res;
    return (f(i) * (1 - tx) + f(i + 1) * tx) * (1 - tz) + (f(i + res) * (1 - tx) + f(i + res + 1) * tx) * tz;
  };
  const height = (i: number): number => data.heights[i];
  const is = (kind: MapCellKind) => (i: number): number => (data.cells[i] === kind ? 1 : 0);
  const isWater = is(MapCell.water);
  const isGrove = is(MapCell.grove);
  const isTrail = is(MapCell.trail);
  const isSlope = is(MapCell.slope);

  // Primeira passada: o que cada pixel é. O ruído treme as bordas, como tinta que escorre.
  const water = new Float32Array(size * size);
  const band = new Int16Array(size * size);
  const grove = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const gx = x * scale;
      const gz = y * scale;
      const wobble = noise.fbm2(x * 0.03, y * 0.03, 3);
      const i = x + y * size;
      water[i] = bilinear(isWater, gx, gz) + wobble * 0.12;
      grove[i] = bilinear(isGrove, gx, gz) + wobble * 0.25;
      band[i] = Math.floor((bilinear(height, gx, gz) + wobble * 0.5) / CONTOUR_STEP);
    }
  }

  const ink = hexToRgb(palette.ink);
  const blue = hexToRgb(palette.waterShallow);
  const green = hexToRgb(palette.moss);
  const brown = hexToRgb(palette.woodDry);
  const span = Math.max(1, data.maxHeight - data.minHeight);
  const img = ctx.createImageData(size, size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = x + y * size;
      let r = 0;
      let g = 0;
      let b = 0;
      let a = 0;
      // "Por cima": mistura uma camada de tinta sobre o que já está no pixel
      const over = (c: readonly number[], alpha: number): void => {
        if (alpha <= 0) return;
        const na = alpha + a * (1 - alpha);
        r = (c[0] * alpha + r * a * (1 - alpha)) / na;
        g = (c[1] * alpha + g * a * (1 - alpha)) / na;
        b = (c[2] * alpha + b * a * (1 - alpha)) / na;
        a = na;
      };
      const gx = x * scale;
      const gz = y * scale;
      const right = x + 1 < size ? i + 1 : i;
      const down = y + 1 < size ? i + size : i;
      const wet = water[i] > 0.5;
      const mottle = noise.fbm2(x * 0.012 + 9, y * 0.012 + 9, 4);

      if (wet) {
        over(blue, 0.4 + mottle * 0.16);
      } else {
        const h = (bilinear(height, gx, gz) - data.minHeight) / span;
        over(green, 0.07 + mottle * 0.04);
        over(ink, h * 0.16);
        if (grove[i] > 0.5) over(green, 0.3 + mottle * 0.12);
        const slope = bilinear(isSlope, gx, gz);
        // Encosta: hachuras finas na diagonal
        if (slope > 0.4 && (x + y * 2 + Math.round(mottle * 8)) % 7 < 2) over(ink, 0.3 * slope);
        if (band[i] !== band[right] || band[i] !== band[down]) over(ink, 0.3);
        if (bilinear(isTrail, gx, gz) > 0.45 && Math.floor((x + y) / 7) % 2 === 0) over(brown, 0.6);
      }
      // Linha da costa: onde a água vira terra
      if (wet !== water[right] > 0.5 || wet !== water[down] > 0.5) over(ink, 0.8);

      const o = i * 4;
      img.data[o] = r;
      img.data[o + 1] = g;
      img.data[o + 2] = b;
      img.data[o + 3] = a * 255;
    }
  }
  ctx.putImageData(img, 0, 0);

  // Sinais desenhados à mão: pinheiros nos bosques, ondas na água
  let seed = 9001;
  const rand = (): number => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.strokeStyle = palette.ink;
  const cell = size / 30;
  for (let cy = 0; cy < 30; cy++) {
    for (let cx = 0; cx < 30; cx++) {
      const x = (cx + 0.2 + rand() * 0.6) * cell;
      const y = (cy + 0.2 + rand() * 0.6) * cell;
      const i = Math.floor(x) + Math.floor(y) * size;
      const roll = rand();
      if (grove[i] > 0.62 && water[i] < 0.3) {
        const s = cell * (0.22 + rand() * 0.1);
        ctx.globalAlpha = 0.7;
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.moveTo(x - s, y);
        ctx.lineTo(x, y - s * 1.5);
        ctx.lineTo(x + s, y);
        ctx.moveTo(x - s * 0.8, y + s * 0.8);
        ctx.lineTo(x, y - s * 0.5);
        ctx.lineTo(x + s * 0.8, y + s * 0.8);
        ctx.moveTo(x, y + s * 0.8);
        ctx.lineTo(x, y + s * 1.5);
        ctx.stroke();
      } else if (water[i] > 0.85 && roll < 0.28) {
        const s = cell * 0.3;
        ctx.globalAlpha = 0.38;
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        ctx.moveTo(x - s, y);
        ctx.quadraticCurveTo(x - s / 2, y - s * 0.7, x, y);
        ctx.quadraticCurveTo(x + s / 2, y + s * 0.7, x + s, y);
        ctx.stroke();
      }
    }
  }

  // Moldura dupla e o norte
  ctx.globalAlpha = 0.75;
  ctx.lineWidth = 2.5;
  ctx.strokeRect(2, 2, size - 4, size - 4);
  ctx.lineWidth = 1;
  ctx.strokeRect(8, 8, size - 16, size - 16);
  ctx.globalAlpha = 0.85;
  ctx.fillStyle = palette.ink;
  ctx.font = `${Math.round(size * 0.042)}px "Yuji Syuku", "Hiragino Mincho ProN", "Yu Mincho", serif`;
  ctx.textAlign = 'center';
  const nx = size - size * 0.07;
  const ny = size * 0.13;
  ctx.fillText(text.map.north, nx, ny);
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(nx, ny - size * 0.045);
  ctx.lineTo(nx, ny - size * 0.095);
  ctx.moveTo(nx - size * 0.012, ny - size * 0.078);
  ctx.lineTo(nx, ny - size * 0.097);
  ctx.lineTo(nx + size * 0.012, ny - size * 0.078);
  ctx.stroke();
  ctx.globalAlpha = 1;
  return canvas;
}

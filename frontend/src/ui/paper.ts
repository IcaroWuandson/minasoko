import { Perlin } from '../core/noise';

/**
 * Texturas do menu pintadas em canvas 2D com Perlin: papel washi, pincelada de tinta e
 * a máscara gasta do selo. Nenhuma imagem vem de arquivo.
 */

function makeCanvas(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  return [canvas, canvas.getContext('2d')!];
}

export function hexToRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** Papel washi: manchas largas, grão fino e fibras soltas. Repete sem emenda visível em áreas grandes. */
export function paintWashi(color: string, size = 512, seed = 5): HTMLCanvasElement {
  const [canvas, ctx] = makeCanvas(size, size);
  const noise = new Perlin(seed);
  const [r, g, b] = hexToRgb(color);
  const img = ctx.createImageData(size, size);
  // Ruído periódico: amostra num toro (dois círculos), então a borda direita encaixa na esquerda
  const TAU = Math.PI * 2;
  for (let y = 0; y < size; y++) {
    const ay = (y / size) * TAU;
    for (let x = 0; x < size; x++) {
      const ax = (x / size) * TAU;
      const blot = noise.fbm3(Math.cos(ax) * 0.9 + Math.cos(ay) * 0.9, Math.sin(ax) * 0.9, Math.sin(ay) * 0.9, 4);
      const grain = noise.noise3(Math.cos(ax) * 26, Math.sin(ax) * 26 + Math.cos(ay) * 26, Math.sin(ay) * 26);
      const k = 1 + blot * 0.07 + grain * 0.025;
      const i = (x + y * size) * 4;
      img.data[i] = Math.min(255, r * k);
      img.data[i + 1] = Math.min(255, g * k);
      img.data[i + 2] = Math.min(255, b * k * (1 - blot * 0.03));
      img.data[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);

  // Fibras: riscos curtos e curvos, uns mais claros e outros mais escuros que o papel
  let s = seed * 7919;
  const rand = (): number => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
  ctx.lineCap = 'round';
  for (let i = 0; i < 260; i++) {
    const x = rand() * size;
    const y = rand() * size;
    const angle = rand() * Math.PI;
    const len = 8 + rand() * 30;
    const bend = (rand() - 0.5) * 14;
    const dx = Math.cos(angle) * len;
    const dy = Math.sin(angle) * len;
    ctx.strokeStyle = rand() < 0.5 ? `rgb(255 250 235 / ${0.1 + rand() * 0.14})` : `rgb(90 70 45 / ${0.05 + rand() * 0.08})`;
    ctx.lineWidth = 0.5 + rand() * 0.8;
    // Desenha também as cópias deslocadas, para a fibra que sai por um lado entrar pelo outro
    for (const ox of [-size, 0, size]) {
      for (const oy of [-size, 0, size]) {
        ctx.beginPath();
        ctx.moveTo(x + ox, y + oy);
        ctx.quadraticCurveTo(x + ox + dx / 2 - dy * 0.1 + bend, y + oy + dy / 2 + dx * 0.1, x + ox + dx, y + oy + dy);
        ctx.stroke();
      }
    }
  }
  return canvas;
}

/**
 * Pincelada horizontal: entra cheia de tinta à esquerda e vai secando, com falhas em
 * riscos compridos (pincel seco) e bordas tremidas.
 */
export function paintBrushStroke(color: string, seed = 11, width = 640, height = 96): HTMLCanvasElement {
  const [canvas, ctx] = makeCanvas(width, height);
  const noise = new Perlin(seed);
  const [r, g, b] = hexToRgb(color);
  const img = ctx.createImageData(width, height);
  const mid = height / 2;
  for (let x = 0; x < width; x++) {
    const t = x / (width - 1);
    // Espessura: engrossa rápido na entrada, afina devagar na saída
    const body = Math.min(1, t / 0.04) * Math.min(1, (1 - t) / 0.16) ** 0.6;
    const half = mid * (0.62 + 0.2 * noise.noise1(t * 3.1 + 4)) * body;
    const top = mid - half + noise.noise2(t * 9, 1.5) * height * 0.07;
    const bottom = mid + half + noise.noise2(t * 9, 7.5) * height * 0.07;
    const dry = t * t; // quanto o pincel já secou
    for (let y = 0; y < height; y++) {
      const i = (x + y * width) * 4;
      const edge = Math.min(y - top, bottom - y);
      if (edge <= 0) continue;
      // Riscos do pincel seco: ruído bem esticado na horizontal
      const streak = noise.fbm2(t * 5 + 3, y * 0.32, 3) * 0.5 + 0.5;
      const bristle = noise.noise2(t * 40, y * 0.9) * 0.5 + 0.5;
      let a = 1 - Math.max(0, dry * 1.5 - streak * 1.1) - (1 - bristle) * dry * 0.6;
      a *= Math.min(1, edge / 2.5);
      img.data[i] = r;
      img.data[i + 1] = g;
      img.data[i + 2] = b;
      img.data[i + 3] = Math.max(0, Math.min(1, a)) * 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return canvas;
}

/** Máscara do selo (hanko): quadrado de cantos gastos, com falhas onde a tinta não pegou. */
export function paintSeal(size = 128, seed = 31): HTMLCanvasElement {
  const [canvas, ctx] = makeCanvas(size, size);
  const noise = new Perlin(seed);
  const img = ctx.createImageData(size, size);
  const half = size / 2;
  const radius = size * 0.14;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      // Distância até a borda de um quadrado arredondado, tremida por ruído
      const qx = Math.abs(x - half) - (half - radius - size * 0.05);
      const qy = Math.abs(y - half) - (half - radius - size * 0.05);
      const outside = Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - radius;
      const wobble = noise.fbm2(x * 0.09, y * 0.09, 3) * size * 0.035;
      const edge = -(outside + wobble);
      const worn = noise.fbm2(x * 0.16 + 40, y * 0.16 + 40, 3);
      let a = Math.min(1, Math.max(0, edge / 1.5));
      if (worn > 0.3) a *= Math.max(0, 1 - (worn - 0.3) * 6);
      const i = (x + y * size) * 4;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = 255;
      img.data[i + 3] = a * 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return canvas;
}

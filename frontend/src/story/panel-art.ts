import { Perlin } from '../core/noise';
import { palette } from '../data/palette';
import { hexToRgb } from '../ui/paper';
import type { StoryPanel } from './intro-script';

/**
 * As pinturas da abertura, feitas em canvas 2D com Perlin noise: aguadas, silhuetas e pinceladas
 * de tinta. O fundo fica transparente: o canvas é posto sobre o papel washi com mistura
 * "multiplicar", então a tinta escurece o papel como numa pintura de verdade e o que não foi
 * pintado é papel (é assim que se faz a luz: deixando de pintar).
 */
export const ART_WIDTH = 1280;
export const ART_HEIGHT = 600;

const W = ART_WIDTH;
const H = ART_HEIGHT;
const FONT = '"Yuji Syuku", "Hiragino Mincho ProN", "Yu Mincho", serif';

const INK = palette.ink;
const WATER = '#3d6187';
const OCHRE = '#a8763c';
const RED = palette.danger;
const ORANGE = palette.accent;
const NIGHT = '#232a4a';

type Point = readonly [number, number];

function rgba(hex: string, alpha: number): string {
  const [r, g, b] = hexToRgb(hex);
  return `rgb(${r} ${g} ${b} / ${alpha})`;
}

/** O pincel: formas de borda tremida, aguadas em camadas e linhas que engrossam e afinam. */
class Ink {
  private readonly noise: Perlin;
  private state: number;

  constructor(
    readonly ctx: CanvasRenderingContext2D,
    seed: number,
  ) {
    this.noise = new Perlin(seed);
    this.state = seed * 7919 + 1;
  }

  rand(): number {
    this.state = (Math.imul(this.state, 1664525) + 1013904223) >>> 0;
    return this.state / 4294967296;
  }

  /** Ruído suave em (x, y), de -1 a 1; `scale` = tamanho das ondas em pixels. */
  wobble(x: number, y: number, scale: number): number {
    return this.noise.fbm2(x / scale, y / scale, 3);
  }

  /** Forma fechada com a borda tremida. `layers` > 1 repete um pouco deslocada: borda de aguada. */
  shape(points: readonly Point[], color: string, alpha: number, jitter = 2.5, layers = 1): void {
    const { ctx } = this;
    for (let layer = 0; layer < layers; layer++) {
      ctx.fillStyle = rgba(color, alpha / layers);
      ctx.beginPath();
      points.forEach(([x, y], i) => {
        const jx = x + jitter * (1 + layer) * this.wobble(x + layer * 37, y, 60);
        const jy = y + jitter * (1 + layer) * this.wobble(x, y + 91 + layer * 53, 60);
        if (i === 0) ctx.moveTo(jx, jy);
        else ctx.lineTo(jx, jy);
      });
      ctx.closePath();
      ctx.fill();
    }
  }

  /** Mancha arredondada de aguada: mais forte no meio, sumindo para fora. */
  blot(x: number, y: number, rx: number, ry: number, color: string, alpha: number, layers = 4, rough = 0.22): void {
    const { ctx } = this;
    for (let layer = 0; layer < layers; layer++) {
      const k = 1 - layer / (layers + 1);
      ctx.fillStyle = rgba(color, alpha / layers);
      ctx.beginPath();
      for (let i = 0; i <= 40; i++) {
        const a = (i / 40) * Math.PI * 2;
        const r = 1 + rough * this.wobble(x + Math.cos(a) * 140 + layer * 31, y + Math.sin(a) * 140, 90);
        const px = x + Math.cos(a) * rx * k * r;
        const py = y + Math.sin(a) * ry * k * r;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.fill();
    }
  }

  /**
   * Tudo o que fica abaixo de uma linha de crista: montes, margens, a superfície da água. A tinta
   * é mais forte na crista e some até `fadeTo` (névoa no pé do monte); sem `fadeTo`, é chapada.
   */
  ridge(top: (x: number) => number, color: string, alpha: number, fadeTo?: number, roughness = 6): void {
    const { ctx } = this;
    let highest = H;
    ctx.beginPath();
    ctx.moveTo(0, H);
    for (let x = 0; x <= W; x += 8) {
      const y = top(x) + roughness * this.wobble(x, 400, 45);
      highest = Math.min(highest, y);
      ctx.lineTo(x, y);
    }
    ctx.lineTo(W, H);
    ctx.closePath();
    if (fadeTo === undefined) {
      ctx.fillStyle = rgba(color, alpha);
    } else {
      const fade = ctx.createLinearGradient(0, highest, 0, fadeTo);
      fade.addColorStop(0, rgba(color, alpha));
      fade.addColorStop(1, rgba(color, 0));
      ctx.fillStyle = fade;
    }
    ctx.fill();
  }

  /** Pincelada: uma linha que passa pelos pontos, com a largura respirando e afinando nas pontas. */
  line(points: readonly Point[], width: number, color: string, alpha: number, taper = true): void {
    const { ctx } = this;
    ctx.fillStyle = rgba(color, alpha);
    let walked = 0;
    const lengths = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
    const total = lengths.reduce((a, b) => a + b, 0) || 1;
    for (let i = 0; i < points.length - 1; i++) {
      const [x0, y0] = points[i];
      const [x1, y1] = points[i + 1];
      const steps = Math.max(1, Math.ceil(lengths[i] / Math.max(1, width * 0.35)));
      for (let s = 0; s < steps; s++) {
        const t = s / steps;
        const x = x0 + (x1 - x0) * t;
        const y = y0 + (y1 - y0) * t;
        const along = (walked + lengths[i] * t) / total;
        const tip = taper ? Math.min(1, along * 7 + 0.25, (1 - along) * 5 + 0.15) : 1;
        const r = (width / 2) * tip * (0.8 + 0.35 * this.wobble(x * 3, y * 3, 40));
        ctx.beginPath();
        ctx.arc(x + this.wobble(x, y + 200, 70) * 1.5, y + this.wobble(x + 200, y, 70) * 1.5, Math.max(0.4, r), 0, Math.PI * 2);
        ctx.fill();
      }
      walked += lengths[i];
    }
  }

  /** Curva suave por alguns pontos de passagem (para rios e fumaça). */
  curve(through: readonly Point[], samples = 12): Point[] {
    const out: Point[] = [];
    for (let i = 0; i < through.length - 1; i++) {
      const p0 = through[Math.max(0, i - 1)];
      const p1 = through[i];
      const p2 = through[i + 1];
      const p3 = through[Math.min(through.length - 1, i + 2)];
      for (let s = 0; s < samples; s++) {
        const t = s / samples;
        const t2 = t * t;
        const t3 = t2 * t;
        // Catmull-Rom
        out.push([
          0.5 * (2 * p1[0] + (p2[0] - p0[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (3 * p1[0] - p0[0] - 3 * p2[0] + p3[0]) * t3),
          0.5 * (2 * p1[1] + (p2[1] - p0[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (3 * p1[1] - p0[1] - 3 * p2[1] + p3[1]) * t3),
        ]);
      }
    }
    out.push(through[through.length - 1]);
    return out;
  }

  kanji(text: string, x: number, y: number, size: number, color: string, alpha: number): void {
    const { ctx } = this;
    ctx.font = `${size}px ${FONT}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = rgba(color, alpha);
    ctx.fillText(text, x, y);
  }

  /** Telhado de palha: um trapézio alto de beiral largo, com a cumeeira marcada. */
  roof(cx: number, base: number, width: number, height: number, alpha = 0.85): void {
    this.shape(
      [
        [cx - width / 2, base],
        [cx - width * 0.2, base - height],
        [cx + width * 0.2, base - height],
        [cx + width / 2, base],
      ],
      INK,
      alpha,
      2,
    );
    this.line(
      [
        [cx - width * 0.24, base - height - 3],
        [cx + width * 0.24, base - height - 3],
      ],
      5,
      INK,
      alpha,
      false,
    );
  }

  /** Torii: dois pilares, a viga de cima curva e a de baixo reta. `base` = onde os pilares tocam o chão (ou a água). */
  torii(cx: number, base: number, size: number, color: string, alpha: number): void {
    const half = size * 0.36;
    for (const side of [-1, 1]) {
      this.line(
        [
          [cx + side * half, base],
          [cx + side * half * 0.92, base - size * 0.78],
        ],
        size * 0.09,
        color,
        alpha,
        false,
      );
    }
    this.line(
      this.curve([
        [cx - size * 0.58, base - size * 0.9],
        [cx, base - size * 0.8],
        [cx + size * 0.58, base - size * 0.9],
      ]),
      size * 0.1,
      color,
      alpha,
    );
    this.line(
      [
        [cx - size * 0.44, base - size * 0.6],
        [cx + size * 0.44, base - size * 0.6],
      ],
      size * 0.06,
      color,
      alpha,
      false,
    );
  }
}

type Painter = (ink: Ink) => void;

/** 1. O rio: as três terras vistas de cima, como num mapa antigo. */
const river: Painter = (ink) => {
  // Mar, embaixo
  ink.ridge((x) => 492 + 14 * Math.sin(x / 130), WATER, 0.5);
  for (let i = 0; i < 9; i++) {
    const y = 520 + ink.rand() * 70;
    const x = ink.rand() * (W - 200);
    ink.line(ink.curve([[x, y], [x + 60, y - 5], [x + 130, y]]), 2.2, WATER, 0.45);
  }
  // Serras ao fundo
  ink.ridge((x) => 150 + 26 * Math.sin(x / 90) + 18 * Math.sin(x / 37), INK, 0.12, 330, 9);

  // Homura: a montanha de fogo, no alto à esquerda
  ink.shape([[70, 318], [160, 250], [214, 150], [236, 96], [262, 92], [288, 150], [352, 246], [452, 318]], INK, 0.78, 3, 2);
  ink.blot(249, 86, 30, 22, RED, 0.85, 3);
  ink.line(ink.curve([[250, 70], [262, 40], [244, 12]]), 9, INK, 0.25);

  // Iwane: planaltos de pedra em degraus, no meio
  for (const [x, y, w, h] of [[640, 300, 300, 60], [700, 250, 230, 54], [770, 204, 150, 48]] as const) {
    ink.shape([[x - w / 2, y], [x - w / 2 + 14, y - h], [x + w / 2 - 14, y - h], [x + w / 2, y]], OCHRE, 0.5, 3, 2);
    ink.line([[x - w / 2 + 12, y - h], [x + w / 2 - 12, y - h]], 3, INK, 0.55, false);
  }

  // Minasoko: a planície junto ao mar, com uns telhados
  ink.ridge((x) => 470 - 40 * Math.exp(-(((x - 960) / 260) ** 2)), '#5e7148', 0.28, 560, 5);
  for (const [x, y, w] of [[930, 452, 54], [990, 462, 44], [1040, 446, 50]] as const) ink.roof(x, y, w, w * 0.42, 0.8);

  // O rio: da montanha ao mar, a única linha azul
  ink.line(
    ink.curve([[262, 128], [300, 232], [372, 318], [480, 342], [560, 320], [650, 336], [740, 392], [800, 436], [786, 478], [850, 512]]),
    9,
    WATER,
    0.9,
  );

  ink.kanji('焔', 372, 122, 62, INK, 0.9);
  ink.kanji('岩根', 978, 196, 58, INK, 0.9);
  ink.kanji('水底', 1146, 428, 58, INK, 0.9);
};

/** 2. O selo: o santuário do deus do rio fechado, e o daimyo diante dele. */
const seal: Painter = (ink) => {
  ink.ridge((x) => 250 + 30 * Math.sin(x / 150) + 16 * Math.sin(x / 47), INK, 0.13, 420, 8);
  // Água atrás e em volta da pedra do santuário
  ink.ridge(() => 452, WATER, 0.42);
  for (let i = 0; i < 8; i++) {
    const y = 472 + ink.rand() * 100;
    const x = 420 + ink.rand() * 760;
    ink.line([[x, y], [x + 70 + ink.rand() * 60, y]], 2, WATER, 0.4);
  }
  // A pedra e o santuário
  ink.shape([[690, 470], [716, 420], [800, 402], [930, 404], [1004, 424], [1030, 470]], INK, 0.55, 3, 2);
  ink.shape([[800, 404], [800, 318], [932, 318], [932, 404]], INK, 0.5, 2);
  ink.shape([[748, 322], [790, 300], [866, 232], [942, 300], [984, 322], [972, 334], [866, 280], [760, 334]], INK, 0.9, 2.5);
  // A porta: papel sem tinta, cruzada pela corda do selo e por três papéis
  ink.shape([[838, 404], [838, 338], [894, 338], [894, 404]], INK, 0.35, 1);
  ink.line(ink.curve([[792, 332], [866, 372], [940, 332]]), 7, OCHRE, 0.95, false);
  ink.line(ink.curve([[800, 398], [866, 356], [932, 398]]), 5, OCHRE, 0.85, false);
  for (const x of [846, 866, 886]) {
    ink.shape([[x - 6, 352], [x + 6, 352], [x + 5, 392], [x - 5, 392]], RED, 0.92, 1);
    ink.line([[x, 358], [x, 386]], 1.6, INK, 0.8, false);
  }
  // O daimyo, de costas, em primeiro plano: elmo com chifres e ombreiras largas
  ink.shape([[150, H], [170, 430], [228, 372], [300, 352], [372, 372], [432, 430], [452, H]], INK, 0.93, 3);
  ink.shape([[196, 392], [150, 400], [118, 470], [176, 480], [214, 430]], INK, 0.93, 2.5);
  ink.shape([[404, 392], [450, 400], [482, 470], [424, 480], [386, 430]], INK, 0.93, 2.5);
  ink.blot(300, 300, 62, 60, INK, 0.95, 1, 0.08);
  ink.shape([[236, 318], [222, 372], [378, 372], [364, 318]], INK, 0.93, 2);
  ink.line(ink.curve([[282, 250], [250, 200], [212, 176]]), 10, INK, 0.93);
  ink.line(ink.curve([[318, 250], [350, 200], [388, 176]]), 10, INK, 0.93);
};

/** 3. Minasoko: a noite em que a água subiu. */
const minasoko: Painter = (ink) => {
  ink.blot(W / 2, 110, 760, 190, INK, 0.2, 4, 0.3);
  ink.ridge((x) => 250 + 34 * Math.sin(x / 170 + 1) + 14 * Math.sin(x / 41), INK, 0.2, 400, 8);
  const water = 352;
  // Telhados e o torii saem da água; o reflexo é a mesma forma, fraca, para baixo
  const roofs = [[250, 150, 84], [470, 110, 60], [1010, 170, 92]] as const;
  for (const [x, w, h] of roofs) {
    ink.roof(x, water + 6, w, h);
    ink.shape([[x - w / 2, water + 8], [x - w * 0.2, water + 8 + h * 0.6], [x + w * 0.2, water + 8 + h * 0.6], [x + w / 2, water + 8]], INK, 0.16, 5);
  }
  ink.torii(700, water + 8, 150, RED, 0.92);
  ink.torii(700, water + 14, -70, RED, 0.16);
  // A água por cima de tudo que fica abaixo da linha
  ink.ridge(() => water, WATER, 0.5);
  ink.ridge(() => water + 110, WATER, 0.22);
  for (let i = 0; i < 16; i++) {
    const y = water + 14 + ink.rand() * 220;
    const x = ink.rand() * (W - 180);
    ink.line([[x, y], [x + 60 + ink.rand() * 110, y]], 2, INK, 0.16);
  }
  // O Mogu, ao longe: o prato, o alto da cabeça e os olhos, com as marolas em volta
  const mx = 1182;
  const my = water + 26;
  ink.blot(mx, my + 4, 25, 11, '#3e6e5e', 0.85, 2, 0.06);
  ink.blot(mx, my - 5, 17, 4.5, INK, 0.8, 1, 0.05);
  for (const side of [-1, 1]) ink.blot(mx + side * 9, my + 5, 2.6, 2.6, INK, 0.95, 1, 0);
  for (const r of [42, 64]) ink.line(ink.curve([[mx - r, my + 14], [mx, my + 14 + r * 0.16], [mx + r, my + 14]]), 1.6, INK, 0.22);
  // Chuva
  for (let i = 0; i < 170; i++) {
    const x = ink.rand() * (W + 80);
    const y = ink.rand() * H;
    const len = 26 + ink.rand() * 44;
    ink.line([[x, y], [x - len * 0.22, y + len]], 1.3, INK, 0.16 + ink.rand() * 0.14, false);
  }
};

/** 4. Iwane: os terraços rachados e o leito seco. */
const iwane: Painter = (ink) => {
  // Sol pálido e poeira
  ink.blot(1040, 110, 70, 70, OCHRE, 0.42, 4, 0.05);
  ink.blot(W / 2, 170, 700, 130, OCHRE, 0.16, 4, 0.35);
  // Terraços: faixas que descem em degraus, cada uma um pouco mais escura que a de trás
  const steps = 6;
  for (let i = 0; i < steps; i++) {
    const y = 232 + i * 56;
    const lean = 0.05 + i * 0.012;
    const top = (x: number): number => y + (x - W / 2) * lean + 9 * Math.sin(x / (70 + i * 13) + i * 2);
    ink.ridge(top, OCHRE, 0.2, undefined, 4);
    ink.line(Array.from({ length: 33 }, (_, k): Point => [k * 40, top(k * 40) + 4 * ink.wobble(k * 40, y, 30)]), 3, INK, 0.5, false);
    // Rachaduras no chão do degrau
    for (let c = 0; c < 7; c++) {
      let x = 40 + ink.rand() * (W - 80);
      let cy = top(x) + 10 + ink.rand() * 14;
      const crack: Point[] = [[x, cy]];
      for (let s = 0; s < 4; s++) {
        x += (ink.rand() - 0.5) * 30;
        cy += 5 + ink.rand() * 8;
        crack.push([x, cy]);
      }
      ink.line(crack, 1.8, INK, 0.5);
    }
  }
  // O leito seco: duas margens de tinta e pedras soltas entre elas, sem água
  const bed = (t: number): Point => [360 + 190 * Math.sin(t * 2.6) + t * 130, 250 + t * 350];
  for (const side of [-1, 1]) {
    ink.line(ink.curve(Array.from({ length: 7 }, (_, k): Point => [bed(k / 6)[0] + side * (22 + k * 11), bed(k / 6)[1]])), 4, INK, 0.6);
  }
  for (let i = 0; i < 26; i++) {
    const t = ink.rand();
    const [x, y] = bed(t);
    ink.blot(x + (ink.rand() - 0.5) * (30 + t * 110), y, 3 + t * 6, 2 + t * 4, INK, 0.55, 1, 0.2);
  }
  // O poço, com o balde caído
  ink.line([[872, 428], [872, 356]], 6, INK, 0.9, false);
  ink.line([[948, 428], [948, 356]], 6, INK, 0.9, false);
  ink.shape([[852, 360], [910, 326], [968, 360], [962, 368], [910, 342], [858, 368]], INK, 0.9, 2);
  ink.shape([[866, 446], [870, 412], [950, 412], [954, 446]], INK, 0.7, 2);
  ink.line([[910, 344], [910, 392]], 1.6, INK, 0.7, false);
  ink.shape([[990, 446], [1006, 428], [1030, 432], [1024, 452]], INK, 0.85, 1.5);
  // Uma árvore seca e o vento levando poeira
  ink.line(ink.curve([[196, 372], [204, 320], [190, 270], [206, 226]]), 8, INK, 0.85);
  ink.line(ink.curve([[200, 300], [236, 272], [262, 236]]), 4, INK, 0.8);
  ink.line(ink.curve([[194, 268], [162, 244], [150, 214]]), 3.5, INK, 0.8);
  for (let i = 0; i < 7; i++) {
    const x = 120 + ink.rand() * 900;
    const y = 150 + ink.rand() * 330;
    ink.line(ink.curve([[x, y], [x + 90, y - 16], [x + 170, y + 4], [x + 250, y - 22]]), 3 + ink.rand() * 4, OCHRE, 0.26);
  }
};

/** 5. Homura: a montanha acordada. */
const homura: Painter = (ink) => {
  // Céu encoberto e fumaça saindo do cume
  ink.blot(W / 2, 110, 780, 210, INK, 0.3, 5, 0.32);
  for (const [x, y, r] of [[652, 62, 26], [700, 40, 38], [776, 30, 50], [872, 38, 58], [980, 34, 64], [1100, 46, 70], [1220, 50, 74], [596, 44, 30], [520, 34, 40], [430, 44, 46]] as const) {
    ink.blot(x, y, r * 1.5, r * 0.7, INK, 0.34, 3, 0.3);
  }
  // A montanha: encostas côncavas, escura no alto e sumindo na névoa embaixo
  const peak = (x: number): number => {
    const d = Math.abs(x - 640);
    return 88 + 420 * (1 - Math.exp(-d / 250)) + (d < 26 ? 8 : 0);
  };
  ink.ridge(peak, INK, 0.9, 640, 7);
  ink.ridge((x) => peak(x) + 60 + 20 * Math.sin(x / 60), INK, 0.3, 620, 10);
  // A lava: o único vermelho do painel, do cume até embaixo
  ink.blot(640, 100, 50, 26, ORANGE, 0.7, 4, 0.2);
  ink.line(ink.curve([[640, 98], [656, 170], [626, 246], [668, 330], [640, 410], [700, 500], [676, 560]]), 11, RED, 0.96);
  ink.line(ink.curve([[628, 250], [580, 320], [560, 400]]), 5, RED, 0.85);
  ink.line(ink.curve([[640, 100], [652, 168], [628, 240]]), 3.5, ORANGE, 0.9);
  // As forjas, em silhueta, com o fogo aceso lá dentro
  for (const [x, w] of [[170, 150], [360, 110], [1000, 140], [1160, 100]] as const) {
    ink.shape([[x - w / 2 + 10, H], [x - w / 2 + 10, 548], [x + w / 2 - 10, 548], [x + w / 2 - 10, H]], INK, 0.9, 2);
    ink.shape([[x - w / 2, 552], [x - w * 0.16, 506], [x + w * 0.16, 506], [x + w / 2, 552]], INK, 0.95, 2);
    ink.blot(x, 574, 9, 8, ORANGE, 0.95, 2, 0.1);
  }
  // Cinza caindo
  for (let i = 0; i < 230; i++) {
    const x = ink.rand() * W;
    const y = ink.rand() * H;
    ink.blot(x, y, 1.2 + ink.rand() * 2.6, 1.2 + ink.rand() * 2.2, INK, 0.2 + ink.rand() * 0.3, 1, 0.3);
  }
};

/** 6. A fogueira: sete anos depois, a Nagi na margem do lago. */
const campfire: Painter = (ink) => {
  const { ctx } = ink;
  const fire: Point = [560, 452];
  // A outra margem, com o pagode
  ink.ridge((x) => 250 + 22 * Math.sin(x / 140 + 2) + 10 * Math.sin(x / 33), INK, 0.55, undefined, 6);
  for (let tier = 0; tier < 3; tier++) {
    const y = 236 - tier * 30;
    const w = 74 - tier * 16;
    ink.shape([[980 - w / 2, y], [980 - w * 0.3, y - 14], [980 + w * 0.3, y - 14], [980 + w / 2, y]], INK, 0.85, 1.5);
    ink.shape([[980 - w * 0.24, y - 14], [980 - w * 0.24, y - 30], [980 + w * 0.24, y - 30], [980 + w * 0.24, y - 14]], INK, 0.8, 1);
  }
  ink.line([[980, 146], [980, 108]], 3, INK, 0.85, false);
  // A noite: uma aguada índigo por cima de tudo, mais leve no lago
  ink.shape([[0, 0], [W, 0], [W, 300], [0, 300]], NIGHT, 0.6, 0);
  ink.ridge((x) => 300 + 5 * Math.sin(x / 90), NIGHT, 0.42);
  ink.ridge((x) => 392 + 12 * Math.sin(x / 210 + 1) + 6 * Math.sin(x / 50), NIGHT, 0.62, undefined, 5);
  for (let i = 0; i < 12; i++) {
    const y = 310 + ink.rand() * 70;
    const x = ink.rand() * (W - 160);
    ink.line([[x, y], [x + 50 + ink.rand() * 90, y]], 1.8, INK, 0.2);
  }
  // A luz da fogueira: a tinta é tirada em volta dela, e o papel aparece
  const glow = ctx.createRadialGradient(fire[0], fire[1] - 20, 16, fire[0], fire[1] - 20, 330);
  glow.addColorStop(0, 'rgb(0 0 0 / 0.95)');
  glow.addColorStop(0.35, 'rgb(0 0 0 / 0.5)');
  glow.addColorStop(1, 'rgb(0 0 0 / 0)');
  ctx.globalCompositeOperation = 'destination-out';
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, W, H);
  ctx.globalCompositeOperation = 'source-over';
  ink.blot(fire[0], fire[1] - 10, 250, 120, ORANGE, 0.22, 4, 0.2);
  // A fogueira: lenha, chama e fagulhas
  ink.line([[fire[0] - 34, fire[1] + 10], [fire[0] + 30, fire[1] - 8]], 8, INK, 0.9, false);
  ink.line([[fire[0] + 34, fire[1] + 10], [fire[0] - 30, fire[1] - 8]], 8, INK, 0.9, false);
  ink.shape([[fire[0] - 24, fire[1]], [fire[0] - 14, fire[1] - 44], [fire[0] - 2, fire[1] - 28], [fire[0] + 6, fire[1] - 78], [fire[0] + 18, fire[1] - 36], [fire[0] + 26, fire[1]]], ORANGE, 0.95, 2);
  ink.shape([[fire[0] - 10, fire[1]], [fire[0] - 2, fire[1] - 24], [fire[0] + 5, fire[1] - 44], [fire[0] + 12, fire[1]]], '#ffc27a', 0.95, 1.5);
  for (let i = 0; i < 16; i++) {
    ink.blot(fire[0] + (ink.rand() - 0.5) * 90, fire[1] - 80 - ink.rand() * 190, 2.2, 2.2, ORANGE, 0.5 + ink.rand() * 0.45, 1, 0);
  }
  // A Nagi, de costas, sentada: capuz, costas, pernas dobradas, a katana atravessada
  const nx = 742;
  const ny = 470;
  ink.shape([[nx - 46, ny + 26], [nx - 40, ny - 4], [nx - 24, ny - 58], [nx + 22, ny - 60], [nx + 40, ny - 6], [nx + 58, ny + 26]], INK, 0.95, 2.5);
  ink.shape([[nx - 70, ny + 30], [nx - 52, ny + 4], [nx + 64, ny + 4], [nx + 92, ny + 30]], INK, 0.95, 2.5);
  ink.blot(nx - 2, ny - 78, 21, 23, INK, 0.97, 1, 0.06);
  ink.line([[nx - 34, ny - 6], [nx + 34, ny - 96]], 4.5, INK, 0.97, false);
  // O lenço laranja: a única cor forte, solto no vento
  ink.line(ink.curve([[nx + 2, ny - 60], [nx + 54, ny - 72], [nx + 104, ny - 58], [nx + 156, ny - 76], [nx + 204, ny - 66]]), 9, ORANGE, 0.98);
  ink.line(ink.curve([[nx - 14, ny - 60], [nx + 4, ny - 54], [nx + 18, ny - 60]]), 9, ORANGE, 0.98, false);
};

const PAINTERS: Record<StoryPanel['id'], Painter> = { river, seal, minasoko, iwane, homura, campfire };
const SEEDS: Record<StoryPanel['id'], number> = { river: 11, seal: 23, minasoko: 37, iwane: 41, homura: 53, campfire: 67 };

/** Pinta um painel da abertura no canvas (que passa a ter ART_WIDTH × ART_HEIGHT). */
export function paintPanel(canvas: HTMLCanvasElement, id: StoryPanel['id']): void {
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  ctx.clearRect(0, 0, W, H);
  PAINTERS[id](new Ink(ctx, SEEDS[id]));
}

import { QUALITY_LEVELS, type GrassDensity, type QualityLevel, type Settings, type ShadowQuality } from './settings';

/** O que o render aplica de fato: sai de um nível de qualidade ou das opções ajustadas à mão. */
export interface GraphicsProfile {
  /** Pixel ratio do render. */
  resolution: number;
  shadows: ShadowQuality;
  /** As árvores projetam sombra (o que mais pesa no passe de sombra). */
  treeShadows: boolean;
  grass: GrassDensity;
  /** Multiplica a distância da névoa do mapa. */
  viewDistance: number;
  /** Multiplica a distância até onde animais e aves são desenhados. */
  wildlifeRange: number;
}

interface LevelSpec extends Omit<GraphicsProfile, 'resolution'> {
  /** Fração da resolução do aparelho. */
  resolution: number;
}

/** A tabela dos níveis: o único lugar onde se decide o que cada um liga. */
export const QUALITY_SPECS: Record<QualityLevel, LevelSpec> = {
  low: { resolution: 0.5, shadows: 'off', treeShadows: false, grass: 'low', viewDistance: 0.7, wildlifeRange: 0.6 },
  medium: { resolution: 0.75, shadows: 'low', treeShadows: false, grass: 'low', viewDistance: 0.85, wildlifeRange: 0.8 },
  high: { resolution: 1, shadows: 'high', treeShadows: true, grass: 'high', viewDistance: 1, wildlifeRange: 1 },
};

const MIN_RESOLUTION = 0.25;

/** Resolução cheia deste aparelho: o pixel ratio da tela, até 2. */
export function deviceResolution(): number {
  const ratio = typeof devicePixelRatio === 'number' ? devicePixelRatio : 1;
  return Math.min(Math.max(ratio, 1), 2);
}

/**
 * O perfil que vale agora. `scale` é a resolução dinâmica do modo automático (1 = a do nível);
 * nos outros modos não entra.
 */
export function resolveGraphics(g: Readonly<Settings['graphics']>, scale = 1, device = deviceResolution()): GraphicsProfile {
  if (g.quality === 'custom') {
    return {
      resolution: g.resolution,
      shadows: g.shadows,
      treeShadows: g.shadows !== 'off',
      grass: g.grass,
      viewDistance: g.viewDistance,
      wildlifeRange: g.viewDistance,
    };
  }
  const auto = g.quality === 'auto';
  const spec = QUALITY_SPECS[auto ? (g.autoLevel ?? 'high') : g.quality];
  return { ...spec, resolution: Math.max(MIN_RESOLUTION, device * spec.resolution * (auto ? scale : 1)) };
}

/** O que dá para saber do aparelho antes de medir qualquer quadro. */
export interface DeviceHints {
  /** `navigator.deviceMemory`, em GB (só alguns navegadores dizem). */
  memory?: number;
  /** `navigator.hardwareConcurrency`. */
  cores?: number;
  /** Tela de toque sem mouse: celular ou tablet. */
  coarse?: boolean;
  /** Nome da placa de vídeo (WEBGL_debug_renderer_info), quando o navegador conta. */
  gpu?: string;
}

const SOFTWARE_GPU = /swiftshader|llvmpipe|softpipe|software|basic render/i;
const MODEST_GPU = /intel.*(hd|uhd) graphics|mali|adreno|powervr|videocore/i;

/**
 * Nível de partida do modo automático. É só um palpite para o primeiro quadro não engasgar:
 * quem decide de verdade é o `QualityGovernor`, medindo.
 */
export function guessLevel(hints: DeviceHints): QualityLevel {
  if (hints.gpu && SOFTWARE_GPU.test(hints.gpu)) return 'low';
  if ((hints.memory ?? 8) <= 2 || (hints.cores ?? 8) <= 2) return 'low';
  if (hints.coarse || (hints.memory ?? 8) <= 4 || (hints.cores ?? 8) <= 4) return 'medium';
  if (hints.gpu && MODEST_GPU.test(hints.gpu)) return 'medium';
  return 'high';
}

/** Lê do navegador o que ele contar. `gl`: o contexto do render, para o nome da placa. */
export function readDeviceHints(gl?: WebGLRenderingContext | WebGL2RenderingContext): DeviceHints {
  const nav = (typeof navigator === 'undefined' ? {} : navigator) as Navigator & { deviceMemory?: number };
  const hints: DeviceHints = {
    memory: nav.deviceMemory,
    cores: nav.hardwareConcurrency,
    coarse: typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches,
  };
  try {
    const info = gl?.getExtension('WEBGL_debug_renderer_info');
    if (gl && info) hints.gpu = String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL));
  } catch {
    // Navegador que esconde a placa: o palpite sai sem ela
  }
  return hints;
}

export interface GovernorOptions {
  /** Quadros por segundo que se quer manter. */
  targetFps: number;
  /** Piso da resolução dinâmica, como fração da resolução do nível. */
  minScale: number;
  /** Tempo medido antes de cada decisão (s). */
  window: number;
  /** Espera, com o quadro estável, antes de tentar subir a resolução (s); dobra a cada tentativa que falha. */
  scaleWait: number;
  /** A mesma espera para tentar subir de nível (s). */
  levelWait: number;
  /** Tempo no piso da resolução, ainda acima do orçamento, antes de descer de nível (s). */
  floorWait: number;
}

const DEFAULTS: GovernorOptions = { targetFps: 60, minScale: 0.6, window: 0.5, scaleWait: 3, levelWait: 20, floorWait: 3 };
/** Passo da resolução dinâmica. */
const STEP = 0.05;
/** Acima de `orçamento × OVER` o quadro está lento demais. */
const OVER = 1.12;
/** Quadro mais longo que isto, sozinho, é engasgo (carga, aba em segundo plano), não desempenho. */
const HITCH = 0.2;
/** Uma subida vale como tentativa durante este tempo: se o quadro cair nele, ela é desfeita. */
const PROBE_WATCH = 2.5;
const MAX_WAIT = 320;

interface Snapshot {
  level: QualityLevel;
  scale: number;
}

/**
 * Mantém o quadro fluido no modo automático. Recebe a duração de cada quadro e decide o nível de
 * qualidade e a resolução dinâmica:
 *
 * - quadro lento: desce primeiro a resolução; no piso e ainda lento, desce um nível;
 * - quadro estável: sobe a resolução aos poucos e, com ela cheia, tenta o nível de cima.
 *
 * Com vsync não dá para medir folga, então toda subida é uma tentativa: se o quadro cair logo
 * depois, ela é desfeita e a próxima espera o dobro. É o que faz o ajuste assentar em vez de
 * oscilar. E se descer não melhora nada (navegador limitado a 30 fps, por exemplo), o que foi
 * tirado volta e o orçamento passa a ser o tempo de quadro que o aparelho entrega.
 */
export class QualityGovernor {
  level: QualityLevel;
  /** Resolução dinâmica: fração da resolução do nível. */
  scale = 1;

  private readonly opts: GovernorOptions;
  private budget: number;
  private time = 0;
  private frames = 0;
  private quiet = 0;
  private slow = 0;
  private stable = 0;
  private atFloor = 0;
  private scaleWait: number;
  private levelWait: number;
  /** Subida ainda em observação: para onde voltar se ela falhar. */
  private probe: (Snapshot & { kind: 'scale' | 'level'; watch: number }) | null = null;
  /** Descida em andamento: de onde partiu, para conferir se está adiantando. */
  private trial: (Snapshot & { avg: number; leveled: boolean }) | null = null;

  constructor(level: QualityLevel, opts: Partial<GovernorOptions> = {}) {
    this.level = level;
    this.opts = { ...DEFAULTS, ...opts };
    this.budget = 1 / this.opts.targetFps;
    this.scaleWait = this.opts.scaleWait;
    this.levelWait = this.opts.levelWait;
  }

  /** Quadros por segundo que o ajuste está perseguindo agora. */
  get target(): number {
    return 1 / this.budget;
  }

  /** Ignora os próximos `seconds`: troca de mapa, aba voltando, sombra sendo refeita. */
  hold(seconds = 2): void {
    this.quiet = Math.max(this.quiet, seconds);
    this.time = 0;
    this.frames = 0;
  }

  /** Recomeça de um nível (o jogador voltou ao automático, por exemplo). */
  reset(level: QualityLevel): void {
    this.level = level;
    this.scale = 1;
    this.budget = 1 / this.opts.targetFps;
    this.stable = this.atFloor = 0;
    this.scaleWait = this.opts.scaleWait;
    this.levelWait = this.opts.levelWait;
    this.probe = this.trial = null;
    this.hold();
  }

  /** Um quadro de `dt` segundos. Devolve true quando o nível ou a resolução mudaram. */
  sample(dt: number): boolean {
    if (!(dt > 0)) return false;
    if (this.quiet > 0) {
      this.quiet -= Math.min(dt, HITCH);
      return false;
    }
    // Um quadro longo isolado é engasgo; vários seguidos são o aparelho mesmo
    if (dt > HITCH && ++this.slow < 3) return false;
    if (dt <= HITCH) this.slow = 0;
    this.time += dt;
    this.frames++;
    if (this.time < this.opts.window || this.frames < 4) return false;
    const avg = this.time / this.frames;
    const span = this.time;
    this.time = 0;
    this.frames = 0;
    return this.decide(avg, span);
  }

  private decide(avg: number, span: number): boolean {
    const base = 1 / this.opts.targetFps;
    // O aparelho mostrou que entrega mais do que se supunha: o orçamento aperta de novo
    if (avg < this.budget * 0.8) this.budget = Math.max(base, avg);

    if (avg <= this.budget * OVER) {
      this.trial = null;
      this.atFloor = 0;
      this.stable += span;
      if (this.probe && (this.probe.watch -= span) <= 0) {
        // A subida se sustentou: a próxima não precisa esperar mais
        if (this.probe.kind === 'scale') this.scaleWait = this.opts.scaleWait;
        else this.levelWait = this.opts.levelWait;
        this.probe = null;
      }
      return this.raise();
    }

    this.stable = 0;
    if (this.probe) {
      // A subida não coube: volta, e a próxima tentativa demora o dobro
      if (this.probe.kind === 'scale') this.scaleWait = Math.min(MAX_WAIT, this.scaleWait * 2);
      else this.levelWait = Math.min(MAX_WAIT, this.levelWait * 2);
      this.restore(this.probe);
      this.probe = null;
      return true;
    }
    return this.lower(avg, span);
  }

  private raise(): boolean {
    if (this.scale < 1) {
      if (this.stable < this.scaleWait) return false;
      this.probe = { level: this.level, scale: this.scale, kind: 'scale', watch: PROBE_WATCH };
      this.scale = round(Math.min(1, this.scale + STEP));
      this.stable = 0;
      this.hold(0.25);
      return true;
    }
    const i = QUALITY_LEVELS.indexOf(this.level);
    if (i >= QUALITY_LEVELS.length - 1 || this.stable < this.levelWait) return false;
    this.probe = { level: this.level, scale: this.scale, kind: 'level', watch: PROBE_WATCH };
    this.setLevel(QUALITY_LEVELS[i + 1]);
    this.stable = 0;
    return true;
  }

  private lower(avg: number, span: number): boolean {
    if (this.trial && avg < this.trial.avg * 0.93) this.trial = null;
    const i = QUALITY_LEVELS.indexOf(this.level);
    const floor = this.scale <= this.opts.minScale + 1e-6;
    // Só se conclui no piso: logo depois de trocar de nível a resolução final ainda é a mesma
    if (this.trial && floor && (this.trial.leveled || i === 0)) {
      // Desceu resolução e nível e o quadro não melhorou: o limite não é o desenho. Devolve o
      // que tirou e passa a perseguir o tempo de quadro que o aparelho entrega.
      this.budget = avg;
      this.restore(this.trial);
      this.trial = null;
      return true;
    }
    if (!floor) {
      this.trial ??= { level: this.level, scale: this.scale, avg, leveled: false };
      // Muito acima do orçamento, desce de dois em dois
      this.scale = round(Math.max(this.opts.minScale, this.scale - (avg > this.budget * 1.4 ? 2 * STEP : STEP)));
      this.hold(0.25);
      return true;
    }
    if (i === 0) return false;
    this.atFloor += span;
    if (this.atFloor < this.opts.floorWait) return false;
    this.trial ??= { level: this.level, scale: this.scale, avg, leveled: false };
    this.trial.leveled = true;
    this.atFloor = 0;
    this.setLevel(QUALITY_LEVELS[i - 1]);
    return true;
  }

  /** Troca de nível sem mudar a resolução final: quem sobe ou desce é o resto. */
  private setLevel(next: QualityLevel): void {
    const pixels = QUALITY_SPECS[this.level].resolution * this.scale;
    this.level = next;
    this.scale = round(Math.min(1, Math.max(this.opts.minScale, pixels / QUALITY_SPECS[next].resolution)));
    this.hold(1.5);
  }

  private restore(to: Snapshot): void {
    const leveled = to.level !== this.level;
    this.level = to.level;
    this.scale = to.scale;
    this.atFloor = 0;
    this.hold(leveled ? 1.5 : 0.25);
  }
}

function round(v: number): number {
  return Math.round(v * 100) / 100;
}

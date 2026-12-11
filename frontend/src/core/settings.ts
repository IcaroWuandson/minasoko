import { DEFAULT_BINDINGS, validBindings, type Bindings } from '../data/bindings';

export type ShadowQuality = 'off' | 'low' | 'high';
export type GrassDensity = 'off' | 'low' | 'high';
/** Nível de qualidade: um conjunto pronto de resolução, sombras, grama e alcance (core/quality.ts). */
export type QualityLevel = 'low' | 'medium' | 'high';
/** `auto`: o jogo escolhe o nível pelo tempo de quadro; `custom`: valem os campos ajustados à mão. */
export type QualityMode = 'auto' | QualityLevel | 'custom';

export interface Settings {
  graphics: {
    quality: QualityMode;
    /** Nível em que o modo automático está (null: ainda não escolheu neste navegador). */
    autoLevel: QualityLevel | null;
    // Resolução, sombras, grama e distância: valem com `quality: 'custom'`
    /** Resolução interna (pixel ratio do render): menos que 1 dá o ar de console antigo. */
    resolution: number;
    shadows: ShadowQuality;
    /** Quanta grama é desenhada, e até que distância. */
    grass: GrassDensity;
    /** Multiplica a distância da névoa da fase. */
    viewDistance: number;
    /** Contador de quadros por segundo no canto da tela. */
    showFps: boolean;
  };
  camera: {
    mouseSensitivity: number;
    stickSensitivity: number;
    invertY: boolean;
    fov: number;
  };
  audio: {
    master: number;
    music: number;
    sfx: number;
    /** As falas da Nagi escritas na base da tela. */
    subtitles: boolean;
  };
  bindings: Bindings;
}

export type SettingsSection = keyof Settings;

/** Limites dos valores numéricos: valem para a tela de configurações e para dados lidos do disco. */
export const SETTINGS_RANGE = {
  graphics: { resolution: [0.25, 2, 0.05], viewDistance: [0.5, 1.5, 0.05] },
  camera: { mouseSensitivity: [0.2, 3, 0.05], stickSensitivity: [0.2, 3, 0.05], fov: [40, 100, 1] },
  audio: { master: [0, 1, 0.05], music: [0, 1, 0.05], sfx: [0, 1, 0.05] },
} as const;

const SHADOWS: readonly ShadowQuality[] = ['off', 'low', 'high'];
const GRASS: readonly GrassDensity[] = ['off', 'low', 'high'];
export const QUALITY_LEVELS: readonly QualityLevel[] = ['low', 'medium', 'high'];
export const QUALITY_MODES: readonly QualityMode[] = ['auto', 'low', 'medium', 'high', 'custom'];
const STORAGE_KEY = 'minasoko.settings.v1';

/** O mínimo de `Storage` que a loja usa; nos testes entra um objeto falso. */
export type SettingsStorage = Pick<Storage, 'getItem' | 'setItem'>;

/** `pixelRatio`: resolução inicial, a do aparelho (limitada), para o jogo abrir como abria antes. */
export function createDefaults(pixelRatio = 1): Settings {
  return {
    graphics: {
      quality: 'auto',
      autoLevel: null,
      resolution: clamp(pixelRatio, 0.25, 2),
      shadows: 'high',
      grass: 'high',
      viewDistance: 1,
      showFps: false,
    },
    camera: { mouseSensitivity: 1, stickSensitivity: 1, invertY: false, fov: 60 },
    audio: { master: 1, music: 0.8, sfx: 1, subtitles: true },
    bindings: { ...DEFAULT_BINDINGS },
  };
}

/** Mescla dados de fora com os padrões: o que falta ou não faz sentido volta ao padrão. */
export function sanitize(raw: unknown, defaults: Settings): Settings {
  const out = clone(defaults);
  if (typeof raw !== 'object' || raw === null) return out;
  const r = raw as Record<string, unknown>;
  for (const section of ['graphics', 'camera', 'audio'] as const) {
    const src = r[section];
    if (typeof src !== 'object' || src === null) continue;
    const ranges = SETTINGS_RANGE[section] as Record<string, readonly [number, number, number]>;
    const dst = out[section] as Record<string, unknown>;
    for (const [key, [min, max]] of Object.entries(ranges)) {
      const v = (src as Record<string, unknown>)[key];
      if (typeof v === 'number' && Number.isFinite(v)) dst[key] = clamp(v, min, max);
    }
  }
  const g = r.graphics as Record<string, unknown> | undefined;
  if (g && SHADOWS.includes(g.shadows as ShadowQuality)) out.graphics.shadows = g.shadows as ShadowQuality;
  if (g && GRASS.includes(g.grass as GrassDensity)) out.graphics.grass = g.grass as GrassDensity;
  if (g && QUALITY_MODES.includes(g.quality as QualityMode)) out.graphics.quality = g.quality as QualityMode;
  else if (g) {
    // Salvo antes de existir a qualidade automática: quem já tinha mexido nas opções fica com elas
    const d = createDefaults().graphics;
    const touched = out.graphics.shadows !== d.shadows || out.graphics.grass !== d.grass || out.graphics.viewDistance !== d.viewDistance;
    out.graphics.quality = touched ? 'custom' : 'auto';
  }
  if (g && (g.autoLevel === null || QUALITY_LEVELS.includes(g.autoLevel as QualityLevel))) out.graphics.autoLevel = g.autoLevel as QualityLevel | null;
  if (g && typeof g.showFps === 'boolean') out.graphics.showFps = g.showFps;
  const c = r.camera as Record<string, unknown> | undefined;
  if (c && typeof c.invertY === 'boolean') out.camera.invertY = c.invertY;
  const a = r.audio as Record<string, unknown> | undefined;
  if (a && typeof a.subtitles === 'boolean') out.audio.subtitles = a.subtitles;
  if (validBindings(r.bindings)) {
    // Copia só as ações conhecidas, na ordem dos padrões
    for (const a of Object.keys(out.bindings) as (keyof Bindings)[]) out.bindings[a] = r.bindings[a];
  }
  return out;
}

type Listener = (settings: Settings) => void;

/**
 * Configurações do jogador, salvas no navegador a cada mudança.
 * Quem depende delas (render, câmera, input, áudio) assina com `subscribe`.
 */
export class SettingsStore {
  private current: Settings;
  private readonly listeners = new Set<Listener>();

  constructor(
    private readonly storage: SettingsStorage | null = null,
    private readonly defaults: Settings = createDefaults(),
  ) {
    this.current = sanitize(this.read(), defaults);
  }

  get value(): Readonly<Settings> {
    return this.current;
  }

  update<S extends SettingsSection>(section: S, patch: Partial<Settings[S]>): void {
    this.current = sanitize({ ...this.current, [section]: { ...this.current[section], ...patch } }, this.current);
    this.commit();
  }

  /** Volta uma seção (ou tudo) ao padrão. */
  reset(section?: SettingsSection): void {
    const fresh = clone(this.defaults);
    this.current = section ? { ...this.current, [section]: fresh[section] } : fresh;
    this.commit();
  }

  subscribe(fn: Listener): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  private commit(): void {
    try {
      this.storage?.setItem(STORAGE_KEY, JSON.stringify(this.current));
    } catch {
      // Sem espaço ou navegação privada: as configurações valem só nesta sessão
    }
    for (const fn of this.listeners) fn(this.current);
  }

  private read(): unknown {
    try {
      const text = this.storage?.getItem(STORAGE_KEY);
      return text ? JSON.parse(text) : null;
    } catch {
      return null;
    }
  }
}

/** `localStorage`, ou null onde ele não existe ou está bloqueado. */
export function browserStorage(): SettingsStorage | null {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage;
  } catch {
    return null;
  }
}

function clamp(v: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, v));
}

function clone(s: Settings): Settings {
  return {
    graphics: { ...s.graphics },
    camera: { ...s.camera },
    audio: { ...s.audio },
    bindings: { ...s.bindings },
  };
}

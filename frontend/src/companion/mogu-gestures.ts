import type { MoguAct } from './bond-director';

/**
 * Os gestos do Mogu: é com eles (e com os sons) que ele fala. Cada gesto é uma conta sobre o
 * tempo, sem poses-chave: devolve quanto somar à pose de andar/parado (characters/biped-pose.ts).
 * Tudo entra e sai suave, então um gesto pode começar e ser largado a qualquer instante.
 */
export interface GestureFrame {
  /** 0 a 1: curvado para a frente (a reverência do bípede). */
  bow: number;
  /** Cabeça: para baixo (graus, somado) e tombada para o lado. */
  headPitch: number;
  headRoll: number;
  /** 0 a 1: quanto a cabeça larga a Nagi para virar para `headYaw` (graus, em relação ao corpo). */
  look: number;
  headYaw: number;
  /** 0 a 1: quanto a cabeça vira para o alvo do gesto (o que ele aponta). */
  toTarget: number;
  /** Braços: [para a frente/cima, para fora] do braço e a dobra do cotovelo, em graus somados. */
  armL: [number, number];
  armR: [number, number];
  foreL: number;
  foreR: number;
  /** Tronco para trás (graus) e o corpo para cima (m). */
  lean: number;
  hop: number;
}

export function restGesture(): GestureFrame {
  return { bow: 0, headPitch: 0, headRoll: 0, look: 0, headYaw: 0, toTarget: 0, armL: [0, 0], armR: [0, 0], foreL: 0, foreR: 0, lean: 0, hop: 0 };
}

/** Duração (s) de cada gesto. */
export const GESTURE_TIME: Record<MoguAct, number> = {
  bow: 2.4,
  nod: 1.3,
  point: 3.2,
  coverHead: 2.6,
  tug: 2.2,
  hop: 1.5,
  tilt: 2.4,
  flinch: 1.3,
  lookAround: 3.6,
  fixDish: 2.4,
  peek: 2.6,
};

/** Gestos em que ele vira o corpo para quem (ou o quê) o gesto se dirige. */
export const FACING_ACTS: ReadonlySet<MoguAct> = new Set<MoguAct>(['bow', 'nod', 'point', 'tug', 'peek']);

/** Instante (s) da reverência em que o prato derrama. */
export const BOW_SPILL_AT = 0.95;

function smooth(x: number): number {
  const t = Math.min(1, Math.max(0, x));
  return t * t * (3 - 2 * t);
}

/** Sobe em `rise` segundos, fica, e desce nos últimos `fall` segundos de `total`. */
function envelope(t: number, total: number, rise: number, fall: number): number {
  return smooth(t / rise) * smooth((total - t) / fall);
}

/** Preenche `out` com o gesto `act` no instante `t` (s). */
export function sampleGesture(act: MoguAct, t: number, out: GestureFrame): GestureFrame {
  Object.assign(out, restGesture());
  const total = GESTURE_TIME[act];
  if (t < 0 || t >= total) return out;
  switch (act) {
    case 'bow': {
      // Reverência funda, de mãos coladas ao corpo
      out.bow = envelope(t, total, 0.7, 0.7);
      break;
    }
    case 'nod': {
      out.bow = 0.42 * envelope(t, total, 0.4, 0.5);
      break;
    }
    case 'point': {
      // Braço direito esticado para o perigo; a cabeça vai do alvo para a Nagi e volta
      const w = envelope(t, total, 0.35, 0.5);
      out.armR = [-84 * w, -6 * w];
      out.foreR = 12 * w;
      out.armL = [-10 * w, 6 * w];
      out.lean = -3 * w;
      out.toTarget = w * (1 - smooth((t - 1.3) / 0.3) * smooth((2.2 - t) / 0.3));
      break;
    }
    case 'coverHead': {
      // As duas mãos sobre o prato, encolhido
      const w = envelope(t, total, 0.4, 0.6);
      out.armL = [-128 * w, -20 * w];
      out.armR = [-128 * w, 20 * w];
      out.foreL = out.foreR = -72 * w;
      out.headPitch = 14 * w;
      out.bow = 0.2 * w;
      break;
    }
    case 'tug': {
      // Puxa a manga: mãos à frente, dois puxões para trás
      const w = envelope(t, total, 0.3, 0.4);
      const pull = Math.max(0, Math.sin((t - 0.4) * Math.PI * 2 * 1.4)) * smooth((t - 0.4) / 0.1) * smooth((1.9 - t) / 0.2);
      out.armL = [(-58 + 20 * pull) * w, -8 * w];
      out.armR = [(-58 + 20 * pull) * w, 8 * w];
      out.foreL = out.foreR = (-30 - 34 * pull) * w;
      out.lean = -9 * pull * w;
      out.headPitch = -8 * w;
      break;
    }
    case 'hop': {
      // Dois pulinhos de braços abertos
      const w = envelope(t, total, 0.2, 0.3);
      const beat = Math.abs(Math.sin((t / total) * Math.PI * 2));
      out.hop = 0.13 * beat * w;
      out.armL = [-20 * w, (38 + 22 * beat) * w];
      out.armR = [-20 * w, -(38 + 22 * beat) * w];
      out.headPitch = -6 * w;
      break;
    }
    case 'tilt': {
      // Cabeça tombada de lado, curioso
      const w = envelope(t, total, 0.4, 0.6);
      out.headRoll = 29 * w;
      out.headPitch = -4 * w;
      break;
    }
    case 'flinch': {
      // Susto: encolhe e protege a cabeça, depois espia
      const w = envelope(t, total, 0.2, 0.55);
      out.armL = [-118 * w, -10 * w];
      out.armR = [-118 * w, 10 * w];
      out.foreL = out.foreR = -70 * w;
      out.bow = 0.3 * w;
      out.headPitch = 10 * w;
      out.lean = -4 * w;
      break;
    }
    case 'lookAround': {
      // Olha o lugar novo: um lado, o outro, e de volta para ela
      const w = envelope(t, total, 0.5, 0.7);
      out.look = w;
      out.headYaw = 58 * Math.sin((t / total) * Math.PI * 2) * w;
      out.headPitch = -6 * w;
      break;
    }
    case 'fixDish': {
      // Uma mão sobe e ajeita o prato
      const w = envelope(t, total, 0.45, 0.55);
      const pat = Math.sin(t * 9) * smooth((t - 0.6) / 0.2) * smooth((1.7 - t) / 0.2);
      out.armL = [(-136 + 5 * pat) * w, -22 * w];
      out.foreL = (-74 + 9 * pat) * w;
      out.headRoll = -6 * w;
      out.headPitch = 5 * w;
      break;
    }
    case 'peek': {
      // Inclina o corpo para espiar o lenço dela, de cabeça torta
      const w = envelope(t, total, 0.5, 0.6);
      out.bow = 0.48 * w;
      out.headPitch = -34 * w;
      out.headRoll = 17 * w;
      break;
    }
  }
  return out;
}

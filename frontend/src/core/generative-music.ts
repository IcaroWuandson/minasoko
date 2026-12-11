import { Perlin } from './noise';

/**
 * Música composta na hora com Web Audio: nenhum arquivo de áudio.
 * Um bordão grave, frases esparsas de corda dedilhada (koto) e notas longas de flauta
 * (shakuhachi), numa escala pentatônica japonesa. A melodia segue um Perlin noise, então
 * caminha com naturalidade e nunca repete igual. Cada música é uma "partitura" (`Score`)
 * com a escala, o andamento e os volumes; o motor é o mesmo.
 */
export interface Score {
  /** Semente do Perlin: muda a melodia. */
  seed: number;
  /** Semitons da escala dentro da oitava, a partir do ré. */
  semitones: readonly number[];
  /** Volume geral desta música, antes do canal de música. */
  level: number;
  fadeIn: number;
  fadeOut: number;
  /** Notas graves contínuas: frequência (Hz) e volume. */
  drones: readonly (readonly [number, number])[];
  koto: {
    /** Nota em torno da qual a melodia passeia (índice na escala de três oitavas) e até onde vai. */
    center: number;
    range: number;
    volume: number;
    /** Quanto a nota demora a morrer (s). */
    decay: number;
    /** Espaço entre notas dentro de uma frase: mínimo e variação (s). */
    noteGap: readonly [number, number];
    /** Silêncio entre frases: mínimo e variação (s). */
    phraseGap: readonly [number, number];
    /** -1 a 1: quanto maior, mais longas as frases e mais raros os silêncios. */
    phraseLength: number;
  };
  flute: {
    /** Notas que a flauta sustenta (índices na escala). */
    notes: readonly number[];
    volume: number;
    /** Quando entra a primeira nota (s). */
    first: number;
    /** Espera entre notas e duração de cada uma: mínimo e variação (s). */
    gap: readonly [number, number];
    duration: readonly [number, number];
  };
  echo: { time: number; feedback: number; wet: number };
}

const D3 = 146.83;
const LOOKAHEAD = 1.2; // quanto à frente as notas são agendadas (s)

/** Menu: escala "in" (ré, mi bemol, sol, lá, si bemol), escura e contemplativa. */
export const MENU_SCORE: Score = {
  seed: 808,
  semitones: [0, 1, 5, 7, 8],
  level: 0.9,
  fadeIn: 2.5,
  fadeOut: 0.9,
  drones: [
    [73.42, 0.07],
    [110, 0.04],
    [D3 * 1.003, 0.022],
  ],
  koto: { center: 7, range: 15, volume: 0.11, decay: 2.2, noteGap: [0.5, 0.55], phraseGap: [2.8, 4], phraseLength: 0.12 },
  flute: { notes: [5, 7, 8, 10], volume: 0.085, first: 7, gap: [15, 8], duration: [3.4, 1.5] },
  echo: { time: 0.43, feedback: 0.34, wet: 0.38 },
};

/**
 * Jogo: escala "yō" (ré, mi, sol, lá, si), a das canções do campo: clara e serena.
 * Mais baixa e mais espaçada que a do menu, com a flauta à frente e o bordão quase sumido,
 * para ficar ao fundo sem brigar com os passos e o vento.
 */
export const GAME_SCORE: Score = {
  seed: 1603,
  semitones: [0, 2, 5, 7, 9],
  level: 0.62,
  fadeIn: 5,
  fadeOut: 1.3,
  drones: [
    [73.42, 0.03],
    [110, 0.018],
  ],
  koto: { center: 6, range: 11, volume: 0.075, decay: 3, noteGap: [0.75, 0.8], phraseGap: [4.5, 6], phraseLength: -0.02 },
  flute: { notes: [5, 7, 8, 10, 12], volume: 0.075, first: 3.5, gap: [10, 7], duration: [4.6, 2.2] },
  echo: { time: 0.52, feedback: 0.4, wet: 0.46 },
};

/**
 * Abertura: a escala "in" do menu, mais devagar ainda e quase só flauta, para a voz do narrador
 * (o texto) ficar à frente.
 */
export const STORY_SCORE: Score = {
  seed: 2707,
  semitones: [0, 1, 5, 7, 8],
  level: 0.8,
  fadeIn: 3,
  fadeOut: 1.6,
  drones: [
    [73.42, 0.06],
    [110, 0.025],
  ],
  koto: { center: 5, range: 9, volume: 0.07, decay: 3.4, noteGap: [1.1, 0.9], phraseGap: [6, 6], phraseLength: -0.1 },
  flute: { notes: [3, 5, 7, 8, 10], volume: 0.095, first: 1.5, gap: [7, 5], duration: [5, 2.5] },
  echo: { time: 0.56, feedback: 0.42, wet: 0.5 },
};

export class GenerativeMusic {
  private readonly noise: Perlin;
  private readonly scale: number[];
  private bus: GainNode | null = null;
  private mix: GainNode | null = null;
  private drones: OscillatorNode[] = [];
  private breath: AudioBuffer | null = null;
  private step = 0;
  private nextNote = 0;
  private nextFlute = 0;

  /** `output`: o canal de música, que já obedece aos volumes do jogador. */
  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly output: AudioNode,
    private readonly score: Score,
  ) {
    this.noise = new Perlin(score.seed);
    // Três oitavas a partir do ré 3, mais o ré 6
    this.scale = [0, 1, 2].flatMap((octave) => score.semitones.map((s) => D3 * 2 ** (octave + s / 12))).concat(D3 * 8);
  }

  get playing(): boolean {
    return this.bus !== null;
  }

  /** Começa a tocar, entrando aos poucos. Chamar de novo enquanto toca não faz nada. */
  start(): void {
    if (this.bus) return;
    const { ctx, score } = this;
    const t = ctx.currentTime;
    const bus = ctx.createGain();
    bus.gain.setValueAtTime(0.0001, t);
    bus.gain.exponentialRampToValueAtTime(score.level, t + score.fadeIn);
    bus.connect(this.output);

    // Eco: dá a sensação de espaço aberto
    const mix = ctx.createGain();
    const delay = ctx.createDelay(1);
    delay.delayTime.value = score.echo.time;
    const feedback = ctx.createGain();
    feedback.gain.value = score.echo.feedback;
    const damp = ctx.createBiquadFilter();
    damp.type = 'lowpass';
    damp.frequency.value = 1700;
    const wet = ctx.createGain();
    wet.gain.value = score.echo.wet;
    mix.connect(bus);
    mix.connect(delay);
    delay.connect(damp).connect(feedback).connect(delay);
    delay.connect(wet).connect(bus);

    // Bordão, com uma respiração lenta em cada nota
    this.drones = [];
    score.drones.forEach(([freq, volume], i) => {
      const osc = ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.value = freq;
      const gain = ctx.createGain();
      gain.gain.value = volume;
      const swell = ctx.createOscillator();
      swell.frequency.value = 0.05 + i * 0.023;
      const depth = ctx.createGain();
      depth.gain.value = volume * 0.45;
      swell.connect(depth).connect(gain.gain);
      osc.connect(gain).connect(bus);
      osc.start(t);
      swell.start(t);
      this.drones.push(osc, swell);
    });

    this.bus = bus;
    this.mix = mix;
    this.nextNote = t + 1.2;
    this.nextFlute = t + score.flute.first;
  }

  /** Sai aos poucos e para. A melodia continua de onde parou na próxima vez. */
  stop(): void {
    const { bus } = this;
    if (!bus) return;
    const t = this.ctx.currentTime;
    const { fadeOut } = this.score;
    bus.gain.cancelScheduledValues(t);
    bus.gain.setValueAtTime(Math.max(0.0001, bus.gain.value), t);
    bus.gain.exponentialRampToValueAtTime(0.0001, t + fadeOut);
    for (const osc of this.drones) osc.stop(t + fadeOut + 0.1);
    this.drones = [];
    this.bus = null;
    this.mix = null;
    // As notas já agendadas terminam dentro do bus, que é desligado depois do fade
    setTimeout(() => bus.disconnect(), (fadeOut + 0.3) * 1000);
  }

  /** Todo frame, enquanto toca: agenda as próximas notas. */
  update(): void {
    this.schedule(this.ctx.currentTime + LOOKAHEAD);
  }

  /** Agenda tudo o que começa antes de `until` (tempo do contexto de áudio). */
  schedule(until: number): void {
    if (!this.mix) return;
    const { koto, flute } = this.score;
    const top = this.scale.length - 1;
    const octave = this.score.semitones.length;
    while (this.nextNote < until) {
      const s = this.step++;
      const contour = this.noise.noise1(s * 0.31); // sobe e desce da melodia
      const index = Math.min(top, Math.max(0, Math.round(koto.center + contour * koto.range)));
      const volume = koto.volume * (1 + 0.6 * this.noise.noise1(s * 1.3 + 9));
      this.pluck(this.nextNote, this.scale[index], volume);
      // De vez em quando, a mesma nota uma oitava abaixo, como duas cordas juntas
      if (s % 5 === 2 && index >= octave) this.pluck(this.nextNote + 0.02, this.scale[index - octave], volume * 0.6);
      // Ritmo: notas próximas dentro da frase, silêncio comprido entre frases
      const pace = this.noise.noise1(s * 0.83 + 50);
      this.nextNote +=
        pace > koto.phraseLength ? koto.phraseGap[0] + pace * koto.phraseGap[1] : koto.noteGap[0] + (pace + 0.6) * koto.noteGap[1];
    }
    while (this.nextFlute < until) {
      const pick = this.noise.noise1(this.nextFlute * 0.11 + 3);
      const n = flute.notes.length;
      const index = flute.notes[Math.min(n - 1, Math.max(0, Math.floor((pick * 0.9 + 0.5) * n)))];
      this.flute(this.nextFlute, this.scale[index], flute.duration[0] + pick * flute.duration[1]);
      this.nextFlute += flute.gap[0] + pick * flute.gap[1];
    }
  }

  /** Corda dedilhada, com cauda longa. */
  private pluck(t: number, freq: number, volume: number): void {
    const { ctx } = this;
    const { decay } = this.score.koto;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(Math.max(0.001, volume), t + 0.004);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + decay);
    const tone = ctx.createBiquadFilter();
    tone.type = 'lowpass';
    tone.frequency.setValueAtTime(freq * 8, t);
    tone.frequency.exponentialRampToValueAtTime(freq * 1.6, t + decay * 0.7);
    tone.connect(gain).connect(this.mix!);
    [
      [1, 1],
      [2.004, 0.3],
      [3.01, 0.12],
    ].forEach(([ratio, level]) => {
      const osc = ctx.createOscillator();
      osc.type = 'triangle';
      // O dedo estica a corda: a nota entra um pouco alta e assenta
      osc.frequency.setValueAtTime(freq * ratio * 1.015, t);
      osc.frequency.exponentialRampToValueAtTime(freq * ratio, t + 0.05);
      const partial = ctx.createGain();
      partial.gain.value = level;
      osc.connect(partial).connect(tone);
      osc.start(t);
      osc.stop(t + decay + 0.05);
    });
  }

  /** Flauta: nota longa que entra por baixo, com vibrato que cresce e um sopro de ruído. */
  private flute(t: number, freq: number, duration: number): void {
    const { ctx } = this;
    const { volume } = this.score.flute;
    const end = t + duration;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.linearRampToValueAtTime(volume, t + 0.9);
    gain.gain.setValueAtTime(volume, end - 1.3);
    gain.gain.linearRampToValueAtTime(0.0001, end);
    gain.connect(this.mix!);

    const osc = ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq * 0.965, t);
    osc.frequency.exponentialRampToValueAtTime(freq, t + 0.35);
    const vibrato = ctx.createOscillator();
    vibrato.frequency.value = 4.6;
    const depth = ctx.createGain();
    depth.gain.setValueAtTime(0, t);
    depth.gain.linearRampToValueAtTime(freq * 0.007, t + duration * 0.7);
    vibrato.connect(depth).connect(osc.frequency);
    osc.connect(gain);

    const air = ctx.createBufferSource();
    air.buffer = this.breathBuffer();
    air.loop = true;
    const band = ctx.createBiquadFilter();
    band.type = 'bandpass';
    band.frequency.value = freq * 2;
    band.Q.value = 9;
    // Só um fio de sopro: mais que isso vira chiado por cima da nota
    const airGain = ctx.createGain();
    airGain.gain.value = 0.05;
    air.connect(band).connect(airGain).connect(gain);

    for (const node of [osc, vibrato, air]) {
      node.start(t);
      node.stop(end + 0.05);
    }
  }

  private breathBuffer(): AudioBuffer {
    if (!this.breath) {
      const length = Math.floor(this.ctx.sampleRate * 2);
      this.breath = this.ctx.createBuffer(1, length, this.ctx.sampleRate);
      const data = this.breath.getChannelData(0);
      for (let i = 0; i < length; i++) data[i] = Math.random() * 2 - 1;
    }
    return this.breath;
  }
}

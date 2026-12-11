import { Perlin } from '../core/noise';

/**
 * Música de fundo do menu, composta na hora com Web Audio: nenhum arquivo de áudio.
 * Um bordão grave, frases esparsas de corda dedilhada (koto) e, de vez em quando, uma nota
 * longa de flauta (shakuhachi), tudo na escala "in" em ré. A melodia segue um Perlin noise,
 * então caminha com naturalidade e nunca repete igual.
 */

// Escala "in": ré, mi bemol, sol, lá, si bemol. Três oitavas a partir do ré 3, mais o ré 6.
const SEMITONES = [0, 1, 5, 7, 8];
const SCALE = [0, 1, 2].flatMap((octave) => SEMITONES.map((s) => 146.83 * 2 ** (octave + s / 12))).concat(146.83 * 8);
/** Notas boas para a flauta sustentar: ré 4, sol 4, lá 4, ré 5. */
const FLUTE_NOTES = [5, 7, 8, 10];

const LOOKAHEAD = 1.2; // quanto à frente as notas são agendadas (s)
const FADE_IN = 2.5;
const FADE_OUT = 0.9;

export class MenuMusic {
  private readonly noise = new Perlin(808);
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
  ) {}

  get playing(): boolean {
    return this.bus !== null;
  }

  /** Começa a tocar, entrando aos poucos. Chamar de novo enquanto toca não faz nada. */
  start(): void {
    if (this.bus) return;
    const { ctx } = this;
    const t = ctx.currentTime;
    const bus = ctx.createGain();
    bus.gain.setValueAtTime(0.0001, t);
    bus.gain.exponentialRampToValueAtTime(0.9, t + FADE_IN);
    bus.connect(this.output);

    // Eco: dá a sensação de sala grande e vazia
    const mix = ctx.createGain();
    const delay = ctx.createDelay(1);
    delay.delayTime.value = 0.43;
    const feedback = ctx.createGain();
    feedback.gain.value = 0.34;
    const damp = ctx.createBiquadFilter();
    damp.type = 'lowpass';
    damp.frequency.value = 1700;
    const wet = ctx.createGain();
    wet.gain.value = 0.38;
    mix.connect(bus);
    mix.connect(delay);
    delay.connect(damp).connect(feedback).connect(delay);
    delay.connect(wet).connect(bus);

    // Bordão: ré e lá graves, com uma respiração lenta
    this.drones = [73.42, 110, 146.83 * 1.003].map((freq, i) => {
      const osc = ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.value = freq;
      const gain = ctx.createGain();
      gain.gain.value = [0.07, 0.04, 0.022][i];
      const swell = ctx.createOscillator();
      swell.frequency.value = 0.05 + i * 0.023;
      const depth = ctx.createGain();
      depth.gain.value = gain.gain.value * 0.45;
      swell.connect(depth).connect(gain.gain);
      osc.connect(gain).connect(bus);
      osc.start(t);
      swell.start(t);
      this.drones.push(swell);
      return osc;
    });

    this.bus = bus;
    this.mix = mix;
    this.nextNote = t + 1.2;
    this.nextFlute = t + 7;
  }

  /** Sai aos poucos e para. */
  stop(): void {
    const { bus } = this;
    if (!bus) return;
    const t = this.ctx.currentTime;
    bus.gain.cancelScheduledValues(t);
    bus.gain.setValueAtTime(Math.max(0.0001, bus.gain.value), t);
    bus.gain.exponentialRampToValueAtTime(0.0001, t + FADE_OUT);
    for (const osc of this.drones) osc.stop(t + FADE_OUT + 0.1);
    this.drones = [];
    this.bus = null;
    this.mix = null;
    // As notas já agendadas terminam dentro do bus, que é desligado depois do fade
    setTimeout(() => bus.disconnect(), (FADE_OUT + 0.3) * 1000);
  }

  /** Todo frame, enquanto toca: agenda as próximas notas. */
  update(): void {
    this.schedule(this.ctx.currentTime + LOOKAHEAD);
  }

  /** Agenda tudo o que começa antes de `until` (tempo do contexto de áudio). */
  schedule(until: number): void {
    if (!this.mix) return;
    while (this.nextNote < until) {
      const s = this.step++;
      const contour = this.noise.noise1(s * 0.31); // sobe e desce da melodia
      const index = Math.min(SCALE.length - 1, Math.max(0, Math.round(7 + contour * 15)));
      const volume = 0.11 + 0.07 * this.noise.noise1(s * 1.3 + 9);
      this.pluck(this.nextNote, SCALE[index], volume);
      // De vez em quando, a mesma nota uma oitava abaixo, como duas cordas juntas
      if (s % 5 === 2 && index >= 5) this.pluck(this.nextNote + 0.02, SCALE[index - 5], volume * 0.6);
      // Ritmo: notas próximas dentro da frase, silêncio comprido entre frases
      const pace = this.noise.noise1(s * 0.83 + 50);
      this.nextNote += pace > 0.12 ? 2.8 + pace * 4 : 0.5 + (pace + 0.6) * 0.55;
    }
    while (this.nextFlute < until) {
      const pick = this.noise.noise1(this.nextFlute * 0.11 + 3);
      const index = FLUTE_NOTES[Math.min(FLUTE_NOTES.length - 1, Math.floor((pick * 0.9 + 0.5) * FLUTE_NOTES.length))] ?? FLUTE_NOTES[0];
      this.flute(this.nextFlute, SCALE[index], 3.4 + pick * 1.5);
      this.nextFlute += 15 + pick * 8;
    }
  }

  /** Corda dedilhada, com cauda longa. */
  private pluck(t: number, freq: number, volume: number): void {
    const { ctx } = this;
    const decay = 2.2;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(volume, t + 0.004);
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
    const end = t + duration;
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.linearRampToValueAtTime(0.085, t + 0.9);
    gain.gain.setValueAtTime(0.085, end - 1.3);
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
    band.Q.value = 2.5;
    const airGain = ctx.createGain();
    airGain.gain.value = 0.5;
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

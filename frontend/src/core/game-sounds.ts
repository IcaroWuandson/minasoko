import type { PlayerSoundEvent } from '../player/player-sound-events';
import { Perlin } from './noise';

/**
 * Sons do jogo, sintetizados com Web Audio: nenhum arquivo de áudio. Passos, pulo, pouso,
 * rolamento, golpes e água vêm de ruído filtrado e tons curtos; o vento de fundo é um ruído
 * contínuo cujo filtro e volume passeiam com Perlin noise.
 */
export class GameSounds {
  private readonly noise = new Perlin(2024);
  private buffer: AudioBuffer | null = null;
  private wind: { source: AudioBufferSourceNode; filter: BiquadFilterNode; gain: GainNode; level: GainNode } | null = null;
  private windTime = 0;
  private fire: { source: AudioBufferSourceNode; level: GainNode } | null = null;
  private fireOn = false;
  private nextCrackle = 0.5;

  /** `output`: o canal de efeitos, que já obedece aos volumes do jogador. */
  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly output: AudioNode,
  ) {}

  play(e: PlayerSoundEvent): void {
    // Com o áudio ainda travado pelo navegador, um som agendado tocaria depois, fora de hora
    if (typeof AudioContext !== 'undefined' && this.ctx instanceof AudioContext && this.ctx.state !== 'running') return;
    const t = this.ctx.currentTime + 0.005;
    const s = e.strength;
    // Um pouco de acaso na altura: dois passos nunca soam idênticos
    const vary = 0.9 + Math.random() * 0.2;
    switch (e.name) {
      case 'step': {
        const foot = e.variant ? 1.08 : 0.94;
        this.burst(t, 0.07, { type: 'lowpass', from: 950 * vary * foot, to: 380, volume: 0.3 * s });
        return this.thump(t, 95 * vary * foot, 55, 0.06, 0.16 * s);
      }
      case 'stepWater':
        this.burst(t, 0.2, { type: 'bandpass', from: 1100 * vary, to: 420, q: 0.9, volume: 0.32 * s, attack: 0.015 });
        return this.thump(t, 120, 60, 0.07, 0.07 * s);
      case 'jump':
        this.burst(t, 0.17, { type: 'bandpass', from: 300, to: 800 * vary, q: 1.1, volume: 0.2 * s, attack: 0.03 });
        return this.thump(t, 130, 70, 0.06, 0.1 * s);
      case 'flip':
        this.burst(t, 0.16, { type: 'bandpass', from: 400, to: 1100 * vary, q: 1.4, volume: 0.3 * s, attack: 0.04 });
        return this.burst(t + 0.14, 0.2, { type: 'bandpass', from: 1100, to: 450, q: 1.4, volume: 0.24 * s, attack: 0.03 });
      case 'land':
        this.thump(t, 125 * vary, 48, 0.13, 0.08 + 0.2 * s);
        return this.burst(t, 0.1, { type: 'lowpass', from: 800, to: 300, volume: 0.08 + 0.16 * s });
      case 'roll':
        this.burst(t, 0.2, { type: 'bandpass', from: 320, to: 950 * vary, q: 0.8, volume: 0.26 * s, attack: 0.04 });
        this.thump(t + 0.12, 100, 55, 0.09, 0.14 * s);
        return this.burst(t + 0.2, 0.22, { type: 'bandpass', from: 900, to: 300, q: 0.8, volume: 0.2 * s, attack: 0.03 });
      case 'attack': {
        // Lâmina cortando o ar: assobio agudo e estreito; o terceiro golpe é mais longo e mais alto
        const last = e.variant >= 2;
        const top = [2200, 2600, 3200][Math.min(2, e.variant)] * vary;
        return this.burst(t + 0.03, last ? 0.24 : 0.15, { type: 'bandpass', from: 900, to: top, q: 3.2, volume: 0.4 * s, attack: 0.05 });
      }
      case 'hit':
        this.thump(t, 210 * vary, 75, 0.09, 0.32 * s);
        return this.burst(t, 0.06, { type: 'bandpass', from: 1800, to: 900, q: 1, volume: 0.14 * s });
      case 'grab':
        this.thump(t, 150 * vary, 70, 0.08, 0.2 * s);
        return this.burst(t, 0.05, { type: 'lowpass', from: 1400, to: 500, volume: 0.12 * s });
      case 'climb':
        return this.burst(t, 0.34, { type: 'bandpass', from: 300, to: 700 * vary, q: 0.7, volume: 0.25 * s, attack: 0.1 });
      case 'splash':
        this.burst(t, 0.42, { type: 'bandpass', from: 1300 * vary, to: 320, q: 0.7, volume: 0.34 * s, attack: 0.02 });
        return this.thump(t, 110, 50, 0.12, 0.12 * s);
    }
  }

  /**
   * Vento de fundo: liga aos poucos enquanto se joga e desliga na pausa e no título.
   * `strength` (0 a 1) deixa o vento mais forte em lugares abertos ou altos.
   */
  setWind(on: boolean, strength = 0.5): void {
    const t = this.ctx.currentTime;
    if (on && !this.wind) {
      const source = this.ctx.createBufferSource();
      source.buffer = this.noiseBuffer();
      source.loop = true;
      const filter = this.ctx.createBiquadFilter();
      // Dois passa-baixas em série: sobra só o sopro grave, sem o chiado dos agudos
      filter.type = 'lowpass';
      filter.frequency.value = 260;
      filter.Q.value = 0.5;
      const dark = this.ctx.createBiquadFilter();
      dark.type = 'lowpass';
      dark.frequency.value = 480;
      const gain = this.ctx.createGain(); // rajadas
      gain.gain.value = 0.5;
      const level = this.ctx.createGain(); // liga e desliga
      level.gain.setValueAtTime(0.0001, t);
      source.connect(filter).connect(dark).connect(gain).connect(level).connect(this.output);
      source.start(t);
      this.wind = { source, filter, gain, level };
    }
    if (!this.wind) return;
    const target = on ? 0.1 + 0.1 * strength : 0.0001;
    this.wind.level.gain.cancelScheduledValues(t);
    this.wind.level.gain.setTargetAtTime(target, t, on ? 0.8 : 0.25);
  }

  /** Pedra de amolar correndo pelo fio da lâmina: um raspado comprido, áspero e agudo. */
  scrape(): void {
    if (this.ctx.state !== 'running') return;
    const t = this.ctx.currentTime + 0.005;
    const vary = 0.9 + Math.random() * 0.2;
    this.burst(t, 0.42, { type: 'bandpass', from: 2600 * vary, to: 4800 * vary, q: 2.4, volume: 0.1, attack: 0.08 });
    this.burst(t, 0.4, { type: 'bandpass', from: 900, to: 1500 * vary, q: 1.2, volume: 0.05, attack: 0.08 });
  }

  /** Tinido leve do aço ao erguer a lâmina: dois tons agudos que somem devagar. */
  ring(): void {
    if (this.ctx.state !== 'running') return;
    const t = this.ctx.currentTime + 0.005;
    for (const [freq, volume] of [[2950, 0.035], [4420, 0.02]] as const) {
      const osc = this.ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.value = freq;
      const gain = this.ctx.createGain();
      gain.gain.setValueAtTime(0.0001, t);
      gain.gain.exponentialRampToValueAtTime(volume, t + 0.01);
      gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
      osc.connect(gain).connect(this.output);
      osc.start(t);
      osc.stop(t + 1);
    }
  }

  /**
   * Fogueira por perto (tela de início): um sopro grave contínuo e estalos de lenha ao acaso.
   * Liga e desliga aos poucos, como o vento.
   */
  setFire(on: boolean): void {
    const t = this.ctx.currentTime;
    if (on && !this.fire) {
      const source = this.ctx.createBufferSource();
      source.buffer = this.noiseBuffer();
      source.loop = true;
      const filter = this.ctx.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.value = 340;
      const level = this.ctx.createGain();
      level.gain.setValueAtTime(0.0001, t);
      source.connect(filter).connect(level).connect(this.output);
      source.start(t);
      this.fire = { source, level };
    }
    if (!this.fire) return;
    this.fireOn = on;
    this.fire.level.gain.cancelScheduledValues(t);
    this.fire.level.gain.setTargetAtTime(on ? 0.09 : 0.0001, t, on ? 0.6 : 0.25);
  }

  /** Todo frame, enquanto o mundo anda: as rajadas do vento e os estalos da fogueira. */
  update(frameDt: number): void {
    if (this.fireOn && this.ctx.state === 'running') {
      this.nextCrackle -= frameDt;
      if (this.nextCrackle <= 0) {
        // Estalos vêm em rajadas: às vezes dois ou três seguidos, às vezes um silêncio comprido
        this.nextCrackle = Math.random() < 0.35 ? 0.04 + Math.random() * 0.1 : 0.2 + Math.random() * 0.9;
        const t = this.ctx.currentTime + 0.005;
        const sharp = 1400 + Math.random() * 2600;
        this.burst(t, 0.012 + Math.random() * 0.03, { type: 'bandpass', from: sharp, to: sharp * 0.6, q: 1.6, volume: 0.05 + Math.random() * 0.13, attack: 0.002 });
      }
    }
    if (!this.wind) return;
    this.windTime += frameDt;
    const gust = this.noise.fbm2(this.windTime * 0.13, 3.7, 3); // -1 a 1, lento
    const t = this.ctx.currentTime;
    this.wind.filter.frequency.setTargetAtTime(260 + gust * 110, t, 0.3);
    this.wind.gain.gain.setTargetAtTime(0.5 + gust * 0.45, t, 0.3);
  }

  /** Ruído filtrado com o filtro deslizando: tecido, ar, água, terra. */
  private burst(
    t: number,
    duration: number,
    o: { type: BiquadFilterType; from: number; to: number; volume: number; q?: number; attack?: number },
  ): void {
    if (o.volume <= 0) return;
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuffer();
    const filter = this.ctx.createBiquadFilter();
    filter.type = o.type;
    filter.Q.value = o.q ?? 0.7;
    filter.frequency.setValueAtTime(o.from, t);
    filter.frequency.exponentialRampToValueAtTime(o.to, t + duration);
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(o.volume, t + (o.attack ?? 0.004));
    gain.gain.exponentialRampToValueAtTime(0.0001, t + duration);
    src.connect(filter).connect(gain).connect(this.output);
    src.start(t, Math.random() * 1.5, duration + 0.02);
  }

  /** Baque grave: um tom que despenca de `from` até `to` Hz. */
  private thump(t: number, from: number, to: number, duration: number, volume: number): void {
    if (volume <= 0) return;
    const osc = this.ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(from, t);
    osc.frequency.exponentialRampToValueAtTime(to, t + duration);
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(volume, t + 0.004);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + duration);
    osc.connect(gain).connect(this.output);
    osc.start(t);
    osc.stop(t + duration + 0.02);
  }

  private noiseBuffer(): AudioBuffer {
    if (!this.buffer) {
      const length = Math.floor(this.ctx.sampleRate * 2);
      this.buffer = this.ctx.createBuffer(1, length, this.ctx.sampleRate);
      const data = this.buffer.getChannelData(0);
      for (let i = 0; i < length; i++) data[i] = Math.random() * 2 - 1;
    }
    return this.buffer;
  }
}

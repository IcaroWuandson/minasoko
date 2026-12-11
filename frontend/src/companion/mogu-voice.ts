import type { MoguCall } from './bond-director';

/**
 * A voz do Mogu, sintetizada com Web Audio: estalos de bico, gorgolejos e assobios, sem nenhuma
 * palavra. Cada situação tem a sua frase, sempre com o mesmo desenho, para o jogador aprender a
 * reconhecê-la de ouvido (perigo, contente, prato secando, aflito, "entendi", curioso).
 */
export class MoguVoice {
  private buffer: AudioBuffer | null = null;

  /** `output`: o canal de efeitos, que já obedece aos volumes do jogador. */
  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly output: AudioNode,
  ) {}

  /** `volume` (0 a 1): mais baixo com ele longe. */
  play(call: MoguCall, volume = 1): void {
    if (!this.running() || volume <= 0.02) return;
    const t = this.ctx.currentTime + 0.01;
    const v = volume;
    // Um pouco de acaso na altura: a mesma frase nunca sai idêntica
    const p = 0.95 + Math.random() * 0.1;
    switch (call) {
      case 'danger':
        // Estalos secos e rápidos, e um assobio curto que cai
        for (let i = 0; i < 4; i++) this.click(t + i * 0.085, 2600 * p, 0.5 * v);
        return this.whistle(t + 0.4, 1500 * p, 950 * p, 0.22, 0.16 * v);
      case 'happy':
        // Duas notas subindo e um estalo no fim
        this.whistle(t, 1250 * p, 1650 * p, 0.14, 0.15 * v);
        this.whistle(t + 0.17, 1650 * p, 2250 * p, 0.2, 0.16 * v);
        return this.click(t + 0.42, 3000 * p, 0.3 * v);
      case 'dry':
        // Gorgolejo fraco que murcha
        this.gurgle(t, 420 * p, 250 * p, 0.55, 0.2 * v);
        return this.gurgle(t + 0.62, 330 * p, 200 * p, 0.5, 0.13 * v);
      case 'worry':
        // Três estalos hesitantes e um assobio que treme
        for (let i = 0; i < 3; i++) this.click(t + i * 0.16, 2200 * p, 0.38 * v);
        return this.whistle(t + 0.55, 1350 * p, 1150 * p, 0.42, 0.13 * v, 9);
      case 'ack':
        // "Entendi": um estalo e um pio curto para cima
        this.click(t, 2800 * p, 0.42 * v);
        return this.whistle(t + 0.08, 1500 * p, 1950 * p, 0.11, 0.14 * v);
      case 'curious':
        // Gorgolejo curto que sobe, como uma pergunta
        return this.gurgle(t, 300 * p, 520 * p, 0.34, 0.2 * v);
    }
  }

  /** O assobio da Nagi chamando por ele: duas notas limpas, a segunda mais alta e comprida. */
  nagiWhistle(): void {
    if (!this.running()) return;
    const t = this.ctx.currentTime + 0.01;
    this.whistle(t, 1750, 1800, 0.13, 0.1);
    this.whistle(t + 0.18, 2050, 2500, 0.34, 0.12, 5);
  }

  /** Com o áudio ainda travado pelo navegador, um som agendado tocaria depois, fora de hora. */
  private running(): boolean {
    return this.ctx.state === 'running';
  }

  /** Estalo de bico: um grão de ruído agudo e um tom que despenca. */
  private click(t: number, freq: number, volume: number): void {
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuffer();
    const filter = this.ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = freq;
    filter.Q.value = 5;
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(volume, t + 0.002);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.03);
    src.connect(filter).connect(gain).connect(this.output);
    src.start(t, Math.random() * 1.5, 0.05);
    this.tone(t, 'triangle', freq * 0.5, freq * 0.22, 0.025, volume * 0.35);
  }

  /** Assobio: um tom puro que desliza, com um tremor opcional (`vibrato`, Hz). */
  private whistle(t: number, from: number, to: number, duration: number, volume: number, vibrato = 0): void {
    this.tone(t, 'sine', from, to, duration, volume, 0.025, vibrato, from * 0.02);
  }

  /** Gorgolejo: um tom grave borbulhando (a altura sobe e desce depressa) atrás de um filtro. */
  private gurgle(t: number, from: number, to: number, duration: number, volume: number): void {
    this.tone(t, 'triangle', from, to, duration, volume, 0.04, 17, from * 0.22);
  }

  private tone(t: number, type: OscillatorType, from: number, to: number, duration: number, volume: number, attack = 0.003, wobble = 0, depth = 0): void {
    if (volume <= 0) return;
    const osc = this.ctx.createOscillator();
    osc.type = type;
    osc.frequency.setValueAtTime(from, t);
    osc.frequency.exponentialRampToValueAtTime(to, t + duration);
    if (wobble > 0) {
      const lfo = this.ctx.createOscillator();
      lfo.frequency.value = wobble;
      const amount = this.ctx.createGain();
      amount.gain.value = depth;
      lfo.connect(amount).connect(osc.frequency);
      lfo.start(t);
      lfo.stop(t + duration + 0.02);
    }
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(volume, t + attack);
    gain.gain.setValueAtTime(volume, t + Math.max(attack, duration * 0.6));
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

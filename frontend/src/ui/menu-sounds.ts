/**
 * Sons do menu, sintetizados na hora com Web Audio: nenhum arquivo de áudio.
 * Madeira batendo (hyōshigi) para andar na lista, cordas dedilhadas (koto) para
 * confirmar e voltar, e papel correndo para o rolo abrir e fechar.
 */
export type MenuSound = 'move' | 'adjust' | 'confirm' | 'back' | 'open' | 'close' | 'deny';

// Escala "in" japonesa em ré: as notas das cordas
const D4 = 293.66;
const G4 = 392.0;
const A4 = 440.0;
const D5 = 587.33;
const A5 = 880.0;

export class MenuSounds {
  private noise: AudioBuffer | null = null;
  private lastTick = -Infinity;

  /** `output`: para onde o som vai (o canal de efeitos, que já obedece aos volumes do jogador). */
  constructor(
    private readonly ctx: BaseAudioContext,
    private readonly output: AudioNode,
  ) {}

  play(sound: MenuSound): void {
    // Antes do primeiro gesto o navegador mantém o áudio parado; um som agendado agora só
    // tocaria depois, fora de hora (o rolo "abrindo" no primeiro clique). Melhor não tocar.
    if (typeof AudioContext !== 'undefined' && this.ctx instanceof AudioContext && this.ctx.state !== 'running') return;
    const t = this.ctx.currentTime + 0.005;
    switch (sound) {
      case 'move':
        return this.wood(t, 1250, 0.16);
      case 'adjust': {
        // Arrastar uma barra dispara muitos eventos: no máximo um estalo a cada 45 ms
        if (t - this.lastTick < 0.045) return;
        this.lastTick = t;
        return this.wood(t, 1900, 0.09);
      }
      case 'confirm':
        this.pluck(t, D5, 0.2, 0.55);
        return this.pluck(t + 0.075, A5, 0.16, 0.7);
      case 'back':
        this.pluck(t, A4, 0.17, 0.4);
        return this.pluck(t + 0.07, G4, 0.14, 0.5);
      case 'deny':
        return this.pluck(t, D4 / 2, 0.22, 0.22, 'sine');
      case 'open':
        this.paper(t, 0.42, 700, 2600, 0.11);
        return this.wood(t + 0.36, 640, 0.2);
      case 'close':
        this.paper(t, 0.26, 2400, 600, 0.09);
        return this.wood(t + 0.2, 520, 0.16);
    }
  }

  /** Batida de madeira: um tom curto que cai de altura, com um estalo de ruído no ataque. */
  private wood(t: number, freq: number, volume: number): void {
    const osc = this.ctx.createOscillator();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq * 1.35, t);
    osc.frequency.exponentialRampToValueAtTime(freq, t + 0.012);
    const gain = this.envelope(t, volume, 0.001, 0.07);
    osc.connect(gain);
    osc.start(t);
    osc.stop(t + 0.1);

    const click = this.ctx.createBufferSource();
    click.buffer = this.noiseBuffer();
    const band = this.ctx.createBiquadFilter();
    band.type = 'bandpass';
    band.frequency.value = freq * 2.2;
    band.Q.value = 1.2;
    click.connect(band).connect(this.envelope(t, volume * 0.5, 0.001, 0.018));
    click.start(t, Math.random() * 0.5, 0.04);
  }

  /** Corda dedilhada: fundamental mais dois harmônicos, ataque seco e cauda que some devagar. */
  private pluck(t: number, freq: number, volume: number, decay: number, type: OscillatorType = 'triangle'): void {
    const gain = this.envelope(t, volume, 0.003, decay);
    // A corda fica mais "escura" conforme morre
    const tone = this.ctx.createBiquadFilter();
    tone.type = 'lowpass';
    tone.frequency.setValueAtTime(freq * 9, t);
    tone.frequency.exponentialRampToValueAtTime(freq * 2, t + decay);
    tone.connect(gain);
    [
      [1, 1],
      [2.005, 0.32],
      [3.01, 0.14],
    ].forEach(([ratio, level]) => {
      const osc = this.ctx.createOscillator();
      osc.type = type;
      // O dedo estica a corda: a nota entra um pouco alta e assenta
      osc.frequency.setValueAtTime(freq * ratio * 1.02, t);
      osc.frequency.exponentialRampToValueAtTime(freq * ratio, t + 0.04);
      const partial = this.ctx.createGain();
      partial.gain.value = level;
      osc.connect(partial).connect(tone);
      osc.start(t);
      osc.stop(t + decay + 0.05);
    });
  }

  /** Papel correndo: ruído filtrado, com o filtro deslizando de `from` até `to` Hz. */
  private paper(t: number, duration: number, from: number, to: number, volume: number): void {
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuffer();
    const band = this.ctx.createBiquadFilter();
    band.type = 'bandpass';
    band.Q.value = 0.8;
    band.frequency.setValueAtTime(from, t);
    band.frequency.exponentialRampToValueAtTime(to, t + duration);
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(volume, t + duration * 0.35);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + duration);
    src.connect(band).connect(gain).connect(this.output);
    src.start(t, Math.random() * 0.4, duration + 0.02);
  }

  /** Ganho com ataque rápido e queda exponencial, já ligado na saída. */
  private envelope(t: number, volume: number, attack: number, decay: number): GainNode {
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(volume, t + attack);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + attack + decay);
    gain.connect(this.output);
    return gain;
  }

  private noiseBuffer(): AudioBuffer {
    if (!this.noise) {
      const length = Math.floor(this.ctx.sampleRate);
      this.noise = this.ctx.createBuffer(1, length, this.ctx.sampleRate);
      const data = this.noise.getChannelData(0);
      for (let i = 0; i < length; i++) data[i] = Math.random() * 2 - 1;
    }
    return this.noise;
  }
}

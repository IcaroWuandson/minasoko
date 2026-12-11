import * as THREE from 'three';

export type AudioChannel = 'music' | 'sfx';

/** Áudio via Web Audio do Three: sons 2D (UI/música) e posicionais (mundo). */
export class Audio {
  readonly listener = new THREE.AudioListener();
  private readonly loader = new THREE.AudioLoader();
  private readonly buffers = new Map<string, Promise<AudioBuffer>>();
  private readonly channelVolume: Record<AudioChannel, number> = { music: 1, sfx: 1 };
  /** Sons tocando agora, com o volume pedido, para o ajuste do menu valer na hora. */
  private readonly live = new Map<THREE.Audio<AudioNode>, { volume: number; channel: AudioChannel }>();

  /** Um ganho por canal, para sons sintetizados (ex.: os do menu) obedecerem aos mesmos volumes. */
  private readonly channelGain: Record<AudioChannel, GainNode>;

  constructor(camera: THREE.Camera) {
    camera.add(this.listener);
    const make = (): GainNode => {
      const gain = this.listener.context.createGain();
      gain.connect(this.listener.getInput());
      return gain;
    };
    this.channelGain = { music: make(), sfx: make() };
    // Navegadores só liberam áudio após um gesto do usuário
    const unlock = () => {
      void this.listener.context.resume();
      window.removeEventListener('pointerdown', unlock);
      window.removeEventListener('keydown', unlock);
    };
    window.addEventListener('pointerdown', unlock);
    window.addEventListener('keydown', unlock);
  }

  /** Volumes do menu de configurações, de 0 a 1. */
  setVolumes(master: number, music: number, sfx: number): void {
    this.listener.setMasterVolume(master);
    this.channelVolume.music = music;
    this.channelVolume.sfx = sfx;
    this.channelGain.music.gain.value = music;
    this.channelGain.sfx.gain.value = sfx;
    for (const [sound, s] of this.live) sound.setVolume(s.volume * this.channelVolume[s.channel]);
  }

  get context(): AudioContext {
    return this.listener.context;
  }

  /** Onde ligar um som feito à mão com Web Audio para ele sair pelo canal, já com os volumes. */
  channelInput(channel: AudioChannel): AudioNode {
    return this.channelGain[channel];
  }

  load(url: string): Promise<AudioBuffer> {
    let p = this.buffers.get(url);
    if (!p) {
      p = this.loader.loadAsync(url);
      this.buffers.set(url, p);
    }
    return p;
  }

  async play2D(url: string, volume = 1, channel: AudioChannel = 'sfx'): Promise<THREE.Audio> {
    const sound = new THREE.Audio(this.listener);
    sound.setBuffer(await this.load(url));
    this.track(sound, volume, channel);
    sound.play();
    return sound;
  }

  async playAt(
    url: string,
    parent: THREE.Object3D,
    volume = 1,
    refDistance = 4,
    channel: AudioChannel = 'sfx',
  ): Promise<THREE.PositionalAudio> {
    const sound = new THREE.PositionalAudio(this.listener);
    sound.setBuffer(await this.load(url)).setRefDistance(refDistance);
    parent.add(sound);
    this.track(sound, volume, channel, () => parent.remove(sound));
    sound.play();
    return sound;
  }

  private track(sound: THREE.Audio<AudioNode>, volume: number, channel: AudioChannel, onEnd?: () => void): void {
    sound.setVolume(volume * this.channelVolume[channel]);
    this.live.set(sound, { volume, channel });
    const onEnded = sound.onEnded.bind(sound);
    sound.onEnded = () => {
      onEnded();
      this.live.delete(sound);
      onEnd?.();
    };
  }
}

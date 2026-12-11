/**
 * Direção de câmera da tela de início, sem nada de tela nem de three.js: só a conta de em que
 * plano a câmera está e por onde ela passa. A cena (title-scene.ts) lê daqui e posiciona a câmera.
 *
 * A tela abre no acampamento. Se ninguém mexe em nada por um tempo, a câmera sai passeando pelos
 * lugares do mundo, um plano de cada vez, com a tela escurecendo entre eles; qualquer gesto do
 * jogador traz de volta a fogueira e o menu.
 */
export type Vec3 = [number, number, number];

/** Um plano do passeio: a câmera desliza de `cam` a `camTo` olhando para `look`. */
export interface TourShot {
  /** Legenda do lugar. */
  label: string;
  /** Nome de um terreno de village-layout.ts: x e z passam a ser dele (z = para a frente da fachada). */
  site?: string;
  /** [x, altura, z]. A altura é sobre o chão, a não ser com `absolute`. */
  cam: Vec3;
  camTo: Vec3;
  look: Vec3;
  absolute?: boolean;
  /** Campo de visão vertical (graus). */
  fov?: number;
}

/** Um plano já em coordenadas do mundo. */
export interface WorldShot {
  label: string;
  from: Vec3;
  to: Vec3;
  look: Vec3;
  fov: number;
}

export const TOUR_FOV = 55;

/**
 * Leva um plano para o mundo: aplica o terreno (se houver) e apoia as alturas no chão.
 * `sitePoint` converte um ponto do terreno para o mundo; `heightAt` dá a altura do chão.
 */
export function resolveShot(
  shot: TourShot,
  heightAt: (x: number, z: number) => number,
  sitePoint: (site: string, x: number, z: number) => { x: number; z: number } | null,
): WorldShot {
  const place = (p: Vec3): Vec3 => {
    if (!shot.site) return [...p];
    const w = sitePoint(shot.site, p[0], p[2]);
    return w ? [w.x, p[1], w.z] : [...p];
  };
  const from = place(shot.cam);
  const to = place(shot.camTo);
  const look = place(shot.look);
  if (!shot.absolute) {
    const base = heightAt(look[0], look[2]);
    // A câmera nunca fica enterrada: vale o chão debaixo dela ou o do alvo, o que for mais alto
    from[1] += Math.max(heightAt(from[0], from[2]), base - 1);
    to[1] += Math.max(heightAt(to[0], to[2]), base - 1);
    look[1] += base;
  }
  return { label: shot.label, from, to, look, fov: shot.fov ?? TOUR_FOV };
}

export interface DirectorOptions {
  /** Quantos planos o passeio tem. Zero = sem passeio (ex.: movimento reduzido). */
  shots: number;
  /** Segundos parado no acampamento até o passeio começar. */
  idleBeforeTour?: number;
  /** Segundos de cada plano, contando o escurecer das pontas. */
  shotDuration?: number;
  /** Segundos para a tela escurecer (e o mesmo para clarear). */
  fade?: number;
}

/** Onde a câmera está: no acampamento ou no plano `n` do passeio. */
export type TitleView = 'camp' | number;

export class TitleDirector {
  readonly idleBeforeTour: number;
  readonly shotDuration: number;
  readonly fade: number;
  private readonly shots: number;
  private current: TitleView = 'camp';
  private next: TitleView | null = null;
  private dark = 0;
  private idle = 0;
  private elapsed = 0;

  constructor(opts: DirectorOptions) {
    this.shots = opts.shots;
    this.idleBeforeTour = opts.idleBeforeTour ?? 20;
    this.shotDuration = opts.shotDuration ?? 9;
    this.fade = opts.fade ?? 1.1;
  }

  /** Plano que está na tela agora. */
  get view(): TitleView {
    return this.current;
  }

  /** O passeio está acontecendo (ou a tela já está escurecendo para ele começar ou acabar). */
  get touring(): boolean {
    return this.current !== 'camp';
  }

  /** Quanto a tela está escura (0 a 1), para a troca de plano. */
  get veil(): number {
    // Suaviza as pontas: a tela não "bate" no preto
    return this.dark * this.dark * (3 - 2 * this.dark);
  }

  /** Progresso (0 a 1) do deslizar da câmera no plano atual do passeio. */
  get shotProgress(): number {
    return Math.min(1, this.elapsed / this.shotDuration);
  }

  /** Volta ao acampamento na hora, com a tela clara e o relógio zerado (ao entrar na tela de início). */
  reset(): void {
    this.current = 'camp';
    this.next = null;
    this.dark = 0;
    this.idle = 0;
    this.elapsed = 0;
  }

  /** O jogador mexeu em algo: zera a espera e, se o passeio estava rolando, volta ao acampamento. */
  wake(): void {
    this.idle = 0;
    if (this.current === 'camp') this.next = null;
    else this.next = 'camp';
  }

  update(dt: number): void {
    if (this.next !== null) {
      this.dark = Math.min(1, this.dark + dt / this.fade);
      if (this.dark >= 1) {
        this.current = this.next;
        this.next = null;
        this.elapsed = 0;
        this.idle = 0;
      }
      return;
    }
    this.dark = Math.max(0, this.dark - dt / this.fade);
    if (this.current === 'camp') {
      if (this.shots === 0) return;
      this.idle += dt;
      if (this.idle >= this.idleBeforeTour) this.next = 0;
      return;
    }
    this.elapsed += dt;
    // Começa a escurecer a tempo de a troca cair no fim do plano
    if (this.elapsed >= this.shotDuration - this.fade) this.next = this.current + 1 < this.shots ? this.current + 1 : 'camp';
  }
}

/** Posição da câmera num plano, no progresso `t` (0 a 1): deslizar em velocidade constante. */
export function shotPosition(shot: WorldShot, t: number, out: Vec3 = [0, 0, 0]): Vec3 {
  for (let i = 0; i < 3; i++) out[i] = shot.from[i] + (shot.to[i] - shot.from[i]) * t;
  return out;
}

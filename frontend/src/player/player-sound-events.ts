import type { PlayerState } from './player-controller';

export type PlayerSoundName =
  | 'step'
  | 'stepWater'
  | 'jump'
  | 'flip'
  | 'land'
  | 'roll'
  | 'attack'
  | 'hit'
  | 'grab'
  | 'climb'
  | 'splash';

export interface PlayerSoundEvent {
  name: PlayerSoundName;
  /** Força do som, 0 a 1 (passo leve ou pesado, pouso baixo ou alto). */
  strength: number;
  /** Variação do som: qual golpe do combo (0, 1, 2) ou qual pé (0, 1). */
  variant: number;
}

/** O que o rastreador lê do jogador (o `PlayerController` serve). */
export interface PlayerSoundInput {
  readonly state: PlayerState;
  readonly grounded: boolean;
  readonly crouching: boolean;
  readonly velocity: { readonly x: number; readonly y: number; readonly z: number };
  readonly landImpact: number;
  readonly jumpCount: number;
  readonly attackIndex: number;
  readonly attackHits: number;
  readonly flipProgress: number;
}

const WADE_DEPTH = 0.08; // água acima disto já chapinha

/**
 * Descobre quais sons a Nagi faz olhando o estado dela a cada passo da física: não mexe no
 * controlador e não toca nada, só devolve os eventos. Quem toca é core/game-sounds.ts.
 */
export class PlayerSoundTracker {
  private state: PlayerState = 'move';
  private grounded = true;
  private jumpCount = 0;
  private attackIndex = 0;
  private attackHits = 0;
  private flipping = false;
  private wet = false;
  private walked = 0;
  private foot = 0;
  private primed = false;

  /**
   * Chamar depois de cada passo da física. `waterDepth`: água acima dos pés (m).
   * O primeiro passo só registra o estado, sem som: carregar a fase não é um evento.
   */
  update(dt: number, p: PlayerSoundInput, waterDepth = 0): PlayerSoundEvent[] {
    const events: PlayerSoundEvent[] = [];
    const emit = (name: PlayerSoundName, strength = 0.6, variant = 0): void => {
      events.push({ name, strength: Math.min(1, Math.max(0, strength)), variant });
    };
    const speed = Math.hypot(p.velocity.x, p.velocity.z);
    const wet = waterDepth > WADE_DEPTH;
    const flipping = p.flipProgress > 0;

    if (this.primed) {
      if (p.jumpCount !== this.jumpCount) emit('jump', 0.6);
      if (flipping && !this.flipping) emit('flip', 0.7);
      if (p.grounded && !this.grounded) emit('land', 0.25 + p.landImpact / 24);
      if (p.state !== this.state) {
        if (p.state === 'roll') emit('roll', 0.7);
        if (p.state === 'hang') emit('grab', 0.7);
        if (p.state === 'climb') emit('climb', 0.6);
      }
      // Cada golpe do combo é um som, inclusive o encadeado (o estado não muda, o índice sim)
      if (p.state === 'attack' && (this.state !== 'attack' || p.attackIndex !== this.attackIndex)) {
        emit('attack', 0.6 + p.attackIndex * 0.15, p.attackIndex);
      }
      if (p.attackHits > this.attackHits) emit('hit', 0.8);
      if (wet && !this.wet) emit('splash', 0.4 + speed / 12);

      // Passos: um a cada meia passada, que alonga com a velocidade
      if (p.grounded && p.state === 'move' && speed > 0.4) {
        this.walked += speed * dt;
        const stepLength = p.crouching ? 0.55 : 0.55 + speed * 0.11;
        if (this.walked >= stepLength) {
          this.walked -= stepLength;
          this.foot = 1 - this.foot;
          const strength = (p.crouching ? 0.18 : 0.3) + speed / 14;
          emit(wet ? 'stepWater' : 'step', strength, this.foot);
        }
      } else if (speed < 0.1 || !p.grounded) {
        // Parada ou no ar: o próximo passo vem logo ao retomar, não do meio da contagem
        this.walked = 0.3;
      }
    }

    this.primed = true;
    this.state = p.state;
    this.grounded = p.grounded;
    this.jumpCount = p.jumpCount;
    this.attackIndex = p.attackIndex;
    this.attackHits = p.attackHits;
    this.flipping = flipping;
    this.wet = wet;
    return events;
  }

  /** Esquece o que viu (ex.: teleporte, volta ao título): o próximo passo não gera som. */
  reset(): void {
    this.primed = false;
    this.walked = 0;
  }
}

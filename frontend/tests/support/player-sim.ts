import * as THREE from 'three';
import { Physics } from '../../src/core/physics';
import type { Action, Input } from '../../src/core/input';
import { PlayerController } from '../../src/player/player-controller';
import { TestLevel } from '../../src/world/test-level';
import { PHYSICS_STEP } from '../../src/data/config';
import { NagiModel } from '../../src/player/nagi-model';
import { NagiAnimator } from '../../src/player/nagi-animator';

/** O que a simulação precisa de uma fase. */
export interface SimLevel {
  readonly spawn: THREE.Vector3;
  sync(): void;
}

/**
 * Simulação sem tela: física Rapier real, fase de teste e um input falso controlado pelo teste.
 * Câmera fixa em yaw 0: move.x = -1 anda para -X; move.y = 1 anda para -Z.
 */
export class PlayerSim {
  readonly pressed = new Set<Action>();
  readonly input = {
    move: { x: 0, y: 0 },
    sprint: false,
    walk: false,
    /** Botão de pulo segurado (padrão: sim, pulo cheio). Ponha false para o pulo curto. */
    jumpHeld: true,
    consume: (a: Action) => this.pressed.delete(a),
  };

  /** Chamado a cada passo (depois da física e da animação), para medir coisas. */
  onStep: (() => void) | null = null;

  private constructor(
    readonly physics: Physics,
    readonly level: SimLevel,
    readonly player: PlayerController,
    readonly nagi: NagiModel | null,
    readonly animator: NagiAnimator | null,
  ) {}

  /**
   * `animated`: usa o esqueleto da Nagi (sem malha) e o animador, um quadro de render por passo.
   * `level`: monta outra fase no lugar da fase de teste.
   */
  static async create(opts: { animated?: boolean; level?: (physics: Physics) => SimLevel } = {}): Promise<PlayerSim> {
    const physics = await Physics.create();
    const level = opts.level ? opts.level(physics) : new TestLevel(physics);
    const nagi = opts.animated ? NagiModel.createReference() : null;
    const player = new PlayerController(physics, level.spawn, nagi?.object);
    const animator = nagi ? new NagiAnimator(nagi) : null;
    return new PlayerSim(physics, level, player, nagi, animator);
  }

  /** Avança `seconds` em passos fixos. */
  step(seconds: number): void {
    const n = Math.round(seconds / PHYSICS_STEP);
    for (let i = 0; i < n; i++) {
      this.player.fixedUpdate(PHYSICS_STEP, this.input as unknown as Input, 0);
      this.physics.step(PHYSICS_STEP);
      this.player.postPhysics();
      this.level.sync();
      if (this.animator) {
        this.player.render(1);
        this.animator.update(PHYSICS_STEP, this.player);
        this.player.object.updateMatrixWorld(true);
      }
      this.onStep?.();
    }
  }

  /** Coloca a Nagi parada no chão em (x, z), sem input. `groundY`: altura do chão ali. */
  placeAt(x: number, z: number, groundY = 0): void {
    this.player.teleport(new THREE.Vector3(x, groundY + 0.05, z));
    this.input.move.x = 0;
    this.input.move.y = 0;
    this.input.sprint = false;
    this.input.walk = false;
    this.input.jumpHeld = true;
    this.pressed.clear();
    this.step(0.3);
  }

  press(action: Action): void {
    this.pressed.add(action);
  }

  move(x: number, y: number): void {
    this.input.move.x = x;
    this.input.move.y = y;
  }

  /** Posição dos pés. */
  get feet(): THREE.Vector3 {
    const t = this.player.body.translation();
    const half = this.player.collider.halfHeight();
    return new THREE.Vector3(t.x, t.y - half - this.player.collider.radius(), t.z);
  }
}

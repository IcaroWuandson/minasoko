import * as THREE from 'three';
import { playerConfig as cfg } from '../data/config';
import type { Level } from '../world/level';
import type { PlayerController } from './player-controller';

/**
 * Enquanto a Nagi não sabe nadar (e o Mogu não vem buscá-la): se a água passa do peito, ela volta
 * para o último lugar seco em que pisou.
 */
export class DeepWaterGuard {
  private readonly safeSpot = new THREE.Vector3();

  constructor(
    private level: Pick<Level, 'spawn' | 'waterDepthAt'>,
    private readonly player: PlayerController,
  ) {
    this.safeSpot.copy(level.spawn);
  }

  /** O mundo mudou (outro mapa): o lugar seguro volta a ser o ponto de partida do novo. */
  setLevel(level: Pick<Level, 'spawn' | 'waterDepthAt'>): void {
    this.level = level;
    this.safeSpot.copy(level.spawn);
  }

  /** Chamar depois de `player.postPhysics()`. Devolve true se a Nagi foi levada de volta. */
  fixedUpdate(): boolean {
    if (!this.level.waterDepthAt) return false;
    const feet = this.player.feet;
    const depth = this.level.waterDepthAt(feet.x, feet.y, feet.z);
    if (depth > cfg.wadeDepth) {
      this.player.teleport(this.safeSpot);
      return true;
    }
    if (this.player.grounded && depth < 0.25) this.safeSpot.copy(feet).setY(feet.y + 0.05);
    return false;
  }
}

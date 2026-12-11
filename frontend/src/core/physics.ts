import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';

export { RAPIER };

/** Mundo Rapier + renderização de debug dos colisores. */
export class Physics {
  readonly world: RAPIER.World;
  readonly debugLines: THREE.LineSegments;
  debugEnabled = false;

  private constructor(gravity: number) {
    this.world = new RAPIER.World({ x: 0, y: -gravity, z: 0 });
    this.debugLines = new THREE.LineSegments(
      new THREE.BufferGeometry(),
      new THREE.LineBasicMaterial({ vertexColors: true, depthTest: false }),
    );
    this.debugLines.renderOrder = 999;
    this.debugLines.frustumCulled = false;
    this.debugLines.visible = false;
  }

  static async create(gravity = 9.81): Promise<Physics> {
    await RAPIER.init();
    return new Physics(gravity);
  }

  step(dt: number): void {
    this.world.timestep = dt;
    this.world.step();
  }

  /**
   * Anota os colisores que existem agora. Quem monta algo no mundo marca antes, monta, e pede
   * com `collidersSince` o que criou, para poder remover tudo depois (ver `remove`).
   */
  mark(): ReadonlySet<number> {
    const handles = new Set<number>();
    this.world.forEachCollider((c) => handles.add(c.handle));
    return handles;
  }

  /** Os colisores criados depois de `mark`. */
  collidersSince(mark: ReadonlySet<number>): RAPIER.Collider[] {
    const created: RAPIER.Collider[] = [];
    this.world.forEachCollider((c) => {
      if (!mark.has(c.handle)) created.push(c);
    });
    return created;
  }

  /** Tira colisores do mundo (os de um mapa que foi descartado, por exemplo). */
  remove(colliders: readonly RAPIER.Collider[]): void {
    for (const c of colliders) this.world.removeCollider(c, false);
  }

  updateDebug(): void {
    this.debugLines.visible = this.debugEnabled;
    if (!this.debugEnabled) return;
    const { vertices, colors } = this.world.debugRender();
    const g = this.debugLines.geometry;
    g.setAttribute('position', new THREE.BufferAttribute(vertices, 3));
    g.setAttribute('color', new THREE.BufferAttribute(colors, 4));
  }

  /** Cria um colisor fixo em formato de caixa (tamanho total, não meia-extensão). */
  addFixedBox(size: THREE.Vector3, pos: THREE.Vector3, quat = new THREE.Quaternion()): RAPIER.Collider {
    const desc = RAPIER.ColliderDesc.cuboid(size.x / 2, size.y / 2, size.z / 2)
      .setTranslation(pos.x, pos.y, pos.z)
      .setRotation(quat);
    return this.world.createCollider(desc);
  }

  /** Cria um colisor trimesh fixo a partir de uma malha (em espaço de mundo). */
  addFixedTrimesh(mesh: THREE.Mesh): RAPIER.Collider {
    mesh.updateWorldMatrix(true, false);
    const geo = mesh.geometry.clone().applyMatrix4(mesh.matrixWorld);
    const pos = geo.getAttribute('position');
    const vertices = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      vertices[i * 3] = pos.getX(i);
      vertices[i * 3 + 1] = pos.getY(i);
      vertices[i * 3 + 2] = pos.getZ(i);
    }
    const indices = geo.index
      ? new Uint32Array(geo.index.array)
      : Uint32Array.from({ length: pos.count }, (_, i) => i);
    geo.dispose();
    return this.world.createCollider(RAPIER.ColliderDesc.trimesh(vertices, indices));
  }
}

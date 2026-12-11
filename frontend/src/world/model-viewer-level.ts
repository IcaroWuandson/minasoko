import * as THREE from 'three';
import type GUI from 'lil-gui';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import type { Assets } from '../core/assets';
import type { Physics } from '../core/physics';
import { applyRetroMaterials, retroMaterial } from '../render/retro-material';
import { isBuilding, loadBuilding, placeBuilding } from './buildings';
import type { Level } from './level';

/**
 * Cena para aprovar modelos dentro do jogo: chão neutro, luz simples e o modelo girando num
 * pedestal. Abrir com ?scene=viewer&model=<nome> (arquivo em public/assets/models/<nome>.glb).
 * Construções ficam paradas no chão, com a colisão ligada: dá para andar, pendurar e subir nelas.
 */
export class ModelViewerLevel implements Level {
  readonly root = new THREE.Group();
  readonly spawn: THREE.Vector3;
  private readonly turntable = new THREE.Group();
  private readonly settings = { spin: true, speed: 0.6 };
  private readonly sun: THREE.DirectionalLight;
  private readonly ambient: THREE.HemisphereLight;

  constructor(physics: Physics, assets: Assets, scene: THREE.Scene, modelName: string) {
    const building = isBuilding(modelName);
    this.spawn = new THREE.Vector3(0, 0, building ? 13 : 4);
    scene.background = new THREE.Color('#5b5f68');
    scene.fog = new THREE.Fog('#5b5f68', building ? 60 : 25, building ? 140 : 60);

    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(80, 80).rotateX(-Math.PI / 2),
      retroMaterial({ color: '#4a4d54' }),
    );
    ground.receiveShadow = true;
    this.root.add(ground);
    physics.addFixedBox(new THREE.Vector3(80, 1, 80), new THREE.Vector3(0, -0.5, 0));

    if (!building) {
      const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.3, 0.12, 24), retroMaterial({ color: '#3a3c42' }));
      pedestal.position.y = 0.06;
      pedestal.receiveShadow = true;
      this.root.add(pedestal);
      physics.addFixedBox(new THREE.Vector3(2.4, 0.12, 2.4), new THREE.Vector3(0, 0.06, 0));
      this.turntable.position.y = 0.12;
    }
    this.root.add(this.turntable);

    this.ambient = new THREE.HemisphereLight('#c8d2e6', '#4a4640', 1.3);
    this.sun = new THREE.DirectionalLight('#fff2dc', 2.2);
    this.sun.position.set(6, 10, 8);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(1024, 1024);
    const c = this.sun.shadow.camera;
    c.left = c.bottom = building ? -22 : -8;
    c.right = c.top = building ? 22 : 8;
    this.sun.shadow.bias = -0.0008;
    this.root.add(this.ambient, this.sun);

    if (building) {
      this.settings.spin = false;
      void loadBuilding(assets, modelName)
        .then((model) => {
          // Peças do mesmo arquivo lado a lado, centradas
          const pieces = [...model.pieces.values()];
          const gap = 2;
          const total = pieces.reduce((w, p) => w + (p.box.max.x - p.box.min.x), 0) + gap * (pieces.length - 1);
          let x = -total / 2;
          for (const piece of pieces) {
            this.root.add(placeBuilding(piece, physics, new THREE.Vector3(x - piece.box.min.x, 0, 0)));
            x += piece.box.max.x - piece.box.min.x + gap;
          }
        })
        .catch((err) => console.error(`Construção "${modelName}" não carregou`, err));
      return;
    }

    void assets
      .loadGLTF(`/assets/models/${modelName}.glb`)
      .then((gltf) => {
        const model = cloneSkinned(gltf.scene);
        applyRetroMaterials(model);
        model.traverse((o) => {
          if ((o as THREE.SkinnedMesh).isSkinnedMesh) o.frustumCulled = false;
        });
        this.turntable.add(model);
      })
      .catch((err) => console.error(`Modelo "${modelName}" não carregou`, err));
  }

  sync(): void {}

  update(frameDt: number): void {
    if (this.settings.spin) this.turntable.rotation.y += frameDt * this.settings.speed;
  }

  addDebug(gui: GUI): void {
    const f = gui.addFolder('Visualizador');
    f.add(this.settings, 'spin').name('Girar');
    f.add(this.settings, 'speed', 0, 3).name('Velocidade');
    f.add(this.sun, 'intensity', 0, 5).name('Luz principal');
    f.add(this.ambient, 'intensity', 0, 4).name('Luz ambiente');
  }
}

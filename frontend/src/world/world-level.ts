import * as THREE from 'three';
import type GUI from 'lil-gui';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { Assets } from '../core/assets';
import type { Physics } from '../core/physics';
import { RetroSky } from '../render/retro-sky';
import { RetroWater } from '../render/retro-water';
import { wind } from '../render/wind';
import { Forest, PINE_MODEL_URL, addTreeColliders, scatterPines, type TreeSpot } from './forest';
import type { Level } from './level';
import { Terrain } from './terrain';
import { createTerrainMesh, loadTerrainTextures, type TerrainTextures } from './terrain-mesh';
import { LAKE, SEA_LEVEL, WORLD_SIZE, lakeDistance, siteHeight, terrainHeight } from './terrain-shape';
import { CAMP, SITES, VILLAGE_CENTER, fromSite } from './village-layout';
import { loadBuilding, placeBuilding, type BuildingModel } from './buildings';
import { DistantBackdrop } from '../render/distant-backdrop';
import { palette } from '../data/palette';

/** Células por lado do terreno (2 m cada). */
const CELLS = 128;
const FOG_COLOR = '#b7c6cf';
/** O que a água reflete: um tom entre o horizonte e o alto do céu. */
const SKY_REFLECTION = '#8eaecb';
/** De onde vem a luz: sol de fim de tarde, a sudoeste. */
const SUN_DIR = new THREE.Vector3(-0.6, 0.58, 0.5).normalize();

/** A luz do mundo numa hora do dia. Céu, névoa, água, sol e pano de fundo mudam juntos. */
interface Mood {
  fog: string;
  zenith: string;
  cloud: string;
  sunDisc: string;
  reflection: string;
  sunDir: THREE.Vector3;
  sunColor: string;
  sunIntensity: number;
  ambientSky: string;
  ambientGround: string;
  ambientIntensity: number;
  /** Tinge o pano de fundo, que já vem pintado com a névoa do dia. */
  backdrop: string;
  cloudiness: number;
}
const DAY: Mood = {
  fog: FOG_COLOR,
  zenith: '#4f7fb8',
  cloud: '#f1ece2',
  sunDisc: '#ffe2ae',
  reflection: SKY_REFLECTION,
  sunDir: SUN_DIR,
  sunColor: '#ffe6c0',
  sunIntensity: 2.2,
  ambientSky: '#c3d3e8',
  ambientGround: '#7a735c',
  ambientIntensity: 1.45,
  backdrop: '#ffffff',
  cloudiness: 0.45,
};
/** Crepúsculo: o sol baixo a oeste, o horizonte cor de caqui e o alto do céu já índigo. */
const DUSK: Mood = {
  fog: '#c98f72',
  zenith: palette.nightSky,
  cloud: '#e9a98c',
  sunDisc: '#ffb070',
  reflection: '#b58a86',
  sunDir: new THREE.Vector3(-0.9, 0.2, 0.38).normalize(),
  sunColor: '#ff9d5c',
  sunIntensity: 1.5,
  ambientSky: '#77709f',
  ambientGround: '#4b3f3a',
  ambientIntensity: 0.85,
  backdrop: '#d9a08c',
  cloudiness: 0.55,
};

/** Chão do recorte de mundo: grade, colisão e onde cada água chega. Não desenha nada. */
export interface WorldGround {
  terrain: Terrain;
  spawn: THREE.Vector3;
  seaMask: Uint8Array;
  lakeMask: Uint8Array;
  pines: TreeSpot[];
}

export function buildWorldGround(physics: Physics): WorldGround {
  const terrain = new Terrain(WORLD_SIZE, CELLS, terrainHeight);
  terrain.addCollider(physics);
  const spawn = flattestSpot(terrain, VILLAGE_CENTER.x, VILLAGE_CENTER.z, 2);
  spawn.y = terrain.heightAt(spawn.x, spawn.z) + 0.05;
  const pines = scatterPines(terrain, {
    seaLevel: SEA_LEVEL,
    waterDepth: (x, y, z) => worldWaterDepth(terrain, x, y, z),
    clearings: worldClearings(spawn),
  });
  addTreeColliders(physics, pines);
  return {
    terrain,
    spawn,
    pines,
    seaMask: terrain.flood(SEA_LEVEL, 0, WORLD_SIZE / 2 - 4),
    lakeMask: terrain.flood(LAKE.level, LAKE.x, LAKE.z),
  };
}

/** Onde não nasce árvore: em volta do spawn e no chão nivelado das construções (com folga). */
export function worldClearings(spawn: THREE.Vector3): { x: number; z: number; radius: number }[] {
  return [
    { x: spawn.x, z: spawn.z, radius: 7 },
    { x: CAMP.fire.x, z: CAMP.fire.z, radius: CAMP.clearing },
    ...SITES.map((s) => ({ x: s.x, z: s.z, radius: Math.hypot(s.halfX, s.halfZ) + 2.5 })),
  ];
}

/** O ponto mais plano num quadrado de lado 2 × `reach` em volta de (x, z): bom lugar para nascer. */
function flattestSpot(terrain: Terrain, x: number, z: number, reach: number): THREE.Vector3 {
  const best = new THREE.Vector3(x, 0, z);
  let bestSlope = Infinity;
  for (let dz = -reach; dz <= reach; dz += 2) {
    for (let dx = -reach; dx <= reach; dx += 2) {
      const slope = terrain.slopeAt(x + dx, z + dz);
      if (slope < bestSlope) {
        bestSlope = slope;
        best.set(x + dx, 0, z + dz);
      }
    }
  }
  return best;
}

/**
 * Quanto de água tem acima do ponto (m). Zero ou negativo = fora d'água.
 * Considera o nível parado; a onda (centímetros) fica para quando houver nado e boia.
 */
export function worldWaterDepth(terrain: Terrain, x: number, y: number, z: number): number {
  if (!terrain.contains(x, z)) return SEA_LEVEL - y;
  const ground = terrain.heightAt(x, z);
  // O lago fica numa bacia acima do mar: só conta dentro dela
  if (ground < LAKE.level && lakeDistance(x, z) < 1.2) return LAKE.level - y;
  if (ground < SEA_LEVEL) return SEA_LEVEL - y;
  return 0;
}

const scratchColor = new THREE.Color();

/**
 * Recorte de mundo no estilo retrô realista: vale fechado por colinas verdes, lago numa bacia,
 * vila entre o lago e a praia, santuário e pagode no morro a leste, mar ao sul e, bem longe, um
 * monte nevado. Relevo, texturas, ondas, nuvens, vento e a distribuição das árvores saem de
 * Perlin noise; as construções ficam nos terrenos de village-layout.ts.
 * Abrir com ?scene=world.
 */
export class WorldLevel implements Level {
  readonly root = new THREE.Group();
  readonly spawn: THREE.Vector3;
  readonly terrain: Terrain;
  readonly sea: RetroWater;
  readonly lake: RetroWater;
  private readonly sky: RetroSky;
  private readonly sun: THREE.DirectionalLight;
  private readonly ambient: THREE.HemisphereLight;
  private readonly fog: THREE.Fog;
  private readonly backdrop: DistantBackdrop;
  private readonly sunDir = SUN_DIR.clone();
  private duskAmount = 0;
  private readonly focus = new THREE.Vector3();
  private readonly forward = new THREE.Vector3();

  static async load(physics: Physics, scene: THREE.Scene, assets: Assets): Promise<WorldLevel> {
    const names = [...new Set(SITES.flatMap((s) => s.pieces.map((p) => p.model)))];
    const [textures, pine, ...models] = await Promise.all([
      loadTerrainTextures(),
      assets.loadGLTF(PINE_MODEL_URL),
      // Uma construção que ainda não foi gerada não derruba o mundo: só fica faltando
      ...names.map((name) =>
        loadBuilding(assets, name).catch((err) => {
          console.warn(`Construção "${name}" não carregou`, err);
          return null;
        }),
      ),
    ]);
    return new WorldLevel(physics, scene, textures, pine, models.filter((m): m is BuildingModel => m !== null));
  }

  constructor(physics: Physics, private readonly scene: THREE.Scene, textures: TerrainTextures, pine: GLTF, buildings: BuildingModel[] = []) {
    const ground = buildWorldGround(physics);
    this.terrain = ground.terrain;
    this.spawn = ground.spawn;

    this.fog = new THREE.Fog(FOG_COLOR, 45, 330);
    scene.fog = this.fog;
    scene.background = new THREE.Color(FOG_COLOR);

    this.root.add(
      createTerrainMesh(this.terrain, textures, {
        seaLevel: SEA_LEVEL,
        lakes: [{ mask: ground.lakeMask, level: LAKE.level }],
      }),
    );

    // Mar: índigo, com ondas que lavam a praia. Lago: azul-esverdeado e calmo.
    this.sea = new RetroWater(this.terrain, {
      level: SEA_LEVEL,
      mask: ground.seaMask,
      shallow: '#3f8f93',
      deep: '#1d3558',
      sky: SKY_REFLECTION,
      reflect: 0.6,
      deepAt: 3.2,
      waveHeight: 0.14,
      waveLength: 22,
      waveSpeed: 0.4,
      foam: 0.2,
      horizon: 900,
      seed: 4242,
    });
    this.lake = new RetroWater(this.terrain, {
      level: LAKE.level,
      mask: ground.lakeMask,
      shallow: '#4d8f7f',
      deep: '#1f4a4c',
      sky: SKY_REFLECTION,
      reflect: 0.4,
      deepAt: 2.4,
      waveHeight: 0.03,
      waveLength: 10,
      waveSpeed: 0.3,
      rippleSize: 1.0,
      foam: 0.05,
      foamStrength: 0.3,
      seed: 777,
    });
    this.root.add(this.sea.mesh, this.lake.mesh);

    this.root.add(new Forest(pine, ground.pines).object);

    // Construções: cada peça no chão nivelado do seu terreno
    for (const site of SITES) {
      const y = siteHeight(site);
      for (const p of site.pieces) {
        const piece = buildings.find((b) => b.name === p.model)?.pieces.get(p.piece);
        if (!piece) continue;
        const at = fromSite(site, p.dx ?? 0, p.dz ?? 0);
        this.root.add(placeBuilding(piece, physics, new THREE.Vector3(at.x, y, at.z), site.yaw + (p.dyaw ?? 0)));
      }
    }

    this.backdrop = new DistantBackdrop({ haze: FOG_COLOR, sunDir: SUN_DIR });
    this.root.add(this.backdrop.object);

    this.sky = new RetroSky({
      zenith: '#4f7fb8',
      horizon: FOG_COLOR,
      cloud: '#f1ece2',
      sun: '#ffe2ae',
      sunDir: SUN_DIR,
      cloudiness: 0.45,
    });
    this.root.add(this.sky.mesh);

    this.ambient = new THREE.HemisphereLight('#c3d3e8', '#7a735c', 1.45);
    this.sun = new THREE.DirectionalLight('#ffe6c0', 2.2);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    const c = this.sun.shadow.camera;
    c.left = c.bottom = -40;
    c.right = c.top = 40;
    c.near = 1;
    c.far = 220;
    this.sun.shadow.bias = -0.0006;
    this.sun.shadow.normalBias = 0.06;
    this.root.add(this.ambient, this.sun, this.sun.target);
    this.aimSun(this.spawn);
  }

  sync(): void {}

  update(_frameDt: number, time: number, camera: THREE.Camera): void {
    wind.uWindTime.value = time;
    this.sea.update(time);
    this.lake.update(time);
    this.sky.update(time, camera);
    // A sombra cobre só a região em volta de onde a câmera olha
    camera.getWorldDirection(this.forward);
    camera.getWorldPosition(this.focus).addScaledVector(this.forward, 12);
    this.aimSun(this.focus);
  }

  waterDepthAt(x: number, y: number, z: number): number {
    return worldWaterDepth(this.terrain, x, y, z);
  }

  /** Quanto do crepúsculo já entrou: 0 = a luz de dia do jogo, 1 = crepúsculo (tela de início). */
  get dusk(): number {
    return this.duskAmount;
  }

  /** Leva a luz do mundo do dia (0) ao crepúsculo (1). Pode ser chamado todo frame. */
  setDusk(amount: number): void {
    const t = THREE.MathUtils.clamp(amount, 0, 1);
    if (t === this.duskAmount) return;
    this.duskAmount = t;
    const mix = (target: THREE.Color, key: 'fog' | 'zenith' | 'cloud' | 'sunDisc' | 'reflection' | 'sunColor' | 'ambientSky' | 'ambientGround' | 'backdrop'): void => {
      target.set(DAY[key]).lerp(scratchColor.set(DUSK[key]), t);
    };
    const num = (key: 'sunIntensity' | 'ambientIntensity' | 'cloudiness'): number => THREE.MathUtils.lerp(DAY[key], DUSK[key], t);
    mix(this.fog.color, 'fog');
    if (this.scene.background instanceof THREE.Color) this.scene.background.copy(this.fog.color);
    const sky = this.sky.uniforms;
    sky.uHorizon.value.copy(this.fog.color);
    mix(sky.uZenith.value, 'zenith');
    mix(sky.uCloud.value, 'cloud');
    mix(sky.uSun.value, 'sunDisc');
    sky.uCloudiness.value = num('cloudiness');
    this.sunDir.copy(DAY.sunDir).lerp(DUSK.sunDir, t).normalize();
    sky.uSunDir.value.copy(this.sunDir);
    mix(this.sea.uniforms.uSky.value, 'reflection');
    mix(this.lake.uniforms.uSky.value, 'reflection');
    mix(this.sun.color, 'sunColor');
    this.sun.intensity = num('sunIntensity');
    mix(this.ambient.color, 'ambientSky');
    mix(this.ambient.groundColor, 'ambientGround');
    this.ambient.intensity = num('ambientIntensity');
    mix(this.backdrop.material.color, 'backdrop');
  }

  addDebug(gui: GUI): void {
    const f = gui.addFolder('Mundo');
    f.add(this.sun, 'intensity', 0, 5).name('Sol');
    f.add(this.ambient, 'intensity', 0, 4).name('Luz ambiente');
    f.add(this.fog, 'far', 80, 600).name('Névoa (distância)');
    f.add(this.sky.uniforms.uCloudiness, 'value', 0, 1).name('Nuvens');
    f.add(wind.uWindStrength, 'value', 0, 4).name('Vento');
    f.add(this.sea.uniforms.uWaveHeight, 'value', 0, 0.6).name('Ondas do mar (m)');
    f.add(this.lake.uniforms.uWaveHeight, 'value', 0, 0.2).name('Ondas do lago (m)');
  }

  private aimSun(focus: THREE.Vector3): void {
    // Arredonda para a sombra não tremer quando a câmera anda
    const x = Math.round(focus.x);
    const z = Math.round(focus.z);
    const y = this.terrain.heightAt(x, z);
    this.sun.target.position.set(x, y, z);
    this.sun.position.set(x, y, z).addScaledVector(this.sunDir, 110);
  }
}

import * as THREE from 'three';
import type GUI from 'lil-gui';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { Assets } from '../core/assets';
import { RAPIER, type Physics } from '../core/physics';
import type { GrassDensity } from '../core/settings';
import { disposeObject } from '../render/dispose';
import { RetroSky } from '../render/retro-sky';
import { RetroWater } from '../render/retro-water';
import { wind } from '../render/wind';
import { Animals, loadAnimalModels, type AnimalModels, type Obstacle } from '../wildlife/animals';
import { Enemies, loadEnemyModels, type EnemyModels } from '../enemies';
import { Villagers, loadVillagerModels, type VillagerModels } from '../villagers';
import { gateSiteOf } from './gates';
import { Birds, loadBirdModels, type BirdModels } from '../wildlife/birds';
import { Forest, TREE_SPECIES, addTreeColliders, loadTreeModels, scatterTrees, type TreeModels, type TreeSpot } from './forest';
import { GRASS_MODEL_URL, Grass, scatterGrass } from './grass';
import type { Level } from './level';
import { Rocks, addRockColliders, loadRockModels, rockShape, scatterRocks, type RockModels, type RockSpot } from './rocks';
import type { MapDefinition, WaterBody } from './maps/map-definition';
import { MINASOKO } from './maps/minasoko';
import { Terrain } from './terrain';
import { createTerrainMesh, loadTerrainTextures, type TerrainTextures } from './terrain-mesh';
import { yardOf } from './site-leveling';
import { fromSite, type Site, type SitePiece } from './village-layout';
import { loadBuilding, placeBuilding, type BuildingModel } from './buildings';
import { DistantBackdrop } from '../render/distant-backdrop';

/** Chão de um mapa: grade, colisão e onde cada água chega. Não desenha nada. */
export interface WorldGround {
  terrain: Terrain;
  spawn: THREE.Vector3;
  /** Uma máscara por água do mapa, na mesma ordem de `def.waters` (ver Terrain.flood). */
  waterMasks: Uint8Array[];
  trees: TreeSpot[];
  rocks: RockSpot[];
}

/** Monta o chão de um mapa: terreno, árvores e pedras, com os colisores. Sem `def`, o de Minasoko. */
export function buildWorldGround(physics: Physics, def: MapDefinition = MINASOKO): WorldGround {
  const terrain = new Terrain(def.size, def.cells, def.heightAt);
  terrain.addCollider(physics);
  const spawn = flattestSpot(terrain, def.spawnNear.x, def.spawnNear.z, 2);
  spawn.y = terrain.heightAt(spawn.x, spawn.z) + 0.05;
  const waterMasks = def.waters.map((w) => terrain.flood(w.level, w.source.x, w.source.z));
  const trees = scatterTrees(terrain, {
    seaLevel: def.seaLevel,
    waterDepth: (x, y, z) => waterDepth(def.waters, waterMasks, terrain, x, y, z),
    clearings: worldClearings(spawn, def),
    trailAt: def.trailAt,
    ...def.trees,
  });
  addTreeColliders(physics, trees);
  const rocks = scatterRocks(terrain, {
    seaLevel: def.seaLevel,
    waterDepth: (x, y, z) => waterDepth(def.waters, waterMasks, terrain, x, y, z),
    clearings: worldClearings(spawn, def),
    trees,
    trailAt: def.trailAt,
    ...def.rocks,
  });
  addRockColliders(physics, rocks);
  return { terrain, spawn, trees, rocks, waterMasks };
}

/**
 * Altura da base de uma peça que fica fora do chão nivelado (`ground`): o relevo natural no ponto
 * de apoio dela. `null` para as peças comuns, que ficam na altura do terreno.
 */
export function pieceHeight(terrain: Terrain, site: Site, p: SitePiece): number | null {
  if (!p.ground) return null;
  const c = Math.cos(p.dyaw ?? 0);
  const s = Math.sin(p.dyaw ?? 0);
  const [gx, gz] = p.ground;
  const at = fromSite(site, (p.dx ?? 0) + gx * c + gz * s, (p.dz ?? 0) - gx * s + gz * c);
  return terrain.heightAt(at.x, at.z);
}

/** Onde não nasce árvore: em volta do spawn e no chão nivelado das construções (com folga). */
export function worldClearings(spawn: THREE.Vector3, def: MapDefinition = MINASOKO): { x: number; z: number; radius: number }[] {
  return [
    { x: spawn.x, z: spawn.z, radius: 7 },
    ...def.clearings,
    ...def.sites.map((s) => ({ x: s.x, z: s.z, radius: Math.hypot(s.halfX, s.halfZ) + 2.5 })),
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
 * `masks`: o alcance de cada água (WorldGround.waterMasks), para as que não dizem onde ficam.
 */
export function waterDepth(waters: WaterBody[], masks: Uint8Array[] | null, terrain: Terrain, x: number, y: number, z: number): number {
  if (!terrain.contains(x, z)) {
    const open = waters.find((w) => w.open);
    return open ? open.level - y : 0;
  }
  const ground = terrain.heightAt(x, z);
  for (let i = 0; i < waters.length; i++) {
    const water = waters[i];
    if (ground >= water.level) continue;
    if (water.covers ? water.covers(x, z) : masks !== null && floods(terrain, masks[i], x, z)) return water.level - y;
  }
  return 0;
}

/** A inundação desta máscara chega à célula de (x, z)? */
function floods(terrain: Terrain, mask: Uint8Array, x: number, z: number): boolean {
  const ix = Math.min(terrain.cells - 1, Math.max(0, Math.floor((x + terrain.size / 2) / terrain.step)));
  const iz = Math.min(terrain.cells - 1, Math.max(0, Math.floor((z + terrain.size / 2) / terrain.step)));
  return (
    mask[terrain.index(ix, iz)] + mask[terrain.index(ix + 1, iz)] + mask[terrain.index(ix, iz + 1)] + mask[terrain.index(ix + 1, iz + 1)] > 0
  );
}

/** Profundidade da água em Minasoko (lago e mar), só com o terreno. */
export function worldWaterDepth(terrain: Terrain, x: number, y: number, z: number): number {
  return waterDepth(MINASOKO.waters, null, terrain, x, y, z);
}

/** Altura do que houver em (x, z) visto de cima (telhado, pedra, chão); `null` fora de tudo. */
export function topAt(physics: Physics, x: number, z: number): number | null {
  const hit = physics.world.castRay(new RAPIER.Ray({ x, y: 400, z }, { x: 0, y: -1, z: 0 }), 800, true);
  return hit ? 400 - hit.timeOfImpact : null;
}

/** Troncos e pedras que bloqueiam, como círculos no chão: o que os animais contornam. */
export function groundObstacles(ground: WorldGround): { trees: Obstacle[]; rocks: Obstacle[] } {
  return {
    trees: ground.trees.map((t) => ({ x: t.x, z: t.z, radius: TREE_SPECIES[t.species].trunk.radius * t.scale })),
    rocks: ground.rocks.filter((r) => rockShape(r).hulls.length > 0).map((r) => ({ x: r.x, z: r.z, radius: rockShape(r).radius * r.scale })),
  };
}

const scratchColor = new THREE.Color();

/**
 * Um mapa do mundo aberto, no estilo retrô realista, montado a partir de uma definição
 * (world/maps): relevo, águas, árvores, construções, céu, luz e pano de fundo. Relevo, texturas,
 * ondas, nuvens, vento e a distribuição das árvores saem de Perlin noise.
 * `dispose()` tira tudo do mundo, para outro mapa entrar no lugar.
 */
export class WorldLevel implements Level {
  readonly root = new THREE.Group();
  readonly spawn: THREE.Vector3;
  readonly terrain: Terrain;
  /** Uma por água da definição, na mesma ordem. */
  readonly waters: RetroWater[];
  private readonly ground: WorldGround;
  private readonly grass: Grass;
  private readonly forest: Forest;
  private readonly rocks: Rocks;
  readonly birds: Birds;
  readonly animals: Animals;
  readonly enemies: Enemies;
  readonly villagers: Villagers;
  private readonly sky: RetroSky;
  private readonly sun: THREE.DirectionalLight;
  private readonly ambient: THREE.HemisphereLight;
  private readonly fog: THREE.Fog;
  private readonly backdrop: DistantBackdrop;
  private readonly sunDir: THREE.Vector3;
  private readonly colliders: RAPIER.Collider[];
  private debugFolder: GUI | null = null;
  private duskAmount = 0;
  private readonly focus = new THREE.Vector3();
  private readonly forward = new THREE.Vector3();
  private readonly eye = new THREE.Vector3();

  static async load(def: MapDefinition, physics: Physics, scene: THREE.Scene, assets: Assets): Promise<WorldLevel> {
    const names = [...new Set(def.sites.flatMap((s) => s.pieces.map((p) => p.model)))];
    const [textures, trees, rocks, grass, birds, animals, enemies, villagers, ...models] = await Promise.all([
      loadTerrainTextures(),
      loadTreeModels((url) => assets.loadGLTF(url)),
      loadRockModels((url) => assets.loadGLTF(url)),
      assets.loadGLTF(GRASS_MODEL_URL).catch((err) => {
        console.warn('A grama não carregou', err);
        return null;
      }),
      loadBirdModels((url) => assets.loadGLTF(url)),
      loadAnimalModels((url) => assets.loadGLTF(url)),
      loadEnemyModels((url) => assets.loadGLTF(url)),
      def.villagers?.length ? loadVillagerModels((url) => assets.loadGLTF(url)) : {},
      // Uma construção que ainda não foi gerada não derruba o mundo: só fica faltando
      ...names.map((name) =>
        loadBuilding(assets, name).catch((err) => {
          console.warn(`Construção "${name}" não carregou`, err);
          return null;
        }),
      ),
    ]);
    return new WorldLevel(def, physics, scene, textures, trees, models.filter((m): m is BuildingModel => m !== null), rocks, grass, birds, animals, enemies, villagers);
  }

  constructor(
    readonly def: MapDefinition,
    private readonly physics: Physics,
    private readonly scene: THREE.Scene,
    private readonly textures: TerrainTextures,
    trees: TreeModels,
    buildings: BuildingModel[] = [],
    rocks: RockModels = {},
    grass: GLTF | null = null,
    birds: BirdModels = {},
    animals: AnimalModels = {},
    enemies: EnemyModels = {},
    villagers: VillagerModels = {},
  ) {
    const day = def.mood.day;
    // Tudo o que este construtor põe na física é deste mapa, e sai junto com ele
    const mark = physics.mark();
    const ground = buildWorldGround(physics, def);
    this.ground = ground;
    this.terrain = ground.terrain;
    this.spawn = ground.spawn;
    this.sunDir = day.sunDir.clone();

    this.fog = new THREE.Fog(day.fog, def.fog.near, def.fog.far);
    scene.fog = this.fog;
    scene.background = new THREE.Color(day.fog);

    const terrainMesh = createTerrainMesh(this.terrain, textures, {
      seaLevel: def.seaLevel,
      lakes: def.waters.flatMap((w, i) => (w.muddy ? [{ mask: ground.waterMasks[i], level: w.level }] : [])),
      yardAt: (x, z) => yardOf(def.sites, x, z),
      trailAt: def.trailAt,
      look: def.ground,
    });
    this.root.add(terrainMesh);

    this.waters = def.waters.map(
      (w, i) => new RetroWater(this.terrain, { ...w.look, level: w.level, mask: ground.waterMasks[i], sky: w.glow ?? day.reflection }),
    );
    for (const water of this.waters) this.root.add(water.mesh);

    this.forest = new Forest(trees, ground.trees);
    this.rocks = new Rocks(rocks, ground.rocks);
    this.root.add(this.forest.object, this.rocks.object);

    // Grama: nasce onde a malha do chão pinta grama (o primeiro dos quatro pesos de cada vértice)
    const splat = terrainMesh.geometry.getAttribute('splat');
    this.grass = new Grass(
      grass,
      grass
        ? scatterGrass(this.terrain, {
            grassWeight: (vertex) => splat.getX(vertex),
            waterDepth: (x, y, z) => waterDepth(def.waters, ground.waterMasks, this.terrain, x, y, z),
            sites: def.sites,
            trailAt: def.trailAt,
            ...def.grass,
          })
        : [],
      def.ground?.tint,
    );
    this.root.add(this.grass.object);

    // Construções: cada peça no chão nivelado do seu terreno
    for (const site of def.sites) {
      const y = def.siteHeight(site);
      for (const p of site.pieces) {
        const piece = buildings.find((b) => b.name === p.model)?.pieces.get(p.piece);
        if (!piece) continue;
        const at = fromSite(site, p.dx ?? 0, p.dz ?? 0);
        this.root.add(placeBuilding(piece, physics, new THREE.Vector3(at.x, pieceHeight(this.terrain, site, p) ?? y, at.z), site.yaw + (p.dyaw ?? 0)));
      }
    }
    this.colliders = physics.collidersSince(mark);

    this.birds = new Birds(birds, {
      terrain: this.terrain,
      waterDepth: (x, y, z) => waterDepth(def.waters, ground.waterMasks, this.terrain, x, y, z),
      sites: def.sites,
      boulders: ground.rocks.filter((r) => r.kind === 'boulder'),
      topAt: (x, z) => topAt(physics, x, z),
      ...def.birds,
    });
    this.root.add(this.birds.object);

    this.animals = new Animals(animals, {
      terrain: this.terrain,
      waterDepth: (x, y, z) => waterDepth(def.waters, ground.waterMasks, this.terrain, x, y, z),
      sites: def.sites,
      ...groundObstacles(ground),
      seaLevel: def.seaLevel,
      avoid: [{ x: this.spawn.x, z: this.spawn.z, radius: 30 }],
      ...def.animals,
    });
    this.root.add(this.animals.object);

    this.enemies = new Enemies(enemies, {
      terrain: this.terrain,
      waterDepth: (x, y, z) => waterDepth(def.waters, ground.waterMasks, this.terrain, x, y, z),
      sites: def.sites,
      gates: def.gates.map((gate) => gateSiteOf(def, gate)),
      ...groundObstacles(ground),
      spawn: this.spawn,
      ...def.enemies,
    });
    this.root.add(this.enemies.object);

    this.villagers = new Villagers(villagers, {
      terrain: this.terrain,
      waterDepth: (x, y, z) => waterDepth(def.waters, ground.waterMasks, this.terrain, x, y, z),
      sites: def.sites,
      ...groundObstacles(ground),
      posts: def.villagers ?? [],
    });
    this.root.add(this.villagers.object);

    this.backdrop = new DistantBackdrop({ ...def.backdrop, haze: day.fog, sunDir: day.sunDir });
    this.root.add(this.backdrop.object);

    this.sky = new RetroSky({
      zenith: day.zenith,
      horizon: day.fog,
      cloud: day.cloud,
      sun: day.sunDisc,
      sunDir: day.sunDir,
      cloudiness: day.cloudiness,
    });
    this.root.add(this.sky.mesh);

    this.ambient = new THREE.HemisphereLight(day.ambientSky, day.ambientGround, day.ambientIntensity);
    this.sun = new THREE.DirectionalLight(day.sunColor, day.sunIntensity);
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

  /**
   * Tira o mapa do mundo: sai da cena, remove os colisores e libera malhas, materiais, sombra e
   * as texturas do chão. Os modelos (.glb) e os materiais das construções ficam: são do jogo todo.
   */
  dispose(): void {
    this.root.removeFromParent();
    this.physics.remove(this.colliders);
    this.colliders.length = 0;
    disposeObject(this.root);
    for (const texture of Object.values(this.textures)) texture.dispose();
    this.sun.dispose();
    this.debugFolder?.destroy();
    this.debugFolder = null;
  }

  sync(): void {
    // Os pousos são achados por raio, e a física só responde a raios depois de um passo
    this.birds.settle();
  }

  update(frameDt: number, time: number, camera: THREE.Camera, player?: THREE.Vector3): void {
    wind.uWindTime.value = time;
    for (const water of this.waters) water.update(time);
    this.sky.update(time, camera);
    this.grass.update(camera);
    // A sombra cobre só a região em volta de onde a câmera olha
    camera.getWorldDirection(this.forward);
    camera.getWorldPosition(this.focus).addScaledVector(this.forward, 12);
    this.aimSun(this.focus);
    camera.getWorldPosition(this.eye);
    // Além da névoa nada aparece: mata e pedras de lá nem entram no desenho
    this.forest.update(this.eye, this.fog.far);
    this.rocks.update(this.eye, this.fog.far);
    this.birds.update(frameDt, time, player ?? null, this.eye);
    this.animals.update(frameDt, time, player ?? null, this.eye);
    this.enemies.update(frameDt, time, this.eye);
    this.villagers.update(frameDt, time, player ?? null, this.eye);
  }

  /** Opção "Grama" das configurações. */
  setGrass(density: GrassDensity): void {
    this.grass.setDensity(density);
  }

  /** Nível de qualidade: as árvores projetam sombra ou não. */
  setTreeShadows(on: boolean): void {
    this.forest.setShadows(on);
  }

  /** Nível de qualidade: multiplica a distância até onde animais, aves e aldeões são desenhados. */
  setWildlifeRange(factor: number): void {
    this.animals.range = factor;
    this.birds.range = factor;
    this.villagers.range = factor;
  }

  waterDepthAt(x: number, y: number, z: number): number {
    return waterDepth(this.def.waters, this.ground.waterMasks, this.terrain, x, y, z);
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
    const { day, dusk } = this.def.mood;
    const mix = (target: THREE.Color, key: 'fog' | 'zenith' | 'cloud' | 'sunDisc' | 'reflection' | 'sunColor' | 'ambientSky' | 'ambientGround' | 'backdrop'): void => {
      target.set(day[key]).lerp(scratchColor.set(dusk[key]), t);
    };
    const num = (key: 'sunIntensity' | 'ambientIntensity' | 'cloudiness'): number => THREE.MathUtils.lerp(day[key], dusk[key], t);
    mix(this.fog.color, 'fog');
    if (this.scene.background instanceof THREE.Color) this.scene.background.copy(this.fog.color);
    const sky = this.sky.uniforms;
    sky.uHorizon.value.copy(this.fog.color);
    mix(sky.uZenith.value, 'zenith');
    mix(sky.uCloud.value, 'cloud');
    mix(sky.uSun.value, 'sunDisc');
    sky.uCloudiness.value = num('cloudiness');
    this.sunDir.copy(day.sunDir).lerp(dusk.sunDir, t).normalize();
    sky.uSunDir.value.copy(this.sunDir);
    this.waters.forEach((water, i) => {
      if (!this.def.waters[i].glow) mix(water.uniforms.uSky.value, 'reflection');
    });
    mix(this.sun.color, 'sunColor');
    this.sun.intensity = num('sunIntensity');
    mix(this.ambient.color, 'ambientSky');
    mix(this.ambient.groundColor, 'ambientGround');
    this.ambient.intensity = num('ambientIntensity');
    mix(this.backdrop.material.color, 'backdrop');
  }

  addDebug(gui: GUI): void {
    this.debugFolder?.destroy();
    const f = gui.addFolder('Mundo');
    this.debugFolder = f;
    f.add(this.sun, 'intensity', 0, 5).name('Sol');
    f.add(this.ambient, 'intensity', 0, 4).name('Luz ambiente');
    f.add(this.fog, 'far', 80, 600).name('Névoa (distância)');
    f.add(this.sky.uniforms.uCloudiness, 'value', 0, 1).name('Nuvens');
    f.add(wind.uWindStrength, 'value', 0, 4).name('Vento');
    this.waters.forEach((water, i) => {
      f.add(water.uniforms.uWaveHeight, 'value', 0, 0.6).name(`Ondas: ${this.def.waters[i].name} (m)`);
    });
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

import * as THREE from 'three';
import { Loop } from './core/loop';
import { Input } from './core/input';
import { Physics } from './core/physics';
import { Assets } from './core/assets';
import { Audio } from './core/audio';
import { Debug } from './core/debug';
import { GameState } from './core/game-state';
import { GameSounds } from './core/game-sounds';
import { GAME_SCORE, GenerativeMusic, MENU_SCORE, STORY_SCORE } from './core/generative-music';
import { SettingsStore, browserStorage, createDefaults, type Settings } from './core/settings';
import { QualityGovernor, deviceResolution, guessLevel, readDeviceHints, resolveGraphics } from './core/quality';
import { PlayerController } from './player/player-controller';
import { CameraRig } from './player/camera-rig';
import { TestLevel } from './world/test-level';
import { ArtTestLevel } from './world/art-test-level';
import { ModelViewerLevel } from './world/model-viewer-level';
import { WorldLevel } from './world/world-level';
import type { Level } from './world/level';
import { NagiModel } from './player/nagi-model';
import { NagiAnimator } from './player/nagi-animator';
import { DeepWaterGuard } from './player/deep-water-guard';
import { PlayerSoundTracker } from './player/player-sound-events';
import { Hud } from './ui/hud';
import { MOGU_SPOT, TitleScene } from './title/title-scene';
import { MOGU_MODEL_URL, MOGU_SKELETON, Mogu, moguConfig } from './companion/mogu';
import { BondDirector, type BondCue } from './companion/bond-director';
import { MoguVoice } from './companion/mogu-voice';
import { Subtitle } from './ui/subtitle';
import { BootScreen } from './ui/boot-screen';
import { GameMenu } from './ui/game-menu';
import { MenuSounds } from './ui/menu-sounds';
import { applyTheme } from './ui/theme';
import { text } from './ui/strings';
import { buildMapData, type MapData } from './world/map-data';
import { GateWatch, gateArrival, gateSiteOf } from './world/gates';
import { HOME_MAP, MAPS, getMap, type Gate } from './world/maps';
import { Veil, wait } from './ui/veil';
import { INTRO } from './story/intro-script';
import { ScrollCutscene } from './story/scroll-cutscene';
import { groveAt, trailAt } from './world/ground-cover';
import { PHYSICS_STEP, cameraConfig, playerConfig } from './data/config';

const STATE_LABEL: Record<string, string | undefined> = { hang: 'pendurada', climb: 'subindo', roll: 'rolando', attack: 'atacando' };

async function main(): Promise<void> {
  const canvas = document.querySelector<HTMLCanvasElement>('#game')!;
  const uiRoot = document.querySelector<HTMLElement>('#ui')!;

  // Renderização
  const settings = new SettingsStore(browserStorage(), createDefaults(Math.min(devicePixelRatio, 2)));
  // Qualidade: no automático o nível parte do que ficou salvo ou, na primeira vez, de um palpite
  // pelo aparelho; daí em diante o governador ajusta pelo tempo de quadro
  const startQuality = settings.value.graphics;
  const firstLevel = startQuality.autoLevel ?? guessLevel(readDeviceHints());
  const fixedLevel = startQuality.quality === 'auto' ? firstLevel : startQuality.quality === 'custom' ? 'high' : startQuality.quality;
  // A suavização de bordas só se escolhe ao criar o render: no nível baixo ela fica de fora
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: fixedLevel !== 'low', powerPreference: 'high-performance' });
  // Com o nome da placa de vídeo o palpite da primeira vez melhora
  const governor = new QualityGovernor(startQuality.autoLevel ?? guessLevel(readDeviceHints(renderer.getContext())));
  if (startQuality.autoLevel === null) settings.update('graphics', { autoLevel: governor.level });
  renderer.setPixelRatio(resolveGraphics(settings.value.graphics).resolution);
  renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true;
  // O Mogu da tela de início é cortado na linha d'água
  renderer.localClippingEnabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const params = new URLSearchParams(location.search);
  // Sem ?scene= vale o mundo aberto: é ele que aparece atrás da tela de início
  const sceneName = params.get('scene') ?? 'world';
  // Fora da fase de movimento, sem tone mapping: as cores das texturas saem exatas
  renderer.toneMapping = sceneName === 'test' ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x9ec9e8);
  scene.fog = new THREE.Fog(0x9ec9e8, 40, 90);
  const camera = new THREE.PerspectiveCamera(settings.value.camera.fov, innerWidth / innerHeight, 0.1, 1500);
  scene.add(camera);

  // Abertura: cobre a tela enquanto tudo carrega. ?notitle vai direto ao jogo, sem ela.
  applyTheme();
  boot = params.has('notitle') ? null : new BootScreen(uiRoot);

  // Sistemas
  boot?.setProgress(0.05, text.boot.physics);
  const physics = await Physics.create();
  boot?.setProgress(0.3, text.boot.world);
  const input = new Input(canvas, settings);
  const assets = new Assets(renderer);
  const audio = new Audio(camera);
  const debug = new Debug(renderer);
  // Os painéis de debug não aparecem por cima da abertura
  if (boot) debug.setSuppressed(true);
  scene.add(physics.debugLines);

  // Mundo e jogador
  // O mundo aberto é um mapa de world/maps; ?map= escolhe qual (sem ele, o inicial)
  let level: Level =
    sceneName === 'world'
      ? await WorldLevel.load(getMap(params.get('map')), physics, scene, assets)
      : sceneName === 'art'
        ? new ArtTestLevel(physics, scene)
        : sceneName === 'viewer'
          ? new ModelViewerLevel(physics, assets, scene, params.get('model') ?? 'nagi')
          : new TestLevel(physics);
  scene.add(level.root);
  boot?.setProgress(0.8, text.boot.nagi);
  const nagi = await NagiModel.load(assets);
  const animator = new NagiAnimator(nagi);
  scene.add(nagi.scarf.mesh);
  const player = new PlayerController(physics, level.spawn, nagi.object);
  scene.add(player.object);
  const cam = new CameraRig(camera, physics, player.body);
  const waterGuard = new DeepWaterGuard(level, player);
  // O Mogu acompanha a Nagi pelo mundo aberto; sem o modelo, o jogo segue sem ele
  const mogu =
    level instanceof WorldLevel
      ? await assets
          .loadGLTF(MOGU_MODEL_URL)
          .then((gltf) => new Mogu(physics, { waterDepth: (x, y, z) => level.waterDepthAt?.(x, y, z) ?? 0 }, level.spawn, gltf, player.collider))
          .catch((err) => (console.warn('O Mogu não carregou', err), null))
      : null;
  if (mogu) scene.add(mogu.object);
  const scratch = new THREE.Vector3();
  /** Põe o Mogu ao lado da Nagi (na chegada a um mapa, por exemplo). */
  const moguBeside = (): void => {
    if (!mogu) return;
    const feet = player.feet;
    const x = feet.x + Math.cos(player.facing) * 1.4;
    const z = feet.z - Math.sin(player.facing) * 1.4;
    const y = level instanceof WorldLevel ? level.terrain.heightAt(x, z) + 0.05 : feet.y;
    mogu.place(scratch.set(x, y, z), player.facing);
  };
  moguBeside();
  const sounds = new GameSounds(audio.context, audio.channelInput('sfx'));
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // Tela de início: a cena do acampamento só existe no mapa inicial do mundo aberto
  const createTitle = async (): Promise<TitleScene | null> =>
    level instanceof WorldLevel && level.def.id === HOME_MAP
      ? TitleScene.create(
          {
            scene,
            camera,
            level,
            player,
            animator,
            rig: cam,
            ui: uiRoot,
            gameFov: () => settings.value.camera.fov,
            sounds,
            reducedMotion,
          },
          physics,
          assets,
        )
      : null;
  let title = await createTitle();
  const soundTracker = new PlayerSoundTracker();
  // Cada mapa tem a sua música, o seu vento e os seus portões
  const mapOf = (): WorldLevel | null => (level instanceof WorldLevel ? level : null);
  let score = mapOf()?.def.score ?? GAME_SCORE;
  let music = new GenerativeMusic(audio.context, audio.channelInput('music'), score);
  let gates = mapOf() ? new GateWatch(mapOf()!.def) : null;

  const hud = new Hud(uiRoot);

  // O vínculo entre os dois: o diretor decide as deixas; aqui elas viram legenda, gesto e som
  const bond = new BondDirector();
  const moguVoice = new MoguVoice(audio.context, audio.channelInput('sfx'));
  const subtitle = new Subtitle(uiRoot);
  const moguEyes = new THREE.Vector3();
  /** Segundos em que a Nagi não tira os olhos do Mogu (algo acabou de acontecer entre os dois). */
  let attention = 0;
  const playCue = (cue: BondCue): void => {
    if (!mogu) return;
    attention = 3.5;
    if (cue.kind === 'line') return subtitle.show(cue.text);
    if (cue.kind === 'nagi') {
      animator.playGesture(cue.act);
      if (cue.act === 'call') moguVoice.nagiWhistle();
      return;
    }
    if (cue.act) mogu.play(cue.act, cue.target);
    if (cue.come) mogu.come();
    // De longe a voz dele chega mais fraca
    const far = mogu.feet.distanceTo(player.feet);
    if (cue.sound) moguVoice.play(cue.sound, 1 / (1 + (far / 9) ** 2));
  };
  /** O inimigo mais perto da Nagi, para o Mogu apontar. */
  const nearestThreat = (): THREE.Vector3 | null => {
    let best: THREE.Vector3 | null = null;
    let bestDist = Infinity;
    for (const enemy of mapOf()?.enemies.enemies ?? []) {
      const d = enemy.position.distanceToSquared(player.feet);
      if (d < bestDist) [best, bestDist] = [enemy.position, d];
    }
    return best;
  };
  // Configurações do jogador: valem agora e a cada mudança no menu
  type ShadowLight = THREE.Light & { shadow: THREE.LightShadow };
  let fogBase: { near: number; far: number } | null = null;
  let fogDensity = 0;
  let shadowLights: { light: ShadowLight; size: number }[] = [];
  // A névoa e as luzes são do mapa: lidas de novo a cada mapa que entra
  const readWorld = (): void => {
    fogBase = scene.fog instanceof THREE.Fog ? { near: scene.fog.near, far: scene.fog.far } : null;
    fogDensity = scene.fog instanceof THREE.FogExp2 ? scene.fog.density : 0;
    shadowLights = [];
    scene.traverse((o) => {
      const light = o as ShadowLight;
      if (light.isLight && light.castShadow && light.shadow) shadowLights.push({ light, size: light.shadow.mapSize.x });
    });
  };
  readWorld();
  let lastQuality = settings.value.graphics.quality;
  const applySettings = (s: Readonly<Settings>): void => {
    // "Restaurar padrão" apaga o nível do automático: ele segue de onde o governador está
    if (s.graphics.autoLevel === null) return settings.update('graphics', { autoLevel: governor.level });
    if (s.graphics.quality !== lastQuality) {
      lastQuality = s.graphics.quality;
      if (lastQuality === 'auto') governor.reset(s.graphics.autoLevel);
    }
    const g = resolveGraphics(s.graphics, governor.scale);
    if (renderer.getPixelRatio() !== g.resolution) renderer.setPixelRatio(g.resolution);
    for (const { light, size } of shadowLights) {
      const shadow = light.shadow;
      light.castShadow = g.shadows !== 'off';
      const wanted = g.shadows === 'low' ? size / 2 : size;
      if (shadow.mapSize.x !== wanted) {
        shadow.mapSize.set(wanted, wanted);
        shadow.map?.dispose();
        shadow.map = null;
      }
    }
    if (fogBase && scene.fog instanceof THREE.Fog) {
      scene.fog.near = fogBase.near * g.viewDistance;
      scene.fog.far = fogBase.far * g.viewDistance;
    } else if (scene.fog instanceof THREE.FogExp2) {
      scene.fog.density = fogDensity / g.viewDistance;
    }
    // Na tela de início o campo de visão é o do plano da câmera
    if (camera.fov !== s.camera.fov && !title?.showing) {
      camera.fov = s.camera.fov;
      camera.updateProjectionMatrix();
    }
    if (level instanceof WorldLevel) {
      level.setGrass(g.grass);
      level.setTreeShadows(g.treeShadows);
      level.setWildlifeRange(g.wildlifeRange);
    }
    if (!s.graphics.showFps) hud.setFps(null);
    cam.invertY = s.camera.invertY;
    audio.setVolumes(s.audio.master, s.audio.music, s.audio.sfx);
    subtitle.setEnabled(s.audio.subtitles);
  };
  applySettings(settings.value);
  settings.subscribe(applySettings);

  // Estado do jogo: título → jogando ⇄ pausado. Só "jogando" lê o input do jogo.
  const game = new GameState(params.has('notitle') ? 'playing' : 'title');
  // O mapa é amostrado do terreno na primeira vez que o jogador abre; só o mundo aberto tem
  let mapData: MapData | null = null;
  const menuSounds = new MenuSounds(audio.context, audio.channelInput('sfx'));
  const menu = new GameMenu(
    uiRoot,
    {
      // Do acampamento: primeiro a abertura em pergaminho; depois a Nagi se levanta, a câmera
      // chega e só então o jogo começa
      play: () => {
        if (!title?.showing) return void game.set('playing');
        if (!game.set('story')) return;
        void intro.play().then(() => {
          if (title?.showing) title.begin(() => game.set('playing'));
          else game.set('playing');
        });
      },
      resume: () => game.set('playing'),
      toTitle: () => void toTitle(),
    },
    settings,
    {
      data: () => {
        if (!mapData && level instanceof WorldLevel) {
          const world = level;
          const { terrain } = world;
          mapData = buildMapData({
            size: terrain.size,
            heightAt: (x, z) => terrain.heightAt(x, z),
            waterAt: (x, z) => world.waterDepthAt(x, terrain.heightAt(x, z), z) > 0.05,
            trailAt: world.def.trailAt ?? trailAt,
            groveAt,
          });
        }
        return mapData;
      },
      player: () => ({ x: player.object.position.x, z: player.object.position.z, facing: player.visualFacing }),
    },
    menuSounds,
    new GenerativeMusic(audio.context, audio.channelInput('music'), MENU_SCORE),
  );
  // Abertura: o pergaminho que conta a história, com a música dela
  const intro = new ScrollCutscene(uiRoot, { panels: INTRO, text: text.story, reducedMotion, sounds: menuSounds });
  const storyMusic = new GenerativeMusic(audio.context, audio.channelInput('music'), STORY_SCORE);
  let openMap = false; // a tecla do mapa pausa já abrindo o mapa
  const enterMode = (): void => {
    // Na viagem ninguém joga nem vê menu: o véu cobre tudo, e o mouse continua preso
    if (game.mode === 'travel') {
      input.setEnabled(false);
      hud.setVisible(false);
      subtitle.setVisible(false);
      debug.setSuppressed(true);
      return;
    }
    // Na abertura o acampamento continua lá atrás (fogueira e vento), mas o menu sai e a música muda
    if (game.mode === 'story') {
      menu.hide();
      storyMusic.start();
      return;
    }
    storyMusic.stop();
    const playing = game.playing;
    // No acampamento quem aparece é o Mogu da tela de início, espiando do lago
    if (mogu) mogu.object.visible = !(game.mode === 'title' && title);
    input.setEnabled(playing);
    hud.setVisible(playing);
    subtitle.setVisible(playing);
    const onTitle = game.mode === 'title';
    // O vento de fundo sopra durante o jogo e, mais fraco, no acampamento da tela de início
    sounds.setWind(playing || (onTitle && !!title), onTitle ? 0.15 : (mapOf()?.def.wind ?? 0.5));
    sounds.setFire(onTitle && !!title);
    if (onTitle) title?.enter();
    // Música do jogo: entra ao jogar e dá lugar à do menu na pausa e no título
    if (playing) music.start();
    else music.stop();
    // O painel de debug ficaria por cima do rolo do menu
    debug.setSuppressed(!playing);
    if (playing) {
      menu.hide();
      input.lockPointer();
    } else {
      if (document.pointerLockElement) document.exitPointerLock();
      menu.show(game.mode === 'title' ? 'title' : 'paused', openMap ? 'map' : undefined);
      openMap = false;
    }
  };
  game.onChange((mode, previous) => {
    // Voltar ao título recomeça a fase: a Nagi volta ao ponto de partida
    if (mode === 'title' && previous === 'paused') {
      // No mundo aberto quem a leva de volta (ao acampamento) é a tela de início
      if (!title) player.teleport(level.spawn);
      soundTracker.reset();
      bond.reset();
      subtitle.clear();
    }
    // Saindo do acampamento, o Mogu está no lago, onde espiava: vem nadando até ela
    if (mode === 'playing' && (previous === 'title' || previous === 'story') && title && mogu && level instanceof WorldLevel) {
      const floor = level.terrain.heightAt(MOGU_SPOT.x, MOGU_SPOT.z);
      const depth = level.waterDepthAt(MOGU_SPOT.x, floor, MOGU_SPOT.z);
      const feet = player.feet;
      mogu.place(
        scratch.set(MOGU_SPOT.x, floor + Math.max(0.03, depth - moguConfig.floatLine), MOGU_SPOT.z),
        Math.atan2(feet.x - MOGU_SPOT.x, feet.z - MOGU_SPOT.z),
      );
    }
    enterMode();
  });
  // Com a abertura na frente, o menu só entra quando ela termina (no fim do boot)
  if (boot) {
    input.setEnabled(false);
    hud.setVisible(false);
    debug.setSuppressed(true);
  } else {
    enterMode();
  }
  const pause = (): void => void game.set('paused');
  // Esc com o mouse preso: o navegador solta o mouse e não entrega a tecla; a pausa vem daqui
  document.addEventListener('pointerlockchange', () => {
    if (!input.pointerLocked) pause();
  });
  // Esc sem o mouse preso (ex.: jogando no controle) chega como tecla comum
  window.addEventListener('keydown', (e) => {
    // defaultPrevented: o menu já usou este mesmo Esc para fechar; não é para pausar de novo
    if (e.code === 'Escape' && !e.defaultPrevented && game.playing) pause();
  });
  window.addEventListener('blur', pause);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pause();
  });

  // Debug GUI
  const gp = debug.gui.addFolder('Jogador');
  gp.add(playerConfig, 'walkSpeed', 0.5, 4);
  gp.add(playerConfig, 'jogSpeed', 2, 8);
  gp.add(playerConfig, 'runSpeed', 4, 20);
  gp.add(playerConfig, 'acceleration', 5, 120);
  gp.add(playerConfig, 'deceleration', 5, 120);
  gp.add(playerConfig, 'turnDeceleration', 5, 120);
  gp.add(playerConfig, 'airControl', 0, 1);
  gp.add(playerConfig, 'gravity', 5, 60);
  gp.add(playerConfig, 'fallGravityScale', 1, 3);
  gp.add(playerConfig, 'jumpHeight', 0.2, 4);
  gp.add(playerConfig, 'jumpCutScale', 0.1, 1);
  gp.add(playerConfig, 'coyoteTime', 0, 0.3);
  gp.add(playerConfig, 'landSlow', 0, 1);
  gp.add(playerConfig, 'turnTime', 0.02, 0.3);
  gp.add(playerConfig, 'maxTurnSpeed', 4, 40);
  gp.add(playerConfig, 'rollTime', 0.3, 1.2);
  gp.add(playerConfig, 'rollSpeed', 3, 14);
  gp.add(playerConfig, 'rollEndSpeed', 0, 8);
  gp.add(playerConfig, 'rollSteer', 0, 6);
  const gc = debug.gui.addFolder('Câmera');
  gc.add(cameraConfig, 'distance', 2, 12);
  gc.add(cameraConfig, 'height', 0.5, 3);
  gc.add(cameraConfig, 'sensitivity', 0.2, 3);
  // O campo de visão é configuração do jogador: o debug escreve na mesma
  const shared = {
    get fov(): number {
      return settings.value.camera.fov;
    },
    set fov(v: number) {
      settings.update('camera', { fov: v });
    },
  };
  gc.add(shared, 'fov', 40, 100, 1).listen();
  // Gasta tempo à toa em cada quadro, para ver a qualidade automática descer e voltar a subir.
  // Como numa placa fraca, o gasto cai com o número de pixels: `ms` é o de resolução cheia.
  const strain = { ms: 0 };
  debug.gui.add(strain, 'ms', 0, 80, 1).name('Carga artificial (ms)');
  debug.gui.add(physics, 'debugEnabled').name('Colisores (Rapier)');
  debug.gui.add({ respawn: () => player.teleport(level.spawn) }, 'respawn').name('Respawn');
  // Troca de cena: recarrega a página com ?scene=...
  const SCENES: Record<string, string> = {
    'Fase de movimento': 'test',
    'Mundo (terreno e água)': 'world',
    'Visualizador de modelos': 'viewer',
    'Cena de arte (toon, antiga)': 'art',
  };
  debug.gui
    .add({ scene: Object.values(SCENES).includes(sceneName) ? sceneName : 'test' }, 'scene', SCENES)
    .name('Cena')
    .onChange((v: string) => (location.search = v === 'world' ? '' : `?scene=${v}`));
  level.addDebug?.(debug.gui);

  // Troca de mapa com o jogo rodando: o mapa atual sai inteiro do mundo e o outro entra no lugar.
  // `gateId`: o portão por onde a Nagi chega; sem ele, ela nasce no ponto de partida do mapa.
  let swapping = false;
  const loadMap = async (id: string, gateId?: string): Promise<void> => {
    if (swapping || !(level instanceof WorldLevel)) return;
    swapping = true;
    try {
      title?.dispose();
      title = null;
      level.dispose();
      const def = getMap(id);
      const next = await WorldLevel.load(def, physics, scene, assets);
      level = next;
      scene.add(next.root);

      const gate = def.gates.find((g) => g.id === gateId);
      if (gate) {
        const arrival = gateArrival(gateSiteOf(def, gate));
        player.teleport(new THREE.Vector3(arrival.x, next.terrain.heightAt(arrival.x, arrival.z) + 0.05, arrival.z));
        player.face(arrival.facing);
        // A câmera chega atrás dela, olhando para dentro do mapa
        cam.yaw = arrival.facing + Math.PI;
        cam.pitch = 0.22;
      } else {
        player.teleport(next.spawn);
      }
      waterGuard.setLevel({ spawn: player.feet.clone(), waterDepthAt: (x, y, z) => next.waterDepthAt(x, y, z) });
      mogu?.setWorld({ waterDepth: (x, y, z) => next.waterDepthAt(x, y, z) });
      moguBeside();
      gates = new GateWatch(def);
      soundTracker.reset();
      bond.reset();
      subtitle.clear();
      mapData = null;

      const wanted = def.score ?? GAME_SCORE;
      if (wanted !== score) {
        music.stop();
        score = wanted;
        music = new GenerativeMusic(audio.context, audio.channelInput('music'), score);
      }
      title = await createTitle();
      readWorld();
      applySettings(settings.value);
      // O mapa novo ainda compila shaders e monta a sombra: esses quadros não contam
      governor.hold();
      next.addDebug(debug.gui);
    } finally {
      swapping = false;
    }
  };

  // Viagem por um portão: a tela escurece com o nome da província de chegada, o mapa troca e o
  // jogo volta com a Nagi do outro lado
  const veil = new Veil(uiRoot, reducedMotion);
  const travel = async (to: Gate['to']): Promise<void> => {
    const target = MAPS[to.map];
    if (!target || !game.set('travel')) return;
    const hadPointer = input.pointerLocked;
    try {
      await veil.cover({ kanji: target.kanji, name: target.name, note: text.travel[target.element] });
      // O nome fica na tela tempo de ser lido, mesmo que o mapa carregue num instante
      await Promise.all([loadMap(to.map, to.gate), wait(reducedMotion ? 600 : 1500)]);
      bond.arrive(target.element);
    } catch (err) {
      console.error(`A viagem para ${target.name} falhou`, err);
    } finally {
      game.set('playing');
      void veil.reveal();
      // Esc no meio da viagem soltou o mouse sem pausar: a pausa entra agora
      if (hadPointer && !input.pointerLocked) pause();
    }
  };
  // Voltar ao menu principal: a tela de início fica no mapa inicial, então de outro mapa viaja-se até lá
  const toTitle = async (): Promise<void> => {
    if (mapOf() && mapOf()!.def.id !== HOME_MAP) {
      await veil.cover();
      await loadMap(HOME_MAP);
      game.set('title');
      void veil.reveal();
    } else {
      game.set('title');
    }
  };
  if (mapOf()) {
    const names = Object.fromEntries(Object.values(MAPS).map((m) => [m.name, m.id]));
    debug.gui
      .add({ map: mapOf()!.def.id }, 'map', names)
      .name('Mapa')
      .onChange((id: string) => void loadMap(id));
  }

  addEventListener('resize', () => {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  });

  // Aba voltando do segundo plano: os primeiros quadros não dizem nada do desempenho
  document.addEventListener('visibilitychange', () => governor.hold());

  // Qualidade automática e contador de FPS: uma vez por quadro, com o tempo que ele levou
  let fpsTime = 0;
  let fpsFrames = 0;
  const watchFrame = (frameDt: number): void => {
    const g = settings.value.graphics;
    const auto = g.quality === 'auto';
    // No menu de pausa o mundo está parado: o quadro sai mais leve do que no jogo
    if (auto && game.mode !== 'paused' && !swapping && governor.sample(frameDt)) {
      // Trocar de nível mexe em sombras, grama e névoa; a resolução dinâmica, só no tamanho do quadro
      if (governor.level !== g.autoLevel) settings.update('graphics', { autoLevel: governor.level });
      else renderer.setPixelRatio(resolveGraphics(g, governor.scale).resolution);
    }
    if (!g.showFps) return;
    fpsTime += frameDt;
    fpsFrames++;
    if (fpsTime < 0.5) return;
    const fps = Math.round(fpsFrames / fpsTime);
    fpsTime = fpsFrames = 0;
    const mode = auto ? `${text.settings.qualityOptions.auto.toLowerCase()}: ${text.settings.qualityOptions[governor.level].toLowerCase()}` : text.settings.qualityOptions[g.quality].toLowerCase();
    hud.setFps(`${fps} fps · ${mode} · ${renderer.getPixelRatio().toFixed(2).replace('.', ',')}×`);
  };

  // Loop: lógica e física em passo fixo, render interpolado.
  // Pausado, o mundo congela (nem a física nem o relógio dos shaders andam) mas a cena segue
  // sendo desenhada atrás do menu. No título o mundo fica vivo, só que sem ninguém no controle.
  let time = 0;
  const loop = new Loop(
    PHYSICS_STEP,
    (dt) => {
      // Na troca de mapa não há chão: a física espera
      if (game.mode === 'paused' || swapping) return;
      if (input.consume('debug')) physics.debugEnabled = debug.toggle();
      player.fixedUpdate(dt, input, cam.yaw);
      // No acampamento o Mogu do jogo espera fora de cena
      const moguOn = mogu?.object.visible;
      if (moguOn) mogu!.fixedUpdate(dt, player.feet, player.facing);
      physics.step(dt);
      player.postPhysics();
      if (moguOn) mogu!.postPhysics();
      const rescued = waterGuard.fixedUpdate();
      level.sync();
      if (player.object.position.y < -30) player.teleport(level.spawn);
      // Atravessou um portão: viaja para o mapa do outro lado
      if (game.playing) {
        const gate = gates?.update(player.feet.x, player.feet.z);
        if (gate) void travel(gate.to);
      }
      // Sons da Nagi: o rastreador acompanha sempre, mas só se ouve durante o jogo
      const feet = player.feet;
      const heard = soundTracker.update(dt, player, level.waterDepthAt?.(feet.x, feet.y, feet.z) ?? 0);
      if (game.playing) for (const event of heard) sounds.play(event);
      // A Nagi e o Mogu um com o outro: só durante o jogo, com ele em cena
      if (game.playing && moguOn) {
        const cues = bond.update(dt, {
          nagi: { feet, speed: Math.hypot(player.velocity.x, player.velocity.z), state: player.state, grounded: player.grounded, waterDepth: level.waterDepthAt?.(feet.x, feet.y, feet.z) ?? 0 },
          mogu: mogu!,
          threat: nearestThreat(),
          rescued,
          interact: input.consume('interact'),
        });
        for (const cue of cues) playCue(cue);
      }
    },
    (alpha, frameDt) => {
      if (game.mode !== 'paused') {
        time += frameDt;
        player.render(alpha);
        animator.update(frameDt, player);
        nagi.scarf.update(frameDt, time);
        if (mogu?.object.visible) {
          mogu.render(alpha, frameDt, time, player.object.position);
          // Com ele por perto, a cabeça dela o procura; a legenda segue o relógio do jogo
          attention = Math.max(0, attention - frameDt);
          const close = mogu.object.position.distanceTo(player.object.position) < (attention > 0 ? 14 : 6);
          animator.lookAt(close ? moguEyes.copy(mogu.object.position).setY(mogu.object.position.y + MOGU_SKELETON.measures.eyes) : null, attention > 0);
        } else animator.lookAt(null);
        subtitle.update(frameDt);
        cam.update(player.object.position, frameDt, -0.55 * player.crouchBlend);
        if (title) {
          title.fire.update(time);
          // Por cima da câmera do jogo: o plano do título, ou o caminho dele até ela
          // Com o menu numa tela de dentro, ou na abertura, a câmera não sai a passear
          title.update(frameDt, time, (menu.visible && !menu.atRoot) || game.mode === 'story');
          menu.setTouring(title.touring);
        }
        level.update(frameDt, time, camera, player.feet);
        sounds.update(frameDt);
        music.update();
        storyMusic.update();
      }
      physics.updateDebug();
      renderer.render(scene, camera);
      if (strain.ms > 0) {
        const until = performance.now() + strain.ms * (renderer.getPixelRatio() / deviceResolution()) ** 2;
        while (performance.now() < until);
      }
      watchFrame(frameDt);
      debug.update();
      menu.update(frameDt);
      hud.setStatus(
        `${STATE_LABEL[player.state] ?? (player.grounded ? 'no chão' : 'no ar')}${player.crouching ? ' · agachada' : ''} · ${Math.hypot(player.velocity.x, player.velocity.z).toFixed(1)} m/s`,
      );
    },
    // Input e câmera antes da física: o que o jogador fez vale já neste frame
    (frameDt) => {
      input.poll(frameDt);
      if (game.playing) {
        if (input.consume('map')) openMap = true;
        if (openMap || input.consume('pause')) pause();
        const look = input.consumeLook();
        cam.addLook(look.x, look.y);
      } else if (game.mode === 'title' && !title) {
        // Fora do mundo aberto não há acampamento: a câmera dá uma volta lenta em torno da Nagi
        cam.addLook(frameDt * 0.06, 0);
      }
    },
  );
  loop.start();

  // Expostos para o console durante o desenvolvimento
  if (import.meta.env.DEV) Object.assign(window, { game: { scene, physics, player, cam, assets, audio, nagi, animator, mogu, bond, moguVoice, subtitle, playCue, state: game, settings, governor, strain, renderer, menu, sounds, music, title, loadMap, travel, toTitle } });

  // Tudo pronto e a cena já rodando: a abertura esmaece e o menu entra
  if (boot) {
    boot.finish();
    boot = null;
    enterMode();
  }
}

let boot: BootScreen | null = null;

main().catch((err) => {
  console.error(err);
  boot?.remove();
  document.body.insertAdjacentHTML('beforeend', `<pre style="color:#f88;padding:16px">${String(err)}</pre>`);
});

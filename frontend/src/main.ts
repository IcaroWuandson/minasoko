import * as THREE from 'three';
import { Loop } from './core/loop';
import { Input } from './core/input';
import { Physics } from './core/physics';
import { Assets } from './core/assets';
import { Audio } from './core/audio';
import { Debug } from './core/debug';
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
import { Hud } from './ui/hud';
import { PHYSICS_STEP, cameraConfig, playerConfig } from './data/config';

const STATE_LABEL: Record<string, string | undefined> = { hang: 'pendurada', climb: 'subindo', roll: 'rolando', attack: 'atacando' };

async function main(): Promise<void> {
  const canvas = document.querySelector<HTMLCanvasElement>('#game')!;
  const uiRoot = document.querySelector<HTMLElement>('#ui')!;

  // Renderização
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const params = new URLSearchParams(location.search);
  const sceneName = params.get('scene') ?? 'test';
  // Fora da fase de movimento, sem tone mapping: as cores das texturas saem exatas
  renderer.toneMapping = sceneName === 'test' ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x9ec9e8);
  scene.fog = new THREE.Fog(0x9ec9e8, 40, 90);
  const camera = new THREE.PerspectiveCamera(cameraConfig.fov, innerWidth / innerHeight, 0.1, 1500);
  scene.add(camera);

  // Sistemas
  const physics = await Physics.create();
  const input = new Input(canvas);
  const assets = new Assets(renderer);
  const audio = new Audio(camera);
  const debug = new Debug(renderer);
  scene.add(physics.debugLines);

  // Mundo e jogador
  const level: Level =
    sceneName === 'world'
      ? await WorldLevel.load(physics, scene, assets)
      : sceneName === 'art'
        ? new ArtTestLevel(physics, scene)
        : sceneName === 'viewer'
          ? new ModelViewerLevel(physics, assets, scene, params.get('model') ?? 'nagi')
          : new TestLevel(physics);
  scene.add(level.root);
  const nagi = await NagiModel.load(assets);
  const animator = new NagiAnimator(nagi);
  scene.add(nagi.scarf.mesh);
  const player = new PlayerController(physics, level.spawn, nagi.object);
  scene.add(player.object);
  const cam = new CameraRig(camera, physics, player.body);
  const waterGuard = new DeepWaterGuard(level, player);

  // HUD / pausa
  const hud = new Hud(uiRoot, () => canvas.requestPointerLock());
  document.addEventListener('pointerlockchange', () => hud.setPaused(!input.pointerLocked));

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
  gc.add(cameraConfig, 'fov', 40, 100).onChange((v: number) => {
    camera.fov = v;
    camera.updateProjectionMatrix();
  });
  // Resolução interna: 1 = um pixel por ponto da tela; menos que isso dá o ar de console antigo
  const video = { scale: Math.min(devicePixelRatio, 2) };
  debug.gui
    .add(video, 'scale', 0.25, 2, 0.05)
    .name('Resolução interna')
    .onChange((v: number) => renderer.setPixelRatio(v));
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
    .onChange((v: string) => (location.search = v === 'test' ? '' : `?scene=${v}`));
  level.addDebug?.(debug.gui);

  addEventListener('resize', () => {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  });

  // Loop: lógica e física em passo fixo, render interpolado
  let time = 0;
  const loop = new Loop(
    PHYSICS_STEP,
    (dt) => {
      if (input.consume('debug')) physics.debugEnabled = debug.toggle();
      player.fixedUpdate(dt, input, cam.yaw);
      physics.step(dt);
      player.postPhysics();
      waterGuard.fixedUpdate();
      level.sync();
      if (player.object.position.y < -30) player.teleport(level.spawn);
    },
    (alpha, frameDt) => {
      time += frameDt;
      player.render(alpha);
      animator.update(frameDt, player);
      nagi.scarf.update(frameDt, time);
      cam.update(player.object.position, frameDt, -0.55 * player.crouchBlend);
      level.update(frameDt, time, camera);
      physics.updateDebug();
      renderer.render(scene, camera);
      debug.update();
      hud.setStatus(
        `${STATE_LABEL[player.state] ?? (player.grounded ? 'no chão' : 'no ar')}${player.crouching ? ' · agachada' : ''} · ${Math.hypot(player.velocity.x, player.velocity.z).toFixed(1)} m/s`,
      );
    },
    // Input e câmera antes da física: o que o jogador fez vale já neste frame
    (frameDt) => {
      input.poll(frameDt);
      const look = input.consumeLook();
      cam.addLook(look.x, look.y);
    },
  );
  loop.start();

  // Expostos para o console durante o desenvolvimento
  if (import.meta.env.DEV) Object.assign(window, { game: { scene, physics, player, cam, assets, audio, nagi, animator } });
}

main().catch((err) => {
  console.error(err);
  document.body.insertAdjacentHTML('beforeend', `<pre style="color:#f88;padding:16px">${String(err)}</pre>`);
});

import * as THREE from 'three';
import { HIPS_HEIGHT, NAGI_BONES, SOLE_POINTS, buildSkeletonRig, type NagiBone } from './nagi-model';

/**
 * Clipes da Nagi feitos de poses-chave em código. Cada pose dá rotações em graus (x, y, z) por osso;
 * osso ausente = pose de descanso. Todo clipe tem trilha para todos os ossos, para que a mistura
 * entre clipes nunca "puxe" um osso para o descanso no meio de uma transição.
 * Convenções de rotação: ver nagi-model.ts.
 *
 * As poses-chave são poucas; o movimento entre elas é uma curva suave (spline de Hermite por canal)
 * amostrada em muitos quadros. Sem isso cada osso giraria a velocidade constante e mudaria de rumo
 * de repente em cada chave, que é o que dá cara de robô.
 */
type Rot = [number, number, number];
/** hipsX/Y/Z: deslocamento dos quadris (m). Nos ciclos apoiados no chão, hipsY é um extra sobre o apoio. */
export type Pose = Partial<Record<NagiBone, Rot>> & { hipsX?: number; hipsY?: number; hipsZ?: number };

export type NagiClipName =
  | 'idle'
  | 'walk'
  | 'jog'
  | 'run'
  | 'crouchIdle'
  | 'crouchWalk'
  | 'jumpStart'
  | 'jump'
  | 'fall'
  | 'land'
  | 'landRun'
  | 'roll'
  | 'flip'
  | 'attack1'
  | 'attack2'
  | 'attack3'
  | 'hang'
  | 'shimmy'
  | 'climb'
  | 'sit'
  | 'standUp'
  | SeatedGesture
  | StandGesture;

/** Gestos da Nagi sentada (tela de início). Todos começam e terminam na pose de sentar. */
export const SEATED_GESTURES = ['sitInspect', 'sitSharpen', 'sitWarm', 'sitLook'] as const;
export type SeatedGesture = (typeof SEATED_GESTURES)[number];

/** Gestos da Nagi em pé, para o Mogu: a reverência e o chamado. Começam e terminam na pose parada. */
export const STAND_GESTURES = ['bow', 'call'] as const;
export type StandGesture = (typeof STAND_GESTURES)[number];

/**
 * O que acontece dentro de cada gesto, em segundos do clipe: quando a lâmina e a pedra de amolar
 * estão na mão e em que instantes soa o quê.
 */
export const SEATED_CUES: Record<SeatedGesture, { blade?: [number, number]; whetstone?: [number, number]; sounds?: [number, 'ring' | 'scrape'][] }> = {
  sitInspect: { blade: [0.75, 5.35], sounds: [[1.25, 'ring']] },
  sitSharpen: {
    blade: [0.75, 7.6],
    whetstone: [1.15, 7.2],
    sounds: [
      [2.1, 'scrape'],
      [3.0, 'scrape'],
      [3.9, 'scrape'],
      [4.8, 'scrape'],
      [5.7, 'scrape'],
    ],
  },
  sitWarm: {},
  sitLook: {},
};

const DEG = Math.PI / 180;
/** Amostras por segundo de clipe (no mínimo SAMPLES_PER_KEY por intervalo entre chaves). */
const SAMPLE_RATE = 30;
const SAMPLES_PER_KEY = 6;
/** Máximo (m) que os quadris vão para a frente e para trás para o pé de apoio não deslizar. */
const MAX_SURGE = 0.05;

/** Espelha uma pose (esquerda ↔ direita). */
function mirror(p: Pose): Pose {
  const out: Pose = { hipsX: p.hipsX === undefined ? undefined : -p.hipsX, hipsY: p.hipsY, hipsZ: p.hipsZ };
  for (const bone of NAGI_BONES) {
    const r = p[bone];
    if (!r) continue;
    const other = (bone.endsWith('_L') ? bone.replace('_L', '_R') : bone.endsWith('_R') ? bone.replace('_R', '_L') : bone) as NagiBone;
    out[other] = [r[0], -r[1], -r[2]];
  }
  return out;
}

function with_(base: Pose, over: Pose): Pose {
  return { ...base, ...over };
}

interface ClipOptions {
  /** O clipe fecha em si mesmo (a última chave repete a primeira): a curva é contínua na emenda. */
  loop?: boolean;
  /** Apoia o pé mais baixo no chão em cada quadro (o sobe-e-desce do corpo sai sozinho). */
  ground?: boolean;
}

/**
 * Curva suave por uma lista de valores-chave. Nas chaves que são pico ou vale a tangente é zero,
 * então o movimento desacelera, vira e acelera de novo, sem passar do valor da chave.
 */
function makeCurve(times: number[], values: number[], loop: boolean): (t: number) => number {
  const n = times.length;
  const duration = times[n - 1];
  const tangents = values.map((v, i) => {
    let prevV: number, prevT: number, nextV: number, nextT: number;
    if (i > 0) [prevV, prevT] = [values[i - 1], times[i - 1]];
    else if (loop) [prevV, prevT] = [values[n - 2], times[n - 2] - duration];
    else return 0;
    if (i < n - 1) [nextV, nextT] = [values[i + 1], times[i + 1]];
    else if (loop) [nextV, nextT] = [values[1], times[1] + duration];
    else return 0;
    if ((v - prevV) * (nextV - v) <= 0) return 0;
    return (nextV - prevV) / (nextT - prevT);
  });
  return (t) => {
    let i = 0;
    while (i < n - 2 && t > times[i + 1]) i++;
    const h = times[i + 1] - times[i];
    const u = THREE.MathUtils.clamp((t - times[i]) / h, 0, 1);
    const u2 = u * u;
    const u3 = u2 * u;
    return (
      (2 * u3 - 3 * u2 + 1) * values[i] +
      (u3 - 2 * u2 + u) * h * tangents[i] +
      (-2 * u3 + 3 * u2) * values[i + 1] +
      (u3 - u2) * h * tangents[i + 1]
    );
  };
}

// Esqueleto só das pernas, para calcular onde os pés ficam em cada quadro
const LEG_BONES = ['hips', 'thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R'] as const;
let legRig: { root: THREE.Group; bones: Record<(typeof LEG_BONES)[number], THREE.Object3D> } | null = null;

/** Pontos das solas (calcanhar e ponta de cada pé) com os quadris na altura de descanso. */
function solesAt(rot: (bone: NagiBone) => Rot, hipsX: number, hipsZ: number): THREE.Vector3[] {
  if (!legRig) {
    const root = buildSkeletonRig();
    const bones = {} as Record<(typeof LEG_BONES)[number], THREE.Object3D>;
    for (const name of LEG_BONES) bones[name] = root.getObjectByName(name)!;
    legRig = { root, bones };
  }
  for (const name of LEG_BONES) {
    const r = rot(name);
    legRig.bones[name].rotation.set(r[0] * DEG, r[1] * DEG, r[2] * DEG);
  }
  legRig.bones.hips.position.set(hipsX, HIPS_HEIGHT, hipsZ);
  legRig.root.updateMatrixWorld(true);
  const points: THREE.Vector3[] = [];
  for (const foot of ['foot_L', 'foot_R'] as const) {
    for (const p of SOLE_POINTS) points.push(new THREE.Vector3().fromArray(p).applyMatrix4(legRig.bones[foot].matrixWorld));
  }
  return points;
}

/** Suaviza uma lista de amostras (média 1-2-1), dando a volta nos ciclos. A última amostra repete a primeira. */
function smooth(values: number[], loop: boolean, passes: number): number[] {
  const count = values.length - 1;
  for (let pass = 0; pass < passes; pass++) {
    values = values.map((v, i) => {
      const prev = values[i > 0 ? i - 1 : loop ? count - 1 : 0];
      const next = values[i < count ? i + 1 : loop ? 1 : count];
      return (prev + 2 * v + next) / 4;
    });
  }
  return values;
}

const strides = new WeakMap<THREE.AnimationClip, number>();
/** Metros que o corpo anda por ciclo de um clipe de passada (dois passos), sem o pé deslizar. */
export function strideOf(clip: THREE.AnimationClip): number {
  return strides.get(clip) ?? 1;
}

function makeClip(name: NagiClipName, keys: [number, Pose][], opts: ClipOptions = {}): THREE.AnimationClip {
  const loop = opts.loop ?? false;
  const keyTimes = keys.map((k) => k[0]);
  const duration = keyTimes[keyTimes.length - 1];
  const curve = (pick: (p: Pose) => number) => makeCurve(keyTimes, keys.map(([, p]) => pick(p)), loop);
  const boneCurves = new Map<NagiBone, ((t: number) => number)[]>();
  for (const bone of NAGI_BONES) boneCurves.set(bone, [0, 1, 2].map((axis) => curve((p) => p[bone]?.[axis] ?? 0)));
  const hipsX = curve((p) => p.hipsX ?? 0);
  const hipsY = curve((p) => p.hipsY ?? 0);
  const hipsZ = curve((p) => p.hipsZ ?? 0);

  const count = Math.max(Math.ceil(duration * SAMPLE_RATE), (keys.length - 1) * SAMPLES_PER_KEY);
  const times: number[] = [];
  for (let i = 0; i <= count; i++) times.push((i / count) * duration);
  const rotAt = (bone: NagiBone, t: number): Rot => {
    const c = boneCurves.get(bone)!;
    return [c[0](t), c[1](t), c[2](t)];
  };

  const tracks: THREE.KeyframeTrack[] = [];
  const q = new THREE.Quaternion();
  const e = new THREE.Euler();
  for (const bone of NAGI_BONES) {
    const values: number[] = [];
    for (const t of times) {
      const r = rotAt(bone, t);
      q.setFromEuler(e.set(r[0] * DEG, r[1] * DEG, r[2] * DEG));
      values.push(q.x, q.y, q.z, q.w);
    }
    tracks.push(new THREE.QuaternionKeyframeTrack(`${bone}.quaternion`, times, values));
  }

  // Quadris: os da pose, ou (passadas) os que mantêm o pé de apoio no chão e sem deslizar
  let heights = times.map((t) => hipsY(t));
  let forward = times.map((t) => hipsZ(t));
  let stride = 0;
  if (opts.ground) {
    const soles = times.map((t) => solesAt((bone) => rotAt(bone, t), hipsX(t), hipsZ(t)));
    // Altura: o ponto mais baixo das solas encosta no chão. A troca de apoio (calcanhar, ponta,
    // outro pé) faz quinas, que a média arredonda. hipsY da pose entra por cima (fase de voo).
    const support = smooth(soles.map((pts) => -Math.min(...pts.map((p) => p.y))), loop, 2);
    heights = heights.map((lift, i) => support[i] + lift);

    // Avanço: enquanto um ponto está apoiado, ele vai para trás (em relação ao corpo) na mesma
    // velocidade em que o corpo vai para a frente. A soma desse recuo dá a passada; e o que
    // sobra de irregular vira um vai-e-vem dos quadris, para o pé ficar parado no chão.
    const back: (number | null)[] = [];
    let travel = 0;
    let planted = 0;
    for (let i = 0; i < count; i++) {
      const y = soles[i].map((p) => p.y + heights[i]);
      let low = 0;
      for (let k = 1; k < y.length; k++) if (y[k] < y[low]) low = k;
      if (y[low] < 0.015) {
        const d = Math.max(0, soles[i][low].z - soles[i + 1][low].z);
        back.push(d);
        travel += d;
        planted++;
      } else back.push(null);
    }
    stride = planted > 0 ? travel / (planted / count) / duration : 1;
    const perSample = (stride * duration) / count;
    let done = 0;
    let offsets = [0];
    for (let i = 0; i < count; i++) {
      done += back[i] ?? perSample;
      offsets.push(done - perSample * (i + 1));
    }
    offsets[count] = offsets[0];
    offsets = smooth(offsets, loop, 2);
    const mean = offsets.slice(0, count).reduce((a, b) => a + b, 0) / count;
    offsets = offsets.map((o) => o - mean);
    // Só até MAX_SURGE: mais que isso o corpo iria aos trancos, o que é pior que o pé deslizar um pouco
    const scale = Math.min(1, MAX_SURGE / Math.max(...offsets.map(Math.abs), 1e-6));
    forward = forward.map((z, i) => z + offsets[i] * scale);
  }
  const hips: number[] = [];
  times.forEach((t, i) => hips.push(hipsX(t), HIPS_HEIGHT + heights[i], forward[i]));
  tracks.push(new THREE.VectorKeyframeTrack('hips.position', times, hips));
  const clip = new THREE.AnimationClip(name, duration, tracks);
  if (opts.ground) strides.set(clip, stride);
  return clip;
}

/**
 * Ciclo que fecha na primeira pose. `phases` diz em que fração do ciclo fica cada pose
 * (sem isso, ficam igualmente espaçadas).
 */
function cycle(
  name: NagiClipName,
  duration: number,
  poses: Pose[],
  opts: { phases?: number[]; ground?: boolean } = {},
): THREE.AnimationClip {
  const keys: [number, Pose][] = poses.map((p, i) => [(opts.phases?.[i] ?? i / poses.length) * duration, p]);
  keys.push([duration, poses[0]]);
  return makeClip(name, keys, { loop: true, ground: opts.ground });
}

/** Meio ciclo de passada (perna esquerda apoiando) mais o seu espelho. `phases`: frações do meio ciclo. */
function gait(name: NagiClipName, half: Pose[], phases: number[], ground = true): THREE.AnimationClip {
  const poses = [...half, ...half.map(mirror)];
  const all = [...phases.map((p) => p / 2), ...phases.map((p) => 0.5 + p / 2)];
  return cycle(name, 1, poses, { phases: all, ground });
}

// ---------- poses ----------

const idleA: Pose = {
  hipsY: -0.01,
  thigh_L: [-3, 0, 4],
  thigh_R: [-3, 0, -4],
  shin_L: [6, 0, 0],
  shin_R: [6, 0, 0],
  foot_L: [-3, 0, 0],
  foot_R: [-3, 0, 0],
  upperArm_L: [4, 0, 8],
  upperArm_R: [4, 0, -8],
  forearm_L: [-12, 0, 0],
  forearm_R: [-12, 0, 0],
};
// Parada: respira e passa o peso de uma perna para a outra (as coxas compensam para os pés não saírem do lugar)
const idleInhale = with_(idleA, {
  hipsX: 0.012,
  hipsY: -0.004,
  hips: [0, 0, 1.5],
  spine: [-0.5, 0, -1.5],
  chest: [-2, 0, 0],
  head: [1, 0, 0],
  thigh_L: [-3, 0, 1.6],
  thigh_R: [-3, 0, -6.4],
  upperArm_L: [3, 0, 10],
  upperArm_R: [5, 0, -10],
  forearm_L: [-14, 0, 0],
});
const idleExhale = with_(idleA, {
  hipsY: -0.016,
  chest: [2, 0, 0],
  head: [-1.5, 0, 0],
  upperArm_L: [4, 0, 7],
  upperArm_R: [4, 0, -7],
});

// Passadas: meio ciclo com a perna ESQUERDA apoiando (contato, descida, passagem, impulso);
// a outra metade é o espelho. Os quadris giram com a passada (y), caem do lado da perna no ar (z)
// e levam o peso para a perna de apoio (hipsX); tronco e cabeça giram ao contrário.

// Andar (2 m/s): passo curto, braços soltos
const walkHalf: Pose[] = [
  {
    // contato: calcanhar esquerdo toca, direito sai pela ponta
    hips: [0, -5, 0],
    spine: [3, 3, 0],
    chest: [0, 7, 0],
    head: [-2, -5, 0],
    thigh_L: [-24, 0, 2],
    shin_L: [4, 0, 0],
    foot_L: [0, 0, 0],
    thigh_R: [20, 0, -2],
    shin_R: [12, 0, 0],
    foot_R: [14, 0, 0],
    upperArm_L: [14, 0, 6],
    forearm_L: [-8, 0, 0],
    upperArm_R: [-16, 0, -6],
    forearm_R: [-18, 0, 0],
  },
  {
    // descida: o peso cai na esquerda, joelho cede
    hipsX: 0.012,
    hips: [0, -3, 2],
    spine: [4, 2, -2],
    chest: [0, 4, 0],
    head: [-2, -3, 0],
    thigh_L: [-16, 0, 0],
    shin_L: [14, 0, 0],
    foot_L: [2, 0, 0],
    thigh_R: [12, 0, -2],
    shin_R: [48, 0, 0],
    foot_R: [10, 0, 0],
    upperArm_L: [8, 0, 6],
    forearm_L: [-10, 0, 0],
    upperArm_R: [-9, 0, -6],
    forearm_R: [-16, 0, 0],
  },
  {
    // passagem: esquerda reta embaixo do corpo, direita passa dobrada
    hipsX: 0.02,
    hips: [0, 0, 3],
    spine: [3, 0, -3],
    head: [-2, 0, 0],
    thigh_L: [-2, 0, -1],
    shin_L: [5, 0, 0],
    foot_L: [-3, 0, 0],
    thigh_R: [-16, 0, -2],
    shin_R: [55, 0, 0],
    foot_R: [0, 0, 0],
    upperArm_L: [0, 0, 6],
    forearm_L: [-14, 0, 0],
    upperArm_R: [0, 0, -6],
    forearm_R: [-14, 0, 0],
  },
  {
    // impulso: esquerda empurra pela ponta, direita estende para a frente
    hipsX: 0.01,
    hips: [0, 3, 1],
    spine: [3, -2, -1],
    chest: [0, -4, 0],
    head: [-2, 3, 0],
    thigh_L: [12, 0, 1],
    shin_L: [6, 0, 0],
    foot_L: [6, 0, 0],
    thigh_R: [-28, 0, -2],
    shin_R: [30, 0, 0],
    foot_R: [-6, 0, 0],
    upperArm_L: [-9, 0, 6],
    forearm_L: [-16, 0, 0],
    upperArm_R: [8, 0, -6],
    forearm_R: [-10, 0, 0],
  },
];

// Trote (4,5 m/s): já tem fase de voo (hipsY é o quanto o corpo sai do chão)
const jogHalf: Pose[] = [
  {
    // contato: esquerda pousa pouco à frente do corpo, joelho já dobrado
    hips: [4, -6, 0],
    spine: [8, 3, 0],
    chest: [0, 10, 0],
    head: [-8, -7, 0],
    thigh_L: [-28, 0, 2],
    shin_L: [22, 0, 0],
    foot_L: [-2, 0, 0],
    thigh_R: [14, 0, -2],
    shin_R: [80, 0, 0],
    foot_R: [15, 0, 0],
    upperArm_L: [30, 0, 8],
    forearm_L: [-70, 0, 0],
    upperArm_R: [-32, 0, -8],
    forearm_R: [-80, 0, 0],
  },
  {
    // descida: corpo passa por cima do pé, perna amortece
    hipsX: 0.01,
    hips: [4, -3, 2],
    spine: [9, 1, -2],
    chest: [0, 5, 0],
    head: [-8, -3, 0],
    thigh_L: [-6, 0, 0],
    shin_L: [34, 0, 0],
    foot_L: [-32, 0, 0],
    thigh_R: [-10, 0, -2],
    shin_R: [95, 0, 0],
    foot_R: [10, 0, 0],
    upperArm_L: [12, 0, 8],
    forearm_L: [-74, 0, 0],
    upperArm_R: [-12, 0, -8],
    forearm_R: [-78, 0, 0],
  },
  {
    // impulso: esquerda estende para trás, joelho direito sobe
    hips: [4, 2, 1],
    spine: [8, -1, -1],
    chest: [0, -5, 0],
    head: [-8, 4, 0],
    thigh_L: [24, 0, 2],
    shin_L: [10, 0, 0],
    foot_L: [28, 0, 0],
    thigh_R: [-44, 0, -2],
    shin_R: [70, 0, 0],
    foot_R: [0, 0, 0],
    upperArm_L: [-22, 0, 8],
    forearm_L: [-80, 0, 0],
    upperArm_R: [22, 0, -8],
    forearm_R: [-72, 0, 0],
  },
  {
    // voo: os dois pés no ar
    hipsY: 0.05,
    hips: [4, 5, 0],
    spine: [8, -2, 0],
    chest: [0, -8, 0],
    head: [-8, 6, 0],
    thigh_L: [24, 0, 2],
    shin_L: [55, 0, 0],
    foot_L: [20, 0, 0],
    thigh_R: [-36, 0, -2],
    shin_R: [40, 0, 0],
    foot_R: [-4, 0, 0],
    upperArm_L: [-30, 0, 8],
    forearm_L: [-80, 0, 0],
    upperArm_R: [28, 0, -8],
    forearm_R: [-70, 0, 0],
  },
];

// Corrida (8 m/s): tronco inclinado, passada longa, voo maior
const runHalf: Pose[] = [
  {
    hips: [8, -8, 0],
    spine: [12, 4, 0],
    chest: [2, 14, 0],
    head: [-16, -10, 0],
    thigh_L: [-38, 0, 2],
    shin_L: [30, 0, 0],
    foot_L: [0, 0, 0],
    thigh_R: [20, 0, -2],
    shin_R: [105, 0, 0],
    foot_R: [20, 0, 0],
    upperArm_L: [45, 0, 10],
    forearm_L: [-75, 0, 0],
    upperArm_R: [-50, 0, -10],
    forearm_R: [-95, 0, 0],
  },
  {
    hipsX: 0.01,
    hips: [8, -4, 3],
    spine: [13, 2, -3],
    chest: [2, 6, 0],
    head: [-16, -4, 0],
    thigh_L: [-8, 0, -1],
    shin_L: [34, 0, 0],
    foot_L: [-34, 0, 0],
    thigh_R: [-12, 0, -2],
    shin_R: [115, 0, 0],
    foot_R: [10, 0, 0],
    upperArm_L: [15, 0, 10],
    forearm_L: [-80, 0, 0],
    upperArm_R: [-15, 0, -10],
    forearm_R: [-90, 0, 0],
  },
  {
    hips: [8, 3, 1],
    spine: [12, -2, -1],
    chest: [2, -7, 0],
    head: [-16, 5, 0],
    thigh_L: [24, 0, 2],
    shin_L: [12, 0, 0],
    foot_L: [24, 0, 0],
    thigh_R: [-62, 0, -2],
    shin_R: [85, 0, 0],
    foot_R: [0, 0, 0],
    upperArm_L: [-35, 0, 10],
    forearm_L: [-92, 0, 0],
    upperArm_R: [32, 0, -10],
    forearm_R: [-78, 0, 0],
  },
  {
    hipsY: 0.07,
    hips: [8, 7, 0],
    spine: [12, -3, 0],
    chest: [2, -12, 0],
    head: [-16, 8, 0],
    thigh_L: [32, 0, 2],
    shin_L: [70, 0, 0],
    foot_L: [25, 0, 0],
    thigh_R: [-52, 0, -2],
    shin_R: [45, 0, 0],
    foot_R: [-5, 0, 0],
    upperArm_L: [-46, 0, 10],
    forearm_L: [-95, 0, 0],
    upperArm_R: [42, 0, -10],
    forearm_R: [-76, 0, 0],
  },
];

const crouchA: Pose = {
  hipsY: -0.38,
  hipsZ: -0.1,
  spine: [28, 0, 0],
  chest: [6, 0, 0],
  neck: [-14, 0, 0],
  head: [-18, 0, 0],
  thigh_L: [-78, 0, 10],
  thigh_R: [-78, 0, -10],
  shin_L: [112, 0, 0],
  shin_R: [112, 0, 0],
  foot_L: [-34, 0, 0],
  foot_R: [-34, 0, 0],
  upperArm_L: [-25, 0, 12],
  upperArm_R: [-20, 0, -12],
  forearm_L: [-50, 0, 0],
  forearm_R: [-45, 0, 0],
};
const crouchB = with_(crouchA, { hipsY: -0.385, spine: [30, 0, 0], head: [-19, 0, 0] });

// Nos ciclos apoiados no chão a altura sai do apoio do pé: hipsY volta a zero
const crouchStep = with_(crouchA, {
  hipsY: 0,
  hips: [0, -5, 0],
  chest: [6, 6, 0],
  thigh_L: [-88, 0, 10],
  shin_L: [112, 0, 0],
  foot_L: [-24, 0, 0],
  thigh_R: [-62, 0, -10],
  shin_R: [115, 0, 0],
  foot_R: [-50, 0, 0],
  upperArm_L: [-15, 0, 12],
  upperArm_R: [-30, 0, -12],
});
const crouchPass = with_(crouchA, {
  hipsY: 0,
  hipsX: 0.015,
  hips: [0, 0, 2],
  thigh_L: [-75, 0, 10],
  shin_L: [112, 0, 0],
  thigh_R: [-85, 0, -10],
  shin_R: [125, 0, 0],
  foot_R: [-40, 0, 0],
});

const jumpA: Pose = {
  spine: [-4, 0, 0],
  head: [-6, 0, 0],
  thigh_L: [-55, 0, 4],
  shin_L: [80, 0, 0],
  foot_L: [20, 0, 0],
  thigh_R: [10, 0, -4],
  shin_R: [25, 0, 0],
  foot_R: [15, 0, 0],
  upperArm_L: [-20, 0, 35],
  upperArm_R: [-20, 0, -35],
  forearm_L: [-30, 0, 0],
  forearm_R: [-30, 0, 0],
};
const jumpB = with_(jumpA, { upperArm_L: [-25, 0, 40], upperArm_R: [-25, 0, -40], thigh_L: [-58, 0, 4] });

// Impulso: pernas esticadas empurrando o chão, braços subindo. Emenda na pose de subida.
const jumpPush: Pose = {
  spine: [-6, 0, 0],
  chest: [-4, 0, 0],
  head: [-4, 0, 0],
  thigh_L: [6, 0, 3],
  shin_L: [8, 0, 0],
  foot_L: [36, 0, 0],
  thigh_R: [14, 0, -3],
  shin_R: [14, 0, 0],
  foot_R: [40, 0, 0],
  upperArm_L: [-42, 0, 20],
  upperArm_R: [-34, 0, -20],
  forearm_L: [-65, 0, 0],
  forearm_R: [-60, 0, 0],
};

const fallA: Pose = {
  spine: [6, 0, 0],
  head: [-8, 0, 0],
  thigh_L: [-25, 0, 6],
  shin_L: [35, 0, 0],
  thigh_R: [-5, 0, -6],
  shin_R: [45, 0, 0],
  foot_L: [10, 0, 0],
  foot_R: [10, 0, 0],
  upperArm_L: [-10, 0, 55],
  upperArm_R: [-10, 0, -55],
  forearm_L: [-25, 0, 0],
  forearm_R: [-25, 0, 0],
};
const fallB = with_(fallA, {
  thigh_L: [-10, 0, 6],
  thigh_R: [-22, 0, -6],
  upperArm_L: [-14, 0, 62],
  upperArm_R: [-6, 0, -50],
});

const fallC = with_(fallA, {
  spine: [8, 0, 0],
  thigh_L: [-20, 0, 8],
  thigh_R: [-12, 0, -8],
  upperArm_L: [-6, 0, 58],
  upperArm_R: [-14, 0, -60],
  forearm_L: [-32, 0, 0],
});

const landDeep: Pose = {
  hipsY: -0.24,
  spine: [22, 0, 0],
  head: [-14, 0, 0],
  thigh_L: [-55, 0, 6],
  shin_L: [95, 0, 0],
  foot_L: [-35, 0, 0],
  thigh_R: [-50, 0, -6],
  shin_R: [90, 0, 0],
  foot_R: [-35, 0, 0],
  upperArm_L: [-15, 0, 25],
  upperArm_R: [-15, 0, -25],
  forearm_L: [-40, 0, 0],
  forearm_R: [-40, 0, 0],
};

// Volta do pouso: já quase em pé, braços ainda abertos
const landRise = with_(idleA, {
  hipsY: -0.07,
  spine: [8, 0, 0],
  head: [-5, 0, 0],
  thigh_L: [-20, 0, 5],
  shin_L: [36, 0, 0],
  foot_L: [-16, 0, 0],
  thigh_R: [-18, 0, -5],
  shin_R: [34, 0, 0],
  foot_R: [-16, 0, 0],
  upperArm_L: [-4, 0, 16],
  upperArm_R: [-4, 0, -16],
  forearm_L: [-25, 0, 0],
  forearm_R: [-25, 0, 0],
});
// Pouso em movimento: amortece com uma perna à frente e segue
const landRunDip: Pose = {
  hipsY: -0.14,
  hips: [6, 0, 0],
  spine: [16, 0, 0],
  head: [-14, 0, 0],
  thigh_L: [-48, 0, 4],
  shin_L: [70, 0, 0],
  foot_L: [-22, 0, 0],
  thigh_R: [-8, 0, -4],
  shin_R: [62, 0, 0],
  foot_R: [-10, 0, 0],
  upperArm_L: [20, 0, 18],
  upperArm_R: [-25, 0, -18],
  forearm_L: [-50, 0, 0],
  forearm_R: [-60, 0, 0],
};

// Rolamento para a frente: os quadris dão a volta inteira (x de 0 a 360) enquanto o corpo se fecha
// numa bola. hipsY mantém a bola rolando no chão; a física leva a cápsula para a frente.
const TUCK: Pose = {
  spine: [38, 0, 0],
  chest: [28, 0, 0],
  neck: [22, 0, 0],
  head: [28, 0, 0],
  thigh_L: [-125, 0, 8],
  thigh_R: [-118, 0, -8],
  shin_L: [132, 0, 0],
  shin_R: [128, 0, 0],
  foot_L: [10, 0, 0],
  foot_R: [10, 0, 0],
  upperArm_L: [-60, 0, 16],
  upperArm_R: [-55, 0, -16],
  forearm_L: [-105, 0, 0],
  forearm_R: [-100, 0, 0],
};
const rollDive: Pose = {
  // mergulho: joelhos dobram, mãos vão ao chão
  hipsY: -0.2,
  hipsZ: 0.08,
  hips: [50, 0, 0],
  spine: [26, 0, 0],
  chest: [16, 0, 0],
  neck: [14, 0, 0],
  head: [18, 0, 0],
  thigh_L: [-112, 0, 6],
  thigh_R: [-84, 0, -6],
  shin_L: [108, 0, 0],
  shin_R: [92, 0, 0],
  foot_L: [-18, 0, 0],
  foot_R: [14, 0, 0],
  upperArm_L: [-78, 0, 8],
  upperArm_R: [-70, 0, -8],
  forearm_L: [-40, 0, 0],
  forearm_R: [-45, 0, 0],
};
const rollOver = with_(TUCK, {
  // ombros no chão, mãos ainda apoiando
  hipsY: -0.44,
  hipsZ: 0.1,
  hips: [125, 0, 0],
  upperArm_L: [-100, 0, 12],
  upperArm_R: [-92, 0, -12],
  forearm_L: [-70, 0, 0],
  forearm_R: [-70, 0, 0],
});
const rollBack = with_(TUCK, { hipsY: -0.66, hips: [205, 0, 0] }); // de costas no chão
const rollUp = with_(TUCK, {
  // sentada, os pés chegam ao chão e os braços soltam
  hipsY: -0.64,
  hipsZ: -0.06,
  hips: [290, 0, 0],
  head: [16, 0, 0],
  upperArm_L: [-40, 0, 14],
  upperArm_R: [-36, 0, -14],
  forearm_L: [-70, 0, 0],
  forearm_R: [-70, 0, 0],
});
const rollSquat: Pose = {
  // de cócoras, já de frente: o peso passa para os pés
  hipsY: -0.42,
  hipsZ: -0.08,
  hips: [360, 0, 0],
  spine: [30, 0, 0],
  chest: [8, 0, 0],
  neck: [-10, 0, 0],
  head: [-12, 0, 0],
  thigh_L: [-84, 0, 8],
  thigh_R: [-70, 0, -8],
  shin_L: [112, 0, 0],
  shin_R: [108, 0, 0],
  foot_L: [-30, 0, 0],
  foot_R: [-36, 0, 0],
  upperArm_L: [-20, 0, 14],
  upperArm_R: [10, 0, -14],
  forearm_L: [-55, 0, 0],
  forearm_R: [-45, 0, 0],
};
const rollRise: Pose = {
  // levantando; o resto da subida é o fade para o chão
  hipsY: -0.26,
  hips: [360, 0, 0],
  spine: [16, 0, 0],
  head: [-8, 0, 0],
  thigh_L: [-58, 0, 5],
  thigh_R: [-48, 0, -5],
  shin_L: [86, 0, 0],
  shin_R: [80, 0, 0],
  foot_L: [-28, 0, 0],
  foot_R: [-32, 0, 0],
  upperArm_L: [-6, 0, 12],
  upperArm_R: [8, 0, -12],
  forearm_L: [-35, 0, 0],
  forearm_R: [-30, 0, 0],
};

// Mortal no ar: só o corpo fechado; a volta em si é o animador que dá, girando o corpo inteiro
const flipTuck = with_(TUCK, {
  spine: [30, 0, 0],
  chest: [22, 0, 0],
  neck: [14, 0, 0],
  head: [18, 0, 0],
  upperArm_L: [-52, 0, 20],
  upperArm_R: [-48, 0, -20],
  forearm_L: [-95, 0, 0],
  forearm_R: [-92, 0, 0],
});
const flipTuckB = with_(flipTuck, { thigh_L: [-118, 0, 8], thigh_R: [-124, 0, -8], spine: [33, 0, 0] });

// Golpes. A lâmina fica na mão direita e sai do punho para a frente; o pulso (hand_R x) a deita
// na direção do braço. O corte vem do giro do tronco (y) e do braço abrindo e fechando (z).
// Base: pé esquerdo à frente, joelhos soltos, mão esquerda em guarda.
const STANCE: Pose = {
  hipsY: -0.07,
  thigh_L: [-24, 0, 6],
  shin_L: [30, 0, 0],
  foot_L: [-6, 0, 0],
  thigh_R: [14, 0, -8],
  shin_R: [22, 0, 0],
  foot_R: [-8, 0, 0],
  upperArm_L: [-28, 0, 16],
  forearm_L: [-95, 0, 0],
  hand_R: [70, 0, 0],
};
// 1: corte horizontal da direita para a esquerda
const slash1Ready = with_(STANCE, {
  hips: [0, -8, 0],
  spine: [6, -8, 0],
  chest: [0, -10, 0],
  head: [-4, 22, 0],
  upperArm_R: [-45, 0, -40],
  forearm_R: [-60, 0, 0],
});
const slash1Windup = with_(STANCE, {
  hips: [0, -14, 0],
  spine: [4, -16, 0],
  chest: [0, -24, 0],
  head: [-4, 48, 0],
  upperArm_R: [-70, 0, -78],
  forearm_R: [-22, 0, 0],
  upperArm_L: [-40, 0, 10],
});
const slash1Cut = with_(STANCE, {
  hipsY: -0.1,
  hips: [0, 4, 0],
  spine: [10, 6, 0],
  chest: [0, 12, 0],
  head: [-6, -18, 0],
  upperArm_R: [-82, 0, -12],
  forearm_R: [-12, 0, 0],
  upperArm_L: [-10, 0, 22],
});
const slash1Follow = with_(STANCE, {
  hipsY: -0.1,
  hips: [0, 12, 0],
  spine: [10, 14, 0],
  chest: [0, 24, 0],
  head: [-6, -44, 0],
  upperArm_R: [-78, 0, 40],
  forearm_R: [-18, 0, 0],
  upperArm_L: [10, 0, 24],
  forearm_L: [-70, 0, 0],
});
const slash1Recover = with_(STANCE, {
  hips: [0, 6, 0],
  spine: [6, 8, 0],
  chest: [0, 12, 0],
  head: [-4, -24, 0],
  upperArm_R: [-55, 0, 22],
  forearm_R: [-55, 0, 0],
});
// 2: volta de revés, da esquerda para a direita
const slash2Windup = with_(STANCE, {
  hipsY: -0.09,
  hips: [0, 14, 0],
  spine: [8, 16, 0],
  chest: [0, 28, 0],
  head: [-6, -50, 0],
  upperArm_R: [-84, 0, 48],
  forearm_R: [-24, 0, 0],
  upperArm_L: [6, 0, 22],
  forearm_L: [-60, 0, 0],
});
const slash2Cut = with_(STANCE, {
  hipsY: -0.1,
  hips: [0, -2, 0],
  spine: [10, -4, 0],
  chest: [0, -8, 0],
  head: [-6, 10, 0],
  upperArm_R: [-84, 0, -20],
  forearm_R: [-10, 0, 0],
  upperArm_L: [-30, 0, 14],
});
const slash2Follow = with_(STANCE, {
  hipsY: -0.1,
  hips: [0, -12, 0],
  spine: [8, -14, 0],
  chest: [0, -24, 0],
  head: [-6, 46, 0],
  upperArm_R: [-70, 0, -80],
  forearm_R: [-14, 0, 0],
  upperArm_L: [-42, 0, 10],
});
const slash2Recover = with_(STANCE, {
  hips: [0, -6, 0],
  spine: [6, -8, 0],
  chest: [0, -12, 0],
  head: [-4, 24, 0],
  upperArm_R: [-50, 0, -50],
  forearm_R: [-50, 0, 0],
});
// 3: de cima para baixo, com o passo mais longo
const slash3Raise = with_(STANCE, {
  hipsY: -0.03,
  spine: [-10, 0, 0],
  chest: [-8, 0, 0],
  head: [6, 0, 0],
  thigh_L: [-12, 0, 6],
  shin_L: [18, 0, 0],
  upperArm_R: [-165, 0, -14],
  forearm_R: [-55, 0, 0],
  hand_R: [40, 0, 0],
  upperArm_L: [-150, 0, 10],
  forearm_L: [-60, 0, 0],
});
const slash3Cut = with_(STANCE, {
  hipsY: -0.14,
  spine: [16, 0, 0],
  chest: [8, 0, 0],
  head: [-14, 0, 0],
  thigh_L: [-40, 0, 6],
  shin_L: [52, 0, 0],
  foot_L: [-12, 0, 0],
  thigh_R: [22, 0, -8],
  shin_R: [30, 0, 0],
  upperArm_R: [-92, 0, -6],
  forearm_R: [-8, 0, 0],
  hand_R: [78, 0, 0],
  upperArm_L: [-80, 0, 6],
  forearm_L: [-30, 0, 0],
});
const slash3Follow = with_(slash3Cut, {
  hipsY: -0.2,
  spine: [26, 0, 0],
  chest: [12, 0, 0],
  head: [-22, 0, 0],
  upperArm_R: [-42, 0, -6],
  forearm_R: [-6, 0, 0],
  hand_R: [62, 0, 0],
  upperArm_L: [-36, 0, 10],
  forearm_L: [-40, 0, 0],
});
const slash3Recover = with_(STANCE, {
  spine: [10, 0, 0],
  head: [-8, 0, 0],
  upperArm_R: [-30, 0, -14],
  forearm_R: [-40, 0, 0],
});

// Pendurada: braços para cima e para a frente (mãos na quina), corpo levemente para a parede
const hangA: Pose = {
  spine: [4, 0, 0],
  head: [-20, 0, 0],
  upperArm_L: [-145, 0, -6],
  upperArm_R: [-145, 0, 6],
  forearm_L: [-8, 0, 0],
  forearm_R: [-8, 0, 0],
  thigh_L: [8, 0, 3],
  shin_L: [18, 0, 0],
  thigh_R: [2, 0, -3],
  shin_R: [25, 0, 0],
  foot_L: [25, 0, 0],
  foot_R: [25, 0, 0],
};
const hangB = with_(hangA, { chest: [0, 0, 2], thigh_L: [2, 0, 3], thigh_R: [8, 0, -3] });
const hangC = with_(hangA, { chest: [0, 0, -2], head: [-18, 4, 0], thigh_L: [10, 0, 3], thigh_R: [0, 0, -3] });
const shimmyReach = with_(hangA, {
  chest: [0, 0, -3],
  upperArm_L: [-145, 0, 14],
  upperArm_R: [-145, 0, 2],
  thigh_L: [4, 0, 10],
  thigh_R: [6, 0, -2],
});

// Subir a borda: puxar, empurrar com um joelho em cima, pisar, ficar em pé
const climbPull: Pose = {
  spine: [18, 0, 0],
  head: [-10, 0, 0],
  upperArm_L: [-80, 0, -4],
  upperArm_R: [-80, 0, 4],
  forearm_L: [-70, 0, 0],
  forearm_R: [-70, 0, 0],
  thigh_L: [-30, 0, 3],
  shin_L: [50, 0, 0],
  thigh_R: [0, 0, -3],
  shin_R: [30, 0, 0],
};
const climbPush: Pose = {
  spine: [35, 0, 0],
  head: [-25, 0, 0],
  upperArm_L: [10, 0, -6],
  upperArm_R: [10, 0, 6],
  forearm_L: [-10, 0, 0],
  forearm_R: [-10, 0, 0],
  thigh_L: [-95, 0, 4],
  shin_L: [110, 0, 0],
  thigh_R: [15, 0, -3],
  shin_R: [40, 0, 0],
};
const climbStep: Pose = {
  hipsY: -0.15,
  spine: [20, 0, 0],
  head: [-12, 0, 0],
  thigh_L: [-55, 0, 4],
  shin_L: [85, 0, 0],
  thigh_R: [-10, 0, -3],
  shin_R: [60, 0, 0],
  upperArm_L: [5, 0, 10],
  upperArm_R: [5, 0, -10],
  forearm_L: [-20, 0, 0],
  forearm_R: [-20, 0, 0],
};

// Sentada no chão diante da fogueira (tela de início): joelhos erguidos, braços em volta das
// canelas, o corpo curvado para o fogo. Os quadris ficam para trás (hipsZ) e os pés, onde ela
// pisa quando está de pé: assim, ao levantar, o corpo vem para cima dos pés e eles não deslizam.
const sitA: Pose = {
  hipsY: -0.75,
  hipsZ: -0.36,
  hips: [-8, 0, 0],
  spine: [20, 0, 0],
  chest: [12, 0, 0],
  neck: [-6, 0, 0],
  head: [-6, 0, 0],
  thigh_L: [-128, 0, 7],
  thigh_R: [-136, 0, -9],
  shin_L: [108, 0, 0],
  shin_R: [118, 0, 0],
  foot_L: [28, 0, 0],
  foot_R: [26, 0, 0],
  upperArm_L: [-66, 0, 4],
  upperArm_R: [-70, 0, -6],
  forearm_L: [-28, 0, -34],
  forearm_R: [-22, 0, 38],
};
const sitB = with_(sitA, { hipsY: -0.752, spine: [22, 0, 0], chest: [9, 0, 0], head: [-4, 0, 0], upperArm_L: [-64, 0, 4], upperArm_R: [-68, 0, -6] });
// ---- gestos sentada ----
// A lâmina sai da mão direita para a frente da mão: com o antebraço apontando para a frente, ela
// fica de pé. Girar o antebraço no próprio eixo (y) deita a lâmina de lado.

// Mão direita desce ao quadril para pegar a lâmina (ela aparece aqui)
const sitReach = with_(sitA, {
  spine: [18, -6, 0],
  head: [-2, -14, 0],
  upperArm_R: [6, 0, -16],
  forearm_R: [-42, 0, 0],
});
// Lâmina de pé diante do rosto
const inspectRaise = with_(sitA, {
  spine: [14, 0, 0],
  chest: [8, 0, 0],
  head: [-14, -6, 0],
  upperArm_R: [-70, 0, -10],
  forearm_R: [-52, 0, 0],
});
// Gira o punho para a luz do fogo correr pelo aço, para um lado e para o outro
const inspectTurnA = with_(inspectRaise, { head: [-12, -10, 4], forearm_R: [-52, 55, 0], hand_R: [0, 0, 12] });
const inspectTurnB = with_(inspectRaise, { head: [-14, -2, -4], forearm_R: [-56, -40, 0], hand_R: [0, 0, -10] });
// Olha ao longo do fio: a lâmina aponta para a frente e para cima, um olho fechado atrás do cabo
const inspectSight = with_(sitA, {
  spine: [16, 0, 0],
  chest: [8, 0, 0],
  head: [-4, -8, 8],
  upperArm_R: [-74, 0, 4],
  forearm_R: [-8, 0, 0],
});

// Amolar: a lâmina deitada sobre os joelhos, apontando para a esquerda dela; a mão esquerda
// leva a pedra do cabo até a ponta e volta
const sharpenHold: Pose = with_(sitA, {
  spine: [24, 0, 0],
  chest: [14, 0, 0],
  head: [4, 6, 0],
  upperArm_R: [-60, 0, -16],
  forearm_R: [-46, 84, 0],
});
const sharpenNear = with_(sharpenHold, { upperArm_L: [-58, 0, -6], forearm_L: [-34, 0, -44], hand_L: [10, 0, 0] });
const sharpenFar = with_(sharpenHold, { head: [4, 12, 0], upperArm_L: [-56, 0, 14], forearm_L: [-32, 0, -10], hand_L: [10, 0, 0] });
// Confere o fio com o polegar: ergue a lâmina um pouco e aproxima a mão esquerda
const sharpenCheck = with_(sharpenHold, {
  spine: [20, 0, 0],
  head: [-6, 4, 0],
  upperArm_R: [-70, 0, -12],
  forearm_R: [-58, 70, 0],
  upperArm_L: [-70, 0, -2],
  forearm_L: [-64, 0, -34],
});

// Aquecer as mãos: o fogo fica à direita e à frente dela
const warmOut = with_(sitA, {
  spine: [22, -12, 0],
  chest: [12, -12, 0],
  head: [-2, -10, 0],
  upperArm_L: [-86, 0, -14],
  upperArm_R: [-88, 0, -10],
  forearm_L: [-14, 0, -8],
  forearm_R: [-12, 0, 8],
  hand_L: [-34, 0, 0],
  hand_R: [-34, 0, 0],
});
const warmRubA = with_(warmOut, { upperArm_L: [-78, 0, -16], upperArm_R: [-82, 0, -6], forearm_L: [-42, 0, -34], forearm_R: [-30, 0, 30], hand_L: [0, 0, 0], hand_R: [0, 0, 0] });
const warmRubB = with_(warmRubA, { forearm_L: [-30, 0, -30], forearm_R: [-42, 0, 34] });

// Olhar o lago (onde o Mogu espia): à direita dela, quase de lado
const lookLake = with_(sitA, {
  hips: [-8, -6, 0],
  spine: [16, -16, 0],
  chest: [8, -20, 0],
  neck: [-4, -22, 0],
  head: [-8, -28, 0],
  upperArm_R: [-58, 0, -12],
  forearm_R: [-30, 0, 30],
});
const lookLakeB = with_(lookLake, { head: [-4, -32, -4], neck: [-6, -24, 0] });

// Levantando: joga o tronco para a frente, passa o peso para os pés e sobe
const sitLean = with_(sitA, {
  hipsY: -0.66,
  hipsZ: -0.24,
  hips: [0, 0, 0],
  spine: [34, 0, 0],
  chest: [14, 0, 0],
  head: [-16, 0, 0],
  thigh_L: [-112, 0, 8],
  thigh_R: [-116, 0, -8],
  shin_L: [124, 0, 0],
  shin_R: [128, 0, 0],
  foot_L: [-8, 0, 0],
  foot_R: [-8, 0, 0],
  upperArm_L: [-52, 0, 14],
  upperArm_R: [-50, 0, -14],
  forearm_L: [-40, 0, 0],
  forearm_R: [-40, 0, 0],
});
const standHalf: Pose = {
  hipsY: -0.2,
  hipsZ: -0.03,
  spine: [15, 0, 0],
  chest: [3, 0, 0],
  head: [-8, 0, 0],
  thigh_L: [-50, 0, 6],
  thigh_R: [-46, 0, -6],
  shin_L: [74, 0, 0],
  shin_R: [70, 0, 0],
  foot_L: [-24, 0, 0],
  foot_R: [-24, 0, 0],
  upperArm_L: [-6, 0, 12],
  upperArm_R: [2, 0, -12],
  forearm_L: [-34, 0, 0],
  forearm_R: [-28, 0, 0],
};

// Reverência: dobra na cintura de costas retas, mãos junto às coxas; o quadril recua para equilibrar
const bowDown = with_(idleA, {
  hipsZ: -0.05,
  hipsY: -0.02,
  spine: [26, 0, 0],
  chest: [20, 0, 0],
  neck: [6, 0, 0],
  head: [4, 0, 0],
  thigh_L: [-12, 0, 4],
  thigh_R: [-12, 0, -4],
  shin_L: [8, 0, 0],
  shin_R: [8, 0, 0],
  foot_L: [4, 0, 0],
  foot_R: [4, 0, 0],
  upperArm_L: [-30, 0, 4],
  upperArm_R: [-30, 0, -4],
  forearm_L: [-6, 0, 0],
  forearm_R: [-6, 0, 0],
});
// Chamado: a mão direita sobe à boca, o peito abre e o queixo levanta para o assobio
const callRaise = with_(idleA, {
  spine: [-3, 0, 0],
  chest: [-5, -6, 0],
  head: [-8, 0, 0],
  upperArm_R: [-42, 0, 22],
  forearm_R: [-140, 0, 0],
  upperArm_L: [8, 0, 10],
});
const callOut = with_(callRaise, {
  chest: [-7, -6, 0],
  head: [-11, 0, 0],
  upperArm_R: [-50, 0, 20],
  forearm_R: [-140, 0, 0],
});

/**
 * walk/jog/run têm duração 1 (um ciclo = dois passos) e o contato do pé esquerdo no tempo 0,
 * para ficarem sincronizados na mistura. No trote e na corrida o apoio é curto e o voo, longo.
 * climb tem duração 1 e é controlado pelo progresso da subida (não pelo tempo).
 */
export function createNagiClips(): Record<NagiClipName, THREE.AnimationClip> {
  return {
    idle: cycle('idle', 6, [idleA, idleInhale, idleExhale, mirror(idleInhale)]),
    walk: gait('walk', walkHalf, [0, 0.25, 0.5, 0.75]),
    jog: gait('jog', jogHalf, [0, 0.23, 0.46, 0.74]),
    run: gait('run', runHalf, [0, 0.18, 0.46, 0.76]),
    crouchIdle: cycle('crouchIdle', 2.4, [crouchA, crouchB]),
    crouchWalk: cycle('crouchWalk', 1, [crouchStep, crouchPass, mirror(crouchStep), mirror(crouchPass)], { ground: true }),
    jumpStart: makeClip('jumpStart', [
      [0, jumpPush],
      [0.28, jumpA],
    ]),
    jump: cycle('jump', 0.6, [jumpA, jumpB]),
    fall: cycle('fall', 1.2, [fallA, fallB, fallC, fallB]),
    land: makeClip('land', [
      [0, landDeep],
      [0.16, landRise],
      [0.4, idleA],
    ]),
    landRun: makeClip('landRun', [
      [0, landRunDip],
      [0.25, landRise],
    ]),
    // Duração 1: o tempo é o progresso do rolamento na física
    roll: makeClip('roll', [
      [0, idleA],
      [0.2, rollDive],
      [0.36, rollOver],
      [0.56, rollBack],
      [0.68, rollUp],
      [0.86, rollSquat],
      [1, rollRise],
    ]),
    flip: cycle('flip', 0.5, [flipTuck, flipTuckB]),
    // Golpes: duração 1, tempo = progresso do golpe na física. O acerto é perto de 0,38.
    attack1: makeClip('attack1', [
      [0, slash1Ready],
      [0.2, slash1Windup],
      [0.38, slash1Cut],
      [0.56, slash1Follow],
      [1, slash1Recover],
    ]),
    attack2: makeClip('attack2', [
      [0, slash1Follow],
      [0.2, slash2Windup],
      [0.38, slash2Cut],
      [0.56, slash2Follow],
      [1, slash2Recover],
    ]),
    attack3: makeClip('attack3', [
      [0, slash2Follow],
      [0.26, slash3Raise],
      [0.4, slash3Cut],
      [0.56, slash3Follow],
      [1, slash3Recover],
    ]),
    hang: cycle('hang', 4.8, [hangA, hangB, hangA, hangC]),
    shimmy: cycle('shimmy', 0.8, [shimmyReach, hangA, mirror(shimmyReach), hangA]),
    sit: cycle('sit', 5.2, [sitA, sitB]),
    standUp: makeClip('standUp', [
      [0, sitA],
      [0.55, sitLean],
      [1.0, crouchA],
      [1.4, standHalf],
      [1.85, idleA],
    ]),
    sitInspect: makeClip('sitInspect', [
      [0, sitA],
      [0.8, sitReach],
      [1.7, inspectRaise],
      [2.5, inspectTurnA],
      [3.3, inspectTurnB],
      [3.9, inspectRaise],
      [4.7, inspectSight],
      [5.4, sitReach],
      [6.2, sitA],
    ]),
    sitSharpen: makeClip('sitSharpen', [
      [0, sitA],
      [0.8, sitReach],
      [1.6, sharpenNear],
      [2.1, sharpenFar],
      [2.5, sharpenNear],
      [3.0, sharpenFar],
      [3.4, sharpenNear],
      [3.9, sharpenFar],
      [4.3, sharpenNear],
      [4.8, sharpenFar],
      [5.2, sharpenNear],
      [5.7, sharpenFar],
      [6.5, sharpenCheck],
      [7.1, sharpenCheck],
      [7.7, sitReach],
      [8.5, sitA],
    ]),
    sitWarm: makeClip('sitWarm', [
      [0, sitA],
      [1.0, warmOut],
      [2.4, warmOut],
      [2.9, warmRubA],
      [3.2, warmRubB],
      [3.5, warmRubA],
      [3.8, warmRubB],
      [4.4, warmOut],
      [5.2, warmOut],
      [6.2, sitA],
    ]),
    sitLook: makeClip('sitLook', [
      [0, sitA],
      [1.1, lookLake],
      [2.4, lookLakeB],
      [3.4, lookLake],
      [4.6, sitA],
    ]),
    bow: makeClip('bow', [
      [0, idleA],
      [0.6, bowDown],
      [1.3, bowDown],
      [2.0, idleA],
    ]),
    call: makeClip('call', [
      [0, idleA],
      [0.35, callRaise],
      [0.6, callOut],
      [1.0, callRaise],
      [1.5, idleA],
    ]),
    climb: makeClip('climb', [
      [0, hangA],
      [0.18, climbPull],
      [0.38, climbPush],
      [0.7, climbStep],
      [1, idleA],
    ]),
  };
}

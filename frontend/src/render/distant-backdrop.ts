import * as THREE from 'three';
import { Perlin } from '../core/noise';

export interface DistantBackdropOptions {
  /** Cor da névoa: o pé de tudo some nela. */
  haze: THREE.ColorRepresentation;
  /** Direção para onde o sol está (do chão para o céu). */
  sunDir: THREE.Vector3;
  /** Cores do chão distante e das duas fileiras de colinas (a de perto e a de longe). */
  ground?: string;
  near?: string;
  far?: string;
  /** Fecha o horizonte também ao sul. Sem isto, o sul é mar aberto. */
  closed?: boolean;
  /** O monte ao longe: onde fica, o tamanho e as cores da encosta e do cume. `null` = nenhum. */
  mount?: { x: number; z: number; radius: number; height: number; rock?: string; cap?: string } | null;
}

/**
 * Pano de fundo: duas fileiras de colinas distantes e um monte nevado, em low-poly, já com a cor
 * esmaecida pela distância. Não tem colisão nem recebe a névoa da cena (que a apagaria): é só
 * para o vale ter um horizonte. Fica ao norte, a oeste e a leste; ao sul é mar aberto.
 */
export class DistantBackdrop {
  readonly object = new THREE.Group();
  /** As cores já vêm pintadas nos vértices; `color` tinge tudo de uma vez (ex.: no crepúsculo). */
  readonly material = new THREE.MeshBasicMaterial({ vertexColors: true, fog: false, side: THREE.DoubleSide });

  constructor(opts: DistantBackdropOptions) {
    const haze = new THREE.Color(opts.haze);
    const sun = opts.sunDir.clone().normalize();
    const material = this.material;

    const closed = opts.closed ?? false;
    const mount = opts.mount === undefined ? { x: -260, z: -980, radius: 520, height: 540 } : opts.mount;
    this.object.add(
      new THREE.Mesh(farGround({ inner: 110, outer: 360, y: 13, color: opts.ground ?? '#56764c', haze, closed }), material),
      new THREE.Mesh(hillRing({ radius: 330, height: 44, seed: 11, color: opts.near ?? '#55764f', fade: 0.4, haze, sun, closed }), material),
      new THREE.Mesh(hillRing({ radius: 560, height: 62, seed: 23, color: opts.far ?? '#5f7888', fade: 0.66, haze, sun, closed }), material),
    );
    if (mount) this.object.add(new THREE.Mesh(snowMount({ ...mount, haze, sun }), material));
    this.object.name = 'distant-backdrop';
    for (const mesh of this.object.children) mesh.frustumCulled = false;
  }
}

/**
 * Chão distante: um leque plano entre a borda do mapa e a primeira fileira de colinas. Sem ele,
 * de um ponto alto se veria o mar por cima do barranco da borda. Não existe ao sul.
 */
function farGround(o: { inner: number; outer: number; y: number; color: string; haze: THREE.Color; closed: boolean }): THREE.BufferGeometry {
  const segments = 48;
  // De oeste-sudoeste, pelo norte, até leste-sudeste; num mapa fechado, a volta toda
  const from = o.closed ? 0 : Math.PI * 0.86;
  const to = o.closed ? Math.PI * 2 : Math.PI * 2.14;
  const near = new THREE.Color(o.color).lerp(o.haze, 0.3);
  const far = new THREE.Color(o.color).lerp(o.haze, 0.62);
  const positions: number[] = [];
  const colors: number[] = [];
  const index: number[] = [];
  for (let i = 0; i <= segments; i++) {
    const a = from + ((to - from) * i) / segments;
    positions.push(Math.cos(a) * o.inner, o.y, Math.sin(a) * o.inner, Math.cos(a) * o.outer, o.y - 4, Math.sin(a) * o.outer);
    colors.push(near.r, near.g, near.b, far.r, far.g, far.b);
    if (i < segments) index.push(i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  geo.setIndex(index);
  return geo;
}

interface RingOptions {
  radius: number;
  height: number;
  seed: number;
  color: string;
  /** Quanto a distância já apagou a cor (0 = nada, 1 = virou névoa). */
  fade: number;
  haze: THREE.Color;
  sun: THREE.Vector3;
  closed: boolean;
}

/** Uma fileira de colinas em arco, com o alto recortado por Perlin noise. */
function hillRing(o: RingOptions): THREE.BufferGeometry {
  const noise = new Perlin(o.seed);
  const segments = 120;
  const rows = [0, 0.45, 1]; // pé, meia encosta, alto
  const base = new THREE.Color(o.color);
  const positions: number[] = [];
  const colors: number[] = [];
  const index: number[] = [];

  const crest = (a: number): number => {
    // Some para o sul (mar aberto): a = 0 é o leste, pi/2 é o sul
    const south = Math.sin(a);
    const open = o.closed ? 1 : 1 - smoothstep(0.15, 0.75, south);
    const ridge = 0.55 + 0.45 * noise.fbm2(Math.cos(a) * 2.2 + 5, Math.sin(a) * 2.2 + 5, 4);
    return o.height * open * Math.max(0.12, ridge);
  };

  for (let i = 0; i <= segments; i++) {
    const a = (i / segments) * Math.PI * 2;
    const top = crest(a);
    for (const t of rows) {
      // O pé fica mais perto, o alto mais longe: a encosta olha para o vale
      const r = o.radius * (1 + 0.16 * t) + 18 * noise.noise2(a * 3, t * 4 + 9) * t;
      positions.push(Math.cos(a) * r, top * (t * t * 0.4 + t * 0.6) - 6 * (1 - t), Math.sin(a) * r);
    }
  }
  const geo = new THREE.BufferGeometry();
  for (let i = 0; i < segments; i++) {
    for (let r = 0; r < rows.length - 1; r++) {
      const a = i * rows.length + r;
      const b = a + rows.length;
      index.push(a, a + 1, b, b, a + 1, b + 1);
    }
  }
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setIndex(index);
  geo.computeVertexNormals();

  const normal = geo.getAttribute('normal');
  for (let i = 0; i < positions.length / 3; i++) {
    const t = rows[i % rows.length];
    const light = 0.62 + 0.38 * Math.max(0, normal.getX(i) * o.sun.x + normal.getY(i) * o.sun.y + normal.getZ(i) * o.sun.z);
    const tone = 0.9 + 0.2 * noise.noise2(positions[i * 3] * 0.02, positions[i * 3 + 2] * 0.02);
    const c = base.clone().multiplyScalar(light * tone);
    // Mais névoa no pé (some no horizonte) e menos no alto
    c.lerp(o.haze, Math.min(1, o.fade + (1 - o.fade) * (1 - t) * (1 - t)));
    colors.push(c.r, c.g, c.b);
  }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  return geo;
}

interface MountOptions {
  x: number;
  z: number;
  radius: number;
  height: number;
  rock?: string;
  cap?: string;
  haze: THREE.Color;
  sun: THREE.Vector3;
}

/** O monte nevado: um cone largo de encostas côncavas, com espigões de ruído e neve no alto. */
function snowMount(o: MountOptions): THREE.BufferGeometry {
  const noise = new Perlin(404);
  const around = 28;
  const rings = 9;
  const rock = new THREE.Color(o.rock ?? '#6f7f95');
  const snow = new THREE.Color(o.cap ?? '#f4f7fa');
  const positions: number[] = [];
  const index: number[] = [];

  for (let r = 0; r <= rings; r++) {
    const t = r / rings; // 0 = pé, 1 = cume
    for (let i = 0; i < around; i++) {
      const a = (i / around) * Math.PI * 2;
      const spur = 1 + 0.34 * noise.fbm2(Math.cos(a) * 2.4 + 3, Math.sin(a) * 2.4 + t * 1.5, 3) * (1 - t * 0.6);
      const rad = o.radius * (1 - t) * spur;
      // Encosta côncava: suave no pé, empinada no cume
      const y = o.height * (0.3 * t + 0.7 * t * t) + 9 * noise.noise2(a * 2.5, t * 6) * (1 - t) * t * 4;
      positions.push(o.x + Math.cos(a) * rad, y - 8, o.z + Math.sin(a) * rad);
    }
  }
  for (let r = 0; r < rings; r++) {
    for (let i = 0; i < around; i++) {
      const j = (i + 1) % around;
      const a = r * around + i;
      const b = r * around + j;
      const c = (r + 1) * around + i;
      const d = (r + 1) * around + j;
      index.push(a, c, b, b, c, d);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setIndex(index);
  geo.computeVertexNormals();

  const normal = geo.getAttribute('normal');
  const colors: number[] = [];
  for (let i = 0; i < positions.length / 3; i++) {
    const t = Math.floor(i / around) / rings;
    const a = ((i % around) / around) * Math.PI * 2;
    const light = 0.45 + 0.55 * Math.max(0, normal.getX(i) * o.sun.x + normal.getY(i) * o.sun.y + normal.getZ(i) * o.sun.z);
    // Linha da neve irregular: desce nas grotas e sobe nos espigões
    const line = 0.79 + 0.1 * noise.fbm2(Math.cos(a) * 3 + 20, Math.sin(a) * 3 + 20, 3);
    const c = rock.clone().lerp(snow, smoothstep(line - 0.07, line + 0.07, t)).multiplyScalar(light);
    c.lerp(o.haze, 0.34 + 0.66 * (1 - t) ** 2.2);
    colors.push(c.r, c.g, c.b);
  }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  return geo;
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

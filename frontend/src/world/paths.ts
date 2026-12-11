import { Perlin } from '../core/noise';

/**
 * Caminhos desenhados à mão: estrada e trilhas de terra batida que ligam os lugares de um mapa.
 * Um caminho é uma linha de pontos (x, z) e uma largura. O traçado serpenteia de leve e a borda é
 * irregular (Perlin noise), para não parecer avenida. Pintam o chão, abrem a mata e, com
 * `gradePaths`, viram rampa suave onde o relevo é íngreme.
 */
export interface Path {
  name: string;
  /** Largura do miolo de terra (m). A borda se desfaz na grama por mais ou menos o mesmo tanto. */
  width: number;
  points: readonly (readonly [number, number])[];
}

const wobble = new Perlin(4711);

/** Distância (m) de (x, z) ao traçado de um caminho. */
export function distanceToPath(path: Path, x: number, z: number): number {
  let best = Infinity;
  for (let i = 0; i + 1 < path.points.length; i++) {
    const [ax, az] = path.points[i];
    const [bx, bz] = path.points[i + 1];
    const dx = bx - ax;
    const dz = bz - az;
    const len2 = dx * dx + dz * dz;
    const t = len2 === 0 ? 0 : Math.min(1, Math.max(0, ((x - ax) * dx + (z - az) * dz) / len2));
    best = Math.min(best, Math.hypot(x - ax - dx * t, z - az - dz * t));
  }
  return best;
}

/**
 * Quanto um ponto é caminho: 1 no miolo, caindo a 0 na grama. Antes de medir, o ponto é deslocado
 * por um ruído largo (o caminho serpenteia até ~0,8 m para cada lado) e a largura varia ao longo dele.
 */
export function pathAt(paths: readonly Path[], x: number, z: number): number {
  const wx = x + 0.8 * wobble.fbm2(x * 0.045 + 11, z * 0.045 + 3, 2);
  const wz = z + 0.8 * wobble.fbm2(x * 0.045 + 57, z * 0.045 + 29, 2);
  const ragged = 1 + 0.3 * wobble.fbm2(x * 0.16 + 80, z * 0.16 + 80, 2);
  let best = 0;
  for (const path of paths) {
    const core = (path.width / 2) * ragged;
    const d = distanceToPath(path, wx, wz);
    if (d >= core + path.width) continue;
    const t = 1 - Math.max(0, d - core) / path.width;
    best = Math.max(best, t * t * (3 - 2 * t));
  }
  return best;
}

/** Pontos ao longo de um caminho, a cada `step` metros (inclui as duas pontas). */
export function samplePath(path: Path, step: number): { x: number; z: number }[] {
  const out: { x: number; z: number }[] = [];
  for (let i = 0; i + 1 < path.points.length; i++) {
    const [ax, az] = path.points[i];
    const [bx, bz] = path.points[i + 1];
    const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az) / step));
    for (let k = 0; k < n; k++) out.push({ x: ax + ((bx - ax) * k) / n, z: az + ((bz - az) * k) / n });
  }
  const [lx, lz] = path.points[path.points.length - 1];
  out.push({ x: lx, z: lz });
  return out;
}

export interface GradeOptions {
  /**
   * De 0 a 1, quanto o caminho pode mexer no chão ali: 0 dentro do terreno de uma construção (o
   * chão nivelado não muda) e na margem de um lago (a bacia não pode vazar).
   */
  free: (x: number, z: number) => number;
  /** Quantas passadas de alisamento no perfil: mais passadas, rampa mais longa e mais suave. */
  passes?: number;
}

type Ground = (x: number, z: number) => number;

/** Meia largura (m) da faixa que um caminho aplaina por inteiro; daí para fora o chão se solta em 4 m. */
function gradeCore(path: Path): number {
  return Math.max(path.width / 2, 1.3) + 0.7;
}

/**
 * Aplaina o chão ao longo dos caminhos, como uma trilha aberta a enxada: o perfil de alturas de
 * cada caminho é alisado no sentido do comprimento (um degrau de 5 m vira uma rampa longa) e o
 * chão em volta é puxado para esse perfil, com a borda se desfazendo no relevo. As pontas e os
 * trechos dentro de terrenos ficam onde estão (pontos do traçado a cada 1 m). Os caminhos são
 * aplainados em ordem e quem veio antes manda: num cruzamento ou entroncamento, o caminho de
 * depois não mexe na faixa do anterior e passa por ele na altura que encontrar.
 */
export function gradePaths(base: Ground, paths: readonly Path[], opts: GradeOptions): Ground {
  let ground = base;
  paths.forEach((path, n) => {
    const earlier = paths.slice(0, n);
    const free = (x: number, z: number): number => {
      let f = opts.free(x, z);
      for (const e of earlier) {
        if (f <= 0) break;
        const t = Math.min(1, Math.max(0, (distanceToPath(e, x, z) - gradeCore(e)) / 3));
        f *= t * t * (3 - 2 * t);
      }
      return f;
    };
    ground = gradeOne(ground, path, free, opts.passes ?? 400);
  });
  return ground;
}

function gradeOne(ground: Ground, path: Path, free: Ground, passes: number): Ground {
  const core = gradeCore(path);
  const reach = core + 4;
  const pts = samplePath(path, 1);
  const minX = Math.min(...pts.map((p) => p.x)) - reach;
  const maxX = Math.max(...pts.map((p) => p.x)) + reach;
  const minZ = Math.min(...pts.map((p) => p.z)) - reach;
  const maxZ = Math.max(...pts.map((p) => p.z)) + reach;

  // O perfil só é calculado na primeira consulta: nessa hora o relevo de baixo já está pronto
  let profile: number[] | null = null;
  const build = (): number[] => {
    const h = pts.map((p) => ground(p.x, p.z));
    const pinned = pts.map((p, i) => i === 0 || i === pts.length - 1 || free(p.x, p.z) < 0.5);
    for (let pass = 0; pass < passes; pass++) {
      let before = h[0];
      for (let i = 1; i + 1 < h.length; i++) {
        const here = h[i];
        if (!pinned[i]) h[i] = 0.25 * before + 0.5 * here + 0.25 * h[i + 1];
        before = here;
      }
    }
    return h;
  };

  return (x, z) => {
    const g = ground(x, z);
    if (x < minX || x > maxX || z < minZ || z > maxZ) return g;
    let best = Infinity;
    let at = 0;
    for (let i = 0; i + 1 < pts.length; i++) {
      const a = pts[i];
      const b = pts[i + 1];
      const dx = b.x - a.x;
      const dz = b.z - a.z;
      const len2 = dx * dx + dz * dz;
      const t = len2 === 0 ? 0 : Math.min(1, Math.max(0, ((x - a.x) * dx + (z - a.z) * dz) / len2));
      const d = Math.hypot(x - a.x - dx * t, z - a.z - dz * t);
      if (d < best) {
        best = d;
        at = i + t;
      }
    }
    if (best >= reach) return g;
    const f = free(x, z);
    if (f <= 0) return g;
    profile ??= build();
    const i = Math.min(Math.floor(at), profile.length - 2);
    const target = profile[i] + (profile[i + 1] - profile[i]) * (at - i);
    const t = 1 - Math.max(0, best - core) / (reach - core);
    return g + (target - g) * t * t * (3 - 2 * t) * f;
  };
}

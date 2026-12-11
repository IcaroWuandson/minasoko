import { existsSync, readFileSync } from 'node:fs';
import type { Physics } from '../../src/core/physics';
import { addCollisionSolids, splitCollision } from '../../src/world/building-collision';

/** Leitura mínima de .glb para os testes (sem three nem navegador). */
export interface Glb {
  json: any;
  bin: Buffer;
  bytes: number;
}

export function modelPath(name: string): string {
  return new URL(`../../public/assets/models/${name}.glb`, import.meta.url).pathname;
}

export function fixturePath(name: string): string {
  return new URL(`../fixtures/${name}.glb`, import.meta.url).pathname;
}

export function glbExists(path: string): boolean {
  return existsSync(path);
}

export function readGlb(path: string): Glb {
  const buf = readFileSync(path);
  if (buf.toString('latin1', 0, 4) !== 'glTF') throw new Error(`${path} não é um .glb`);
  const jsonLength = buf.readUInt32LE(12);
  const json = JSON.parse(buf.toString('utf8', 20, 20 + jsonLength));
  const binStart = 20 + jsonLength + 8;
  return { json, bin: buf.subarray(binStart), bytes: buf.length };
}

function accessor(glb: Glb, index: number): number[] {
  const acc = glb.json.accessors[index];
  const view = glb.json.bufferViews[acc.bufferView];
  const size = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[acc.type as 'SCALAR'];
  const read: Record<number, [number, (o: number) => number]> = {
    5121: [1, (o) => glb.bin.readUInt8(o)],
    5123: [2, (o) => glb.bin.readUInt16LE(o)],
    5125: [4, (o) => glb.bin.readUInt32LE(o)],
    5126: [4, (o) => glb.bin.readFloatLE(o)],
  };
  const [bytes, get] = read[acc.componentType];
  const stride = view.byteStride ?? bytes * size;
  const start = (view.byteOffset ?? 0) + (acc.byteOffset ?? 0);
  const out: number[] = [];
  for (let i = 0; i < acc.count; i++) for (let k = 0; k < size; k++) out.push(get(start + i * stride + k * bytes));
  return out;
}

/** Nós de primeiro nível da cena (as peças e as colisões). */
export function nodeNames(glb: Glb): string[] {
  return glb.json.nodes.map((n: any) => n.name as string);
}

/** Triângulos da malha do nó com esse nome. */
export function triangleCount(glb: Glb, node: string): number {
  const n = glb.json.nodes.find((x: any) => x.name === node);
  const mesh = glb.json.meshes[n.mesh];
  return mesh.primitives.reduce((sum: number, p: any) => sum + glb.json.accessors[p.indices].count / 3, 0);
}

/** Menor e maior canto da malha do nó (pelo min/max dos acessores de posição). */
export function bounds(glb: Glb, node: string): { min: number[]; max: number[] } {
  const n = glb.json.nodes.find((x: any) => x.name === node);
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (const p of glb.json.meshes[n.mesh].primitives) {
    const acc = glb.json.accessors[p.attributes.POSITION];
    for (let k = 0; k < 3; k++) {
      min[k] = Math.min(min[k], acc.min[k]);
      max[k] = Math.max(max[k], acc.max[k]);
    }
  }
  return { min, max };
}

/** Quantos sólidos convexos a colisão `<piece>_col` tem, e quantos triângulos ficaram soltos. */
export function collisionSolids(glb: Glb, piece: string): { hulls: number; looseTriangles: number } {
  const solids = readCollision(glb, piece);
  return { hulls: solids.hulls.length, looseTriangles: (solids.loose?.indices.length ?? 0) / 3 };
}

function readCollision(glb: Glb, piece: string) {
  const n = glb.json.nodes.find((c: any) => c.name === `${piece}_col`);
  if (!n) throw new Error(`sem colisão para ${piece}`);
  if (n.translation || n.rotation || n.scale) throw new Error(`${piece}_col deveria estar na origem, sem transformação`);
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  for (const p of glb.json.meshes[n.mesh].primitives) {
    const base = positions.length / 3;
    positions.push(...accessor(glb, p.attributes.POSITION));
    if (p.attributes.TEXCOORD_0 !== undefined) uvs.push(...accessor(glb, p.attributes.TEXCOORD_0));
    for (const i of accessor(glb, p.indices)) indices.push(i + base);
  }
  return splitCollision(positions, uvs.length === (positions.length / 3) * 2 ? uvs : null, indices);
}

/** Cria os colisores fixos de `<piece>_col` como o jogo faz, deslocados para (x, 0, z). */
export function addCollision(physics: Physics, glb: Glb, piece: string, x = 0, z = 0): void {
  addCollisionSolids(physics, readCollision(glb, piece), (p) => {
    p[0] += x;
    p[2] += z;
  });
}

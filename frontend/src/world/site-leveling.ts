import type { HeightFn } from './terrain';
import { distanceToSite, fromSite, type Site } from './village-layout';

export interface LeveledGround {
  /** Altura do chão em (x, z), já com os terrenos nivelados. */
  heightAt: HeightFn;
  /** Altura do chão nivelado de um terreno. */
  siteHeight: (site: Site) => number;
}

/**
 * Nivela o chão dos terrenos das construções sobre um relevo natural. Cada terreno puxa o chão
 * para a própria altura; onde dois se encostam, o mais próximo manda (peso que vai a infinito
 * dentro do terreno), então o chão nivelado fica plano de verdade.
 *
 * `keep(x, z)`: de 0 a 1, quanto o nivelamento pode agir ali. Serve para proteger a margem de um
 * lago: se um terreno rebaixasse a borda da bacia, a água vazaria.
 */
export function levelSites(natural: HeightFn, sites: readonly Site[], keep?: (x: number, z: number) => number): LeveledGround {
  const heights = new Map<Site, number>();

  // A média do relevo natural no centro e nos quatro cantos: corta de um lado mais ou menos o
  // que aterra do outro
  const siteHeight = (site: Site): number => {
    let h = site.height ?? heights.get(site);
    if (h === undefined) {
      const corners = [[0, 0], [1, 1], [-1, 1], [1, -1], [-1, -1]].map(([sx, sz]) => fromSite(site, sx * site.halfX, sz * site.halfZ));
      h = corners.reduce((sum, p) => sum + natural(p.x, p.z), 0) / corners.length;
      heights.set(site, h);
    }
    return h;
  };

  const heightAt = (x: number, z: number): number => {
    const ground = natural(x, z);
    let strongest = 0;
    let total = 0;
    let sum = 0;
    for (const site of sites) {
      const d = distanceToSite(site, x, z);
      if (d >= site.blend) continue;
      if (d === 0) return siteHeight(site);
      const w = smoothstep(site.blend, 0, d);
      // Colado na borda o peso arredonda para 1 e a conta abaixo viraria infinito sobre infinito
      if (w > 1 - 1e-9) return siteHeight(site);
      const pull = w / (1 - w);
      strongest = Math.max(strongest, w);
      total += pull;
      sum += pull * siteHeight(site);
    }
    if (total === 0) return ground;
    return ground + (sum / total - ground) * strongest * (keep ? keep(x, z) : 1);
  };

  return { heightAt, siteHeight };
}

/** Quanto o chão é de terra batida por causa de um terreno: 1 dentro, caindo a 0 em volta. */
export function yardOf(sites: readonly Site[], x: number, z: number): number {
  let yard = 0;
  for (const site of sites) {
    const d = distanceToSite(site, x, z);
    if (d >= 4) continue;
    const t = 1 - d / 4;
    yard = Math.max(yard, t * t * (3 - 2 * t));
  }
  return yard;
}

/** Uma bacia fechada (lago, fonte, poça de lava): onde fica, o tamanho, o nível e a fundura. */
export interface Basin {
  x: number;
  z: number;
  radius: number;
  level: number;
  depth: number;
}

/**
 * Cava uma bacia no relevo: fundo `depth` abaixo do nível e borda sempre 1 m acima dele, para a
 * água não vazar. `d`: distância ao centro em raios (1 = a margem); quem chama decide a forma.
 */
export function carveBasin(h: number, d: number, basin: Basin): number {
  const bowl = basin.level + 1 - (basin.depth + 1) * smoothstep(1.15, 0.25, d);
  return h + (bowl - h) * smoothstep(1.5, 1.0, d);
}

export function smoothstep(e0: number, e1: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return t * t * (3 - 2 * t);
}

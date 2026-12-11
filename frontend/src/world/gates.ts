import type { Gate, MapDefinition } from './maps/map-definition';
import { fromSite, toSite, type Site } from './village-layout';

/**
 * Portões entre mapas. Um portão é um terreno com um torii no centro e a frente virada para
 * dentro do mapa: quem passa por baixo do torii, saindo, entra na zona de travessia logo atrás
 * dele; quem chega aparece na frente, já olhando para dentro.
 */

/** Meio tamanho do chão nivelado de um portão e a faixa de volta ao relevo (m). */
const HALF_X = 5.5;
const HALF_Z = 6.5;
const BLEND = 9;
/** Zona de travessia, no espaço do terreno: atrás do torii (z negativo). */
const ZONE = { halfX: 2.6, near: -0.9, far: -5.5 };
/** Onde quem chega aparece: à frente do torii. */
const ARRIVAL = 3.4;

/** O terreno de um portão em (x, z). `yaw`: para onde a frente olha (0 = sul), sempre o lado de dentro. */
export function gateSite(name: string, x: number, z: number, yaw: number): Site {
  return {
    name,
    x,
    z,
    yaw,
    halfX: HALF_X,
    halfZ: HALF_Z,
    blend: BLEND,
    pieces: [
      { model: 'torii', piece: 'torii' },
      { model: 'stone-lantern', piece: 'stone-lantern', dx: -3.6, dz: 2.6 },
      { model: 'stone-lantern', piece: 'stone-lantern', dx: 3.6, dz: 2.6 },
    ],
  };
}

/** O terreno onde fica o portão. */
export function gateSiteOf(def: MapDefinition, gate: Gate): Site {
  const site = def.sites.find((s) => s.name === gate.site);
  if (!site) throw new Error(`O portão "${gate.id}" de ${def.name} aponta para um terreno que não existe: ${gate.site}`);
  return site;
}

/** O ponto (x, z) está na zona de travessia deste portão? */
export function inGateZone(site: Site, x: number, z: number): boolean {
  const p = toSite(site, x, z);
  return Math.abs(p.x) <= ZONE.halfX && p.z <= ZONE.near && p.z >= ZONE.far;
}

/** Onde aparece quem chega por este portão, e para onde olha (rad, como em PlayerController.face). */
export function gateArrival(site: Site): { x: number; z: number; facing: number } {
  const at = fromSite(site, 0, ARRIVAL);
  const ahead = fromSite(site, 0, ARRIVAL + 1);
  return { x: at.x, z: at.z, facing: Math.atan2(ahead.x - at.x, ahead.z - at.z) };
}

/**
 * Vigia os portões de um mapa: diz quando o jogador atravessa um. Quem acabou de chegar não
 * volta sem querer: o vigia só rearma depois que o jogador sai de todas as zonas.
 */
export class GateWatch {
  private readonly gates: { gate: Gate; site: Site }[];
  private armed = false;

  constructor(def: MapDefinition) {
    this.gates = def.gates.map((gate) => ({ gate, site: gateSiteOf(def, gate) }));
  }

  /** Chamar a cada passo com a posição do jogador. Devolve o portão atravessado agora, ou null. */
  update(x: number, z: number): Gate | null {
    const inside = this.gates.find((g) => inGateZone(g.site, x, z));
    if (!inside) {
      this.armed = true;
      return null;
    }
    if (!this.armed) return null;
    this.armed = false;
    return inside.gate;
  }
}

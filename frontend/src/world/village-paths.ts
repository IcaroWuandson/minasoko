import { pathAt, type Path } from './paths';

/** Largura da estrada principal e das trilhas (m). */
const ROAD = 2.6;
const TRAIL = 1.5;

/**
 * Os caminhos de Minasoko. A estrada vai da vila ao portão do norte pela margem leste do lago; as
 * trilhas saem dela para cada bairro. Pontos em (x, z) do mundo: x = leste, z = sul.
 */
export const PATHS: Path[] = [
  {
    name: 'estrada do norte',
    width: ROAD,
    points: [[13, 21], [11, 8], [9, -6], [12, -22], [17, -38], [13, -52], [9, -60], [8, -63], [8, -71]],
  },
  // Vila
  { name: 'rua da vila', width: ROAD, points: [[13, 21], [26, 22.5], [40, 24.5], [50.5, 28], [58, 28]] },
  { name: 'caminho do oeste', width: ROAD, points: [[13, 21], [4, 19.5], [-8, 19], [-20, 20.5], [-34, 21.5], [-48, 22], [-53, 24]] },
  { name: 'trilha da casa do norte', width: TRAIL, points: [[11.6, 12], [18, 13.6], [25, 13.2]] },
  { name: 'trilha das casas', width: TRAIL, points: [[8, 20.2], [6.5, 26], [5.5, 31]] },
  { name: 'trilha do moinho', width: TRAIL, points: [[-14, 19.5], [-15.5, 13], [-17.5, 9.5]] },
  { name: 'trilha do celeiro', width: TRAIL, points: [[-43, 21.8], [-44, 19.5]] },
  { name: 'trilha dos pescadores', width: TRAIL, points: [[-47, 22], [-45, 29], [-49, 35]] },
  { name: 'trilha da torre de vigia', width: TRAIL, points: [[-16, 20.3], [-15.5, 26], [-16, 31.5]] },
  // Oficinas
  { name: 'trilha das oficinas', width: TRAIL, points: [[58, 28], [64, 27.5], [72, 27], [78, 27]] },
  // Morro sagrado
  { name: 'subida do torii', width: TRAIL, points: [[43, 25.5], [43.9, 22.4], [44.5, 19.5], [45.3, 15.5], [47.5, 6], [48.6, -1], [48.4, -6.5]] },
  { name: 'subida do templo', width: TRAIL, points: [[10.5, -12], [18, -9.5], [26, -9.2], [30.4, -11.7], [35, -14.3], [40.5, -17.4], [44.5, -19.7]] },
  { name: 'pátio do morro', width: TRAIL, points: [[38, -27], [40.5, -17.4], [44, -11], [48.4, -6.5]] },
  { name: 'trilha do sino', width: TRAIL, points: [[40.5, -17.4], [51.3, -23.7], [61.5, -29.5], [63.3, -25.8]] },
  // Margem do lago
  { name: 'trilha do quiosque', width: TRAIL, points: [[13, -26], [2, -27], [-9, -26.5], [-15.5, -27.5]] },
  // A volta do lago pelo oeste: da casa do chefe ao acampamento e ao pouso do norte
  {
    name: 'volta do lago',
    width: TRAIL,
    points: [[-50, 22], [-52, 10], [-60, 4], [-70, -5], [-74, -15], [-77, -30], [-71, -44], [-58, -53], [-40, -58.5], [-26, -62], [-15, -63]],
  },
  { name: 'trilha do acampamento', width: TRAIL, points: [[-74, -17], [-70.5, -19]] },
  // Pouso do norte
  { name: 'rua do pouso', width: ROAD, points: [[-15, -63], [0, -63.5], [8, -63], [22, -63], [38, -63]] },
  // Forte
  { name: 'subida do forte', width: ROAD, points: [[38, -63], [50, -63], [57, -57], [66, -50.5], [74, -49], [78, -52], [78, -57.5]] },
];

/** Quanto um ponto de Minasoko é caminho (0 a 1). */
export function villageTrailAt(x: number, z: number): number {
  return pathAt(PATHS, x, z);
}

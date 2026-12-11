import type { TourShot } from './title-camera';

/** Planos do passeio pelo mundo, na ordem. Os lugares são os de village-layout.ts. */
export const TOUR: TourShot[] = [
  { label: 'O lago', cam: [-41, 1.8, 3], camTo: [-47, 2.3, 1.5], look: [-30, 1.5, -20] },
  { label: 'A vila', cam: [-6, 2.2, 19.3], camTo: [0, 2.6, 19.6], look: [18, 2.5, 24] },
  { label: 'O caminho do santuário', site: 'torii do caminho', cam: [2.2, 1.9, 12], camTo: [-0.6, 2.3, 8.5], look: [0, 3.2, 0] },
  { label: 'O santuário', site: 'santuário', cam: [10.4, 2.4, 18.1], camTo: [5.5, 2.8, 14.2], look: [0, 3.5, 0] },
  { label: 'O litoral', cam: [52, 60, 108], camTo: [36, 54, 100], look: [2, 2, 8], absolute: true },
];

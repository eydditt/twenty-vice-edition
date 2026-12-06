import type { WorldLevel } from './types.ts'

import { districtAssets } from './districtAssets.ts'

const ocean: WorldLevel = {
  id: 'ocean-drive', name: 'Ocean Drive', size: { w: 52, d: 50 },
  spawn: { x: -6, z: 19 }, informant: { x: 10, z: -9 },
  walkable: [{ x: -4, z: 0, w: 43, d: 49 }],
  ground: [
    { x: -7, z: 0, w: 12, d: 50, kind: 'road' },
    { x: 3, z: 0, w: 7, d: 50, kind: 'walk' },
    { x: 13, z: 0, w: 12, d: 50, kind: 'garden', color: '#597365' },
    { x: 12, z: -9, w: 7, d: 10, kind: 'walk', color: '#dba78d' },
    { x: -17, z: 0, w: 7, d: 50, kind: 'walk' },
  ],
  blocks: [
    { x: -19, z: -13, w: 9, d: 11, h: 8, kind: 'deco', color: '#ef8e87', sign: 'HOTEL PALOMA' },
    { x: -20, z: 5, w: 9, d: 12, h: 6, kind: 'deco', color: '#6bbcc1', sign: 'OCEAN LOUNGE' },
    { x: -18, z: 19, w: 10, d: 7, h: 4, kind: 'cafe', color: '#e29b71', sign: 'CAFÉ SOL' },
    { x: 1, z: 5, w: 3.4, d: 3, h: .85, kind: 'fountain', color: '#63bec7' },
    { x: 10, z: 10, w: 3.8, d: 1.7, h: 1, kind: 'hedge', color: '#3d7558' },
    { x: 14, z: -13, w: 2.5, d: 2, h: 2.45, kind: 'booth', color: '#ef9a81', sign: 'PIER 01' },
  ],
  props: [
    ...[-21,-14,-5,3,12,20].flatMap(z => [
      { x: 16, z, kind: 'palm' as const }, { x: 4.3, z, kind: 'lamp' as const },
    ]),
    { x: 6, z: 11, kind: 'bench', rotation: 1.57 },
    { x: -10, z: 1, kind: 'car', color: '#a95573' },
    { x: -10, z: -11, kind: 'car', color: '#f9bd80' },
    { x: 21, z: -13, kind: 'yacht', rotation: .4, scale: .8 },
    { x: 11, z: -14, kind: 'umbrella', color: '#fb946e' },
    { x: -13, z: 17, kind: 'awning', color: '#ffd3a1' },
  ],
  theme: 'coast', sky: '#d7898b', haze: '#e59f90', base: '#b58e83', accent: '#ff7d9f', light: '#ffd296', water: '#517f92',
  objective: 'Follow the promenade to the Pier 01 kiosk.', landmark: 'Pier 01 kiosk',
  ambience: 'ocean', station: 'sunset', camera: { distance: 8.8, height: 6.1 },
}

export const levels: Record<string, WorldLevel> = { [ocean.id]: ocean, ...districtAssets }

export function levelById(id: string) { return Object.hasOwn(levels, id) ? levels[id] : undefined }

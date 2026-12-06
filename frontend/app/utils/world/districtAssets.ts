import type { WorldLevel } from './types.ts'

type Rect = WorldLevel['walkable'][number]
type Ground = WorldLevel['ground'][number]
type Block = WorldLevel['blocks'][number]
type Prop = WorldLevel['props'][number]

function area(x: number, z: number, w: number, d: number): Rect {
  return { x, z, w, d }
}

function surface(kind: Ground['kind'], x: number, z: number, w: number, d: number, color?: string): Ground {
  return { ...area(x, z, w, d), kind, color }
}

function block(kind: Block['kind'], x: number, z: number, w: number, d: number, h: number, color: string, sign?: string): Block {
  return { ...area(x, z, w, d), kind, h, color, sign }
}

function prop(kind: Prop['kind'], x: number, z: number, color?: string, scale?: number, rotation?: number): Prop {
  return { x, z, kind, color, scale, rotation }
}

export const districtAssets = {
  'neon-downtown': {
    id: 'neon-downtown', name: 'Neon Downtown', size: { w: 54, d: 48 }, theme: 'downtown',
    spawn: { x: -11, z: 16 }, informant: { x: 14, z: -2 },
    sky: '#1c1d54', haze: '#6b427d', base: '#34384b', accent: '#59e5f5', light: '#c9d6ff',
    objective: 'Cross the avenue to the Meridian plaza.', landmark: 'Meridian plaza',
    station: 'neon', ambience: 'city', camera: { height: 9, distance: 12 },
    walkable: [area(0, 0, 50, 43)],
    ground: [
      surface('road', -1, 0, 7.4, 43, '#292a3f'), surface('road', 0, 4.2, 50, 5, '#292a3f'),
      surface('walk', 14, -2, 16, 5, '#67627f'), surface('walk', -13, 13.5, 17, 3, '#65617a'),
      surface('garden', 16.0, 19.5, 14, 3.4, '#315463'), surface('walk', 6.3, -11, 3.5, 18, '#4c556d'),
    ],
    blocks: [
      block('tower', -19, -12, 8, 13, 17, '#38437e', 'PARALLAX'),
      block('tower', -10, -10, 6, 10, 12, '#584e88', 'CIRCUIT'),
      block('tower', 13, -13.5, 9, 10, 16, '#455a8b', 'MERIDIAN'),
      block('tower', 22, -10, 4.7, 10, 11, '#52669c'),
      block('tower', -17, 8.6, 12, 4, 8, '#574c78', 'LUX'),
      block('tower', 14.5, 11.8, 13, 7, 13, '#41467b', 'VECTOR'),
      block('booth', 20.8, -2, 2.1, 2.5, 2.3, '#5d709c'),
    ],
    props: [
      prop('lamp', -5.5, 17, '#7ceeff'), prop('lamp', -5.5, 8, '#eb90ff'), prop('lamp', -5.5, -8, '#7ceeff'),
      prop('lamp', 4.5, 18.5), prop('lamp', 4.3, -16, '#fa8ce7'), prop('lamp', 9.2, -3.6, '#75f3fa'),
      prop('planter', 13.5, -.0, '#329786'), prop('bench', 18, -3.7, '#827cba'), prop('palm', 22, 18, '#2e9f93'),
      prop('palm', -21, 18, '#3cb299'), prop('bench', -14, 13, '#9180ba'), prop('car', 18, 18.8, '#9c56cd', .8),
    ],
  },
  'vice-marina': {
    id: 'vice-marina', name: 'Vice Marina', size: { w: 54, d: 44 }, theme: 'marina',
    spawn: { x: -16, z: 13 }, informant: { x: 14, z: -7 },
    sky: '#405f92', haze: '#c49db1', base: '#526475', accent: '#79f2de', light: '#fee2bf', water: '#245b77',
    objective: 'Follow the waterfront to Pier Seven.', landmark: 'Pier Seven',
    station: 'sunset', ambience: 'ocean', camera: { height: 9, distance: 12 },
    walkable: [
      area(-19, 0, 14, 39), area(-.5, -7, 27, 5.6), area(14, -7, 17, 9),
      area(-6.7, 8.6, 14, 4.6), area(1.4, 6.3, 4.8, 9.1), area(14, -13.2, 5.8, 7),
    ],
    ground: [
      surface('walk', -19, 0, 14, 39, '#8d949d'), surface('wood', -.5, -7, 27, 5.6, '#ae7763'),
      surface('wood', 14, -7, 17, 9, '#b9846c'), surface('wood', -6.7, 8.6, 14, 4.6, '#946758'),
      surface('wood', 1.4, 6.3, 4.8, 9.1, '#9f6b53'), surface('wood', 14, -13.2, 5.8, 7, '#af7b63'),
      surface('walk', -15, 8, 4.5, 19, '#9da7aa'),
    ],
    blocks: [
      block('cafe', -22, 4, 6, 9, 3.7, '#d3bdaf', 'TIDE ROOM'),
      block('warehouse', -22, -12, 6.7, 7, 4.4, '#a1b5ba', 'MARINA'),
      block('booth', 20, -8.4, 3.7, 3.5, 2.8, '#d0a784', 'PIER 07'),
    ],
    props: [
      prop('yacht', 7, -.5, '#f9e1cb', 1.1), prop('yacht', 12, 5.5, '#d3e5ef', 1.25, .3),
      prop('yacht', 22, 2.4, '#f2e0e1', .85, .3), prop('yacht', 3, -15.2, '#cadbe9', 1.2, .1),
      prop('palm', -25.2, 14, '#369b86'), prop('palm', -14, -15.6, '#57a685'), prop('palm', -25, -4.5, '#4cac96'),
      prop('lamp', -8, -8.8, '#fce8b3'), prop('lamp', 3, -8.8, '#fce8b3'), prop('lamp', 17.6, -5, '#94ebf0'),
      prop('bench', 15.9, -9.2, '#924e57'), prop('awning', -18.1, 4, '#e89187'), prop('bench', -3.5, 9.1, '#ad6f68'),
    ],
  },
  'little-havana': {
    id: 'little-havana', name: 'Little Havana', size: { w: 48, d: 43 }, theme: 'neighborhood',
    spawn: { x: 14, z: 13 }, informant: { x: -12, z: -8 },
    sky: '#e98482', haze: '#dc9f8a', base: '#8a655c', accent: '#ffe29b', light: '#ffd294',
    objective: 'Find the Informant in the tiled café courtyard.', landmark: 'Casa de Luz courtyard',
    station: 'sunset', ambience: 'city', camera: { height: 8, distance: 11 },
    walkable: [area(0, 0, 43, 37)],
    ground: [
      surface('road', 4, 6, 34, 5.8, '#736165'), surface('road', 3, -.5, 5.5, 36, '#766168'),
      surface('walk', -11, -7, 11, 8.8, '#c69371'), surface('walk', 13.6, 12.5, 13, 7, '#c49376'),
      surface('garden', 14, -8.5, 10, 8, '#5d7d65'), surface('walk', -17.8, 0, 4, 27, '#d6a68b'),
    ],
    blocks: [
      block('cafe', -10, -14.2, 10, 5.4, 4, '#f4ac71', 'CASA DE LUZ'),
      block('cafe', -19, -9, 4.1, 8.4, 4.6, '#d77376', 'CAFÉ'),
      block('deco', 11.7, -14, 10, 5.4, 5, '#d896a6', 'LUNA'),
      block('cafe', 15.7, 1.1, 10, 4, 3.6, '#e3925e', 'MANGO'),
      block('deco', -10, 13, 13, 7, 4.8, '#ba8e89', 'PATIO'),
      block('booth', 1.5, -11.2, 3.2, 3.2, 2.7, '#df8e5e'),
      block('fountain', 15, -8.6, 3, 3, 1.1, '#acbbae'),
    ],
    props: [
      prop('umbrella', -11, -4.4, '#ef9776'), prop('umbrella', -15.2, -6.1, '#ffd481'),
      prop('awning', 14.2, 3.8, '#f5bc76'), prop('awning', -10.2, -10.8, '#d96e78'),
      prop('planter', 1.5, -3.5, '#e87866'), prop('planter', -6.1, -4.8, '#e8a172'),
      prop('palm', 18.7, -7, '#6ea377'), prop('palm', -20, 14, '#58997f'),
      prop('tree', -3, 17, '#598b70'), prop('bench', 9, 11, '#b36f65'), prop('lamp', 18, 12, '#fff0ad'),
      prop('bench', -16.9, -4, '#b85d5c'),
    ],
  },
  'midnight-district': {
    id: 'midnight-district', name: 'Midnight District', size: { w: 53, d: 43 }, theme: 'nightlife',
    spawn: { x: -15, z: 14 }, informant: { x: 13, z: -10 },
    sky: '#150e32', haze: '#492a61', base: '#31293f', accent: '#ff71d5', light: '#a49fff',
    objective: 'Take the alley beside the Orchid Theatre.', landmark: 'Orchid Theatre alley',
    station: 'midnight', ambience: 'city', camera: { height: 9, distance: 12 },
    walkable: [area(0, 0, 48, 37)],
    ground: [
      surface('road', 0, 11, 48, 9, '#423349'), surface('walk', 6.4, -1.2, 6.9, 20, '#52435d'),
      surface('walk', 15, -9.5, 16, 4.8, '#5d4968'), surface('road', -15.5, -3.5, 7.1, 17, '#41304d'),
      surface('walk', -3, -14.4, 14, 5.4, '#483958'),
    ],
    blocks: [
      block('club', -17, -9.5, 11, 8.3, 6.2, '#74487e', 'BLUE HOUR'),
      block('club', -1.6, -3.8, 10.1, 13.2, 6.8, '#72436f', 'ORCHID'),
      block('club', 17, -2.2, 12.3, 6.5, 6, '#593970', 'AFTERGLOW'),
      block('deco', 16, -15.7, 13, 4.5, 4.7, '#4d416e', 'ECHO'),
      block('booth', -17.5, 2.7, 5, 2.9, 3.1, '#704061', 'TICKETS'),
      block('wall', -21, 17.7, 7, .75, 1.6, '#6c4c7d'),
    ],
    props: [
      prop('lamp', -16.1, 8.9, '#ba87ff'), prop('lamp', -6, 8.8, '#f581d4'), prop('lamp', 5.1, 5.9, '#75e8f7'),
      prop('lamp', 5.1, -6, '#f879e8'), prop('lamp', 10, -11, '#77dcf6'), prop('lamp', 20, -10.6, '#f48bdd'),
      prop('palm', -21, 8.3, '#427990'), prop('palm', 21, 12.2, '#518b91'),
      prop('bench', 16, -11, '#9d69a6'), prop('planter', 19, 5.3, '#c16aa5'), prop('awning', 15.4, 2, '#ab73a9'),
    ],
  },
  'southside-docks': {
    id: 'southside-docks', name: 'Southside Docks', size: { w: 55, d: 46 }, theme: 'docks',
    spawn: { x: 17, z: 15 }, informant: { x: -16, z: -10 },
    sky: '#655476', haze: '#bc8b82', base: '#545764', accent: '#f9bb6b', light: '#f2b994', water: '#344a63',
    objective: 'Cross the loading yard to the dispatch booth.', landmark: 'Dispatch booth',
    station: 'neon', ambience: 'industrial', camera: { height: 10, distance: 14 },
    walkable: [area(0, 2, 50, 38), area(-13, -17, 10, 8)],
    ground: [
      surface('road', 0, 12, 48, 11, '#545462'), surface('yard' as Ground['kind'], -16, -7, 10, 10, '#6c5c68'),
      surface('walk', -13, -17, 10, 8, '#80717a'), surface('road', 1, -2.5, 5.8, 19, '#494d5d'),
      surface('walk', 0, -14, 49, 5, '#79707a'),
    ],
    blocks: [
      block('warehouse', 16.8, -9.5, 15, 11, 8, '#767185', 'SOUTH TERMINAL'),
      block('warehouse', -20, 9.8, 8, 10.2, 6.7, '#695f6c', 'CARGO 4'),
      block('container', 13.2, 3.4, 13, 3.3, 3.2, '#d3765d', 'VC 12'),
      block('container', -7, -.7, 4.1, 11.1, 3.3, '#497b80', 'VC 27'),
      block('container', -10.7, 5.7, 10.9, 3.2, 2.8, '#d29354', 'VC 38'),
      block('container', 6.4, -6.8, 3.3, 9.3, 3.9, '#a65e6e', 'VC 09'),
      block('booth', -20.8, -11.7, 4, 4.2, 3.5, '#ab8b83', 'DISPATCH'),
    ],
    props: [
      prop('crane', -7.8, -18.8, '#ecaa62', 1.05), prop('crane', 14, -18, '#ce9372', .9, .2),
      prop('lamp', 19, 9, '#ffba78'), prop('lamp', 4, 5.9, '#ffce83'), prop('lamp', -13.7, -10, '#ffcc76'),
      prop('lamp', 3, -13, '#fff0ba'), prop('yacht', -21, -19.5, '#c3a2ac', .7),
      prop('bench', -18.5, -7, '#af8478'), prop('car', 21.8, 16, '#b97d67', .75, .1),
    ],
  },
  'the-wetlands': {
    id: 'the-wetlands', name: 'The Wetlands', size: { w: 45, d: 39 }, theme: 'wetland',
    spawn: { x: -13, z: 12 }, informant: { x: 12, z: -10 },
    sky: '#7caaa1', haze: '#aec6ab', base: '#416e64', accent: '#f3e5a2', light: '#e7dcaf', water: '#316f69',
    objective: 'Stay on the boardwalk and reach the observation deck.', landmark: 'Observation deck',
    station: 'sunset', ambience: 'wetland', camera: { height: 8, distance: 11 },
    walkable: [
      area(-13, 11, 8, 7), area(-13, 6.4, 4, 9.4), area(-7.1, 3.3, 15.8, 4),
      area(-1.6, -.2, 4, 10.9), area(5.8, -4.2, 18.7, 4), area(12, -8.4, 4.6, 11.6),
      area(12, -11.3, 10, 8.5), area(7, .8, 3.4, 12),
    ],
    ground: [
      surface('wood', -13, 11, 8, 7), surface('wood', -13, 6.4, 4, 9.4),
      surface('wood', -7.1, 3.3, 15.8, 4), surface('wood', -1.6, -.2, 4, 10.9),
      surface('wood', 5.8, -4.2, 18.7, 4), surface('wood', 12, -8.4, 4.6, 11.6),
      surface('wood', 12, -11.3, 10, 8.5), surface('wood', 7, .8, 3.4, 12),
    ],
    blocks: [
      block('booth', -15.2, 12, 2.3, 2.6, 2.9, '#8d7466', 'RANGER'),
      block('booth', 14.9, -13.6, 2.7, 2.8, 3.3, '#a88b67', 'LOOKOUT'),
      block('rock', -6, 9, 4.2, 2.5, 1.35, '#638176'),
      block('rock', 14, 8, 6.6, 4.0, 1.7, '#557e72'),
      block('rock', -11, -8, 7.1, 4.2, 1.9, '#5b806a'),
    ],
    props: [
      prop('tree', -15.3, -.1, '#4a8d74', 1.1), prop('tree', -17, 5.5, '#528970'),
      prop('tree', -7.0, 9.7, '#5c9d72', .95), prop('tree', -8.6, -5.2, '#549273', 1.4),
      prop('tree', -14.5, -11, '#658f6d', .95), prop('tree', 4.4, -12.7, '#5a9078', 1.3),
      prop('tree', 10.9, 11, '#5a856b', 1.25), prop('tree', 15.2, 7, '#629675'),
      prop('tree', 17.5, -3, '#4d896d', 1.1), prop('tree', 20, -12, '#729f78'),
      prop('lamp', -14.3, 4.8, '#f9d184', .6), prop('lamp', -.15, -3.2, '#ffe1a2', .65),
      prop('bench', 9, -13.3, '#a77e5b', .85), prop('lamp', 15.8, -9.3, '#fff0b0', .65),
    ],
  },
  'millionaires-island': {
    id: 'millionaires-island', name: "Millionaire's Island", size: { w: 53, d: 45 }, theme: 'estate',
    spawn: { x: 0, z: 14 }, informant: { x: 15, z: -10.7 },
    sky: '#6788ad', haze: '#dbb6ab', base: '#4f7968', accent: '#ffe5ac', light: '#ffe2bc', water: '#315d78',
    objective: 'Skirt the fountain and head to the eastern terrace.', landmark: 'Eastern terrace',
    station: 'sunset', ambience: 'ocean', camera: { height: 10, distance: 12.5 },
    walkable: [area(0, 0, 43, 36), area(15.5, -12.5, 13, 9.4)],
    ground: [
      surface('garden', 0, 0, 43, 36, '#749278'), surface('walk', 0, 8, 8.4, 20, '#d8bda2'),
      surface('walk', 8.5, -3.5, 22.4, 5, '#c9b094'), surface('walk', 14.4, -9.4, 10, 13, '#cdb6a0'),
      surface('walk', -11.2, 0.8, 9, 3.3, '#cfaf95'), surface('walk', 16, -15, 13, 4.2, '#debfa4'),
    ],
    blocks: [
      block('villa', -10.7, -10.8, 14, 9.5, 6, '#e1bdae', 'VILLA AURELIA'),
      block('villa', 11.5, 9.4, 11, 8.8, 5.7, '#e0cab2', 'SILK HOUSE'),
      block('hedge', -11.0, 3.8, 9.2, 1.8, 1.3, '#568675'),
      block('hedge', 7.8, -8, 2, 7, 1.4, '#5b836d'),
      block('hedge', -18, -2, 1.6, 8.2, 1.4, '#53826b'),
      block('fountain', 0, 3.4, 4.5, 4.3, 1.4, '#b9b8c3'),
      block('booth', -8.3, 14, 2.8, 3.8, 2.7, '#c7ad98'),
    ],
    props: [
      prop('palm', -3.9, 15.9, '#58977a'), prop('palm', 3.8, 15.9, '#58977a'),
      prop('palm', -5.5, 8.5, '#70a486'), prop('palm', 5.4, 8, '#70a486'),
      prop('palm', 18.8, -12.6, '#76ad83'), prop('palm', -18.2, 12, '#62917a'),
      prop('planter', 13, -13.3, '#e4a28e'), prop('planter', 18, -14, '#e8a894'),
      prop('bench', 18.5, -8.8, '#c69079'), prop('lamp', -2.8, -.3, '#ffdf8e'),
      prop('lamp', 12.8, -10.4, '#fff5c9'), prop('umbrella', 19.5, -11.1, '#f0a780', .9),
    ],
  },
  'blacksite-09': {
    id: 'blacksite-09', name: 'Blacksite 09', size: { w: 46, d: 39 }, theme: 'facility',
    spawn: { x: -14, z: 11 }, informant: { x: 14, z: -10 },
    sky: '#162337', haze: '#344459', base: '#303949', accent: '#77ebd7', light: '#9dd5e8',
    objective: 'Follow the lit corridor to the signal room.', landmark: 'Signal room',
    station: 'midnight', ambience: 'industrial', camera: { height: 10, distance: 10 },
    walkable: [
      area(-13, 11, 11, 9), area(-8.8, 8.1, 12.1, 5), area(-4.8, 4.4, 4.6, 11.1),
      area(2, 0, 17.1, 5.4), area(8, -5.3, 4.8, 14.2), area(13, -10, 12, 8.6),
      area(-10.5, -1.2, 10, 5.8),
    ],
    ground: [
      surface('roof', -13, 11, 11, 9, '#576573'), surface('walk', -8.8, 8.1, 12.1, 5, '#657484'),
      surface('walk', -4.8, 4.4, 4.6, 11.1, '#5c6d7c'), surface('walk', 2, 0, 17.1, 5.4, '#617b86'),
      surface('walk', 8, -5.3, 4.8, 14.2, '#577c81'), surface('roof', 13, -10, 12, 8.6, '#686f85'),
      surface('roof', -10.5, -1.2, 10, 5.8, '#494f68'),
    ],
    blocks: [
      block('wall', -13.5, 15.7, 12, .55, 1.7, '#8793a7'),
      block('wall', -18.8, 10.8, .6, 8, 2.3, '#6e8091'),
      block('wall', -12, 5, 11.5, 1.1, 2.7, '#577982', 'CHECK IN'),
      block('wall', .7, 4.4, 6.3, 1, 2.1, '#576e7e'),
      block('wall', 1.5, -3.5, 6.9, .9, 2.3, '#697285', 'RELAY 09'),
      block('wall', 11, -2, .8, 5.9, 2.7, '#5c8590'),
      block('wall', 14, -14.6, 12, .65, 2.2, '#637f8a', 'SIGNAL'),
      block('wall', 19.3, -10, .65, 8.4, 2.6, '#65788a'),
      block('booth', 13, -12.8, 3.5, 1.5, 1.9, '#728496'),
      block('container', -13.6, -2.7, 2.5, 1.7, 1.8, '#7e8d9d', 'ARCHIVE'),
    ],
    props: [
      prop('lamp', -17, 14, '#7df2df', .75), prop('lamp', -7, 9.6, '#82c8ff', .72),
      prop('lamp', -6.1, 1.3, '#77f5e1', .73), prop('lamp', 5.7, 1.6, '#8cf6eb', .75),
      prop('lamp', 9.3, -6, '#87d4f3', .7), prop('lamp', 17.1, -12.5, '#a6a4ff', .8),
      prop('antenna', 18.6, -14.8, '#bbd8e0', .9), prop('bench', 16.7, -6.7, '#798398'),
    ],
  },
  'vice-tower': {
    id: 'vice-tower', name: 'Vice Tower', size: { w: 51, d: 46 }, theme: 'rooftop',
    spawn: { x: 13, z: 12 }, informant: { x: -12, z: -12 },
    sky: '#76467d', haze: '#e6a788', base: '#555065', accent: '#ffd17f', light: '#ffd6a6',
    objective: 'Cross the roof to the skyline overlook.', landmark: 'Skyline overlook',
    station: 'neon', ambience: 'wind', camera: { height: 9, distance: 13 },
    walkable: [area(0, 0, 43, 36), area(-11, -16.8, 15, 6.6)],
    ground: [
      surface('roof', 0, .6, 43, 37.2, '#716579'), surface('roof', -11, -16.8, 15, 6.6, '#9b7880'),
      surface('helipad', -8.5, 6.2, 14, 13.6, '#5c5369'), surface('walk', 9.8, 11.4, 19, 5.7, '#847784'),
      surface('walk', -10.6, -11.3, 16, 5, '#a27f82'), surface('walk', 2.6, -5, 4.8, 22, '#89717c'),
    ],
    blocks: [
      block('deco', 14, -5, 12, 9, 5.6, '#6f6788', 'VICE TOWER'),
      block('warehouse', 9.8, -14.3, 10.3, 4, 2.3, '#817488', 'RELAY'),
      block('booth', -18.5, 5.7, 3.3, 6.8, 2.6, '#7c6990', 'PAD'),
      block('wall', -18.9, -18.8, 5.5, .55, .9, '#ca9290'),
      block('wall', -10.7, -20, 15.7, .55, .9, '#ca9290'),
      block('wall', 11, -17.8, 20, .6, 1, '#9b788e'),
      block('wall', 21.4, 0, .55, 35.3, .85, '#9c7590'),
      block('wall', -21.3, 0, .55, 35.3, .85, '#9c7590'),
      block('wall', 0, 17.7, 42, .6, .9, '#9d7690'),
    ],
    props: [
      prop('antenna', 15.8, -11.3, '#eaa78b', 1.3), prop('antenna', 18, 5.7, '#d3889d', .9),
      prop('lamp', 19.3, 13, '#ffc775'), prop('lamp', .9, 12.2, '#ffa77f'),
      prop('lamp', -15.9, -14.5, '#ffce86'), prop('lamp', -6.5, -14.5, '#ffce86'),
      prop('lamp', -16, -1, '#ffaa81'), prop('lamp', -1.2, .5, '#ffd86f'),
      prop('bench', -14.8, -16.8, '#d49690'), prop('bench', -8, -16.8, '#d49690'),
      prop('planter', 19.4, 0, '#ad6590'),
    ],
  },
} satisfies Record<string, WorldLevel>

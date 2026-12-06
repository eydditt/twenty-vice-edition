export type Vec = { x: number; z: number }
export type Rect = Vec & { w: number; d: number }
export type Block = Rect & {
  kind: 'deco' | 'tower' | 'villa' | 'cafe' | 'club' | 'warehouse' | 'container' | 'rock' | 'hedge' | 'wall' | 'fountain' | 'booth'
  h: number
  color: string
  sign?: string
}
export type Ground = Rect & { kind: 'road' | 'walk' | 'wood' | 'garden' | 'roof' | 'helipad'; color?: string }
export type Prop = Vec & {
  kind: 'palm' | 'lamp' | 'yacht' | 'crane' | 'bench' | 'planter' | 'awning' | 'tree' | 'umbrella' | 'car' | 'antenna'
  color?: string
  scale?: number
  rotation?: number
}
export type WorldLevel = {
  id: string
  name: string
  size: { w: number; d: number }
  spawn: Vec
  informant: Vec
  walkable: Rect[]
  ground: Ground[]
  blocks: Block[]
  props: Prop[]
  theme: 'coast' | 'downtown' | 'marina' | 'neighborhood' | 'nightlife' | 'docks' | 'wetland' | 'estate' | 'facility' | 'rooftop'
  sky: string
  haze: string
  base: string
  accent: string
  light: string
  water?: string
  objective: string
  landmark: string
  camera?: { distance: number; height: number }
  ambience: 'ocean' | 'city' | 'industrial' | 'wetland' | 'wind'
  station: 'sunset' | 'midnight' | 'neon'
}
export type Pose = Vec & { heading: number; moving: boolean }
export type Renderer = { resize(width: number, height: number): void; draw(pose: Pose, time: number, delta: number): void; dispose(): void }

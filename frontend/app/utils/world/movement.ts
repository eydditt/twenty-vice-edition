import type { Pose, Prop, Rect, Vec, WorldLevel } from './types.ts'

export const PLAYER_RADIUS = .42
export const TALK_RADIUS = 2.65
export const STEP = 1 / 120
export const WALK_SPEED = 5.6
const diagonals = Math.SQRT1_2
const samples = [[0,0], [1,0], [-1,0], [0,1], [0,-1],
  [diagonals,diagonals], [diagonals,-diagonals], [-diagonals,diagonals], [-diagonals,-diagonals]] as const

const within = (x: number, z: number, area: Rect) => Math.abs(x - area.x) <= area.w / 2 && Math.abs(z - area.z) <= area.d / 2
const clamp = (value: number, limit: number) => Math.min(limit, Math.max(-limit, value))

const cachedObstacles = new WeakMap<WorldLevel, readonly Rect[]>()

export function propFootprint(prop: Prop): Rect | null {
  if (prop.kind !== 'car' && prop.kind !== 'crane') return null
  const scale = prop.scale ?? 1
  const width = (prop.kind === 'car' ? 1.18 : .55) * scale
  const length = (prop.kind === 'car' ? 2.4 : .55) * scale
  const sine = Math.abs(Math.sin(prop.rotation ?? 0))
  const cosine = Math.abs(Math.cos(prop.rotation ?? 0))
  return { x: prop.x, z: prop.z, w: width * cosine + length * sine, d: width * sine + length * cosine }
}

export function collisionObstacles(level: WorldLevel) {
  const cached = cachedObstacles.get(level)
  if (cached) return cached
  const obstacles = [...level.blocks, ...level.props.flatMap(prop => {
    const footprint = propFootprint(prop)
    return footprint ? [footprint] : []
  })]
  cachedObstacles.set(level, obstacles)
  return obstacles
}

export function walkable(level: WorldLevel, x: number, z: number) {
  if (Math.abs(x) + PLAYER_RADIUS > level.size.w / 2 || Math.abs(z) + PLAYER_RADIUS > level.size.d / 2) return false
  if (!samples.every(([a, b]) => level.walkable.some(area => within(x + a * PLAYER_RADIUS, z + b * PLAYER_RADIUS, area)))) return false
  if (Math.hypot(x - level.informant.x, z - level.informant.z) < .9) return false
  return collisionObstacles(level).every(block => {
    const dx = x - block.x
    const dz = z - block.z
    return Math.hypot(dx - clamp(dx, block.w / 2), dz - clamp(dz, block.d / 2)) >= PLAYER_RADIUS
  })
}

export const keyMoves: Readonly<Record<string, Vec>> = {
  w: { x: 0, z: -1 }, arrowup: { x: 0, z: -1 },
  s: { x: 0, z: 1 }, arrowdown: { x: 0, z: 1 },
  a: { x: -1, z: 0 }, arrowleft: { x: -1, z: 0 },
  d: { x: 1, z: 0 }, arrowright: { x: 1, z: 0 },
}

export function inputVector(keys: Iterable<string>): Vec {
  let x = 0
  let z = 0
  const directions = new Set<Vec>()
  for (const key of keys) {
    const value = key.toLowerCase()
    const motion = Object.hasOwn(keyMoves, value) ? keyMoves[value] : undefined
    if (!motion) continue
    const same = [...directions].some(direction => direction.x === motion.x && direction.z === motion.z)
    if (!same) directions.add(motion)
  }
  for (const direction of directions) { x += direction.x; z += direction.z }
  const scale = Math.max(1, Math.hypot(x, z))
  return { x: x / scale, z: z / scale }
}

export function canTalk(level: WorldLevel, pose: Vec) {
  return Math.hypot(pose.x - level.informant.x, pose.z - level.informant.z) <= TALK_RADIUS
}

export function allowWorldKey(key: string, tag: string, editable = false, inDialog = false) {
  if (editable || inDialog || ['INPUT', 'TEXTAREA', 'SELECT', 'OPTION'].includes(tag)) return false
  const value = key.toLowerCase()
  return Object.hasOwn(keyMoves, value) || ['x', 'z', 'f', 'escape'].includes(value)
}

export function createSimulation(level: WorldLevel, restored?: Vec) {
  const start = restored && walkable(level, restored.x, restored.z) ? restored : level.spawn
  const pose: Pose = { ...start, heading: Math.atan2(level.informant.x - start.x, level.informant.z - start.z), moving: false }
  let remaining = 0
  let steps = 0
  function advance(seconds: number, input: Vec, paused = false) {
    if (paused) { pose.moving = false; remaining = 0; return 0 }
    remaining += Math.min(.08, Math.max(0, seconds))
    const x = pose.x
    const z = pose.z
    if (input.x || input.z) {
      const target = Math.atan2(input.x, input.z)
      const turn = Math.atan2(Math.sin(target - pose.heading), Math.cos(target - pose.heading))
      pose.heading += turn * Math.min(1, seconds * 13)
    }
    for (; remaining + 1e-10 >= STEP; remaining -= STEP) {
      const nx = pose.x + input.x * WALK_SPEED * STEP
      const nz = pose.z + input.z * WALK_SPEED * STEP
      if (walkable(level, nx, pose.z)) pose.x = nx
      if (walkable(level, pose.x, nz)) pose.z = nz
    }
    const distance = Math.hypot(pose.x - x, pose.z - z)
    if (distance > 0) pose.moving = true
    else if (!input.x && !input.z || seconds >= STEP) pose.moving = false
    steps += distance
    if (steps < 1.45) return 0
    steps %= 1.45
    return 1
  }
  function reset() { Object.assign(pose, { ...level.spawn, moving: false }); remaining = 0; steps = 0 }
  return { pose, advance, reset }
}

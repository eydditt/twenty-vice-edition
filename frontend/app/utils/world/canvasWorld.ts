import type { Ground, Pose, Renderer, WorldLevel } from './types.ts'
import { propFootprint, TALK_RADIUS } from './movement.ts'

const terrain: Record<Ground['kind'], string> = {
  road: '#231d32', walk: '#ba9298', wood: '#9b7061', garden: '#3e7162', roof: '#584a60', helipad: '#4d4359',
}
const propColors = { palm: '#437b61', tree: '#447868', lamp: '#ffd196', yacht: '#eee5db', crane: '#d99566' }

export function createCanvasWorld(canvas: HTMLCanvasElement, level: WorldLevel): Renderer {
  const context = canvas.getContext('2d', { alpha: false })
  if (!context) throw new Error('Canvas 2D is unavailable.')
  const ground = document.createElement('canvas')
  const cacheContext = ground.getContext('2d')
  if (!cacheContext) throw new Error('Canvas 2D is unavailable.')
  const cache: CanvasRenderingContext2D = cacheContext
  let scale = 1
  let left = 0
  let top = 0

  function resize(width: number, height: number) {
    const ratio = Math.min(1.6, devicePixelRatio || 1, Math.sqrt(2_000_000 / (Math.max(1, width * height))))
    canvas.width = ground.width = Math.max(1, Math.round(width * ratio))
    canvas.height = ground.height = Math.max(1, Math.round(height * ratio))
    scale = Math.min(canvas.width / (level.size.w + 5), canvas.height / (level.size.d + 5))
    left = canvas.width / 2
    top = canvas.height / 2
    cache.setTransform(1, 0, 0, 1, 0, 0)
    const background = cache.createLinearGradient(0, 0, 0, canvas.height)
    background.addColorStop(0, '#1c1831')
    background.addColorStop(1, '#0e1428')
    cache.fillStyle = background
    cache.fillRect(0, 0, canvas.width, canvas.height)
    cache.setTransform(scale, 0, 0, scale, left, top)
    cache.fillStyle = level.water ?? level.base
    cache.fillRect(-level.size.w / 2, -level.size.d / 2, level.size.w, level.size.d)
    if (level.water) {
      cache.strokeStyle = '#b2e5ed40'
      cache.lineWidth = .09
      for (let z = -level.size.d / 2 + 1; z < level.size.d / 2; z += 1.3) {
        cache.beginPath()
        cache.moveTo(-level.size.w / 2, z)
        cache.lineTo(level.size.w / 2, z)
        cache.stroke()
      }
    }
    for (const area of level.walkable) {
      cache.fillStyle = level.base
      cache.fillRect(area.x - area.w / 2, area.z - area.d / 2, area.w, area.d)
    }
    for (const tile of level.ground) {
      cache.fillStyle = tile.color ?? terrain[tile.kind]
      cache.fillRect(tile.x - tile.w / 2, tile.z - tile.d / 2, tile.w, tile.d)
      if (tile.kind === 'wood' || tile.kind === 'walk' || tile.kind === 'road') {
        cache.save()
        cache.beginPath()
        cache.rect(tile.x - tile.w / 2, tile.z - tile.d / 2, tile.w, tile.d)
        cache.clip()
        cache.strokeStyle = tile.kind === 'road' ? '#ffd69675' : '#18102438'
        cache.lineWidth = .07
        for (let z = -tile.d / 2 + .2; z < tile.d / 2; z += tile.kind === 'road' ? 3 : .63) {
          cache.beginPath()
          cache.moveTo(tile.kind === 'road' ? tile.x : tile.x - tile.w / 2, tile.z + z)
          cache.lineTo(tile.kind === 'road' ? tile.x : tile.x + tile.w / 2, tile.z + z + (tile.kind === 'road' ? 1.4 : 0))
          cache.stroke()
        }
        cache.restore()
      }
    }
    for (const block of level.blocks) {
      const x = block.x - block.w / 2
      const z = block.z - block.d / 2
      cache.fillStyle = '#140c2969'
      cache.fillRect(x + .35, z + .6, block.w, block.d)
      cache.fillStyle = block.color
      cache.fillRect(x, z, block.w, block.d)
      cache.strokeStyle = '#f8e4f394'
      cache.lineWidth = .12
      cache.strokeRect(x, z, block.w, block.d)
      cache.fillStyle = '#301d4774'
      cache.fillRect(x + .22, z + .22, Math.max(0, block.w - .44), Math.max(0, block.d - .44))
    }
    for (const prop of level.props) {
      cache.fillStyle = prop.color ?? propColors[prop.kind as keyof typeof propColors] ?? level.accent
      const footprint = propFootprint(prop)
      if (footprint) {
        cache.fillRect(footprint.x - footprint.w / 2, footprint.z - footprint.d / 2, footprint.w, footprint.d)
        continue
      }
      cache.beginPath()
      cache.arc(prop.x, prop.z, (prop.kind === 'palm' || prop.kind === 'tree' ? .58 : .31) * (prop.scale ?? 1), 0, Math.PI * 2)
      cache.fill()
    }
  }

  function draw(pose: Pose, time: number) {
    if (!context) return
    context.setTransform(1, 0, 0, 1, 0, 0)
    context.drawImage(ground, 0, 0)
    context.setTransform(scale, 0, 0, scale, left, top)
    const { informant } = level
    context.strokeStyle = '#60faffbd'
    context.lineWidth = .13
    context.beginPath()
    context.arc(informant.x, informant.z, TALK_RADIUS, 0, Math.PI * 2)
    context.stroke()
    context.fillStyle = '#affff6'
    context.beginPath()
    context.arc(informant.x, informant.z, .63, 0, Math.PI * 2)
    context.fill()
    context.save()
    context.translate(pose.x, pose.z)
    context.rotate(-pose.heading)
    context.fillStyle = '#21132c'
    context.beginPath()
    context.ellipse(0, .17, .72, .62, 0, 0, Math.PI * 2)
    context.fill()
    context.fillStyle = '#ff829e'
    const stride = pose.moving ? Math.sin(time * 12) * .18 : 0
    context.fillRect(-.31, -.39 + stride, .23, .41)
    context.fillRect(.08, -.39 - stride, .23, .41)
    context.fillStyle = '#ffdab6'
    context.beginPath()
    context.moveTo(0, .79)
    context.lineTo(-.45, -.12)
    context.lineTo(.45, -.12)
    context.closePath()
    context.fill()
    context.restore()
  }

  return { resize, draw, dispose() { ground.width = ground.height = 1 } }
}

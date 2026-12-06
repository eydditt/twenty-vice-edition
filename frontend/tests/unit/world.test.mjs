import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { levelById, levels } from '../../app/utils/world/levels.ts'
import { allowWorldKey, canTalk, collisionObstacles, createSimulation, inputVector, walkable } from '../../app/utils/world/movement.ts'

const ocean = levels['ocean-drive']

test('the ten manifest IDs match the authoritative districts and all layouts are distinct', () => {
  const backend = readFileSync(new URL('../../../backend/districts.py', import.meta.url), 'utf8')
  const ids = [...backend.matchAll(/District\("([^"]+)"/g)].map(match => match[1])
  assert.equal(ids.length, 10)
  assert.deepEqual(Object.keys(levels), ids)
  assert.equal(new Set(Object.values(levels).map(level => JSON.stringify(level.walkable))).size, 10)
  assert.equal(levelById('missing'), undefined)
  assert.equal(levelById('constructor'), undefined)
})

for (const level of Object.values(levels)) {
  test(level.name + ' has a valid spawn, solid obstacles and a reachable Informant', () => {
    const { spawn, informant } = level
    assert(walkable(level, spawn.x, spawn.z))
    assert(!canTalk(level, spawn))
    assert(walkable({ ...level, informant: { x: 1000, z: 1000 } }, informant.x, informant.z))
    assert(collisionObstacles(level).every(block => !walkable(level, block.x, block.z)))
    const queue = [spawn]
    const seen = new Set([spawn.x + ',' + spawn.z])
    const step = .75
    let reachable = false
    for (let i = 0; i < queue.length; i++) {
      const point = queue[i]
      if (canTalk(level, point)) { reachable = true; break }
      for (const [x, z] of [[step,0], [-step,0], [0,step], [0,-step]]) {
        const nx = point.x + x
        const nz = point.z + z
        const key = nx + ',' + nz
        if (!seen.has(key) && walkable(level, nx, nz) && walkable(level, point.x + x / 2, point.z + z / 2)) {
          seen.add(key)
          queue.push({ x: nx, z: nz })
        }
      }
    }
    assert(reachable)
  })
}

test('WASD and arrow aliases match, opposites cancel and diagonals normalize', () => {
  assert.deepEqual(inputVector(['w', 'ArrowUp']), inputVector(['w']))
  assert.deepEqual(inputVector(['a', 'ArrowRight']), { x: 0, z: 0 })
  assert.equal(Math.hypot(...Object.values(inputVector(['W', 'D']))), 1)
})

test('fixed stepping is stable across frame rates and paused movement clears accumulation', () => {
  const slow = createSimulation(ocean)
  const fast = createSimulation(ocean)
  for (let n = 0; n < 30; n++) slow.advance(1 / 30, inputVector(['w']))
  for (let n = 0; n < 120; n++) fast.advance(1 / 120, inputVector(['ArrowUp']))
  assert(Math.abs(slow.pose.z - fast.pose.z) < 1e-8)
  const frozen = { ...fast.pose }
  fast.advance(5, inputVector(['d']), true)
  assert.equal(fast.pose.x, frozen.x)
  assert.equal(fast.pose.z, frozen.z)
  assert.equal(fast.pose.moving, false)
  fast.advance(50, inputVector(['d']))
  assert(fast.pose.x - frozen.x < .5)
})

test('collision stops at the coast and restores invalid saved positions to spawn', () => {
  const sim = createSimulation(ocean, { x: 100, z: 100 })
  assert.deepEqual({ x: sim.pose.x, z: sim.pose.z }, ocean.spawn)
  for (let n = 0; n < 300; n++) sim.advance(.04, inputVector(['d']))
  assert(walkable(ocean, sim.pose.x, sim.pose.z))
  assert(!walkable(ocean, sim.pose.x + .15, sim.pose.z))
})

test('world shortcuts yield to typing and dialogs', () => {
  for (const key of ['x', 'z', 'f', 'w', 'ArrowDown']) {
    assert(allowWorldKey(key, 'DIV'))
    assert(!allowWorldKey(key, 'INPUT'))
    assert(!allowWorldKey(key, 'TEXTAREA'))
    assert(!allowWorldKey(key, 'SELECT'))
    assert(!allowWorldKey(key, 'DIV', true))
    assert(!allowWorldKey(key, 'DIV', false, true))
  }
})

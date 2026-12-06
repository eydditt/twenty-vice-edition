<script setup lang="ts">
import type { Pose, Renderer, WorldLevel } from '~/utils/world/types'
import { allowWorldKey, canTalk, collisionObstacles, createSimulation, inputVector, keyMoves } from '~/utils/world/movement'
import { createCanvasWorld } from '~/utils/world/canvasWorld'
import { qualityLevels } from '~/utils/preferences'

const props = defineProps<{ level: WorldLevel; paused: boolean; storage: string }>()
const emit = defineEmits<{ nearby: [value: boolean] }>()
const { settings, reduced } = usePreferences()
const sound = useSound()
const stage = ref<HTMLElement>()
const webgl = ref<HTMLCanvasElement>()
const canvas = ref<HTMLCanvasElement>()
const kind = ref<'3d' | 'canvas' | ''>('')
const error = ref('')
const radar = ref(true)
const keys = new Set<string>()
const touches = new Map<number, string>()
const arrows = [
  { name: 'Move north', key: 'w', symbol: '↑' }, { name: 'Move west', key: 'a', symbol: '←' },
  { name: 'Move south', key: 's', symbol: '↓' }, { name: 'Move east', key: 'd', symbol: '→' },
]
let simulation = createSimulation(props.level)
const pose = shallowRef<Pose>({ ...simulation.pose })
let renderer: Renderer | undefined
let observer: ResizeObserver | undefined
let generation = 0
let frame = 0
let previous = 0
let elapsed = 0
let lastUpdate = 0
let lastSave = 0
let dirty = true
let wasNear = false
let disposed = false

function focus() { stage.value?.focus({ preventScroll: true }) }
function persist() {
  try { sessionStorage.setItem(props.storage, JSON.stringify({ x: simulation.pose.x, z: simulation.pose.z })) } catch {}
}
function clear() { keys.clear(); touches.clear() }
function publish() {
  pose.value = { ...simulation.pose }
  const near = canTalk(props.level, simulation.pose)
  if (near !== wasNear) { wasNear = near; emit('nearby', near) }
}
function reset() {
  clear()
  simulation.reset()
  persist()
  publish()
  dirty = true
  focus()
}
defineExpose({ focus, reset })

function resize() {
  if (!stage.value || !renderer) return
  renderer.resize(stage.value.clientWidth, stage.value.clientHeight)
  dirty = true
}
function useCanvas() {
  ++generation
  renderer?.dispose()
  renderer = undefined
  kind.value = ''
  try {
    if (!canvas.value) return
    renderer = createCanvasWorld(canvas.value, props.level)
    kind.value = 'canvas'
    error.value = ''
    resize()
  } catch { error.value = 'The district renderer could not start.' }
}
async function startRenderer() {
  const revision = ++generation
  renderer?.dispose()
  renderer = undefined
  kind.value = ''
  error.value = ''
  if (settings.value.quality === 'Low' || !settings.value.depth) { useCanvas(); return }
  try {
    const { createThreeWorld } = await import('~/utils/world/threeWorld')
    if (revision !== generation || disposed || !webgl.value) return
    const prefs = settings.value
    renderer = createThreeWorld(webgl.value, props.level, {
      ...qualityLevels[prefs.quality], reduced: reduced.value,
      animate: prefs.animate, camera: prefs.camera, particles: prefs.particles,
    })
    kind.value = '3d'
    resize()
  } catch {
    if (revision === generation && !disposed) useCanvas()
  }
}
function tick(stamp: number) {
  frame = requestAnimationFrame(tick)
  const delta = previous ? Math.min(.08, (stamp - previous) / 1000) : 0
  previous = stamp
  if (document.hidden || !renderer) return
  if (!props.paused) {
    if (!reduced.value) elapsed += delta
    const steps = simulation.advance(delta, inputVector([...keys, ...touches.values()]))
    if (steps) sound.play('footstep')
    if (stamp - lastUpdate > 65) { publish(); lastUpdate = stamp }
    if (simulation.pose.moving && stamp - lastSave > 350) { persist(); lastSave = stamp }
    dirty = true
  }
  if (dirty) {
    try { renderer.draw(simulation.pose, elapsed, delta) }
    catch {
      if (kind.value === '3d') { useCanvas(); return }
      renderer.dispose()
      renderer = undefined
      error.value = 'The district renderer stopped. Retry to recover your position.'
    }
    dirty = false
  }
}
function allowed(event: KeyboardEvent) {
  const target = event.target instanceof HTMLElement ? event.target : null
  return !event.altKey && !event.ctrlKey && !event.metaKey
    && allowWorldKey(event.key, target?.tagName ?? '', Boolean(target?.isContentEditable), Boolean(target?.closest('dialog[open], [role=dialog]')))
}
function keyDown(event: KeyboardEvent) {
  const key = event.key.toLowerCase()
  if (props.paused || !Object.hasOwn(keyMoves, key) || !allowed(event)) return
  event.preventDefault()
  keys.add(key)
}
function keyUp(event: KeyboardEvent) { keys.delete(event.key.toLowerCase()) }
function press(event: PointerEvent, direction: string) {
  if (props.paused) return
  const button = event.currentTarget as HTMLElement
  button.setPointerCapture(event.pointerId)
  touches.set(event.pointerId, direction)
}
function release(event: PointerEvent) { touches.delete(event.pointerId) }
function visibility() { clear(); previous = 0 }
function focusChanged(event: FocusEvent) {
  const target = event.target instanceof HTMLElement ? event.target : null
  if (target && !allowWorldKey('w', target.tagName, target.isContentEditable, Boolean(target.closest('dialog[open], [role=dialog]')))) clear()
}
watch(() => props.paused, value => {
  if (value) { clear(); simulation.advance(0, { x: 0, z: 0 }, true); persist(); dirty = true }
})
watch(() => [settings.value.quality, settings.value.depth, settings.value.animate, settings.value.camera,
  settings.value.particles, reduced.value], () => { if (stage.value) void startRenderer() })
onMounted(() => {
  try {
    const saved = JSON.parse(sessionStorage.getItem(props.storage) ?? 'null')
    if (saved && Number.isFinite(saved.x) && Number.isFinite(saved.z)) simulation = createSimulation(props.level, saved)
  } catch {}
  publish()
  observer = new ResizeObserver(resize)
  if (stage.value) observer.observe(stage.value)
  window.addEventListener('keydown', keyDown)
  window.addEventListener('keyup', keyUp)
  window.addEventListener('blur', clear)
  document.addEventListener('visibilitychange', visibility)
  document.addEventListener('focusin', focusChanged)
  frame = requestAnimationFrame(tick)
  void startRenderer()
})
onBeforeUnmount(() => {
  disposed = true
  ++generation
  persist()
  clear()
  cancelAnimationFrame(frame)
  observer?.disconnect()
  renderer?.dispose()
  window.removeEventListener('keydown', keyDown)
  window.removeEventListener('keyup', keyUp)
  window.removeEventListener('blur', clear)
  document.removeEventListener('visibilitychange', visibility)
  document.removeEventListener('focusin', focusChanged)
})
</script>

<template>
  <div ref="stage" class="world-view" :data-renderer="kind" tabindex="0" :aria-label="level.name + ' playable district'">
    <canvas v-show="kind === '3d'" ref="webgl" class="world-canvas" aria-hidden="true" @webglcontextlost.prevent="useCanvas" />
    <canvas v-show="kind === 'canvas'" ref="canvas" class="world-canvas" aria-hidden="true" />
    <div v-if="error || !kind" class="world-load">
      <StatusPanel :error="Boolean(error)" :loading="!error" :message="error || 'Loading district…'">
        <button v-if="error" class="text-link" type="button" @click="startRenderer">Retry renderer</button>
      </StatusPanel>
    </div>
    <div v-if="!paused && kind" class="world-radar">
      <button class="text-link" type="button" :aria-expanded="radar" aria-controls="district-radar" @click="radar = !radar">{{ radar ? 'Hide map' : 'Show map' }}</button>
      <svg v-show="radar" id="district-radar" :viewBox="[-level.size.w / 2 - 1, -level.size.d / 2 - 1, level.size.w + 2, level.size.d + 2].join(' ')" role="img" aria-label="District minimap with agent and Informant markers">
        <rect v-for="(area, i) in level.walkable" :key="'walk' + i" :x="area.x - area.w / 2" :y="area.z - area.d / 2" :width="area.w" :height="area.d" fill="#514267" />
        <rect v-for="(block, i) in collisionObstacles(level)" :key="'block' + i" :x="block.x - block.w / 2" :y="block.z - block.d / 2" :width="block.w" :height="block.d" fill="#241c36" stroke="#877594" stroke-width=".2" />
        <circle :cx="level.informant.x" :cy="level.informant.z" r="2.65" stroke="#74ffee" stroke-width=".32" fill="#57ddbb33" />
        <circle :cx="level.informant.x" :cy="level.informant.z" r=".72" fill="#a9fff1" />
        <path :transform="'translate(' + pose.x + ' ' + pose.z + ') rotate(' + (-pose.heading * 180 / Math.PI) + ')'" d="M 0 1.7 L 1 -1 L 0 -.64 L -1 -1 Z" fill="#ffc18f" stroke="#180f25" stroke-width=".22" />
      </svg>
      <span v-if="radar" class="radar-legend"><i /> Informant</span>
    </div>
    <div v-if="!paused && kind" class="world-touch" role="group" aria-label="Touch movement">
      <button v-for="arrow in arrows" :key="arrow.key" type="button" :class="'world-key-' + arrow.key" :aria-label="arrow.name"
        @pointerdown.prevent="press($event, arrow.key)" @pointerup="release" @pointercancel="release" @lostpointercapture="release"
        @keydown.space.prevent="keys.add(arrow.key)" @keyup.space.prevent="keys.delete(arrow.key)">{{ arrow.symbol }}</button>
    </div>
  </div>
</template>

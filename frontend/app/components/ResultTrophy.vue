<script setup lang="ts">
import { Trophy } from 'lucide-vue-next'
const props = defineProps<{ animate: boolean }>()
const { settings, reduced } = usePreferences()
const canvas = ref<HTMLCanvasElement>()
const live = ref(false)
let cleanup: (() => void) | undefined
let version = 0
const enabled = computed(() => props.animate && settings.value.depth && settings.value.quality !== 'Low' && !reduced.value)

watch(enabled, async value => {
  const ticket = ++version
  cleanup?.()
  live.value = false
  if (!value) return
  try {
    const T = await import('three')
    if (ticket !== version || !canvas.value) return
    const renderer = new T.WebGLRenderer({ canvas: canvas.value, alpha: true, antialias: true, powerPreference: 'low-power' })
    renderer.setSize(112, 112, false)
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5))
    const scene = new T.Scene()
    const camera = new T.PerspectiveCamera(36, 1, 0.1, 20)
    camera.position.set(0, 0.56, 3.25)
    camera.lookAt(0, 0.05, 0)
    const cup = new T.Group()
    scene.add(cup)
    const gold = new T.MeshStandardMaterial({ color: '#ffba38', roughness: 0.29, metalness: 0.48 })
    const trim = new T.MeshStandardMaterial({ color: '#fff0b0', roughness: 0.37, metalness: 0.39 })
    const add = (geometry: import('three').BufferGeometry, material: import('three').Material, x: number, y: number) => {
      const mesh = new T.Mesh(geometry, material)
      mesh.position.set(x, y, 0)
      cup.add(mesh)
      return mesh
    }
    add(new T.LatheGeometry([[0, .17], [.17, .17], [.3, .26], [.44, .49], [.49, .72], [.45, .72], [.39, .52], [.27, .31], [0, .24]].map(([x, y]) => new T.Vector2(x, y)), 36), gold, 0, 0)
    add(new T.CylinderGeometry(.09, .13, .42, 32), gold, 0, -.04)
    add(new T.CylinderGeometry(.25, .35, .12, 40), trim, 0, -.28)
    add(new T.CylinderGeometry(.36, .4, .13, 40), gold, 0, -.39)
    for (const side of [-1, 1]) {
      const handle = add(new T.TorusGeometry(.17, .045, 10, 24), trim, side * .467, .52)
      handle.scale.y = 1.15
    }
    scene.add(new T.HemisphereLight('#fff2af', '#ad591e', 3))
    const key = new T.DirectionalLight('#fff6d1', 4)
    key.position.set(2, 3, 3)
    scene.add(key)
    cleanup = () => {
      renderer.setAnimationLoop(null)
      cup.children.forEach(part => { if (part instanceof T.Mesh) part.geometry.dispose() })
      gold.dispose()
      trim.dispose()
      renderer.dispose()
    }
    renderer.setAnimationLoop(time => {
      cup.rotation.y = time * .0014
      renderer.render(scene, camera)
    })
    live.value = true
  } catch { cleanup?.(); live.value = false }
}, { immediate: true, flush: 'post' })
onBeforeUnmount(() => { ++version; cleanup?.() })
</script>

<template>
  <div class="result-badge" aria-hidden="true">
    <Trophy v-if="!live" :size="65" />
    <canvas v-if="enabled" ref="canvas" v-show="live" @webglcontextlost.prevent="cleanup?.(); live = false" />
  </div>
</template>

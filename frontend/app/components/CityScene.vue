<script setup lang="ts">
import { qualityLevels } from '~/utils/preferences'

const { settings, reduced } = usePreferences()
const canvas = ref<HTMLCanvasElement>()
const live = ref(false)
let controller: { dispose(): void } | undefined
let revision = 0
let stop: (() => void) | undefined

function fallback() {
  ++revision
  live.value = false
  controller?.dispose()
  controller = undefined
}

onMounted(() => {
  stop = watch(() => [settings.value.quality, settings.value.depth, settings.value.animate,
    settings.value.camera, settings.value.particles, reduced.value], async () => {
    fallback()
    if (!settings.value.depth || settings.value.quality === 'Low') return
    const current = revision
    try {
      await nextTick()
      const { createViceCity } = await import('~/utils/viceCity')
      if (!canvas.value || current !== revision) return
      const options = settings.value
      controller = createViceCity(canvas.value, {
        ...qualityLevels[options.quality],
        particles: options.particles && !reduced.value,
        animate: options.animate && !reduced.value,
        camera: options.camera && !reduced.value,
      })
      live.value = true
    } catch { live.value = false }
  }, { immediate: true })
})
onBeforeUnmount(() => { stop?.(); fallback() })
</script>

<template><div class="vice-city" aria-hidden="true"><canvas ref="canvas" :class="{ 'vice-city--live': live }" /></div></template>

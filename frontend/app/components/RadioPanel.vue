<script setup lang="ts">
import { Radio, Volume2, VolumeX } from 'lucide-vue-next'
import { stations } from '~/utils/preferences'
const { settings, reduced } = usePreferences()
const sound = useSound()
const bars = ref<number[]>([])
const samples = new Uint8Array(16)
let frame = 0
onMounted(() => watch(() => sound.playing.value && !reduced.value, (active, _, onCleanup) => {
  cancelAnimationFrame(frame)
  bars.value = []
  if (!active) return
  const sample = () => {
    sound.spectrum(samples)
    bars.value = Array.from(samples.slice(1, 9), value => 0.12 + 0.88 * value / 255)
    frame = requestAnimationFrame(sample)
  }
  frame = requestAnimationFrame(sample)
  onCleanup(() => cancelAnimationFrame(frame))
}, { immediate: true }))
onBeforeUnmount(() => cancelAnimationFrame(frame))
</script>

<template>
  <section class="glass radio-panel" aria-label="Vice FM">
    <div class="radio-heading">
      <h2><Radio :size="20" /> Vice FM</h2>
      <span v-if="sound.playing.value" class="radio-bars" aria-hidden="true"><i v-for="(bar, n) in bars" :key="n" :style="{ transform: 'scaleY(' + bar + ')' }" /></span>
      <button class="btn btn-quiet" type="button" @click="sound.toggle">
        <Volume2 v-if="sound.enabled.value && !settings.mute" :size="16" /><VolumeX v-else :size="16" />
        {{ !sound.enabled.value ? 'Enable audio' : settings.mute ? 'Unmute' : 'Mute' }}
      </button>
    </div>
    <label class="field"><span>Radio station</span><select v-model="settings.station">
      <option v-for="station in stations" :key="station.id" :value="station.id">{{ station.name }} · {{ station.mood }}</option>
    </select></label>
    <p class="field-hint" aria-live="polite">{{ sound.playing.value ? 'On air' : 'Off air' }}</p>
  </section>
</template>

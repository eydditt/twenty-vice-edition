<script setup lang="ts">
import { Crosshair, Lightbulb, Target } from 'lucide-vue-next'
const { player } = useSession()
const { reduced } = usePreferences()
const sound = useSound()
const intro = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
function finishIntro() {
  intro.value = false
  clearTimeout(timer)
}
async function enableRadio() {
  await sound.unlock()
  sound.play('intro')
}
onMounted(() => {
  try {
    if (sessionStorage.getItem('vice:intro')) return
    sessionStorage.setItem('vice:intro', 'seen')
  } catch {}
  if (reduced.value || matchMedia('(prefers-reduced-motion: reduce)').matches) return
  intro.value = true
  timer = setTimeout(finishIntro, 2100)
})
watch(reduced, value => { if (value) finishIntro() })
onBeforeUnmount(finishIntro)
useSeoMeta({ title: 'TWENTY: Vice Edition · 20 Questions. One Secret.' })
</script>

<template>
  <section class="city-hero">
    <div class="city-art" aria-hidden="true" />
    <CityScene />
    <div class="city-content">
      <div class="city-copy">
        <p class="eyebrow"><span class="live-dot" /> A NEON NOIR GUESSING GAME</p>
        <h1 aria-label="TWENTY: Vice Edition"><BrandMark large /></h1>
        <p class="city-tagline">20 Questions. <strong>One Secret.</strong></p>
        <p class="city-summary">The Informant knows the answer. Ask the right questions, follow the clues, and make your guess before your moves run out.</p>
        <div class="action-row">
          <NuxtLink :to="player ? '/menu' : '/login'" class="btn btn-primary" @click="finishIntro"><Crosshair :size="21" /> Enter the City</NuxtLink>
          <NuxtLink to="/how-to-play" class="btn btn-secondary">How to play</NuxtLink>
          <button v-if="!sound.enabled.value" class="btn btn-quiet" type="button" @click="enableRadio">Enable Vice FM</button>
        </div>
      </div>
    </div>
    <div class="city-hud">
      <div><Crosshair :size="23" /><span><strong>20 moves</strong><small>Ask or guess</small></span></div>
      <div><Lightbulb :size="23" /><span><strong>One hint</strong><small>Unlocks after 10 moves</small></span></div>
      <div><Target :size="23" /><span><strong>One secret</strong><small>Make your guess count</small></span></div>
    </div>
    <div v-if="intro" class="city-intro" @keydown.esc="finishIntro">
      <p>VICE CITY · AFTER DARK</p>
      <button class="btn btn-secondary" type="button" @click="finishIntro">Skip intro</button>
    </div>
  </section>
</template>

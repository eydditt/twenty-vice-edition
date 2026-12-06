<script setup lang="ts">
import { defaults, qualityLevels } from '~/utils/preferences'
useSeoMeta({ title: 'Settings · TWENTY' })
const { settings, systemReduced, restore } = usePreferences()
const installed = useInstalled().status
const options = [
  ['depth', '3D effects'], ['animate', 'Animated environment'], ['camera', 'Camera movement'],
  ['particles', 'Particle effects'], ['reduced', 'Reduce motion'],
] as const
</script>

<template>
  <section class="page-shell">
    <PageHeading title="Settings" subtitle="Adjust visuals and audio for this device." />
    <NuxtLink v-if="installed" to="/setup" class="btn btn-secondary">OpenAI and password recovery</NuxtLink>
    <div class="settings-grid">
      <section class="glass settings-panel">
        <h2>Graphics</h2>
        <label class="field"><span>Graphics quality</span><select v-model="settings.quality"><option v-for="(_, quality) in qualityLevels" :key="quality">{{ quality }}</option></select></label>
        <p class="field-hint">Low uses illustrated scenery. Higher presets increase 3D detail and resolution.</p>
        <label v-for="[key, label] in options" :key="key" class="settings-option"><input v-model="settings[key]" type="checkbox"> {{ label }}</label>
        <p v-if="systemReduced" class="field-hint">Your operating system requests reduced motion.</p>
      </section>
      <div class="settings-audio">
        <RadioPanel />
        <section class="glass settings-panel">
          <h2>Audio</h2>
          <label class="settings-option"><input v-model="settings.mute" type="checkbox"> Master mute</label>
          <label class="settings-option"><input v-model="settings.music" type="checkbox"> Background music</label>
          <label class="field"><span>Music volume · {{ Math.round(settings.musicVolume * 100) }}%</span><input v-model.number="settings.musicVolume" type="range" min="0" max="1" step=".01"></label>
          <label class="field"><span>Effects volume · {{ Math.round(settings.effectsVolume * 100) }}%</span><input v-model.number="settings.effectsVolume" type="range" min="0" max="1" step=".01"></label>
        </section>
      </div>
    </div>
    <button class="btn btn-secondary" type="button" :disabled="JSON.stringify(settings) === JSON.stringify(defaults)" @click="restore">Restore Defaults</button>
  </section>
</template>

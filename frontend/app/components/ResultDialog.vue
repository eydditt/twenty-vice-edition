<script setup lang="ts">
import { Crosshair, House, Trophy, X } from 'lucide-vue-next'
import type { Game, Stats } from '~/types/api'
const props = defineProps<{ game: Game; open: boolean; busy: boolean; celebrate: boolean; stats: Stats | null; actionLabel?: string }>()
const { reduced, settings } = usePreferences()
const emit = defineEmits<{ close: []; again: []; celebrated: [] }>()
const dialog = ref<HTMLDialogElement>()
const title = ref<HTMLElement>()
const canvas = ref<HTMLCanvasElement>()
const animated = ref(false)
let previousFocus: HTMLElement | null = null
let resetConfetti: (() => void) | undefined
onBeforeUnmount(() => resetConfetti?.())
watch([reduced, () => settings.value.particles], ([motion, particles]) => {
  if (motion || !particles) resetConfetti?.()
})
watch(() => props.open, async (open) => {
  await nextTick()
  if (open && dialog.value && !dialog.value.open) {
    previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    animated.value = props.celebrate
    dialog.value.showModal()
    title.value?.focus()
    if (props.celebrate) {
      emit('celebrated')
      if (props.game.status === 'won' && !reduced.value && settings.value.particles && canvas.value) {
        void import('canvas-confetti').then(({ default: confetti }) => {
          if (dialog.value?.open && canvas.value && !reduced.value && settings.value.particles) {
            const burst = confetti.create(canvas.value, { resize: true })
            resetConfetti = burst.reset
            for (const [x, angle] of [[.04, 73], [.96, 107]] as const) {
              void burst({
                particleCount: 41, angle, spread: 38, startVelocity: 27, origin: { x, y: .78 },
                colors: ['#FFF2AA', '#FFB94F', '#FF8F4C', '#FF6CA8'], disableForReducedMotion: true,
              })
            }
          }
        }).catch(() => {})
      }
    }
  } else if (!open && dialog.value?.open) {
    dialog.value.close()
  }
}, { immediate: true })
function closed() {
  resetConfetti?.()
  animated.value = false
  emit('close')
  if (previousFocus?.isConnected && !previousFocus.matches(':disabled')) previousFocus.focus()
  else document.getElementById('mission-result')?.focus()
}
</script>

<template>
  <dialog ref="dialog" class="result-dialog" :class="{ defeat: game.status === 'lost', animated }" aria-labelledby="result-title" @close="closed">
    <canvas ref="canvas" class="result-confetti" aria-hidden="true" />
    <div class="result-body">
      <button class="icon-button dialog-close" aria-label="Close results" @click="dialog?.close()"><X :size="24" /></button>
      <ResultTrophy v-if="game.status === 'won'" :animate="open && animated" />
      <Crosshair v-else :size="45" class="result-icon" aria-hidden="true" />
      <h2 id="result-title" ref="title" tabindex="-1">{{ game.status === 'won' ? 'MISSION PASSED' : 'MISSION FAILED' }}</h2>
      <p v-if="game.status === 'won'" class="respect">RESPECT +</p>
      <p class="answer-label">The secret was <strong>{{ game.answer }}</strong></p>
      <p class="result-count">{{ game.moves_used }} moves used · {{ game.remaining_moves }} remaining</p>
      <p v-if="game.status === 'won' && stats" class="result-count">Career wins {{ stats.wins }} · Completed {{ stats.completed_games }}</p>
      <p v-if="game.status === 'lost'" class="result-count">Start with broad questions, then narrow down the possibilities.</p>
      <div class="action-row">
        <button class="btn btn-primary" :disabled="busy" @click="emit('again')">{{ busy ? 'Synchronizing…' : actionLabel ?? (game.status === 'won' ? 'Play again' : 'Try again') }}</button>
        <NuxtLink to="/menu" class="btn btn-secondary"><House :size="18" /> Main menu</NuxtLink>
        <NuxtLink v-if="game.status === 'won'" to="/leaderboard" class="btn btn-quiet"><Trophy :size="18" /> Leaderboard</NuxtLink>
      </div>
      <slot />
    </div>
  </dialog>
</template>

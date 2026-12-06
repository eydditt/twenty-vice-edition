<script setup lang="ts">
import { ArrowRight, Trophy } from 'lucide-vue-next'
import type { Campaign } from '~/types/api'
import { gameDate } from '~/utils/game'
const props = defineProps<{ campaign: Pick<Campaign, 'completion_title' | 'completed_at' | 'completed_count' | 'total_levels'>; fresh: boolean }>()
const { stats, refreshStats } = useSession()
const { reduced } = usePreferences()
const animated = ref(props.fresh && !reduced.value)
let timer: ReturnType<typeof setTimeout> | undefined
onMounted(() => {
  void refreshStats().catch(() => {})
  if (animated.value) timer = setTimeout(() => { animated.value = false }, 5000)
})
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <section class="campaign-finale" :class="{ 'finale--animated': animated }" aria-labelledby="finale-title">
    <div class="city-art" aria-hidden="true" />
    <CityScene v-if="animated" />
    <div class="finale-content">
      <ResultTrophy :animate="animated" />
      <p class="eyebrow">CAMPAIGN COMPLETE</p>
      <h1 id="finale-title">{{ campaign.completion_title }}</h1>
      <p class="finale-tagline">Ten districts. Ten mysteries. One legend.</p>
      <p>{{ campaign.completed_count }} / {{ campaign.total_levels }} districts completed</p>
      <time v-if="campaign.completed_at" :datetime="campaign.completed_at">{{ gameDate(campaign.completed_at) }}</time>
      <p v-if="stats" class="field-hint">Career wins {{ stats.wins }} · {{ stats.completed_games }} completed games</p>
      <div class="action-row">
        <button v-if="animated" class="btn btn-quiet" @click="animated = false">Skip cinematic</button>
        <NuxtLink to="/menu" class="btn btn-primary">Main menu <ArrowRight :size="18" /></NuxtLink>
        <NuxtLink to="/leaderboard" class="btn btn-secondary"><Trophy :size="17" /> Leaderboard</NuxtLink>
        <NuxtLink to="/campaign/progress" class="btn btn-quiet">View Campaign Progress</NuxtLink>
      </div>
    </div>
  </section>
</template>

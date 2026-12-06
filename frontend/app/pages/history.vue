<script setup lang="ts">
import { Crosshair, History, RefreshCw } from 'lucide-vue-next'
import { categoryInfo, modeName } from '~/utils/mission'
import type { Game, Page } from '~/types/api'
import { friendlyError } from '~/utils/api-errors'
import { gameDate } from '~/utils/game'

definePageMeta({ middleware: 'auth' })
useSeoMeta({ title: 'Game history · TWENTY' })
const { request } = useApi()
const page = ref<Page<Game>>()
const loading = ref(true)
const error = ref('')
async function load(offset = 0) {
  loading.value = true
  error.value = ''
  try { page.value = await request<Page<Game>>('/games/history', { query: { limit: 10, offset } }) }
  catch (err) { error.value = friendlyError(err) }
  finally { loading.value = false }
}
onMounted(() => load())
</script>

<template>
  <section class="page-shell">
    <div class="heading-row">
      <PageHeading eyebrow="MISSION RECORDS" title="Game history" subtitle="Resume an unfinished mission or revisit a result." />
      <button class="btn btn-quiet" :disabled="loading" @click="load()"><RefreshCw :size="18" /> Refresh</button>
    </div>
    <StatusPanel v-if="error" :message="error" error />
    <StatusPanel v-if="loading" message="Loading your missions…" loading />
    <div v-if="page && !page.items.length && !loading" class="glass empty-page"><History :size="39" /><h2>No missions yet</h2><p>Start a game and your progress will appear here.</p><NuxtLink class="btn btn-primary" to="/menu"><Crosshair :size="18" /> Game menu</NuxtLink></div>
    <div v-if="page?.items.length" class="history-list">
      <article v-for="game in page.items" :key="game.id" class="glass history-row" :class="game.status">
        <div class="history-main"><h2><component :is="categoryInfo(game.category).icon" :size="21" /> {{ game.category }}</h2><time :datetime="game.created_at">{{ gameDate(game.created_at) }}</time><p class="field-hint">{{ modeName(game.mode) }}</p></div>
        <span class="status-pill" :class="game.status">{{ game.status === 'playing' ? 'Mission in progress' : game.status === 'won' ? 'Mission passed' : 'Mission failed' }}</span>
        <div><span class="secondary-label">Moves used</span><strong>{{ game.moves_used }} / {{ game.max_moves }}</strong></div>
        <div><span class="secondary-label">Revealed answer</span><strong>{{ game.answer ?? '—' }}</strong></div>
        <NuxtLink class="btn btn-secondary" :to="'/game/' + game.id">{{ game.status === 'playing' ? 'Continue' : 'View result' }}</NuxtLink>
      </article>
    </div>
    <Pager v-if="page && (page.offset || page.has_more)" :limit="page.limit" :offset="page.offset" :more="page.has_more" :busy="loading" @change="load" />
  </section>
</template>

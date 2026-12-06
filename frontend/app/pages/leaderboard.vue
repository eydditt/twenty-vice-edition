<script setup lang="ts">
import { Crown, Medal, RefreshCw, Trophy } from 'lucide-vue-next'
import type { Rankings } from '~/types/api'
import { friendlyError } from '~/utils/api-errors'

definePageMeta({ middleware: 'auth' })
useSeoMeta({ title: 'Vice Legends · TWENTY' })
const { request, player } = useApi()
const board = ref<Rankings>()
const podium = ref<Rankings['items']>([])
const loading = ref(true)
const error = ref('')
const limit = 12

async function load(offset = 0) {
  loading.value = true
  error.value = ''
  try {
    board.value = await request<Rankings>('/leaderboard', { query: { limit, offset } })
    if (!offset) podium.value = board.value.items.slice(0, 3)
  } catch (err) { error.value = friendlyError(err) }
  finally { loading.value = false }
}
onMounted(() => load())
</script>

<template>
  <section class="page-shell">
    <div class="heading-row">
      <PageHeading eyebrow="THE CITY’S TOP PLAYERS" title="Vice Legends" subtitle="Ranked by wins, then fewest moves on average in winning games." />
      <button class="btn btn-quiet" :disabled="loading" @click="load(0)"><RefreshCw :size="18" /> Refresh</button>
    </div>
    <StatusPanel v-if="error" :message="error" error />
    <StatusPanel v-if="loading" message="Loading rankings…" loading />
    <div v-if="podium.length" class="podium" aria-label="Top three players">
      <article v-for="entry in podium" :key="entry.player_id" class="glass podium-card" :class="['rank-' + entry.rank, { 'is-player': entry.player_id === player?.id }]">
        <span class="podium-medal" aria-hidden="true"><Crown v-if="entry.rank === 1" :size="30" /><Medal v-else :size="30" /></span>
        <span class="podium-rank">#{{ entry.rank }}</span>
        <h2>{{ entry.username }}</h2>
        <p>{{ entry.wins }} {{ entry.wins === 1 ? 'win' : 'wins' }}</p>
      </article>
    </div>
    <div v-if="board" class="glass ranking">
      <div class="panel-head"><h2><Trophy :size="21" /> City rankings</h2><span v-if="board.player_rank">Your rank #{{ board.player_rank }}</span></div>
      <p v-if="!board.items.length" class="panel-empty">{{ board.offset ? 'No players on this page.' : 'No completed games yet. Finish a mission to join the rankings.' }}</p>
      <table v-else class="rank-table">
        <caption class="sr-only">Current leaderboard standings</caption>
        <thead><tr><th scope="col">Rank</th><th scope="col">Player</th><th scope="col">Wins</th><th scope="col">Losses</th><th scope="col">Completed</th><th scope="col">Win rate</th><th scope="col">Avg. win moves</th><th scope="col">Best win</th></tr></thead>
        <tbody>
          <tr v-for="entry in board.items" :key="entry.player_id" :class="{ 'is-player': entry.player_id === player?.id }">
            <td data-label="Rank">#{{ entry.rank }}</td>
            <th scope="row" data-label="Player">{{ entry.username }} <span v-if="entry.player_id === player?.id" class="you-tag">You</span></th>
            <td data-label="Wins">{{ entry.wins }}</td><td data-label="Losses">{{ entry.losses }}</td>
            <td data-label="Completed">{{ entry.completed_games }}</td><td data-label="Win rate">{{ entry.win_rate }}%</td>
            <td data-label="Avg. win moves">{{ entry.average_winning_moves ?? '—' }}</td><td data-label="Best win">{{ entry.best_win_moves ?? '—' }}</td>
          </tr>
        </tbody>
      </table>
      <Pager v-if="board.offset || board.has_more" :limit="board.limit" :offset="board.offset" :more="board.has_more" :busy="loading" @change="load" />
    </div>
  </section>
</template>

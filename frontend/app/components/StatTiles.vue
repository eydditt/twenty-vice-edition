<script setup lang="ts">
import type { Stats } from '~/types/api'
defineProps<{ stats: Stats; compact?: boolean }>()
</script>

<template>
  <dl v-if="compact" class="stat-tiles stat-tiles--compact">
    <div><dt>Wins</dt><dd>{{ stats.wins }}</dd></div>
    <div><dt>Win rate</dt><dd>{{ stats.win_rate }}%</dd></div>
    <div><dt>Best win</dt><dd>{{ stats.best_win_moves ?? '—' }}</dd></div>
  </dl>
  <dl v-else class="stat-tiles">
    <div><dt>Completed</dt><dd>{{ stats.completed_games }}</dd></div>
    <div><dt>Wins</dt><dd>{{ stats.wins }}</dd></div>
    <div><dt>Losses</dt><dd>{{ stats.losses }}</dd></div>
    <div><dt>Win rate</dt><dd>{{ stats.win_rate }}%</dd></div>
    <div><dt>Best win</dt><dd>{{ stats.best_win_moves ?? '—' }}<small v-if="stats.best_win_moves"> moves</small></dd></div>
    <div><dt>Avg. winning moves</dt><dd>{{ stats.average_winning_moves ?? '—' }}</dd></div>
  </dl>
</template>

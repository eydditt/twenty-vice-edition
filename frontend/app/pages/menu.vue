<script setup lang="ts">
import { BookOpen, Crosshair, History, LogOut, MapPinned, Play, Radio, Settings, Trophy, UserRound } from 'lucide-vue-next'
import type { Game, Mode, Rankings } from '~/types/api'
import { AI_HOST_REQUIREMENTS, friendlyError } from '~/utils/api-errors'
import { modeName } from '~/utils/mission'

definePageMeta({ middleware: 'auth' })
useSeoMeta({ title: 'Game menu · TWENTY' })
const { player, stats, refreshStats, logout, request } = useSession()
const launcher = useGameLaunch()
const sound = useSound()
const { campaign, load: loadCampaign, pending: campaignPending, error: campaignError } = useCampaign()
const saved = ref<Game | null>(null)
const loading = ref(true)
const starting = ref(false)
const signingOut = ref(false)
const { aiAvailable } = useInstalled()
const mode = ref<Mode>(aiAvailable.value ? 'ai' : 'practice')
watch(aiAvailable, (available) => { if (!available) mode.value = 'practice' })
const rank = ref<number | null>(null)
const error = ref('')
const links = [
  { path: '/leaderboard', title: 'Leaderboard', icon: Trophy, caption: 'See who runs the city' },
  { path: '/history', title: 'Game history', icon: History, caption: 'Revisit your missions' },
  { path: '/profile', title: 'Player profile', icon: UserRound, caption: 'Stats and account settings' },
  { path: '/how-to-play', title: 'How to play', icon: BookOpen, caption: 'Learn the rules' },
  { path: '/settings', title: 'Settings', icon: Settings, caption: 'Graphics and audio controls' },
]

async function load() {
  loading.value = true
  error.value = ''
  const results = await Promise.allSettled([launcher.unfinished(), refreshStats(), request<Rankings>('/leaderboard', { query: { limit: 1 } })] as const)
  const games = results[0]
  if (games?.status === 'fulfilled') saved.value = games.value
  if (results[2].status === 'fulfilled') rank.value = results[2].value.player_rank
  const failure = results.find(result => result.status === 'rejected')
  if (failure?.status === 'rejected') error.value = friendlyError(failure.reason)
  loading.value = false
}
onMounted(() => { void load(); void loadCampaign() })

async function start() {
  if (starting.value) return
  starting.value = true
  sound.play('start')
  error.value = ''
  try {
    const game = await launcher.start(mode.value)
    await navigateTo('/game/' + game.id)
  } catch (err) { error.value = friendlyError(err) }
  finally { starting.value = false }
}

async function signOut() {
  signingOut.value = true
  try { await logout() }
  catch (err) { error.value = friendlyError(err) }
  finally { signingOut.value = false }
}
</script>

<template>
  <section class="page-shell menu-shell">
    <PageHeading eyebrow="GAME MENU" :title="`Welcome, ${player?.username ?? 'player'}`" subtitle="Start a new mission or pick up where you left off." />
    <StatusPanel v-if="error" :message="error" error><button class="text-link" @click="load">Refresh menu</button></StatusPanel>
    <article class="glass campaign-menu-card">
      <div class="campaign-menu-crest" aria-hidden="true"><MapPinned :size="38" /></div>
      <div class="campaign-menu-info">
        <p class="eyebrow cyan">TEN DISTRICTS. TEN MYSTERIES. ONE LEGEND.</p>
        <h2>Vice City Campaign</h2>
        <p v-if="campaign">
          {{ campaign.status === 'completed' ? campaign.completion_title : campaign.current_district?.name + ' · Level ' + campaign.current_level }}
          · {{ campaign.completed_count }}/{{ campaign.total_levels }} districts complete
          <template v-if="campaign.active_mission_mode"> · {{ modeName(campaign.active_mission_mode) }}</template>
        </p>
        <p v-else-if="campaignPending">Loading campaign…</p>
        <p v-else-if="campaignError">{{ campaignError }} <button class="text-link" @click="loadCampaign">Retry</button></p>
      </div>
      <div class="action-row">
        <NuxtLink class="btn btn-primary" to="/campaign">{{ campaign?.status === 'completed' ? 'View Finale' : campaign?.revision || campaign?.active_mission_id ? 'Continue Campaign' : 'Start Campaign' }}</NuxtLink>
        <NuxtLink class="btn btn-secondary" to="/campaign/progress">District Progress</NuxtLink>
      </div>
    </article>
    <div class="menu-columns">
      <article class="glass launch-panel">
        <div class="launch-art" aria-hidden="true" />
        <CityScene />
        <div class="launch-copy">
          <div class="eyebrow cyan"><Radio :size="17" /> QUICK PLAY</div>
          <h2>The Unknown</h2>
          <p>Twenty moves. Ask, guess, or take the hint.</p>
          <fieldset class="mode-select">
            <legend>Game mode</legend>
            <label :class="{ selected: mode === 'ai' }"><input v-model="mode" type="radio" value="ai" :disabled="!aiAvailable"><span>AI Host</span><small>{{ aiAvailable ? 'Live model' : 'Setup required' }}</small></label>
            <label :class="{ selected: mode === 'practice' }"><input v-model="mode" type="radio" value="practice"><span>Practice Mode</span><small>Offline rules</small></label>
          </fieldset>
          <p class="mode-help">{{ mode === 'ai' ? 'GPT-6 Luna understands natural-language questions. Internet and configured API access are required. Usage may incur a cost.' : 'The built-in catalog answers offline with no API cost. Unsupported questions may be unclear.' }}</p>
          <p v-if="!aiAvailable" class="field-hint">{{ AI_HOST_REQUIREMENTS }} <NuxtLink class="text-link" to="/setup">Configure AI Host</NuxtLink></p>
          <div class="action-row">
            <button class="btn btn-primary" :disabled="starting" @click="start"><Crosshair :size="21" /> {{ starting ? 'Starting…' : 'New Game' }}</button>
            <NuxtLink v-if="saved" :to="'/game/' + saved.id" class="btn btn-secondary" @click="sound.play('select')"><Play :size="17" /> Continue Game</NuxtLink>
            <button v-else class="btn btn-secondary" disabled><Play :size="17" /> Continue Game</button>
          </div>
          <p class="field-hint">{{ loading ? 'Checking for an unfinished game…' : saved ? `${saved.category} · ${modeName(saved.mode)} · ${saved.remaining_moves} moves left. New games keep your previous progress.` : 'No unfinished game to resume.' }}</p>
        </div>
      </article>
      <aside class="menu-sidebar">
        <div class="glass menu-stats">
          <h2>Player stats</h2>
          <p v-if="rank !== null" class="field-hint">City rank #{{ rank }}</p>
          <StatTiles v-if="stats" :stats="stats" compact />
          <p v-else>{{ loading ? 'Loading stats…' : 'Stats unavailable.' }}</p>
        </div>
        <nav class="menu-links" aria-label="Game menu links">
          <NuxtLink v-for="item in links" :key="item.path" :to="item.path" class="glass menu-link" @pointerenter="sound.play('hover')" @click="sound.play('select')">
            <component :is="item.icon" :size="21" aria-hidden="true" />
            <span><strong>{{ item.title }}</strong><small>{{ item.caption }}</small></span>
          </NuxtLink>
        </nav>
        <RadioPanel />
        <div class="menu-tools">
          <button class="btn btn-quiet" :disabled="signingOut" @click="signOut"><LogOut :size="18" /> {{ signingOut ? 'Signing out…' : 'Log out' }}</button>
        </div>
      </aside>
    </div>
  </section>
</template>

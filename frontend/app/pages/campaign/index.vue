<script setup lang="ts">
import { ArrowRight, Crosshair, Maximize, Minimize, Pause, Radio, RotateCcw, Volume2, VolumeX } from 'lucide-vue-next'
import type { Game, Mode } from '~/types/api'
import type { WorldLevel } from '~/utils/world/types'
import { levelById } from '~/utils/world/levels'
import { allowWorldKey } from '~/utils/world/movement'
import { modeName } from '~/utils/mission'
import { stations } from '~/utils/preferences'
import { AI_HOST_REQUIREMENTS } from '~/utils/api-errors'

definePageMeta({ middleware: 'auth' })
useSeoMeta({ title: 'Vice City Campaign · TWENTY' })
const route = useRoute()
const { player } = useSession()
const { settings } = usePreferences()
const sound = useSound()
const { campaign, pending, error, load, startMission, failureStatus } = useCampaign()
const { aiAvailable } = useInstalled()
const mode = ref<Mode>(route.query.mode === 'practice' || !aiAvailable.value ? 'practice' : 'ai')
watch(aiAvailable, (available) => { if (!available) mode.value = 'practice' })
const shell = ref<HTMLElement>()
const world = ref<{ focus(): void; reset(): void }>()
const pauseDialog = ref<HTMLDialogElement>()
const talk = ref<HTMLButtonElement>()
const level = shallowRef<WorldLevel>()
const nearby = ref(false)
const paused = ref(false)
const full = ref(false)
const fullAvailable = ref(false)
const hudOpen = ref(false)
const hudGame = shallowRef<Game>()
const result = shallowRef<Game>()
const complete = ref(false)
const fresh = ref(false)
const message = ref('')
const transitioning = ref(false)
const shownMode = computed(() => campaign.value?.active_mission_mode ?? mode.value)
const station = computed(() => stations.find(item => item.id === settings.value.station)?.name)
const label = computed(() => result.value?.status === 'won'
  ? result.value.campaign?.level === 10 ? 'View Finale' : 'Continue to Next District'
  : 'Return to District')
const positionKey = computed(() => 'vice:walk:' + player.value?.id + ':' + campaign.value?.id + ':' + level.value?.id)
watch([level, paused, hudOpen, transitioning, sound.enabled], ([district, menu, conversation, changing, audio], _, cleanup) => {
  if (!district || menu || conversation || changing || !audio) return
  const stop = sound.ambience(district.ambience)
  if (stop) cleanup(stop)
})

function selectDistrict() {
  complete.value = campaign.value?.status === 'completed'
  const district = campaign.value?.current_district
  if (!district) { level.value = undefined; return }
  const selected = levelById(district.id)
  if (!selected) {
    level.value = undefined
    message.value = 'This district is not available in this build. Return to the campaign map and try again.'
    return
  }
  if (level.value?.id !== selected.id) nearby.value = false
  level.value = selected
}
async function refresh() {
  message.value = ''
  if (await load()) selectDistrict()
}
async function begin() {
  if (!nearby.value || pending.value || paused.value || hudOpen.value || transitioning.value || !level.value) return
  if (result.value) { hudOpen.value = true; return }
  message.value = ''
  const mission = await startMission(mode.value)
  if (!mission) {
    if (failureStatus.value === 409) {
      await refresh()
      message.value = 'Campaign state refreshed. Approach the Informant and try again.'
    }
    return
  }
  if (mission.game.campaign?.district_id !== level.value.id) {
    await refresh()
    return
  }
  sound.play('connect')
  if (hudGame.value?.id !== mission.game.id) hudGame.value = mission.game
  hudOpen.value = true
  await nextTick()
  shell.value?.querySelector<HTMLElement>('.world-conversation .mission-top button')?.focus({ preventScroll: true })
}
function leave() {
  hudOpen.value = false
  void nextTick(() => {
    if (nearby.value && talk.value) talk.value.focus({ preventScroll: true })
    else world.value?.focus()
  })
}
function terminal(game: Game) {
  result.value = game
  void load()
}
async function advance() {
  if (!result.value || pending.value || transitioning.value) return
  const updated = await load()
  if (!updated) { message.value = 'Your result is saved. Retry campaign synchronization to continue.'; return }
  const finished = result.value
  const oldDistrict = level.value?.id
  fresh.value = updated.status === 'completed' && finished.status === 'won' && finished.campaign?.level === updated.total_levels
  hudOpen.value = false
  hudGame.value = undefined
  result.value = undefined
  message.value = ''
  transitioning.value = updated.status !== 'completed' && updated.current_district?.id !== oldDistrict
  selectDistrict()
  if (fresh.value) sound.play('finale')
  else if (transitioning.value) sound.play('arrival')
  await nextTick()
  if (finished.status === 'lost' && !transitioning.value) world.value?.reset()
  if (!transitioning.value) world.value?.focus()
}
function enterDistrict() {
  transitioning.value = false
  nextTick(() => world.value?.focus())
}
function setPause(value: boolean) {
  paused.value = value
  if (value && pauseDialog.value && !pauseDialog.value.open) pauseDialog.value.showModal()
  if (!value && pauseDialog.value?.open) pauseDialog.value.close()
  if (!value) void nextTick(() => world.value?.focus())
}
function trackFull() { full.value = document.fullscreenElement === shell.value }
async function toggleFull() {
  if (!shell.value || !fullAvailable.value) return
  try {
    if (document.fullscreenElement === shell.value) await document.exitFullscreen()
    else await shell.value.requestFullscreen()
  } catch { message.value = 'Fullscreen is unavailable in this browser.' }
}
function keyboard(event: KeyboardEvent) {
  if (event.repeat || event.ctrlKey || event.altKey || event.metaKey) return
  const target = event.target instanceof HTMLElement ? event.target : null
  if (!allowWorldKey(event.key, target?.tagName ?? '', Boolean(target?.isContentEditable), Boolean(target?.closest('dialog[open], [role=dialog]')))) return
  if (!level.value || complete.value) return
  const key = event.key.toLowerCase()
  if (key === 'x' && !hudOpen.value) { event.preventDefault(); void begin() }
  if (key === 'z' && hudOpen.value) { event.preventDefault(); leave() }
  if (key === 'f' && fullAvailable.value) { event.preventDefault(); void toggleFull() }
  if (key === 'escape' && !full.value) {
    event.preventDefault()
    if (hudOpen.value) leave()
    else if (!transitioning.value) setPause(!paused.value)
  }
}
onMounted(() => {
  fullAvailable.value = Boolean(document.fullscreenEnabled && shell.value?.requestFullscreen)
  window.addEventListener('keydown', keyboard)
  document.addEventListener('fullscreenchange', trackFull)
  void refresh()
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', keyboard)
  document.removeEventListener('fullscreenchange', trackFull)
})
</script>

<template>
  <div ref="shell" class="campaign-shell">
    <FinalScene v-if="complete && campaign" :campaign="campaign" :fresh="fresh" />
    <template v-else-if="level && campaign">
      <header class="world-banner" :inert="hudOpen || paused || transitioning">
        <div class="world-title"><span class="eyebrow cyan">DISTRICT {{ campaign.districts.find(d => d.id === level?.id)?.level }} / {{ campaign.total_levels }}</span><h1>{{ level.name }}</h1><p>{{ result ? 'Mission resolved' : nearby ? 'Informant in range' : level.objective }}</p></div>
        <div class="world-actions">
          <NuxtLink to="/campaign/progress" class="btn btn-secondary world-progress-link">{{ campaign.completed_count }}/{{ campaign.total_levels }} districts</NuxtLink>
          <button class="btn btn-quiet" type="button" :aria-label="sound.enabled.value && !settings.mute ? 'Mute Vice FM' : 'Enable Vice FM'" @click="sound.toggle()"><Volume2 v-if="sound.enabled.value && !settings.mute" :size="18" /><VolumeX v-else :size="18" /><span>{{ station }}</span></button>
          <button v-if="fullAvailable" class="icon-button" type="button" :aria-label="full ? 'Exit fullscreen' : 'Fullscreen'" @click="toggleFull"><Minimize v-if="full" :size="19" /><Maximize v-else :size="19" /></button>
          <button class="icon-button" type="button" aria-label="Pause exploration" @click="setPause(true)"><Pause :size="19" /></button>
        </div>
      </header>
      <div class="world-screen">
        <WorldScene ref="world" :key="level.id" :level="level" :storage="positionKey" :paused="paused || hudOpen || pending || transitioning" :inert="hudOpen || paused || transitioning" @nearby="nearby = $event" />
        <div v-if="!hudOpen && !paused && !transitioning" class="world-command">
          <div v-if="!result" class="world-mode">
            <span v-if="campaign.active_mission_mode"><Radio :size="16" /> {{ modeName(shownMode) }} · Saved mission</span>
            <label v-else>Mission mode <select v-model="mode" aria-label="Mission mode"><option value="ai" :disabled="!aiAvailable">AI Host</option><option value="practice">Practice Mode</option></select></label>
            <small v-if="!aiAvailable">{{ AI_HOST_REQUIREMENTS }} <NuxtLink class="text-link" to="/setup">Configure AI Host</NuxtLink></small>
            <small v-if="!campaign.active_mission_mode && mode === 'ai'">AI questions and hints may incur API costs.</small>
          </div>
          <div class="world-talk">
            <span>{{ result ? 'Campaign result' : nearby ? 'PRESS X TO TALK' : 'Locate the Informant' }}</span>
            <button v-if="result" class="btn btn-primary" :disabled="pending" @click="advance">{{ label }} <ArrowRight :size="18" /></button>
            <button v-else ref="talk" class="btn btn-primary" type="button" :disabled="!nearby || pending" @click="begin"><Crosshair :size="18" /> {{ pending ? 'Connecting…' : 'Talk' }}</button>
          </div>
        </div>
        <div v-if="hudGame" class="world-conversation" v-show="hudOpen" aria-label="Informant conversation">
          <MissionHud :key="hudGame.id" :id="hudGame.id" :seed="hudGame" embedded :visible="hudOpen" :advance-label="label"
            :advance-busy="Boolean(result && pending)" :advance-error="message" @leave="leave" @advance="advance" @terminal="terminal" />
          <StatusPanel v-if="message && hudOpen" class="world-hud-error" :message="message" error><button class="text-link" @click="advance">Retry synchronization</button></StatusPanel>
        </div>
        <div v-if="transitioning" class="district-arrival">
          <p class="eyebrow">DISTRICT UNLOCKED</p><h2>{{ level.name }}</h2>
          <button class="btn btn-primary" @click="enterDistrict">Enter District <ArrowRight :size="19" /></button>
        </div>
        <StatusPanel v-if="!hudOpen && (message || error)" class="world-message" :message="message || error" error>
          <button v-if="result" class="text-link" @click="advance">Retry synchronization</button>
          <button v-else class="text-link" @click="refresh">Refresh campaign</button>
        </StatusPanel>
      </div>
      <footer class="world-footer" :inert="hudOpen || paused || transitioning">
        <span><kbd>WASD</kbd> / <kbd>↑↓←→</kbd> Walk <kbd>X</kbd> Talk <kbd>Z</kbd> Leave <kbd>F</kbd> Fullscreen</span>
        <button class="text-link" @click="world?.reset()"><RotateCcw :size="15" /> Return to spawn</button>
      </footer>
      <dialog ref="pauseDialog" class="result-dialog world-pause" aria-labelledby="pause-title" @close="setPause(false)">
        <div class="result-body">
          <h2 id="pause-title">Exploration paused</h2>
          <p>WASD or arrow keys to walk. X to talk, Z to leave, F for fullscreen.</p>
          <div class="action-row"><button class="btn btn-primary" autofocus @click="setPause(false)">Resume</button><NuxtLink class="btn btn-secondary" to="/settings">Audio and graphics</NuxtLink><NuxtLink class="btn btn-quiet" to="/menu">Main menu</NuxtLink></div>
        </div>
      </dialog>
    </template>
    <section v-else class="page-shell">
      <PageHeading title="Vice City Campaign" />
      <StatusPanel :loading="pending" :error="Boolean(error || message)" :message="message || error || 'Connecting to campaign…'">
        <button v-if="error || message" class="text-link" @click="refresh">Retry</button>
      </StatusPanel>
      <NuxtLink class="text-link" to="/menu">Main menu</NuxtLink>
    </section>
  </div>
</template>

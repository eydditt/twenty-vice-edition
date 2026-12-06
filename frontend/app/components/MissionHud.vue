<script setup lang="ts">
import { ArrowDown, ArrowLeft, CircleHelp, Crosshair, Lightbulb, Radio, RefreshCw, Target } from 'lucide-vue-next'
import type { Action, Game, Move } from '~/types/api'
import { AI_HOST_REQUIREMENTS, ApiError, friendlyError } from '~/utils/api-errors'
import { historyKind, newerGame } from '~/utils/game'
import { categoryInfo, modeName, nearLatest } from '~/utils/mission'

const props = withDefaults(defineProps<{
  id: string; embedded?: boolean; visible?: boolean; seed?: Game; advanceLabel?: string; advanceBusy?: boolean; advanceError?: string
}>(), { visible: true })
const emit = defineEmits<{ leave: []; terminal: [game: Game]; advance: [] }>()
const id = props.id
const session = useSession()
const sound = useSound()
const launcher = useGameLaunch()
const { aiAvailable } = useInstalled()
const game = ref<Game | null>(props.seed ?? null)
const loading = ref(true)
const busy = ref(false)
const starting = ref(false)
const interrupted = ref(false)
const error = ref('')
const resultError = ref('')
const text = ref('')
const pending = ref<Move | null>(null)
const dialog = ref(false)
const celebration = ref(false)
const resultStats = ref<import('~/types/api').Stats | null>(null)
const thread = ref<HTMLElement>()
const following = ref(true)
const unseen = ref(false)
const input = ref<HTMLInputElement>()
let thinking: ReturnType<typeof setTimeout> | undefined
let active = true
let threadSize: ResizeObserver | undefined
watch(thread, node => {
  threadSize?.disconnect()
  if (!node) return
  threadSize = new ResizeObserver(() => { if (following.value) void scrollThread() })
  threadSize.observe(node)
})
onBeforeUnmount(() => {
  threadSize?.disconnect()
  clearTimeout(thinking)
  active = false
})
const storageKey = computed(() => `vice:pending:${session.player.value?.id}:${id}`)
const count = computed(() => [...text.value].length)
const disabled = computed(() => busy.value || Boolean(pending.value) || game.value?.status !== 'playing')
const aiBlocked = computed(() => game.value?.mode === 'ai' && !aiAvailable.value)
const category = computed(() => categoryInfo(game.value?.category ?? ''))
const remaining = computed(() => game.value?.status === 'playing' ? game.value.remaining_moves : 20)
watch(remaining, value => { sound.tension.value = value <= 1 ? 2 : value <= 5 ? 1 : 0 })
onBeforeUnmount(() => { sound.tension.value = 0 })
const labels: Record<string, string> = {
  question: 'Your question', guess: 'Your guess', request: 'Hint requested', yes: 'Informant · Yes',
  no: 'Informant · No', sometimes: 'Informant · Sometimes', unclear: 'Informant · Unclear', hint: 'Informant · Hint', system: 'Mission update',
}

function storeMove(move: Move | null) {
  pending.value = move
  try {
    if (move) sessionStorage.setItem(storageKey.value, JSON.stringify(move))
    else sessionStorage.removeItem(storageKey.value)
  } catch {}
}

async function scrollThread() {
  await nextTick()
  if (following.value && thread.value) thread.value.scrollTop = thread.value.scrollHeight
}

function trackThread() {
  if (!thread.value) return
  following.value = nearLatest(thread.value)
  if (following.value) unseen.value = false
}
function latest() {
  following.value = true
  unseen.value = false
  void scrollThread()
}
function insertExample() {
  text.value = category.value.question
  input.value?.focus()
}
watch([() => game.value?.history.length, busy], ([length], [before]) => {
  if (following.value) void scrollThread()
  else if (length !== before) unseen.value = true
})

function apply(candidate: Game, animate: boolean) {
  const previous = game.value
  const updated = newerGame(previous, candidate)
  game.value = updated
  if (previous?.status === 'playing' && updated.status !== 'playing') {
    if (animate && props.visible) {
      celebration.value = true
      dialog.value = true
      sound.play(updated.status === 'won' ? 'win' : 'loss')
    }
    emit('terminal', updated)
    void session.refreshStats().then(stats => { resultStats.value = stats }).catch(() => {})
  }
  if (animate && updated.status === 'playing' && (updated.remaining_moves === 5 || updated.remaining_moves === 1)
    && previous?.remaining_moves !== updated.remaining_moves) sound.play('warning')
  else if (animate && updated.status === 'playing' && !previous?.hint_available && updated.hint_available) sound.play('hintReady')
}

async function load(animate = false) {
  try {
    apply(await session.request<Game>('/games/' + id), animate)
    if (game.value?.status === 'won' && !resultStats.value && !animate) {
      void session.refreshStats().then(stats => { resultStats.value = stats }).catch(() => {})
    }
  }
  catch (err) { error.value = friendlyError(err, { 404: 'This game is unavailable or belongs to another player.' }) }
  finally { loading.value = false }
}

onMounted(async () => {
  try {
    const cached = JSON.parse(sessionStorage.getItem(storageKey.value) ?? 'null') as Move | null
    if (cached && ['ask', 'guess', 'hint'].includes(cached.action) && /^[a-f0-9-]{36}$/i.test(cached.submission_id)
      && (cached.action === 'hint' || typeof cached.text === 'string')) pending.value = cached
  } catch {}
  await load()
})
watch(() => props.visible, visible => {
  if (visible && !busy.value) void load()
  if (!visible) { dialog.value = false; celebration.value = false }
})

async function submit(action: Action, retry = false) {
  if (busy.value || !game.value) return
  if (!retry && disabled.value) return
  if (!retry && action !== 'guess' && aiBlocked.value) return
  const inputText = text.value.trim()
  if (!retry && action !== 'hint' && ([...inputText].length < 2 || [...inputText].length > 200)) {
    error.value = 'Enter between 2 and 200 characters.'
    input.value?.focus()
    return
  }
  const move = retry ? pending.value : { action, submission_id: crypto.randomUUID(), ...(action !== 'hint' ? { text: inputText } : {}) }
  if (!move) return
  error.value = ''
  interrupted.value = false
  busy.value = true
  sound.play(action === 'hint' ? 'hint' : action)
  thinking = setTimeout(() => sound.play('thinking'), 620)
  storeMove(move)
  try {
    const { action: kind, ...body } = move
    const candidate = await session.request<Game>(`/games/${id}/${kind}`, { method: 'POST', body })
    if (!active) return
    apply(candidate, true)
    if (candidate.status === 'playing' && ![1, 5, 10].includes(candidate.remaining_moves)) {
      const reply = candidate.history.at(-1)?.text
      sound.play(reply === 'yes' || reply === 'no' || reply === 'sometimes' || reply === 'unclear' ? reply : 'move')
    }
    if (kind !== 'hint') text.value = ''
    storeMove(null)
    if (retry) await load(true)
  } catch (err) {
    if (!active) return
    error.value = friendlyError(err)
    interrupted.value = err instanceof ApiError && [0, 502, 503].includes(err.status)
    if (err instanceof ApiError && [400, 401, 403, 404, 409, 422, 424].includes(err.status)) {
      storeMove(null)
      if (err.status === 409) await load()
    }
  } finally {
    clearTimeout(thinking)
    busy.value = false
  }
}

async function again() {
  if (!game.value || starting.value) return
  if (props.embedded) { emit('advance'); return }
  if (game.value.campaign) { await navigateTo('/campaign'); return }
  starting.value = true
  resultError.value = ''
  try { await navigateTo('/game/' + (await launcher.start(game.value.mode)).id) }
  catch (err) { resultError.value = friendlyError(err) }
  finally { starting.value = false }
}
</script>

<template>
  <section v-show="visible" class="page-shell game-shell" :class="{ 'mission-warning': remaining <= 5, 'mission-critical': remaining <= 1 }">
    <div class="mission-top">
      <button v-if="embedded" class="text-link" type="button" @click="emit('leave')"><ArrowLeft :size="17" /> Leave conversation <kbd>Z</kbd></button>
      <NuxtLink v-else :to="game?.campaign ? '/campaign' : '/menu'" class="text-link"><ArrowLeft :size="17" /> {{ game?.campaign ? 'Campaign' : 'Game menu' }}</NuxtLink>
      <span v-if="game" class="status-pill" :class="game.status">{{ game.status === 'playing' ? 'In progress' : game.status === 'won' ? 'Won' : 'Lost' }}</span>
    </div>
    <PageHeading eyebrow="MISSION" title="The Unknown" />
    <StatusPanel v-if="loading" loading message="Restoring your mission…" />
    <StatusPanel v-else-if="!game" error :message="error || 'This game could not be loaded.'"><button class="text-link" @click="error = ''; loading = true; load()">Try again</button></StatusPanel>
    <div v-if="game" class="mission-grid">
      <aside class="mission-sidebar">
        <div class="glass host-card">
          <figure class="host-portrait"><img src="/art/informant.svg" alt="" width="640" height="640"></figure>
          <div>
            <span class="eyebrow cyan"><Radio :size="16" /> {{ modeName(game.mode) }}</span><h2>The Informant</h2>
            <div class="host-signal" :class="{ transmitting: busy }">
              <span class="signal-wave" aria-hidden="true"><i v-for="n in 5" :key="n" :style="{ '--bar': n }" /></span>
              <span>{{ busy ? 'Transmitting' : interrupted ? 'Signal interrupted' : pending ? 'Awaiting confirmation' : game.status !== 'playing' ? 'Channel closed' : game.history.length ? 'Reply received' : 'Channel open' }}</span>
            </div>
          </div>
        </div>
        <div class="glass mission-budget">
          <div class="budget-title"><span>Moves remaining</span><strong>{{ game.remaining_moves }}<small> / {{ game.max_moves }}</small></strong></div>
          <div class="budget-bars" role="progressbar" aria-label="Moves remaining" :aria-valuenow="game.remaining_moves" :aria-valuemax="game.max_moves">
            <i v-for="n in game.max_moves" :key="n" :class="{ active: n <= game.remaining_moves }" />
          </div>
          <dl><div><dt>Category</dt><dd class="category-label"><component :is="category.icon" :size="17" />{{ game.category }}</dd></div><div><dt>Hint</dt><dd>{{ game.hint_used ? 'Used' : game.hint_available ? 'Available' : 'Unlocks at 10 moves' }}</dd></div></dl>
          <p v-if="remaining <= 5" class="budget-warning" role="status">{{ remaining === 1 ? 'Final move. A correct guess still wins.' : `${remaining} moves left. Make each one count.` }}</p>
        </div>
      </aside>
      <article class="glass conversation">
        <header class="conversation-head"><div><Radio :size="20" class="cyan" /><h2>Transmission log</h2></div><span>{{ game.moves_used }} / {{ game.max_moves }} moves used</span></header>
        <div class="thread-wrap">
        <div ref="thread" class="thread" tabindex="0" aria-label="Conversation history" role="log" aria-live="polite" @scroll.passive="trackThread">
          <div v-if="!game.history.length" class="empty-thread"><Radio :size="39" /><h3>Channel open</h3><p>Ask a yes-or-no question. The Informant can answer yes, no, sometimes, or unclear.</p><button v-if="category.question && !disabled" class="text-link" type="button" @click="insertExample">{{ category.question }}</button></div>
          <div v-for="(line, index) in game.history" :key="index" class="line" :class="['line--' + historyKind(game.history, index), { 'line--player': line.who === 'you' }]">
            <span>{{ labels[historyKind(game.history, index)] }}</span><p v-if="!['yes', 'no', 'sometimes', 'unclear', 'request'].includes(historyKind(game.history, index))">{{ line.text }}</p>
          </div>
          <p v-if="busy" class="host-wait" role="status"><span class="live-dot" /> Waiting for the Informant…</p>
        </div>
        <button v-if="!following" class="btn btn-secondary jump-latest" type="button" @click="latest"><ArrowDown :size="15" /> {{ unseen ? 'Jump to latest · New' : 'Jump to latest' }}</button>
        </div>
        <div class="conversation-controls">
          <StatusPanel v-if="error" error :message="error" />
          <StatusPanel v-if="aiBlocked && game.status === 'playing'" :message="AI_HOST_REQUIREMENTS">
            <NuxtLink class="text-link" to="/setup">Configure AI Host</NuxtLink>
          </StatusPanel>
          <div v-if="pending && !busy" class="retry-panel"><p>A move is awaiting confirmation. Retry it to check the result without using another move.</p><button class="btn btn-secondary" @click="submit(pending.action, true)"><RefreshCw :size="17" /> Retry move</button></div>
          <form v-if="game.status === 'playing'" class="move-form" @submit.prevent="submit('ask')">
            <label class="field"><span>Question or guess</span><input ref="input" v-model="text" autocomplete="off" maxlength="200" placeholder="Ask about the secret…" :disabled="disabled" aria-describedby="move-count"></label>
            <div class="move-actions"><div class="action-row">
              <button class="btn btn-primary" type="submit" :disabled="disabled || aiBlocked || count < 2"><CircleHelp :size="18" /> Ask</button>
              <button class="btn btn-secondary" type="button" :disabled="disabled || count < 2" @click="submit('guess')"><Target :size="18" /> Guess</button>
              <button class="btn btn-quiet" type="button" :disabled="disabled || aiBlocked || !game.hint_available" @click="submit('hint')"><Lightbulb :size="18" /> Hint</button>
            </div><span id="move-count">{{ count }}/200</span></div>
          </form>
          <div v-else id="mission-result" tabindex="-1" class="mission-result">
            <div><p class="eyebrow" :class="{ pink: game.status === 'lost', cyan: game.status === 'won' }">{{ game.status === 'won' ? 'MISSION PASSED' : 'MISSION FAILED' }}</p><h3>{{ game.answer }}</h3></div>
            <button class="btn btn-secondary" @click="dialog = true"><Crosshair :size="18" /> View result</button>
          </div>
        </div>
      </article>
    </div>
    <ResultDialog v-if="game && game.status !== 'playing'" :game="game" :open="visible && dialog" :busy="starting || advanceBusy" :action-label="embedded ? advanceLabel : game.campaign ? 'Return to Campaign' : undefined" :celebrate="celebration" :stats="resultStats" @close="dialog = false" @again="again" @celebrated="celebration = false">
      <StatusPanel v-if="resultError || advanceError" :message="resultError || advanceError!" error />
    </ResultDialog>
  </section>
</template>

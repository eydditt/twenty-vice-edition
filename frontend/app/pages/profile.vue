<script setup lang="ts">
import { Copy, Fingerprint, KeyRound, LogOut, UserRound } from 'lucide-vue-next'
import type { Player, Rankings } from '~/types/api'
import { ApiError, friendlyError } from '~/utils/api-errors'
import { passwordIssue, usernameHelp, usernamePattern } from '~/utils/validation'

definePageMeta({ middleware: 'auth' })
useSeoMeta({ title: 'Player profile · TWENTY' })
const { player, stats, refreshStats, request, clear, logout } = useSession()
const username = ref(player.value?.username ?? '')
const current = ref('')
const next = ref('')
const confirmation = ref('')
const busy = ref<'username' | 'password' | 'logout' | ''>('')
const error = ref('')
const notice = ref('')
const statsError = ref('')
const copying = ref(false)
const rank = ref<number | null>(null)
const { reduced, settings } = usePreferences()
const submittedUsername = ref(false)
const invalidUsername = computed(() => (username.value || submittedUsername.value) && !usernamePattern.test(username.value))
const invalid = reactive({ username: '', current: '', next: '', confirmation: '' })
watch(username, () => { invalid.username = '' })
watch(current, () => { invalid.current = '' })
watch(next, () => { invalid.next = ''; invalid.confirmation = '' })
watch(confirmation, () => { invalid.confirmation = '' })
async function focusField(id: string) {
  await nextTick()
  document.getElementById(id)?.focus()
}

onMounted(() => {
  void refreshStats().catch(err => { statsError.value = friendlyError(err) })
  void request<Rankings>('/leaderboard', { query: { limit: 1 } }).then(board => { rank.value = board.player_rank }).catch(() => {})
})

async function copyId() {
  if (!player.value) return
  try { await navigator.clipboard.writeText(player.value.id); copying.value = true }
  catch { notice.value = 'Select the player ID to copy it manually.' }
}

async function changeUsername() {
  error.value = ''
  notice.value = ''
  submittedUsername.value = true
  if (!usernamePattern.test(username.value)) {
    await focusField('profile-username')
    return
  }
  busy.value = 'username'
  try {
    player.value = await request<Player>('/profile/username', { method: 'PATCH', body: { username: username.value } })
    notice.value = 'Username updated.'
  } catch (err) {
    if (err instanceof ApiError && err.fields.some(([, key]) => key === 'username')) {
      invalid.username = usernameHelp
      await focusField('profile-username')
    } else error.value = friendlyError(err)
  }
  finally { busy.value = '' }
}

async function changePassword() {
  error.value = ''
  notice.value = ''
  if (!current.value) { invalid.current = 'Enter your current password.'; await focusField('profile-current'); return }
  const issue = passwordIssue(next.value, confirmation.value)
  if (issue) {
    const key = [...next.value].length < 12 || [...next.value].length > 128 ? 'next' : 'confirmation'
    invalid[key] = issue
    await focusField(key === 'next' ? 'profile-new' : 'profile-confirm')
    return
  }
  busy.value = 'password'
  try {
    await request('/profile/change-password', { method: 'POST', body: { current_password: current.value, new_password: next.value } })
    clear()
    await navigateTo({ path: '/login', query: { reset: '1' } })
  } catch (err) {
    if (err instanceof ApiError && err.fields.some(([, key]) => key === 'current_password')) {
      invalid.current = 'Check your current password.'
      await focusField('profile-current')
    } else if (err instanceof ApiError && err.fields.some(([, key]) => key === 'new_password')) {
      invalid.next = 'Use between 12 and 128 characters.'
      await focusField('profile-new')
    } else error.value = friendlyError(err)
  }
  finally { busy.value = '' }
}

async function signOut() {
  busy.value = 'logout'
  try { await logout() }
  catch (err) { error.value = friendlyError(err) }
  finally { busy.value = '' }
}
</script>

<template>
  <section class="page-shell">
    <div class="heading-row">
      <PageHeading eyebrow="PLAYER DOSSIER" title="Your profile" />
      <button class="btn btn-quiet" :disabled="Boolean(busy)" @click="signOut"><LogOut :size="18" /> Log out</button>
    </div>
    <div class="profile-grid">
      <article v-if="player" class="glass identity" :class="{ 'identity-tilt': settings.depth && settings.camera && !reduced }">
        <Fingerprint :size="43" class="cyan" aria-hidden="true" />
        <p class="eyebrow">PLAYER IDENTITY</p><h2>{{ player.username }}</h2><p class="profile-email">{{ player.email }}</p>
        <span class="secondary-label">In-game player ID</span>
        <code>{{ player.id }}</code>
        <p v-if="rank !== null" class="field-hint">City rank #{{ rank }}</p>
        <button class="btn btn-secondary" @click="copyId"><Copy :size="17" /> {{ copying ? 'Copied' : 'Copy player ID' }}</button>
      </article>
      <article class="glass profile-stats">
        <h2>Career stats</h2>
        <StatTiles v-if="stats" :stats="stats" />
        <StatusPanel v-else-if="statsError" :message="statsError" error />
        <StatusPanel v-else message="Loading player stats…" loading />
      </article>
    </div>
    <StatusPanel v-if="error" :message="error" error />
    <StatusPanel v-if="notice" :message="notice" />
    <div class="profile-grid profile-forms">
      <form class="glass form-stack" novalidate @submit.prevent="changeUsername">
        <h2><UserRound :size="21" /> Change username</h2>
        <div class="field"><label for="profile-username">New username</label><input id="profile-username" v-model.trim="username" autocomplete="username" required maxlength="30" :aria-invalid="invalidUsername || invalid.username ? true : undefined" aria-describedby="profile-username-guide"><p id="profile-username-guide" :class="invalidUsername || invalid.username ? 'field-error' : 'field-hint'">{{ invalid.username || (invalidUsername ? usernameHelp : 'For example, Night-Driver.') }}</p></div>
        <button class="btn btn-primary" type="submit" :disabled="Boolean(busy)">{{ busy === 'username' ? 'Saving…' : 'Save username' }}</button>
      </form>
      <form class="glass form-stack" novalidate @submit.prevent="changePassword">
        <h2><KeyRound :size="21" /> Change password</h2>
        <PasswordField id="profile-current" v-model="current" label="Current password" autocomplete="current-password" :error="invalid.current" />
        <PasswordField id="profile-new" v-model="next" label="New password" autocomplete="new-password" :error="invalid.next" describe="profile-password-guide" />
        <PasswordField id="profile-confirm" v-model="confirmation" label="Confirm new password" autocomplete="new-password" :error="invalid.confirmation || (confirmation && next !== confirmation ? 'The passwords do not match.' : '')" />
        <ul id="profile-password-guide" class="password-guide"><li :class="{ met: [...next].length >= 12 && [...next].length <= 128 }">12–128 characters</li><li>Several unrelated words can make a stronger password.</li><li>You’ll sign in again after saving.</li></ul>
        <button class="btn btn-primary" type="submit" :disabled="Boolean(busy)">{{ busy === 'password' ? 'Saving…' : 'Save password' }}</button>
      </form>
    </div>
  </section>
</template>

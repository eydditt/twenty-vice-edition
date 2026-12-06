<script setup lang="ts">
import { KeyRound, LogIn, Radio, UserPlus } from 'lucide-vue-next'
import { ApiError, friendlyError } from '~/utils/api-errors'
import { safeReturnPath } from '~/utils/game'
import { passwordIssue, recoveryToken, usernameHelp, usernamePattern } from '~/utils/validation'

const props = defineProps<{ mode: 'login' | 'register' | 'forgot' | 'reset' }>()
const session = useSession()
const local = useInstalled().status
const route = useRoute()
const email = ref('')
const username = ref('')
const password = ref('')
const confirmation = ref('')
const token = ref('')
const ready = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const form = ref<HTMLFormElement>()
type Field = 'email' | 'username' | 'password' | 'confirm'
const fields = reactive<Partial<Record<Field, string>>>({})
const checked = ref(false)
const passwordLength = computed(() => [...password.value].length)
const needsPassword = computed(() => ['register', 'reset'].includes(props.mode))
const hasUsernameIssue = computed(() => props.mode === 'register' && Boolean(username.value || checked.value) && !usernamePattern.test(username.value))
const confirmationIssue = computed(() => confirmation.value && password.value !== confirmation.value ? 'The passwords do not match.' : '')
for (const [key, value] of [['email', email], ['username', username], ['password', password], ['confirm', confirmation]] as const) {
  watch(value, () => { delete fields[key] })
}
async function focusFirstError() {
  await nextTick()
  form.value?.querySelector<HTMLInputElement>('[aria-invalid="true"]')?.focus()
}

const views = {
  login: { title: 'Sign in', description: 'Pick up where you left off in the city.', action: 'Sign in', icon: LogIn },
  register: { title: 'Create your player', description: 'Choose a username and get your first mission.', action: 'Create account', icon: UserPlus },
  forgot: { title: 'Recover access', description: 'Enter your account email to request a reset link.', action: 'Request reset link', icon: Radio },
  reset: { title: 'Reset password', description: 'Choose a new password for your account.', action: 'Reset password', icon: KeyRound },
}
const view = computed(() => views[props.mode])

onMounted(() => {
  if (props.mode === 'reset') {
    token.value = recoveryToken(window.location.hash)
    if (window.location.hash) window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search)
  }
  ready.value = true
})

async function submit() {
  if (busy.value) return
  error.value = ''
  notice.value = ''
  checked.value = true
  for (const key of Object.keys(fields) as Field[]) delete fields[key]
  const emailInput = form.value?.querySelector<HTMLInputElement>('#auth-email')
  if (emailInput && !emailInput.validity.valid) fields.email = 'Enter a valid email address.'
  if (hasUsernameIssue.value) fields.username = usernameHelp
  if (props.mode === 'login' && !password.value) fields.password = 'Enter your password.'
  if (needsPassword.value) {
    const issue = passwordIssue(password.value, confirmation.value)
    if (issue) {
      if (passwordLength.value < 12 || passwordLength.value > 128) fields.password = issue
      else fields.confirm = issue
    }
  }
  if (Object.keys(fields).length) { await focusFirstError(); return }
  busy.value = true
  try {
    if (props.mode === 'login') {
      await session.login(email.value, password.value)
      await navigateTo(safeReturnPath(route.query.next))
    } else if (props.mode === 'register') {
      await session.request('/auth/register', { method: 'POST', public: true, body: { email: email.value, username: username.value, password: password.value } })
      await navigateTo({ path: '/login', query: { registered: '1' } })
    } else if (props.mode === 'forgot') {
      await session.request('/auth/forgot-password', { method: 'POST', public: true, body: { email: email.value } })
      notice.value = 'If the account exists, a password reset email will be sent.'
    } else if (token.value) {
      await session.request('/auth/reset-password', { method: 'POST', public: true, body: { token: token.value, new_password: password.value } })
      token.value = ''
      session.clear()
      await navigateTo({ path: '/login', query: { reset: '1' } })
    }
  } catch (err) {
    if (err instanceof ApiError && err.status === 422) {
      for (const [, field] of err.fields) {
        if (field === 'email' && props.mode !== 'reset') fields.email = 'Enter a valid email address.'
        if (field === 'username' && props.mode === 'register') fields.username = usernameHelp
        if (field === 'password' || field === 'new_password') {
          if (needsPassword.value) fields.password = 'Use between 12 and 128 characters for the password.'
          else if (props.mode === 'login') fields.password = 'Enter a valid password.'
        }
      }
    }
    if (Object.keys(fields).length) await focusFirstError()
    else error.value = friendlyError(err, props.mode === 'login' ? { 401: 'Incorrect email or password.' } : undefined)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="auth-scene">
    <div class="auth-visual" aria-hidden="true"><BrandMark large /><p>20 Questions. One Secret.</p></div>
    <div class="auth-card glass">
      <component :is="view.icon" class="pink" :size="30" aria-hidden="true" />
      <PageHeading :title="view.title" :subtitle="view.description" />
      <StatusPanel v-if="mode === 'login' && route.query.expired" message="Your session expired. Sign in to resume." />
      <StatusPanel v-if="mode === 'login' && route.query.registered" message="Account created. Sign in to start playing." />
      <StatusPanel v-if="mode === 'login' && route.query.reset" message="Password updated. Sign in with your new password." />
      <StatusPanel v-if="error" :message="error" error />
      <StatusPanel v-if="notice" :message="notice" />
      <StatusPanel v-if="(mode === 'login' || mode === 'forgot') && local && !local.mail" message="Password reset is off. Add an email in Settings.">
        <NuxtLink to="/setup" class="text-link">Open local setup</NuxtLink>
      </StatusPanel>
      <p v-if="mode === 'forgot' && local?.mail" class="field-hint">Open the reset link on this computer while the launcher is running.</p>
      <StatusPanel v-if="mode === 'reset' && ready && !token" message="This recovery link is missing a valid token.">
        <NuxtLink to="/forgot-password" class="text-link">Request another link</NuxtLink>
      </StatusPanel>
      <form v-if="(mode !== 'reset' || token) && !(local && !local.mail && mode === 'forgot') && !notice" ref="form" class="form-stack" novalidate :aria-busy="busy" @submit.prevent="submit">
        <div v-if="mode !== 'reset'" class="field">
          <label for="auth-email">Email address</label>
          <input id="auth-email" v-model.trim="email" type="email" autocomplete="email" required maxlength="254" placeholder="you@example.com" :aria-invalid="fields.email ? true : undefined" :aria-describedby="fields.email ? 'email-error' : undefined">
          <p v-if="fields.email" id="email-error" class="field-error" aria-live="polite">{{ fields.email }}</p>
        </div>
        <div v-if="mode === 'register'" class="field">
          <label for="auth-username">Username</label>
          <input id="auth-username" v-model.trim="username" autocomplete="username" required maxlength="30" placeholder="Choose your player name" :aria-invalid="fields.username || hasUsernameIssue ? true : undefined" aria-describedby="username-guide">
          <p id="username-guide" :class="fields.username || hasUsernameIssue ? 'field-error' : 'field-hint'" aria-live="polite">{{ fields.username || (hasUsernameIssue ? usernameHelp : 'For example, Palm_Runner or Night-Driver.') }}</p>
        </div>
        <PasswordField v-if="mode !== 'forgot'" id="auth-password" v-model="password" :label="mode === 'reset' ? 'New password' : 'Password'" :autocomplete="mode === 'login' ? 'current-password' : 'new-password'" :error="fields.password" :describe="needsPassword ? 'password-guide' : undefined" />
        <ul v-if="needsPassword" id="password-guide" class="password-guide">
          <li :class="{ met: passwordLength >= 12 && passwordLength <= 128 }">12–128 characters</li>
          <li>For a stronger password, use several unrelated words.</li>
        </ul>
        <PasswordField v-if="needsPassword" id="auth-confirm" v-model="confirmation" label="Confirm password" autocomplete="new-password" :error="fields.confirm || confirmationIssue" />
        <NuxtLink v-if="mode === 'login' && (!local || local.mail)" to="/forgot-password" class="text-link align-right">Forgot password?</NuxtLink>
        <button class="btn btn-primary full-width" type="submit" :disabled="busy"><component :is="view.icon" :size="18" /> {{ busy ? 'Please wait…' : view.action }}</button>
      </form>
      <p v-if="mode === 'login'" class="auth-swap">New player? <NuxtLink to="/register">Create an account</NuxtLink></p>
      <p v-else class="auth-swap"><NuxtLink to="/login">Back to sign in</NuxtLink></p>
    </div>
  </section>
</template>


<script setup lang="ts">
import { safeReturnPath } from '~/utils/game'

const installed = useInstalled()
const route = useRoute()
useSeoMeta({ title: 'Local setup · TWENTY' })

const model = ref('gpt-6-luna')
const key = ref('')
const savedKey = ref('')
const keyOverride = ref(false)
const modelOverride = ref(false)
const initialModel = ref(model.value)
const provider = ref('custom')
const email = ref('')
const password = ref('')
const host = ref('')
const port = ref<number>(587)
const security = ref('starttls')
const emailMode = ref('skip')
const validated = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const configuring = computed(() => Boolean(installed.token.value && installed.status.value))
const ready = computed(() => installed.status.value?.ready)
const unsavedAI = computed(() => Boolean(key.value || model.value !== initialModel.value) && !validated.value)
const saveLabel = computed(() => validated.value ? 'Save and play' : ready.value ? 'Save settings' : 'Continue with Practice Mode')
const keyBody = () => ({ key: key.value, model: model.value })
const mailBody = () => ({ email: email.value, password: password.value, provider: provider.value, host: host.value, port: port.value, security: security.value })

watch([key, model], () => { validated.value = false; notice.value = '' }, { flush: 'sync' })
watch(email, next => {
  const domain = next.split('@').at(-1)?.toLowerCase()
  if (domain === 'gmail.com' || domain === 'googlemail.com') provider.value = 'gmail'
  else if (['outlook.com', 'hotmail.com', 'live.com'].includes(domain ?? '')) provider.value = 'outlook'
  else if (domain === 'yahoo.com') provider.value = 'yahoo'
  else provider.value = 'custom'
})

async function action(work: () => Promise<void>, fallback: string) {
  if (busy.value) return
  error.value = ''
  notice.value = ''
  busy.value = true
  try { await work() }
  catch (failure) {
    const data = (failure as { data?: { detail?: unknown, fields?: unknown } }).data
    error.value = typeof data?.detail === 'string' && !data.fields ? data.detail : fallback
  } finally { busy.value = false }
}

onMounted(async () => {
  installed.capture()
  emailMode.value = installed.status.value?.mail ? 'keep' : 'skip'
  if (!configuring.value) return
  await action(async () => {
    const details = await installed.request<{ model: string, saved_key: string, key_override: boolean, model_override: boolean }>('details', {})
    model.value = details.model
    initialModel.value = details.model
    savedKey.value = details.saved_key
    keyOverride.value = details.key_override
    modelOverride.value = details.model_override
  }, 'Could not load local settings. Open Settings from the launcher again.')
})

function testKey() {
  validated.value = false
  return action(async () => {
    await installed.request('test-key', keyBody())
    validated.value = true
    notice.value = 'OpenAI accepted this key and model.'
  }, 'The key test could not finish. Check your connection and try again.')
}

function testEmail() {
  return action(async () => {
    await installed.request('test-email', mailBody())
    notice.value = 'Test email sent. Check your inbox.'
  }, 'Enter a valid email address, app password and SMTP settings.')
}

function save() {
  return action(async () => {
    await installed.request('save', {
      ...(validated.value ? keyBody() : {}),
      configure_ai: validated.value,
      skip_email: emailMode.value === 'skip',
      email: emailMode.value === 'configure' ? mailBody() : null,
    })
    key.value = ''
    password.value = ''
    await installed.refresh()
    await navigateTo(route.query.next ? safeReturnPath(route.query.next) : '/login')
  }, 'Review your settings and try saving again.')
}
</script>

<template>
  <section class="page-shell">
    <div class="auth-card glass" style="max-width: 42rem; margin-inline: auto">
      <PageHeading title="Set up TWENTY" subtitle="Practice Mode works offline. Configure OpenAI only if you want AI Host." />
      <StatusPanel v-if="error" :message="error" error />
      <StatusPanel v-if="notice" :message="notice" />
      <StatusPanel v-if="installed.status.value?.rejected" message="OpenAI rejected your key or model. Test and save an updated configuration to use AI Host." error />
      <p v-if="!configuring">To configure this device, select <strong>Open Settings</strong> in the TWENTY launcher window.</p>
      <form v-else class="form-stack" @submit.prevent="save">
        <fieldset :disabled="busy" class="form-stack setup-fields">
          <label class="field">OpenAI API key (optional)<input v-model.trim="key" type="password" autocomplete="off" maxlength="512" :placeholder="savedKey || 'Paste your OpenAI API key'" :disabled="keyOverride"></label>
          <a class="text-link" href="https://platform.openai.com/api-keys" target="_blank" rel="noopener noreferrer">Where do I get a key?</a>
          <details>
            <summary>Advanced model settings</summary>
            <label class="field">OpenAI model<input v-model.trim="model" maxlength="128" :disabled="modelOverride"></label>
          </details>
          <p class="field-hint">Test key sends one small request billed to your OpenAI account.</p>
          <button class="btn btn-secondary" type="button" :disabled="!(key || savedKey || keyOverride) || !model" @click="testKey">Test key</button>
          <p v-if="unsavedAI" class="field-hint">Test the key to save changes to AI Host. You can continue with the current AI settings.</p>
          <label class="field">Password recovery email
            <select v-model="emailMode">
              <option value="skip">Skip email</option>
              <option v-if="installed.status.value?.mail" value="keep">Keep current email configuration</option>
              <option value="configure">Configure email</option>
            </select>
          </label>
          <template v-if="emailMode === 'configure'">
            <label class="field">Email address<input v-model.trim="email" type="email" autocomplete="email" required></label>
            <label class="field">Email app password<input v-model="password" type="password" autocomplete="off" required></label>
            <p class="field-hint">Use an app password, if your provider supports one. In Gmail, find App passwords under 2-Step Verification.</p>
            <label class="field">Email provider<select v-model="provider"><option value="gmail">Gmail</option><option value="outlook">Outlook</option><option value="yahoo">Yahoo</option><option value="custom">Other provider</option></select></label>
            <template v-if="provider === 'custom'">
              <label class="field">SMTP server<input v-model.trim="host" required></label>
              <label class="field">SMTP port<input v-model.number="port" type="number" min="1" max="65535" required></label>
              <label class="field">Encryption<select v-model="security"><option value="starttls">STARTTLS</option><option value="ssl">TLS</option></select></label>
            </template>
            <p class="field-hint">Test email sends a message to the address above. Open reset links on this computer while the launcher is running.</p>
            <button class="btn btn-secondary" type="button" :disabled="!email || !password" @click="testEmail">Test email</button>
          </template>
          <p v-else-if="emailMode === 'skip'" class="field-hint">A forgotten password cannot be recovered until email is configured.</p>
          <button class="btn btn-primary" type="submit">{{ busy ? 'Please wait…' : saveLabel }}</button>
          <NuxtLink v-if="ready" to="/settings">Back to Settings</NuxtLink>
        </fieldset>
      </form>
    </div>
  </section>
</template>

<style scoped>
.setup-fields { border: 0; padding: 0; margin: 0; min-width: 0; }
</style>

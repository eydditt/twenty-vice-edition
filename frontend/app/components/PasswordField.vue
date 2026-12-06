<script setup lang="ts">
import { Eye, EyeOff } from 'lucide-vue-next'
defineProps<{ label: string; autocomplete: string; id: string; min?: number; error?: string; describe?: string }>()
const value = defineModel<string>({ required: true })
const visible = ref(false)
</script>

<template>
  <div class="field">
    <label :for="id">{{ label }}</label>
    <span class="password-wrap">
      <input :id="id" v-model="value" :type="visible ? 'text' : 'password'" :autocomplete="autocomplete" :minlength="min" maxlength="128" required :aria-invalid="error ? true : undefined" :aria-describedby="[describe, error && id + '-error'].filter(Boolean).join(' ') || undefined">
      <button type="button" class="icon-button password-toggle" :aria-label="visible ? 'Hide password' : 'Show password'" :aria-pressed="visible" @click="visible = !visible">
        <EyeOff v-if="visible" :size="19" /><Eye v-else :size="19" />
      </button>
    </span>
    <p v-if="error" :id="id + '-error'" class="field-error" aria-live="polite">{{ error }}</p>
  </div>
</template>

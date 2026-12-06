<script setup lang="ts">
import { CircleAlert, LoaderCircle } from 'lucide-vue-next'
defineProps<{ message: string; loading?: boolean; error?: boolean }>()
</script>

<template>
  <div class="status-panel" :class="{ 'status-error': error }" :role="error ? 'alert' : 'status'">
    <LoaderCircle v-if="loading" :size="19" class="spin" aria-hidden="true" />
    <CircleAlert v-else-if="error" :size="19" aria-hidden="true" />
    <div><p>{{ message }}</p><slot /></div>
  </div>
</template>

<script setup lang="ts">
import type { NuxtError } from '#app'
defineProps<{ error: NuxtError }>()
</script>

<template>
  <NuxtLayout>
    <section class="page-shell narrow">
      <PageHeading eyebrow="Connection" :title="error.statusCode === 404 ? 'Page not found' : 'Signal interrupted'" subtitle="Try again or head back to the city." />
      <button class="btn btn-primary" @click="clearError({ redirect: '/' })">Back to the city</button>
    </section>
  </NuxtLayout>
</template>

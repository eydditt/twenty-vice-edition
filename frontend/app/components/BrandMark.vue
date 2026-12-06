<script setup lang="ts">
defineProps<{ large?: boolean }>()
</script>

<template>
  <span class="brand" :class="{ 'brand--large': large }" aria-label="TWENTY: Vice Edition">
    <span class="brand-main" aria-hidden="true">TWENTY<span>.</span></span>
    <span class="brand-edition" aria-hidden="true"><i />VICE EDITION<i /></span>
  </span>
</template>
